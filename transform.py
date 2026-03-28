import pandas as pd
import os
from config import PARQUET_PATH


def transform(df_raw):
    """
    Takes the raw combined DataFrame from extract_all() and:
    1. Cleans all data types
    2. Adds calculated columns
    3. Saves a Parquet file as intermediate storage
    Returns the clean DataFrame for load.py to save to the database.
    """

    if df_raw is None or df_raw.empty:
        print("  [SKIP] No data to transform")
        return pd.DataFrame()

    df = df_raw.copy()

    # ── Step 1: Fix data types ──────────────────────────────────
    # pd.to_numeric converts strings to numbers
    # errors="coerce" turns anything that fails into NaN instead of crashing
    # fillna(0) replaces NaN with 0
    for col in ["price", "open", "high", "low", "change", "change_pct", "volume"]:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

    # ── Step 2: Add calculated columns ─────────────────────────
    # movement: UP if change is positive, DOWN if negative, FLAT if zero
    df["movement"] = df["change"].apply(
        lambda x: "UP" if x > 0 else ("DOWN" if x < 0 else "FLAT")
    )

    # day_range: difference between today's high and low price
    df["day_range"] = (df["high"] - df["low"]).round(2)

    # change_pct rounded to 2 decimal places for clean display
    df["change_pct"] = df["change_pct"].round(2)

    # fetched_at: timestamp of when this pipeline run happened
    df["fetched_at"] = pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S")

    # ── Step 3: Save intermediate Parquet file ──────────────────
    # Parquet is a compressed columnar format — industry standard
    # Much faster and smaller than CSV for large data
    os.makedirs("output", exist_ok=True)
    df.to_parquet(PARQUET_PATH, index=False)
    print(f"  [Parquet] Saved {len(df)} rows → {PARQUET_PATH}")
    print(df[["symbol", "market", "price", "change_pct", "movement"]])

    return df