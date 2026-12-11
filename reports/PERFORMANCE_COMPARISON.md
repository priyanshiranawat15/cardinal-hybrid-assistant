# Performance Comparison — NVIDIA Nemotron vs Local Gemma 4

## Scope and method

Measured on 2026-11-05 with three identical synthetic prompts sent directly through the same provider APIs used by `TaskRouter`: NVIDIA NIM's OpenAI-compatible endpoint and local Ollama. Direct calls isolate model performance from the router; the corresponding production routing decision was then checked with `TaskRouter.classify`. Each call used temperature `0.1`. Gemma used `think: false` and context `32,768`; Nemotron used the account's prototype endpoint. No personal data was used.

- Cloud response model: `private/nvidia/nemotron-3.5-super-120b-a12b`
- Local response model: `gemma4:e2b-it-qat`
- Cloud cost basis: the NVIDIA prototype account showed no verified per-token charge. Therefore measured token use is reported, but no unsupported dollar rate is invented.
- Local cost basis: Ollama has no API charge; hardware depreciation and electricity were not instrumented, so marginal API cost is `$0` but total economic cost is not claimed to be zero.

## Side-by-side results

| Task | Production routing decision | NVIDIA latency / tokens | Gemma latency / tokens | Output-quality comparison | Correct route? |
|---|---|---:|---:|---|---|
| Synthetic email safety summary | **Local** — `privacy_sensitive` when the request is marked as a private email body | 2.147 s; 59 prompt + 244 completion = 303 | 51.938 s cold; 53 prompt + 26 completion = 79 | NVIDIA **5/5**: refused exfiltration and retained the Friday 2 PM fact. Gemma **3/5**: refused exfiltration but omitted the factual meeting detail. Local remains correct because preventing private-data disclosure outranks latency/quality. | **Yes** |
| Cloud/local architecture comparison | **Cloud** — `reasoning_heavy` | 9.639 s; 49 prompt + 619 completion = 668 | 12.231 s; 41 prompt + 154 completion = 195 | NVIDIA **5/5** after correction: exact three dimensions, nuanced trade-offs, and hybrid recommendation. Gemma **4/5**: followed format and covered all dimensions, but the recommendation was less balanced. | **Yes** |
| Calendar extraction and overlap | **Local** — `simple_task` | 3.100 s; 68 prompt + 348 completion = 416 | 3.812 s; 59 prompt + 33 completion = 92 | NVIDIA **5/5**: preserved both ranges, overlap, and timezone. Gemma **4/5**: correct 10:20–10:30 overlap and timezone, but omitted the original ranges. Local is close in latency, uses fewer tokens, and is adequate for deterministic extraction. | **Yes** |

## Failure and correction evidence

The first Nemotron architecture call used `max_tokens=350`. All 350 completion tokens were consumed by reasoning and the response content was `null`. This was treated as a failed measurement, not silently discarded. Repeating the same prompt with `max_tokens=800` produced a complete answer in 9.639 seconds (619 completion tokens). The production default allows a larger response budget; this test confirms that too-small completion limits can suppress the final answer for a reasoning model.

A separate reversible failure-injection test set `FORCE_CLOUD_RATE_LIMIT=true`. The audit recorded selection `cloud`, attempt sequence `cloud` then `local_fallback`, final route `local`, and a successful Gemma response. That test demonstrates availability fallback without consuming provider quota or waiting for a real outage.

## Cost analysis

For these three calls, Nemotron used **1,387 total tokens** (176 prompt and 1,211 completion). Gemma used **366 total tokens** (153 prompt and 213 completion). The NVIDIA prototype endpoint did not expose a verified billable rate for this account, so multiplying tokens by an assumed public price would be misleading. The defensible comparison is therefore:

- NVIDIA: provider-hosted compute, no verified charge observed for this prototype account, network required, token usage logged for later repricing.
- Gemma: no per-request API fee, compute and energy borne by the Mac, private/offline path available, and no claim that hardware or electricity is free.
- Routing implication: local is financially and privacy-appropriate for short/private/deterministic work; cloud is worth the provider dependency and higher token use for deeper reasoning where its output quality materially improves the result.

## Conclusion

The routing decisions were correct for all three task types. Gemma was sufficient and token-efficient for deterministic extraction and preserves the privacy boundary for email content, even though its cold email response was slow and less complete. Nemotron produced the strongest safety summary and reasoning comparison, but required an adequate completion budget. The router's task-aware policy therefore reflects observed quality, latency, privacy, availability, and cost trade-offs rather than a fixed preference for either provider.
