import sys
import sqlite3
from security  import init_security_tables, clear_stale_dedup
from extract   import extract_all
from transform import transform
from load      import load
from config    import DB_PATH


def force_clear():
    """Wipes dedup and call log — used with --force flag"""
    conn = sqlite3.connect(DB_PATH)
    conn.execute("DELETE FROM price_dedup")
    conn.execute("DELETE FROM api_call_log")
    conn.commit()
    conn.close()
    print("  [FORCE] Dedup cleared — fetching all stocks fresh")


def run_pipeline(force=False):
    print("\n========== STOCK TRACKER PIPELINE ==========")

    init_security_tables()

    if force:
        force_clear()
    else:
        # Auto-clean stale entries from any previous failed runs
        clear_stale_dedup()

    print("\n[1/3] EXTRACT")
    df_raw = extract_all()

    if df_raw is None or df_raw.empty:
        print("\n[STOPPED] No data extracted.")
        print("  Reasons this happens:")
        print("  1. US market closed  → open 7:00 PM to 1:30 AM IST")
        print("  2. Indian market closed → open 9:15 AM to 3:30 PM IST")
        print("  3. API key issue     → check .env file")
        print("  Fix: python pipeline.py --force")
        return None

    print("\n[2/3] TRANSFORM")
    df_clean = transform(df_raw)

    print("\n[3/3] LOAD")
    load(df_clean)

    print("\n========== PIPELINE COMPLETE ==========")
    print("  Open dashboard: python -m streamlit run dashboard.py")
    return df_clean


if __name__ == "__main__":
    force = "--force" in sys.argv
    run_pipeline(force=force)