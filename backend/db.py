"""Database layer supporting PostgreSQL (production) and SQLite (local dev fallback).

CRITICAL GUARANTEE:
- Never drops or deletes any legacy tables (`users`, `sessions`, `watchlists`,
  `dca_transactions`, `portfolio`, `alerts`, `calc_history`, `daily_picks`).
- Automatically runs an idempotent one-time migration from legacy tables into
  the unified `companies` and `trades` tables on startup.
"""

import json
import logging
import os
import sqlite3
from typing import Any, List, Optional

from backend.config import DATABASE_URL, LOCAL_SQLITE_PATH

log = logging.getLogger("stock-hub.db")

try:
    import psycopg2
    from psycopg2.extras import RealDictCursor
    from psycopg2.pool import ThreadedConnectionPool
    HAS_PSYCOPG2 = True
except ImportError:
    HAS_PSYCOPG2 = False

USE_PG = bool(DATABASE_URL) and HAS_PSYCOPG2
_pg_pool = None


def _get_pg_pool():
    global _pg_pool
    if _pg_pool is None:
        _pg_pool = ThreadedConnectionPool(1, 10, DATABASE_URL, sslmode="require")
    return _pg_pool


def _get_sqlite_conn() -> sqlite3.Connection:
    parent = os.path.dirname(LOCAL_SQLITE_PATH)
    if parent:
        os.makedirs(parent, exist_ok=True)
    conn = sqlite3.connect(LOCAL_SQLITE_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _adapt_sql(sql: str) -> str:
    """Convert Postgres-style %s placeholders to SQLite ? placeholders."""
    if USE_PG:
        return sql
    adapted = sql.replace("%s", "?")
    adapted = adapted.replace("::jsonb", "")
    adapted = adapted.replace("NOW()", "CURRENT_TIMESTAMP")
    return adapted


def db_exec(sql: str, params: Optional[tuple] = None, fetch: Optional[str] = None) -> Any:
    """Execute a SQL statement. fetch: 'one' | 'all' | None."""
    params = params or ()
    if USE_PG:
        pool = _get_pg_pool()
        conn = pool.getconn()
        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(sql, params)
                conn.commit()
                if fetch == "one":
                    row = cur.fetchone()
                    return dict(row) if row else None
                if fetch == "all":
                    return [dict(r) for r in cur.fetchall()]
                return cur.rowcount
        except Exception:
            conn.rollback()
            raise
        finally:
            pool.putconn(conn)
    else:
        conn = _get_sqlite_conn()
        try:
            cur = conn.cursor()
            cur.execute(_adapt_sql(sql), params)
            conn.commit()
            if fetch == "one":
                row = cur.fetchone()
                return dict(row) if row else None
            if fetch == "all":
                return [dict(r) for r in cur.fetchall()]
            return cur.rowcount
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


def _ddl_statements() -> List[str]:
    json_type = "JSONB" if USE_PG else "TEXT"
    serial_pk = "SERIAL PRIMARY KEY" if USE_PG else "INTEGER PRIMARY KEY AUTOINCREMENT"
    bool_true = "TRUE" if USE_PG else "1"
    ts_default = "TIMESTAMP DEFAULT NOW()" if USE_PG else "TIMESTAMP DEFAULT CURRENT_TIMESTAMP"

    return [
        # ── Legacy tables (preserved 100% for backward compatibility) ──
        f"""CREATE TABLE IF NOT EXISTS users (
            username VARCHAR(50) PRIMARY KEY,
            pin      VARCHAR(20) NOT NULL,
            created_at {ts_default}
        )""",
        f"""CREATE TABLE IF NOT EXISTS sessions (
            token      VARCHAR(100) PRIMARY KEY,
            username   VARCHAR(50) REFERENCES users(username) ON DELETE CASCADE,
            expires_at TIMESTAMP NOT NULL
        )""",
        f"""CREATE TABLE IF NOT EXISTS watchlists (
            username VARCHAR(50) REFERENCES users(username) ON DELETE CASCADE,
            ticker   VARCHAR(10) NOT NULL,
            position INT DEFAULT 0,
            PRIMARY KEY (username, ticker)
        )""",
        f"""CREATE TABLE IF NOT EXISTS dca_transactions (
            id       {serial_pk},
            username VARCHAR(50) REFERENCES users(username) ON DELETE CASCADE,
            ticker   VARCHAR(10) NOT NULL,
            shares   FLOAT NOT NULL,
            price    FLOAT NOT NULL,
            date     DATE,
            created_at {ts_default}
        )""",
        f"""CREATE TABLE IF NOT EXISTS portfolio (
            id           VARCHAR(50) PRIMARY KEY,
            username     VARCHAR(50) REFERENCES users(username) ON DELETE CASCADE,
            ticker       VARCHAR(10) NOT NULL,
            shares       FLOAT NOT NULL,
            avg_price    FLOAT NOT NULL,
            bought_at    DATE,
            note         TEXT DEFAULT '',
            target_price FLOAT,
            stop_loss    FLOAT,
            created_at   {ts_default},
            updated_at   {ts_default}
        )""",
        f"""CREATE TABLE IF NOT EXISTS calc_history (
            id         VARCHAR(50) PRIMARY KEY,
            username   VARCHAR(50) REFERENCES users(username) ON DELETE CASCADE,
            type       VARCHAR(50),
            data       {json_type},
            created_at {ts_default}
        )""",
        f"""CREATE TABLE IF NOT EXISTS alerts (
            id           VARCHAR(50) PRIMARY KEY,
            username     VARCHAR(50) REFERENCES users(username) ON DELETE CASCADE,
            ticker       VARCHAR(10) NOT NULL,
            type         VARCHAR(30) NOT NULL,
            value        FLOAT NOT NULL,
            active       BOOLEAN DEFAULT {bool_true},
            triggered_at TIMESTAMP,
            last_checked TIMESTAMP,
            created_at   {ts_default}
        )""",

        # ── V2 Stock Hub unified tables ──
        f"""CREATE TABLE IF NOT EXISTS companies (
            username    VARCHAR(50) REFERENCES users(username) ON DELETE CASCADE,
            ticker      VARCHAR(12) NOT NULL,
            name        VARCHAR(120) DEFAULT '',
            sector      VARCHAR(80) DEFAULT '',
            exchange    VARCHAR(12) DEFAULT 'HOSE',
            status      VARCHAR(20) DEFAULT 'watching',
            target_buy  FLOAT,
            target_sell FLOAT,
            stop_loss   FLOAT,
            thesis_md   TEXT DEFAULT '',
            tags        {json_type} DEFAULT '[]',
            created_at  {ts_default},
            updated_at  {ts_default},
            PRIMARY KEY (username, ticker)
        )""",
        f"""CREATE TABLE IF NOT EXISTS company_notes (
            id         {serial_pk},
            username   VARCHAR(50) REFERENCES users(username) ON DELETE CASCADE,
            ticker     VARCHAR(12) NOT NULL,
            title      VARCHAR(200) NOT NULL,
            content_md TEXT DEFAULT '',
            category   VARCHAR(30) DEFAULT 'note',
            created_at {ts_default},
            updated_at {ts_default}
        )""",
        f"""CREATE TABLE IF NOT EXISTS trades (
            id         {serial_pk},
            username   VARCHAR(50) REFERENCES users(username) ON DELETE CASCADE,
            ticker     VARCHAR(12) NOT NULL,
            side       VARCHAR(16) NOT NULL,
            shares     FLOAT NOT NULL,
            price      FLOAT NOT NULL,
            fee        FLOAT DEFAULT 0,
            tax        FLOAT DEFAULT 0,
            trade_date VARCHAR(20),
            strategy   VARCHAR(30) DEFAULT 'long_term',
            reason     TEXT DEFAULT '',
            lesson     TEXT DEFAULT '',
            source_ref VARCHAR(80) UNIQUE,
            created_at {ts_default}
        )""",
        f"""CREATE TABLE IF NOT EXISTS market_cache (
            cache_key  VARCHAR(120) PRIMARY KEY,
            ticker     VARCHAR(12) NOT NULL,
            data_type  VARCHAR(30) NOT NULL,
            payload    {json_type} NOT NULL,
            updated_at {ts_default}
        )""",
    ]


def migrate_legacy_data():
    """Idempotently sync legacy watchlists, dca_transactions, and portfolio into V2 tables."""
    try:
        # 1. Watchlists -> companies (watching)
        wl_rows = db_exec("SELECT username, ticker FROM watchlists", fetch="all") or []
        for r in wl_rows:
            db_exec(
                """INSERT INTO companies (username, ticker, status)
                   VALUES (%s, %s, 'watching')
                   ON CONFLICT (username, ticker) DO NOTHING""",
                (r["username"], r["ticker"].upper()),
            )

        # 2. dca_transactions -> trades (BUY) + mark company as holding
        dca_rows = db_exec(
            "SELECT id, username, ticker, shares, price, date FROM dca_transactions",
            fetch="all",
        ) or []
        for r in dca_rows:
            ticker = r["ticker"].upper()
            src = f"dca:{r['id']}"
            trade_date = str(r["date"]) if r.get("date") else None
            db_exec(
                """INSERT INTO companies (username, ticker, status)
                   VALUES (%s, %s, 'holding')
                   ON CONFLICT (username, ticker) DO UPDATE SET status = 'holding'""",
                (r["username"], ticker),
            )
            db_exec(
                """INSERT INTO trades (username, ticker, side, shares, price, trade_date, strategy, reason, source_ref)
                   VALUES (%s, %s, 'BUY', %s, %s, %s, 'dca', 'Migrated from DCA', %s)
                   ON CONFLICT (source_ref) DO NOTHING""",
                (r["username"], ticker, float(r["shares"]), float(r["price"]), trade_date, src),
            )

        # 3. portfolio -> enrich company targets/notes (+ trade if no dca trade exists for that ticker)
        port_rows = db_exec(
            "SELECT id, username, ticker, shares, avg_price, bought_at, note, target_price, stop_loss FROM portfolio",
            fetch="all",
        ) or []
        for r in port_rows:
            ticker = r["ticker"].upper()
            db_exec(
                """INSERT INTO companies (username, ticker, status, target_sell, stop_loss, thesis_md)
                   VALUES (%s, %s, 'holding', %s, %s, %s)
                   ON CONFLICT (username, ticker) DO UPDATE SET
                     target_sell = COALESCE(companies.target_sell, EXCLUDED.target_sell),
                     stop_loss   = COALESCE(companies.stop_loss, EXCLUDED.stop_loss),
                     thesis_md   = CASE WHEN companies.thesis_md = '' THEN EXCLUDED.thesis_md ELSE companies.thesis_md END""",
                (
                    r["username"],
                    ticker,
                    r.get("target_price"),
                    r.get("stop_loss"),
                    r.get("note") or "",
                ),
            )
            # Only migrate position as a BUY trade if user has no trades for this ticker yet
            existing = db_exec(
                "SELECT id FROM trades WHERE username=%s AND ticker=%s LIMIT 1",
                (r["username"], ticker),
                fetch="one",
            )
            if not existing and r.get("shares") and r.get("avg_price"):
                price_vnd = float(r["avg_price"])
                if price_vnd < 1000:
                    price_vnd *= 1000.0
                db_exec(
                    """INSERT INTO trades (username, ticker, side, shares, price, trade_date, strategy, reason, source_ref)
                       VALUES (%s, %s, 'BUY', %s, %s, %s, 'long_term', %s, %s)
                       ON CONFLICT (source_ref) DO NOTHING""",
                    (
                        r["username"],
                        ticker,
                        float(r["shares"]),
                        price_vnd,
                        str(r["bought_at"]) if r.get("bought_at") else None,
                        r.get("note") or "Migrated from portfolio",
                        f"portfolio:{r['id']}",
                    ),
                )

        log.info(
            "Legacy migration checked: %d watchlists, %d dca_transactions, %d portfolio rows",
            len(wl_rows), len(dca_rows), len(port_rows),
        )
    except Exception as e:
        log.warning(f"Legacy migration warning (non-fatal): {e}")


def init_db():
    """Create all tables and run idempotent migration."""
    mode = "PostgreSQL" if USE_PG else f"SQLite ({LOCAL_SQLITE_PATH})"
    for stmt in _ddl_statements():
        db_exec(stmt)
    migrate_legacy_data()
    log.info(f"Database ready ({mode})")


def parse_json_col(val, default):
    if val is None:
        return default
    if isinstance(val, (dict, list)):
        return val
    try:
        return json.loads(val)
    except Exception:
        return default
