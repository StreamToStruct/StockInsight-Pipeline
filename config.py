import os
from pathlib import Path
from dotenv import load_dotenv

# Always finds .env relative to this file's location
# Works no matter which folder you run Python from
env_path = Path(__file__).parent / ".env"
load_dotenv(dotenv_path=env_path)

# ── API keys ───────────────────────────────────────────────────
ALPHA_VANTAGE_KEY = os.getenv("ALPHA_VANTAGE_KEY")
GMAIL_SENDER      = os.getenv("GMAIL_SENDER")
GMAIL_PASSWORD    = os.getenv("GMAIL_PASSWORD")
ALERT_RECEIVER    = os.getenv("ALERT_RECEIVER")

# ── Absolute paths — work from any working directory ──────────
BASE_DIR       = Path(__file__).parent
DB_PATH        = str(BASE_DIR / "stocks.db")
CSV_PATH       = str(BASE_DIR / "data" / "companies.csv")
XLS_PATH       = str(BASE_DIR / "data" / "sectors.xlsx")
PARQUET_PATH   = str(BASE_DIR / "output" / "stocks_clean.parquet")
WATCHLIST_PATH = str(BASE_DIR / "watchlist.json")
ALERT_LOG_PATH = str(BASE_DIR / "alerts.log")

# ── Your stocks ────────────────────────────────────────────────
US_SYMBOLS     = ["AAPL", "MSFT", "GOOGL", "TSLA", "AMZN"]
INDIAN_SYMBOLS = ["RELIANCE.NS", "TCS.NS", "INFY.NS", "HDFCBANK.NS", "WIPRO.NS"]

# ── Alert thresholds ───────────────────────────────────────────
SPIKE_THRESHOLD    = 3.0
DROP_THRESHOLD     = 3.0
VOLUME_SURGE_MULT  = 2.0

# ── Scheduler ──────────────────────────────────────────────────
FETCH_INTERVAL_HRS  = 6
MORNING_REPORT_TIME = "08:00"

# ── Self-test when run directly ────────────────────────────────
if __name__ == "__main__":
    print("BASE_DIR       :", BASE_DIR)
    print("DB_PATH        :", DB_PATH)
    print("ALPHA_VANTAGE  :", "YES - loaded" if ALPHA_VANTAGE_KEY else "NOT LOADED")
    print("GMAIL_SENDER   :", GMAIL_SENDER   or "NOT LOADED")
    print("ALERT_RECEIVER :", ALERT_RECEIVER or "NOT LOADED")