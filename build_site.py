from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any

import sources as src

ALL_KEYS = list(
    dict.fromkeys(
        src.DEFAULT_METRICS
        + src.COHORT_METRICS
        + list(src.HODL_COHORTS)
        + ["fee_sum_blocks_usd", "mvrv_lth_ratio_soft", "sopr_usd_lth", "active_addresses"]
    )
)

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>BTC On-Chain Dashboard</title>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap" rel="stylesheet" />
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
  <style>
    :root {
      --bg: #0a0e1a;
      --surface: #0e1117;
      --card: #111827;
      --card-2: #1a1d2e;
      --border: #1e2642;
      --text: #e8ecf3;
      --muted: #7a86a8;
      --accent: #f7931a;
      --blue: #2563eb;
      --green: #4ade80;
      --red: #f87171;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      background: var(--bg);
      color: var(--text);
      font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
      line-height: 1.5;
    }
    .container {
      max-width: 1440px;
      margin: 0 auto;
      padding: 24px 24px 48px;
    }
    .header {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: flex-end;
      gap: 16px;
      margin-bottom: 20px;
    }
    .header h1 {
      margin: 0;
      font-size: 1.9rem;
      font-weight: 800;
      letter-spacing: -0.03em;
    }
    .subtitle {
      color: var(--muted);
      font-size: 0.9rem;
      margin-top: 4px;
    }
    .controls {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 10px;
    }
    .lookback-group {
      display: inline-flex;
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 3px;
      gap: 3px;
    }
    .lookback-btn {
      background: transparent;
      color: var(--muted);
      border: none;
      border-radius: 8px;
      padding: 7px 12px;
      font-size: 0.85rem;
      font-weight: 600;
      cursor: pointer;
      font-family: inherit;
    }
    .lookback-btn.active {
      background: var(--blue);
      color: #fff;
    }
    .action-btn {
      background: linear-gradient(135deg, #1e3a5f 0%, #2563eb 100%);
      color: #fff;
      border: none;
      border-radius: 10px;
      padding: 9px 14px;
      font-size: 0.85rem;
      font-weight: 600;
      cursor: pointer;
      font-family: inherit;
    }
    .action-btn:disabled { opacity: 0.6; cursor: wait; }
    .tabs {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      border-bottom: 1px solid var(--border);
      margin-bottom: 22px;
      padding-bottom: 8px;
    }
    .tab-btn {
      background: transparent;
      color: var(--muted);
      border: 1px solid transparent;
      border-radius: 10px;
      padding: 8px 14px;
      font-size: 0.9rem;
      font-weight: 600;
      cursor: pointer;
      font-family: inherit;
    }
    .tab-btn:hover { color: var(--text); background: rgba(255,255,255,0.03); }
    .tab-btn.active {
      color: #fff;
      background: var(--card-2);
      border-color: var(--border);
    }
    .tab-panel { display: none; }
    .tab-panel.active { display: block; }
    .kpi-grid {
      display: grid;
      grid-template-columns: repeat(6, minmax(0, 1fr));
      gap: 14px;
      margin-bottom: 20px;
    }
    .kpi-grid-4 {
      grid-template-columns: repeat(4, minmax(0, 1fr));
    }
    @media (max-width: 1100px) {
      .kpi-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); }
      .kpi-grid-4 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    }
    @media (max-width: 640px) {
      .kpi-grid, .kpi-grid-4 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    }
    .kpi-card {
      background: linear-gradient(135deg, var(--card) 0%, var(--card-2) 100%);
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 16px;
      box-shadow: 0 4px 20px rgba(0,0,0,0.4), inset 0 1px 0 rgba(255,255,255,0.05);
    }
    .kpi-label {
      color: var(--muted);
      font-size: 0.72rem;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      font-weight: 600;
    }
    .kpi-value {
      font-size: 1.5rem;
      font-weight: 800;
      margin-top: 6px;
    }
    .kpi-delta {
      font-size: 0.8rem;
      font-weight: 600;
      margin-top: 4px;
    }
    .kpi-delta.pos { color: var(--green); }
    .kpi-delta.neg { color: var(--red); }
    .kpi-delta.neutral { color: var(--muted); }
    .chart-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 16px;
      margin-bottom: 16px;
    }
    @media (max-width: 900px) {
      .chart-grid { grid-template-columns: 1fr; }
    }
    .chart-card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 12px;
      min-height: 320px;
    }
    .chart-card.tall { min-height: 460px; }
    .table-wrap {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 14px;
      overflow-x: auto;
      margin-top: 16px;
    }
    table {
      width: 100%;
      border-collapse: collapse;
      font-size: 0.88rem;
    }
    th, td {
      padding: 11px 14px;
      text-align: left;
      border-bottom: 1px solid var(--border);
    }
    th {
      color: var(--muted);
      font-size: 0.75rem;
      text-transform: uppercase;
      letter-spacing: 0.06em;
    }
    tr:last-child td { border-bottom: none; }
    .badge {
      display: inline-block;
      padding: 2px 8px;
      border-radius: 999px;
      font-size: 0.75rem;
      font-weight: 700;
    }
    .badge-OK { background: rgba(74,222,128,0.15); color: var(--green); }
    .badge-PARTIAL { background: rgba(251,191,36,0.15); color: #fbbf24; }
    .badge-ERROR { background: rgba(248,113,113,0.15); color: var(--red); }
    .badge-DISABLED, .badge-NOT { background: rgba(122,134,168,0.15); color: var(--muted); }
    .metric-picker {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-bottom: 18px;
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 14px;
    }
    .metric-pill {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 999px;
      padding: 5px 11px;
      font-size: 0.8rem;
      cursor: pointer;
      user-select: none;
    }
    .metric-pill.selected {
      border-color: var(--accent);
      background: rgba(247, 147, 26, 0.12);
      color: #fff;
    }
    .caption {
      color: var(--muted);
      font-size: 0.82rem;
      margin-top: 10px;
    }
    .sources-links {
      margin-top: 18px;
      padding: 16px;
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 14px;
    }
    .sources-links a { color: #60a5fa; text-decoration: none; }
    .sources-links a:hover { text-decoration: underline; }
    .sources-links ul { margin: 8px 0 0; padding-left: 20px; }
  </style>
</head>
<body>
  <div class="container">
    <div class="header">
      <div>
        <h1>&#8383; Bitcoin On-Chain Dashboard</h1>
        <div class="subtitle" id="subtitle">Loading dataset...</div>
      </div>
      <div class="controls">
        <span style="color: var(--muted); font-size: 0.85rem; font-weight: 600; padding: 7px 12px; background: var(--card); border: 1px solid var(--border); border-radius: 10px;">3-year window (1095 days)</span>
        <button class="action-btn" id="copyMetricsBtn">Copy metrics for AI</button>
        <button class="action-btn" id="refreshMempoolBtn">Refresh live mempool</button>
      </div>
    </div>

    <div class="tabs" id="tabBar">
      <button class="tab-btn active" data-tab="overview">Overview</button>
      <button class="tab-btn" data-tab="metrics">Metrics</button>
      <button class="tab-btn" data-tab="hodl">HODL Waves</button>
      <button class="tab-btn" data-tab="supply">Supply &amp; Cohorts</button>
      <button class="tab-btn" data-tab="network">Network &amp; Fees</button>
      <button class="tab-btn" data-tab="structure">Market Structure</button>
      <button class="tab-btn" data-tab="derivatives">Derivatives</button>
      <button class="tab-btn" data-tab="macro">Macro</button>
      <button class="tab-btn" data-tab="sources">Sources</button>
    </div>

    <section class="tab-panel active" id="tab-overview"></section>
    <section class="tab-panel" id="tab-metrics"></section>
    <section class="tab-panel" id="tab-hodl"></section>
    <section class="tab-panel" id="tab-supply"></section>
    <section class="tab-panel" id="tab-network"></section>
    <section class="tab-panel" id="tab-structure"></section>
    <section class="tab-panel" id="tab-derivatives"></section>
    <section class="tab-panel" id="tab-macro"></section>
    <section class="tab-panel" id="tab-sources"></section>
  </div>

  <script>
    let DATA = null;
    let currentTab = 'overview';
    let selectedMetrics = [];

    const HODL_COLORS = [
      "#f7931a", "#ff9f43", "#ffb86b", "#f6c177", "#e2c792", "#c9d1a8",
      "#8fc7a0", "#5fb3a1", "#3f9cae", "#4a7fb8", "#6c63b5", "#9b59b6"
    ];

    function fmt(value, unit = '') {
      if (value === null || value === undefined || Number.isNaN(value)) return '-';
      const mag = Math.abs(value);
      if (unit === 'USD') {
        if (mag >= 1e12) return `$${(value / 1e12).toFixed(2)}T`;
        if (mag >= 1e9) return `$${(value / 1e9).toFixed(2)}B`;
        if (mag >= 1e6) return `$${(value / 1e6).toFixed(2)}M`;
        return `$${value.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
      }
      if (mag >= 1e9) return `${(value / 1e9).toFixed(2)}B`;
      if (mag >= 1e6) return `${(value / 1e6).toFixed(2)}M`;
      if (mag >= 1e3) return `${(value / 1e3).toFixed(1)}K`;
      if (mag >= 100) return value.toLocaleString('en-US', { maximumFractionDigits: 1 });
      return Number(value.toPrecision(4)).toString();
    }

    function filterWindow(series) {
      if (!series || !series.length) return [];
      const days = (DATA && DATA.export_lookback_days) || 1095;
      const cutoff = new Date(Date.now() - days * 86400 * 1000).toISOString().slice(0, 10);
      return series.filter(([d]) => d >= cutoff);
    }

    function change30d(series) {
      if (!series || series.length < 31) return null;
      const prev = series[series.length - 31][1];
      if (!prev) return null;
      return ((series[series.length - 1][1] - prev) / Math.abs(prev)) * 100;
    }

    function kpiCard(label, series, unit = '') {
      const pt = series && series.length ? series[series.length - 1] : null;
      const delta = change30d(series);
      const deltaClass = delta === null ? 'neutral' : (delta >= 0 ? 'pos' : 'neg');
      const deltaText = delta === null ? (pt ? `As of ${pt[0]}` : 'No data') : `${delta >= 0 ? '+' : ''}${delta.toFixed(1)}% 30d`;
      return `
        <div class="kpi-card" title="${pt ? 'As of ' + pt[0] : 'No data'}">
          <div class="kpi-label">${label}</div>
          <div class="kpi-value">${pt ? fmt(pt[1], unit) : 'UNAVAILABLE'}</div>
          <div class="kpi-delta ${deltaClass}">${deltaText}</div>
        </div>
      `;
    }

    function plotLine(elId, series, title, color = '#f7931a', height = 300) {
      const rows = filterWindow(series);
      Plotly.newPlot(elId, [{
        x: rows.map(r => r[0]),
        y: rows.map(r => r[1]),
        type: 'scatter',
        mode: 'lines',
        line: { color, width: 2 },
        name: title,
        hovertemplate: '%{x}<br>%{y:.4g}<extra></extra>'
      }], {
        title: { text: title, font: { size: 14, color: '#e8ecf3' } },
        height,
        paper_bgcolor: '#0e1117',
        plot_bgcolor: '#0e1117',
        font: { color: '#e8ecf3', family: 'Inter, sans-serif' },
        margin: { l: 50, r: 20, t: 45, b: 30 },
        hovermode: 'x unified',
        showlegend: false,
        xaxis: { gridcolor: '#1e2642', zeroline: false },
        yaxis: { gridcolor: '#1e2642', zeroline: false, tickformat: '.4g' }
      }, { responsive: true, displayModeBar: false });
    }

    function renderOverview() {
      const el = document.getElementById('tab-overview');
      const s = DATA.series;
      el.innerHTML = `
        <div class="kpi-grid">
          ${kpiCard('BTC price', s.btc_price_usd, 'USD')}
          ${kpiCard('MVRV', s.mvrv_ratio)}
          ${kpiCard('SOPR', s.sopr_usd_all)}
          ${kpiCard('NVT', s.nvt_ratio)}
          ${kpiCard('Realized price', s.realized_price_usd, 'USD')}
          ${kpiCard('Active addresses', s.active_addresses_tx)}
        </div>
        <div class="chart-grid">
          <div class="chart-card" id="ov_mvrv"></div>
          <div class="chart-card" id="ov_nvt"></div>
          <div class="chart-card" id="ov_sopr"></div>
          <div class="chart-card" id="ov_price"></div>
        </div>
      `;
      plotLine('ov_mvrv', s.mvrv_ratio, 'MVRV Ratio', '#f7931a');
      plotLine('ov_nvt', s.nvt_ratio, 'NVT Ratio', '#a78bfa');
      plotLine('ov_sopr', s.sopr_usd_all, 'SOPR', '#22d3ee');
      plotLine('ov_price', s.btc_price_usd, 'BTC Price (USD)', '#4ade80');
    }

    function renderMetrics() {
      const el = document.getElementById('tab-metrics');
      const notes = DATA.metric_notes || {};
      const keys = Object.keys(DATA.series).filter(k => !(DATA.hidden_metrics || []).includes(k));
      const pills = keys.map(k => {
        const title = (DATA.meta[k] && DATA.meta[k].title) || k;
        const active = selectedMetrics.includes(k) ? 'selected' : '';
        return `<span class="metric-pill ${active}" data-key="${k}">${title}</span>`;
      }).join('');
      const charts = selectedMetrics.map(k => {
        const caveat = notes[k] && notes[k].footnote ? `<div class="caption">${notes[k].footnote}</div>` : '';
        return `<div class="chart-card"><div id="m_${k}"></div>${caveat}</div>`;
      }).join('');
      el.innerHTML = `
        <div class="metric-picker" id="metricPicker">${pills}</div>
        <div class="chart-grid">${charts || '<p class="caption">Select one or more metrics above.</p>'}</div>
      `;
      el.querySelectorAll('.metric-pill').forEach(p => {
        p.addEventListener('click', () => {
          const k = p.dataset.key;
          if (selectedMetrics.includes(k)) {
            selectedMetrics = selectedMetrics.filter(x => x !== k);
          } else {
            selectedMetrics.push(k);
          }
          renderMetrics();
        });
      });
      selectedMetrics.forEach(k => {
        const title = (DATA.meta[k] && DATA.meta[k].title) || k;
        plotLine(`m_${k}`, DATA.series[k], title, '#f7931a');
      });
    }

    function renderHodl() {
      const el = document.getElementById('tab-hodl');
      const cohorts = Object.entries(DATA.hodl_cohorts);
      const tableRows = cohorts.map(([key, label]) => {
        const s = DATA.series[key] || [];
        const pt = s.length ? s[s.length - 1] : null;
        return { label, share: pt ? pt[1] * 100 : null, asOf: pt ? pt[0] : '-' };
      }).filter(r => r.share !== null).sort((a, b) => b.share - a.share);

      el.innerHTML = `
        <div class="chart-card tall" id="hodl_chart"></div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Cohort</th><th>Share</th><th>As of</th></tr></thead>
            <tbody>
              ${tableRows.map(r => `<tr><td>${r.label}</td><td>${r.share.toFixed(2)}%</td><td>${r.asOf}</td></tr>`).join('')}
            </tbody>
          </table>
        </div>
        <div class="caption">Cohort shares are fractions from CoreCharts, converted to percent.</div>
      `;

      const traces = cohorts.map(([key, label], idx) => {
        const rows = filterWindow(DATA.series[key] || []);
        return {
          x: rows.map(r => r[0]),
          y: rows.map(r => r[1] * 100),
          type: 'scatter',
          mode: 'lines',
          stackgroup: 'one',
          name: label,
          line: { color: HODL_COLORS[idx % HODL_COLORS.length], width: 0.6 },
          hovertemplate: `%{x}<br>%{y:.2f}%<extra>${label}</extra>`
        };
      });
      Plotly.newPlot('hodl_chart', traces, {
        title: { text: 'HODL Waves - share of circulating supply by last-on-chain age', font: { size: 14, color: '#e8ecf3' } },
        height: 480,
        paper_bgcolor: '#0e1117',
        plot_bgcolor: '#0e1117',
        font: { color: '#e8ecf3', family: 'Inter, sans-serif' },
        margin: { l: 50, r: 20, t: 60, b: 30 },
        hovermode: 'x unified',
        legend: { orientation: 'h', yanchor: 'bottom', y: 1.02 },
        xaxis: { gridcolor: '#1e2642', zeroline: false },
        yaxis: { gridcolor: '#1e2642', zeroline: false, title: '% of supply', range: [0, 100] }
      }, { responsive: true, displayModeBar: false });
    }

    function renderSupply() {
      const el = document.getElementById('tab-supply');
      const keys = DATA.cohort_metrics;
      el.innerHTML = `<div class="chart-grid">${keys.map(k => `<div class="chart-card" id="sup_${k}"></div>`).join('')}</div>`;
      keys.forEach(k => {
        const title = (DATA.meta[k] && DATA.meta[k].title) || k;
        plotLine(`sup_${k}`, DATA.series[k], title, '#f7931a');
      });
    }

    function renderNetwork() {
      const el = document.getElementById('tab-network');
      const mp = DATA.mempool || {};
      const fees = mp.fees || {};
      const stats = mp.mempool || {};
      const diff = mp.difficulty || {};
      const hrRows = ((mp.hashrate && mp.hashrate.hashrates) || []).map(r => [
        new Date(r.timestamp * 1000).toISOString().slice(0, 10),
        r.avgHashrate / 1e18
      ]);
      const cm = DATA.coinmetrics || {};
      const bg = DATA.bgeometrics || {};

      el.innerHTML = `
        <div class="kpi-grid kpi-grid-4">
          <div class="kpi-card"><div class="kpi-label">Fastest fee</div><div class="kpi-value">${fees.fastestFee ?? '-'} sat/vB</div></div>
          <div class="kpi-card"><div class="kpi-label">30 min fee</div><div class="kpi-value">${fees.halfHourFee ?? '-'} sat/vB</div></div>
          <div class="kpi-card"><div class="kpi-label">Mempool count</div><div class="kpi-value">${fmt(Number(stats.count || 0))}</div></div>
          <div class="kpi-card"><div class="kpi-label">Retarget</div><div class="kpi-value">${diff.difficultyChange !== undefined ? Number(diff.difficultyChange).toFixed(2) + '%' : '-'}</div></div>
        </div>
        <div class="chart-grid">
          <div class="chart-card" id="net_fees"></div>
          <div class="chart-card" id="net_mp_hr"></div>
          <div class="chart-card" id="net_cc_hr"></div>
          <div class="chart-card" id="net_med_fee"></div>
          ${cm.AdrActCnt && cm.AdrActCnt.length ? '<div class="chart-card" id="net_cm_adr"></div>' : ''}
          ${bg['fee-market'] && bg['fee-market'].length ? '<div class="chart-card" id="net_bg_fee"></div>' : ''}
        </div>
        <div class="caption">Mempool size: ${fmt(Number(stats.vsize || 0))} vB | total fees: ${fmt(Number(stats.total_fee || 0))} sats</div>
      `;

      Plotly.newPlot('net_fees', [{
        x: ['Fastest', '30 min', '1 hour', 'Economy', 'Minimum'],
        y: ['fastestFee', 'halfHourFee', 'hourFee', 'economyFee', 'minimumFee'].map(k => fees[k] || 0),
        type: 'bar',
        marker: { color: '#f7931a' }
      }], {
        title: { text: 'Recommended fee rates (sat/vB)', font: { size: 14, color: '#e8ecf3' } },
        height: 300,
        paper_bgcolor: '#0e1117',
        plot_bgcolor: '#0e1117',
        font: { color: '#e8ecf3', family: 'Inter, sans-serif' },
        margin: { l: 40, r: 20, t: 45, b: 30 },
        yaxis: { gridcolor: '#1e2642' }
      }, { responsive: true, displayModeBar: false });

      plotLine('net_mp_hr', hrRows, 'Hash rate (EH/s, mempool.space)', '#60a5fa');
      plotLine('net_cc_hr', DATA.series.hashrate_ehs, 'Hash rate (EH/s, CoreCharts)', '#60a5fa');
      plotLine('net_med_fee', DATA.series.feerate_p50_svb, 'Median fee rate (sat/vB)', '#fbbf24');
      if (cm.AdrActCnt && cm.AdrActCnt.length) plotLine('net_cm_adr', cm.AdrActCnt, 'Active addresses (Coin Metrics)', '#34d399');
      if (bg['fee-market'] && bg['fee-market'].length) plotLine('net_bg_fee', bg['fee-market'], 'Fee market (BGeometrics)', '#fbbf24');
    }

    function renderStructure() {
      const el = document.getElementById('tab-structure');
      const ms = DATA.market_structure || {};
      const price = DATA.series.btc_price_usd || [];
      el.innerHTML = `
        <div class="kpi-grid kpi-grid-4">
          ${kpiCard('Mayer Multiple', ms.mayer_multiple)}
          ${kpiCard('14D RSI', ms.rsi_14)}
          ${kpiCard('30D Realized Vol (%)', ms.realized_vol_30d)}
          ${kpiCard('Drawdown from ATH (%)', ms.drawdown_ath_pct)}
        </div>
        <div class="chart-grid">
          <div class="chart-card" id="ms_sma"></div>
          <div class="chart-card" id="ms_mayer"></div>
          <div class="chart-card" id="ms_rsi"></div>
          <div class="chart-card" id="ms_vol"></div>
          <div class="chart-card" id="ms_dd"></div>
        </div>
      `;

      const pWin = filterWindow(price);
      const s50 = filterWindow(ms.sma_50 || []);
      const s200 = filterWindow(ms.sma_200 || []);
      Plotly.newPlot('ms_sma', [
        { x: pWin.map(r => r[0]), y: pWin.map(r => r[1]), type: 'scatter', mode: 'lines', name: 'BTC Price', line: { color: '#4ade80', width: 2 } },
        { x: s50.map(r => r[0]), y: s50.map(r => r[1]), type: 'scatter', mode: 'lines', name: '50D SMA', line: { color: '#22d3ee', width: 1.5 } },
        { x: s200.map(r => r[0]), y: s200.map(r => r[1]), type: 'scatter', mode: 'lines', name: '200D SMA', line: { color: '#f7931a', width: 1.5 } }
      ], {
        title: { text: 'BTC Price vs 50D & 200D SMA', font: { size: 14, color: '#e8ecf3' } },
        height: 300, paper_bgcolor: '#0e1117', plot_bgcolor: '#0e1117',
        font: { color: '#e8ecf3', family: 'Inter, sans-serif' },
        margin: { l: 50, r: 20, t: 50, b: 30 }, hovermode: 'x unified',
        legend: { orientation: 'h', yanchor: 'bottom', y: 1.02 },
        xaxis: { gridcolor: '#1e2642', zeroline: false },
        yaxis: { gridcolor: '#1e2642', zeroline: false }
      }, { responsive: true, displayModeBar: false });

      plotLine('ms_mayer', ms.mayer_multiple, 'Mayer Multiple (Price / 200D SMA)', '#f7931a');
      plotLine('ms_rsi', ms.rsi_14, '14-Day RSI', '#a78bfa');
      plotLine('ms_vol', ms.realized_vol_30d, '30-Day Realized Volatility (Annualized %)', '#fbbf24');
      plotLine('ms_dd', ms.drawdown_ath_pct, 'Drawdown from ATH (%)', '#f87171');
    }

    function renderDerivatives() {
      const el = document.getElementById('tab-derivatives');
      const d = DATA.derivatives || {};
      const okx = d.okx || {};
      const db = d.deribit || {};
      el.innerHTML = `
        <div class="kpi-grid kpi-grid-4">
          <div class="kpi-card"><div class="kpi-label">OKX 8h Funding</div><div class="kpi-value">${okx.funding_rate_pct !== undefined ? okx.funding_rate_pct.toFixed(4) + '%' : '-'}</div><div class="kpi-delta neutral">APR: ${okx.funding_apr_pct !== undefined ? okx.funding_apr_pct.toFixed(2) + '%' : '-'}</div></div>
          <div class="kpi-card"><div class="kpi-label">OKX Open Interest</div><div class="kpi-value">${fmt(okx.open_interest_usd, 'USD')}</div><div class="kpi-delta neutral">${fmt(okx.open_interest_btc)} BTC</div></div>
          <div class="kpi-card"><div class="kpi-label">OKX Perp Basis</div><div class="kpi-value">${okx.basis_pct !== null && okx.basis_pct !== undefined ? okx.basis_pct.toFixed(3) + '%' : '-'}</div><div class="kpi-delta neutral">Perp ${fmt(okx.perp_price, 'USD')} vs Idx ${fmt(okx.index_price, 'USD')}</div></div>
          <div class="kpi-card"><div class="kpi-label">Deribit Perp OI</div><div class="kpi-value">${fmt(db.open_interest_usd, 'USD')}</div><div class="kpi-delta neutral">8h Funding: ${db.funding_8h_pct !== undefined ? db.funding_8h_pct.toFixed(4) + '%' : '-'}</div></div>
        </div>
        <div class="chart-grid">
          <div class="chart-card" id="drv_funding" style="grid-column: 1 / -1;"></div>
        </div>
        <div class="caption">Live keyless derivatives snapshot from OKX (BTC-USDT-SWAP) and Deribit (BTC-PERPETUAL).</div>
      `;
      const fh = okx.funding_history_pct || [];
      if (fh.length) {
        Plotly.newPlot('drv_funding', [{
          x: fh.map(r => r[0]),
          y: fh.map(r => r[1]),
          type: 'bar',
          marker: { color: fh.map(r => r[1] >= 0 ? '#4ade80' : '#f87171') }
        }], {
          title: { text: 'OKX BTC-USDT-SWAP 8h Funding Rate History (%)', font: { size: 14, color: '#e8ecf3' } },
          height: 340, paper_bgcolor: '#0e1117', plot_bgcolor: '#0e1117',
          font: { color: '#e8ecf3', family: 'Inter, sans-serif' },
          margin: { l: 50, r: 20, t: 45, b: 40 },
          xaxis: { gridcolor: '#1e2642' },
          yaxis: { gridcolor: '#1e2642', title: '%' }
        }, { responsive: true, displayModeBar: false });
      }
    }

    function renderMacro() {
      const el = document.getElementById('tab-macro');
      const m = DATA.macro || {};
      el.innerHTML = `
        <div class="kpi-grid kpi-grid-4">
          ${kpiCard('US Dollar Index (Broad)', m.DTWEXBGS)}
          ${kpiCard('US 10Y Treasury Yield (%)', m.DGS10)}
          ${kpiCard('Fed Total Assets ($M)', m.WALCL)}
          ${kpiCard('10Y Breakeven Inflation (%)', m.T10YIE)}
        </div>
        <div class="chart-grid">
          <div class="chart-card" id="mac_dxy"></div>
          <div class="chart-card" id="mac_10y"></div>
          <div class="chart-card" id="mac_fed"></div>
          <div class="chart-card" id="mac_inf"></div>
        </div>
        <div class="caption">Macro data sourced from Federal Reserve Economic Data (FRED) public CSV endpoints.</div>
      `;
      plotLine('mac_dxy', m.DTWEXBGS || [], 'US Dollar Index (Broad, DTWEXBGS)', '#60a5fa');
      plotLine('mac_10y', m.DGS10 || [], 'US 10Y Treasury Yield (%, DGS10)', '#f7931a');
      plotLine('mac_fed', m.WALCL || [], 'Federal Reserve Total Assets ($M, WALCL)', '#4ade80');
      plotLine('mac_inf', m.T10YIE || [], '10Y Breakeven Inflation Rate (%, T10YIE)', '#a78bfa');
    }

    function crossSourceMvrv() {
      const notes = DATA.metric_notes || {};
      const maxGapMs = (DATA.max_source_age_gap_days || 7) * 86400 * 1000;
      const candidates = [
        { name: 'CoreCharts', rows: DATA.series.mvrv_ratio, color: '#f7931a' },
        { name: 'Coin Metrics', rows: DATA.coinmetrics && DATA.coinmetrics.CapMVRVCur, color: '#4ade80' },
        { name: 'BGeometrics', rows: DATA.bgeometrics && DATA.bgeometrics.mvrv, color: '#a78bfa' },
        { name: 'OnChainLab', rows: DATA.onchainlab && DATA.onchainlab.mvrv && DATA.onchainlab.mvrv.series, color: '#22d3ee', noteKey: 'onchainlab_mvrv' }
      ];
      const included = [];
      const omitted = [];
      const live = candidates.filter(c => {
        if (c.noteKey && notes[c.noteKey] && notes[c.noteKey].excluded) {
          omitted.push({ name: c.name, reason: notes[c.noteKey].excluded, known: true });
          return false;
        }
        return c.rows && c.rows.length;
      });
      const newest = Math.max(...live.map(c => Date.parse(c.rows[c.rows.length - 1][0])));
      live.forEach(c => {
        const last = c.rows[c.rows.length - 1][0];
        if (newest - Date.parse(last) > maxGapMs) {
          omitted.push({ name: c.name, reason: `stale \u2014 last ${last}`, known: false });
        } else {
          included.push(c);
        }
      });
      return { included, omitted };
    }

    function renderSources() {
      const el = document.getElementById('tab-sources');
      const rows = DATA.status_rows.map(r => `
        <tr>
          <td><strong>${r.Source}</strong></td>
          <td>${r['Used for']}</td>
          <td><span class="badge badge-${r.Status.split(' ')[0]}">${r.Status}</span></td>
          <td>${r['Latest data']}</td>
          <td>${r.Notes}</td>
        </tr>
      `).join('');

      el.innerHTML = `
        <div class="table-wrap">
          <table>
            <thead><tr><th>Source</th><th>Used for</th><th>Status</th><th>Latest data</th><th>Notes</th></tr></thead>
            <tbody>${rows}</tbody>
          </table>
        </div>
        <div class="chart-card tall" id="mvrv_compare" style="margin-top: 16px;"></div>
        <div class="caption">Values differ because each provider uses its own heuristics. Compare shape and direction, not exact levels.</div>
        <div class="sources-links">
          <strong>Sources</strong>
          <ul>
            <li><a href="https://corecharts.com/" target="_blank">CoreCharts</a> - primary keyless JSON API</li>
            <li><a href="https://onchainlab.net/" target="_blank">OnChainLab</a> - free JSON/CSV downloads</li>
            <li><a href="https://bgeometrics.com/api" target="_blank">BGeometrics</a> - keyless daily API, 7-day delay on market metrics</li>
            <li><a href="https://docs.coinmetrics.io/api-reference" target="_blank">Coin Metrics Community API</a> - keyless v4 timeseries</li>
            <li><a href="https://mempool.space/docs/api/rest" target="_blank">mempool.space API</a> - real-time fees and mining</li>
            <li><a href="https://fred.stlouisfed.org/" target="_blank">FRED (St. Louis Fed)</a> - keyless macro CSV series</li>
            <li><a href="https://www.okx.com/docs-v5/en/" target="_blank">OKX</a> &amp; <a href="https://docs.deribit.com/" target="_blank">Deribit</a> - keyless public derivatives snapshots</li>
          </ul>
        </div>
      `;

      const cs = crossSourceMvrv();
      const traces = cs.included.map(({ name, rows, color }) => {
        const w = filterWindow(rows);
        return {
          x: w.map(r => r[0]),
          y: w.map(r => r[1]),
          type: 'scatter',
          mode: 'lines',
          name,
          line: { color, width: 2 }
        };
      });
      if (cs.omitted.length) {
        const cap = el.querySelector('.caption');
        cap.textContent += ' Omitted: ' + cs.omitted.map(o => `${o.name} (${o.reason})`).join('; ') + '.';
      }
      Plotly.newPlot('mvrv_compare', traces, {
        title: { text: 'MVRV cross-source comparison', font: { size: 14, color: '#e8ecf3' } },
        height: 420,
        paper_bgcolor: '#0e1117',
        plot_bgcolor: '#0e1117',
        font: { color: '#e8ecf3', family: 'Inter, sans-serif' },
        margin: { l: 50, r: 20, t: 60, b: 30 },
        hovermode: 'x unified',
        legend: { orientation: 'h', yanchor: 'bottom', y: 1.02 },
        xaxis: { gridcolor: '#1e2642', zeroline: false },
        yaxis: { gridcolor: '#1e2642', zeroline: false, title: 'MVRV' }
      }, { responsive: true, displayModeBar: false });
    }

    function renderCurrentTab() {
      if (!DATA) return;
      if (currentTab === 'overview') renderOverview();
      else if (currentTab === 'metrics') renderMetrics();
      else if (currentTab === 'hodl') renderHodl();
      else if (currentTab === 'supply') renderSupply();
      else if (currentTab === 'network') renderNetwork();
      else if (currentTab === 'structure') renderStructure();
      else if (currentTab === 'derivatives') renderDerivatives();
      else if (currentTab === 'macro') renderMacro();
      else if (currentTab === 'sources') renderSources();
    }

    document.getElementById('tabBar').addEventListener('click', (e) => {
      const btn = e.target.closest('.tab-btn');
      if (!btn) return;
      currentTab = btn.dataset.tab;
      document.querySelectorAll('.tab-btn').forEach(b => b.classList.toggle('active', b === btn));
      document.querySelectorAll('.tab-panel').forEach(p => p.classList.toggle('active', p.id === `tab-${currentTab}`));
      renderCurrentTab();
    });

    function buildAiSummary() {
      const s = DATA.series || {};
      const mp = DATA.mempool || {};
      const fees = mp.fees || {};
      const stats = mp.mempool || {};
      const diff = mp.difficulty || {};
      const notes = DATA.metric_notes || {};
      const hidden = new Set(DATA.hidden_metrics || []);
      const footnoted = new Set(DATA.footnote_metrics || []);
      const exportDays = DATA.export_lookback_days || 1095;
      const lookbackLabel = `${exportDays} days (3 years)`;
      const lines = [
        `# Analysis Instructions`,
        `Produce an independent, intellectually honest, and sceptical assessment of Bitcoin's market conditions from the snapshot below (covering on-chain, price/market structure, derivatives, liquidity, and macro where available).`,
        `- Use independent judgement; do not force a predetermined framework or bullish/bearish conclusion, and do not manufacture a narrative if evidence is mixed or insufficient.`,
        `- Distinguish direct data observations from interpretations/hypotheses, and separate short-term, intermediate-term, and longer-term structure.`,
        `- Respect the Flags, timestamps, and provisional bar status below; assess data quality, freshness, and comparability before relying on any metric, and treat "-" or omitted feeds as unavailable (not zero).`,
        `- Prioritise evidence by relevance/reliability, examine cross-domain relationships and contradictions, consider alternative explanations, and explicitly state what material evidence is missing (e.g., ETF flows, exchange reserves, order flow, liquidations).`,
        `- Calibrate your confidence for major conclusions with supporting/weakening evidence, and do not force a trading recommendation.`,
        ``,
        `Address: (1) what is actually happening, (2) what on-chain data suggests about investor behaviour/valuation, (3) what price structure reveals about the regime, (4) what derivatives positioning and liquidity/macro conditions suggest, (5) where domains confirm or contradict each other, (6) the most plausible explanation and credible alternatives, (7) missing evidence, and (8) calibrated confidence + regime outlook (short/intermediate/long-term).`,
        ``,
        `# Bitcoin On-Chain Metrics Snapshot`,
        `## Flags`,
        ...['onchainlab_mvrv', 'nvt_ratio_adj', 'sopr_usd_lth']
          .filter(k => notes[k] && notes[k].flag)
          .map(k => `- ${notes[k].flag}`),
        ``,
        `- Primary data as of: ${DATA.as_of}`,
        `- Built at: ${DATA.generated_at}`,
        `- Export lookback window: ${lookbackLabel}`,
        `- Last daily bar: ${DATA.last_bar_status || 'unknown'}`,
        ``,
        `## Core Metrics (latest, 30d change, and ${lookbackLabel} range)`
      ];

      Object.keys(s).forEach(key => {
        if (hidden.has(key) || footnoted.has(key)) return;
        const rows = s[key] || [];
        const w = filterWindow(rows);
        if (!rows.length) return;
        const [lastDate, lastVal] = rows[rows.length - 1];
        const meta = DATA.meta[key] || {};
        const unit = meta.unit || '';
        const title = meta.title || key;
        const d30 = change30d(rows);
        const d30Str = d30 === null ? 'n/a' : `${d30 >= 0 ? '+' : ''}${d30.toFixed(1)}%`;
        let rangeStr = '';
        if (w.length) {
          const vals = w.map(r => r[1]);
          const minV = Math.min(...vals);
          const maxV = Math.max(...vals);
          rangeStr = ` | ${lookbackLabel} min=${fmt(minV, unit)}, max=${fmt(maxV, unit)}`;
        }
        lines.push(`- ${title} (${key}): ${fmt(lastVal, unit)} (as of ${lastDate}, 30d: ${d30Str}${rangeStr})`);
      });
      (DATA.footnote_metrics || []).forEach(k => {
        if (notes[k] && notes[k].footnote) lines.push(``, `* ${notes[k].footnote}`);
      });

      lines.push(``, `## HODL Waves (% of circulating supply)`);
      Object.entries(DATA.hodl_cohorts || {}).forEach(([key, label]) => {
        const rows = s[key] || [];
        if (rows.length) {
          const [d, v] = rows[rows.length - 1];
          lines.push(`- ${label}: ${(v * 100).toFixed(2)}% (as of ${d})`);
        }
      });

      lines.push(``, `## Live Network & Mempool (mempool.space)`);
      lines.push(`- Recommended fees (sat/vB): fastest=${fees.fastestFee ?? '-'}, 30m=${fees.halfHourFee ?? '-'}, 1h=${fees.hourFee ?? '-'}, economy=${fees.economyFee ?? '-'}, min=${fees.minimumFee ?? '-'}`);
      lines.push(`- Mempool: count=${stats.count ?? '-'}, vsize=${stats.vsize ?? '-'} vB, total_fee=${stats.total_fee ?? '-'} sats`);
      lines.push(`- Difficulty retarget estimate: ${diff.difficultyChange !== undefined ? Number(diff.difficultyChange).toFixed(2) + '%' : '-'}`);

      lines.push(``, `## Cross-Source MVRV`);
      const cs = crossSourceMvrv();
      cs.included.forEach(({ name, rows }) => {
        const [d, v] = rows[rows.length - 1];
        lines.push(`- ${name}: ${fmt(v)} (as of ${d})`);
      });
      cs.omitted.filter(o => !o.known).forEach(o => lines.push(`- Omitted ${o.name}: ${o.reason}`));

      const ms = DATA.market_structure || {};
      lines.push(``, `## Market Structure (computed from BTC Price)`);
      [
        ['50D SMA', ms.sma_50, 'USD'],
        ['200D SMA', ms.sma_200, 'USD'],
        ['Mayer Multiple', ms.mayer_multiple, ''],
        ['14D RSI', ms.rsi_14, ''],
        ['30D Realized Vol (%)', ms.realized_vol_30d, ''],
        ['Drawdown from ATH (%)', ms.drawdown_ath_pct, '']
      ].forEach(([label, rows, u]) => {
        if (rows && rows.length) {
          const [d, v] = rows[rows.length - 1];
          lines.push(`- ${label}: ${fmt(v, u)} (as of ${d})`);
        }
      });

      const drv = DATA.derivatives || {};
      const okx = drv.okx || {};
      const db = drv.deribit || {};
      lines.push(``, `## Derivatives (OKX & Deribit)`);
      if (okx.funding_rate_pct !== undefined) {
        lines.push(`- OKX BTC-USDT-SWAP: 8h funding=${okx.funding_rate_pct.toFixed(4)}% (APR=${okx.funding_apr_pct.toFixed(2)}%), OI=${fmt(okx.open_interest_usd, 'USD')} (${fmt(okx.open_interest_btc)} BTC), basis=${okx.basis_pct !== null ? okx.basis_pct.toFixed(3) + '%' : '-'}`);
      }
      if (db.open_interest_usd !== undefined) {
        lines.push(`- Deribit BTC-PERPETUAL: 8h funding=${db.funding_8h_pct.toFixed(4)}%, OI=${fmt(db.open_interest_usd, 'USD')}, basis=${db.basis_pct !== null ? db.basis_pct.toFixed(3) + '%' : '-'}`);
      }

      const mac = DATA.macro || {};
      lines.push(``, `## Macro Environment (FRED)`);
      [
        ['US Dollar Index (DTWEXBGS)', mac.DTWEXBGS],
        ['US 10Y Treasury Yield % (DGS10)', mac.DGS10],
        ['Fed Total Assets $M (WALCL)', mac.WALCL],
        ['10Y Breakeven Inflation % (T10YIE)', mac.T10YIE]
      ].forEach(([label, rows]) => {
        if (rows && rows.length) {
          const [d, v] = rows[rows.length - 1];
          const d30 = change30d(rows);
          const d30Str = d30 === null ? 'n/a' : `${d30 >= 0 ? '+' : ''}${d30.toFixed(1)}%`;
          lines.push(`- ${label}: ${fmt(v)} (as of ${d}, 30d: ${d30Str})`);
        }
      });

      return lines.join('\\n');
    }

    document.getElementById('copyMetricsBtn').addEventListener('click', async () => {
      if (!DATA) return;
      const btn = document.getElementById('copyMetricsBtn');
      const text = buildAiSummary();
      try {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          await navigator.clipboard.writeText(text);
        } else {
          const ta = document.createElement('textarea');
          ta.value = text;
          ta.style.position = 'fixed';
          ta.style.opacity = '0';
          document.body.appendChild(ta);
          ta.select();
          document.execCommand('copy');
          document.body.removeChild(ta);
        }
        btn.textContent = 'Copied!';
        setTimeout(() => { btn.textContent = 'Copy metrics for AI'; }, 2000);
      } catch (err) {
        alert('Failed to copy metrics: ' + err.message);
      }
    });

    document.getElementById('refreshMempoolBtn').addEventListener('click', async () => {
      const btn = document.getElementById('refreshMempoolBtn');
      btn.disabled = true;
      btn.textContent = 'Refreshing...';
      try {
        const [fees, mempool, difficulty, hashrate] = await Promise.all([
          fetch('https://mempool.space/api/v1/fees/recommended').then(r => r.json()),
          fetch('https://mempool.space/api/mempool').then(r => r.json()),
          fetch('https://mempool.space/api/v1/difficulty-adjustment').then(r => r.json()),
          fetch('https://mempool.space/api/v1/mining/hashrate/1m').then(r => r.json()),
        ]);
        DATA.mempool = { fees, mempool, difficulty, hashrate };
        if (currentTab === 'network') renderNetwork();
      } catch (err) {
        alert('Failed to refresh mempool.space: ' + err.message);
      } finally {
        btn.disabled = false;
        btn.textContent = 'Refresh live mempool';
      }
    });

    fetch('data.json')
      .then(r => r.json())
      .then(payload => {
        DATA = payload;
        selectedMetrics = DATA.default_metrics.filter(k => !(DATA.hidden_metrics || []).includes(k));
        document.getElementById('subtitle').textContent =
          `Free, keyless sources only · Primary data as of ${DATA.as_of} · Built ${DATA.generated_at}`;
        renderCurrentTab();
      })
      .catch(err => {
        document.getElementById('subtitle').textContent = 'Failed to load data.json: ' + err.message;
      });
  </script>
</body>
</html>
"""


def last_bar_status(as_of: str, now_utc: dt.datetime | None = None) -> str:
    utc_today = (now_utc or dt.datetime.utcnow()).strftime("%Y-%m-%d")
    if as_of >= utc_today:
        return "provisional (updates until 00:00 UTC)"
    return "final"


def build(out_dir: Path = Path("dist")) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    status_rows: list[dict[str, str]] = []

    def add_status(name: str, purpose: str, state: str, as_of: str, note: str) -> None:
        status_rows.append(
            {"Source": name, "Used for": purpose, "Status": state, "Latest data": as_of, "Notes": note}
        )

    meta = src.corecharts_meta()
    series, cc_errors = src.corecharts_series(ALL_KEYS)
    overview = src.corecharts_overview()
    latest_dates = [rows[-1][0] for rows in series.values() if rows]
    as_of = max(latest_dates) if latest_dates else "unknown"
    add_status(
        "CoreCharts",
        "MVRV, SOPR, NVT, HODL waves, cohorts, network",
        "OK" if not cc_errors else "PARTIAL",
        as_of,
        f"Primary keyless API; {len(series)} series" + (f"; {len(cc_errors)} metric errors" if cc_errors else ""),
    )

    onchainlab: dict[str, dict[str, Any]] = {}
    try:
        for slug in ("mvrv",):
            s, ocl_date = src.onchainlab_series(slug)
            onchainlab[slug] = {"series": s, "as_of": ocl_date}
        add_status("OnChainLab", "MVRV cross-check", "OK", onchainlab["mvrv"]["as_of"] or "-", "Free keyless JSON series")
    except Exception as exc:
        add_status("OnChainLab", "MVRV cross-check", "ERROR", "-", str(exc)[:140])

    coinmetrics: dict[str, src.Series] = {}
    try:
        for metric in ("CapMVRVCur", "AdrActCnt"):
            coinmetrics[metric] = src.coinmetrics_series(metric)
        cm_as_of = max((rows[-1][0] for rows in coinmetrics.values() if rows), default="-")
        add_status("Coin Metrics Community", "MVRV, active addresses", "OK", cm_as_of, "Keyless v4; SOPR/NVT/age bands are paid-only")
    except Exception as exc:
        add_status("Coin Metrics Community", "MVRV, active addresses", "ERROR", "-", str(exc)[:140])

    mempool: dict[str, Any] = {}
    try:
        mempool = src.mempool_snapshot()
        add_status(
            "mempool.space",
            "Live fees, mempool, difficulty, hashrate",
            "OK",
            dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
            "Real-time REST (also refreshable live in browser)",
        )
    except Exception as exc:
        add_status("mempool.space", "Live fees, mempool, difficulty, hashrate", "ERROR", "-", str(exc)[:140])

    bgeometrics: dict[str, src.Series] = {}
    try:
        for metric in ("fee-market", "mvrv"):
            bgeometrics[metric] = src.bgeometrics_series(metric)
        bg_as_of = max((rows[-1][0] for rows in bgeometrics.values() if rows), default="-")
        add_status("BGeometrics", "Fee market / MVRV cross-check", "OK", bg_as_of, "Free: last 4 years, 15 calls/day limit")
    except Exception as exc:
        add_status("BGeometrics", "Fee market / MVRV cross-check", "ERROR", "-", str(exc)[:140])

    macro: dict[str, src.Series] = {}
    try:
        for sid in src.FRED_SERIES:
            macro[sid] = src.fred_series(sid)
        fred_as_of = max((rows[-1][0] for rows in macro.values() if rows), default="-")
        add_status("FRED", "USD index, 10Y yield, Fed assets, 10Y breakeven", "OK", fred_as_of, "Free keyless public CSV")
    except Exception as exc:
        add_status("FRED", "USD index, 10Y yield, Fed assets, 10Y breakeven", "ERROR", "-", str(exc)[:140])

    derivatives: dict[str, Any] = {}
    try:
        derivatives = src.derivatives_snapshot()
        add_status(
            "OKX / Deribit",
            "Perp funding, open interest, futures basis",
            "OK",
            dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
            "Free keyless public REST",
        )
    except Exception as exc:
        add_status("OKX / Deribit", "Perp funding, open interest, futures basis", "ERROR", "-", str(exc)[:140])

    market_structure = src.market_structure(series.get("btc_price_usd", []))

    add_status("Glassnode", "MVRV, SOPR, NVT", "NOT USED", "-", "API key required; Light tier is 14 days / 50 calls per day")
    add_status("Checkonchain", "MVRV, SOPR, NVT, HODL charts", "NOT USED", "-", "UI-only; no official CSV/JSON download")
    add_status("Bitcoin Magazine Pro", "HODL waves, cohorts", "NOT USED", "-", "API and CSV require paid Pro plan")

    payload = {
        "generated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "as_of": as_of,
        "last_bar_status": last_bar_status(as_of),
        "meta": meta,
        "series": series,
        "overview": overview,
        "onchainlab": onchainlab,
        "coinmetrics": coinmetrics,
        "mempool": mempool,
        "bgeometrics": bgeometrics,
        "macro": macro,
        "derivatives": derivatives,
        "market_structure": market_structure,
        "status_rows": status_rows,
        "hodl_cohorts": src.HODL_COHORTS,
        "default_metrics": src.DEFAULT_METRICS,
        "cohort_metrics": src.COHORT_METRICS,
        "metric_notes": src.METRIC_NOTES,
        "hidden_metrics": src.HIDDEN_METRICS,
        "footnote_metrics": src.FOOTNOTE_METRICS,
        "export_lookback_days": src.EXPORT_LOOKBACK_DAYS,
        "max_source_age_gap_days": src.MAX_SOURCE_AGE_GAP_DAYS,
    }

    (out_dir / "data.json").write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    (out_dir / "index.html").write_text(HTML_TEMPLATE, encoding="utf-8")
    print(f"Built {out_dir / 'index.html'} and {out_dir / 'data.json'} (as_of={as_of})")


if __name__ == "__main__":
    build()
