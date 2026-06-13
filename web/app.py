import secrets
import time

from flask import Flask, jsonify, request, send_from_directory
from werkzeug.exceptions import HTTPException
from werkzeug.security import check_password_hash, generate_password_hash

from classifier import classify, healthy

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # reject absurd uploads (413)

# --- In-memory state ---
USERS: dict[str, str] = {}   # username -> password_hash
TOKENS: dict[str, str] = {}  # token -> username
START_TIME = time.time()
SUCCESS = 0
FAIL = 0

COUNTED_ENDPOINTS = {"/register", "/login", "/logout", "/classifier"}


def json_error(status: int, message: str):
    return jsonify({"error": {"http_status": status, "message": message}}), status


def get_bearer_token() -> str | None:
    header = request.headers.get("Authorization", "")
    if header.startswith("Bearer "):
        return header[7:]
    return None


def require_auth():
    """Returns (username, None) or (None, error_response)."""
    token = get_bearer_token()
    if not token or token not in TOKENS:
        return None, json_error(401, "Missing or invalid token")
    return TOKENS[token], None


# The spec requires every error response to carry the JSON error body; without
# these handlers Flask emits HTML pages for 404/405/413 and uncaught exceptions.
@app.errorhandler(HTTPException)
def handle_http_exception(e):
    return json_error(e.code, e.description)


@app.errorhandler(Exception)
def handle_unexpected_error(e):
    app.logger.exception("Unhandled error")
    return json_error(500, "Internal server error")


@app.after_request
def count_request(response):
    global SUCCESS, FAIL
    if request.path in COUNTED_ENDPOINTS:
        if 200 <= response.status_code < 300:
            SUCCESS += 1
        else:
            FAIL += 1
    return response


# --- Frontend (not part of the API spec; serves the browser test page) ---

@app.route("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.route("/classify")
def classify_page():
    return send_from_directory(app.static_folder, "classify.html")


# --- Endpoints ---

@app.route("/register", methods=["POST", "GET", "PUT", "DELETE", "PATCH"], provide_automatic_options=False)
def register():
    if request.method != "POST":
        return json_error(405, "Method not allowed")

    data = request.get_json(silent=True)
    if not isinstance(data, dict) or "username" not in data or "password" not in data:
        return json_error(400, "Missing username or password")

    username = data["username"]
    password = data["password"]

    if not isinstance(username, str) or not isinstance(password, str) or not username or not password:
        return json_error(400, "username and password must be non-empty strings")

    if username in USERS:
        return json_error(409, "Username already exists")

    USERS[username] = generate_password_hash(password)
    return jsonify({"message": "User registered successfully"}), 201


@app.route("/login", methods=["POST", "GET", "PUT", "DELETE", "PATCH"], provide_automatic_options=False)
def login():
    if request.method != "POST":
        return json_error(405, "Method not allowed")

    data = request.get_json(silent=True)
    if not isinstance(data, dict) or "username" not in data or "password" not in data:
        return json_error(400, "Missing username or password")

    username = data["username"]
    password = data["password"]

    if not isinstance(username, str) or not isinstance(password, str) or not username or not password:
        return json_error(400, "username and password must be non-empty strings")

    if username not in USERS or not check_password_hash(USERS[username], password):
        return json_error(401, "Invalid username or password")

    token = secrets.token_urlsafe(32)
    TOKENS[token] = username
    return jsonify({"token": token}), 200


@app.route("/logout", methods=["POST", "GET", "PUT", "DELETE", "PATCH"], provide_automatic_options=False)
def logout():
    if request.method != "POST":
        return json_error(405, "Method not allowed")

    username, err = require_auth()
    if err:
        return err

    token = get_bearer_token()
    del TOKENS[token]
    return jsonify({"message": "Logged out successfully"}), 200


@app.route("/status", methods=["GET", "POST", "PUT", "DELETE", "PATCH"], provide_automatic_options=False)
def status():
    # /status is not in COUNTED_ENDPOINTS, so count_request() ignores it.
    if request.method != "GET":
        return json_error(405, "Method not allowed")

    _, err = require_auth()
    if err:
        return err

    return jsonify({
        "status": {
            "uptime": round(time.time() - START_TIME, 1),
            "processed": {"success": SUCCESS, "fail": FAIL},
            "health": "ok" if healthy() else "error",
            "api_version": 1,
        }
    }), 200


@app.route("/classifier", methods=["POST", "GET", "PUT", "DELETE", "PATCH"], provide_automatic_options=False)
def classifier():
    if request.method != "POST":
        return json_error(405, "Method not allowed")

    _, err = require_auth()
    if err:
        return err

    if "image" not in request.files:
        return json_error(400, "Missing image field")

    file = request.files["image"]
    filename = file.filename or ""
    if not (filename.endswith(".png") or filename.endswith(".jpeg")):
        return json_error(400, "Unsupported image format")

    try:
        from PIL import Image
        src = Image.open(file.stream)
        # Validate by decoded content, not filename suffix: the suffix is
        # attacker-controlled, so a GIF/BMP renamed .png would otherwise pass.
        if src.format not in ("PNG", "JPEG"):
            return json_error(400, "Unsupported image format")
        img = src.convert("RGB")
    except Exception:
        return json_error(400, "Unsupported image format")

    try:
        matches = classify(img)
    except Exception:
        app.logger.exception("Classification failed")
        return json_error(500, "Classification failed")

    return jsonify({"matches": matches}), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
