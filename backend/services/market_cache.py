"""Two-tier cache (L1 memory + L2 persistent DB) to protect against vnstock rate limits."""

import datetime
import json
import logging
import time
from typing import Any, Optional

from backend.config import CACHE_TTL
from backend.db import db_exec, parse_json_col
from backend.utils import SafeEncoder

log = logging.getLogger("stock-hub.cache")
_mem_cache: dict[str, tuple[Any, float]] = {}


def _ttl_for(data_type: str) -> int:
    return CACHE_TTL.get(data_type, 300)


def cache_get(cache_key: str, data_type: str) -> Optional[Any]:
    ttl = _ttl_for(data_type)
    now = time.time()

    # L1: memory
    if cache_key in _mem_cache:
        val, ts = _mem_cache[cache_key]
        if now - ts < ttl:
            return val
        del _mem_cache[cache_key]

    # L2: persistent DB
    try:
        row = db_exec(
            "SELECT payload, updated_at FROM market_cache WHERE cache_key = %s",
            (cache_key,),
            fetch="one",
        )
        if not row:
            return None
        updated = row["updated_at"]
        if isinstance(updated, str):
            dt = datetime.datetime.fromisoformat(updated.replace("Z", ""))
        elif isinstance(updated, datetime.datetime):
            dt = updated.replace(tzinfo=None)
        else:
            return None
        age = (datetime.datetime.utcnow() - dt).total_seconds()
        if age < ttl:
            payload = parse_json_col(row["payload"], None)
            if payload is not None:
                _mem_cache[cache_key] = (payload, now - max(0, age))
                return payload
    except Exception as e:
        log.warning(f"DB cache_get error ({cache_key}): {e}")
    return None


def cache_set(cache_key: str, ticker: str, data_type: str, payload: Any):
    _mem_cache[cache_key] = (payload, time.time())
    try:
        serialized = json.dumps(payload, cls=SafeEncoder, ensure_ascii=False)
        now_iso = datetime.datetime.utcnow().isoformat(sep=" ", timespec="seconds")
        db_exec(
            """INSERT INTO market_cache (cache_key, ticker, data_type, payload, updated_at)
               VALUES (%s, %s, %s, %s::jsonb, %s)
               ON CONFLICT (cache_key) DO UPDATE SET
                 payload = EXCLUDED.payload,
                 updated_at = EXCLUDED.updated_at""",
            (cache_key, ticker.upper(), data_type, serialized, now_iso),
        )
    except Exception as e:
        log.warning(f"DB cache_set error ({cache_key}): {e}")


def cache_clear_ticker(ticker: str):
    t = ticker.upper()
    for k in [k for k in _mem_cache if f":{t}:" in k or k.endswith(f":{t}")]:
        _mem_cache.pop(k, None)
    try:
        db_exec("DELETE FROM market_cache WHERE ticker = %s", (t,))
    except Exception as e:
        log.warning(f"DB cache_clear error ({t}): {e}")
