# BTC On-Chain Dashboard

A standalone, local-first Streamlit dashboard that visualizes Bitcoin on-chain metrics using only free, keyless data sources. No Bitcoin Core node, no API keys, no paid subscriptions, no database.

Location: `C:\Users\aikel\btc-onchain-dashboard`

## Purpose

The user wanted the metrics offered by Bitcoin Research Kit (MVRV, SOPR, NVT, HODL waves, holder cohorts, mining/network activity, mempool and fees) without installing a ~350 GB self-hosted analytics engine on a Lenovo 82K1 laptop (i5-11300H, 16 GB RAM, 1 TB + 512 GB SSD). This dashboard gets equivalent published metrics from free public APIs instead.

## Stack

- Python 3.11.9
- Streamlit 1.39.0 (UI, caching, session behavior)
- Plotly 5.24.1 (interactive charts)
- pandas 2.2.3 (tabular data)
- requests 2.34.2 + urllib3 Retry (HTTP, retries)
- Standard library for dates and formatting
- No Node, no build step, no database, no authentication layer

## Files

| File | Role |
|---|---|
| `app.py` | Page config, dark theme CSS, sidebar controls, cached fetch wrappers, KPI cards, six tabs, all chart construction, source-status table |
| `sources.py` | All HTTP adapters, endpoint constants, retry session, series normalization, metric/cohort definitions |
| `requirements.txt` | Pinned Python dependencies |

## Features

Six tabs:

1. **Overview** - KPI cards for BTC price, MVRV, SOPR, NVT, realized price and active addresses, with 30-day percentage changes, plus price/valuation charts.
2. **Metrics** - multi-select of 35 curated CoreCharts metrics, rendered in a two-column chart grid.
3. **HODL Waves** - stacked area chart of 12 supply-age cohorts, plus a current-share table sorted descending.
4. **Supply & Cohorts** - LTH/STH supply, supply in profit/loss, active supply, supply aged 1Y/5Y+, LTH/STH ratio.
5. **Network & Fees** - live mempool fee tiers, mempool size and total fees, difficulty retarget estimate, hashrate from mempool.space and CoreCharts, median fee rate, optional BGeometrics fee market and Coin Metrics active addresses.
6. **Sources** - status table for every source (OK / PARTIAL / ERROR / DISABLED / NOT USED), latest data date, notes, and a cross-source MVRV comparison chart.

Sidebar controls:

- Lookback: 90 days, 1 year (default), 3 years, All.
- Optional cross-check sources: OnChainLab, BGeometrics, Coin Metrics, mempool.space.
- Refresh button clears all `st.cache_data` caches and reruns.

## Data sources

### Primary: CoreCharts (free, keyless)

- Base: `https://corecharts.com/api/v1`
- Catalog: `GET /metrics/meta` (191 metrics with titles and units)
- Series: `POST /metrics/series-daily/batch` with body `{"metric_keys": [...], "resolution": "1d", "include_kpi": false}`
- Overview: `GET /stats/bitcoin-overview`
- Response shape: `{"series": {"mvrv_ratio": [["2026-11-29", 1.132], ...]}, "meta": {...}, "errors": []}`
- Important: batch endpoint rejects more than 32 keys. The adapter chunks requests into groups of 24 and merges results.
- Data is daily and was fresh through 2026-11-29 at the time of implementation.

### Secondary: OnChainLab (free, keyless)

- Pattern: `https://onchainlab.net/data/series/<slug>.json`
- Slugs used: `mvrv`, `sopr`, `lth_supply_btc`, `sth_supply_btc`, `pct_lth`, `pct_sth`, `supply_in_profit_pct`, `active_supply_30d`
- Response shape: `{"key": "mvrv", "as_of": "2026-10-16", "n": 5904, "series": [["2010-08-18", 50.0], ...]}`
- Used for the cross-source MVRV comparison and freshness/status reporting.

### Secondary: Coin Metrics Community API v4 (free, keyless)

- Endpoint: `https://community-api.coinmetrics.io/v4/timeseries/asset-metrics`
- Params: `assets=btc`, `metrics=...`, `frequency=1d`, `start_time`, `end_time`, `paging_from=start`, `page_size=1000`, `limit_per_asset=10000`
- Metrics used: `CapMVRVCur` (MVRV), `AdrActCnt` (active addresses), `FeeTotNtv` (total fees)
- Critical detail: without `page_size`, the API silently returns only 100 rows. With `page_size=1000`, a 400-day window is returned.
- Paid-only on this API: SOPR, NVT, NUPL, realized cap, age bands, difficulty.
- Values are returned as JSON strings and converted to float.

### Secondary: mempool.space (free, keyless, real-time)

- `GET /api/v1/fees/recommended`
- `GET /api/mempool`
- `GET /api/v1/difficulty-adjustment`
- `GET /api/v1/mining/hashrate/1m`
- Used for live fee tiers, mempool count/vsize/total fees, retarget percentage and hashrate history.
- Cached for 60 seconds.

### Opt-in: BGeometrics (free, keyless, strict limits)

- Pattern: `https://api.bgeometrics.com/v1/<metric>?startday=YYYY-MM-DD&endday=YYYY-MM-DD`
- Metrics used: `fee-market`, `mvrv` (cross-check only)
- Free tier: roughly 10 calls/hour, 15 calls/day, last 4 years of history; market metrics are delayed about 7 days.
- Disabled by default in the sidebar and cached for 12 hours to avoid exhausting the daily quota.
- 429 responses are not retried; the UI shows a warning instead.

### Deliberately excluded

| Source | Reason |
|---|---|
| Glassnode | Requires API key; Light tier is only 14 days / 50 calls per day. All tested metric endpoints returned 401 without a key. |
| Checkonchain | UI only. Charts embed Plotly data in HTML; no official CSV/JSON download exists. Scraping would be fragile. |
| Bitcoin Magazine Pro / Look Into Bitcoin | API and CSV downloads require paid Pro plan; tested endpoints returned 403. |

## Caching and reliability

- Metric catalog: 6 hours.
- Daily series (CoreCharts, OnChainLab, Coin Metrics): 1 hour.
- BGeometrics: 12 hours.
- mempool.space: 60 seconds.
- HTTP adapter retries only 5xx errors, never 429, to respect provider rate limits.
- Each optional source is wrapped independently: a failure produces a warning and an `ERROR` status row, never fabricated data.
- CoreCharts is the only hard dependency; if it fails, the app stops with an explicit error.
- Source-status table always shows which sources are live, disabled or unavailable, with the latest data date.

## Setup and run

```powershell
cd C:\Users\aikel\btc-onchain-dashboard
python -m pip install -r requirements.txt
python -m streamlit run app.py --server.port 8502
```

Open `http://localhost:8502`.

The dashboard was verified while running on port 8502 (PID 3680 at handoff). Health endpoint: `http://localhost:8502/_stcore/health` returned `ok`.

## Verification performed

- Live smoke test of every adapter: CoreCharts meta (191 metrics), batch series (15-series test), overview, all 8 OnChainLab slugs, Coin Metrics (399 rows per metric after `page_size` fix), all four mempool.space endpoints.
- BGeometrics range endpoint worked when quota allowed; 429 handling verified when quota was exhausted.
- Streamlit `AppTest` run: 0 exceptions, 0 errors, 0 warnings; 6 tabs, 30 Plotly charts, 2 dataframes, 8+ KPI metrics.
- Interaction test: switching lookback to "All" and enabling BGeometrics produced no exceptions.
- `python -m compileall` passed.
- Headless server health check passed.

## Known limitations

- On-chain metrics are model outputs, not ground truth. Providers differ in entity adjustment, change-output filtering and wallet labeling, so values across sources will not match exactly. Compare direction and shape, not absolute levels.
- No custom UTXO or address-level analysis. That still requires a local full-archive node.
- No wallet labels or exchange attribution beyond what providers publish.
- Daily metrics lag by at least one day; OnChainLab was about six weeks stale at verification time and is used only as a cross-check.
- BGeometrics free tier is easy to exhaust; keep it opt-in.
- Streamlit app has no authentication. Keep it bound to localhost unless access control is added.
- No persistent storage, no historical snapshots, no alerting and no tests committed in the project folder.

## GitHub hosting notes for Antigravity

- Repository name suggestion: `btc-onchain-dashboard`.
- Description suggestion: "Free, keyless Bitcoin on-chain dashboard: MVRV, SOPR, NVT, HODL waves, cohorts, fees and mining. No node, no API keys."
- Topics: `bitcoin`, `on-chain`, `streamlit`, `plotly`, `dashboard`, `python`.
- Publish only `app.py`, `sources.py`, `requirements.txt` and this README.
- Add a `.gitignore` containing `__pycache__/`, `*.pyc`, `.venv/`, `.streamlit/secrets.toml` and `.env`.
- No secrets, tokens or credentials exist in the code. The app must remain keyless.
- Do not add Glassnode, Bitcoin Magazine Pro or Checkonchain as data feeds unless a genuinely free keyless endpoint appears.
- Preserve the CoreCharts 24-key batch chunking, the Coin Metrics `page_size=1000` parameter and the BGeometrics 12-hour cache; all three were discovered through live testing.
- Suggested first run after clone: `python -m pip install -r requirements.txt` then `python -m streamlit run app.py --server.port 8502`.
