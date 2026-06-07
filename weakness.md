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
- **No file-size limit.** No `MAX_CONTENT_LENGTH`. Large upload = OOM / DoS. `app.py:150`.
- **Format check by filename suffix only** (`.png`/`.jpeg`). `.jpg` rejected; misnamed file passes suffix then maybe fails decode. Weak validation.
- **Model loads in request (lazy).** First user eats multi-second latency; concurrent first requests double-load model (no lock). `classifier.py:52`.
- **Exception text leaked to client** via `f"Classification failed: {e}"`. `app.py:167`.

## Metrics
- `/status` excluded from counts, so its failures (401) are invisible. Counter semantics arbitrary; lost on restart.

## Ops / deploy
- **`app.run(host=0.0.0.0)`** = Flask dev server, single-threaded, not for prod. No gunicorn/uvicorn. `app.py:173`.
- **No logging, no healthcheck** in compose, no restart policy, no resource limits.
- **ONNX model committed to repo** (`.onnx` + `.onnx.data`) — large binaries in git.

## Repo hygiene
- `__pycache__/`, `.pytest_cache/`, `.venv/` present in tree — confirm `.gitignore` covers them.
- `HW1_ID1_ID2_ID3.txt` / `test_interop_ID1_ID2_ID3.py` placeholder IDs unfilled.

## Top risks
1. In-memory state + multi-worker race (correctness).
2. No upload size limit (DoS).
