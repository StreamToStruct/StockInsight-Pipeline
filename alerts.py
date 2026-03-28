import sqlite3
import smtplib
import json
import os
from email.mime.text      import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime             import datetime
from plyer                import notification
from config import (DB_PATH, GMAIL_SENDER, GMAIL_PASSWORD, ALERT_RECEIVER,
                    SPIKE_THRESHOLD, DROP_THRESHOLD, VOLUME_SURGE_MULT,
                    ALERT_LOG_PATH, WATCHLIST_PATH)

# ── Helpers ───────────────────────────────────────────────────

def _log(msg: str):
    line = f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    print(line)
    with open(ALERT_LOG_PATH, "a") as f:
        f.write(line + "\n")

def _send_email(subject: str, body: str):
    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"]    = GMAIL_SENDER
        msg["To"]      = ALERT_RECEIVER
        msg.attach(MIMEText(body, "html"))
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as s:
            s.login(GMAIL_SENDER, GMAIL_PASSWORD)
            s.sendmail(GMAIL_SENDER, ALERT_RECEIVER, msg.as_string())
        print(f"  [EMAIL] Sent: {subject}")
    except Exception as e:
        print(f"  [EMAIL ERROR] {e}")

def _toast(title: str, message: str):
    try:
        notification.notify(
            title=title, message=message,
            app_name="Stock Tracker",
            timeout=8
        )
    except Exception:
        pass   # toast fails silently on some systems — email still works

def _notify(subject: str, body_html: str, toast_msg: str):
    _log(subject)
    _send_email(subject, body_html)
    _toast("Stock Alert", toast_msg)

def _load_stocks():
    conn = sqlite3.connect(DB_PATH)
    try:
        import pandas as pd
        return pd.read_sql("SELECT * FROM stocks", conn)
    except Exception:
        return None
    finally:
        conn.close()

def _load_history():
    conn = sqlite3.connect(DB_PATH)
    try:
        import pandas as pd
        return pd.read_sql(
            "SELECT * FROM price_history ORDER BY fetched_at DESC", conn
        )
    except Exception:
        return None
    finally:
        conn.close()

# ── Alert 1: Price spike ──────────────────────────────────────

def check_spike_alert():
    df = _load_stocks()
    if df is None or df.empty:
        return
    spikes = df[df["change_pct"] >= SPIKE_THRESHOLD]
    for _, row in spikes.iterrows():
        subject = f"SPIKE: {row['symbol']} up {row['change_pct']:+.2f}%"
        body    = f"""
        <h2 style='color:#1D9E75'>Price Spike Detected</h2>
        <p><b>{row['symbol']}</b> jumped <b style='color:#1D9E75'>{row['change_pct']:+.2f}%</b></p>
        <p>Current price: <b>${row['price']:.2f}</b></p>
        <p>Change: {row['change']:+.2f} | Market: {row['market']}</p>
        <p><i>{row['fetched_at']}</i></p>
        """
        _notify(subject, body, f"{row['symbol']} +{row['change_pct']:.1f}%  ${row['price']:.2f}")

# ── Alert 2: Price drop ───────────────────────────────────────

def check_drop_alert():
    df = _load_stocks()
    if df is None or df.empty:
        return
    drops = df[df["change_pct"] <= -DROP_THRESHOLD]
    for _, row in drops.iterrows():
        subject = f"DROP: {row['symbol']} down {row['change_pct']:.2f}%"
        body    = f"""
        <h2 style='color:#D85A30'>Price Drop Alert</h2>
        <p><b>{row['symbol']}</b> dropped <b style='color:#D85A30'>{row['change_pct']:.2f}%</b></p>
        <p>Current price: <b>${row['price']:.2f}</b></p>
        <p>Change: {row['change']:.2f} | Market: {row['market']}</p>
        <p><i>{row['fetched_at']}</i></p>
        """
        _notify(subject, body, f"{row['symbol']} {row['change_pct']:.1f}%  ${row['price']:.2f}")

# ── Alert 3: Volume surge ─────────────────────────────────────

def check_volume_surge():
    df  = _load_stocks()
    his = _load_history()
    if df is None or his is None or df.empty:
        return
    for _, row in df.iterrows():
        sym_hist = his[his["symbol"] == row["symbol"]]
        if len(sym_hist) < 3:
            continue
        avg_vol = sym_hist["volume"].mean()
        if avg_vol > 0 and row["volume"] > avg_vol * VOLUME_SURGE_MULT:
            subject = f"VOLUME SURGE: {row['symbol']} — {row['volume']:,} vs avg {int(avg_vol):,}"
            body    = f"""
            <h2 style='color:#534AB7'>Volume Surge Detected</h2>
            <p><b>{row['symbol']}</b> volume is <b>{row['volume']/avg_vol:.1f}x</b> above average</p>
            <p>Today: <b>{row['volume']:,}</b> | Avg: {int(avg_vol):,}</p>
            <p>Price: ${row['price']:.2f} ({row['change_pct']:+.2f}%)</p>
            """
            _notify(subject, body, f"{row['symbol']} volume surge {row['volume']/avg_vol:.1f}x")

# ── Alert 4: Watchlist price target hit ───────────────────────

def check_watchlist_targets():
    if not os.path.exists(WATCHLIST_PATH):
        return
    with open(WATCHLIST_PATH) as f:
        watchlist = json.load(f)

    df = _load_stocks()
    if df is None or df.empty:
        return

    for item in watchlist:
        sym    = item.get("symbol")
        target = item.get("target_price")
        if not sym or not target:
            continue
        row = df[df["symbol"] == sym]
        if row.empty:
            continue
        price = row.iloc[0]["price"]
        if price >= target:
            subject = f"TARGET HIT: {sym} reached {price:.2f} (target {target})"
            body    = f"""
            <h2 style='color:#378ADD'>Watchlist Target Reached</h2>
            <p><b>{sym}</b> hit your target of <b>{target}</b></p>
            <p>Current price: <b>{price:.2f}</b></p>
            """
            _notify(subject, body, f"{sym} hit target {target}!")

# ── Alert 5: Every 6-hour summary ────────────────────────────

def send_6hr_summary():
    df = _load_stocks()
    if df is None or df.empty:
        return

    top_gainer = df.loc[df["change_pct"].idxmax()]
    top_loser  = df.loc[df["change_pct"].idxmin()]

    rows_html = "".join([
        f"<tr><td>{r['symbol']}</td><td>{r['market']}</td>"
        f"<td>{r['price']:.2f}</td>"
        f"<td style='color:{'#1D9E75' if r['change_pct']>=0 else '#D85A30'}'>"
        f"{r['change_pct']:+.2f}%</td>"
        f"<td>{r['movement']}</td></tr>"
        for _, r in df.iterrows()
    ])

    body = f"""
    <h2>6-Hour Portfolio Summary</h2>
    <p>{datetime.now().strftime('%d %b %Y, %H:%M')}</p>
    <table border='1' cellpadding='6' style='border-collapse:collapse;width:100%'>
      <tr style='background:#f5f5f5'>
        <th>Symbol</th><th>Market</th><th>Price</th><th>Change %</th><th>Move</th>
      </tr>
      {rows_html}
    </table>
    <br>
    <p>Top gainer: <b style='color:#1D9E75'>{top_gainer['symbol']} {top_gainer['change_pct']:+.2f}%</b></p>
    <p>Top loser:  <b style='color:#D85A30'>{top_loser['symbol']}  {top_loser['change_pct']:+.2f}%</b></p>
    """
    _notify("6hr Portfolio Summary", body,
            f"Gainer: {top_gainer['symbol']} | Loser: {top_loser['symbol']}")

# ── Alert 6: Morning report ───────────────────────────────────

def send_morning_report():
    df  = _load_stocks()
    his = _load_history()
    if df is None or df.empty:
        return

    us_df = df[df["market"] == "US"]
    in_df = df[df["market"] == "IN"]

    def section(title, data):
        if data.empty:
            return ""
        rows = "".join([
            f"<tr><td>{r['symbol']}</td><td>{r['price']:.2f}</td>"
            f"<td style='color:{'#1D9E75' if r['change_pct']>=0 else '#D85A30'}'>"
            f"{r['change_pct']:+.2f}%</td></tr>"
            for _, r in data.iterrows()
        ])
        return f"<h3>{title}</h3><table border='1' cellpadding='5' style='border-collapse:collapse'><tr><th>Symbol</th><th>Price</th><th>Change</th></tr>{rows}</table>"

    total_stocks = len(df)
    up_count     = len(df[df["movement"] == "UP"])

    body = f"""
    <h2>Good Morning! Daily Stock Report</h2>
    <p>{datetime.now().strftime('%A, %d %B %Y')}</p>
    <p>{up_count}/{total_stocks} stocks are up today</p>
    {section('US Portfolio', us_df)}
    {section('Indian Portfolio', in_df)}
    <p><i>Stay consistent. Review before trading.</i></p>
    """
    _notify("Morning Stock Report", body,
            f"{up_count}/{total_stocks} stocks up today")

# ── Run all checks ────────────────────────────────────────────

def run_all_alerts():
    print("\n[ALERTS] Running all checks...")
    check_spike_alert()
    check_drop_alert()
    check_volume_surge()
    check_watchlist_targets()
    print("[ALERTS] Done")