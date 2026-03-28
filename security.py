import sqlite3
import hashlib
from datetime import datetime, timedelta
from config import DB_PATH, FETCH_INTERVAL_HRS


def init_security_tables():
    """Creates dedup and rate limit tables if they don't exist"""
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS api_call_log (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            call_key  TEXT NOT NULL,
            called_at TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS price_dedup (
            symbol     TEXT NOT NULL,
            fetch_date TEXT NOT NULL,
            fetch_hour INTEGER NOT NULL,
            PRIMARY KEY (symbol, fetch_date, fetch_hour)
        )
    """)
    conn.commit()
    conn.close()


def clear_stale_dedup():
    """
    Removes dedup entries that have no matching real API call.
    Runs automatically before every pipeline — cleans up failed runs
    so they never block future runs.
    """
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        DELETE FROM price_dedup
        WHERE fetch_date NOT IN (
            SELECT DISTINCT DATE(called_at) FROM api_call_log
        )
    """)
    deleted = conn.execute("SELECT changes()").fetchone()[0]
    if deleted > 0:
        print(f"  [DEDUP] Cleaned {deleted} stale entries")
    conn.commit()
    conn.close()


def is_duplicate_fetch(symbol: str) -> bool:
    """
    Returns True only if symbol was successfully fetched
    in current 6-hour window AND a real API call was logged.
    Stale entries from broken runs are ignored.
    """
    conn   = sqlite3.connect(DB_PATH)
    now    = datetime.now()
    bucket = (now.hour // FETCH_INTERVAL_HRS) * FETCH_INTERVAL_HRS

    row = conn.execute("""
        SELECT 1 FROM price_dedup
        WHERE symbol=? AND fetch_date=? AND fetch_hour=?
    """, (symbol, now.strftime("%Y-%m-%d"), bucket)).fetchone()
    conn.close()

    if row is None:
        return False

    # Verify a real API call actually happened today
    conn2 = sqlite3.connect(DB_PATH)
    since = now.strftime("%Y-%m-%d") + " 00:00:00"
    calls = conn2.execute("""
        SELECT COUNT(*) FROM api_call_log
        WHERE call_key=? AND called_at >= ?
    """, ("alphavantage", since)).fetchone()
    conn2.close()

    # No real calls logged today = stale entry = allow fetch
    if calls[0] == 0:
        return False

    return True


def mark_fetched(symbol: str):
    """Records successful fetch in current 6-hour window"""
    conn   = sqlite3.connect(DB_PATH)
    now    = datetime.now()
    bucket = (now.hour // FETCH_INTERVAL_HRS) * FETCH_INTERVAL_HRS
    try:
        conn.execute("""
            INSERT OR IGNORE INTO price_dedup (symbol, fetch_date, fetch_hour)
            VALUES (?, ?, ?)
        """, (symbol, now.strftime("%Y-%m-%d"), bucket))
        conn.commit()
    finally:
        conn.close()


def check_api_rate_limit(api_name: str, max_calls: int, per_minutes: int) -> bool:
    """Returns True if safe to call API, False if limit reached"""
    conn  = sqlite3.connect(DB_PATH)
    since = (datetime.now() - timedelta(minutes=per_minutes)).strftime("%Y-%m-%d %H:%M:%S")
    row   = conn.execute("""
        SELECT COUNT(*) FROM api_call_log
        WHERE call_key=? AND called_at >= ?
    """, (api_name, since)).fetchone()
    conn.close()
    return row[0] < max_calls


def log_api_call(api_name: str):
    """Records every real API call for rate limit tracking"""
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        INSERT INTO api_call_log (call_key, called_at)
        VALUES (?, ?)
    """, (api_name, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    conn.commit()
    conn.close()


def hash_symbol(symbol: str) -> str:
    """One-way hash — keeps real symbols out of plain text logs"""
    return hashlib.sha256(symbol.encode()).hexdigest()[:10]