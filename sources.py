from __future__ import annotations

import datetime as dt
import math
from typing import Any

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

CORCHARTS = "https://corecharts.com/api/v1"
ONCHAINLAB = "https://onchainlab.net/data"
BGEOMETRICS = "https://api.bgeometrics.com/v1"
COINMETRICS = "https://community-api.coinmetrics.io/v4"
MEMPOOL = "https://mempool.space/api"
FRED_CSV = "https://fred.stlouisfed.org/graph/fredgraph.csv"
OKX_API = "https://www.okx.com/api/v5"
DERIBIT_API = "https://www.deribit.com/api/v2/public"

# Export window for "Copy metrics for AI" (days). Every range in the export states this window explicitly.
EXPORT_LOOKBACK_DAYS = 1095
# Cross-source comparisons only show sources whose latest point is within this many days of the freshest source.
MAX_SOURCE_AGE_GAP_DAYS = 7

# Curated data-quality notes. Written into data.json on every build so they survive clean-checkout rebuilds.
# Keys are metric / source keys; "excluded" and "disputed" entries are hidden from rendered metric lists.
METRIC_NOTES = {
    "onchainlab_mvrv": {
        "label": "OnChainLab MVRV",
        "excluded": "stale \u2014 last 2026-10-16",
        "flag": "OnChainLab MVRV excluded \u2014 stale (2026-10-16)",
    },
    "nvt_ratio_adj": {
        "label": "Adjusted NVT",
        "disputed": (
            "CoreCharts' raw NVT divides market cap by USD value of spent inputs; adjusted NVT divides by "
            "'adjusted transfer volume' (change-filtered, onchain_transfer_adj_usd). Both are daily (1d), unitless "
            "ratios with no smoothing (smoothing exists only in the separate NVT Signal 30D), so units and window "
            "do not differ. The adjusted/raw ratio is not constant (3y min 1.77x, median 3.58x, max 10.9x; 8.3x on "
            "2026-11-30), meaning the change-filter is very aggressive and its exact rules are not published in the "
            "API metadata. Level is unverifiable here; excluded from display."
        ),
        "flag": "Adjusted NVT excluded \u2014 see disputed note",
    },
    "sopr_usd_lth": {
        "label": "LTH SOPR",
        "footnote": "LTH SOPR \u2014 direction only; level not comparable with the all-holder SOPR above.",
        "finding": (
            "CoreCharts weights spent outputs into the long-term side with a soft age transition centred on ~155 "
            "days (not a hard cutoff); daily (1d), no extra smoothing stated. Older coins have wide cost-basis "
            "gaps, so levels spike (3y max 28.0, 344 of 1095 days above 2) while all-holder SOPR stays ~0.95-1.18."
        ),
        "flag": "LTH SOPR \u2014 direction only, not comparable",
    },
}
# Metrics hidden from every rendered view and from the AI export (data stays in data.json).
HIDDEN_METRICS = ["nvt_ratio_adj"]
# Metrics removed from the Core Metrics list of the AI export and shown only as a footnote.
FOOTNOTE_METRICS = ["sopr_usd_lth"]

FRED_SERIES = {
    "DTWEXBGS": "US Dollar Index (Broad)",
    "DGS10": "US 10Y Treasury Yield (%)",
    "WALCL": "Fed Total Assets ($M)",
    "T10YIE": "10Y Breakeven Inflation (%)",
}

HODL_COHORTS = {
    "hodl_lt_1d_share": "< 1 day",
    "hodl_1d_1w_share": "1 day - 1 week",
    "hodl_1w_1m_share": "1 week - 1 month",
    "hodl_1m_3m_share": "1 - 3 months",
    "hodl_3m_6m_share": "3 - 6 months",
    "hodl_6m_1y_share": "6 months - 1 year",
    "hodl_1y_2y_share": "1 - 2 years",
    "hodl_2y_3y_share": "2 - 3 years",
    "hodl_3y_5y_share": "3 - 5 years",
    "hodl_5y_7y_share": "5 - 7 years",
    "hodl_7y_10y_share": "7 - 10 years",
    "hodl_ge_10y_share": "> 10 years",
}

DEFAULT_METRICS = [
    "mvrv_ratio",
    "mvrv_z_std",
    "sopr_usd_all",
    "sopr_usd_sth",
    "nvt_ratio",
    "nvt_ratio_adj",
    "realized_price_usd",
    "btc_price_usd",
    "active_addresses_tx",
    "hashrate_ehs",
    "feerate_p50_svb",
]

COHORT_METRICS = [
    "lth_supply_btc_soft",
    "sth_supply_btc_soft",
    "supply_in_profit_btc",
    "supply_in_loss_btc",
    "active_supply_btc",
    "supply_share_ge_1y_pct",
    "supply_share_ge_5y_pct",
    "lth_sth_supply_ratio_soft",
]

ONCHAINLAB_SLUGS = [
    "mvrv",
    "sopr",
    "lth_supply_btc",
    "sth_supply_btc",
    "pct_lth",
    "pct_sth",
    "supply_in_profit_pct",
    "active_supply_30d",
]

COINMETRICS_FREE = [
    "CapMVRVCur",
    "AdrActCnt",
    "HashRate",
    "FeeTotNtv",
    "CapMrktCurUSD",
    "SplyCur",
    "PriceUSD",
    "TxCnt",
    "BlkCnt",
]

_session = requests.Session()
_retry = Retry(
    total=2,
    backoff_factor=0.6,
    status_forcelist=(500, 502, 503, 504),
    allowed_methods=frozenset(["GET", "POST"]),
)
_session.mount("https://", HTTPAdapter(max_retries=_retry))
_session.headers.update({"User-Agent": "btc-onchain-dashboard/1.0"})

Series = list[tuple[str, float]]


def _request(method: str, url: str, *, params: dict | None = None, payload: dict | None = None) -> Any:
    response = _session.request(method, url, params=params, json=payload, timeout=45)
    response.raise_for_status()
    return response.json()


def _normalize(rows: Any) -> Series:
    result: Series = []
    for row in rows or []:
        if not isinstance(row, (list, tuple)) or len(row) < 2 or row[1] is None:
            continue
        try:
            result.append((str(row[0])[:10], float(row[1])))
        except (TypeError, ValueError):
            continue
    return result


def corecharts_meta() -> dict[str, dict[str, str]]:
    data = _request("GET", f"{CORCHARTS}/metrics/meta")
    return {
        key: {
            "title": str(value.get("title") or key),
            "unit": str(value.get("unit_display") or ""),
        }
        for key, value in (data.get("metrics") or {}).items()
    }


def corecharts_series(keys: list[str]) -> tuple[dict[str, Series], list[Any]]:
    series: dict[str, Series] = {}
    errors: list[Any] = []
    for start in range(0, len(keys), 24):
        chunk = keys[start : start + 24]
        data = _request(
            "POST",
            f"{CORCHARTS}/metrics/series-daily/batch",
            payload={"metric_keys": chunk, "resolution": "1d", "include_kpi": False},
        )
        series.update({key: _normalize(rows) for key, rows in (data.get("series") or {}).items()})
        errors.extend(data.get("errors") or [])
    return series, errors


def corecharts_overview() -> dict[str, Any]:
    return _request("GET", f"{CORCHARTS}/stats/bitcoin-overview")


def onchainlab_series(slug: str) -> tuple[Series, str]:
    data = _request("GET", f"{ONCHAINLAB}/series/{slug}.json")
    return _normalize(data.get("series")), str(data.get("as_of") or "")


def bgeometrics_series(metric: str, days: int = 400) -> Series:
    end = dt.date.today()
    start = end - dt.timedelta(days=days)
    rows = _request(
        "GET",
        f"{BGEOMETRICS}/{metric}",
        params={"startday": start.isoformat(), "endday": end.isoformat()},
    )
    if not isinstance(rows, list) or not rows:
        return []
    value_key = next((key for key in rows[0] if key not in ("d", "unixTs", "delayed", "message")), metric)
    return [
        (str(row["d"]), float(row[value_key]))
        for row in rows
        if row.get("d") and row.get(value_key) is not None
    ]


def coinmetrics_series(metric: str, days: int = 400) -> Series:
    end = dt.date.today()
    start = end - dt.timedelta(days=days)
    data = _request(
        "GET",
        f"{COINMETRICS}/timeseries/asset-metrics",
        params={
            "assets": "btc",
            "metrics": metric,
            "frequency": "1d",
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "paging_from": "start",
            "page_size": 1000,
            "limit_per_asset": 10000,
        },
    )
    return [
        (str(row["time"])[:10], float(row[metric]))
        for row in (data.get("data") or [])
        if row.get(metric) is not None
    ]


def mempool_snapshot() -> dict[str, Any]:
    return {
        "fees": _request("GET", f"{MEMPOOL}/v1/fees/recommended"),
        "mempool": _request("GET", f"{MEMPOOL}/mempool"),
        "difficulty": _request("GET", f"{MEMPOOL}/v1/difficulty-adjustment"),
        "hashrate": _request("GET", f"{MEMPOOL}/v1/mining/hashrate/1m"),
    }


def fred_series(series_id: str, start_date: str = "2018-01-01") -> Series:
    response = _session.get(FRED_CSV, params={"id": series_id}, timeout=30)
    response.raise_for_status()
    rows: Series = []
    for line in response.text.splitlines()[1:]:
        parts = line.split(",")
        if len(parts) < 2:
            continue
        day, raw = parts[0].strip(), parts[1].strip()
        if not day or day < start_date or not raw or raw == ".":
            continue
        try:
            rows.append((day, float(raw)))
        except ValueError:
            continue
    return rows


def derivatives_snapshot() -> dict[str, Any]:
    okx_funding = (_request("GET", f"{OKX_API}/public/funding-rate", params={"instId": "BTC-USDT-SWAP"}).get("data") or [{}])[0]
    okx_hist = _request("GET", f"{OKX_API}/public/funding-rate-history", params={"instId": "BTC-USDT-SWAP", "limit": 100}).get("data") or []
    okx_oi = (_request("GET", f"{OKX_API}/public/open-interest", params={"instType": "SWAP", "instId": "BTC-USDT-SWAP"}).get("data") or [{}])[0]
    okx_ticker = (_request("GET", f"{OKX_API}/market/ticker", params={"instId": "BTC-USDT-SWAP"}).get("data") or [{}])[0]
    okx_index = (_request("GET", f"{OKX_API}/market/index-tickers", params={"instId": "BTC-USDT"}).get("data") or [{}])[0]

    deribit = _request("GET", f"{DERIBIT_API}/ticker", params={"instrument_name": "BTC-PERPETUAL"}).get("result") or {}

    okx_last = float(okx_ticker.get("last") or 0)
    okx_idx = float(okx_index.get("idxPx") or 0)
    okx_basis_pct = ((okx_last - okx_idx) / okx_idx * 100) if okx_idx else None
    okx_fr = float(okx_funding.get("fundingRate") or 0)

    funding_history: list[tuple[str, float]] = []
    for row in reversed(okx_hist):
        try:
            ts = dt.datetime.fromtimestamp(int(row["fundingTime"]) / 1000, dt.timezone.utc).strftime("%Y-%m-%d %H:%M")
            funding_history.append((ts, float(row["fundingRate"]) * 100))
        except (KeyError, TypeError, ValueError):
            continue

    db_mark = float(deribit.get("mark_price") or 0)
    db_idx = float(deribit.get("index_price") or 0)
    db_basis_pct = ((db_mark - db_idx) / db_idx * 100) if db_idx else None

    return {
        "okx": {
            "funding_rate_pct": okx_fr * 100,
            "funding_apr_pct": okx_fr * 3 * 365 * 100,
            "open_interest_usd": float(okx_oi.get("oiUsd") or 0),
            "open_interest_btc": float(okx_oi.get("oiCcy") or 0),
            "perp_price": okx_last,
            "index_price": okx_idx,
            "basis_pct": okx_basis_pct,
            "funding_history_pct": funding_history,
        },
        "deribit": {
            "funding_8h_pct": float(deribit.get("funding_8h") or 0) * 100,
            "open_interest_usd": float(deribit.get("open_interest") or 0),
            "mark_price": db_mark,
            "index_price": db_idx,
            "basis_pct": db_basis_pct,
        },
    }


def market_structure(price_series: Series) -> dict[str, Series]:
    if not price_series:
        return {}
    dates = [d for d, _ in price_series]
    prices = [p for _, p in price_series]
    n = len(prices)

    sma_50: Series = []
    sma_200: Series = []
    mayer: Series = []
    drawdown: Series = []
    realized_vol_30d: Series = []
    rsi_14: Series = []

    running_max = 0.0
    log_rets: list[float | None] = [None]
    for i in range(1, n):
        log_rets.append(math.log(prices[i] / prices[i - 1]) if prices[i - 1] > 0 and prices[i] > 0 else None)

    avg_gain = 0.0
    avg_loss = 0.0
    for i in range(n):
        p = prices[i]
        running_max = max(running_max, p)
        if running_max > 0:
            drawdown.append((dates[i], (p / running_max - 1) * 100))

        if i >= 49:
            sma_50.append((dates[i], sum(prices[i - 49 : i + 1]) / 50))
        if i >= 199:
            s200 = sum(prices[i - 199 : i + 1]) / 200
            sma_200.append((dates[i], s200))
            if s200 > 0:
                mayer.append((dates[i], p / s200))

        if i >= 30:
            window_rets = [r for r in log_rets[i - 29 : i + 1] if r is not None]
            if len(window_rets) >= 20:
                mean = sum(window_rets) / len(window_rets)
                var = sum((r - mean) ** 2 for r in window_rets) / (len(window_rets) - 1)
                realized_vol_30d.append((dates[i], math.sqrt(var) * math.sqrt(365) * 100))

        if i >= 1:
            chg = prices[i] - prices[i - 1]
            gain = max(chg, 0.0)
            loss = max(-chg, 0.0)
            if i < 14:
                avg_gain += gain / 14
                avg_loss += loss / 14
            elif i == 14:
                avg_gain += gain / 14
                avg_loss += loss / 14
                rs = avg_gain / avg_loss if avg_loss > 0 else float("inf")
                rsi_14.append((dates[i], 100 - 100 / (1 + rs)))
            else:
                avg_gain = (avg_gain * 13 + gain) / 14
                avg_loss = (avg_loss * 13 + loss) / 14
                rs = avg_gain / avg_loss if avg_loss > 0 else float("inf")
                rsi_14.append((dates[i], 100 - 100 / (1 + rs)))

    return {
        "sma_50": sma_50,
        "sma_200": sma_200,
        "mayer_multiple": mayer,
        "rsi_14": rsi_14,
        "realized_vol_30d": realized_vol_30d,
        "drawdown_ath_pct": drawdown,
    }
