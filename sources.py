from __future__ import annotations

import datetime as dt
from typing import Any

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

CORCHARTS = "https://corecharts.com/api/v1"
ONCHAINLAB = "https://onchainlab.net/data"
BGEOMETRICS = "https://api.bgeometrics.com/v1"
COINMETRICS = "https://community-api.coinmetrics.io/v4"
MEMPOOL = "https://mempool.space/api"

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
