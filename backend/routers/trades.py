"""Trading Journal & Portfolio Overview routes."""

import asyncio
import datetime
from typing import Optional
from fastapi import APIRouter, Body, HTTPException, Query, Request

from backend.auth import get_current_user
from backend.db import db_exec
from backend.services.portfolio import compute_portfolio_from_trades
from backend.services.technical import get_latest_price_vnd
from backend.utils import normalize_ticker, ok

router = APIRouter(tags=["trades"])


@router.get("/api/trades")
def list_trades(
    request: Request,
    ticker: Optional[str] = Query(None),
    side: Optional[str] = Query(None),
):
    u = get_current_user(request)
    sql = "SELECT id, ticker, side, shares, price, fee, tax, trade_date, strategy, reason, lesson, created_at FROM trades WHERE username = %s"
    params: list = [u]
    if ticker:
        sql += " AND ticker = %s"
        params.append(normalize_ticker(ticker))
    if side and side.upper() in {"BUY", "SELL", "DIVIDEND"}:
        sql += " AND side = %s"
        params.append(side.upper())
    sql += " ORDER BY COALESCE(trade_date, '1970-01-01') DESC, id DESC"
    rows = db_exec(sql, tuple(params), fetch="all") or []
    return ok({"trades": rows})


@router.post("/api/trades")
def create_trade(request: Request, body: dict = Body(...)):
    u = get_current_user(request)
    ticker = normalize_ticker(body.get("ticker", ""))
    side = (body.get("side") or "BUY").strip().upper()
    if len(ticker) < 2:
        raise HTTPException(400, "Mã cổ phiếu không hợp lệ")
    if side not in {"BUY", "SELL", "DIVIDEND"}:
        raise HTTPException(400, "Loại lệnh phải là BUY, SELL hoặc DIVIDEND")

    shares = float(body.get("shares") or 0)
    price = float(body.get("price") or 0)
    if shares <= 0 or price < 0:
        raise HTTPException(400, "Khối lượng phải > 0 và giá phải ≥ 0")

    fee = float(body.get("fee") or 0)
    tax = float(body.get("tax") or 0)
    trade_date = (body.get("trade_date") or str(datetime.date.today())).strip()
    strategy = (body.get("strategy") or "long_term").strip()
    reason = (body.get("reason") or "").strip()
    lesson = (body.get("lesson") or "").strip()

    db_exec(
        """INSERT INTO trades (username, ticker, side, shares, price, fee, tax, trade_date, strategy, reason, lesson)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
        (u, ticker, side, shares, price, fee, tax, trade_date, strategy, reason, lesson),
    )

    # Auto-upsert company into tracking list and update holding status
    status = "holding" if side == "BUY" else "watching"
    db_exec(
        """INSERT INTO companies (username, ticker, status)
           VALUES (%s, %s, %s)
           ON CONFLICT (username, ticker) DO UPDATE SET
             status = CASE WHEN %s = 'BUY' THEN 'holding' ELSE companies.status END,
             updated_at = NOW()""",
        (u, ticker, status, side),
    )
    return ok({"ok": True, "ticker": ticker, "side": side})


@router.put("/api/trades/{trade_id}")
def update_trade(trade_id: int, request: Request, body: dict = Body(...)):
    u = get_current_user(request)
    allowed = ["side", "shares", "price", "fee", "tax", "trade_date", "strategy", "reason", "lesson"]
    fields, vals = [], []
    for col in allowed:
        if col in body and body[col] is not None:
            fields.append(f"{col} = %s")
            vals.append(body[col])
    if not fields:
        raise HTTPException(400, "Không có trường cần cập nhật")
    vals.extend([trade_id, u])
    db_exec(f"UPDATE trades SET {', '.join(fields)} WHERE id = %s AND username = %s", tuple(vals))
    return ok({"ok": True, "id": trade_id})


@router.delete("/api/trades/{trade_id}")
def delete_trade(trade_id: int, request: Request):
    u = get_current_user(request)
    db_exec("DELETE FROM trades WHERE id = %s AND username = %s", (trade_id, u))
    return ok({"deleted": trade_id})


@router.get("/api/portfolio/overview")
async def portfolio_overview(request: Request, refresh_prices: bool = Query(False)):
    u = get_current_user(request)
    base = compute_portfolio_from_trades(u)
    tickers = [h["ticker"] for h in base["holdings"]]

    price_map: dict[str, float] = {}
    if tickers:
        loop = asyncio.get_event_loop()
        for t in tickers:
            price_map[t] = await loop.run_in_executor(None, get_latest_price_vnd, t, refresh_prices)

    result = compute_portfolio_from_trades(u, price_map=price_map)
    return ok(result)
