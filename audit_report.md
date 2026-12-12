# Pre-ship security and stability audit

**Status:** Audit findings were recorded before fixes. Fixes and local regression probes are now complete. No provider sites or browser automation were used.

| # | Area | Finding | Severity | Fixed | Test |
|---|------|---------|----------|-------|------|
| 1 | Session hijack | `/chat` used arbitrary client strings as session keys. It now accepts canonical UUIDv4 only; the client creates IDs using Web Crypto. A UUID remains a bearer token, so a stolen ID can still be reused. | 🟠 HIGH | Yes | `test_malformed_or_injected_session_ids_are_rejected`; chat flow tests |
| 2 | Session retention | Session state had no TTL or cap. Added one-hour idle expiry on chat access, a 10,000-session LRU cap, and a 40-message per-session history cap. | 🟠 HIGH | Yes | `test_session_ttl_evicts_all_session_state`; `test_session_cap_evicts_least_recently_used_state`; `test_chat_history_is_capped_per_session`; `test_1000_unique_sessions_stay_within_configured_cap` |
| 3 | Input length | Chat message had no length bound. Added a 1,000-character limit, a clear 400 for oversized requests, and a friendly response for blank messages. | 🟠 HIGH | Yes | `test_oversized_chat_message_is_rejected`; `test_empty_and_whitespace_messages_get_a_friendly_response` |
| 4 | Rate limit | Rate limiting trusted client-supplied `X-Forwarded-For`. It now uses the TCP peer by default; `TRUST_XFF=true` is an explicit opt-in for a trusted proxy that overwrites the header. | 🟠 HIGH | Yes | `test_fifteenth_request_rate_limit_ignores_spoofed_xff` |
| 5 | Timezone | Agent prompt used host-local date while deterministic travel parsing uses IST. Agent prompt now uses `Asia/Kolkata`. | 🟡 MEDIUM | Yes | `test_agent_prompt_uses_ist_calendar_date`; `test_kal_uses_the_ist_calendar_day_at_midnight_boundary` |
| 6 | Flight booking | A live Duffel key could be used for a client-confirmed “demo” order. `book_flight` now refuses keys outside the `duffel_test_` namespace before making requests. | 🔴 CRITICAL | Yes | `test_live_duffel_key_cannot_place_demo_flight_order`; `test_duffel_test_key_can_place_a_mocked_demo_order` |
| 7 | Chat XSS | No unsafe HTML rendering sink was identified; React JSX text interpolation escapes message text. No browser execution test was run because browser automation was prohibited. | ⚪ LOW (no vulnerability found) | N/A | `test_markup_in_chat_is_returned_as_plain_json_text`; static JSX scan |
| 8 | SQL/command injection | No `os.system`, subprocess, `eval`, `exec`, or dynamic SQL sink was identified in `api.py` or `core/travel_intent.py`. | ⚪ LOW (no vulnerability found) | N/A | Static source scan |
| 9 | Date/error handling | Invalid and impossible bus dates return 400 with a clear message; empty origin is rejected by FastAPI with 422. | ⚪ LOW (no defect found) | N/A | Local TestClient probes |

## Evidence references

- Session state and request handling: `api.py` (session dictionaries, `ChatRequest`, `/chat`).
- Rate-limit behavior: 10 requests/minute and 100/day per TCP-peer identity for chat, implemented with expiring timestamp deques; 20/hour for booking requests. A 15-request burst with distinct spoofed XFF values produced 10 successes followed by five 429s.
- Session growth probe: 1,000 local deterministic chat requests produced 1,000 tracked sessions. Process working set was 96.39 MB before and 101.38 MB after (+4.99 MB); the configured cap is 10,000 and idle state expires on subsequent chat access.
- Booking order path: `api.py` booking route; `core/tools.py` flight booking helper. The test-key path was exercised with mocked HTTP calls only.
- Timezone behavior: `core/agent.py` and `core/travel_intent.py` both use `ZoneInfo("Asia/Kolkata")` for travel dates.
- XSS rendering: `frontend/components/FloatingChat.tsx` renders message content as JSX text; no unsafe HTML APIs were found in frontend source.
- Invalid bus search dates returned 400; empty origin returned 422. `pyflakes` reported no unused imports in `core`, `api.py`, or the changed tests. The TODO scan found only two intentional local-search placeholder comments in `core/tools.py`; no debug prints were found in the requested paths.
- Final validation: 60 pytest tests passed (82 subtests); compileall, pyflakes, frontend lint, and frontend build passed.

The Duffel test-order regression uses mocked HTTP responses. No provider sites, Playwright, Selenium, or scraping were used.

No fixes have been applied yet; the report intentionally records the audit findings first.
