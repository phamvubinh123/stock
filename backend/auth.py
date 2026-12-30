"""Session and PIN authentication helpers (backward-compatible with existing users table)."""

import datetime
import secrets
from typing import Optional
from fastapi import HTTPException, Request

from backend.config import SESSION_DAYS
from backend.db import db_exec

_sessions_mem: dict[str, str] = {}


def create_session(username: str) -> str:
    token = secrets.token_hex(24)
    _sessions_mem[token] = username
    expires = datetime.datetime.utcnow() + datetime.timedelta(days=SESSION_DAYS)
    db_exec(
        """INSERT INTO sessions (token, username, expires_at)
           VALUES (%s, %s, %s)
           ON CONFLICT (token) DO UPDATE SET expires_at = EXCLUDED.expires_at""",
        (token, username, expires.isoformat(sep=" ", timespec="seconds")),
    )
    return token


def revoke_session(token: str):
    if not token:
        return
    _sessions_mem.pop(token, None)
    db_exec("DELETE FROM sessions WHERE token = %s", (token,))


def extract_token(request: Request) -> str:
    return (
        request.cookies.get("sa_token")
        or request.headers.get("X-Token")
        or request.headers.get("Authorization", "").removeprefix("Bearer ").strip()
        or ""
    )


def get_optional_user(request: Request) -> Optional[str]:
    token = extract_token(request)
    if not token:
        return None
    if token in _sessions_mem:
        return _sessions_mem[token]
    row = db_exec(
        "SELECT username, expires_at FROM sessions WHERE token = %s",
        (token,),
        fetch="one",
    )
    if not row:
        return None
    exp = row["expires_at"]
    if isinstance(exp, str):
        try:
            exp_dt = datetime.datetime.fromisoformat(exp.replace("Z", ""))
            if exp_dt < datetime.datetime.utcnow():
                return None
        except ValueError:
            pass
    elif isinstance(exp, datetime.datetime):
        if exp.replace(tzinfo=None) < datetime.datetime.utcnow():
            return None
    _sessions_mem[token] = row["username"]
    return row["username"]


def get_current_user(request: Request) -> str:
    user = get_optional_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Chưa đăng nhập")
    return user
