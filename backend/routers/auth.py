"""Authentication routes (PIN-based, compatible with legacy users/sessions tables)."""

from fastapi import APIRouter, Body, HTTPException, Request

from backend.auth import create_session, extract_token, get_optional_user, revoke_session
from backend.config import SESSION_DAYS
from backend.db import db_exec
from backend.utils import ok

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register")
async def register(body: dict = Body(...)):
    username = (body.get("username") or "").strip().lower()
    pin = str(body.get("pin") or "").strip()
    if len(username) < 2:
        raise HTTPException(400, "Username tối thiểu 2 ký tự")
    if not pin.isdigit() or len(pin) != 4:
        raise HTTPException(400, "PIN phải là 4 chữ số")

    exists = db_exec("SELECT username FROM users WHERE username = %s", (username,), fetch="one")
    if exists:
        raise HTTPException(409, "Username đã tồn tại")

    db_exec("INSERT INTO users (username, pin) VALUES (%s, %s)", (username, pin))
    token = create_session(username)
    resp = ok({"ok": True, "username": username, "token": token})
    resp.set_cookie("sa_token", token, httponly=True, samesite="lax", max_age=86400 * SESSION_DAYS)
    return resp


@router.post("/login")
async def login(body: dict = Body(...)):
    username = (body.get("username") or "").strip().lower()
    pin = str(body.get("pin") or "").strip()
    row = db_exec("SELECT username, pin FROM users WHERE username = %s", (username,), fetch="one")
    if not row or str(row["pin"]) != pin:
        raise HTTPException(401, "Username hoặc PIN không đúng")

    token = create_session(username)
    resp = ok({"ok": True, "username": username, "token": token})
    resp.set_cookie("sa_token", token, httponly=True, samesite="lax", max_age=86400 * SESSION_DAYS)
    return resp


@router.post("/logout")
async def logout(request: Request):
    revoke_session(extract_token(request))
    resp = ok({"ok": True})
    resp.delete_cookie("sa_token")
    return resp


@router.get("/me")
async def me(request: Request):
    user = get_optional_user(request)
    return ok({"ok": bool(user), "username": user})
