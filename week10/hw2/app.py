import os
import time
import re
import jwt
from functools import wraps
from flask import Flask, request, jsonify, g
from flask_talisman import Talisman
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

app = Flask(__name__)

JWT_SECRET = os.environ.get("JWT_SECRET", "super-secret-access-key-2026")
REFRESH_SECRET = os.environ.get("REFRESH_SECRET", "super-secret-refresh-key-2026")

# Security Headers qua Flask-Talisman
Talisman(
    app,
    force_https=False,  # Đặt True ở Production khi có SSL/TLS
    content_security_policy={"default-src": "'none'"}
)

# Rate Limiting qua Flask-Limiter
def client_key():
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        try:
            payload = jwt.decode(auth[7:], JWT_SECRET, algorithms=["HS256"])
            return f"u:{payload.get('sub')}"
        except Exception:
            pass
    return f"ip:{get_remote_address()}"

limiter = Limiter(
    client_key,
    app=app,
    default_limits=["200 per day", "50 per hour"],
    storage_uri="memory://"
)

USERS_DB = {
    "user1@vnu.edu.vn": {
        "id": "u_001",
        "password": "Password123!",
        "scopes": ["posts:read"]
    },
    "user2@vnu.edu.vn": {
        "id": "u_002",
        "password": "Password123!",
        "scopes": [""]
    }
}

POSTS_DB = {
    "p_101": {
        "id": "p_101",
        "content": "Bài viết công khai của User 1",
        "authorId": "u_001",
        "is_private": False
    },
    "p_102": {
        "id": "p_102",
        "content": "Bài viết riêng tư của User 1",
        "authorId": "u_001",
        "is_private": True
    }
}

EMAIL_REGEX = r"^[\w\.-]+@[\w\.-]+\.\w+$"

# Middleware kiểm tra JWT & Authorization Scope
def require_auth(required_scopes=None):
    if required_scopes is None:
        required_scopes = []
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            auth_header = request.headers.get("Authorization", "")
            if not auth_header.startswith("Bearer "):
                return jsonify({"error": "Missing or invalid token format"}), 401
            
            token = auth_header[7:]
            try:
                payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
            except jwt.ExpiredSignatureError:
                return jsonify({"error": "Access token expired"}), 401
            except jwt.PyJWTError:
                return jsonify({"error": "Invalid access token"}), 401

            # Kiểm tra Scope (AuthZ)
            user_scopes = payload.get("scopes", [])
            for scope in required_scopes:
                if scope not in user_scopes:
                    return jsonify({"error": f"Missing required scope: '{scope}'"}), 403

            g.user_id = payload.get("sub")
            g.user_scopes = user_scopes
            return f(*args, **kwargs)
        return wrapper
    return decorator

@app.post("/auth/login")
@limiter.limit("5 per minute")
def login():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify({"error": "Invalid JSON payload"}), 400

    email = body.get("email")
    password = body.get("password")

    # Input Validation
    if not email or not password or not isinstance(email, str) or not isinstance(password, str):
        return jsonify({"error": "Missing required fields: email and password"}), 400

    if not re.match(EMAIL_REGEX, email):
        return jsonify({"error": "Invalid email format"}), 400

    # AuthN Check
    user = USERS_DB.get(email)
    if not user or user["password"] != password:
        return jsonify({"error": "Invalid email or password"}), 401

    now = int(time.time())
    access_payload = {
        "sub": user["id"],
        "scopes": user["scopes"],
        "iat": now,
        "exp": now + 900  # Hạn 15 phút
    }
    refresh_payload = {
        "sub": user["id"],
        "type": "refresh",
        "iat": now,
        "exp": now + (86400 * 30)  # Hạn 30 ngày
    }

    access_token = jwt.encode(access_payload, JWT_SECRET, algorithm="HS256")
    refresh_token = jwt.encode(refresh_payload, REFRESH_SECRET, algorithm="HS256")

    return jsonify({
        "accessToken": access_token,
        "refreshToken": refresh_token
    }), 200

@app.post("/auth/refresh")
@limiter.limit("5 per minute")
def refresh():
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        return jsonify({"error": "Missing refresh token in Authorization header"}), 400

    token = auth_header[7:]
    try:
        payload = jwt.decode(token, REFRESH_SECRET, algorithms=["HS256"])
        if payload.get("type") != "refresh":
            return jsonify({"error": "Invalid token type"}), 401
    except jwt.ExpiredSignatureError:
        return jsonify({"error": "Refresh token expired"}), 401
    except jwt.PyJWTError:
        return jsonify({"error": "Invalid refresh token"}), 401

    user_id = payload.get("sub")
    user = next((u for u in USERS_DB.values() if u["id"] == user_id), None)
    if not user:
        return jsonify({"error": "User no longer exists"}), 401

    now = int(time.time())
    new_access_payload = {
        "sub": user_id,
        "scopes": user["scopes"],
        "iat": now,
        "exp": now + 900
    }
    new_access_token = jwt.encode(new_access_payload, JWT_SECRET, algorithm="HS256")

    return jsonify({"accessToken": new_access_token}), 200

@app.get("/posts/<id>")
@limiter.limit("20 per minute")
@require_auth(required_scopes=["posts:read"])
def get_post(id):
    post = POSTS_DB.get(id)
    if not post:
        return jsonify({"error": "Post not found"}), 404

    # LỚP BẢO VỆ 4: Chống BOLA (Broken Object Level Authorization - OWASP API1)
    if post["is_private"] and post["authorId"] != g.user_id:
        return jsonify({"error": "Forbidden: You do not have permission to access this private post (BOLA breach)"}), 403

    return jsonify({
        "id": post["id"],
        "content": post["content"],
        "authorId": post["authorId"]
    }), 200

@app.errorhandler(429)
def ratelimit_handler(e):
    return jsonify({"error": "Rate limit exceeded. Too many requests."}), 429

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)