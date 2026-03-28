import sqlite3
import pandas as pd
from config import DB_PATH


def _table_exists(conn, name):
    """Checks if a table exists in the database"""
    row = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (name,)
    ).fetchone()
    return row is not None


def _drop_old_tables(conn):
    """
    Drops old tables that have the wrong schema.
    Safe to do — pipeline recreates them fresh every run.
    We only drop price_history when columns don't match.
    """
    if _table_exists(conn, "price_history"):
        existing_cols = [
            row[1] for row in
            conn.execute("PRAGMA table_info(price_history)").fetchall()
        ]
        required_cols = ["symbol", "market", "currency", "price",
                         "change", "change_pct", "volume", "fetched_at"]
        missing = [c for c in required_cols if c not in existing_cols]
        if missing:
            print(f"  [DB] price_history missing columns {missing} — rebuilding table")
            conn.execute("DROP TABLE price_history")
            conn.commit()


def load(df):
    """
    Saves clean DataFrame to SQLite.

    Table 1 — 'stocks': always replaced with latest prices
    Table 2 — 'price_history': rows appended, duplicates blocked
    """
    if df is None or df.empty:
        print("  [SKIP] Nothing to load")
        return

    conn = sqlite3.connect(DB_PATH)

    # Fix schema mismatch before doing anything else
    _drop_old_tables(conn)

    # ── Table 1: latest snapshot (replace every run) ──────────
    df.to_sql("stocks", conn, if_exists="replace", index=False)
    print(f"  [DB] 'stocks' table replaced — {len(df)} rows")

    # ── Table 2: price history (append, no duplicates) ────────
    if _table_exists(conn, "price_history"):
        existing = pd.read_sql(
            "SELECT symbol, fetched_at FROM price_history", conn
        )
        existing_keys = set(zip(existing["symbol"], existing["fetched_at"]))
        df_new = df[~df.apply(
            lambda r: (r["symbol"], r["fetched_at"]) in existing_keys,
            axis=1
        )]
    else:
        df_new = df

    if not df_new.empty:
        df_new.to_sql("price_history", conn, if_exists="append", index=False)
        print(f"  [DB] 'price_history' appended — {len(df_new)} new rows")
    else:
        print("  [DB] No new rows — all duplicates filtered")

    conn.close()