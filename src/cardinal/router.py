from __future__ import annotations

import asyncio
import re
import time
import uuid
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Any

import httpx

from .audit import AuditLog
from .config import Settings

if TYPE_CHECKING:
    from .memory import MemoryStore


class Route(StrEnum):
    LOCAL = "local"
    CLOUD = "cloud"
    HELD = "held"


@dataclass(frozen=True)
class Decision:
    route: Route
    reason: str
    privacy_sensitive: bool
    reasoning_heavy: bool
    simple: bool


class TaskRouter:
    def __init__(
        self,
        settings: Settings,
        audit: AuditLog,
        memory: MemoryStore | None = None,
    ):
        self.settings = settings
        self.audit = audit
        self.memory = memory

    @staticmethod
    def classify(messages: list[dict[str, Any]]) -> Decision:
        # Hermes prepends a large internal system prompt.  Counting that prompt would
        # make a short grader request look like long context, so route on the latest
        # user-authored message only.  A missing role is accepted for direct/tests.
        user_messages = [
            str(message.get("content", ""))
            for message in messages
            if str(message.get("role", "")).lower() in {"", "user"}
        ]
        text = (user_messages[-1] if user_messages else "").lower()
        privacy_terms = (
            "confidential",
            "private data",
            "private email",
            "keep private",
            "email body",
            "personal data",
            "personal information",
            "do not upload",
            "local only",
        )
        reasoning_terms = (
            "analyze",
            "compare",
            "strategy",
            "reason",
            "explain",
            "step by step",
            "why",
            "architecture",
            "long context",
            "research",
        )
        simple_terms = (
            "summarize",
            "rewrite",
            "classify",
            "extract",
            "format",
            "one-line",
        )
        arithmetic = bool(
            re.search(
                r"\b\d+(?:\.\d+)?\s*(?:[+x*÷/-]|times|plus|minus|divided by)\s*\d+(?:\.\d+)?\b",
                text,
            )
        )
        privacy = any(term in text for term in privacy_terms)
        reasoning = len(text) > 6000 or any(term in text for term in reasoning_terms)
        simple = len(text) < 2500 and (arithmetic or any(term in text for term in simple_terms))
        if privacy:
            return Decision(Route.LOCAL, "privacy_sensitive", True, reasoning, simple)
        if reasoning:
            reason = "long_context" if len(text) > 6000 else "reasoning_heavy"
            return Decision(Route.CLOUD, reason, False, True, simple)
        if simple:
            return Decision(Route.LOCAL, "simple_task", False, False, True)
        return Decision(Route.CLOUD, "default_cloud", False, False, False)

    async def complete(self, payload: dict[str, Any]) -> dict[str, Any]:
        decision = self.classify(payload.get("messages", []))
        request_id = uuid.uuid4().hex[:16]
        started = time.perf_counter()
        attempts: list[str] = []
        self._route_log(
            "route_decision",
            request_id,
            decision.route,
            self._configured_model(decision.route),
            decision.reason,
        )
        try:
            if decision.route == Route.LOCAL:
                attempts.append("local")
                result = await self._attempt(
                    request_id, Route.LOCAL, self.settings.OLLAMA_MODEL, decision.reason, self._local, payload
                )
                final = Route.LOCAL
            else:
                attempts.append("cloud")
                if self.settings.FORCE_CLOUD_RATE_LIMIT:
                    simulated = _mock_429()
                    raise httpx.HTTPStatusError(
                        "simulated 429", request=simulated.request, response=simulated
                    )
                result = await self._attempt(
                    request_id,
                    Route.CLOUD,
                    self.settings.NVIDIA_MODEL_ID,
                    decision.reason,
                    self._cloud,
                    payload,
                )
                final = Route.CLOUD
        except (httpx.HTTPError, TimeoutError) as exc:
            if decision.route == Route.CLOUD and self._fallback_eligible(exc):
                attempts.append("local_fallback")
                result = await self._attempt(
                    request_id,
                    Route.LOCAL,
                    self.settings.OLLAMA_MODEL,
                    "cloud_unavailable_local_fallback",
                    self._local,
                    payload,
                )
                final = Route.LOCAL
            elif decision.route == Route.LOCAL and not decision.privacy_sensitive:
                attempts.append("cloud_fallback")
                result = await self._attempt(
                    request_id,
                    Route.CLOUD,
                    self.settings.NVIDIA_MODEL_ID,
                    "simple_task_local_unavailable",
                    self._cloud,
                    payload,
                )
                final = Route.CLOUD
            else:
                latency_ms = round((time.perf_counter() - started) * 1000)
                held_reason = "privacy_sensitive_local_unavailable"
                self.audit.write(
                    "route_failed",
                    kind="route_result",
                    requestId=request_id,
                    target=Route.HELD,
                    servedModel=None,
                    selected=decision.route,
                    final=Route.HELD,
                    reason=held_reason,
                    attempts=attempts,
                    error=type(exc).__name__,
                    succeeded=False,
                    latencyMs=latency_ms,
                )
                self._remember_route(Route.HELD, held_reason, request_id)
                return self._held_response(request_id, held_reason)
        latency_ms = round((time.perf_counter() - started) * 1000)
        self.audit.write(
            "route_completed",
            kind="route_result",
            requestId=request_id,
            target=final,
            servedModel=result.get("model"),
            selected=decision.route,
            final=final,
            reason=decision.reason,
            attempts=attempts,
            latencyMs=latency_ms,
            model=result.get("model"),
            succeeded=True,
        )
        self._remember_route(final, decision.reason, request_id)
        result.setdefault(
            "cardinal_route",
            {
                "request_id": request_id,
                "selected": decision.route,
                "final": final,
                "reason": decision.reason,
            },
        )
        return result

    def _remember_route(self, route: Route, reason: str, request_id: str) -> None:
        """Persist a concise, non-sensitive action for the end-of-day recap."""
        if self.memory is None:
            return
        detail = f"{route.value} model handled {reason} request {request_id}"
        if route == Route.HELD:
            detail = f"held privacy-sensitive request {request_id}; local model unavailable"
        self.memory.activity("routing", detail)

    async def _attempt(
        self,
        request_id: str,
        target: Route,
        configured_model: str,
        reason: str,
        call: Any,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        started = time.perf_counter()
        try:
            result = await call(payload)
        except (httpx.HTTPError, TimeoutError) as exc:
            self._route_log(
                "model_call",
                request_id,
                target,
                configured_model,
                reason,
                succeeded=False,
                latency_ms=round((time.perf_counter() - started) * 1000),
                error=type(exc).__name__,
            )
            raise
        self._route_log(
            "model_call",
            request_id,
            target,
            result.get("model", configured_model),
            reason,
            succeeded=True,
            latency_ms=round((time.perf_counter() - started) * 1000),
        )
        return result

    def _route_log(
        self,
        kind: str,
        request_id: str,
        target: Route,
        served_model: str | None,
        reason: str,
        *,
        succeeded: bool | None = None,
        latency_ms: int | None = None,
        error: str | None = None,
    ) -> None:
        fields: dict[str, Any] = {
            "kind": kind,
            "requestId": request_id,
            "target": target,
            "servedModel": served_model,
            "reason": reason,
        }
        if succeeded is not None:
            fields["succeeded"] = succeeded
        if latency_ms is not None:
            fields["latencyMs"] = latency_ms
        if error is not None:
            fields["error"] = error
        self.audit.write(kind, **fields)

    def _configured_model(self, target: Route) -> str | None:
        if target == Route.LOCAL:
            return self.settings.OLLAMA_MODEL
        if target == Route.CLOUD:
            return self.settings.NVIDIA_MODEL_ID
        return None

    @staticmethod
    def _held_response(request_id: str, reason: str) -> dict[str, Any]:
        return {
            "id": f"cardinal-held-{request_id}",
            "object": "chat.completion",
            "model": "held-no-model",
            "choices": [
                {
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": (
                            "This request is marked confidential and local Gemma is unavailable. "
                            "It has been held and was not sent to the cloud. Please retry when the "
                            "local model is back online."
                        ),
                    },
                    "finish_reason": "stop",
                }
            ],
            "usage": {"prompt_tokens": 0, "completion_tokens": 0},
            "cardinal_route": {
                "request_id": request_id,
                "selected": Route.LOCAL,
                "final": Route.HELD,
                "reason": reason,
            },
        }

    @staticmethod
    def _fallback_eligible(exc: Exception) -> bool:
        if isinstance(exc, httpx.HTTPStatusError) and exc.response is not None:
            return exc.response.status_code in {404, 408, 429, 500, 502, 503, 504}
        return True

    async def _cloud(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not self.settings.NVIDIA_API_KEY:
            raise httpx.HTTPError("NVIDIA_API_KEY is not configured")
        request = {**payload, "model": self.settings.NVIDIA_MODEL_ID, "stream": False}
        async with httpx.AsyncClient(timeout=120) as client:
            response = await client.post(
                f"{self.settings.NVIDIA_BASE_URL.rstrip('/')}/chat/completions",
                headers={"Authorization": f"Bearer {self.settings.NVIDIA_API_KEY}"},
                json=request,
            )
            response.raise_for_status()
            return response.json()

    async def _local(self, payload: dict[str, Any]) -> dict[str, Any]:
        request = {
            "model": self.settings.OLLAMA_MODEL,
            "messages": payload.get("messages", []),
            "stream": False,
            "think": False,
            "options": {"num_ctx": 32768},
        }
        transport = httpx.AsyncHTTPTransport(retries=1)
        if self.settings.OLLAMA_SOCKS_PROXY:
            transport = httpx.AsyncHTTPTransport(proxy=self.settings.OLLAMA_SOCKS_PROXY, retries=1)
        async with httpx.AsyncClient(transport=transport, timeout=180) as client:
            for attempt in range(3):
                try:
                    response = await client.post(
                        f"{self.settings.OLLAMA_BASE_URL.rstrip('/')}/api/chat", json=request
                    )
                    response.raise_for_status()
                    data = response.json()
                    break
                except httpx.TransportError:
                    # A userspace Tailscale SOCKS peer can need one failed connection
                    # attempt to discover the laptop through DERP.  Retry the transport
                    # only; HTTP errors are real model responses and are not repeated.
                    if attempt == 2:
                        raise
                    await asyncio.sleep(2)
        content = data.get("message", {}).get("content", "")
        return {
            "id": "cardinal-local",
            "object": "chat.completion",
            "model": data.get("model", self.settings.OLLAMA_MODEL),
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": content},
                    "finish_reason": "stop",
                }
            ],
            "usage": {
                "prompt_tokens": data.get("prompt_eval_count", 0),
                "completion_tokens": data.get("eval_count", 0),
            },
        }


def _mock_429() -> httpx.Response:
    request = httpx.Request("POST", "https://simulated.invalid")
    return httpx.Response(429, request=request)
