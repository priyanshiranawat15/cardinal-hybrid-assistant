#!/usr/bin/env python3
"""Small same-origin chat UI and reverse proxy for the Hermes API server.

The public Cloud Run port serves this process. Hermes listens only on the
loopback-only HERMES_PORT. The browser supplies API_SERVER_KEY as a Bearer
token; the proxy never stores or logs the key.
"""

from __future__ import annotations

import http.server
import json
import os
import urllib.error
import urllib.request

LISTEN_PORT = int(os.environ.get("PORT", "8080"))
BACKEND_PORT = int(os.environ.get("HERMES_PORT", "8081"))
BACKEND = f"http://127.0.0.1:{BACKEND_PORT}"
MAX_BODY = 2 * 1024 * 1024


CHAT_HTML = r"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>Cardinal — Privacy-Aware Hybrid AI Assistant</title>
  <style>
    :root { color-scheme: light dark; font-family: system-ui, sans-serif; }
    body { margin: 0; background: #0f172a; color: #e5e7eb; }
    main { max-width: 820px; height: 100vh; margin: auto; display: flex; flex-direction: column; }
    header, .key, form { padding: 14px 18px; background: #111827; border-bottom: 1px solid #334155; }
    header { display: flex; align-items: center; gap: 10px; }
    h1 { margin: 0; font-size: 18px; } small { color: #94a3b8; }
    #dot { width: 9px; height: 9px; border-radius: 50%; background: #ef4444; }
    .key { display: flex; gap: 8px; align-items: center; }
    input, textarea { flex: 1; padding: 10px; border: 1px solid #475569; border-radius: 8px; background: #1e293b; color: #f8fafc; }
    button { padding: 10px 16px; border: 0; border-radius: 8px; background: #2563eb; color: white; cursor: pointer; }
    button:disabled { opacity: .45; cursor: default; }
    #messages { flex: 1; overflow-y: auto; padding: 18px; display: flex; flex-direction: column; gap: 12px; }
    .msg { max-width: 82%; padding: 11px 14px; border-radius: 14px; white-space: pre-wrap; line-height: 1.45; }
    .user { align-self: end; background: #2563eb; }
    .bot { align-self: start; background: #334155; }
    .system { align-self: center; color: #94a3b8; font-size: 13px; }
    form { display: flex; gap: 8px; border-top: 1px solid #334155; border-bottom: 0; }
    textarea { min-height: 42px; resize: vertical; }
  </style>
</head>
<body>
<main>
  <header><span id="dot"></span><div><h1>Cardinal</h1><small>Privacy-aware hybrid local/cloud assistant powered by Hermes Agent</small></div></header>
  <section class="key"><label for="key">API key</label><input id="key" type="password" autocomplete="off" placeholder="Enter API_SERVER_KEY"><button id="save">Save</button></section>
  <section id="messages"><div class="msg system">Enter the grader API key, save it, and send a message.</div></section>
  <form id="form"><textarea id="input" placeholder="Type a message" required></textarea><button id="send" type="submit">Send</button></form>
</main>
<script>
const key = document.querySelector('#key');
const messages = document.querySelector('#messages');
const input = document.querySelector('#input');
const send = document.querySelector('#send');
const history = [];
const hermesSessionId = 'grader-' + (globalThis.crypto?.randomUUID?.() || (Date.now() + '-' + Math.random().toString(16).slice(2)));
try { key.value = sessionStorage.getItem('cardinalApiKey') || ''; } catch (_) {}
function add(kind, text) { const d=document.createElement('div'); d.className='msg '+kind; d.textContent=text; messages.appendChild(d); messages.scrollTop=messages.scrollHeight; return d; }
async function health() { try { const r=await fetch('/health'); document.querySelector('#dot').style.background=r.ok?'#22c55e':'#ef4444'; } catch (_) {} }
document.querySelector('#save').onclick = () => { try { sessionStorage.setItem('cardinalApiKey', key.value.trim()); } catch (_) {} add('system','API key saved for this browser session.'); };
document.querySelector('#form').onsubmit = async (event) => {
  event.preventDefault(); const text=input.value.trim(); const token=key.value.trim();
  if (!token) { add('system','Enter and save the API key first.'); return; }
  if (!text) return; add('user',text); history.push({role:'user',content:text}); input.value=''; send.disabled=true; const waiting=add('system','Waiting for Cardinal...');
  try {
    const r=await fetch('/v1/chat/completions',{method:'POST',headers:{'Content-Type':'application/json','Authorization':'Bearer '+token,'X-Hermes-Session-Id':hermesSessionId},body:JSON.stringify({model:'hermes-agent',messages:history})});
    const data=await r.json(); waiting.remove();
    if (!r.ok) { add('bot','Error '+r.status+': '+(data.error?.message || data.detail || JSON.stringify(data))); return; }
    const answer=data.choices?.[0]?.message?.content || JSON.stringify(data); add('bot',answer); history.push({role:'assistant',content:answer});
  } catch (error) { waiting.remove(); add('bot','Network error: '+error.message); }
  finally { send.disabled=false; input.focus(); }
};
input.addEventListener('keydown', e => { if (e.key==='Enter' && !e.shiftKey) { e.preventDefault(); document.querySelector('#form').requestSubmit(); } });
health(); setInterval(health,30000);
</script>
</body>
</html>"""


class Handler(http.server.BaseHTTPRequestHandler):
    server_version = "CardinalGraderUI/1.0"

    def log_message(self, fmt: str, *args: object) -> None:
        # Do not log request headers or bodies; either can contain credentials.
        print(json.dumps({"kind": "web_ui_access", "path": self.path, "status": args[1]}), flush=True)

    def _security_headers(self) -> None:
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'unsafe-inline' 'self'; script-src 'unsafe-inline' 'self'")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")

    def _serve_ui(self) -> None:
        body = CHAT_HTML.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self._security_headers()
        self.end_headers()
        self.wfile.write(body)

    def _proxy(self) -> None:
        if self.path != "/health" and not self.path.startswith("/v1/"):
            self.send_error(404)
            return
        length = int(self.headers.get("Content-Length", "0"))
        if length > MAX_BODY:
            self.send_error(413)
            return
        body = self.rfile.read(length) if length else None
        headers = {"Accept": "application/json"}
        if self.headers.get("Content-Type"):
            headers["Content-Type"] = self.headers["Content-Type"]
        if self.headers.get("Authorization"):
            headers["Authorization"] = self.headers["Authorization"]
        # Hermes uses this identifier to restore browser conversation state.
        # Forward it explicitly; proxy header reconstruction otherwise drops it.
        if self.headers.get("X-Hermes-Session-Id"):
            headers["X-Hermes-Session-Id"] = self.headers["X-Hermes-Session-Id"]
        request = urllib.request.Request(BACKEND + self.path, data=body, headers=headers, method=self.command)
        try:
            with urllib.request.urlopen(request, timeout=300) as response:
                payload = response.read()
                status = response.status
                content_type = response.headers.get("Content-Type", "application/json")
        except urllib.error.HTTPError as error:
            payload = error.read()
            status = error.code
            content_type = error.headers.get("Content-Type", "application/json")
        except (OSError, TimeoutError, urllib.error.URLError) as error:
            payload = json.dumps(
                {"error": {"message": f"Hermes backend unavailable: {type(error).__name__}"}}
            ).encode()
            status = 502
            content_type = "application/json"
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self._security_headers()
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self) -> None:
        if self.path in {"/", "/index.html"}:
            self._serve_ui()
        else:
            self._proxy()

    def do_POST(self) -> None:
        self._proxy()


if __name__ == "__main__":
    server = http.server.ThreadingHTTPServer(("0.0.0.0", LISTEN_PORT), Handler)
    print(json.dumps({"kind": "web_ui_started", "port": LISTEN_PORT, "backendPort": BACKEND_PORT}), flush=True)
    server.serve_forever()
