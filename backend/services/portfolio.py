"""Portfolio & trading journal calculation engine derived from the single `trades` ledger."""

from collections import defaultdict
from typing import Any

from backend.db import db_exec


def compute_portfolio_from_trades(username: str, price_map: dict[str, float] | None = None) -> dict[str, Any]:
    """
    Compute current holdings, average cost basis (weighted average),
    realized P&L (from SELL + DIVIDEND), unrealized P&L, and win rate from `trades`.
    All prices are in full VND (e.g., 84500 = 84,500 VND/share).
    """
    price_map = price_map or {}
    rows = db_exec(
        """SELECT id, ticker, side, shares, price, fee, tax, trade_date, strategy, reason, lesson, created_at
           FROM trades
           WHERE username = %s
           ORDER BY COALESCE(trade_date, '1970-01-01') ASC, id ASC""",
        (username,),
        fetch="all",
    ) or []

    state = defaultdict(lambda: {
        "shares": 0.0,
        "cost_basis": 0.0,
        "realized_pnl": 0.0,
        "dividends": 0.0,
        "total_fees": 0.0,
        "trade_count": 0,
        "wins": 0,
        "closed_sells": 0,
    })

    for r in rows:
        t = r["ticker"].upper()
        st = state[t]
        side = (r["side"] or "BUY").upper()
        shares = float(r["shares"] or 0)
        price = float(r["price"] or 0)
        fee = float(r["fee"] or 0)
        tax = float(r["tax"] or 0)

        st["trade_count"] += 1
        st["total_fees"] += fee + tax

        if side == "BUY":
            st["cost_basis"] += shares * price + fee
            st["shares"] += shares
        elif side == "SELL":
            if st["shares"] > 0:
                avg_cost = st["cost_basis"] / st["shares"]
                sell_qty = min(shares, st["shares"])
                proceeds = sell_qty * price - fee - tax
                cost_sold = sell_qty * avg_cost
                pnl = proceeds - cost_sold
                st["realized_pnl"] += pnl
                st["closed_sells"] += 1
                if pnl > 0:
                    st["wins"] += 1
                st["shares"] = max(0.0, st["shares"] - sell_qty)
                st["cost_basis"] = max(0.0, st["cost_basis"] - cost_sold)
            else:
                # Sell recorded without prior buy
                st["realized_pnl"] += shares * price - fee - tax
        elif side == "DIVIDEND":
            # Cash dividend: shares * price (or shares=1, price=total_cash)
            net_div = shares * price - tax
            st["dividends"] += net_div
            st["realized_pnl"] += net_div

    holdings = []
    total_cost = 0.0
    total_value = 0.0
    total_realized = 0.0
    total_dividends = 0.0
    total_wins = 0
    total_closed = 0

    for ticker, st in state.items():
        total_realized += st["realized_pnl"]
        total_dividends += st["dividends"]
        total_wins += st["wins"]
        total_closed += st["closed_sells"]

        if st["shares"] > 0.0001:
            avg_price = st["cost_basis"] / st["shares"]
            cur_price = float(price_map.get(ticker, 0.0))
            value = st["shares"] * cur_price if cur_price > 0 else st["cost_basis"]
            unrealized = (st["shares"] * cur_price - st["cost_basis"]) if cur_price > 0 else 0.0
            unrealized_pct = (unrealized / st["cost_basis"] * 100.0) if st["cost_basis"] > 0 and cur_price > 0 else 0.0
            total_cost += st["cost_basis"]
            total_value += value
            holdings.append({
                "ticker": ticker,
                "shares": round(st["shares"], 2),
                "avg_price": round(avg_price, 0),
                "cur_price": round(cur_price, 0),
                "cost": round(st["cost_basis"], 0),
                "value": round(value, 0),
                "unrealized_pnl": round(unrealized, 0),
                "unrealized_pnl_pct": round(unrealized_pct, 2),
                "realized_pnl": round(st["realized_pnl"], 0),
                "dividends": round(st["dividends"], 0),
                "trade_count": st["trade_count"],
            })

    for h in holdings:
        h["weight"] = round(h["value"] / total_value * 100.0, 1) if total_value > 0 else 0.0
    holdings.sort(key=lambda x: x["value"], reverse=True)

    total_unrealized = sum(h["unrealized_pnl"] for h in holdings)
    total_unrealized_pct = (total_unrealized / total_cost * 100.0) if total_cost > 0 else 0.0
    win_rate = round(total_wins / total_closed * 100.0, 1) if total_closed > 0 else None

    return {
        "holdings": holdings,
        "summary": {
            "total_cost": round(total_cost, 0),
            "total_value": round(total_value, 0),
            "unrealized_pnl": round(total_unrealized, 0),
            "unrealized_pnl_pct": round(total_unrealized_pct, 2),
            "realized_pnl": round(total_realized, 0),
            "total_pnl": round(total_unrealized + total_realized, 0),
            "total_dividends": round(total_dividends, 0),
            "win_rate": win_rate,
            "closed_sells": total_closed,
            "total_trades": len(rows),
        },
    }
