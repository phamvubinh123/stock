"""Shared utility functions: safe JSON serialization, number parsing, rate-limit handling."""

import datetime
import json
import math
import re
from fastapi.responses import JSONResponse, Response


class SafeEncoder(json.JSONEncoder):
    """Safely serialize numpy/pandas NaN, Inf, dates without crashing JSON responses."""

    def default(self, obj):
        try:
            import numpy as np
            if isinstance(obj, np.integer):
                return int(obj)
            if isinstance(obj, np.floating):
                v = float(obj)
                return None if (math.isnan(v) or math.isinf(v)) else v
            if isinstance(obj, np.ndarray):
                return obj.tolist()
        except ImportError:
            pass
        if isinstance(obj, (datetime.datetime, datetime.date)):
            return obj.isoformat()
        return super().default(obj)

    def encode(self, obj):
        return super().encode(self._fix(obj))

    def _fix(self, obj):
        if isinstance(obj, float):
            return None if (math.isnan(obj) or math.isinf(obj)) else obj
        if isinstance(obj, dict):
            return {k: self._fix(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [self._fix(i) for i in obj]
        return obj


def ok(data, status: int = 200) -> Response:
    """Return a SafeEncoder-serialized JSON response with no-cache headers."""
    return Response(
        content=json.dumps(data, cls=SafeEncoder, ensure_ascii=False),
        media_type="application/json",
        status_code=status,
        headers={"Cache-Control": "no-store, no-cache, must-revalidate"},
    )


def safe_float(val, default: float = 0.0) -> float:
    try:
        if val is None:
            return default
        if hasattr(val, "iloc") and not isinstance(val, (str, bytes)):
            val = val.iloc[-1] if len(val) else default
        f = float(val)
        return default if (math.isnan(f) or math.isinf(f)) else f
    except (TypeError, ValueError):
        return default


def safe_int(val, default: int = 0) -> int:
    try:
        if val is None:
            return default
        return int(float(val))
    except (TypeError, ValueError):
        return default


def rate_limit_response(err_str: str):
    """Detect vnstock rate limit errors (SystemExit/Exception) and return HTTP 429."""
    m = re.search(r"Chờ (\d+) giây|Wait (\d+) second", err_str or "")
    if not m:
        return None
    wait = int(m.group(1) or m.group(2)) + 2
    return JSONResponse(
        status_code=429,
        content={"detail": "rate_limited", "retry_after": wait},
        headers={"Retry-After": str(wait)},
    )


def normalize_ticker(ticker: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", (ticker or "").strip().upper())
