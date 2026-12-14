"""Streamlit dashboard over the DuckDB database.

Run:  streamlit run dashboard/app.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from stock_sql import db  # noqa: E402

# Fixed categorical order (validated palette); colors follow the series, never rank.
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
DIVERGING = [[0, "#d1495b"], [0.5, "#e8e8e8"], [1, "#257de0"]]
LAYOUT = dict(
    margin=dict(l=10, r=10, t=70, b=10),
    hovermode="x unified",
    legend=dict(orientation="h", yanchor="bottom", y=1.01, x=0, title=None),
)

st.set_page_config(page_title="Stock SQL Analysis", layout="wide")


@st.cache_resource
def get_con():
    con = db.connect(read_only=True)
    return con


@st.cache_data(ttl=600)
def sql(query: str, params: tuple = ()):
    return get_con().cursor().execute(query, list(params)).df()


@st.cache_data(ttl=600)
def named(name: str):
    df = db.run_query(get_con().cursor(), name)
    for col in df.select_dtypes(include=["datetime", "datetimetz"]).columns:
        df[col] = df[col].dt.date  # show 2024-01-02, not 2024-01-02 00:00:00
    return df


if not db.db_path().exists():
    st.error(
        f"No database at `{db.db_path()}`. Run `python -m stock_sql load` "
        "(or `python -m stock_sql sample` for synthetic data) first."
    )
    st.stop()

sources = sql("SELECT DISTINCT source FROM daily_prices")["source"].tolist()
st.title("Stock SQL Analysis")
if "synthetic" in sources:
    st.warning("This database contains **synthetic** prices generated for testing, not real market data.")

tickers = sql("SELECT ticker FROM tickers ORDER BY ticker")["ticker"].tolist()
bounds = sql("SELECT MIN(date) AS lo, MAX(date) AS hi FROM daily_prices").iloc[0]

# Filters in one row above the charts.
c1, c2, c3 = st.columns([2, 3, 2])
focus = c1.selectbox("Ticker", tickers, index=tickers.index("AAPL") if "AAPL" in tickers else 0)
compare = c2.multiselect("Compare (up to 8)", tickers, default=[t for t in ["AAPL", "MSFT", "SPY"] if t in tickers], max_selections=8)
date_range = c3.date_input("Date range", (bounds.lo, bounds.hi), min_value=bounds.lo, max_value=bounds.hi)
lo, hi = (date_range if len(date_range) == 2 else (bounds.lo, bounds.hi))
color_map = {t: SERIES[i % len(SERIES)] for i, t in enumerate(tickers)}  # stable per ticker

tab_overview, tab_ticker, tab_compare, tab_risk = st.tabs(["Overview", "Ticker detail", "Compare", "Risk"])

with tab_overview:
    st.subheader("Latest snapshot")
    st.dataframe(named("latest_snapshot"), hide_index=True, use_container_width=True)
    st.subheader("Risk / return (full history)")
    st.dataframe(named("risk_return_summary"), hide_index=True, use_container_width=True)

with tab_ticker:
    ma = sql(
        "SELECT date, adj_close, sma_50, sma_200 FROM v_moving_averages WHERE ticker = ? AND date BETWEEN ? AND ? ORDER BY date",
        (focus, lo, hi),
    )
    fig = go.Figure()
    for col, label, color in [("adj_close", "Adj close", SERIES[0]), ("sma_50", "50-day SMA", SERIES[1]), ("sma_200", "200-day SMA", SERIES[2])]:
        fig.add_trace(go.Scatter(x=ma.date, y=ma[col], name=label, line=dict(width=2, color=color)))
    fig.update_layout(title=f"{focus} price and moving averages", yaxis_title="USD", **LAYOUT)
    st.plotly_chart(fig, use_container_width=True)

    left, right = st.columns(2)
    dd = sql("SELECT date, drawdown FROM v_drawdowns WHERE ticker = ? AND date BETWEEN ? AND ? ORDER BY date", (focus, lo, hi))
    fig = px.area(dd, x="date", y="drawdown", title="Drawdown from running peak")
    fig.update_traces(line=dict(width=2, color=SERIES[7]), fillcolor="rgba(236,70,71,0.18)")
    fig.update_layout(yaxis_tickformat=".0%", **LAYOUT)
    left.plotly_chart(fig, use_container_width=True)

    vol = sql("SELECT date, vol_21d, vol_63d FROM v_rolling_volatility WHERE ticker = ? AND date BETWEEN ? AND ? ORDER BY date", (focus, lo, hi))
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=vol.date, y=vol.vol_21d, name="21-day", line=dict(width=2, color=SERIES[0])))
    fig.add_trace(go.Scatter(x=vol.date, y=vol.vol_63d, name="63-day", line=dict(width=2, color=SERIES[1])))
    fig.update_layout(title="Annualized rolling volatility", yaxis_tickformat=".0%", **LAYOUT)
    right.plotly_chart(fig, use_container_width=True)

    with st.expander("Moving-average crossover signals"):
        sig = named("moving_average_signals")
        st.dataframe(sig[sig.ticker == focus], hide_index=True, use_container_width=True)

with tab_compare:
    if not compare:
        st.info("Pick tickers to compare above.")
    else:
        placeholders = ",".join("?" for _ in compare)
        growth = sql(
            f"""
            SELECT ticker, date, adj_close / FIRST_VALUE(adj_close) OVER (PARTITION BY ticker ORDER BY date) * 100 AS indexed
            FROM daily_prices
            WHERE ticker IN ({placeholders}) AND date BETWEEN ? AND ?
            ORDER BY date
            """,
            (*compare, lo, hi),
        )
        fig = px.line(growth, x="date", y="indexed", color="ticker", color_discrete_map=color_map,
                      title="Growth of 100 (indexed to start of range)")
        fig.update_traces(line=dict(width=2))
        fig.update_layout(yaxis_title="Indexed value", **LAYOUT)
        st.plotly_chart(fig, use_container_width=True)

        monthly = named("monthly_returns")
        monthly = monthly[monthly.ticker.isin(compare)].pivot(index="month", columns="ticker", values="return_pct")
        st.subheader("Monthly returns (%)")
        st.dataframe(monthly.sort_index(ascending=False), use_container_width=True)

with tab_risk:
    corr = named("correlation_matrix")
    if not corr.empty:
        mirrored = corr.rename(columns={"ticker_a": "ticker_b", "ticker_b": "ticker_a"})
        full = (
            pd.concat([corr, mirrored])
            .pivot(index="ticker_a", columns="ticker_b", values="correlation")
        )
        for t in full.index:
            full.loc[t, t] = 1.0
        fig = px.imshow(full, zmin=-1, zmax=1, color_continuous_scale=DIVERGING, text_auto=".2f",
                        title="Correlation of daily returns, last 252 trading days")
        fig.update_layout(margin=LAYOUT["margin"])
        st.plotly_chart(fig, use_container_width=True)

    l, r = st.columns(2)
    l.subheader("Beta vs SPY")
    l.dataframe(named("beta_vs_benchmark"), hide_index=True, use_container_width=True)
    r.subheader("Worst drawdowns")
    r.dataframe(named("max_drawdown_periods"), hide_index=True, use_container_width=True)
    st.subheader("Sector performance by year")
    st.dataframe(named("sector_performance"), hide_index=True, use_container_width=True)
    st.subheader("Unusual volume")
    st.dataframe(named("volume_spikes"), hide_index=True, use_container_width=True)
