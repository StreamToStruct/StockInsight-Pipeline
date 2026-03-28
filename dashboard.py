# dashboard.py
# This is the Streamlit web dashboard — the visual interface you see in the browser.
# Streamlit turns Python code into a live web app automatically.
# Run it with: streamlit run dashboard.py
# It opens at http://localhost:8501 in your browser.

import streamlit as st        # the dashboard framework — creates the web UI
import sqlite3                # to read from the SQLite database
import pandas as pd           # for working with data tables
import plotly.express  as px  # for creating charts (bar, line, pie)
import plotly.graph_objects as go  # for more advanced custom charts
import json, os               # json = read watchlist.json, os = check if files exist
from datetime import datetime # to show timestamps
from config  import DB_PATH, WATCHLIST_PATH, ALERT_LOG_PATH
from pnl     import calculate_pnl, get_portfolio_summary
# We import the two functions we just wrote in pnl.py


# ── PAGE CONFIGURATION ────────────────────────────────────────────────────────
# This must be the FIRST Streamlit command — sets the browser tab title and layout
# layout="wide" means the dashboard uses the full width of your screen
st.set_page_config(
    page_title = "Stock Tracker",
    page_icon  = "📈",
    layout     = "wide"
)


# ── DATA LOADING FUNCTIONS ────────────────────────────────────────────────────
# @st.cache_data(ttl=120) means:
#   - Cache = remember the result so we don't re-query the database every second
#   - ttl=120 = Time To Live = refresh the cache every 120 seconds (2 minutes)
#   - Without this, the database would be queried hundreds of times per minute

@st.cache_data(ttl=120)
def load_stocks():
    """Load the latest stock prices from the database"""
    conn = sqlite3.connect(DB_PATH)
    try:
        return pd.read_sql("SELECT * FROM stocks", conn)
    except:
        return pd.DataFrame()  # return empty table if database doesn't exist yet
    finally:
        conn.close()

@st.cache_data(ttl=120)
def load_history():
    """Load the full price history — all runs of pipeline.py"""
    conn = sqlite3.connect(DB_PATH)
    try:
        return pd.read_sql(
            "SELECT * FROM price_history ORDER BY fetched_at", conn
        )
    except:
        return pd.DataFrame()
    finally:
        conn.close()

def load_watchlist():
    """Load watchlist.json — returns empty list if file doesn't exist"""
    if not os.path.exists(WATCHLIST_PATH):
        return []
    with open(WATCHLIST_PATH) as f:
        return json.load(f)

def load_alerts():
    """Load the last 50 lines from alerts.log"""
    if not os.path.exists(ALERT_LOG_PATH):
        return []
    with open(ALERT_LOG_PATH) as f:
        return f.readlines()[-50:]  # [-50:] = last 50 lines only


# ── LOAD ALL DATA ─────────────────────────────────────────────────────────────
df      = load_stocks()   # latest prices — one row per stock
history = load_history()  # all historical prices — grows with each pipeline run
df_pnl  = calculate_pnl() # P&L table — from pnl.py we just created
summary = get_portfolio_summary(df_pnl)  # the 4 summary numbers


# ── GUARD: stop if no data ────────────────────────────────────────────────────
# If pipeline.py has never been run, df will be empty — show a helpful message
if df.empty:
    st.warning("No data yet. Run the pipeline first.")
    st.code("python pipeline.py")
    st.stop()  # stop rendering the rest of the dashboard


# ── HEADER ────────────────────────────────────────────────────────────────────
st.title("Personal Stock Tracker")

# st.columns() divides the page into side-by-side sections
# [4, 1] means left column is 4x wider than right column
col_title, col_btn = st.columns([4, 1])

with col_title:
    # Show a summary line under the title
    st.caption(
        f"Last updated: {df['fetched_at'].max()}  |  "
        f"Tracking {len(df)} stocks  |  "
        f"US: {len(df[df['market']=='US'])}  "
        f"Indian: {len(df[df['market']=='IN'])}"
    )

with col_btn:
    # Refresh button — clears the cache so fresh data is loaded
    if st.button("Refresh"):
        st.cache_data.clear()
        st.rerun()  # restart the whole dashboard script


# ── TABS ──────────────────────────────────────────────────────────────────────
# st.tabs() creates the clickable tab bar at the top
# Each tab is a separate section of the dashboard
tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
    "Portfolio",    # Tab 1: current prices + charts
    "P&L Tracker",  # Tab 2: your profit and loss — NEW
    "Search",       # Tab 3: search any stock in your data
    "Watchlist",    # Tab 4: target prices + stop losses
    "Alerts",       # Tab 5: log of all alerts that fired
    "Analytics"     # Tab 6: deep charts and trends
])


# ══════════════════════════════════════════════════════════════════════════════
# TAB 1 — PORTFOLIO
# Shows current prices for all your stocks with charts
# ══════════════════════════════════════════════════════════════════════════════
with tab1:
    st.subheader("Today's portfolio snapshot")

    # ── 4 KPI metric cards ────────────────────────────────────────────────────
    # st.metric() shows a big number with a label and a delta (change arrow)
    # These give you the most important numbers at a glance
    c1, c2, c3, c4 = st.columns(4)

    # Count how many stocks are up and down today
    up_count   = len(df[df["movement"] == "UP"])
    down_count = len(df[df["movement"] == "DOWN"])

    # Total stocks being tracked
    c1.metric("Stocks tracked", len(df))

    # How many are up today — green delta = good
    c2.metric("Up today",  up_count,
              delta=f"{up_count} stocks",
              delta_color="normal")

    # How many are down today — inverse = red delta for down movement
    c3.metric("Down today", down_count,
              delta=f"-{down_count}",
              delta_color="inverse")

    # Best performer today — shows symbol + percentage
    best_idx = df["change_pct"].idxmax()  # index of highest change_pct
    c4.metric(
        "Best today",
        df.loc[best_idx, "symbol"],
        delta=f"{df.loc[best_idx, 'change_pct']:+.2f}%"
    )

    st.divider()  # draws a horizontal line to separate sections

    # ── US vs Indian stocks side by side ──────────────────────────────────────
    col_us, col_in = st.columns(2)

    # Color map: UP = green, DOWN = red/coral, FLAT = gray
    color_map = {"UP": "#1D9E75", "DOWN": "#D85A30", "FLAT": "#888780"}

    with col_us:
        st.markdown("**US Stocks (USD)**")
        us_df = df[df["market"] == "US"].sort_values("change_pct", ascending=False)

        if not us_df.empty:
            # px.bar() creates a bar chart
            # x="symbol" = one bar per stock ticker
            # y="price" = height of bar = current price
            # color="movement" = bar color based on UP/DOWN/FLAT
            # text="price" = show the price number on the bar
            fig_us = px.bar(
                us_df,
                x="symbol", y="price",
                color="movement",
                color_discrete_map=color_map,
                text="price",
                hover_data=["change_pct", "volume"]
            )
            # Format the text label on bars as "$195.00"
            fig_us.update_traces(
                texttemplate="$%{text:.2f}",
                textposition="outside"
            )
            # Remove background, clean up axes
            fig_us.update_layout(
                plot_bgcolor="rgba(0,0,0,0)",
                showlegend=False,
                xaxis_title=""
            )
            st.plotly_chart(fig_us, use_container_width=True)

    with col_in:
        st.markdown("**Indian Stocks (INR)**")
        in_df = df[df["market"] == "IN"].sort_values("change_pct", ascending=False)

        if not in_df.empty:
            fig_in = px.bar(
                in_df,
                x="symbol", y="price",
                color="movement",
                color_discrete_map=color_map,
                text="price",
                hover_data=["change_pct", "volume"]
            )
            # Indian stocks use ₹ symbol instead of $
            fig_in.update_traces(
                texttemplate="₹%{text:.2f}",
                textposition="outside"
            )
            fig_in.update_layout(
                plot_bgcolor="rgba(0,0,0,0)",
                showlegend=False,
                xaxis_title=""
            )
            st.plotly_chart(fig_in, use_container_width=True)

    st.divider()

    # ── Day range chart ───────────────────────────────────────────────────────
    # This chart shows a vertical line for each stock
    # Bottom of line = day's LOW price
    # Top of line = day's HIGH price
    # White dot = current price (where in the range you are right now)
    # Green line = stock is up today, Red line = stock is down
    st.subheader("Today's high / low range")
    st.caption("Vertical line = day range (low to high). Dot = current price.")

    fig_range = go.Figure()

    for _, row in df.iterrows():
        # Choose color based on whether stock is up or down
        c = "#1D9E75" if row["movement"] == "UP" else "#D85A30"

        # Draw the vertical line from low to high
        fig_range.add_trace(go.Scatter(
            x=[row["symbol"], row["symbol"]],  # same x position (vertical line)
            y=[row["low"], row["high"]],        # y goes from low to high
            mode="lines",
            line=dict(color=c, width=6),
            name=row["symbol"],
            hovertemplate=(
                f"<b>{row['symbol']}</b><br>"
                f"High: {row['high']:.2f}<br>"
                f"Low:  {row['low']:.2f}<br>"
                f"Now:  {row['price']:.2f}"
            )
        ))

        # Draw the white dot at the current price position
        fig_range.add_trace(go.Scatter(
            x=[row["symbol"]],
            y=[row["price"]],
            mode="markers",
            marker=dict(
                size=14,
                color="white",
                line=dict(color=c, width=2)  # white dot with colored border
            ),
            showlegend=False,
            hoverinfo="skip"  # don't show tooltip for the dot separately
        ))

    fig_range.update_layout(
        plot_bgcolor="rgba(0,0,0,0)",
        yaxis_title="Price",
        xaxis_title="",
        showlegend=False
    )
    st.plotly_chart(fig_range, use_container_width=True)


# ══════════════════════════════════════════════════════════════════════════════
# TAB 2 — P&L TRACKER (NEW)
# This is the most important tab for you as an investor.
# It shows your actual profit or loss based on what you paid.
# ══════════════════════════════════════════════════════════════════════════════
with tab2:
    st.subheader("Profit & Loss tracker")
    st.caption("Based on your buy prices and quantities in watchlist.json")

    # If P&L data is empty, tell user what to do
    if df_pnl.empty:
        st.warning(
            "No P&L data. Make sure watchlist.json has buy_price and "
            "quantity fields, and pipeline.py has been run."
        )
        st.stop()

    # ── 4 big summary cards ───────────────────────────────────────────────────
    # These are the most important numbers — your overall financial position
    c1, c2, c3, c4 = st.columns(4)

    # Total invested = all the money you put in (cost × qty across all stocks)
    c1.metric(
        "Total invested",
        f"{summary['total_invested']:,.2f}",
        help="Sum of (buy_price × quantity) for all your stocks"
    )

    # Total current value = what your portfolio is worth right now
    c2.metric(
        "Portfolio value now",
        f"{summary['total_current']:,.2f}",
        help="Sum of (current_price × quantity) for all your stocks"
    )

    # Total P&L = profit (positive) or loss (negative) in money
    # delta shows the arrow — green if profit, red if loss
    pnl_val  = summary["total_pnl"]
    pnl_sign = "+" if pnl_val >= 0 else ""
    c3.metric(
        "Unrealised P&L",
        f"{pnl_sign}{pnl_val:,.2f}",
        delta=f"{pnl_sign}{pnl_val:,.2f}",
        delta_color="normal" if pnl_val >= 0 else "inverse"
    )

    # Overall return % = what % you've made or lost on your total investment
    ret      = summary["total_return"]
    ret_sign = "+" if ret >= 0 else ""
    c4.metric(
        "Overall return",
        f"{ret_sign}{ret:.2f}%",
        delta=f"{ret_sign}{ret:.2f}%",
        delta_color="normal" if ret >= 0 else "inverse"
    )

    st.divider()

    # ── Alerts for stop loss and target hits ─────────────────────────────────
    # Show urgent warnings if any stock hit stop loss or target
    stop_hits   = df_pnl[df_pnl["stop_loss_hit"]  == True]
    target_hits = df_pnl[df_pnl["target_hit"]     == True]

    if not stop_hits.empty:
        for _, row in stop_hits.iterrows():
            # st.error = red warning box — for urgent alerts
            st.error(
                f"STOP LOSS HIT: {row['symbol']} is at "
                f"{row['price']:.2f} — below your stop loss of "
                f"{row.get('stop_loss', 'N/A')}"
            )

    if not target_hits.empty:
        for _, row in target_hits.iterrows():
            # st.success = green box — for good news
            st.success(
                f"TARGET REACHED: {row['symbol']} is at "
                f"{row['price']:.2f} — hit your target of "
                f"{row.get('target_price', 'N/A')}"
            )

    st.divider()

    # ── Per-stock P&L bar chart ───────────────────────────────────────────────
    # One bar per stock showing profit (green) or loss (red)
    # The height of the bar = how much money you've made or lost on that stock
    col_chart1, col_chart2 = st.columns(2)

    with col_chart1:
        st.markdown("**Unrealised P&L per stock**")
        st.caption("Green bar = profit. Red bar = loss. Height = amount in money.")

        # Color each bar based on whether it's a profit or loss
        pnl_colors = [
            "#1D9E75" if v >= 0 else "#D85A30"
            for v in df_pnl["unrealised_pnl"]
        ]

        fig_pnl = go.Figure(go.Bar(
            x=df_pnl["symbol"],
            y=df_pnl["unrealised_pnl"],
            marker_color=pnl_colors,
            text=[f"{'+' if v>=0 else ''}{v:.2f}" for v in df_pnl["unrealised_pnl"]],
            textposition="outside",
            hovertemplate=(
                "<b>%{x}</b><br>"
                "P&L: %{y:.2f}<br>"
            )
        ))

        # Add a horizontal line at 0 — above = profit, below = loss
        fig_pnl.add_hline(
            y=0,
            line_dash="dash",
            line_color="gray",
            line_width=1
        )

        fig_pnl.update_layout(
            plot_bgcolor="rgba(0,0,0,0)",
            yaxis_title="P&L (in currency)",
            xaxis_title="",
            showlegend=False
        )
        st.plotly_chart(fig_pnl, use_container_width=True)

    with col_chart2:
        st.markdown("**Return % per stock**")
        st.caption("How much % you've gained or lost on each position.")

        ret_colors = [
            "#1D9E75" if v >= 0 else "#D85A30"
            for v in df_pnl["return_pct"]
        ]

        fig_ret = go.Figure(go.Bar(
            x=df_pnl["symbol"],
            y=df_pnl["return_pct"],
            marker_color=ret_colors,
            text=[f"{'+' if v>=0 else ''}{v:.2f}%" for v in df_pnl["return_pct"]],
            textposition="outside"
        ))

        fig_ret.add_hline(y=0, line_dash="dash",
                          line_color="gray", line_width=1)

        fig_ret.update_layout(
            plot_bgcolor="rgba(0,0,0,0)",
            yaxis_title="Return %",
            xaxis_title="",
            showlegend=False
        )
        st.plotly_chart(fig_ret, use_container_width=True)

    st.divider()

    # ── Cost vs current value comparison chart ────────────────────────────────
    # For each stock, shows two bars side by side:
    # Left bar (gray) = what you paid (cost basis)
    # Right bar (green/red) = what it's worth now (current value)
    # If right bar > left bar = profit. If right bar < left bar = loss.
    st.markdown("**What you paid vs what it's worth now**")
    st.caption(
        "Gray bar = your total investment in that stock. "
        "Colored bar = current value. "
        "Colored bar taller than gray = profit."
    )

    fig_compare = go.Figure()

    # Add gray bars for cost basis
    fig_compare.add_trace(go.Bar(
        name="What you paid",
        x=df_pnl["symbol"],
        y=df_pnl["cost_basis"],
        marker_color="#B4B2A9",  # gray
        text=[f"{v:,.0f}" for v in df_pnl["cost_basis"]],
        textposition="outside"
    ))

    # Add colored bars for current value
    curr_colors = [
        "#1D9E75" if row["unrealised_pnl"] >= 0 else "#D85A30"
        for _, row in df_pnl.iterrows()
    ]
    fig_compare.add_trace(go.Bar(
        name="Current value",
        x=df_pnl["symbol"],
        y=df_pnl["current_value"],
        marker_color=curr_colors,
        text=[f"{v:,.0f}" for v in df_pnl["current_value"]],
        textposition="outside"
    ))

    fig_compare.update_layout(
        barmode="group",  # side by side, not stacked
        plot_bgcolor="rgba(0,0,0,0)",
        yaxis_title="Amount (in currency)",
        xaxis_title="",
        legend=dict(orientation="h", y=1.1)
    )
    st.plotly_chart(fig_compare, use_container_width=True)

    st.divider()

    # ── Portfolio allocation pie chart ────────────────────────────────────────
    # Shows how your money is spread across stocks
    # Bigger slice = more money in that stock
    col_pie, col_table = st.columns([1, 2])

    with col_pie:
        st.markdown("**Portfolio allocation**")
        st.caption("How your invested money is distributed across stocks.")

        fig_alloc = px.pie(
            df_pnl,
            names="symbol",
            values="cost_basis",  # size of slice = how much you invested
            color_discrete_sequence=[
                "#1D9E75", "#534AB7", "#D85A30",
                "#378ADD", "#EF9F27", "#D4537E"
            ]
        )
        fig_alloc.update_traces(
            textposition="inside",
            textinfo="percent+label"
        )
        fig_alloc.update_layout(showlegend=False)
        st.plotly_chart(fig_alloc, use_container_width=True)

    with col_table:
        st.markdown("**Full P&L breakdown**")
        st.caption(
            "Every number for every stock. "
            "Green = profit, Red = loss."
        )

        # Build the display table with only the columns we want to show
        display = df_pnl[[
            "symbol", "market", "quantity",
            "buy_price", "price",
            "cost_basis", "current_value",
            "unrealised_pnl", "return_pct", "status"
        ]].copy()

        # Rename columns to friendlier names for display
        display.columns = [
            "Symbol", "Market", "Qty",
            "Buy price", "Current price",
            "Invested", "Current value",
            "P&L", "Return %", "Status"
        ]

        # Color the Status column: PROFIT = green, LOSS = red
        def color_status(val):
            if val == "PROFIT":
                return "color: #1D9E75; font-weight: bold"
            elif val == "LOSS":
                return "color: #D85A30; font-weight: bold"
            return ""

        def color_pnl(val):
            try:
                return (
                    "color: #1D9E75" if float(val) > 0
                    else "color: #D85A30" if float(val) < 0
                    else ""
                )
            except:
                return ""

        # Apply color styling to the table
        styled = display.style\
            .applymap(color_status, subset=["Status"])\
            .applymap(color_pnl,    subset=["P&L", "Return %"])\
            .format({
                "Buy price":     "{:.2f}",
                "Current price": "{:.2f}",
                "Invested":      "{:,.2f}",
                "Current value": "{:,.2f}",
                "P&L":           "{:+.2f}",
                "Return %":      "{:+.2f}%"
            })

        st.dataframe(styled, use_container_width=True)


# ══════════════════════════════════════════════════════════════════════════════
# TAB 3 — SEARCH
# Type a symbol or name to find a stock in your data
# ══════════════════════════════════════════════════════════════════════════════
with tab3:
    st.subheader("Search stocks")
    query = st.text_input(
        "Type a symbol or company name",
        placeholder="e.g. AAPL or Reliance"
    )

    if query:
        # Search in symbol column (case-insensitive)
        # str.contains() checks if the query appears anywhere in the string
        results = df[
            df["symbol"].str.contains(query.upper(), na=False)
        ]

        if results.empty:
            st.info(f"No results for '{query}'. Try running pipeline.py first.")
        else:
            for _, row in results.iterrows():
                color = "#1D9E75" if row["movement"] == "UP" else "#D85A30"
                currency = "₹" if row["market"] == "IN" else "$"

                # st.markdown with unsafe_allow_html=True lets us use HTML for
                # custom styling — colored borders, formatted numbers etc.
                st.markdown(f"""
                <div style='border:0.5px solid {color};
                            border-radius:8px;
                            padding:14px 16px;
                            margin-bottom:8px'>
                  <span style='font-size:18px;font-weight:500'>{row['symbol']}</span>
                  &nbsp;&nbsp;
                  <span style='color:{color};font-size:16px;font-weight:500'>
                    {currency}{row['price']:.2f}
                    ({row['change_pct']:+.2f}%)
                  </span>
                  <br>
                  <span style='font-size:12px;color:gray'>
                    Market: {row['market']} &nbsp;|&nbsp;
                    High: {currency}{row['high']:.2f} &nbsp;|&nbsp;
                    Low:  {currency}{row['low']:.2f}  &nbsp;|&nbsp;
                    Volume: {int(row['volume']):,}
                  </span>
                </div>
                """, unsafe_allow_html=True)

            # Show price history chart for the searched stock
            if not history.empty:
                sym_hist = history[
                    history["symbol"].isin(results["symbol"])
                ]
                if not sym_hist.empty:
                    fig_h = px.line(
                        sym_hist,
                        x="fetched_at", y="price",
                        color="symbol", markers=True,
                        title="Price history across all pipeline runs"
                    )
                    fig_h.update_layout(plot_bgcolor="rgba(0,0,0,0)")
                    st.plotly_chart(fig_h, use_container_width=True)


# ══════════════════════════════════════════════════════════════════════════════
# TAB 4 — WATCHLIST
# Shows your target prices and stop losses for each stock
# ══════════════════════════════════════════════════════════════════════════════
with tab4:
    st.subheader("Watchlist — targets & stop losses")
    st.caption(
        "Green border = target hit or close. "
        "Red border = stop loss hit or close."
    )
    watchlist = load_watchlist()

    if not watchlist:
        st.info("watchlist.json is empty. Add your stocks with buy_price and quantity.")
    else:
        for item in watchlist:
            sym    = item.get("symbol", "")
            target = item.get("target_price", 0)
            stop   = item.get("stop_loss",    0)
            note   = item.get("note", "")
            row    = df[df["symbol"] == sym]

            if row.empty:
                st.warning(f"{sym} — not in database yet. Run pipeline.py.")
                continue

            price     = row.iloc[0]["price"]
            currency  = "₹" if row.iloc[0]["market"] == "IN" else "$"

            # Determine border color:
            # Green if within 2% of target or target already hit
            # Red if stop loss was hit
            # Blue otherwise (neutral)
            if target and price >= target:
                border = "#1D9E75"
                badge  = "TARGET HIT"
            elif stop and price <= stop:
                border = "#D85A30"
                badge  = "STOP LOSS HIT"
            elif target and (target - price) / price < 0.02:
                border = "#EF9F27"
                badge  = "NEAR TARGET"
            else:
                border = "#378ADD"
                badge  = "MONITORING"

            # Calculate % gap to target
            gap_to_target = ((target - price) / price * 100) if target else 0

            st.markdown(f"""
            <div style='border:1.5px solid {border};
                        border-radius:8px;
                        padding:12px 16px;
                        margin-bottom:8px'>
              <b style='font-size:16px'>{sym}</b>
              &nbsp;
              <span style='background:{border};color:white;
                           font-size:11px;font-weight:500;
                           padding:2px 8px;border-radius:20px'>
                {badge}
              </span>
              <br><br>
              <span style='font-size:13px'>
                Current: <b>{currency}{price:.2f}</b>
                &nbsp;|&nbsp;
                Target:  <b>{currency}{target}</b>
                &nbsp;|&nbsp;
                Stop loss: <b>{currency}{stop}</b>
                &nbsp;|&nbsp;
                Gap to target: <b>{gap_to_target:+.1f}%</b>
              </span>
              <br>
              <span style='font-size:12px;color:gray'>{note}</span>
            </div>
            """, unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
# TAB 5 — ALERTS LOG
# Shows every alert that fired — your personal alert history
# ══════════════════════════════════════════════════════════════════════════════
with tab5:
    st.subheader("Alerts log")
    st.caption("Every alert that fired, newest first. Also sent to your email.")
    alerts = load_alerts()

    if not alerts:
        st.info(
            "No alerts yet. They appear here after pipeline runs "
            "and trigger conditions are met."
        )
    else:
        # Show most recent alerts first — reversed() flips the list
        for line in reversed(alerts):
            line = line.strip()
            if not line:
                continue

            # Color-code based on alert type keyword in the line
            if "SPIKE"   in line or "TARGET"  in line:
                color = "#1D9E75"   # green = good news
            elif "DROP"  in line or "STOP"    in line:
                color = "#D85A30"   # red = warning
            elif "VOLUME" in line:
                color = "#534AB7"   # purple = informational
            elif "SUMMARY" in line or "MORNING" in line:
                color = "#378ADD"   # blue = scheduled report
            else:
                color = "var(--color-text-secondary)"

            st.markdown(
                f"<div style='font-size:13px;font-family:monospace;"
                f"color:{color};padding:3px 0;border-bottom:"
                f"0.5px solid var(--color-border-tertiary)'>"
                f"{line}</div>",
                unsafe_allow_html=True
            )


# ══════════════════════════════════════════════════════════════════════════════
# TAB 6 — ANALYTICS
# Deeper charts that become more valuable over time as history builds up
# ══════════════════════════════════════════════════════════════════════════════
with tab6:
    st.subheader("Analytics")
    st.caption(
        "These charts get more useful over time. "
        "Run pipeline.py daily for 2 weeks and you'll see real trends."
    )

    col1, col2 = st.columns(2)

    with col1:
        # Pie chart: how many stocks are UP vs DOWN vs FLAT today
        st.markdown("**Today's movement split**")
        move_df = df["movement"].value_counts().reset_index()
        move_df.columns = ["movement", "count"]
        fig_move = px.pie(
            move_df, names="movement", values="count",
            color="movement",
            color_discrete_map={
                "UP":   "#1D9E75",
                "DOWN": "#D85A30",
                "FLAT": "#888780"
            }
        )
        fig_move.update_layout(showlegend=False)
        st.plotly_chart(fig_move, use_container_width=True)

    with col2:
        # Bar chart: change % for every stock today
        # Green bar = up today, Red bar = down today
        st.markdown("**Change % — all stocks today**")
        fig_chg = px.bar(
            df.sort_values("change_pct"),
            x="symbol", y="change_pct",
            color="market",
            color_discrete_map={"US": "#534AB7", "IN": "#1D9E75"},
            text="change_pct"
        )
        fig_chg.update_traces(
            texttemplate="%{text:+.2f}%",
            textposition="outside"
        )
        fig_chg.update_layout(
            plot_bgcolor="rgba(0,0,0,0)",
            yaxis_title="Change %",
            xaxis_title=""
        )
        st.plotly_chart(fig_chg, use_container_width=True)

    # Price history trend — only shows if you have multiple pipeline runs
    if len(history) > len(df):
        st.markdown("**Price trend across all pipeline runs**")
        st.caption(
            "Each point = one pipeline run. "
            "The more you run pipeline.py, the more detailed this becomes."
        )
        fig_trend = px.line(
            history,
            x="fetched_at", y="price",
            color="symbol",
            markers=True,
            color_discrete_sequence=[
                "#1D9E75", "#534AB7", "#D85A30",
                "#378ADD", "#EF9F27", "#D4537E", "#639922"
            ]
        )
        fig_trend.update_layout(
            plot_bgcolor="rgba(0,0,0,0)",
            xaxis_title="Run time",
            yaxis_title="Price"
        )
        st.plotly_chart(fig_trend, use_container_width=True)

        # Volatility box plot — shows price spread per stock
        # A wider box = the stock moved more across your runs = more volatile
        if "day_range" in history.columns:
            st.markdown("**Volatility — day range distribution**")
            st.caption(
                "Box height = how much the stock's daily range varies. "
                "Taller box = more volatile stock."
            )
            fig_vol = px.box(
                history, x="symbol", y="day_range",
                color="symbol",
                color_discrete_sequence=[
                    "#1D9E75", "#534AB7", "#D85A30", "#378ADD", "#EF9F27"
                ]
            )
            fig_vol.update_layout(
                plot_bgcolor="rgba(0,0,0,0)",
                showlegend=False,
                yaxis_title="Day range (high - low)",
                xaxis_title=""
            )
            st.plotly_chart(fig_vol, use_container_width=True)
    else:
        st.info(
            "Run pipeline.py a few more times to see price trends "
            "and volatility charts here."
        )

    # Raw data table at the bottom — always useful for debugging
    st.markdown("**Raw data table**")
    st.dataframe(df, use_container_width=True)