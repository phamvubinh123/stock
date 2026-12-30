"""Tools & Alerts routes: average price calculator, dao hang calculator, price/RSI alerts."""

import datetime
import json
from fastapi import APIRouter, Body, HTTPException, Request

from backend.auth import get_current_user
from backend.db import db_exec, parse_json_col
from backend.utils import SafeEncoder, normalize_ticker, ok

router = APIRouter(tags=["tools"])


@router.post("/api/calc/avg-price")
def calc_avg_price(request: Request, body: dict = Body(...)):
    u = get_current_user(request)
    ticker = normalize_ticker(body.get("ticker", ""))
    cur_shares = float(body.get("cur_shares") or 0)
    cur_price = float(body.get("cur_price") or 0)
    add_shares = float(body.get("add_shares") or 0)
    add_price = float(body.get("add_price") or 0)
    fee_pct = float(body.get("fee_pct") if body.get("fee_pct") not in (None, "") else 0.15) / 100.0

    if cur_shares < 0 or add_shares <= 0 or add_price <= 0:
        raise HTTPException(400, "Dữ liệu đầu vào không hợp lệ")

    old_cost = cur_shares * cur_price
    add_cost = add_shares * add_price * (1 + fee_pct)
    total_shares = cur_shares + add_shares
    new_avg = (old_cost + add_cost) / total_shares if total_shares > 0 else 0

    result = {
        "type": "avg_price",
        "ticker": ticker,
        "cur_shares": cur_shares,
        "cur_price": cur_price,
        "add_shares": add_shares,
        "add_price": add_price,
        "total_shares": round(total_shares, 2),
        "new_avg_price": round(new_avg, 0),
        "total_cost": round(old_cost + add_cost, 0),
        "diff_pct": round((new_avg - cur_price) / cur_price * 100, 2) if cur_price > 0 else 0,
    }
    entry_id = str(int(datetime.datetime.now().timestamp() * 1000))
    db_exec(
        "INSERT INTO calc_history (id, username, type, data) VALUES (%s, %s, %s, %s::jsonb)",
        (entry_id, u, "avg_price", json.dumps(result, cls=SafeEncoder, ensure_ascii=False)),
    )
    return ok({"id": entry_id, **result})


@router.post("/api/calc/dao-hang")
def calc_dao_hang(request: Request, body: dict = Body(...)):
    u = get_current_user(request)
    ticker = normalize_ticker(body.get("ticker", ""))
    shares = float(body.get("shares") or 0)
    avg_price = float(body.get("avg_price") or 0)
    sell_price = float(body.get("sell_price") or 0)
    rebuy_price = float(body.get("rebuy_price") or 0)
    fee_pct = float(body.get("fee_pct") if body.get("fee_pct") not in (None, "") else 0.15) / 100.0
    tax_pct = float(body.get("tax_pct") if body.get("tax_pct") not in (None, "") else 0.10) / 100.0

    if shares <= 0 or sell_price <= 0 or rebuy_price <= 0:
        raise HTTPException(400, "Dữ liệu đầu vào không hợp lệ")

    sell_net = shares * sell_price * (1 - fee_pct - tax_pct)
    rebuy_cost = shares * rebuy_price * (1 + fee_pct)
    net_gain = sell_net - rebuy_cost
    new_avg = avg_price - (net_gain / shares) if avg_price > 0 else rebuy_price

    result = {
        "type": "dao_hang",
        "ticker": ticker,
        "shares": shares,
        "avg_price": avg_price,
        "sell_price": sell_price,
        "rebuy_price": rebuy_price,
        "sell_net": round(sell_net, 0),
        "rebuy_cost": round(rebuy_cost, 0),
        "net_gain": round(net_gain, 0),
        "new_avg_price": round(new_avg, 0),
    }
    entry_id = str(int(datetime.datetime.now().timestamp() * 1000))
    db_exec(
        "INSERT INTO calc_history (id, username, type, data) VALUES (%s, %s, %s, %s::jsonb)",
        (entry_id, u, "dao_hang", json.dumps(result, cls=SafeEncoder, ensure_ascii=False)),
    )
    return ok({"id": entry_id, **result})


@router.get("/api/calc/history")
def get_calc_history(request: Request):
    u = get_current_user(request)
    rows = db_exec(
        "SELECT id, type, data, created_at FROM calc_history WHERE username = %s ORDER BY created_at DESC LIMIT 30",
        (u,),
        fetch="all",
    ) or []
    items = []
    for r in rows:
        d = parse_json_col(r.get("data"), {})
        items.append({"id": r["id"], "type": r["type"], "created_at": str(r["created_at"]), **d})
    return ok({"history": items})


@router.delete("/api/calc/history/{entry_id}")
def delete_calc_history(entry_id: str, request: Request):
    u = get_current_user(request)
    db_exec("DELETE FROM calc_history WHERE id = %s AND username = %s", (entry_id, u))
    return ok({"deleted": entry_id})


# ── Alerts ───────────────────────────────────────────────────────────────────
VALID_ALERT_TYPES = {"price_above", "price_below", "rsi_oversold", "rsi_overbought"}


@router.get("/api/alerts")
def list_alerts(request: Request):
    u = get_current_user(request)
    rows = db_exec(
        "SELECT id, ticker, type, value, active, triggered_at, created_at FROM alerts WHERE username = %s ORDER BY created_at DESC",
        (u,),
        fetch="all",
    ) or []
    return ok({"alerts": rows})


@router.post("/api/alerts")
def create_alert(request: Request, body: dict = Body(...)):
    u = get_current_user(request)
    ticker = normalize_ticker(body.get("ticker", ""))
    atype = (body.get("type") or "").strip()
    value = float(body.get("value") or 0)
    if len(ticker) < 2 or atype not in VALID_ALERT_TYPES:
        raise HTTPException(400, "Mã cổ phiếu hoặc loại cảnh báo không hợp lệ")
    alert_id = str(int(datetime.datetime.now().timestamp() * 1000))
    db_exec(
        "INSERT INTO alerts (id, username, ticker, type, value) VALUES (%s, %s, %s, %s, %s)",
        (alert_id, u, ticker, atype, value),
    )
    return ok({"id": alert_id, "ticker": ticker, "type": atype, "value": value})


@router.delete("/api/alerts/{alert_id}")
def delete_alert(alert_id: str, request: Request):
    u = get_current_user(request)
    db_exec("DELETE FROM alerts WHERE id = %s AND username = %s", (alert_id, u))
    return ok({"deleted": alert_id})
