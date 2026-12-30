"""Company Hub routes: tracked companies, investment thesis, targets, and timeline notes."""

import datetime
import json
from typing import Optional
from fastapi import APIRouter, Body, HTTPException, Query, Request

from backend.auth import get_current_user
from backend.db import db_exec, parse_json_col
from backend.services.market_cache import cache_get
from backend.services.technical import detect_exchange
from backend.utils import normalize_ticker, ok

router = APIRouter(prefix="/api/companies", tags=["companies"])


def _format_company(row: dict) -> dict:
    ticker = row["ticker"].upper()
    cached_price = cache_get(f"price:{ticker}", "price")
    cached_fund = cache_get(f"fundamental:{ticker}:year:5", "fundamental")
    cached_tech = cache_get(f"technical:{ticker}:120", "technical")

    return {
        "ticker": ticker,
        "name": row.get("name") or "",
        "sector": row.get("sector") or "",
        "exchange": row.get("exchange") or detect_exchange(ticker),
        "status": row.get("status") or "watching",
        "target_buy": row.get("target_buy"),
        "target_sell": row.get("target_sell"),
        "stop_loss": row.get("stop_loss"),
        "thesis_md": row.get("thesis_md") or "",
        "tags": parse_json_col(row.get("tags"), []),
        "updated_at": str(row.get("updated_at") or ""),
        "snapshot": {
            "price_vnd": cached_price,
            "buffett_score": (cached_fund or {}).get("buffett", {}).get("score"),
            "roe": (cached_fund or {}).get("buffett", {}).get("key_metrics", {}).get("roe"),
            "pe": (cached_fund or {}).get("buffett", {}).get("key_metrics", {}).get("pe"),
            "ta_verdict": (cached_tech or {}).get("verdict"),
            "rsi": ((cached_tech or {}).get("latest") or {}).get("rsi"),
            "change_pct": ((cached_tech or {}).get("latest") or {}).get("change_pct"),
        },
    }


@router.get("")
def list_companies(request: Request, status: Optional[str] = Query(None)):
    u = get_current_user(request)
    if status and status in {"holding", "watching", "archived"}:
        rows = db_exec(
            "SELECT * FROM companies WHERE username = %s AND status = %s ORDER BY updated_at DESC, ticker ASC",
            (u, status),
            fetch="all",
        ) or []
    else:
        rows = db_exec(
            "SELECT * FROM companies WHERE username = %s ORDER BY CASE status WHEN 'holding' THEN 0 WHEN 'watching' THEN 1 ELSE 2 END, updated_at DESC, ticker ASC",
            (u,),
            fetch="all",
        ) or []
    return ok({"companies": [_format_company(r) for r in rows]})


@router.post("")
def upsert_company(request: Request, body: dict = Body(...)):
    u = get_current_user(request)
    ticker = normalize_ticker(body.get("ticker", ""))
    if len(ticker) < 2 or len(ticker) > 10:
        raise HTTPException(400, "Mã cổ phiếu không hợp lệ")

    name = (body.get("name") or "").strip()
    sector = (body.get("sector") or "").strip()
    exchange = (body.get("exchange") or detect_exchange(ticker)).strip().upper()
    status = body.get("status") or "watching"
    if status not in {"holding", "watching", "archived"}:
        status = "watching"
    target_buy = float(body["target_buy"]) if body.get("target_buy") not in (None, "") else None
    target_sell = float(body["target_sell"]) if body.get("target_sell") not in (None, "") else None
    stop_loss = float(body["stop_loss"]) if body.get("stop_loss") not in (None, "") else None
    thesis_md = body.get("thesis_md") if body.get("thesis_md") is not None else ""
    tags = body.get("tags") if isinstance(body.get("tags"), list) else []
    now_iso = datetime.datetime.utcnow().isoformat(sep=" ", timespec="seconds")

    db_exec(
        """INSERT INTO companies (username, ticker, name, sector, exchange, status, target_buy, target_sell, stop_loss, thesis_md, tags, updated_at)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s)
           ON CONFLICT (username, ticker) DO UPDATE SET
             name = COALESCE(NULLIF(EXCLUDED.name, ''), companies.name),
             sector = COALESCE(NULLIF(EXCLUDED.sector, ''), companies.sector),
             exchange = EXCLUDED.exchange,
             status = EXCLUDED.status,
             target_buy = EXCLUDED.target_buy,
             target_sell = EXCLUDED.target_sell,
             stop_loss = EXCLUDED.stop_loss,
             thesis_md = EXCLUDED.thesis_md,
             tags = EXCLUDED.tags,
             updated_at = EXCLUDED.updated_at""",
        (u, ticker, name, sector, exchange, status, target_buy, target_sell, stop_loss, thesis_md, json.dumps(tags, ensure_ascii=False), now_iso),
    )
    row = db_exec("SELECT * FROM companies WHERE username = %s AND ticker = %s", (u, ticker), fetch="one")
    return ok({"company": _format_company(row)})


@router.get("/{ticker}")
def get_company_detail(ticker: str, request: Request):
    u = get_current_user(request)
    t = normalize_ticker(ticker)
    row = db_exec("SELECT * FROM companies WHERE username = %s AND ticker = %s", (u, t), fetch="one")
    if not row:
        # Auto-return a lightweight profile even if not yet saved
        company = {
            "ticker": t,
            "name": "",
            "sector": "",
            "exchange": detect_exchange(t),
            "status": "watching",
            "target_buy": None,
            "target_sell": None,
            "stop_loss": None,
            "thesis_md": "",
            "tags": [],
            "saved": False,
        }
    else:
        company = {**_format_company(row), "saved": True}

    notes = db_exec(
        "SELECT id, ticker, title, content_md, category, created_at, updated_at FROM company_notes WHERE username = %s AND ticker = %s ORDER BY created_at DESC",
        (u, t),
        fetch="all",
    ) or []
    trades = db_exec(
        "SELECT id, ticker, side, shares, price, fee, tax, trade_date, strategy, reason, lesson, created_at FROM trades WHERE username = %s AND ticker = %s ORDER BY COALESCE(trade_date, '1970-01-01') DESC, id DESC",
        (u, t),
        fetch="all",
    ) or []
    return ok({"company": company, "notes": notes, "trades": trades})


@router.delete("/{ticker}")
def delete_company(ticker: str, request: Request):
    u = get_current_user(request)
    t = normalize_ticker(ticker)
    db_exec("DELETE FROM companies WHERE username = %s AND ticker = %s", (u, t))
    return ok({"deleted": t})


@router.post("/{ticker}/notes")
def create_note(ticker: str, request: Request, body: dict = Body(...)):
    u = get_current_user(request)
    t = normalize_ticker(ticker)
    title = (body.get("title") or "").strip()
    content_md = (body.get("content_md") or "").strip()
    category = (body.get("category") or "note").strip()
    if not title:
        raise HTTPException(400, "Tiêu đề ghi chú không được để trống")

    # Ensure company exists in tracking list
    db_exec(
        "INSERT INTO companies (username, ticker, status) VALUES (%s, %s, 'watching') ON CONFLICT (username, ticker) DO NOTHING",
        (u, t),
    )
    db_exec(
        "INSERT INTO company_notes (username, ticker, title, content_md, category) VALUES (%s, %s, %s, %s, %s)",
        (u, t, title, content_md, category),
    )
    notes = db_exec(
        "SELECT id, ticker, title, content_md, category, created_at, updated_at FROM company_notes WHERE username = %s AND ticker = %s ORDER BY created_at DESC",
        (u, t),
        fetch="all",
    ) or []
    return ok({"notes": notes})


@router.delete("/{ticker}/notes/{note_id}")
def delete_note(ticker: str, note_id: int, request: Request):
    u = get_current_user(request)
    t = normalize_ticker(ticker)
    db_exec("DELETE FROM company_notes WHERE id = %s AND username = %s AND ticker = %s", (note_id, u, t))
    return ok({"deleted": note_id})
