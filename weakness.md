# Project Weaknesses

## State / persistence
- **All state in memory** (`USERS`, `TOKENS`, `SUCCESS`, `FAIL`). Process restart = every account + session gone, counters reset. No DB, no file. `app.py:11-16`.
- **No multi-worker safety.** Dicts + `global` counters race under threads/gunicorn workers. Run >1 worker → each worker has its own `USERS`/`TOKENS`, login lands on wrong worker, auth fails randomly. `count_request` increment also not atomic.

## Auth
- **Tokens never expire.** No TTL, no refresh. Once issued, valid until restart. `app.py:102`.
- **Logout deletes only one token.** User can hold many tokens (each login mints new). No global revoke.
- **No rate limiting** on `/login` → brute-force open.
- **No HTTPS / secure transport** assumed; bearer tokens sent over plain HTTP.

## Classifier endpoint
- ~~No file-size limit~~ — fixed: `MAX_CONTENT_LENGTH = 50MB`, 413 returned as spec-shaped JSON.
- **Format check by filename suffix only** (`.png`/`.jpeg`). `.jpg` rejected (per spec wording); misnamed file passes suffix then maybe fails decode. Weak validation.
- **Model loads in request (lazy).** First user still eats multi-second latency, but double-load race fixed (double-checked lock in `classifier._ensure_loaded`).
- ~~Exception text leaked to client~~ — fixed: generic message, details logged server-side only.

## Metrics
- `/status` excluded from counts, so its failures (401) are invisible. Counter semantics arbitrary; lost on restart.

## Ops / deploy
- **`app.run(host=0.0.0.0)`** = Flask dev server, single-threaded, not for prod. No gunicorn/uvicorn. `app.py:173`.
- **No logging, no healthcheck** in compose, no restart policy, no resource limits.
- **ONNX model committed to repo** (`.onnx` + `.onnx.data`) — large binaries in git.

## Repo hygiene
- `__pycache__/`, `.pytest_cache/`, `.venv/` present in tree — `.gitignore` covers them, none tracked.
- `HW1_ID1_ID2_ID3.txt` / `interop_tests/test_interop_ID1_ID2_ID3.py` placeholder IDs unfilled — **must rename with real student IDs before submission**.

## Top risks
1. In-memory state + multi-worker race (correctness) — mitigated by `-w 1`, but inherent to design.
2. No rate limiting on `/login` (brute force).
