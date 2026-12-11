"""Authentication, password hashing, and Back-Office RBAC helpers."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Any

from fastapi import HTTPException, Request, status

from app import config
from app.database import get_connection


def hash_password(password: str, salt: str | None = None) -> str:
    """Hash a password using PBKDF2-HMAC-SHA256 with a random salt."""
    used_salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), used_salt.encode("utf-8"), 120_000)
    return f"{used_salt}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored PBKDF2 hash."""
    if "$" not in stored_hash:
        return False
    salt, _ = stored_hash.split("$", 1)
    expected = hash_password(password, salt)
    return hmac.compare_digest(expected, stored_hash)


def sign_session_token(user: dict[str, Any]) -> str:
    """Create an HMAC-SHA256 signed session token."""
    payload = {
        "uid": user["id"],
        "name": user["name"],
        "email": user["email"],
        "role": user["role"],
        "exp": int(time.time()) + config.SESSION_MAX_AGE_SECONDS,
    }
    encoded = base64.urlsafe_b64encode(json.dumps(payload).encode("utf-8")).decode("ascii")
    sig = hmac.new(config.SECRET_KEY.encode("utf-8"), encoded.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{encoded}.{sig}"


def verify_session_token(token: str | None) -> dict[str, Any] | None:
    """Validate an HMAC-SHA256 session token and return its payload if active."""
    if not token or "." not in token:
        return None
    encoded, sig = token.split(".", 1)
    expected_sig = hmac.new(
        config.SECRET_KEY.encode("utf-8"), encoded.encode("ascii"), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(sig, expected_sig):
        return None
    try:
        payload = json.loads(base64.urlsafe_b64decode(encoded.encode("ascii")).decode("utf-8"))
    except Exception:
        return None
    if payload.get("exp", 0) < int(time.time()):
        return None
    return payload


def get_current_user(request: Request) -> dict[str, Any] | None:
    """Extract authenticated Back-Office user from cookie, if present and valid."""
    token = request.cookies.get(config.SESSION_COOKIE_NAME)
    payload = verify_session_token(token)
    if not payload:
        return None
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT id, name, email, role, is_active FROM users WHERE id = ? AND is_active = 1",
            (payload["uid"],),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def require_roles(*allowed_roles: str):
    """Dependency factory enforcing Back-Office RBAC."""

    def _dependency(request: Request) -> dict[str, Any]:
        user = get_current_user(request)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Autentikasi Back-Office diperlukan.",
            )
        if allowed_roles and user["role"] not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Akses ditolak untuk peran pengguna saat ini.",
            )
        return user

    return _dependency
