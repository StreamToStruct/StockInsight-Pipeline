import sqlite3
import pandas as pd
import json
import os
from config import DB_PATH, WATCHLIST_PATH


def load_watchlist_df():
    """Reads watchlist.json and returns it as a DataFrame"""
    if not os.path.exists(WATCHLIST_PATH):
        print("  [WARN] watchlist.json not found")
        return pd.DataFrame()

    with open(WATCHLIST_PATH, "r") as f:
        data = json.load(f)

    df = pd.DataFrame(data)
    df["buy_price"] = pd.to_numeric(df["buy_price"], errors="coerce").fillna(0)
    df["quantity"]  = pd.to_numeric(df["quantity"],  errors="coerce").fillna(0)
    return df


def load_current_prices():
    """Reads latest stock prices from the database"""
    conn = sqlite3.connect(DB_PATH)
    try:
        return pd.read_sql(
            "SELECT symbol, price, change_pct, market, currency FROM stocks",
            conn
        )
    except Exception as e:
        print(f"  [WARN] Could not load stocks table: {e}")
        return pd.DataFrame()
    finally:
        conn.close()


def calculate_pnl():
    """
    Merges watchlist with current prices and calculates:
    - cost_basis      = buy_price × quantity
    - current_value   = current_price × quantity
    - unrealised_pnl  = current_value − cost_basis
    - return_pct      = (unrealised_pnl / cost_basis) × 100
    - status          = PROFIT / LOSS / BREAK EVEN
    - stop_loss_hit   = True if price dropped below your stop loss
    - target_hit      = True if price reached your target
    """
    df_watch  = load_watchlist_df()
    df_prices = load_current_prices()

    if df_watch.empty:
        print("  [WARN] watchlist.json is empty or missing buy_price/quantity")
        return pd.DataFrame()

    if df_prices.empty:
        print("  [WARN] No price data — run pipeline.py first")
        return pd.DataFrame()

    # Merge on symbol — only keep stocks in both tables
    df = pd.merge(df_watch, df_prices, on="symbol", how="inner")

    # Core P&L calculations
    df["cost_basis"]     = (df["buy_price"] * df["quantity"]).round(2)
    df["current_value"]  = (df["price"]     * df["quantity"]).round(2)
    df["unrealised_pnl"] = (df["current_value"] - df["cost_basis"]).round(2)
    df["return_pct"]     = (
        df["unrealised_pnl"] /
        df["cost_basis"].replace(0, float("nan")) * 100
    ).round(2)

    df["status"] = df["unrealised_pnl"].apply(
        lambda x: "PROFIT" if x > 0 else ("LOSS" if x < 0 else "BREAK EVEN")
    )

    if "stop_loss" in df.columns:
        df["stop_loss_hit"] = df["price"] < df["stop_loss"]
    else:
        df["stop_loss_hit"] = False

    if "target_price" in df.columns:
        df["target_hit"] = df["price"] >= df["target_price"]
    else:
        df["target_hit"] = False

    return df


def get_portfolio_summary(df_pnl):
    """Returns 4 summary numbers for the top KPI cards in the dashboard"""
    if df_pnl.empty:
        return {"total_invested": 0, "total_current": 0,
                "total_pnl": 0, "total_return": 0}

    total_invested = df_pnl["cost_basis"].sum().round(2)
    total_current  = df_pnl["current_value"].sum().round(2)
    total_pnl      = round(total_current - total_invested, 2)
    total_return   = round(
        (total_pnl / total_invested * 100) if total_invested != 0 else 0, 2
    )
    return {
        "total_invested": total_invested,
        "total_current":  total_current,
        "total_pnl":      total_pnl,
        "total_return":   total_return
    }