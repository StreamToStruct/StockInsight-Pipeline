import requests
import pandas as pd
import time
from config import ALPHA_VANTAGE_KEY, US_SYMBOLS, INDIAN_SYMBOLS, CSV_PATH, XLS_PATH
from security import (is_duplicate_fetch, mark_fetched,
                      check_api_rate_limit, log_api_call,
                      init_security_tables)


def extract_companies_csv():
    """
    Reads data/companies.csv — contains symbol and company name.
    Returns a DataFrame with columns: symbol, company_name, country
    """
    df = pd.read_csv(CSV_PATH)
    print(f"  [CSV] Loaded {len(df)} companies")
    return df


def extract_sectors_excel():
    """
    Reads data/sectors.xlsx — contains sector and industry for each symbol.
    Returns a DataFrame with columns: symbol, sector, industry
    """
    df = pd.read_excel(XLS_PATH)
    print(f"  [Excel] Loaded {len(df)} sector rows")
    return df


def extract_prices_api():
    """
    Fetches live US stock prices from Alpha Vantage API.
    - Checks dedup table first — skips if already fetched this 6hr window
    - Checks rate limit — stops if 24 daily calls already used
    - Waits 13 seconds between calls (free tier = 5 calls/min)
    Returns a DataFrame with price data for each US symbol.
    """
    init_security_tables()
    records = []

    for symbol in US_SYMBOLS:

        # Skip if already fetched in this 6-hour window
        if is_duplicate_fetch(f"US:{symbol}"):
            print(f"  [SKIP] {symbol} already fetched this window")
            continue

        # Stop if daily limit reached (free tier = 25 calls/day, we cap at 24)
        if not check_api_rate_limit("alphavantage", max_calls=24, per_minutes=1440):
            print(f"  [RATE LIMIT] Alpha Vantage daily limit reached — stopping")
            break

        print(f"  [API] Fetching US: {symbol}...")

        url    = "https://www.alphavantage.co/query"
        params = {
            "function": "GLOBAL_QUOTE",
            "symbol":   symbol,
            "apikey":   ALPHA_VANTAGE_KEY
        }

        try:
            res   = requests.get(url, params=params, timeout=10)
            res.raise_for_status()
            quote = res.json().get("Global Quote", {})

            if quote and quote.get("05. price"):
                records.append({
                    "symbol":     symbol,
                    "market":     "US",
                    "currency":   "USD",
                    "price":      float(quote.get("05. price",  0)),
                    "open":       float(quote.get("02. open",   0)),
                    "high":       float(quote.get("03. high",   0)),
                    "low":        float(quote.get("04. low",    0)),
                    "change":     float(quote.get("09. change", 0)),
                    "change_pct": float(
                        quote.get("10. change percent", "0%").replace("%", "")
                    ),
                    "volume":     int(quote.get("06. volume", 0)),
                    "latest_day": quote.get("07. latest trading day"),
                })
                log_api_call("alphavantage")
                mark_fetched(f"US:{symbol}")
            else:
                print(f"  [WARN] No data for {symbol} — market may be closed")

        except Exception as e:
            print(f"  [ERROR] {symbol}: {e}")

        # Wait 13 seconds — Alpha Vantage free tier allows 5 calls per minute
        time.sleep(13)

    df = pd.DataFrame(records)
    print(f"  [API] Got {len(df)} US price records")
    return df


def extract_indian_stocks():
    """
    Fetches Indian NSE/BSE stock prices using yfinance — completely free,
    no API key needed. Symbols must end in .NS (NSE) or .BO (BSE).
    """
    try:
        import yfinance as yf
    except ImportError:
        print("  [WARN] yfinance not installed. Run: pip install yfinance")
        return pd.DataFrame()

    records = []

    for symbol in INDIAN_SYMBOLS:

        if is_duplicate_fetch(f"IN:{symbol}"):
            print(f"  [SKIP] {symbol} already fetched this window")
            continue

        print(f"  [yfinance] Fetching Indian: {symbol}...")

        try:
            ticker = yf.Ticker(symbol)
            info   = ticker.fast_info

            price = getattr(info, "last_price",               None)
            open_ = getattr(info, "open",                     None)
            high  = getattr(info, "day_high",                 None)
            low   = getattr(info, "day_low",                  None)
            prev  = getattr(info, "previous_close",           None)
            vol   = getattr(info, "three_month_average_volume", None)

            if price:
                change     = round(price - prev, 2) if prev else 0
                change_pct = round((change / prev) * 100, 2) if prev else 0

                records.append({
                    "symbol":     symbol,
                    "market":     "IN",
                    "currency":   "INR",
                    "price":      round(price, 2),
                    "open":       round(open_ or 0, 2),
                    "high":       round(high  or 0, 2),
                    "low":        round(low   or 0, 2),
                    "change":     change,
                    "change_pct": change_pct,
                    "volume":     int(vol or 0),
                    "latest_day": pd.Timestamp.now().strftime("%Y-%m-%d"),
                })
                mark_fetched(f"IN:{symbol}")
            else:
                print(f"  [WARN] No price returned for {symbol}")

        except Exception as e:
            print(f"  [ERROR] {symbol}: {e}")

        time.sleep(1)

    df = pd.DataFrame(records)
    print(f"  [yfinance] Got {len(df)} Indian stock records")
    return df


def extract_all():
    """
    Runs both US and Indian extractions and combines them
    into one single DataFrame. This is what pipeline.py calls.
    """
    df_us = extract_prices_api()
    df_in = extract_indian_stocks()

    # Only combine DataFrames that are not empty
    frames = [f for f in [df_us, df_in] if not f.empty]

    if not frames:
        print("  [WARN] No data fetched — check API key and internet connection")
        return pd.DataFrame()

    df = pd.concat(frames, ignore_index=True)
    print(f"  [DONE] Total {len(df)} stocks extracted")
    return df