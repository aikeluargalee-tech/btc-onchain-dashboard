from __future__ import annotations

import datetime as dt
from typing import Any

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import sources as src

st.set_page_config(
    page_title="BTC On-Chain Dashboard",
    page_icon="₿",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800&display=swap" rel="stylesheet">
<style>
    .stApp { background: #0a0e1a; color: #e8ecf3; font-family: 'Inter', sans-serif; }
    section[data-testid="stSidebar"] { background: #0f1423 !important; border-right: 1px solid #1e2642; }
    h1 { font-weight: 800 !important; letter-spacing: -0.03em; }
    div[data-testid="stMetric"] {
        background: linear-gradient(135deg, #111827 0%, #1a1d2e 100%) !important;
        border: 1px solid #1e2642 !important; border-radius: 16px !important;
        padding: 18px 16px !important;
        box-shadow: 0 4px 20px rgba(0,0,0,0.4), inset 0 1px 0 rgba(255,255,255,0.05);
    }
    div[data-testid="stMetric"] label { color: #7a86a8 !important; font-size: 0.72rem !important; text-transform: uppercase; letter-spacing: 0.08em; font-weight: 600; }
    div[data-testid="stMetric"] [data-testid="stMetricValue"] { font-weight: 800 !important; font-size: 1.55rem !important; }
    div[data-testid="stDataFrame"] { border-radius: 12px; overflow: hidden; border: 1px solid #1e2642; }
    div[data-testid="stExpander"] { background: #111827; border: 1px solid #1e2642; border-radius: 12px; }
    .stButton > button {
        background: linear-gradient(135deg, #1e3a5f 0%, #2563eb 100%) !important;
        color: white !important; border: none !important; border-radius: 10px !important; font-weight: 600 !important;
    }
    header[data-testid="stHeader"] { background: rgba(14,17,23,0.8); backdrop-filter: blur(12px); }
    div[data-testid="stPlotlyChart"] { background: #0e1117; border-radius: 16px; border: 1px solid #1e2642; padding: 12px; }
</style>
""",
    unsafe_allow_html=True,
)

ALL_KEYS = tuple(
    dict.fromkeys(
        src.DEFAULT_METRICS
        + src.COHORT_METRICS
        + list(src.HODL_COHORTS)
        + ["fee_sum_blocks_usd", "mvrv_lth_ratio_soft", "sopr_usd_lth", "active_addresses"]
    )
)


@st.cache_data(ttl=21600, show_spinner="Loading metric catalog...")
def cached_meta() -> dict[str, dict[str, str]]:
    return src.corecharts_meta()


@st.cache_data(ttl=3600, show_spinner="Loading on-chain series...")
def cached_corecharts(keys: tuple[str, ...]) -> tuple[dict[str, src.Series], list[Any]]:
    return src.corecharts_series(list(keys))


@st.cache_data(ttl=3600)
def cached_overview() -> dict[str, Any]:
    return src.corecharts_overview()


@st.cache_data(ttl=3600)
def cached_onchainlab(slugs: tuple[str, ...]) -> dict[str, tuple[src.Series, str]]:
    result = {}
    for slug in slugs:
        result[slug] = src.onchainlab_series(slug)
    return result


@st.cache_data(ttl=43200)
def cached_bgeometrics(metrics: tuple[str, ...]) -> dict[str, src.Series]:
    return {metric: src.bgeometrics_series(metric) for metric in metrics}


@st.cache_data(ttl=3600)
def cached_coinmetrics(metrics: tuple[str, ...]) -> dict[str, src.Series]:
    return {metric: src.coinmetrics_series(metric) for metric in metrics}


@st.cache_data(ttl=60)
def cached_mempool() -> dict[str, Any]:
    return src.mempool_snapshot()


def fmt(value: float | None, unit: str = "") -> str:
    if value is None or pd.isna(value):
        return "-"
    magnitude = abs(value)
    if unit == "USD":
        if magnitude >= 1e12:
            return f"${value/1e12:.2f}T"
        if magnitude >= 1e9:
            return f"${value/1e9:.2f}B"
        if magnitude >= 1e6:
            return f"${value/1e6:.2f}M"
        return f"${value:,.2f}"
    if magnitude >= 1e9:
        return f"{value/1e9:.2f}B"
    if magnitude >= 1e6:
        return f"{value/1e6:.2f}M"
    if magnitude >= 1e3:
        return f"{value/1e3:.1f}K"
    if magnitude >= 100:
        return f"{value:,.1f}"
    return f"{value:,.4g}"


def last_value(series: src.Series) -> tuple[str, float] | None:
    return series[-1] if series else None


def change_30d(series: src.Series) -> float | None:
    if len(series) < 31:
        return None
    previous = series[-31][1]
    if previous == 0:
        return None
    return (series[-1][1] - previous) / abs(previous) * 100


def window(series: src.Series, lookback: str) -> src.Series:
    if lookback == "All":
        return series
    days = {"90 days": 90, "1 year": 365, "3 years": 1095}[lookback]
    start = (dt.date.today() - dt.timedelta(days=days)).isoformat()
    return [(day, value) for day, value in series if day >= start]


def line_figure(
    series: src.Series,
    title: str,
    unit: str = "",
    color: str = "#f7931a",
    height: int = 300,
) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=[day for day, _ in series],
            y=[value for _, value in series],
            mode="lines",
            line=dict(color=color, width=2),
            name=title,
            hovertemplate="%{x}<br>%{y:.4g}<extra></extra>",
        )
    )
    fig.update_layout(
        title=dict(text=title, font=dict(size=14)),
        height=height,
        paper_bgcolor="#0e1117",
        plot_bgcolor="#0e1117",
        font=dict(color="#e8ecf3"),
        margin=dict(l=50, r=20, t=45, b=30),
        hovermode="x unified",
        showlegend=False,
    )
    fig.update_xaxes(gridcolor="#1e2642", zeroline=False)
    fig.update_yaxes(gridcolor="#1e2642", zeroline=False, tickformat=".4g")
    return fig


def add_kpi(label: str, series: src.Series, unit: str = "") -> None:
    point = last_value(series)
    delta = change_30d(series)
    st.metric(
        label,
        fmt(point[1], unit) if point else "UNAVAILABLE",
        delta=f"{delta:+.1f}% 30d" if delta is not None else None,
        help=f"As of {point[0]}" if point else "No data",
    )


status_rows: list[dict[str, str]] = []


def add_status(name: str, purpose: str, state: str, as_of: str, note: str) -> None:
    status_rows.append(
        {"Source": name, "Used for": purpose, "Status": state, "Latest data": as_of, "Notes": note}
    )


with st.sidebar:
    st.title("Controls")
    lookback = st.selectbox("Lookback", ["90 days", "1 year", "3 years", "All"], index=1)
    st.divider()
    st.caption("Optional cross-check sources")
    use_onchainlab = st.checkbox("OnChainLab", value=True)
    use_bgeometrics = st.checkbox("BGeometrics (15 calls/day free)", value=False)
    use_coinmetrics = st.checkbox("Coin Metrics", value=True)
    use_mempool = st.checkbox("mempool.space", value=True)
    st.divider()
    if st.button("Refresh data"):
        st.cache_data.clear()
        st.rerun()
    st.caption("Daily series are cached for 1 hour; mempool for 1 minute.")

try:
    meta = cached_meta()
    series, corecharts_errors = cached_corecharts(ALL_KEYS)
    overview = cached_overview()
except Exception as exc:
    st.error(f"Primary source (CoreCharts) failed: {type(exc).__name__}: {exc}")
    st.stop()

if not series:
    st.error("CoreCharts returned no series. Nothing to display.")
    st.stop()

latest_dates = [rows[-1][0] for rows in series.values() if rows]
as_of = max(latest_dates) if latest_dates else "unknown"
add_status(
    "CoreCharts",
    "MVRV, SOPR, NVT, HODL waves, cohorts, network",
    "OK" if not corecharts_errors else "PARTIAL",
    as_of,
    f"Primary keyless API; {len(series)} series" + (f"; {len(corecharts_errors)} metric errors" if corecharts_errors else ""),
)

st.title("Bitcoin On-Chain Dashboard")
st.caption(f"Free, keyless sources only - primary data as of {as_of} - no API keys, no local node")
if corecharts_errors:
    st.warning(f"CoreCharts metric errors: {corecharts_errors}")

tab_overview, tab_metrics, tab_hodl, tab_supply, tab_network, tab_sources = st.tabs(
    ["Overview", "Metrics", "HODL Waves", "Supply & Cohorts", "Network & Fees", "Sources"]
)

with tab_overview:
    price_series = series.get("btc_price_usd", [])
    price_value = price_series[-1][1] if price_series else overview.get("price", {}).get("value")
    col1, col2, col3, col4, col5, col6 = st.columns(6)
    with col1:
        add_kpi("BTC price", price_series, "USD")
    with col2:
        add_kpi("MVRV", series.get("mvrv_ratio", []))
    with col3:
        add_kpi("SOPR", series.get("sopr_usd_all", []))
    with col4:
        add_kpi("NVT", series.get("nvt_ratio", []))
    with col5:
        add_kpi("Realized price", series.get("realized_price_usd", []), "USD")
    with col6:
        add_kpi("Active addresses", series.get("active_addresses_tx", []))

    left, right = st.columns(2)
    with left:
        st.plotly_chart(
            line_figure(window(series.get("mvrv_ratio", []), lookback), "MVRV Ratio", color="#f7931a"),
            use_container_width=True,
            key="ov_mvrv",
        )
        st.plotly_chart(
            line_figure(window(series.get("sopr_usd_all", []), lookback), "SOPR", color="#22d3ee"),
            use_container_width=True,
            key="ov_sopr",
        )
    with right:
        st.plotly_chart(
            line_figure(window(series.get("nvt_ratio", []), lookback), "NVT Ratio", color="#a78bfa"),
            use_container_width=True,
            key="ov_nvt",
        )
        if price_series:
            st.plotly_chart(
                line_figure(window(price_series, lookback), "BTC Price (USD)", "USD", "#4ade80"),
                use_container_width=True,
                key="ov_price",
            )
    if price_value:
        st.caption(f"Price cross-check from CoreCharts overview: ${price_value:,.2f}")

with tab_metrics:
    options = list(ALL_KEYS)
    default_selection = [key for key in src.DEFAULT_METRICS if key in options]
    selected = st.multiselect(
        "Metrics to chart",
        options=options,
        default=default_selection,
        format_func=lambda key: f"{meta.get(key, {}).get('title', key)} ({key})",
    )
    if selected:
        columns = st.columns(2)
        for index, key in enumerate(selected):
            with columns[index % 2]:
                st.plotly_chart(
                    line_figure(
                        window(series.get(key, []), lookback),
                        meta.get(key, {}).get("title", key),
                        meta.get(key, {}).get("unit", ""),
                    ),
                    use_container_width=True,
                    key=f"metric_{key}",
                )
    else:
        st.info("Select one or more metrics.")

with tab_hodl:
    fig = go.Figure()
    colors = [
        "#f7931a", "#ff9f43", "#ffb86b", "#f6c177", "#e2c792", "#c9d1a8",
        "#8fc7a0", "#5fb3a1", "#3f9cae", "#4a7fb8", "#6c63b5", "#9b59b6",
    ]
    for index, (key, label) in enumerate(src.HODL_COHORTS.items()):
        rows = window(series.get(key, []), lookback)
        fig.add_trace(
            go.Scatter(
                x=[day for day, _ in rows],
                y=[value * 100 for _, value in rows],
                mode="lines",
                stackgroup="one",
                name=label,
                line=dict(color=colors[index % len(colors)], width=0.5),
                hovertemplate="%{x}<br>%{y:.2f}%<extra>" + label + "</extra>",
            )
        )
    fig.update_layout(
        title=dict(text="HODL Waves - share of circulating supply by last-on-chain age"),
        height=520,
        paper_bgcolor="#0e1117",
        plot_bgcolor="#0e1117",
        font=dict(color="#e8ecf3"),
        margin=dict(l=50, r=20, t=50, b=30),
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
    )
    fig.update_xaxes(gridcolor="#1e2642", zeroline=False)
    fig.update_yaxes(gridcolor="#1e2642", zeroline=False, title_text="% of supply", range=[0, 100])
    st.plotly_chart(fig, use_container_width=True, key="hodl_waves")

    current = []
    for key, label in src.HODL_COHORTS.items():
        point = last_value(series.get(key, []))
        current.append({"Cohort": label, "Share": point[1] * 100 if point else None, "As of": point[0] if point else "-"})
    current = sorted([row for row in current if row["Share"] is not None], key=lambda row: row["Share"], reverse=True)
    share_df = pd.DataFrame(current)
    share_df["Share"] = share_df["Share"].map(lambda value: f"{value:.2f}%")
    st.dataframe(share_df, hide_index=True, use_container_width=True)
    st.caption("Cohort shares are fractions from CoreCharts, converted to percent.")

with tab_supply:
    supply_keys = [
        "lth_supply_btc_soft", "sth_supply_btc_soft", "supply_in_profit_btc",
        "supply_in_loss_btc", "active_supply_btc", "supply_share_ge_1y_pct",
        "supply_share_ge_5y_pct", "lth_sth_supply_ratio_soft",
    ]
    columns = st.columns(2)
    for index, key in enumerate(supply_keys):
        with columns[index % 2]:
            title = meta.get(key, {}).get("title", key)
            unit = meta.get(key, {}).get("unit", "")
            st.plotly_chart(
                line_figure(window(series.get(key, []), lookback), title, unit),
                use_container_width=True,
                key=f"supply_{key}",
            )

with tab_network:
    if use_mempool:
        try:
            mempool = cached_mempool()
            fees = mempool["fees"]
            stats = mempool["mempool"]
            difficulty = mempool["difficulty"]
            hashrate_rows = mempool["hashrate"].get("hashrates", [])
            add_status("mempool.space", "Live fees, mempool, difficulty, hashrate", "OK", dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "Real-time REST")
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Fastest fee", f"{fees.get('fastestFee', '-')} sat/vB")
            c2.metric("30 min fee", f"{fees.get('halfHourFee', '-')} sat/vB")
            c3.metric("Mempool count", fmt(float(stats.get("count", 0))))
            c4.metric("Retarget", f"{difficulty.get('difficultyChange', '-')}%")
            fee_chart = go.Figure(
                go.Bar(
                    x=["Fastest", "30 min", "1 hour", "Economy", "Minimum"],
                    y=[fees.get(key, 0) for key in ("fastestFee", "halfHourFee", "hourFee", "economyFee", "minimumFee")],
                    marker_color="#f7931a",
                )
            )
            fee_chart.update_layout(
                title=dict(text="Recommended fee rates (sat/vB)"),
                height=300,
                paper_bgcolor="#0e1117",
                plot_bgcolor="#0e1117",
                font=dict(color="#e8ecf3"),
                margin=dict(l=40, r=20, t=45, b=30),
            )
            fee_chart.update_yaxes(gridcolor="#1e2642")
            st.plotly_chart(fee_chart, use_container_width=True, key="fee_tiers")
            if hashrate_rows:
                hr = [(dt.datetime.fromtimestamp(row["timestamp"], dt.timezone.utc).strftime("%Y-%m-%d"), row["avgHashrate"] / 1e18) for row in hashrate_rows]
                st.plotly_chart(line_figure(window(hr, lookback), "Hash rate (EH/s, mempool.space)", color="#60a5fa"), use_container_width=True, key="mp_hashrate")
            st.caption(f"Mempool size: {fmt(float(stats.get('vsize', 0)))} vB | total fees: {fmt(float(stats.get('total_fee', 0)))} sats")
        except Exception as exc:
            add_status("mempool.space", "Live fees, mempool, difficulty, hashrate", "ERROR", "-", str(exc)[:160])
            st.warning(f"mempool.space unavailable: {exc}")

    left, right = st.columns(2)
    with left:
        st.plotly_chart(line_figure(window(series.get("hashrate_ehs", []), lookback), "Hash rate (EH/s, CoreCharts)", color="#60a5fa"), use_container_width=True, key="cc_hashrate")
    with right:
        st.plotly_chart(line_figure(window(series.get("feerate_p50_svb", []), lookback), "Median fee rate (sat/vB)", color="#fbbf24"), use_container_width=True, key="median_fee_rate")

    if use_bgeometrics:
        try:
            bg = cached_bgeometrics(("fee-market",))
            bg_as_of = max((rows[-1][0] for rows in bg.values() if rows), default="-")
            add_status("BGeometrics", "Fee market cross-check", "OK", bg_as_of, "Free: last 4 years; cached 12h to respect 15 calls/day")
            if bg.get("fee-market"):
                st.plotly_chart(line_figure(window(bg["fee-market"], lookback), "Fee market (BGeometrics)", color="#fbbf24"), use_container_width=True, key="bg_fee_market")
        except Exception as exc:
            add_status("BGeometrics", "Fee market / MVRV cross-check", "ERROR", "-", str(exc)[:160])
            st.warning(f"BGeometrics unavailable: {exc}")

    if use_coinmetrics:
        try:
            cm = cached_coinmetrics(("CapMVRVCur", "AdrActCnt", "FeeTotNtv"))
            cm_as_of = max((rows[-1][0] for rows in cm.values() if rows), default="-")
            add_status("Coin Metrics Community", "MVRV, active addresses, fees", "OK", cm_as_of, "Keyless v4; SOPR/NVT/age bands are paid-only")
            if cm.get("AdrActCnt"):
                st.plotly_chart(line_figure(window(cm["AdrActCnt"], lookback), "Active addresses (Coin Metrics)", color="#34d399"), use_container_width=True, key="cm_active_addresses")
        except Exception as exc:
            add_status("Coin Metrics Community", "MVRV, active addresses, fees", "ERROR", "-", str(exc)[:160])
            st.warning(f"Coin Metrics unavailable: {exc}")

with tab_sources:
    if use_onchainlab:
        try:
            ocl = cached_onchainlab(tuple(src.ONCHAINLAB_SLUGS))
            ocl_as_of = max((value[1] for value in ocl.values() if value[1]), default="-")
            add_status("OnChainLab", "MVRV, SOPR, LTH/STH supply, profit share", "OK", ocl_as_of, "Free keyless JSON series")
        except Exception as exc:
            add_status("OnChainLab", "MVRV, SOPR, LTH/STH supply, profit share", "ERROR", "-", str(exc)[:160])
            st.warning(f"OnChainLab unavailable: {exc}")
    else:
        add_status("OnChainLab", "MVRV, SOPR, LTH/STH supply, profit share", "DISABLED", "-", "Toggle in sidebar")
    if not use_bgeometrics:
        add_status("BGeometrics", "Fee market / MVRV cross-check", "DISABLED", "-", "Toggle in sidebar")
    if not use_coinmetrics:
        add_status("Coin Metrics Community", "MVRV, active addresses, fees", "DISABLED", "-", "Toggle in sidebar")
    if not use_mempool:
        add_status("mempool.space", "Live fees, mempool, difficulty, hashrate", "DISABLED", "-", "Toggle in sidebar")

    add_status("Glassnode", "MVRV, SOPR, NVT", "NOT USED", "-", "API key required; Light tier is 14 days / 50 calls per day")
    add_status("Checkonchain", "MVRV, SOPR, NVT, HODL charts", "NOT USED", "-", "UI-only; no official CSV/JSON download")
    add_status("Bitcoin Magazine Pro", "HODL waves, cohorts", "NOT USED", "-", "API and CSV require paid Pro plan")

    st.dataframe(pd.DataFrame(status_rows), hide_index=True, use_container_width=True)

    mvrv_sources = {"CoreCharts": series.get("mvrv_ratio", [])}
    if use_onchainlab and "ocl" in locals() and ocl.get("mvrv", (None, ""))[0]:
        mvrv_sources["OnChainLab"] = ocl["mvrv"][0]
    if use_bgeometrics:
        try:
            bg_mvrv = cached_bgeometrics(("mvrv",)).get("mvrv", [])
            if bg_mvrv:
                mvrv_sources["BGeometrics"] = bg_mvrv
        except Exception:
            pass
    if use_coinmetrics:
        try:
            cm_mvrv = cached_coinmetrics(("CapMVRVCur",)).get("CapMVRVCur", [])
            if cm_mvrv:
                mvrv_sources["Coin Metrics"] = cm_mvrv
        except Exception:
            pass

    if len(mvrv_sources) > 1:
        fig = go.Figure()
        colors = {"CoreCharts": "#f7931a", "OnChainLab": "#22d3ee", "BGeometrics": "#a78bfa", "Coin Metrics": "#4ade80"}
        for name, rows in mvrv_sources.items():
            rows = window(rows, lookback)
            fig.add_trace(
                go.Scatter(
                    x=[day for day, _ in rows],
                    y=[value for _, value in rows],
                    mode="lines",
                    name=name,
                    line=dict(color=colors.get(name, "#ffffff"), width=2),
                )
            )
        fig.update_layout(
            title=dict(text="MVRV cross-source comparison"),
            height=420,
            paper_bgcolor="#0e1117",
            plot_bgcolor="#0e1117",
            font=dict(color="#e8ecf3"),
            margin=dict(l=50, r=20, t=50, b=30),
            hovermode="x unified",
            legend=dict(orientation="h", yanchor="bottom", y=1.02),
        )
        fig.update_xaxes(gridcolor="#1e2642", zeroline=False)
        fig.update_yaxes(gridcolor="#1e2642", zeroline=False, title_text="MVRV")
        st.plotly_chart(fig, use_container_width=True, key="mvrv_cross_source")
        st.caption("Values differ because each provider uses its own heuristics. Compare shape and direction, not exact levels.")

    st.subheader("Sources")
    st.markdown(
        "- [CoreCharts](https://corecharts.com/) - primary keyless JSON API\n"
        "- [OnChainLab](https://onchainlab.net/) - free JSON/CSV downloads\n"
        "- [BGeometrics](https://bgeometrics.com/api) - keyless daily API, 7-day delay on market metrics\n"
        "- [Coin Metrics Community API](https://docs.coinmetrics.io/api-reference) - keyless v4 timeseries\n"
        "- [mempool.space API](https://mempool.space/docs/api/rest) - real-time fees and mining\n"
        "- Glassnode, Checkonchain and Bitcoin Magazine Pro are listed for reference only; none are free keyless APIs."
    )
