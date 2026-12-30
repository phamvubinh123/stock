"""Application configuration and environment variables."""

import os

DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "").strip()
CLAUDE_MODEL = os.environ.get("CLAUDE_MODEL", "claude-haiku-4-5-20251001").strip()
LOCAL_SQLITE_PATH = os.environ.get("LOCAL_SQLITE_PATH", "data/stock_hub.db")

# Cache TTLs in seconds
CACHE_TTL = {
    "fundamental": 86400,  # 24h — financial statements change quarterly
    "technical": 600,      # 10m — OHLCV + indicators
    "price": 300,          # 5m  — latest price
    "history": 600,        # 10m — OHLCV history
    "company": 86400 * 7,  # 7d  — company overview
}

SESSION_DAYS = 30
DEFAULT_VN_TICKERS = ["FPT", "VCB", "HPG", "MWG", "ACB"]

HNX_TICKERS = {
    "SHB", "PVS", "NTP", "VCS", "CEO", "HUT", "PVI", "BVS", "MBS",
    "SHS", "VDS", "HBS", "PGC", "HGM", "NRC", "BII", "IDJ", "KLF", "BAX",
}
