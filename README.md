# Image Classifier Web Service

A Flask REST API with token-based auth that classifies uploaded images using
MobileNetV3-Small (ImageNet, 1000 classes). The model runs via ONNX Runtime —
no PyTorch needed at runtime. A small browser frontend is bundled for manual
testing.

## Requirements

- Docker + Docker Compose (recommended), **or**
- Python 3.11+ for a local run

## Run with Docker (recommended)

```bash
docker compose up --build
```

Service is then available at <http://localhost:5000>.

- Web UI: <http://localhost:5000/> (register/login) and <http://localhost:5000/classify>
- API base: `http://localhost:5000`

Stop with `Ctrl+C`, or `docker compose down`.

## Run locally without Docker

```bash
cd web
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python app.py            # Flask dev server on :5000
```

For a production-style server (matches the Docker image):

```bash
gunicorn -w 1 -b 0.0.0.0:5000 --timeout 120 app:app
```

## API

All errors return JSON: `{"error": {"http_status": <int>, "message": <str>}}`.
Authenticated endpoints require header `Authorization: Bearer <token>`.

| Method | Endpoint      | Auth | Body                                  | Success            |
|--------|---------------|------|---------------------------------------|--------------------|
| POST   | `/register`   | no   | JSON `{username, password}`           | `201` registered   |
| POST   | `/login`      | no   | JSON `{username, password}`           | `200` `{token}`    |
| POST   | `/logout`     | yes  | —                                     | `200` logged out   |
| GET    | `/status`     | yes  | —                                     | `200` status obj   |
| POST   | `/classifier` | yes  | multipart `image` (`.png`/`.jpeg`)    | `200` `{matches}`  |

`/classifier` returns top-5 matches: `{"matches": [{"name": str, "score": float}, ...]}`.

`/status` returns uptime, processed success/fail counts, model health, api_version.

### Example

```bash
curl -X POST localhost:5000/register \
  -H 'Content-Type: application/json' \
  -d '{"username":"alice","password":"Password123!"}'

TOKEN=$(curl -s -X POST localhost:5000/login \
  -H 'Content-Type: application/json' \
  -d '{"username":"alice","password":"Password123!"}' | python -c 'import sys,json;print(json.load(sys.stdin)["token"])')

curl -X POST localhost:5000/classifier \
  -H "Authorization: Bearer $TOKEN" \
  -F 'image=@cat.png'
```

> Note: users and tokens are stored **in memory** — they reset whenever the
> server restarts.

## Tests

Tests hit a running server (default `http://localhost:5000`; override with
`SERVER_URL`). Start the service first, then:

```bash
pip install pytest requests pillow
pytest                                   # all tests
SERVER_URL=http://localhost:5000 pytest  # explicit target
```

## Regenerating the model (optional)

The ONNX model + labels are bundled in `web/`. Rebuild them only if needed:

```bash
cd web
uv run --with torch --with torchvision --with onnx \
    --index https://download.pytorch.org/whl/cpu export_model.py
```

## Layout

```
web/
  app.py              # Flask app: routes, auth, error handling
  classifier.py       # ONNX inference + preprocessing
  export_model.py     # one-time model export (torch -> onnx)
  static/             # browser frontend
  Dockerfile
  requirements.txt
tests/                # pytest API tests (run against live server)
docker-compose.yml
```
