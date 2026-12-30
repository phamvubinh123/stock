"""Market data routes: fundamental (Buffett), technical (OHLCV + indicators), latest price."""

import asyncio
import logging
from fastapi import APIRouter, HTTPException, Query

from backend.services.fundamental import fetch_fundamental_sync
from backend.services.market_cache import cache_clear_ticker
from backend.services.technical import compute_technical_sync, get_latest_price_vnd
from backend.utils import normalize_ticker, ok, rate_limit_response

log = logging.getLogger("stock-hub.market")
router = APIRouter(prefix="/api/market", tags=["market"])


@router.get("/fundamental/{ticker}")
async def get_fundamental(
    ticker: str,
    period: str = Query("year"),
    n: int = Query(5, ge=3, le=10),
    refresh: bool = Query(False),
):
    t = normalize_ticker(ticker)
    if len(t) < 2:
        raise HTTPException(400, "Mã cổ phiếu không hợp lệ")
    loop = asyncio.get_event_loop()
    try:
        data = await loop.run_in_executor(None, fetch_fundamental_sync, t, period, n, refresh)
        return ok(data)
    except HTTPException:
        raise
    except BaseException as e:
        rl = rate_limit_response(str(e))
        if rl:
            return rl
        log.error(f"fundamental {t} error: {e}")
        raise HTTPException(500, f"Lỗi tải BCTC {t}: {e}")


@router.get("/technical/{ticker}")
async def get_technical(
    ticker: str,
    period: int = Query(120, ge=30, le=365),
    refresh: bool = Query(False),
):
    t = normalize_ticker(ticker)
    if len(t) < 2:
        raise HTTPException(400, "Mã cổ phiếu không hợp lệ")
    loop = asyncio.get_event_loop()
    try:
        data = await loop.run_in_executor(None, compute_technical_sync, t, period, refresh)
        return ok(data)
    except HTTPException:
        raise
    except BaseException as e:
        rl = rate_limit_response(str(e))
        if rl:
            return rl
        log.error(f"technical {t} error: {e}")
        raise HTTPException(500, f"Lỗi tải kỹ thuật {t}: {e}")


@router.get("/price/{ticker}")
async def get_price(ticker: str, refresh: bool = Query(False)):
    t = normalize_ticker(ticker)
    loop = asyncio.get_event_loop()
    price_vnd = await loop.run_in_executor(None, get_latest_price_vnd, t, refresh)
    return ok({"ticker": t, "price_vnd": price_vnd, "price_k": round(price_vnd / 1000, 2) if price_vnd else 0})


@router.post("/cache/clear/{ticker}")
def clear_cache(ticker: str):
    t = normalize_ticker(ticker)
    cache_clear_ticker(t)
    return ok({"cleared": t})
