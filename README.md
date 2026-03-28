# Stock Price Pipeline

A production-grade end-to-end data pipeline that tracks Indian (NSE/BSE)
and US stock markets with automated alerts, P&L tracking, and a live
5-tab Streamlit dashboard.

---

## What this project does

- Fetches live US stock prices via Alpha Vantage API
- Fetches live Indian NSE/BSE prices via yfinance (free, no key needed)
- Cleans and transforms data using Pandas
- Saves intermediate results as Parquet (columnar format)
- Loads into SQLite with full deduplication — no duplicate rows ever
- Fires 6 types of email + Windows notification alerts automatically
- Tracks your personal P&L — profit/loss on every stock you own
- Runs on a schedule every 6 hours automatically

---

## Dashboard — 5 tabs

| Tab | What it shows |
|-----|--------------|
| Portfolio | Current prices, day range chart, US vs Indian split |
| P&L Tracker | Unrealised profit/loss, cost vs current value, return % |
| Search | Look up any stock in your portfolio with price history |
| Watchlist | Target prices, stop losses, % gap to target |
| Alerts log | Every alert that fired, colour-coded by type |
| Analytics | Price trends, volatility, movement distribution |

---

## Alert types

- Price spike — fires when any stock rises more than 3%
- Price drop — fires when any stock falls more than 3%
- Volume surge — fires when volume is 2x the average
- Target hit — fires when a stock reaches your target price
- Stop loss — fires when a stock falls below your stop loss
- 6-hour summary — full portfolio email every 6 hours
- Morning report — daily 8 AM email with overnight moves

---

## Tech stack

| Layer | Technology |
|-------|-----------|
| Language | Python 3.12 |
| Data manipulation | Pandas |
| US stock data | Alpha Vantage API |
| Indian stock data | yfinance (NSE/BSE) |
| Intermediate storage | Apache Parquet |
| Database | SQLite |
| Dashboard | Streamlit + Plotly |
| Alerts | Gmail SMTP + Plyer (Windows notifications) |
| Scheduling | schedule library |
| Secret management | python-dotenv (.env file) |
| Security | Rate limiting + deduplication + API call logging |

---

## Data formats used

`CSV` `JSON` `Excel (.xlsx)` `Parquet` `SQLite`

---

## Project structure
```
stock_tracker/
├── .env.example        ← copy to .env and add your keys
├── .gitignore          ← protects secrets from GitHub
├── config.py           ← all settings and paths
├── security.py         ← rate limiting, dedup, secret loading
├── extract.py          ← fetches data from all sources
├── transform.py        ← cleans and shapes data
├── load.py             ← saves to SQLite with dedup
├── pipeline.py         ← runs all 3 steps in order
├── pnl.py              ← calculates profit and loss
├── alerts.py           ← all 6 alert types
├── scheduler.py        ← runs pipeline every 6 hours
├── dashboard.py        ← 5-tab Streamlit dashboard
├── watchlist.json      ← your personal stocks + targets
└── data/
    ├── companies.csv   ← stock symbols and names
    └── sectors.xlsx    ← sector and industry info
```

---

## How to run

### 1. Clone the repo
```bash
git clone https://github.com/YOUR_USERNAME/stock-price-pipeline.git
cd stock-price-pipeline
```

### 2. Install dependencies
```bash
pip install requests pandas openpyxl sqlalchemy pyarrow streamlit
        plotly yfinance python-dotenv schedule plyer
```

### 3. Set up secrets
```bash
cp .env.example .env
# Edit .env and add your real API key and Gmail details
```

### 4. Run the pipeline
```bash
python pipeline.py
```

### 5. Open dashboard
```bash
python -m streamlit run dashboard.py
```

### 6. Start the scheduler (runs every 6 hours automatically)
```bash
python scheduler.py
```

---

## Security

- All API keys and passwords stored in `.env` — never in code
- `.env` is in `.gitignore` — never pushed to GitHub
- Rate limiting: Alpha Vantage capped at 24 calls/day in code
- Deduplication: each stock fetched once per 6-hour window
- Stale dedup entries auto-cleaned before every run

---

## What I would add next

- [ ] PostgreSQL instead of SQLite for multi-user access
- [ ] Airflow DAG to replace the simple scheduler
- [ ] dbt models for transformation layer
- [ ] AWS S3 for Parquet storage instead of local files
- [ ] Technical indicators: RSI, MACD, moving averages
- [ ] True real-time prices via paid API tier
- [ ] Docker container for one-command deployment
- [ ] CI/CD pipeline with GitHub Actions

---

## Engineering decisions and why

**Why Parquet for intermediate storage?**
Parquet is a columnar format — much faster to read and 5x smaller
than CSV for analytical queries. Industry standard in data engineering.

**Why SQLite and not Postgres?**
SQLite requires zero infrastructure — runs as a file on your laptop.
Perfect for a single-user personal finance tool. Postgres would be
the upgrade for a team or production deployment.

**Why deduplication at the load layer?**
The pipeline can run on a schedule, be triggered manually, or restart
after a crash. Without dedup, every restart adds duplicate rows.
The dedup layer makes the pipeline idempotent — safe to run multiple times.

**Why .env and not hardcoded keys?**
Keys in code get pushed to GitHub accidentally. Once on GitHub,
bots scan for them within minutes. The .env pattern is the industry
standard for secret management in local development.

---

## Market hours (IST)

| Market | Trading hours IST |
|--------|-----------------|
| NSE / BSE | 9:15 AM – 3:30 PM |
| US Markets | 7:00 PM – 1:30 AM |

Run `pipeline.py --force` outside these hours for testing
with the most recent closing prices.

---

*Built by [Your Name] — Data Engineering Portfolio Project 1 of 12*
