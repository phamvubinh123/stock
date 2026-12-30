"""Technical analysis & price service: OHLCV, MA20/50, RSI, MACD, BB, Ichimoku, Fibonacci, candles."""

import datetime
import logging
from typing import Any

from fastapi import HTTPException

from backend.config import HNX_TICKERS
from backend.services.market_cache import cache_get, cache_set
from backend.utils import safe_float

log = logging.getLogger("stock-hub.technical")


def detect_exchange(ticker: str) -> str:
    return "HNX" if ticker.upper() in HNX_TICKERS else "HOSE"


def get_latest_price_vnd(ticker: str, force_refresh: bool = False) -> float:
    """Return latest closing price in full VND (e.g. 84500.0)."""
    ticker = ticker.upper().strip()
    cache_key = f"price:{ticker}"
    if not force_refresh:
        cached = cache_get(cache_key, "price")
        if cached is not None:
            return float(cached)
    try:
        from vnstock import Quote
        today = str(datetime.date.today())
        start = str(datetime.date.today() - datetime.timedelta(days=14))
        df = Quote(symbol=ticker, source="KBS").history(start=start, end=today)
        if df is not None and not df.empty:
            raw = safe_float(df["close"].iloc[-1])
            price_vnd = raw if raw > 1000 else raw * 1000.0
            if price_vnd > 0:
                cache_set(cache_key, ticker, "price", price_vnd)
            return price_vnd
    except Exception as e:
        log.warning(f"get_latest_price_vnd({ticker}) failed: {e}")
    return 0.0


def calc_ichimoku(df) -> dict:
    h, l, c = df["high"].astype(float), df["low"].astype(float), df["close"].astype(float)
    tenkan = (h.rolling(9).max() + l.rolling(9).min()) / 2
    kijun = (h.rolling(26).max() + l.rolling(26).min()) / 2
    sa = ((tenkan + kijun) / 2).shift(26)
    sb = ((h.rolling(52).max() + l.rolling(52).min()) / 2).shift(26)

    price = float(c.iloc[-1])
    sa_v = safe_float(sa.iloc[-1])
    sb_v = safe_float(sb.iloc[-1])
    cloud_top = max(sa_v, sb_v)
    cloud_bottom = min(sa_v, sb_v)

    if price > cloud_top:
        pos, signal = "TRÊN MÂY", "bullish"
    elif price < cloud_bottom:
        pos, signal = "DƯỚI MÂY", "bearish"
    else:
        pos, signal = "TRONG MÂY", "neutral"

    tk_cross = None
    if len(tenkan) > 1 and len(kijun) > 1:
        if tenkan.iloc[-2] < kijun.iloc[-2] and tenkan.iloc[-1] > kijun.iloc[-1]:
            tk_cross = "golden_cross"
        elif tenkan.iloc[-2] > kijun.iloc[-2] and tenkan.iloc[-1] < kijun.iloc[-1]:
            tk_cross = "dead_cross"

    return {
        "tenkan": round(safe_float(tenkan.iloc[-1]), 2),
        "kijun": round(safe_float(kijun.iloc[-1]), 2),
        "senkou_a": round(sa_v, 2),
        "senkou_b": round(sb_v, 2),
        "cloud_top": round(cloud_top, 2),
        "cloud_bottom": round(cloud_bottom, 2),
        "position": pos,
        "signal": signal,
        "tk_cross": tk_cross,
    }


def calc_fibonacci(df, lookback: int = 60) -> dict:
    recent = df.tail(lookback)
    high = float(recent["high"].max())
    low = float(recent["low"].min())
    diff = high - low
    price = float(df["close"].iloc[-1])
    levels = {
        "0.0": round(high, 2),
        "0.236": round(high - 0.236 * diff, 2),
        "0.382": round(high - 0.382 * diff, 2),
        "0.5": round(high - 0.5 * diff, 2),
        "0.618": round(high - 0.618 * diff, 2),
        "0.786": round(high - 0.786 * diff, 2),
        "1.0": round(low, 2),
    }
    sorted_lvl = sorted(levels.items(), key=lambda x: x[1], reverse=True)
    zone = None
    for i in range(len(sorted_lvl) - 1):
        ul, uv = sorted_lvl[i]
        ll, lv = sorted_lvl[i + 1]
        if lv <= price <= uv:
            zone = f"Fib {ll} ({lv:,.1f}) – {ul} ({uv:,.1f})"
            break
    return {"high": round(high, 2), "low": round(low, 2), "levels": levels, "current_zone": zone, "lookback_days": lookback}


def detect_candle_patterns(df) -> list[dict]:
    o, h, l, c = df["open"].astype(float), df["high"].astype(float), df["low"].astype(float), df["close"].astype(float)
    patterns = []
    for i in [-1, -2, -3]:
        if len(df) < abs(i):
            continue
        body = abs(c.iloc[i] - o.iloc[i])
        rng = h.iloc[i] - l.iloc[i]
        if rng == 0:
            continue
        if body / rng < 0.1:
            patterns.append({"name": "Doji", "type": "neutral", "meaning": "Thị trường do dự, có thể đảo chiều"})
        lo_sh = min(o.iloc[i], c.iloc[i]) - l.iloc[i]
        up_sh = h.iloc[i] - max(o.iloc[i], c.iloc[i])
        if lo_sh > 2 * body and up_sh < body:
            patterns.append({"name": "Hammer", "type": "bullish", "meaning": "Tín hiệu đảo chiều tăng sau downtrend"})
        if up_sh > 2 * body and lo_sh < body:
            patterns.append({"name": "Shooting Star", "type": "bearish", "meaning": "Tín hiệu đảo chiều giảm sau uptrend"})
    if len(df) >= 2:
        if c.iloc[-2] < o.iloc[-2] and c.iloc[-1] > o.iloc[-1] and o.iloc[-1] < c.iloc[-2] and c.iloc[-1] > o.iloc[-2]:
            patterns.append({"name": "Bullish Engulfing", "type": "bullish", "meaning": "Phe mua áp đảo, tín hiệu tăng mạnh"})
        if c.iloc[-2] > o.iloc[-2] and c.iloc[-1] < o.iloc[-1] and o.iloc[-1] > c.iloc[-2] and c.iloc[-1] < o.iloc[-2]:
            patterns.append({"name": "Bearish Engulfing", "type": "bearish", "meaning": "Phe bán áp đảo, tín hiệu giảm mạnh"})
    return patterns[:3]


def calc_volume_signal(df) -> dict:
    vol_ma20 = float(df["volume"].rolling(20).mean().iloc[-1]) if "volume" in df.columns else 0
    vol_last = float(df["volume"].iloc[-1]) if "volume" in df.columns else 0
    vol_ratio = vol_last / vol_ma20 if vol_ma20 > 0 else 1.0
    close = df["close"].astype(float)
    prev = float(close.iloc[-2]) if len(close) > 1 else float(close.iloc[-1])
    price = float(close.iloc[-1])
    chg = (price - prev) / prev * 100 if prev else 0.0
    is_tran, is_san = chg >= 6.5, chg <= -6.5
    signal, warning = "neutral", None
    if is_tran and vol_ratio > 3:
        signal, warning = "bearish", f"Trần + Vol đột biến {vol_ratio:.1f}x TB20 — nguy cơ xả hàng"
    elif is_tran and vol_ratio < 1:
        signal, warning = "bullish", f"Trần + Vol thấp ({vol_ratio:.1f}x TB20) — cung khan"
    elif is_san and vol_ratio > 2:
        signal, warning = "bearish", f"Sàn + Vol lớn {vol_ratio:.1f}x TB20 — áp lực bán mạnh"
    return {
        "vol_last": int(vol_last),
        "vol_ma20": int(vol_ma20),
        "vol_ratio": round(vol_ratio, 2),
        "change_pct": round(chg, 2),
        "is_tran": is_tran,
        "is_san": is_san,
        "signal": signal,
        "warning": warning,
    }


def compute_technical_sync(ticker: str, period: int = 120, force_refresh: bool = False) -> dict[str, Any]:
    """Fetch OHLCV from vnstock KBS and calculate technical indicators + signals."""
    ticker = ticker.upper().strip()
    cache_key = f"technical:{ticker}:{period}"
    if not force_refresh:
        cached = cache_get(cache_key, "technical")
        if cached and cached.get("history"):
            return cached

    import pandas as pd
    from vnstock import Quote

    end_date = str(datetime.date.today())
    start_date = str(datetime.date.today() - datetime.timedelta(days=period * 2 + 60))
    df = Quote(symbol=ticker, source="KBS").history(start=start_date, end=end_date, interval="d")
    if df is None or df.empty:
        raise HTTPException(404, f"Không có dữ liệu giá cho {ticker}")

    df = df.reset_index() if df.index.name == "time" else df
    df = df.tail(period + 60).copy()
    close = df["close"].astype(float)

    df["ma20"] = close.rolling(20).mean().round(2)
    df["ma50"] = close.rolling(50).mean().round(2)

    delta = close.diff()
    gain = delta.clip(lower=0).rolling(14).mean()
    loss = (-delta.clip(upper=0)).rolling(14).mean()
    rs = gain / loss.replace(0, 1e-9)
    df["rsi"] = (100 - 100 / (1 + rs)).round(2)

    ema12 = close.ewm(span=12, adjust=False).mean()
    ema26 = close.ewm(span=26, adjust=False).mean()
    df["macd"] = (ema12 - ema26).round(2)
    df["macd_signal"] = df["macd"].ewm(span=9, adjust=False).mean().round(2)
    df["macd_hist"] = (df["macd"] - df["macd_signal"]).round(2)
    df["bb_mid"] = close.rolling(20).mean().round(2)
    std20 = close.rolling(20).std()
    df["bb_upper"] = (df["bb_mid"] + 2 * std20).round(2)
    df["bb_lower"] = (df["bb_mid"] - 2 * std20).round(2)

    df = df.tail(period).copy()
    df["time"] = df["time"].astype(str).str.slice(0, 10)
    df = df.where(pd.notnull(df), None)

    latest = df.iloc[-1]
    prev = df.iloc[-2] if len(df) > 1 else latest

    price = safe_float(latest.get("close"))
    prev_close = safe_float(prev.get("close"), price)
    change_pct = round((price - prev_close) / prev_close * 100, 2) if prev_close else 0.0
    rsi_val = safe_float(latest.get("rsi"))
    macd_val = safe_float(latest.get("macd"))
    macd_sig = safe_float(latest.get("macd_signal"))
    macd_prev = safe_float(prev.get("macd"))
    macd_sp = safe_float(prev.get("macd_signal"))
    ma20 = safe_float(latest.get("ma20"))
    ma50 = safe_float(latest.get("ma50"))

    signals = []
    if rsi_val:
        if rsi_val < 30:
            signals.append({"type": "bull", "text": f"RSI={rsi_val:.1f} — quá bán, cơ hội hồi phục"})
        elif rsi_val > 70:
            signals.append({"type": "bear", "text": f"RSI={rsi_val:.1f} — quá mua, chú ý chốt lời"})
        else:
            signals.append({"type": "neutral", "text": f"RSI={rsi_val:.1f} — vùng trung tính"})

    if macd_val > macd_sig and macd_prev <= macd_sp:
        signals.append({"type": "bull", "text": "MACD cắt lên đường Signal — động lượng tăng"})
    elif macd_val < macd_sig and macd_prev >= macd_sp:
        signals.append({"type": "bear", "text": "MACD cắt xuống đường Signal — động lượng giảm"})
    elif macd_val > 0:
        signals.append({"type": "bull", "text": f"MACD dương ({macd_val:.2f})"})
    elif macd_val < 0:
        signals.append({"type": "bear", "text": f"MACD âm ({macd_val:.2f})"})

    if all([price, ma20, ma50]):
        if price > ma20 > ma50:
            signals.append({"type": "bull", "text": f"Giá ({price:.1f}) > MA20 ({ma20:.1f}) > MA50 ({ma50:.1f}) — uptrend"})
        elif price < ma20 < ma50:
            signals.append({"type": "bear", "text": f"Giá ({price:.1f}) < MA20 ({ma20:.1f}) < MA50 ({ma50:.1f}) — downtrend"})
        elif price > ma50:
            signals.append({"type": "bull", "text": f"Giá nằm trên MA50 ({ma50:.1f})"})
        else:
            signals.append({"type": "bear", "text": f"Giá nằm dưới MA50 ({ma50:.1f})"})

    bull = sum(1 for s in signals if s["type"] == "bull")
    bear = sum(1 for s in signals if s["type"] == "bear")
    verdict = "TÍCH CỰC" if bull > bear else "TIÊU CỰC" if bear > bull else "TRUNG LẬP"

    cols = ["time", "open", "high", "low", "close", "volume", "rsi", "macd", "macd_signal", "macd_hist", "ma20", "ma50", "bb_upper", "bb_mid", "bb_lower"]
    payload = {
        "ticker": ticker,
        "period": period,
        "exchange": detect_exchange(ticker),
        "verdict": verdict,
        "latest": {
            "time": str(latest.get("time")),
            "close": price,
            "price_vnd": round(price * 1000 if price < 1000 else price, 0),
            "change_pct": change_pct,
            "rsi": rsi_val,
            "macd": macd_val,
            "macd_signal": macd_sig,
            "macd_hist": safe_float(latest.get("macd_hist")),
            "ma20": ma20,
            "ma50": ma50,
            "bb_upper": safe_float(latest.get("bb_upper")),
            "bb_mid": safe_float(latest.get("bb_mid")),
            "bb_lower": safe_float(latest.get("bb_lower")),
        },
        "ichimoku": calc_ichimoku(df),
        "fibonacci": calc_fibonacci(df),
        "candle_patterns": detect_candle_patterns(df),
        "volume_signal": calc_volume_signal(df),
        "signals": signals,
        "history": df[cols].to_dict(orient="records"),
    }

    if payload["history"]:
        cache_set(cache_key, ticker, "technical", payload)
        if payload["latest"]["price_vnd"] > 0:
            cache_set(f"price:{ticker}", ticker, "price", payload["latest"]["price_vnd"])
    return payload


def calc_combined_signal(buffett_score: int, ta_data: dict) -> dict:
    fundamental_pct = (buffett_score / 14.0) * 100.0
    ta_score = 50.0
    ichi = (ta_data or {}).get("ichimoku", {})
    if ichi.get("signal") == "bullish":
        ta_score += 20
    elif ichi.get("signal") == "bearish":
        ta_score -= 20
    rsi = ((ta_data or {}).get("latest") or {}).get("rsi", 50) or 50
    if 40 <= rsi <= 65:
        ta_score += 10
    elif rsi < 30:
        ta_score += 15
    elif rsi > 70:
        ta_score -= 15
    ta_score = max(0.0, min(100.0, ta_score))
    combined = round(fundamental_pct * 0.6 + ta_score * 0.4, 1)
    if combined >= 68:
        verdict = "MUA"
    elif combined >= 45:
        verdict = "THEO DÕI"
    else:
        verdict = "TRÁNH / BÁN"
    return {
        "combined_score": combined,
        "fundamental_score": round(fundamental_pct, 1),
        "ta_score": round(ta_score, 1),
        "verdict": verdict,
    }
