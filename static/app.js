/* AlphaVault Quant Lab SPA Controller */

const STATE = {
  overview: null,
  selectedBranch: null,
  activeBenchmark: "SPY",
  currentDetail: null,
  scaleMode: "linear",
  charts: {},
  lastSimResult: null,
  lastCustomResult: null,
  lastCustomSpec: null,
  searchResults: [],
  savedPapers: [],
  catalogPapers: [],
  sourcesOverview: null,
  governance: null,
  robustnessLeaderboard: null,
  lastPortfolio: null,
  factorySelectedIds: null,
  lastBlenderRes: null,
  blenderBenchActive: new Set(["SPY", "QQQ", "BAL_60_40", "GLD"]),
  blenderChartMode: "nav",
  cadenceSnap: null,
  cadenceActiveRes: null,
  cadenceMode: "param",
  cadenceChartMode: "nav",
  cadenceInspectFreq: "1Y",
  cadenceSubTab: "overview",
  cockpitAiDesk: null,
  aiDeskSymbol: "BTCUSD",
  aiDeskSubTab: "committee",
  aiDeskOfSym: "BTCUSDT",
  aiDeskOptCcy: "BTC",
  aiDeskOptMode: "2d",
  aiDeskOptMpExp: null,
  aiDesk3dYaw: -0.62,
  aiDesk3dPitch: 0.48,
  aiDesk3dSpin: false,
  aiDesk3dRaf: null,
  cockpitMedsoopa: null,
  msSubTab: "har",
  cockpitGlobalIntel: null,
  giSubTab: "audit",
  cockpitWhaleFlows: null,
  wfSubTab: "consensus",
  wfEntityId: "berkshire",
  wfTicHorizon: "12m",
  wfCryptoCoin: "bitcoin",
  cockpitFrontierQuant: null,
  fqSubTab: "aci",
  fqRenderedTabs: {},
  fqAciEqAsset: "SPY",
  fqAciEqMode: "weekly",
  fqPsyAsset: "SPY",
  fqLastAciCalc: null,
  fqLastPsyCalc: null,
  fqLastAcCalc: null,
  fqLastFfdCalc: null,
  fqErrors: {},
  metaReport: null,
  allWeatherReport: null,
  exnessNexusReport: null,
  clenowAdaptiveReport: null,
  clenowSectorFilter: "all",
  clenowEventFilter: "all",
  globalRotationReport: null,
  kellyCompounderReport: null,
  velocitySurgeReport: null,
  velRadarFilter: "all",
  externalGauntlet: null,
  extGauntletFilter: "all",
  cockpitOverview: null,
  cockpitTicket: null,
  cockpitEventRisk: null,
  cockpitEvFilter: "all",
  cockpitForward: null,
  cockpitSelectedFwdId: null,
  cockpitCrisis: null,
  cockpitCrisisId: "covid_2020",
  cockpitThai: null,
  cockpitDslPresets: null,
  cockpitQFLab: null,
  qpScreener: null,
  qpViewMode: "overview",
  qpSort: { key: "sharpe", dir: "desc" },
  qpToggles: { passOnly: false, crisis2022: false, eliteRob: false, highOos: false },
  quantAcademy: null,
  acPillar: "all",
  acXrayId: "qp_shannon_rebal_premium",
  quantVIReport: null,
  viScreenerFilter: "all",
  viScreenerSearch: "",
  rebalanceTracker: null,
  brokerPlannerMeta: null,
  brokerPlan: null,
  bpFxUserEdited: false,
  exnessPlannerMeta: null,
  exnessPlan: null,
  exFxUserEdited: false,
  exHistYear: "recent_24",
  exHistSearch: "",
  mt5BotsReport: null,
  mt5RiskMode: "balanced",
  mt5SelectedAsset: "XAUUSD",
  mt5ChartScope: "portfolio",
  mt5CodeTab: "single",
  corrViewMode: "normal",
  lastOverlay: null,
  alertSettings: null,
  exMultiStress: null,
  pulseTailCorrMode: "crisis",
  myPortfolios: [],
  myActivePortfolioId: "pf_main",
  myPortfolioTrades: [],
  myPortfolioPrices: null,
  myPortfolioCustomPrices: {},
  myPortfolioDismissedSplits: {},
  mpFetchedSplitTickers: new Set(),
  myPortfolioCompare: "none",
  myPortfolioFilterType: "all",
  myPortfolioFilterSearch: "",
  myPortfolioUndoStack: [],
  myPortfolioSyncKey: "",
  myPortfolioUpdatedAt: "",
  myPortfolioLastSyncAt: "",
  myPortfolioSyncStatus: "idle",
  myPortfolioSyncError: "",
  mpSyncPushTimer: null,
  mpSyncLastPullMs: 0,
  mpSyncSuppressPush: false,
  mpFormLastField: "amount",
  mpeLockMode: "qty",
  mpeContextTrades: [],
  mpeOriginalTrade: null,
  mpeTicker: "",
  trackerTrackId: "kelly_hyper",
  trackerYear: "recent_24",
  trackerBucket: "all",
  trackerTicker: "",
  trackerEventType: "all",
  dataVersion: null,
  autoSyncStatus: null,
  selectedRiskTier: null,
  tiersFilterMode: "all",
  tiersSortBy: "cagr",
  marketPulse: null,
  pulseAssetTab: "indices_bonds",
  pulseMoverTf: "1m",
  pulseNewsTopic: "market",
  pulseNewsQuery: "",
  pulseNewsData: null,
  pulseArenaIds: null,
  pulseArenaScale: "linear",
  alphaRegen: null,
  regenSelectedId: null,
  regenActivePlan: null,
  _factoryQueueRunning: false,
  _interactiveBusy: false,
};

const $ = (id) => document.getElementById(id);

function fmtNum(v, digits = 2, suffix = "") {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return "-";
  return `${Number(v).toFixed(digits)}${suffix}`;
}

function fmtSigned(v, digits = 2, suffix = "") {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return "-";
  const n = Number(v);
  return `${n > 0 ? "+" : ""}${n.toFixed(digits)}${suffix}`;
}

function govPillHtml(tier, sizePct = null) {
  const t = String(tier || "GREEN").toUpperCase();
  const cls = t === "RED" ? "gov-red" : (t === "YELLOW" ? "gov-yellow" : "gov-green");
  const sizeStr = sizePct !== null && sizePct !== undefined ? ` ${Number(sizePct).toFixed(0)}%` : "";
  return `<span class="gov-pill ${cls}" title="Traffic-Light Alpha Decay Governance"><span class="gov-dot"></span>${t}${sizeStr}</span>`;
}

function dsrBadgeHtml(dsr) {
  if (dsr === null || dsr === undefined || Number.isNaN(Number(dsr))) return "";
  return `<span class="badge badge-dsr" title="Deflated Sharpe Ratio (Bailey &amp; López de Prado)">DSR ${Number(dsr).toFixed(2)}</span>`;
}

function robGradeClass(grade) {
  const g = String(grade || "C").toUpperCase();
  if (g === "A+" || g === "A") return "grade-a";
  if (g === "B") return "grade-b";
  if (g === "C") return "grade-c";
  return "grade-f";
}

function robBadgeHtml(score, grade, hasParam = false) {
  if (score === null || score === undefined || Number.isNaN(Number(score))) return "";
  const g = String(grade || "-");
  const cls = robGradeClass(g);
  const tag = hasParam ? "MC+Perturb" : "MC";
  return `<span class="badge badge-rob ${cls}" title="Monte Carlo &amp; Robustness Score (${tag})">🛡️ Rob ${g} (${Number(score).toFixed(0)})</span>`;
}

function lsBadgeHtml(isBidirectional) {
  if (!isBidirectional) return "";
  return `<span class="badge badge-ls" title="เปิดได้ทั้งฝั่งซื้อ (Long/Buy) และฝั่งขาย (Short/Sell) ในกลยุทธ์เดียว">⇅ LONG + SHORT</span>`;
}

function aiBadgeHtml(strategyId) {
  if (!String(strategyId || "").startsWith("ai_")) return "";
  return `<span class="badge badge-ai" title="กลยุทธ์วิจัยและออกแบบใหม่โดย Antigravity AI Quant Researcher">✦ AI INVENTED</span>`;
}

function riskTierBadgeHtml(rp) {
  if (!rp || !rp.tier_id) return "";
  return `<span class="badge" style="background:rgba(15,23,42,0.75);border:1px solid ${rp.tier_color || "#38bdf8"};color:${rp.tier_color || "#38bdf8"};" title="${rp.tier_rule || ""}">${rp.tier_icon || ""} ${rp.tier_name_en}</span>`;
}

function rescueBadgeHtml(rp) {
  if (!rp || !rp.is_rescued) return "";
  if (rp.rescue_category === "HIGH_RETURN_DD_REJECT") {
    return `<span class="badge badge-rescue" title="กำไรดีแต่ถูกเกณฑ์ 5 ข้อปัดตกเพราะความผันผวนหรือ MaxDD สูง">💎 High-Return Rescue</span>`;
  }
  return `<span class="badge badge-nearmiss" title="คุณภาพดี เฉียดเกณฑ์คัดกรอง">✨ Near-Miss</span>`;
}

function getActiveBenchmarkObj() {
  const list = STATE.overview?.benchmarks || [];
  const found = list.find((b) => b.id === STATE.activeBenchmark) || list[0];
  if (found) return found;
  const b = STATE.overview?.benchmark || {};
  return {
    id: b.ticker || "SPY",
    ticker: b.ticker || "SPY",
    name: "S&P 500 (SPY)",
    short: "SPY ★",
    color: "#f59e0b",
    cagr_pct: b.cagr_pct || 0,
    sharpe: b.sharpe || 0,
    oos_sharpe: b.oos_sharpe || 0,
    max_drawdown_pct: b.max_drawdown_pct || 0,
    calmar: b.calmar || 0,
    ann_vol_pct: b.ann_vol_pct || 0,
    full: b,
    dates: [],
    equity: [],
    dd: [],
    spark_dates: [],
    spark_equity: [],
  };
}

function alignBenchSeries(targetDates, srcDates, srcVals, rebase100 = false) {
  if (!targetDates?.length || !srcDates?.length || !srcVals?.length || srcDates.length !== srcVals.length) {
    return null;
  }
  const out = [];
  let j = 0;
  for (let i = 0; i < targetDates.length; i++) {
    const td = targetDates[i];
    while (j + 1 < srcDates.length && srcDates[j + 1] <= td) {
      j++;
    }
    out.push(Number(srcVals[j]));
  }
  if (rebase100 && out.length && out[0] > 0) {
    const base = out[0];
    return out.map((v) => Number(((v / base) * 100.0).toFixed(2)));
  }
  return out;
}

function showToast(msg, duration = 3200) {
  const el = $("toast");
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(showToast._timer);
  showToast._timer = setTimeout(() => el.classList.add("hidden"), duration);
}

async function apiFetch(url, options = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error || `HTTP ${res.status}`);
  }
  return data;
}

function isCompactViewport() {
  return window.innerWidth <= 768 || (window.innerWidth <= 1024 && window.innerHeight <= 540);
}

function getOrCreateChart(domId) {
  const el = $(domId);
  if (!el || typeof echarts === "undefined") return null;
  if (STATE.charts[domId]) {
    return STATE.charts[domId];
  }
  const chart = echarts.init(el, null, { renderer: "canvas" });
  const origSetOption = chart.setOption;
  chart.setOption = function mobileAwareSetOption(opt, ...rest) {
    let finalOpt = opt;
    if (isCompactViewport() && opt && typeof opt === "object" && !Array.isArray(opt)) {
      finalOpt = { ...opt };
      if (finalOpt.tooltip && typeof finalOpt.tooltip === "object" && !Array.isArray(finalOpt.tooltip)) {
        finalOpt.tooltip = { ...finalOpt.tooltip, confine: true };
      }
      if (finalOpt.legend && typeof finalOpt.legend === "object" && !Array.isArray(finalOpt.legend) && !finalOpt.legend.type) {
        finalOpt.legend = { ...finalOpt.legend, type: "scroll" };
      }
      if (finalOpt.grid && typeof finalOpt.grid === "object" && !Array.isArray(finalOpt.grid) && finalOpt.grid.containLabel === undefined) {
        finalOpt.grid = { ...finalOpt.grid, containLabel: true };
      }
    }
    return origSetOption.call(chart, finalOpt, ...rest);
  };
  STATE.charts[domId] = chart;
  return chart;
}

function resizeVisibleCharts() {
  requestAnimationFrame(() => {
    Object.values(STATE.charts).forEach((ch) => {
      try {
        const dom = ch && ch.getDom ? ch.getDom() : null;
        if (!dom || dom.offsetParent === null) return;
        ch.resize();
      } catch (_) {}
    });
  });
}

window.addEventListener("resize", resizeVisibleCharts);
window.addEventListener("orientationchange", () => setTimeout(resizeVisibleCharts, 250));

// ===========================================================================
// Navigation Tabs
// ===========================================================================
document.querySelectorAll(".nav-tab").forEach((btn) => {
  btn.addEventListener("click", () => {
    const view = btn.dataset.view;
    document.querySelectorAll(".nav-tab").forEach((b) => b.classList.toggle("active", b === btn));
    document.querySelectorAll(".view-section").forEach((sec) => {
      sec.classList.toggle("active", sec.id === `view-${view}`);
    });
    if (view === "tiers") {
      renderRiskTiersView();
    }
    if (view === "lab") {
      if (!STATE.qpScreener) loadQuantpediaScreener();
      else renderQuantpediaAuditPanel(STATE.qpScreener);
      setTimeout(() => {
        ["chart-qp-shannon", "chart-qp-xau-ov"].forEach((id) => {
          try { STATE.charts[id]?.resize(); } catch (_) {}
        });
      }, 60);
    }
    if (view === "factory") {
      if (STATE.metaReport) renderMetaStrategyReport(STATE.metaReport);
      if (STATE.allWeatherReport) renderAllWeatherReport(STATE.allWeatherReport);
      if (STATE.exnessNexusReport) renderExnessNexusReport(STATE.exnessNexusReport);
      if (STATE.clenowAdaptiveReport) renderClenowAdaptiveReport(STATE.clenowAdaptiveReport);
      if (STATE.globalRotationReport) renderGlobalRotationReport(STATE.globalRotationReport);
      if (STATE.kellyCompounderReport) renderKellyCompounderReport(STATE.kellyCompounderReport);
      if (STATE.velocitySurgeReport) renderVelocitySurgeReport(STATE.velocitySurgeReport);
      if (STATE.quantVIReport) renderQuantVIReport(STATE.quantVIReport);
      if (STATE.rebalanceTracker) renderRebalanceTracker();
      if (STATE.brokerPlan) renderBrokerPlan(STATE.brokerPlan);
      if (STATE.exnessPlan) renderExnessPlanner(STATE.exnessPlan);
      if (STATE.mt5BotsReport) renderMT5BotsDashboard();
      if (STATE.governance) renderGovernanceDashboard();
      if (STATE.alphaRegen) renderAlphaRegenDashboard();
      if (STATE.cadenceActiveRes) renderCadencePanel(STATE.cadenceActiveRes);
      else loadAlphaRegenCadence();
      if (STATE.blenderSnap) renderBlenderPanel(STATE.blenderSnap);
      else loadBlenderSnapshot();
      _loadFactoryReportsQueued();
    }
    if (view === "portfolio") {
      if (!STATE.myPortfolioPrices) loadMyPortfolioPrices();
      else renderMyPortfolio();
      if (!STATE.blenderSnap) loadBlenderSnapshot().then(() => _mpPopulateAttributionModels());
      else _mpPopulateAttributionModels();
      if (STATE.myPortfolioSyncKey && Date.now() - Number(STATE.mpSyncLastPullMs || 0) > 12000) {
        _mpCloudPull({ mode: "auto", silent: true });
      }
    }
    if (view === "pulse") {
      if (!STATE.marketPulse) loadMarketPulse(false);
      else renderMarketPulse();
    }
    if (view === "sources") {
      if (!STATE.alertSettings) loadAlertSettings();
    }
    if (view === "research") {
      if (!STATE.externalGauntlet) loadExternalGauntlet();
      else renderExternalGauntlet(STATE.externalGauntlet);
    }
    if (view === "cockpit") {
      loadLiveCockpitAll();
    }
    if (view === "academy") {
      if (!STATE.quantAcademy) loadQuantAcademy();
      else renderQuantAcademy(STATE.quantAcademy);
      setTimeout(() => {
        ["chart-ac-dd", "chart-ac-rp", "chart-ac-branch-strip", "chart-ac-branch-bar", "chart-ac-ef", "chart-ac-garch", "chart-ac-pca", "chart-ac-vrp", "chart-ac-bs", "chart-ac-dca"].forEach((id) => {
          try { STATE.charts[id]?.resize(); } catch (_) {}
        });
      }, 60);
    }
    resizeVisibleCharts();
    if (isCompactViewport()) {
      window.scrollTo({ top: 0, behavior: "instant" });
    }
  });
});

document.querySelectorAll(".factory-jump-pill").forEach((pill) => {
  pill.addEventListener("click", () => {
    const sel = pill.dataset.jump;
    const target = sel ? document.querySelector(sel) : null;
    if (!target) return;
    document.querySelectorAll(".factory-jump-pill").forEach((p) => p.classList.toggle("active", p === pill));
    target.scrollIntoView({ behavior: "smooth", block: "start" });
  });
});

// ===========================================================================
// Render Overview (KPIs, Branches, Frontier Scatter, Stock Cards, Lab Table)
// ===========================================================================
function renderOverview() {
  const ov = STATE.overview;
  if (!ov) return;

  const { summary, benchmark, benchmarks, criteria, data_info, branches, strategies } = ov;
  const activeBench = getActiveBenchmarkObj();

  $("nav-stock-count").textContent = summary.passed_count;
  $("nav-lab-count").textContent = summary.total_tested;
  if ($("nav-tiers-count")) $("nav-tiers-count").textContent = summary.total_tested;

  if (data_info && data_info.start_date) {
    $("data-range-text").textContent = `${data_info.start_date} → ${data_info.end_date} (${data_info.rows} bars)`;
  }

  // Hero KPIs
  $("kpi-pass-rate").textContent = `${summary.passed_count} / ${summary.total_tested}`;
  $("kpi-pass-sub").textContent = `ผ่านเกณฑ์ขึ้นคลัง ${summary.passed_count} กลยุทธ์ • ไม่ผ่าน ${summary.failed_count} กลยุทธ์`;

  $("kpi-avg-sharpe").textContent = fmtNum(summary.avg_stock_sharpe, 2);
  $("kpi-spy-compare").textContent = `เทียบ ${activeBench.name}: Sharpe ${fmtNum(activeBench.sharpe, 2)} • CAGR ${fmtNum(activeBench.cagr_pct, 1)}%`;
  if ($("active-bench-pill")) {
    $("active-bench-pill").textContent = `กำลังเทียบกับ: ${activeBench.name}`;
  }

  $("kpi-top-sharpe").textContent = fmtNum(summary.top_sharpe_value, 2);
  $("kpi-top-sharpe-name").textContent = summary.top_sharpe_strategy;

  $("kpi-best-dd").textContent = fmtNum(summary.best_dd_value, 1, "%");
  $("kpi-best-dd-name").textContent = summary.best_dd_strategy;

  $("gate-summary-chip").textContent =
    `Gate: Sharpe ≥ ${criteria.min_sharpe} • OOS ≥ ${criteria.min_oos_sharpe} • MaxDD ≥ ${criteria.max_drawdown_pct}% • CAGR ≥ ${criteria.min_cagr_pct}% • Calmar ≥ ${criteria.min_calmar}`;

  // Criteria Inputs
  $("crit-min-sharpe").value = criteria.min_sharpe;
  $("crit-min-oos").value = criteria.min_oos_sharpe;
  $("crit-max-dd").value = criteria.max_drawdown_pct;
  $("crit-min-cagr").value = criteria.min_cagr_pct;
  $("crit-min-calmar").value = criteria.min_calmar;

  // Populate Branch filter select in Lab & Catalog
  ["lab-branch-filter", "catalog-branch-filter"].forEach((selId) => {
    const sel = $(selId);
    if (!sel) return;
    const prevSel = sel.value;
    sel.innerHTML = `<option value="all">ทุกแขนง (All Branches)</option>` +
      branches.map((b) => `<option value="${b.id}">${b.name_th}</option>`).join("");
    sel.value = prevSel || "all";
  });

  if ($("lab-tier-filter") && ov.risk_tiers) {
    const prevTier = $("lab-tier-filter").value;
    $("lab-tier-filter").innerHTML = `<option value="all">ทุกโปรไฟล์เสี่ยง/DD (All 6 Tiers)</option>` +
      `<option value="rescued">💎 กำไรดีที่ถูกปัดตก &amp; เฉียดเกณฑ์</option>` +
      ov.risk_tiers.map((t) => `<option value="${t.id}">${t.icon} ${t.name_en} (${t.count})</option>`).join("");
    $("lab-tier-filter").value = prevTier || "all";
  }

  renderBenchmarkStrip(benchmarks || []);
  renderBranches(branches);
  renderFrontierChart(strategies, benchmark, benchmarks || []);
  renderStockCards(strategies, branches);
  renderLabTable(strategies);
  renderRiskTiersView();
  renderCuratedPapers(strategies);
  renderFactoryStrategySelector(strategies);
}

function renderBenchmarkStrip(benchmarks) {
  const box = $("benchmark-strip");
  if (!box) return;
  if (!benchmarks || !benchmarks.length) {
    box.innerHTML = "";
    return;
  }
  box.innerHTML = benchmarks.map((b) => {
    const isAct = STATE.activeBenchmark === b.id;
    return `
      <button type="button" class="bench-card ${isAct ? "active" : ""}" data-bench="${b.id}" style="--bench-color:${b.color}">
        <div class="bench-head">
          <span class="bench-name">${b.name}</span>
          <span class="bench-cat">${b.category}</span>
        </div>
        <div class="bench-stats">
          <div>CAGR: <strong class="${b.cagr_pct >= 0 ? "text-emerald" : "text-rose"}">${fmtNum(b.cagr_pct, 1, "%")}</strong></div>
          <div>Sharpe: <strong class="text-cyan">${fmtNum(b.sharpe, 2)}</strong></div>
          <div>OOS: <strong>${fmtNum(b.oos_sharpe, 2)}</strong></div>
          <div>MaxDD: <strong class="text-rose">${fmtNum(b.max_drawdown_pct, 1, "%")}</strong></div>
        </div>
      </button>
    `;
  }).join("");

  box.querySelectorAll(".bench-card").forEach((el) => {
    el.addEventListener("click", () => {
      STATE.activeBenchmark = el.dataset.bench;
      renderOverview();
      if (!$("strategy-modal").classList.contains("hidden") && STATE.currentDetail) {
        if ($("modal-bench-select")) $("modal-bench-select").value = STATE.activeBenchmark;
        renderPerfMetricsTable(STATE.currentDetail.backtest.metrics);
        renderModalCharts(STATE.currentDetail.backtest.equity);
      }
    });
  });
}

function renderBranches(branches) {
  const grid = $("branch-grid");
  grid.innerHTML = branches.map((b) => {
    const isSelected = STATE.selectedBranch === b.id;
    const pillClass = b.passed_count > 0 ? "has-pass" : "no-pass";
    return `
      <button class="branch-card ${isSelected ? "selected" : ""}" data-branch="${b.id}" style="--branch-color:${b.color}">
        <div class="branch-name">${b.name_th}</div>
        <div class="branch-stat-row">
          <span class="branch-pass-pill ${pillClass}">ผ่าน ${b.passed_count}/${b.total_count}</span>
          <span style="color:var(--text-dim);font-size:11px;">คลิกกรอง</span>
        </div>
      </button>
    `;
  }).join("");

  grid.querySelectorAll(".branch-card").forEach((el) => {
    el.addEventListener("click", () => {
      const bid = el.dataset.branch;
      STATE.selectedBranch = STATE.selectedBranch === bid ? null : bid;
      renderOverview();
    });
  });
}

function renderFrontierChart(strategies, benchmark, benchmarks = []) {
  const chart = getOrCreateChart("chart-frontier");
  if (!chart) return;

  const passPts = [];
  const failPts = [];
  strategies.forEach((s) => {
    const mddAbs = Math.abs(Number(s.full.max_drawdown_pct || 0));
    const cagr = Number(s.full.cagr_pct || 0);
    const pt = {
      name: s.name_en,
      strategyId: s.id,
      value: [mddAbs, cagr, Number(s.full.sharpe || 0), Number(s.out_of_sample.sharpe || 0)],
    };
    if (s.passed) passPts.push(pt);
    else failPts.push(pt);
  });

  const benchList = benchmarks && benchmarks.length
    ? benchmarks
    : [{ id: "SPY", name: "SPY Buy & Hold (Benchmark)", short: "SPY ★", color: "#f59e0b", ...benchmark }];
  const benchPts = benchList.map((b) => {
    const isAct = b.id === STATE.activeBenchmark;
    return {
      name: `${b.name} (Benchmark)`,
      value: [Math.abs(Number(b.max_drawdown_pct || 0)), Number(b.cagr_pct || 0), Number(b.sharpe || 0), Number(b.oos_sharpe || 0)],
      symbolSize: isAct ? 20 : 14,
      itemStyle: {
        color: b.color || "#f59e0b",
        borderColor: isAct ? "#ffffff" : "transparent",
        borderWidth: isAct ? 1.5 : 0,
      },
      label: { show: true, position: "top", formatter: b.short || `${b.id} ★`, color: b.color || "#fcd34d", fontSize: isAct ? 12 : 10.5, fontWeight: isAct ? 700 : 500 },
    };
  });

  chart.setOption({
    backgroundColor: "transparent",
    grid: { left: 56, right: 26, top: 32, bottom: 44 },
    tooltip: {
      trigger: "item",
      backgroundColor: "#0f172a",
      borderColor: "#334155",
      textStyle: { color: "#e2e8f0", fontFamily: "Noto Sans Thai, Inter, sans-serif", fontSize: 12 },
      formatter: (p) => {
        const [dd, cagr, sh, oos] = p.value;
        return `<strong>${p.data.name}</strong><br/>CAGR: <b>${cagr.toFixed(2)}%</b><br/>Max Drawdown: <b>-${dd.toFixed(2)}%</b><br/>Sharpe: <b>${sh.toFixed(2)}</b> (OOS: ${oos.toFixed(2)})`;
      },
    },
    legend: {
      top: 0,
      right: 10,
      textStyle: { color: "#94a3b8", fontSize: 11.5 },
      data: ["ผ่านเกณฑ์ (Stock)", "ไม่ผ่านเกณฑ์", "Multi-Asset Benchmarks ★"],
    },
    xAxis: {
      type: "value",
      name: "Max Drawdown Magnitude (%)",
      nameLocation: "middle",
      nameGap: 26,
      nameTextStyle: { color: "#94a3b8", fontSize: 11 },
      axisLabel: { color: "#94a3b8", formatter: (v) => `-${v}%` },
      splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } },
    },
    yAxis: {
      type: "value",
      name: "CAGR (%)",
      nameTextStyle: { color: "#94a3b8", fontSize: 11 },
      axisLabel: { color: "#94a3b8", formatter: (v) => `${v}%` },
      splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } },
    },
    series: [
      {
        name: "ผ่านเกณฑ์ (Stock)",
        type: "scatter",
        symbolSize: 16,
        itemStyle: { color: "#10b981", shadowBlur: 12, shadowColor: "rgba(16,185,129,0.5)" },
        label: { show: true, position: "top", formatter: (p) => p.data.name.split("(")[0].trim(), color: "#a7f3d0", fontSize: 10.5 },
        data: passPts,
      },
      {
        name: "ไม่ผ่านเกณฑ์",
        type: "scatter",
        symbolSize: 11,
        itemStyle: { color: "#f43f5e", opacity: 0.78 },
        label: { show: true, position: "right", formatter: (p) => p.data.strategyId, color: "#94a3b8", fontSize: 10 },
        data: failPts,
      },
      {
        name: "Multi-Asset Benchmarks ★",
        type: "scatter",
        symbol: "diamond",
        symbolSize: 15,
        itemStyle: { color: "#f59e0b" },
        data: benchPts,
      },
    ],
  }, true);

  chart.off("click");
  chart.on("click", (params) => {
    if (params.data && params.data.strategyId) {
      openStrategyModal(params.data.strategyId);
    }
  });
}

function buildSparklineSvg(stratArr, benchArr) {
  if (!stratArr || stratArr.length < 2) return "";
  const w = 176, h = 58, pad = 4;
  const all = [...stratArr, ...(benchArr || [])].filter((x) => Number.isFinite(x));
  const min = Math.min(...all);
  const max = Math.max(...all);
  const span = Math.max(max - min, 1);

  const toPoints = (arr) => arr.map((v, idx) => {
    const x = pad + (idx / (arr.length - 1)) * (w - pad * 2);
    const y = h - pad - ((v - min) / span) * (h - pad * 2);
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  }).join(" ");

  const stratPts = toPoints(stratArr);
  const benchPts = benchArr && benchArr.length === stratArr.length ? toPoints(benchArr) : "";

  return `
    <svg viewBox="0 0 ${w} ${h}" class="spark-box" preserveAspectRatio="none">
      ${benchPts ? `<polyline fill="none" stroke="#64748b" stroke-width="1.3" stroke-dasharray="3 2" points="${benchPts}" />` : ""}
      <polyline fill="none" stroke="#10b981" stroke-width="2" points="${stratPts}" />
    </svg>
  `;
}

function renderStockCards(strategies, branches) {
  const grid = $("stock-grid");
  let filtered = strategies.filter((s) => s.passed);
  if (STATE.selectedBranch) {
    filtered = filtered.filter((s) => s.branch_id === STATE.selectedBranch);
    const b = branches.find((x) => x.id === STATE.selectedBranch);
    $("stock-filter-label").textContent = `กำลังกรองเฉพาะแขนง: ${b ? b.name_th : STATE.selectedBranch} (${filtered.length} กลยุทธ์ที่ผ่านเกณฑ์)`;
  } else {
    $("stock-filter-label").textContent = `แสดงกลยุทธ์ที่ผ่านเกณฑ์ครบทั้ง 5 ข้อทั้งหมด (${filtered.length} กลยุทธ์)`;
  }

  if (filtered.length === 0) {
    grid.innerHTML = `
      <div class="empty-state">
        <p style="margin:0 0 10px;">ยังไม่มีกลยุทธ์ในแขนงนี้ที่ผ่านเกณฑ์ทั้ง 5 ข้อ (Sharpe ≥ ${STATE.overview.criteria.min_sharpe}, MaxDD ≥ ${STATE.overview.criteria.max_drawdown_pct}%)</p>
        <button class="btn btn-outline btn-sm" onclick="document.querySelector('[data-view=lab]').click()">
          ไปดูผลทดสอบทั้งหมด &amp; สาเหตุที่ไม่ผ่านใน Validation Lab →
        </button>
      </div>
    `;
    return;
  }

  const activeBench = getActiveBenchmarkObj();
  grid.innerHTML = filtered.map((s) => {
    const weightsHtml = (s.latest_weights || []).slice(0, 4).map((w) => {
      const pct = Number(w.weight_pct);
      const isRisky = w.ticker !== "SHY" && s.is_bidirectional;
      const cls = isRisky ? (pct < 0 ? "is-short" : "is-long") : "";
      const dir = isRisky ? (pct < 0 ? "SELL " : "BUY +") : "";
      return `<span class="weight-chip ${cls}">${w.ticker}: ${dir}${pct.toFixed(1)}%</span>`;
    }).join("");
    let benchSpark = s.sparkline.benchmark;
    if (activeBench.id !== "SPY" && s.sparkline.dates?.length && activeBench.spark_dates?.length) {
      const aligned = alignBenchSeries(s.sparkline.dates, activeBench.spark_dates, activeBench.spark_equity, true);
      if (aligned) benchSpark = aligned;
    }
    const sparkSvg = buildSparklineSvg(s.sparkline.strategy, benchSpark);

    return `
      <article class="stock-card">
        <div class="card-top-row">
          <div class="badge-group">
            <span class="badge badge-pass">✓ PASS (${s.score}/${s.max_score})</span>
            <span class="badge badge-grade">Grade ${s.grade}</span>
            ${aiBadgeHtml(s.id)}
            ${lsBadgeHtml(s.is_bidirectional)}
            ${govPillHtml(s.decay_tier, s.recommended_size_pct)}
            ${dsrBadgeHtml(s.dsr)}
            ${robBadgeHtml(s.robustness_score, s.robustness_grade, s.has_param_perturbation)}
            <span class="badge badge-branch">${s.branch_name_th}</span>
            ${s.is_custom ? `<span class="badge badge-custom">Custom Paper</span>` : ""}
          </div>
          ${s.is_custom ? `<button class="btn btn-danger-ghost btn-xs" onclick="deleteCustomStrategy('${s.id}')">ลบ</button>` : ""}
        </div>

        <div>
          <h3 class="card-title-en">${s.name_en}</h3>
          <p class="card-title-th">${s.name_th}</p>
        </div>

        <div class="card-paper-line">
          📄 ${s.paper.authors} (${s.paper.year || "-"}) —
          ${s.paper.oa_url ? `<a href="${s.paper.oa_url}" target="_blank" rel="noopener noreferrer">${s.paper.title} ↗</a>` : s.paper.title}
        </div>

        <div class="spark-metrics-row">
          <div class="mini-metrics">
            <div><div class="mini-metric-label">CAGR (Net)</div><div class="mini-metric-val text-emerald">${fmtNum(s.full.cagr_pct, 2, "%")}</div></div>
            <div><div class="mini-metric-label">Sharpe</div><div class="mini-metric-val text-cyan">${fmtNum(s.full.sharpe, 2)}</div></div>
            <div><div class="mini-metric-label">OOS Sharpe</div><div class="mini-metric-val">${fmtNum(s.out_of_sample.sharpe, 2)}</div></div>
            <div><div class="mini-metric-label">Max DD</div><div class="mini-metric-val text-rose">${fmtNum(s.full.max_drawdown_pct, 1, "%")}</div></div>
            <div><div class="mini-metric-label">Calmar</div><div class="mini-metric-val">${fmtNum(s.full.calmar, 2)}</div></div>
            <div><div class="mini-metric-label">Win Month</div><div class="mini-metric-val">${fmtNum(s.full.win_month_pct, 0, "%")}</div></div>
          </div>
          <div>
            ${sparkSvg}
            <div class="spark-caption">เขียว: กลยุทธ์ | เทา: ${activeBench.id}</div>
          </div>
        </div>

        <p class="card-intuition">${s.intuition_th}</p>

        <div class="card-footer">
          <div class="weights-chips">${weightsHtml}</div>
          <button class="btn btn-primary btn-sm" onclick="openStrategyModal('${s.id}')">เจาะลึกกลไก &amp; กราฟ →</button>
        </div>
      </article>
    `;
  }).join("");
}

function _qpVal(s, key) {
  const p = (STATE.qpScreener?.strategy_profiles || {})[s.id] || {};
  switch (key) {
    case "name": return (s.name_en || s.id).toLowerCase();
    case "cagr": return Number(s.full?.cagr_pct ?? -999);
    case "sharpe": return Number(s.full?.sharpe ?? -999);
    case "oos_sharpe": return Number(s.out_of_sample?.sharpe ?? -999);
    case "is_sharpe": return Number(p.is_sharpe ?? -999);
    case "oos_cagr": return Number(p.oos_cagr_pct ?? s.out_of_sample?.cagr_pct ?? -999);
    case "mdd": return Number(s.full?.max_drawdown_pct ?? -999);
    case "calmar": return Number(s.full?.calmar ?? -999);
    case "turnover": return Number(s.full?.ann_turnover_pct ?? 99999);
    case "ret2022": return Number(p.ret_2022_pct ?? -999);
    case "rob": return Number(p.rob_score ?? s.robustness_score ?? -999);
    case "mc_p5": return Number(p.rob_mc_p5 ?? -999);
    case "edge_p": return p.rob_edge_p !== null && p.rob_edge_p !== undefined ? Number(p.rob_edge_p) : 99;
    case "plateau": return Number(p.rob_plateau_pct ?? -999);
    case "delay": return Number(p.rob_delay_ret ?? -999);
    case "score": return Number(s.score ?? 0);
    default: return Number(s.full?.sharpe ?? -999);
  }
}

function _getFilteredLabStrategies(strategies) {
  const profiles = STATE.qpScreener?.strategy_profiles || {};
  const q = ($("qp-search-input")?.value || "").trim().toLowerCase();
  const bFilter = $("lab-branch-filter")?.value || "all";
  const tFilter = $("lab-tier-filter")?.value || "all";
  const sFilter = $("lab-status-filter")?.value || "all";
  const mFilter = $("qp-market-filter")?.value || "all";
  const rbFilter = $("qp-rebal-filter")?.value || "all";
  const dFilter = $("qp-dir-filter")?.value || "all";
  const kwFilter = $("qp-keyword-filter")?.value || "all";

  const minSrRaw = $("qp-min-sharpe")?.value;
  const minOosRaw = $("qp-min-oos")?.value;
  const maxDdRaw = $("qp-max-dd")?.value;
  const minRobRaw = $("qp-min-rob")?.value;
  const minSr = minSrRaw !== "" && minSrRaw !== undefined ? Number(minSrRaw) : null;
  const minOos = minOosRaw !== "" && minOosRaw !== undefined ? Number(minOosRaw) : null;
  const maxDd = maxDdRaw !== "" && maxDdRaw !== undefined ? Number(maxDdRaw) : null;
  const minRob = minRobRaw !== "" && minRobRaw !== undefined ? Number(minRobRaw) : null;
  const tg = STATE.qpToggles || {};

  let rows = [...(strategies || [])];
  if (bFilter !== "all") rows = rows.filter((s) => s.branch_id === bFilter);
  if (tFilter === "rescued") rows = rows.filter((s) => s.risk_profile?.is_rescued);
  else if (tFilter !== "all") rows = rows.filter((s) => s.risk_profile?.tier_id === tFilter);
  if (sFilter === "pass" || tg.passOnly) rows = rows.filter((s) => s.passed);
  if (sFilter === "fail" && !tg.passOnly) rows = rows.filter((s) => !s.passed);

  rows = rows.filter((s) => {
    const p = profiles[s.id] || {};
    if (mFilter !== "all" && !(p.markets || []).includes(mFilter)) return false;
    if (rbFilter !== "all" && p.rebalance !== rbFilter) return false;
    if (dFilter !== "all" && p.direction !== dFilter) return false;
    if (kwFilter !== "all" && !(p.keywords || []).includes(kwFilter)) return false;
    if (tg.crisis2022 && (p.ret_2022_pct === null || p.ret_2022_pct === undefined || Number(p.ret_2022_pct) < -5.0)) return false;
    const robVal = p.rob_score ?? s.robustness_score;
    if (tg.eliteRob && (robVal === null || robVal === undefined || Number(robVal) < 75.0)) return false;
    if (tg.highOos && Number(s.out_of_sample?.sharpe ?? -99) < 0.70) return false;
    if (minSr !== null && Number.isFinite(minSr) && Number(s.full?.sharpe ?? -99) < minSr) return false;
    if (minOos !== null && Number.isFinite(minOos) && Number(s.out_of_sample?.sharpe ?? -99) < minOos) return false;
    if (maxDd !== null && Number.isFinite(maxDd) && Number(s.full?.max_drawdown_pct ?? -999) < (maxDd > 0 ? -maxDd : maxDd)) return false;
    if (minRob !== null && Number.isFinite(minRob) && Number(robVal ?? -1) < minRob) return false;
    if (q) {
      const hay = [
        s.id, s.name_en, s.name_th, s.branch_name_th,
        ...(s.universe || []),
        ...(p.keywords || []),
        ...(p.markets || []),
        p.qp_ref?.id || "",
      ].join(" ").toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  const { key, dir } = STATE.qpSort || { key: "sharpe", dir: "desc" };
  const mult = dir === "asc" ? 1 : -1;
  rows.sort((a, b) => {
    const va = _qpVal(a, key);
    const vb = _qpVal(b, key);
    if (typeof va === "string" && typeof vb === "string") return va.localeCompare(vb) * mult;
    if (va !== vb) return (va - vb) * mult;
    return (b.passed - a.passed) || ((b.full?.sharpe || 0) - (a.full?.sharpe || 0));
  });
  return rows;
}

function _qpSortTh(label, key, isNum = false) {
  const cur = STATE.qpSort || {};
  const arrow = cur.key === key ? (cur.dir === "asc" ? " ▲" : " ▼") : "";
  return `<th class="${isNum ? "num" : ""}" data-qp-sort="${key}" style="cursor:pointer;user-select:none;">${label}${arrow}</th>`;
}

function _qpRefChip(qpRef) {
  if (!qpRef || !qpRef.id) return "";
  return `<a href="${_escHtml(qpRef.url)}" target="_blank" rel="noopener" class="badge" style="background:rgba(56,189,248,0.16);color:#7dd3fc;border:1px solid rgba(56,189,248,0.35);font-size:9.5px;text-decoration:none;">QP ${_escHtml(qpRef.id)}</a>`;
}

function renderLabTable(strategies) {
  const rows = _getFilteredLabStrategies(strategies);
  const totalCnt = (strategies || []).length;
  if ($("qp-match-count")) {
    const pCnt = rows.filter((r) => r.passed).length;
    $("qp-match-count").textContent = `แสดง ${rows.length} / ${totalCnt} กลยุทธ์ (${pCnt} PASS)`;
  }

  const mode = STATE.qpViewMode || "overview";
  const thead = $("lab-table-head");
  const tbody = $("lab-table-body");
  if (!tbody) return;
  const profiles = STATE.qpScreener?.strategy_profiles || {};

  if (thead) {
    if (mode === "is_oos") {
      thead.innerHTML = `<tr>
        ${_qpSortTh("กลยุทธ์ & ตลาด", "name")}
        <th>Rebal / ทิศทาง</th>
        ${_qpSortTh("IS SR", "is_sharpe", true)}
        ${_qpSortTh("OOS SR (2020+)", "oos_sharpe", true)}
        ${_qpSortTh("Full SR", "sharpe", true)}
        ${_qpSortTh("CAGR%", "cagr", true)}
        ${_qpSortTh("OOS CAGR%", "oos_cagr", true)}
        ${_qpSortTh("Max DD%", "mdd", true)}
        ${_qpSortTh("ปี 2022%", "ret2022", true)}
        ${_qpSortTh("Calmar", "calmar", true)}
        ${_qpSortTh("TO%", "turnover", true)}
        <th>ผล</th>
        <th></th>
      </tr>`;
    } else if (mode === "robustness") {
      thead.innerHTML = `<tr>
        ${_qpSortTh("กลยุทธ์ & Quantpedia Tags", "name")}
        <th>Markets</th>
        ${_qpSortTh("Rob Score", "rob", true)}
        ${_qpSortTh("MC P5 CAGR", "mc_p5", true)}
        ${_qpSortTh("Edge p-val", "edge_p", true)}
        ${_qpSortTh("Plateau%", "plateau", true)}
        ${_qpSortTh("T+2 Retain%", "delay", true)}
        ${_qpSortTh("ปี 2022%", "ret2022", true)}
        <th>DSR / Gov</th>
        <th></th>
      </tr>`;
    } else {
      thead.innerHTML = `<tr>
        ${_qpSortTh("กลยุทธ์ & งานวิจัย", "name")}
        <th>แขนง</th>
        <th>โปรไฟล์เสี่ยง/DD</th>
        ${_qpSortTh("CAGR%", "cagr", true)}
        ${_qpSortTh("Sharpe", "sharpe", true)}
        ${_qpSortTh("OOS SR", "oos_sharpe", true)}
        ${_qpSortTh("Max DD%", "mdd", true)}
        ${_qpSortTh("Calmar", "calmar", true)}
        ${_qpSortTh("TO%", "turnover", true)}
        <th>Firewall &amp; Gov</th>
        ${_qpSortTh("เกณฑ์", "score", true)}
        <th>ผลสรุป &amp; สาเหตุ</th>
        <th></th>
      </tr>`;
    }
    thead.querySelectorAll("th[data-qp-sort]").forEach((th) => {
      th.addEventListener("click", () => {
        const k = th.dataset.qpSort;
        if (STATE.qpSort.key === k) STATE.qpSort.dir = STATE.qpSort.dir === "desc" ? "asc" : "desc";
        else STATE.qpSort = { key: k, dir: (k === "name" || k === "edge_p" || k === "turnover") ? "asc" : "desc" };
        if (STATE.overview) renderLabTable(STATE.overview.strategies);
      });
    });
  }

  if (!rows.length) {
    tbody.innerHTML = `<tr><td colspan="13" style="text-align:center;color:var(--text-muted);padding:20px;">ไม่พบกลยุทธ์ที่ตรงกับเงื่อนไข Screener — ลองกด "↺ รีเซ็ตตัวกรอง"</td></tr>`;
    return;
  }

  const crit = STATE.overview?.criteria || { min_cagr_pct: 6, min_sharpe: 0.7, min_oos_sharpe: 0.55, max_drawdown_pct: -25 };
  tbody.innerHTML = rows.map((s) => {
    const p = profiles[s.id] || {};
    const rp = s.risk_profile || {};
    const qpChip = _qpRefChip(p.qp_ref);
    const r22 = p.ret_2022_pct;
    const r22Html = (r22 !== null && r22 !== undefined)
      ? `<span class="${Number(r22) >= 0 ? "text-emerald" : (Number(r22) >= -5 ? "text-amber" : "text-rose")}">${fmtSigned(r22, 1, "%")}</span>`
      : "-";

    if (mode === "is_oos") {
      return `<tr>
        <td>
          <strong>${_escHtml(s.name_en)}</strong> ${qpChip}
          <div style="font-size:10.5px;color:var(--text-muted);">${(p.markets || []).join(" • ")}</div>
        </td>
        <td><span class="badge badge-branch">${_escHtml(p.rebalance || "-")}</span> <span style="font-size:10px;color:${p.direction === "Long/Short" ? "#fb923c" : "#94a3b8"};">${_escHtml(p.direction || "Long-Only")}</span></td>
        <td class="num">${fmtNum(p.is_sharpe, 2)}</td>
        <td class="num ${s.out_of_sample.sharpe >= crit.min_oos_sharpe ? "text-emerald" : "text-rose"}"><strong>${fmtNum(s.out_of_sample.sharpe, 2)}</strong></td>
        <td class="num ${s.full.sharpe >= crit.min_sharpe ? "text-cyan" : ""}">${fmtNum(s.full.sharpe, 2)}</td>
        <td class="num ${s.full.cagr_pct >= crit.min_cagr_pct ? "text-emerald" : ""}">${fmtNum(s.full.cagr_pct, 2, "%")}</td>
        <td class="num">${fmtNum(p.oos_cagr_pct ?? s.out_of_sample?.cagr_pct, 2, "%")}</td>
        <td class="num ${s.full.max_drawdown_pct >= crit.max_drawdown_pct ? "text-emerald" : "text-rose"}">${fmtNum(s.full.max_drawdown_pct, 1, "%")}</td>
        <td class="num">${r22Html}</td>
        <td class="num">${fmtNum(s.full.calmar, 2)}</td>
        <td class="num">${fmtNum(s.full.ann_turnover_pct, 0, "%")}</td>
        <td><span class="badge ${s.passed ? "badge-pass" : "badge-fail"}">${s.passed ? `PASS ${s.grade}` : `FAIL ${s.score}/5`}</span></td>
        <td><button class="btn btn-outline btn-xs" onclick="openStrategyModal('${s.id}')">เจาะลึก</button></td>
      </tr>`;
    }

    if (mode === "robustness") {
      const kws = (p.keywords || []).filter((k) => !k.startsWith("QP ")).slice(0, 4).map((k) => `<span class="badge badge-branch" style="font-size:9.5px;padding:1px 5px;">${_escHtml(k)}</span>`).join(" ");
      return `<tr>
        <td>
          <strong>${_escHtml(s.name_en)}</strong> ${qpChip}
          <div style="margin-top:3px;display:flex;gap:3px;flex-wrap:wrap;">${kws}</div>
        </td>
        <td style="font-size:10.5px;color:#cbd5e1;">${(p.markets || []).join(", ")}</td>
        <td class="num">${robBadgeHtml(p.rob_score ?? s.robustness_score, p.rob_grade ?? s.robustness_grade, s.has_param_perturbation)}</td>
        <td class="num ${Number(p.rob_mc_p5 ?? -99) > 0 ? "text-emerald" : "text-amber"}">${p.rob_mc_p5 !== null && p.rob_mc_p5 !== undefined ? fmtNum(p.rob_mc_p5, 1, "%") : "-"}</td>
        <td class="num ${p.rob_edge_p !== null && p.rob_edge_p <= 0.10 ? "text-emerald" : ""}">${p.rob_edge_p !== null && p.rob_edge_p !== undefined ? fmtNum(p.rob_edge_p, 3) : "-"}</td>
        <td class="num">${p.rob_plateau_pct !== null && p.rob_plateau_pct !== undefined ? fmtNum(p.rob_plateau_pct, 0, "%") : "-"}</td>
        <td class="num">${p.rob_delay_ret !== null && p.rob_delay_ret !== undefined ? fmtNum(p.rob_delay_ret, 0, "%") : "-"}</td>
        <td class="num">${r22Html}</td>
        <td><div style="display:flex;gap:4px;align-items:center;flex-wrap:wrap;">${dsrBadgeHtml(s.dsr)}${govPillHtml(s.decay_tier)}</div></td>
        <td><button class="btn btn-outline btn-xs" onclick="openStrategyModal('${s.id}')">เจาะลึก</button></td>
      </tr>`;
    }

    const dots = (s.evaluation.checks || []).map((c) =>
      `<span class="chk-dot ${c.passed ? "ok" : "no"}" title="${c.label}: ${c.actual} (เกณฑ์ ${c.op} ${c.threshold})"></span>`
    ).join("");
    const reasons = (s.evaluation.failure_reasons_th || []);
    const reasonHtml = s.passed
      ? `<span class="badge badge-pass">✓ PASS (${s.grade})</span>`
      : `<span class="badge badge-fail">✕ FAIL (${s.score}/5)</span> ${rescueBadgeHtml(rp)}<div class="fail-reason-text">${reasons[0] || ""}</div>`;

    return `
      <tr>
        <td>
          <strong>${s.name_en}</strong> ${aiBadgeHtml(s.id)} ${lsBadgeHtml(s.is_bidirectional)} ${qpChip}
          <div style="font-size:11.5px;color:var(--text-muted);">${s.name_th}</div>
        </td>
        <td><span class="badge badge-branch">${s.branch_name_th.split("(")[0].trim()}</span></td>
        <td>${riskTierBadgeHtml(rp)}<div style="font-size:10.5px;color:var(--text-dim);margin-top:2px;">Vol ${fmtNum(s.full.ann_vol_pct, 1, "%")}</div></td>
        <td class="num ${s.full.cagr_pct >= crit.min_cagr_pct ? "text-emerald" : ""}">${fmtNum(s.full.cagr_pct, 2, "%")}</td>
        <td class="num ${s.full.sharpe >= crit.min_sharpe ? "text-cyan" : ""}">${fmtNum(s.full.sharpe, 2)}</td>
        <td class="num ${s.out_of_sample.sharpe >= crit.min_oos_sharpe ? "text-emerald" : "text-rose"}">${fmtNum(s.out_of_sample.sharpe, 2)}</td>
        <td class="num ${s.full.max_drawdown_pct >= crit.max_drawdown_pct ? "text-emerald" : "text-rose"}">${fmtNum(s.full.max_drawdown_pct, 2, "%")}</td>
        <td class="num">${fmtNum(s.full.calmar, 2)}</td>
        <td class="num">${fmtNum(s.full.ann_turnover_pct, 0, "%")}</td>
        <td>
          <div style="display:flex;align-items:center;gap:5px;flex-wrap:wrap;">
            ${govPillHtml(s.decay_tier)}
            ${dsrBadgeHtml(s.dsr)}
            ${robBadgeHtml(s.robustness_score, s.robustness_grade, s.has_param_perturbation)}
          </div>
        </td>
        <td><div class="checks-dots">${dots}</div> <span class="num" style="font-size:11px;margin-left:4px;">${s.score}/5</span></td>
        <td>${reasonHtml}</td>
        <td><button class="btn btn-outline btn-xs" onclick="openStrategyModal('${s.id}')">เจาะลึก</button></td>
      </tr>
    `;
  }).join("");
}

// ===========================================================================
// Strategy Deep-Dive Modal
// ===========================================================================
async function openStrategyModal(strategyId, defaultTab = "how") {
  try {
    const data = await apiFetch(`/api/strategies/${encodeURIComponent(strategyId)}`);
    STATE.currentDetail = data;
    STATE.lastSimResult = null;
    $("sim-result-box").classList.add("hidden");
    $("btn-sim-save").classList.add("hidden");

    const { meta, backtest } = data;
    const ev = backtest.metrics.evaluation || {};
    const fw = backtest.metrics.firewall || {};
    const dec = backtest.metrics.alpha_decay || {};
    const rob = backtest.metrics.robustness || null;
    const robSm = rob?.summary || {};
    const ls = backtest.metrics.long_short_stats || {};

    $("modal-badges").innerHTML = `
      <span class="badge ${ev.passed ? "badge-pass" : "badge-fail"}">${ev.passed ? "✓ PASSED STOCK" : "✕ REJECTED"} (${ev.score}/${ev.max_score})</span>
      <span class="badge badge-grade">Grade ${ev.grade}</span>
      ${riskTierBadgeHtml(data.risk_profile)}
      ${rescueBadgeHtml(data.risk_profile)}
      ${aiBadgeHtml(meta.id)}
      ${lsBadgeHtml(ls.is_bidirectional)}
      ${govPillHtml(dec.tier || "GREEN", dec.recommended_size_pct ?? 100)}
      ${dsrBadgeHtml(fw.dsr?.dsr)}
      ${robBadgeHtml(robSm.score, robSm.grade, robSm.has_param_perturbation)}
      <span class="badge badge-branch">${meta.branch ? meta.branch.name_th : meta.branch_id}</span>
    `;
    $("modal-title-en").textContent = meta.name_en;
    $("modal-title-th").textContent = meta.name_th;
    const jumpClwBtn = $("btn-modal-jump-clenow");
    if (jumpClwBtn) {
      jumpClwBtn.classList.toggle("hidden", !["stock_clenow_mom_rot", "stock_clenow_11sector_adaptive"].includes(meta.id));
    }
    const jumpGlbBtn = $("btn-modal-jump-global");
    if (jumpGlbBtn) {
      jumpGlbBtn.classList.toggle("hidden", meta.id !== "global_multi_asset_btc_rot");
    }
    const jumpKelBtn = $("btn-modal-jump-kelly");
    if (jumpKelBtn) {
      jumpKelBtn.classList.toggle("hidden", !["apex_kelly_hyper_compounder", "apex_kelly_safe_pass", "apex_kelly_cash_1x", "apex_kelly_etf_1x"].includes(meta.id));
    }
    const jumpViBtn = $("btn-modal-jump-vi");
    if (jumpViBtn) {
      jumpViBtn.classList.toggle("hidden", !["quant_vi_quality_compounder", "quant_vi_magic_formula"].includes(meta.id));
    }

    // Tab 1: How It Works
    $("how-intuition").textContent = meta.how_it_works.intuition_th;
    $("how-formula").textContent = meta.how_it_works.formula_tex;
    $("how-rebal-freq").textContent = meta.how_it_works.rebalance_freq_th;
    $("how-universe-tags").innerHTML = meta.universe.map((t) => `<span class="tag-pill">${t}</span>`).join("");

    $("how-paper-title").textContent = meta.paper.title;
    $("how-paper-authors").textContent = `${meta.paper.authors} (${meta.paper.year}) • ${meta.paper.source_badge}`;
    $("how-paper-thesis").textContent = meta.paper.thesis_th;
    const linkEl = $("how-paper-link");
    if (meta.paper.oa_url) {
      linkEl.href = meta.paper.oa_url;
      linkEl.classList.remove("hidden");
    } else {
      linkEl.classList.add("hidden");
    }

    $("how-latest-weights").innerHTML = (backtest.metrics.latest_weights || []).map((w) => {
      const pct = Number(w.weight_pct);
      const barW = Math.min(Math.abs(pct), 100);
      const isRiskyBid = Boolean(ls.is_bidirectional) && w.ticker !== "SHY";
      const valLabel = isRiskyBid ? (pct < 0 ? `SELL ${pct.toFixed(1)}%` : `BUY +${pct.toFixed(1)}%`) : `${pct.toFixed(1)}%`;
      const clsTxt = isRiskyBid ? (pct < 0 ? "text-rose" : "text-emerald") : "";
      return `
        <div class="weight-bar-row">
          <span>${w.ticker}</span>
          <div class="weight-bar-track"><div class="weight-bar-fill ${pct < 0 ? "neg" : ""}" style="width:${barW}%"></div></div>
          <span class="${clsTxt}" style="text-align:right">${valLabel}</span>
        </div>
      `;
    }).join("");

    $("how-signal-steps").innerHTML = (meta.how_it_works.signal_steps || []).map((st) => `
      <div class="step-box">
        <div class="step-num">${st.step}</div>
        <div class="step-title">${st.title_th}</div>
        <div class="step-detail">${st.detail_th}</div>
      </div>
    `).join("");

    $("how-strengths").innerHTML = (meta.how_it_works.strengths_th || []).map((x) => `<li>${x}</li>`).join("");
    $("how-weaknesses").innerHTML = (meta.how_it_works.weaknesses_th || []).map((x) => `<li>${x}</li>`).join("");

    // Tab 2: Performance & Charts
    $("perf-verdict-pill").innerHTML = `<span class="badge ${ev.passed ? "badge-pass" : "badge-fail"}">${ev.passed ? "ผ่านครบทั้ง 5 เกณฑ์" : `ไม่ผ่าน (${(ev.failure_reasons_th || []).join(" • ")})`}</span>`;
    $("perf-gate-checks").innerHTML = (ev.checks || []).map((c) => `
      <div class="gate-check-item ${c.passed ? "ok" : "no"}">
        <div class="gate-check-label">${c.label}</div>
        <div class="gate-check-val ${c.passed ? "text-emerald" : "text-rose"}">${fmtNum(c.actual, 2, c.unit)}</div>
        <div class="gate-check-rule">เกณฑ์: ${c.op} ${c.threshold}${c.unit} • ${c.passed ? "PASS" : "FAIL"}</div>
      </div>
    `).join("");

    const benchSel = $("modal-bench-select");
    if (benchSel) {
      const benches = STATE.overview?.benchmarks || [];
      benchSel.innerHTML = benches.length
        ? benches.map((b) => `<option value="${b.id}">vs ${b.name}</option>`).join("")
        : `<option value="SPY">vs S&amp;P 500 (SPY)</option>`;
      benchSel.value = STATE.activeBenchmark;
      benchSel.onchange = () => {
        STATE.activeBenchmark = benchSel.value;
        renderOverview();
        renderPerfMetricsTable(STATE.currentDetail.backtest.metrics);
        renderModalCharts(STATE.currentDetail.backtest.equity);
      };
    }

    renderPerfMetricsTable(backtest.metrics);
    renderModalQuantpediaTearsheet(backtest, meta);
    renderLongShortAttribution(ls);
    renderFactorAttribution(backtest.metrics.factor_attribution);
    renderMonthlyHeatmap(backtest.metrics.monthly_matrix || []);

    // Tab 3: Simulator Inputs
    renderSimInputs(meta, backtest.params, backtest.cost_bps);

    // Tab 4: Source Code
    $("modal-source-code").textContent = meta.source_code || "# No source code";

    // Tab 5: Anti-Overfitting Firewall & Alpha Decay
    $("fw-cpcv-result").classList.add("hidden");
    renderModalFirewallAndDecay(backtest);

    // Tab 6: Universal Monte Carlo & Robustness Lab
    renderRobustnessTab(rob, meta);

    // Show modal & activate tab
    $("strategy-modal").classList.remove("hidden");
    switchModalTab(defaultTab);
  } catch (err) {
    showToast(`โหลดรายละเอียดไม่สำเร็จ: ${err.message}`);
  }
}

function switchModalTab(tabName) {
  document.querySelectorAll(".modal-tab").forEach((t) => t.classList.toggle("active", t.dataset.tab === tabName));
  document.querySelectorAll(".modal-tab-pane").forEach((p) => p.classList.toggle("active", p.id === `tab-${tabName}`));
  if (tabName === "perf" && STATE.currentDetail) {
    requestAnimationFrame(() => {
      renderModalCharts(STATE.currentDetail.backtest.equity);
      resizeVisibleCharts();
    });
  } else if (tabName === "firewall" && STATE.currentDetail) {
    requestAnimationFrame(() => {
      renderCusumBocpdChart(STATE.currentDetail.backtest.metrics.alpha_decay);
      resizeVisibleCharts();
    });
  } else if (tabName === "robustness" && STATE.currentDetail) {
    requestAnimationFrame(() => {
      renderRobustnessCharts(STATE.currentDetail.backtest.metrics.robustness);
      resizeVisibleCharts();
    });
  } else {
    resizeVisibleCharts();
  }
}

document.querySelectorAll(".modal-tab").forEach((btn) => {
  btn.addEventListener("click", () => switchModalTab(btn.dataset.tab));
});

$("btn-close-strategy-modal").addEventListener("click", () => {
  $("strategy-modal").classList.add("hidden");
});

function renderModalCharts(equity) {
  const eqChart = getOrCreateChart("chart-modal-equity");
  const ddChart = getOrCreateChart("chart-modal-dd");
  if (!eqChart || !ddChart || !equity) return;

  const activeBench = getActiveBenchmarkObj();
  let benchEqSeries = equity.benchmark_equity;
  let benchDdSeries = equity.benchmark_dd;
  if (activeBench.id !== "SPY" && equity.dates?.length && activeBench.dates?.length) {
    const aEq = alignBenchSeries(equity.dates, activeBench.dates, activeBench.equity, true);
    const aDd = alignBenchSeries(equity.dates, activeBench.dates, activeBench.dd, false);
    if (aEq) benchEqSeries = aEq;
    if (aDd) benchDdSeries = aDd;
  }
  const benchLbl = `${activeBench.name}`;
  const ddLbl = `Drawdown ${activeBench.id}`;
  if ($("modal-eq-title")) {
    $("modal-eq-title").textContent = `📈 กราฟผลตอบแทนสะสม (Cumulative Equity Curve vs ${benchLbl}, Base = 100)`;
  }

  const oosIdx = (equity.dates || []).findIndex((d) => d >= "2020-01-01");
  const markAreaData = oosIdx >= 0 ? [[{ name: "Out-of-Sample (2020+)", xAxis: equity.dates[oosIdx] }, { xAxis: equity.dates[equity.dates.length - 1] }]] : [];

  eqChart.setOption({
    backgroundColor: "transparent",
    tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 12 } },
    legend: { top: 0, right: 8, textStyle: { color: "#94a3b8" }, data: ["กลยุทธ์ (Net)", benchLbl] },
    grid: { left: 54, right: 18, top: 30, bottom: 26 },
    xAxis: { type: "category", data: equity.dates, axisLabel: { color: "#94a3b8", fontSize: 10.5 } },
    yAxis: {
      type: STATE.scaleMode === "log" ? "log" : "value",
      logBase: 10,
      axisLabel: { color: "#94a3b8", fontSize: 10.5 },
      splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } },
    },
    series: [
      {
        name: "กลยุทธ์ (Net)",
        type: "line",
        showSymbol: false,
        lineStyle: { width: 2.3, color: "#10b981" },
        data: equity.strategy_equity,
        markArea: {
          silent: true,
          itemStyle: { color: "rgba(56, 189, 248, 0.08)" },
          label: { color: "#38bdf8", fontSize: 10.5, position: "insideTop" },
          data: markAreaData,
        },
      },
      {
        name: benchLbl,
        type: "line",
        showSymbol: false,
        lineStyle: { width: 1.6, color: activeBench.color || "#94a3b8", type: "dashed" },
        data: benchEqSeries,
      },
    ],
  }, true);

  ddChart.setOption({
    backgroundColor: "transparent",
    tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 12 } },
    legend: { top: 0, right: 8, textStyle: { color: "#94a3b8" }, data: ["Drawdown กลยุทธ์", ddLbl] },
    grid: { left: 54, right: 18, top: 26, bottom: 26 },
    xAxis: { type: "category", data: equity.dates, axisLabel: { color: "#94a3b8", fontSize: 10.5 } },
    yAxis: {
      type: "value",
      axisLabel: { color: "#94a3b8", formatter: (v) => `${v}%`, fontSize: 10.5 },
      splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } },
    },
    series: [
      {
        name: "Drawdown กลยุทธ์",
        type: "line",
        showSymbol: false,
        lineStyle: { width: 1.8, color: "#f43f5e" },
        areaStyle: { color: "rgba(244, 63, 94, 0.2)" },
        data: equity.strategy_dd,
      },
      {
        name: ddLbl,
        type: "line",
        showSymbol: false,
        lineStyle: { width: 1.3, color: activeBench.color || "#64748b", type: "dashed" },
        data: benchDdSeries,
      },
    ],
  }, true);
}

$("btn-scale-linear").addEventListener("click", () => {
  STATE.scaleMode = "linear";
  $("btn-scale-linear").classList.add("active");
  $("btn-scale-log").classList.remove("active");
  if (STATE.currentDetail) renderModalCharts(STATE.currentDetail.backtest.equity);
});

$("btn-scale-log").addEventListener("click", () => {
  STATE.scaleMode = "log";
  $("btn-scale-log").classList.add("active");
  $("btn-scale-linear").classList.remove("active");
  if (STATE.currentDetail) renderModalCharts(STATE.currentDetail.backtest.equity);
});

function renderPerfMetricsTable(m) {
  const activeBench = getActiveBenchmarkObj();
  const bf = activeBench.full && activeBench.full.cagr_pct !== undefined ? activeBench.full : (m.benchmark_full || {});
  const f = m.full || {}, isM = m.in_sample || {}, oos = m.out_of_sample || {};
  const benchCapm = activeBench.id === "SPY" ? "1.00 / 0.00%" : `${fmtNum(bf.beta, 2)} / ${fmtSigned(bf.alpha_pct, 2, "%")}`;
  const rows = [
    ["CAGR (%)", fmtNum(f.cagr_pct, 2, "%"), fmtNum(isM.cagr_pct, 2, "%"), fmtNum(oos.cagr_pct, 2, "%"), fmtNum(bf.cagr_pct, 2, "%")],
    ["Sharpe Ratio (vs SHY)", fmtNum(f.sharpe, 2), fmtNum(isM.sharpe, 2), fmtNum(oos.sharpe, 2), fmtNum(bf.sharpe, 2)],
    ["Sortino Ratio", fmtNum(f.sortino, 2), fmtNum(isM.sortino, 2), fmtNum(oos.sortino, 2), fmtNum(bf.sortino, 2)],
    ["Max Drawdown (%)", fmtNum(f.max_drawdown_pct, 2, "%"), fmtNum(isM.max_drawdown_pct, 2, "%"), fmtNum(oos.max_drawdown_pct, 2, "%"), fmtNum(bf.max_drawdown_pct, 2, "%")],
    ["Calmar Ratio", fmtNum(f.calmar, 2), fmtNum(isM.calmar, 2), fmtNum(oos.calmar, 2), fmtNum(bf.calmar, 2)],
    ["Annual Volatility (%)", fmtNum(f.ann_vol_pct, 2, "%"), fmtNum(isM.ann_vol_pct, 2, "%"), fmtNum(oos.ann_vol_pct, 2, "%"), fmtNum(bf.ann_vol_pct, 2, "%")],
    ["Win Months (%)", fmtNum(f.win_month_pct, 1, "%"), fmtNum(isM.win_month_pct, 1, "%"), fmtNum(oos.win_month_pct, 1, "%"), fmtNum(bf.win_month_pct, 1, "%")],
    ["Annual Turnover (%)", fmtNum(f.ann_turnover_pct, 1, "%"), fmtNum(isM.ann_turnover_pct, 1, "%"), fmtNum(oos.ann_turnover_pct, 1, "%"), "0.0%"],
    ["CAPM Beta / Alpha (vs SPY)", `${fmtNum(f.beta, 2)} / ${fmtSigned(f.alpha_pct, 2, "%")}`, `${fmtNum(isM.beta, 2)} / ${fmtSigned(isM.alpha_pct, 2, "%")}`, `${fmtNum(oos.beta, 2)} / ${fmtSigned(oos.alpha_pct, 2, "%")}`, benchCapm],
  ];

  $("perf-metrics-table").innerHTML = `
    <thead>
      <tr>
        <th>ตัวชี้วัด (Metric)</th>
        <th class="num">Full Period</th>
        <th class="num">In-Sample (2012–2019)</th>
        <th class="num">Out-of-Sample (2020+)</th>
        <th class="num">${activeBench.name}</th>
      </tr>
    </thead>
    <tbody>
      ${rows.map((r) => `
        <tr>
          <td><strong>${r[0]}</strong></td>
          <td class="num">${r[1]}</td>
          <td class="num">${r[2]}</td>
          <td class="num">${r[3]}</td>
          <td class="num">${r[4]}</td>
        </tr>
      `).join("")}
    </tbody>
  `;
}

function renderLongShortAttribution(ls) {
  const sec = $("perf-ls-section");
  if (!sec) return;
  if (!ls || !ls.is_bidirectional) {
    sec.classList.add("hidden");
    return;
  }
  sec.classList.remove("hidden");
  $("perf-ls-badge").textContent = `Avg Gross ${fmtNum(ls.avg_gross_exposure_pct, 1, "%")} • Avg Net ${fmtSigned(ls.avg_net_exposure_pct, 1, "%")}`;
  const cards = [
    ["% วันถือฝั่ง BUY (Long)", fmtNum(ls.long_days_pct, 1, "%"), `Avg Long Exp: ${fmtNum(ls.avg_long_exposure_pct, 1, "%")}`, "text-emerald"],
    ["% วันถือฝั่ง SELL (Short)", fmtNum(ls.short_days_pct, 1, "%"), `Avg Short Exp: ${fmtNum(ls.avg_short_exposure_pct, 1, "%")}`, "text-rose"],
    ["กำไรสะสมฝั่ง BUY (Gross)", fmtSigned(ls.long_pnl_pct, 1, "%"), "Compound Long Leg Return", ls.long_pnl_pct >= 0 ? "text-emerald" : "text-rose"],
    ["กำไรสะสมฝั่ง SELL (Gross)", fmtSigned(ls.short_pnl_pct, 1, "%"), "Compound Short Leg Return", ls.short_pnl_pct >= 0 ? "text-emerald" : "text-rose"],
    ["Short Crisis Alpha ปี 2022", fmtSigned(ls.short_2022_pnl_pct, 1, "%"), "กำไรขา Short ช่วงตลาดหมี 2022", ls.short_2022_pnl_pct >= 0 ? "text-cyan" : "text-rose"],
  ];
  $("perf-ls-grid").innerHTML = cards.map(([lbl, val, sub, cls]) => `
    <div class="sim-metric-box">
      <div class="mini-metric-label">${lbl}</div>
      <div class="mini-metric-val ${cls}">${val}</div>
      <div style="font-size:11px;color:var(--text-dim);">${sub}</div>
    </div>
  `).join("");
}

function renderFactorAttribution(fa) {
  const box = $("perf-factor-grid");
  const badge = $("perf-factor-sample");
  if (!fa || !fa.available) {
    badge.textContent = "ไม่พบข้อมูล Kenneth French Factors";
    box.innerHTML = `<div class="empty-state">ไม่สามารถคำนวณ Factor Attribution ได้</div>`;
    return;
  }
  badge.textContent = `${fa.sample_start} → ${fa.sample_end} (${fa.obs_days} วัน) • R² = ${fmtNum(fa.r_squared, 3)}`;
  const cells = [
    ["4-Factor Alpha (Ann.)", fmtSigned(fa.alpha_ann_pct, 2, "%"), `t-stat: ${fmtNum(fa.alpha_tstat, 2)}`, fa.alpha_ann_pct >= 0 ? "text-emerald" : "text-rose"],
    ["Market Beta (Mkt-RF)", fmtNum(fa.beta_mkt, 3), "ความไวต่อตลาดหุ้น", "text-cyan"],
    ["Size Beta (SMB)", fmtSigned(fa.beta_smb, 3), "หุ้นเล็ก vs หุ้นใหญ่", ""],
    ["Value Beta (HML)", fmtSigned(fa.beta_hml, 3), "หุ้น Value vs Growth", ""],
    ["Momentum Beta (Mom)", fmtSigned(fa.beta_mom, 3), "ความสอดคล้องโมเมนตัม", "text-indigo"],
  ];
  box.innerHTML = cells.map(([lbl, val, sub, cls]) => `
    <div class="sim-metric-box">
      <div class="mini-metric-label">${lbl}</div>
      <div class="mini-metric-val ${cls}">${val}</div>
      <div style="font-size:11px;color:var(--text-dim);">${sub}</div>
    </div>
  `).join("");
}

function renderMonthlyHeatmap(matrix) {
  if (!matrix.length) {
    $("perf-monthly-heatmap").innerHTML = "<p class='prose-th'>ไม่มีข้อมูลรายเดือน</p>";
    return;
  }
  const mNames = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
  const cellBg = (v) => {
    if (v === null || v === undefined) return "transparent";
    const alpha = Math.min(Math.abs(v) / 8.0, 0.55);
    return v >= 0 ? `rgba(16, 185, 129, ${alpha.toFixed(2)})` : `rgba(244, 63, 94, ${alpha.toFixed(2)})`;
  };
  $("perf-monthly-heatmap").innerHTML = `
    <table class="heatmap-table">
      <thead><tr><th>Year</th>${mNames.map((m) => `<th>${m}</th>`).join("")}<th>YTD</th></tr></thead>
      <tbody>
        ${matrix.map((row) => `
          <tr>
            <td><strong>${row.year}</strong></td>
            ${row.months.map((v) => `<td style="background:${cellBg(v)}">${v === null ? "-" : v.toFixed(1)}</td>`).join("")}
            <td style="background:${cellBg(row.ytd)};font-weight:700;">${row.ytd.toFixed(1)}%</td>
          </tr>
        `).join("")}
      </tbody>
    </table>
  `;
}

// ===========================================================================
// Live Python Simulator (Tab 3)
// ===========================================================================
function renderSimInputs(meta, currentParams, costBps) {
  const grid = $("sim-params-grid");
  const fields = (meta.param_schema || []).map((p) => `
    <label class="field-box">
      <span>${p.label}</span>
      <input type="number" class="sim-param-input" data-key="${p.key}" data-type="${p.type}"
             min="${p.min}" max="${p.max}" step="${p.step}"
             value="${currentParams[p.key] ?? meta.default_params[p.key]}" />
    </label>
  `).join("");

  grid.innerHTML = fields + `
    <label class="field-box">
      <span>Trading Cost (bps)</span>
      <input type="number" id="sim-cost-bps" min="0" max="50" step="1" value="${costBps ?? 10}" />
    </label>
    <label class="field-box">
      <span>Eval Start Date</span>
      <input type="text" id="sim-eval-start" value="${STATE.currentDetail.backtest.eval_start || "2012-01-03"}" />
    </label>
  `;
}

async function runLiveSimulation(save = false) {
  if (!STATE.currentDetail) return;
  const sid = STATE.currentDetail.meta.id;
  const params = {};
  document.querySelectorAll(".sim-param-input").forEach((inp) => {
    const val = inp.dataset.type === "int" ? parseInt(inp.value, 10) : parseFloat(inp.value);
    if (!Number.isNaN(val)) params[inp.dataset.key] = val;
  });
  const cost_bps = parseFloat($("sim-cost-bps").value || "10");
  const eval_start = $("sim-eval-start").value || "2012-01-03";

  $("btn-sim-run").disabled = true;
  $("btn-sim-run").textContent = "กำลังคำนวณ Python...";
  try {
    const res = await apiFetch(`/api/strategies/${encodeURIComponent(sid)}/simulate`, {
      method: "POST",
      body: JSON.stringify({ params, cost_bps, eval_start, save }),
    });
    STATE.lastSimResult = res;
    $("sim-result-box").classList.remove("hidden");
    $("btn-sim-save").classList.remove("hidden");

    const baseFull = STATE.currentDetail.backtest.metrics.full;
    const simFull = res.metrics.full;
    const simOos = res.metrics.out_of_sample;
    const ev = res.evaluation;

    $("sim-verdict-badge").innerHTML = `<span class="badge ${ev.passed ? "badge-pass" : "badge-fail"}">${ev.passed ? "✓ PASS" : "✕ FAIL"} (${ev.score}/5 • ${ev.grade})</span>`;

    const items = [
      ["CAGR", simFull.cagr_pct, simFull.cagr_pct - baseFull.cagr_pct, "%"],
      ["Sharpe", simFull.sharpe, simFull.sharpe - baseFull.sharpe, ""],
      ["OOS Sharpe", simOos.sharpe, simOos.sharpe - STATE.currentDetail.backtest.metrics.out_of_sample.sharpe, ""],
      ["Max DD", simFull.max_drawdown_pct, simFull.max_drawdown_pct - baseFull.max_drawdown_pct, "%"],
      ["Calmar", simFull.calmar, simFull.calmar - baseFull.calmar, ""],
    ];

    $("sim-delta-grid").innerHTML = items.map(([lbl, val, d, unit]) => `
      <div class="sim-metric-box">
        <div class="mini-metric-label">${lbl}</div>
        <div class="mini-metric-val">${fmtNum(val, 2, unit)}</div>
        <div style="font-size:11px;font-family:var(--font-mono);" class="${d >= 0 ? "text-emerald" : "text-rose"}">${fmtSigned(d, 2, unit)} vs Baseline</div>
      </div>
    `).join("");

    requestAnimationFrame(() => {
      const ch = getOrCreateChart("chart-sim-equity");
      if (ch) {
        ch.setOption({
          backgroundColor: "transparent",
          tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0" } },
          legend: { top: 0, right: 8, textStyle: { color: "#94a3b8" }, data: ["Simulated", "Baseline", "SPY"] },
          grid: { left: 52, right: 16, top: 28, bottom: 26 },
          xAxis: { type: "category", data: res.equity.dates, axisLabel: { color: "#94a3b8", fontSize: 10 } },
          yAxis: { type: "value", axisLabel: { color: "#94a3b8", fontSize: 10 }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
          series: [
            { name: "Simulated", type: "line", showSymbol: false, lineStyle: { width: 2.4, color: "#38bdf8" }, data: res.equity.strategy_equity },
            { name: "Baseline", type: "line", showSymbol: false, lineStyle: { width: 1.5, color: "#10b981", type: "dotted" }, data: STATE.currentDetail.backtest.equity.strategy_equity },
            { name: "SPY", type: "line", showSymbol: false, lineStyle: { width: 1.3, color: "#64748b", type: "dashed" }, data: res.equity.benchmark_equity },
          ],
        }, true);
        ch.resize();
      }
    });

    if (save) {
      await loadOverview();
      showToast("บันทึกพารามิเตอร์ใหม่และอัปเดตผลทดสอบเรียบร้อย");
    }
  } catch (err) {
    showToast(`การจำลองผิดพลาด: ${err.message}`);
  } finally {
    $("btn-sim-run").disabled = false;
    $("btn-sim-run").textContent = "▶ รันจำลองใน Python";
  }
}

$("btn-sim-run").addEventListener("click", () => runLiveSimulation(false));
$("btn-sim-save").addEventListener("click", () => runLiveSimulation(true));
$("btn-copy-code").addEventListener("click", () => {
  navigator.clipboard?.writeText($("modal-source-code").textContent || "");
  showToast("คัดลอกโค้ด Python แล้ว");
});

// ===========================================================================
// Criteria & Run All Controls
// ===========================================================================
async function applyCriteria() {
  const payload = {
    min_sharpe: parseFloat($("crit-min-sharpe").value),
    min_oos_sharpe: parseFloat($("crit-min-oos").value),
    max_drawdown_pct: parseFloat($("crit-max-dd").value),
    min_cagr_pct: parseFloat($("crit-min-cagr").value),
    min_calmar: parseFloat($("crit-min-calmar").value),
  };
  try {
    STATE.overview = await apiFetch("/api/criteria", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    renderOverview();
    showToast("อัปเดตเกณฑ์คัดกรองและจัดอันดับคลังใหม่แล้ว");
  } catch (err) {
    showToast(`อัปเดตเกณฑ์ไม่สำเร็จ: ${err.message}`);
  }
}

async function rerunAllBacktests() {
  const btn = $("btn-rerun-all");
  btn.disabled = true;
  btn.classList.add("is-loading");
  btn.setAttribute("aria-busy", "true");
  btn.textContent = "กำลังรัน Python...";
  try {
    const cost_bps = parseFloat($("crit-cost-bps").value || "10");
    STATE.overview = await apiFetch("/api/backtest/run-all", {
      method: "POST",
      body: JSON.stringify({ cost_bps }),
    });
    renderOverview();
    await loadGovernanceSummary();
    showToast("รัน Python Backtest ทั้งหมดใหม่เสร็จสมบูรณ์");
  } catch (err) {
    showToast(`เกิดข้อผิดพลาด: ${err.message}`);
  } finally {
    btn.disabled = false;
    btn.classList.remove("is-loading");
    btn.removeAttribute("aria-busy");
    btn.textContent = "↻ รันทดสอบ Python ใหม่";
  }
}

$("btn-apply-criteria").addEventListener("click", applyCriteria);
$("btn-reset-criteria").addEventListener("click", () => {
  $("crit-min-sharpe").value = 0.70;
  $("crit-min-oos").value = 0.55;
  $("crit-max-dd").value = -25.0;
  $("crit-min-cagr").value = 6.0;
  $("crit-min-calmar").value = 0.35;
  applyCriteria();
});
$("btn-rerun-all").addEventListener("click", rerunAllBacktests);
$("btn-clear-branch-filter").addEventListener("click", () => {
  STATE.selectedBranch = null;
  renderOverview();
});
$("lab-branch-filter").addEventListener("change", () => STATE.overview && renderLabTable(STATE.overview.strategies));
$("lab-tier-filter")?.addEventListener("change", () => STATE.overview && renderLabTable(STATE.overview.strategies));
$("lab-status-filter").addEventListener("change", () => STATE.overview && renderLabTable(STATE.overview.strategies));

// ===========================================================================
// Open-Access Paper Harvester + Saved Queue + Curated Core
// ===========================================================================
async function searchPapers(q) {
  const source = $("paper-source-select").value;
  $("paper-search-status").textContent = `กำลังค้นหางานวิจัยฟรี "${q}" จาก ${source}...`;
  try {
    const res = await apiFetch(`/api/papers/search?q=${encodeURIComponent(q)}&source=${encodeURIComponent(source)}&limit=10`);
    STATE.searchResults = res.papers || [];
    $("paper-search-status").textContent = `พบงานวิจัย Open-Access จำนวน ${STATE.searchResults.length} ฉบับ สำหรับ "${q}"`;
    renderPaperCards("paper-search-results", STATE.searchResults, false);
  } catch (err) {
    $("paper-search-status").textContent = `ค้นหาไม่สำเร็จ: ${err.message}`;
  }
}

function renderPaperCards(containerId, papers, mode = "search") {
  const box = $(containerId);
  const isSavedList = mode === "saved";
  if (!papers || !papers.length) {
    box.innerHTML = `<div class="empty-state">${isSavedList ? "ยังไม่มีงานวิจัยที่บันทึกไว้ — กด '+ บันทึกเข้าคิว' จากผลค้นหาด้านบน" : "ไม่พบงานวิจัย ลองเปลี่ยนคำค้นหา"}</div>`;
    return;
  }
  box.innerHTML = papers.map((p, idx) => {
    const authors = Array.isArray(p.authors) ? p.authors.join(", ") : (p.authors || "");
    const citeStr = p.citations !== null && p.citations !== undefined ? ` • Cited: ${p.citations}` : "";
    const saveAction = isSavedList
      ? `<button class="btn btn-danger-ghost btn-xs" onclick="deleteSavedPaper('${encodeURIComponent(p.paper_id)}')">ลบ</button>`
      : `<button class="btn btn-outline btn-xs" onclick="savePaperFromList('${mode}', ${idx})">+ บันทึกเข้าคิว</button>`;
    return `
      <article class="paper-card">
        <div class="badge-group">
          <span class="badge badge-grade">${p.source}</span>
          ${p.year ? `<span class="badge badge-branch">${p.year}</span>` : ""}
          ${p.branch_name_th ? `<span class="badge badge-branch">${p.branch_name_th.split("(")[0].trim()}</span>` : ""}
        </div>
        <h4 class="paper-card-title">${p.title}</h4>
        <div class="paper-card-meta">${authors}${citeStr}</div>
        <p class="paper-card-abstract">${p.abstract || "Open-access quantitative finance research paper."}</p>
        <div class="paper-card-actions">
          <div class="inline-actions">
            ${p.oa_url ? `<a href="${p.oa_url}" target="_blank" rel="noopener noreferrer" class="btn btn-ghost btn-xs">อ่านฟรี ↗</a>` : ""}
            ${saveAction}
          </div>
          <button class="btn btn-primary btn-xs" onclick="openCustomTesterFromPaper('${mode}', ${idx})">ทดสอบใน Python →</button>
        </div>
      </article>
    `;
  }).join("");
}

function renderCuratedPapers(strategies) {
  const box = $("curated-papers-grid");
  box.innerHTML = strategies.filter((s) => !s.is_custom).map((s) => `
    <article class="paper-card">
      <div class="badge-group">
        <span class="badge ${s.passed ? "badge-pass" : "badge-fail"}">${s.passed ? "✓ PASS" : "✕ FAIL"} (${s.score}/5)</span>
        <span class="badge badge-branch">${s.branch_name_th.split("(")[0].trim()}</span>
        <span class="badge badge-grade">${s.paper.year || ""}</span>
      </div>
      <h4 class="paper-card-title">${s.paper.title}</h4>
      <div class="paper-card-meta">${s.paper.authors} • ${s.paper.source_badge}</div>
      <p class="paper-card-abstract">${s.paper.thesis_th}</p>
      <div class="paper-card-actions">
        <a href="${s.paper.oa_url}" target="_blank" rel="noopener noreferrer" class="btn btn-ghost btn-xs">อ่านงานวิจัยฟรี ↗</a>
        <button class="btn btn-outline btn-xs" onclick="openStrategyModal('${s.id}', 'perf')">ดูผลทดสอบ Python →</button>
      </div>
    </article>
  `).join("");
}

async function loadSavedPapers() {
  try {
    const res = await apiFetch("/api/papers/saved");
    STATE.savedPapers = res.papers || [];
    renderPaperCards("saved-papers-grid", STATE.savedPapers, "saved");
  } catch (_) {}
}

async function loadCatalogPapers() {
  try {
    const branch = $("catalog-branch-filter")?.value || "all";
    const source = $("catalog-source-filter")?.value || "all";
    const res = await apiFetch(`/api/papers/catalog?branch=${encodeURIComponent(branch)}&source=${encodeURIComponent(source)}&limit=36`);
    STATE.catalogPapers = res.papers || [];
    if ($("catalog-total-badge")) {
      $("catalog-total-badge").textContent = `${res.total || 0} ฉบับ`;
    }
    renderPaperCards("catalog-papers-grid", STATE.catalogPapers, "catalog");
  } catch (_) {}
}

window.savePaperFromList = async function (mode, idx) {
  const list = mode === "catalog" ? STATE.catalogPapers : STATE.searchResults;
  const p = list[idx];
  if (!p) return;
  try {
    await apiFetch("/api/papers/saved", { method: "POST", body: JSON.stringify(p) });
    await loadSavedPapers();
    showToast("บันทึกงานวิจัยเข้าคิวแล้ว");
  } catch (err) {
    showToast(`บันทึกไม่สำเร็จ: ${err.message}`);
  }
};

window.deleteSavedPaper = async function (encodedId) {
  try {
    await apiFetch(`/api/papers/saved/${encodedId}`, { method: "DELETE" });
    await loadSavedPapers();
    showToast("ลบออกจากคิวงานวิจัยแล้ว");
  } catch (err) {
    showToast(`ลบไม่สำเร็จ: ${err.message}`);
  }
};

$("paper-search-form").addEventListener("submit", (e) => {
  e.preventDefault();
  searchPapers($("paper-query-input").value);
});

document.querySelectorAll("#paper-topic-chips .topic-chip").forEach((chip) => {
  chip.addEventListener("click", () => {
    $("paper-query-input").value = chip.dataset.q;
    searchPapers(chip.dataset.q);
  });
});

// ===========================================================================
// Custom Paper-to-Strategy Python Tester Modal
// ===========================================================================
function populateTemplateSelector() {
  const templates = STATE.overview?.custom_templates || [];
  const sel = $("cust-template");
  sel.innerHTML = templates.map((t) => `<option value="${t.id}">${t.name_th}</option>`).join("");
  renderCustomTemplateParams();
}

function renderCustomTemplateParams() {
  const templates = STATE.overview?.custom_templates || [];
  const tmpl = templates.find((t) => t.id === $("cust-template").value) || templates[0];
  if (!tmpl) return;
  $("cust-tickers").value = tmpl.default_tickers.join(",");
  $("cust-params-grid").innerHTML = tmpl.param_schema.map((p) => `
    <label class="field-box">
      <span>${p.label}</span>
      <input type="number" class="cust-param-input" data-key="${p.key}" data-type="${p.type}"
             min="${p.min}" max="${p.max}" step="${p.step}"
             value="${tmpl.default_params[p.key]}" />
    </label>
  `).join("");
}

$("cust-template").addEventListener("change", renderCustomTemplateParams);

window.openCustomTesterFromPaper = function (listType, idx) {
  const list = listType === "saved"
    ? STATE.savedPapers
    : (listType === "catalog" ? STATE.catalogPapers : STATE.searchResults);
  const p = list[idx];
  populateTemplateSelector();
  if (p) {
    $("cust-name-en").value = p.title.slice(0, 48);
    $("cust-name-th").value = `กลยุทธ์ทดสอบ: ${p.title.slice(0, 42)}`;
    $("cust-paper-title").value = p.title;
    $("cust-paper-url").value = p.oa_url || p.pdf_url || "";
    $("cust-summary-th").value = (p.abstract || "").slice(0, 180);
    const branchToTmpl = {
      trend_following: "tsmom_template",
      momentum_rotation: "dual_mom_template",
      volatility_risk_parity: "risk_parity_template",
      mean_reversion: "rsi_mr_template",
      stat_arb: "pairs_template",
      adaptive_ml: "tsmom_template",
      exness_cfd_ls: "tsmom_ls_template",
      commodities_oil: "tsmom_ls_template",
    };
    if (branchToTmpl[p.branch_id]) {
      $("cust-template").value = branchToTmpl[p.branch_id];
      renderCustomTemplateParams();
    }
  }
  $("cust-result-box").classList.add("hidden");
  $("btn-cust-promote").classList.add("hidden");
  $("custom-modal").classList.remove("hidden");
};

$("btn-open-custom-lab").addEventListener("click", () => {
  populateTemplateSelector();
  $("cust-name-en").value = "Global ETF Momentum Lab";
  $("cust-name-th").value = "กลยุทธ์ทดสอบโมเมนตัม ETF ระดับโลก";
  $("cust-paper-title").value = "Custom Quantitative Research Strategy";
  $("cust-paper-url").value = "";
  $("cust-summary-th").value = "ทดสอบการสลับถือครองสินทรัพย์ตามโมเมนตัมใน Python Backtest";
  $("cust-result-box").classList.add("hidden");
  $("btn-cust-promote").classList.add("hidden");
  $("custom-modal").classList.remove("hidden");
});

$("btn-close-custom-modal").addEventListener("click", () => $("custom-modal").classList.add("hidden"));

function collectCustomSpec() {
  const params = {};
  document.querySelectorAll(".cust-param-input").forEach((inp) => {
    params[inp.dataset.key] = inp.dataset.type === "int" ? parseInt(inp.value, 10) : parseFloat(inp.value);
  });
  const tmplId = $("cust-template").value;
  const tmpl = (STATE.overview?.custom_templates || []).find((t) => t.id === tmplId);
  return {
    name_en: $("cust-name-en").value.trim() || "Custom Research Strategy",
    name_th: $("cust-name-th").value.trim() || "กลยุทธ์ทดสอบจากงานวิจัย",
    template_id: tmplId,
    branch_id: tmpl ? tmpl.branch_id : "momentum_rotation",
    tickers: $("cust-tickers").value.split(",").map((x) => x.trim().toUpperCase()).filter(Boolean),
    params,
    paper_title: $("cust-paper-title").value.trim(),
    paper_url: $("cust-paper-url").value.trim(),
    summary_th: $("cust-summary-th").value.trim(),
  };
}

$("btn-cust-test").addEventListener("click", async () => {
  const spec = collectCustomSpec();
  $("btn-cust-test").disabled = true;
  $("btn-cust-test").textContent = "กำลังทดสอบใน Python...";
  try {
    const res = await apiFetch("/api/custom-strategies/test", {
      method: "POST",
      body: JSON.stringify(spec),
    });
    STATE.lastCustomResult = res;
    STATE.lastCustomSpec = spec;
    const ev = res.evaluation;
    const f = res.metrics.full;
    const oos = res.metrics.out_of_sample;

    $("cust-result-box").classList.remove("hidden");
    $("btn-cust-promote").classList.remove("hidden");
    $("cust-verdict-badge").innerHTML = `<span class="badge ${ev.passed ? "badge-pass" : "badge-fail"}">${ev.passed ? "✓ PASS GATE" : "✕ FAIL GATE"} (${ev.score}/5 • ${ev.grade})</span>`;

    $("cust-metrics-strip").innerHTML = [
      ["CAGR", fmtNum(f.cagr_pct, 2, "%")],
      ["Sharpe", fmtNum(f.sharpe, 2)],
      ["OOS Sharpe", fmtNum(oos.sharpe, 2)],
      ["Max DD", fmtNum(f.max_drawdown_pct, 2, "%")],
      ["Calmar", fmtNum(f.calmar, 2)],
    ].map(([l, v]) => `
      <div class="sim-metric-box">
        <div class="mini-metric-label">${l}</div>
        <div class="mini-metric-val">${v}</div>
      </div>
    `).join("");

    requestAnimationFrame(() => {
      const ch = getOrCreateChart("chart-cust-equity");
      if (ch) {
        ch.setOption({
          backgroundColor: "transparent",
          tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0" } },
          legend: { top: 0, right: 8, textStyle: { color: "#94a3b8" }, data: ["Custom Strategy", "SPY"] },
          grid: { left: 50, right: 16, top: 26, bottom: 24 },
          xAxis: { type: "category", data: res.equity.dates, axisLabel: { color: "#94a3b8", fontSize: 10 } },
          yAxis: { type: "value", axisLabel: { color: "#94a3b8", fontSize: 10 }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
          series: [
            { name: "Custom Strategy", type: "line", showSymbol: false, lineStyle: { width: 2.3, color: "#10b981" }, data: res.equity.strategy_equity },
            { name: "SPY", type: "line", showSymbol: false, lineStyle: { width: 1.4, color: "#64748b", type: "dashed" }, data: res.equity.benchmark_equity },
          ],
        }, true);
        ch.resize();
      }
    });
  } catch (err) {
    showToast(`ทดสอบไม่สำเร็จ: ${err.message}`);
  } finally {
    $("btn-cust-test").disabled = false;
    $("btn-cust-test").textContent = "▶ ทดสอบใน Python (Run Backtest)";
  }
});

$("btn-cust-promote").addEventListener("click", async () => {
  const spec = STATE.lastCustomSpec || collectCustomSpec();
  try {
    const res = await apiFetch("/api/custom-strategies/promote", {
      method: "POST",
      body: JSON.stringify(spec),
    });
    STATE.overview = res.overview;
    renderOverview();
    $("custom-modal").classList.add("hidden");
    showToast("บันทึกกลยุทธ์เข้าสู่ระบบแล้ว!");
  } catch (err) {
    showToast(`บันทึกไม่สำเร็จ: ${err.message}`);
  }
});

window.deleteCustomStrategy = async function (sid) {
  try {
    const res = await apiFetch(`/api/custom-strategies/${encodeURIComponent(sid)}`, { method: "DELETE" });
    STATE.overview = res.overview;
    renderOverview();
    showToast("ลบกลยุทธ์ Custom เรียบร้อย");
  } catch (err) {
    showToast(`ลบไม่สำเร็จ: ${err.message}`);
  }
};

// ===========================================================================
// Free Data Hub, Telemetry & Auto-Sync Controls
// ===========================================================================
async function loadSourcesOverview() {
  try {
    STATE.sourcesOverview = await apiFetch("/api/sources");
    renderSourcesOverview();
  } catch (_) {}
}

function renderSourcesOverview() {
  const src = STATE.sourcesOverview;
  if (!src) return;
  const { paper_sources, data_sources, telemetry, sync_settings, sync_logs, catalog_stats } = src;

  $("nav-sources-count").textContent = (paper_sources?.length || 0) + (data_sources?.length || 0);

  // Telemetry Cards
  const tCards = [
    ["VIX Volatility (FRED)", telemetry?.VIXCLS?.value ? fmtNum(telemetry.VIXCLS.value, 2) : "-", telemetry?.VIXCLS?.date || "-", "text-amber"],
    ["10Y-2Y Curve (FRED)", telemetry?.T10Y2Y?.value !== undefined ? fmtSigned(telemetry.T10Y2Y.value, 2, "%") : "-", telemetry?.T10Y2Y?.date || "-", telemetry?.T10Y2Y?.value >= 0 ? "text-emerald" : "text-rose"],
    ["Baa Credit Spread (FRED)", telemetry?.BAA10Y?.value ? fmtNum(telemetry.BAA10Y.value, 2, "%") : "-", telemetry?.BAA10Y?.date || "-", "text-cyan"],
    ["Fed Funds Rate (FRED)", telemetry?.FEDFUNDS?.value ? fmtNum(telemetry.FEDFUNDS.value, 2, "%") : "-", telemetry?.FEDFUNDS?.date || "-", ""],
    ["BTC / USDT (Binance)", telemetry?.["CRYPTO:BTC"]?.value ? `$${Number(telemetry["CRYPTO:BTC"].value).toLocaleString()}` : "-", telemetry?.["CRYPTO:BTC"] ? `30d: ${fmtSigned(telemetry["CRYPTO:BTC"].ret_30d_pct, 1, "%")}` : "-", "text-indigo"],
    ["EUR / USD (ECB)", telemetry?.EURUSD?.value ? fmtNum(telemetry.EURUSD.value, 4) : "-", telemetry?.USDJPY?.value ? `USD/JPY: ${fmtNum(telemetry.USDJPY.value, 2)}` : "-", "text-emerald"],
    ["XAUUSD (Exness Gold)", telemetry?.XAUUSD?.value ? `$${Number(telemetry.XAUUSD.value).toLocaleString()}` : "-", telemetry?.XAUUSD ? `30d: ${fmtSigned(telemetry.XAUUSD.ret_30d_pct, 1, "%")}` : "-", "text-amber"],
    ["USOIL (Exness WTI)", telemetry?.USOIL?.value ? `$${fmtNum(telemetry.USOIL.value, 2)}` : "-", telemetry?.USOIL ? `30d: ${fmtSigned(telemetry.USOIL.ret_30d_pct, 1, "%")}` : "-", "text-cyan"],
    ["USTEC (Exness Nasdaq)", telemetry?.USTEC?.value ? Number(telemetry.USTEC.value).toLocaleString() : "-", telemetry?.USTEC ? `30d: ${fmtSigned(telemetry.USTEC.ret_30d_pct, 1, "%")}` : "-", "text-emerald"],
    ["COPPER (HG=F)", telemetry?.COPPER?.value ? `$${fmtNum(telemetry.COPPER.value, 2)}` : "-", telemetry?.COPPER ? `30d: ${fmtSigned(telemetry.COPPER.ret_30d_pct, 1, "%")}` : "-", "text-amber"],
    ["NATGAS (NG=F)", telemetry?.NATGAS?.value ? `$${fmtNum(telemetry.NATGAS.value, 2)}` : "-", telemetry?.NATGAS ? `30d: ${fmtSigned(telemetry.NATGAS.ret_30d_pct, 1, "%")}` : "-", "text-indigo"],
  ];
  $("telemetry-grid").innerHTML = tCards.map(([lbl, val, sub, cls]) => `
    <div class="telemetry-card">
      <div class="telemetry-label">${lbl}</div>
      <div class="telemetry-val ${cls}">${val}</div>
      <div class="telemetry-sub">${sub}</div>
    </div>
  `).join("");

  // Sync settings
  $("sync-enabled-toggle").checked = Boolean(sync_settings?.enabled);
  if ($("sync-auto-backtest-toggle")) {
    $("sync-auto-backtest-toggle").checked = sync_settings?.auto_rerun_backtests !== false;
  }
  if ($("sync-auto-papers-toggle")) {
    $("sync-auto-papers-toggle").checked = sync_settings?.auto_harvest_papers !== false;
  }
  const rawIv = Number(sync_settings?.interval_hours || 1);
  const ivOpt = rawIv <= 0.35 ? "0.25" : String(Math.round(rawIv));
  if ([...$("sync-interval-select").options].some((o) => o.value === ivOpt)) {
    $("sync-interval-select").value = ivOpt;
  } else {
    $("sync-interval-select").value = "1";
  }
  const btNote = sync_settings?.last_backtest_at ? ` • Backtest ล่าสุด: ${sync_settings.last_backtest_at}` : "";
  $("sync-last-run-text").textContent = sync_settings?.last_sync_at
    ? `ซิงค์ล่าสุด: ${sync_settings.last_sync_at}${btNote} • งานวิจัยสะสม: ${catalog_stats?.total || 0} ฉบับ`
    : "กำลังรอซิงค์รอบแรก";
  if (src.auto_sync_status) {
    renderAutoSyncPill(src.auto_sync_status);
  }

  // 8 Data Feeds Grid
  $("data-sources-grid").innerHTML = (data_sources || []).map((d) => `
    <article class="source-card">
      <div class="source-card-head">
        <h4>${d.name}</h4>
        <span class="badge ${d.status === "online" ? "badge-pass" : "badge-fail"}">${d.status === "online" ? "● ONLINE" : d.status}</span>
      </div>
      <div class="badge-group">
        <span class="badge badge-grade">${d.license_badge}</span>
        <span class="badge badge-branch">${d.category}</span>
      </div>
      <p class="prose-th" style="font-size:12px;color:var(--text-muted);">${d.description_th}</p>
      <div class="source-meta">
        Rows: ${d.rows || 0} • ${d.start_date || "-"} → ${d.end_date || "-"}
        ${d.updated_at ? ` • ซิงค์ไฟล์: ${d.updated_at}` : ""}
        ${d.cols?.length ? ` • Series: ${d.cols.slice(0, 5).join(", ")}${d.cols.length > 5 ? "…" : ""}` : ""}
      </div>
    </article>
  `).join("");

  // 5 Paper Sources Grid
  const bySrc = catalog_stats?.by_source || {};
  $("paper-sources-grid").innerHTML = (paper_sources || []).map((p) => {
    const keyMap = { arxiv: "arXiv q-fin", openalex: "OpenAlex OA", doaj: "DOAJ", zenodo: "Zenodo", crossref: "Crossref OA" };
    const cnt = bySrc[keyMap[p.id]] || 0;
    return `
      <article class="source-card">
        <div class="source-card-head">
          <h4>${p.name}</h4>
          <span class="badge badge-pass">สะสม ${cnt} ฉบับ</span>
        </div>
        <div class="badge-group">
          <span class="badge badge-grade">${p.license_badge}</span>
          <span class="badge badge-branch">${p.category}</span>
        </div>
        <p class="prose-th" style="font-size:12px;color:var(--text-muted);">${p.description_th}</p>
        <div><a href="${p.url}" target="_blank" rel="noopener noreferrer" class="btn btn-ghost btn-xs">เปิดหน้าแหล่งข้อมูล ↗</a></div>
      </article>
    `;
  }).join("");

  // Sync Logs
  $("sync-logs-body").innerHTML = (sync_logs || []).map((l) => `
    <tr>
      <td class="num">${l.created_at}</td>
      <td><span class="badge badge-branch">${l.sync_type}</span></td>
      <td><span class="badge badge-pass">${l.status}</span></td>
      <td class="num text-emerald">+${l.added_papers}</td>
      <td class="num">${l.total_papers}</td>
      <td class="num">${l.duration_sec}s</td>
      <td style="font-size:11.5px;color:var(--text-muted);">${Object.entries(l.sources_summary?.feeds || {}).map(([k,v]) => `${k}:${v}`).join(" • ")}</td>
    </tr>
  `).join("");
}

async function triggerFullSync(rerunBacktests = false) {
  const btn = rerunBacktests ? $("btn-sync-and-backtest") : $("btn-sync-now");
  const origText = btn.textContent;
  btn.disabled = true;
  btn.textContent = "กำลังดึงข้อมูลจาก 13 แหล่ง...";
  try {
    const res = await apiFetch("/api/sources/sync", {
      method: "POST",
      body: JSON.stringify({
        refresh_market: true,
        harvest_papers: $("sync-auto-papers-toggle") ? $("sync-auto-papers-toggle").checked : true,
        rerun_backtests: rerunBacktests ? true : null,
      }),
    });
    STATE.sourcesOverview = res.sources;
    STATE.overview = res.overview;
    if (res.auto_sync_status?.data_version !== undefined) {
      STATE.dataVersion = res.auto_sync_status.data_version;
      renderAutoSyncPill(res.auto_sync_status);
    }
    renderOverview();
    renderSourcesOverview();
    await Promise.all([
      loadCatalogPapers(),
      loadExternalGauntlet(),
      loadGovernanceSummary(),
      loadAlphaRegenOverview(),
      loadRobustnessLeaderboard(),
      loadMetaStrategyReport(),
      loadAllWeatherReport(),
      loadExnessNexusReport(),
      loadClenowAdaptiveReport(),
      loadGlobalRotationReport(),
      loadKellyCompounderReport(),
      loadVelocitySurgeReport(),
      loadRebalanceTracker(),
      refreshBrokerPlannerAfterSync(),
      refreshExnessPlannerAfterSync(),
      loadMyPortfolioPrices(),
    ]);
    if (STATE.lastPortfolio && STATE.overview?.strategies?.length) {
      buildMultiStrategyPortfolio();
    }
    const added = res.sync_summary?.papers?.added || 0;
    const btMsg = res.sync_summary?.backtests_rerun ? " • รัน Backtest อัปเดตแล้ว" : "";
    showToast(`ซิงค์สำเร็จใน ${res.sync_summary?.duration_sec || 0}s (+${added} งานวิจัยใหม่${btMsg})`);
  } catch (err) {
    showToast(`ซิงค์ไม่สำเร็จ: ${err.message}`);
  } finally {
    btn.disabled = false;
    btn.textContent = origText;
  }
}

$("btn-sync-now").addEventListener("click", () => triggerFullSync(false));
$("btn-sync-and-backtest").addEventListener("click", () => triggerFullSync(true));
$("btn-harvest-more").addEventListener("click", () => triggerFullSync(false));
$("catalog-branch-filter").addEventListener("change", loadCatalogPapers);
$("catalog-source-filter").addEventListener("change", loadCatalogPapers);

$("btn-save-schedule").addEventListener("click", async () => {
  try {
    const res = await apiFetch("/api/sources/schedule", {
      method: "POST",
      body: JSON.stringify({
        enabled: $("sync-enabled-toggle").checked,
        interval_hours: parseFloat($("sync-interval-select").value || "1"),
        auto_rerun_backtests: $("sync-auto-backtest-toggle") ? $("sync-auto-backtest-toggle").checked : true,
        auto_harvest_papers: $("sync-auto-papers-toggle") ? $("sync-auto-papers-toggle").checked : true,
      }),
    });
    if (res.auto_sync_status) renderAutoSyncPill(res.auto_sync_status);
    await loadSourcesOverview();
    showToast("บันทึกการตั้งค่า Auto-Sync เรียบร้อย");
  } catch (err) {
    showToast(`บันทึกไม่สำเร็จ: ${err.message}`);
  }
});

document.querySelectorAll(".cust-preset-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    if (btn.dataset.tmpl) {
      $("cust-template").value = btn.dataset.tmpl;
      renderCustomTemplateParams();
    }
    $("cust-tickers").value = btn.dataset.tickers;
  });
});

// ===========================================================================
// Modal Tab 5: Anti-Overfitting Firewall & Alpha Decay Governance
// ===========================================================================
function renderModalFirewallAndDecay(backtest) {
  const fw = backtest?.metrics?.firewall || {};
  const dec = backtest?.metrics?.alpha_decay || {};
  const dsr = fw.dsr || {};
  const boot = fw.bootstrap || {};
  const wfer = fw.wfer || {};

  // Firewall Score Pill
  const fwScore = fw.firewall_score ?? 0;
  const fwMax = fw.firewall_max_score ?? 3;
  $("fw-score-pill").innerHTML = `
    <span class="badge ${fw.firewall_passed ? "badge-pass" : "badge-fail"}">
      ${fw.firewall_passed ? "✓ FIREWALL PASSED" : "⚠ FIREWALL CAUTION"} (${fwScore}/${fwMax})
    </span>
  `;

  // 4 Firewall Summary Cards
  const fwCards = [
    {
      label: "Deflated Sharpe Ratio (DSR)",
      val: fmtNum(dsr.dsr, 3),
      cls: dsr.passed_dsr ? "text-emerald" : "text-amber",
      ok: Boolean(dsr.passed_dsr),
      rule: `SR0: ${fmtNum(dsr.sr0_ann, 2)} • N=${dsr.n_trials ?? "-"} • ${dsr.passed_dsr ? "PASS ≥0.95" : "CAUTION"}`,
    },
    {
      label: "Block Bootstrap DD95% / DD99%",
      val: `${fmtNum(boot.dd_95_pct, 1, "%")}`,
      cls: "text-rose",
      ok: Math.abs(boot.dd_95_pct || 0) <= 30,
      rule: `DD99: ${fmtNum(boot.dd_99_pct, 1, "%")} • Actual: ${fmtNum(boot.actual_mdd_pct, 1, "%")}`,
    },
    {
      label: "Walk-Forward Efficiency (WFER)",
      val: fmtNum(wfer.wfer_rolling ?? wfer.wfer, 2),
      cls: wfer.passed_wfer ? "text-emerald" : "text-amber",
      ok: Boolean(wfer.passed_wfer),
      rule: `Anchored: ${fmtNum(wfer.wfer_anchored, 2)} • ${wfer.passed_wfer ? "PASS ≥0.50" : "WEAK"}`,
    },
    {
      label: "Bootstrap P(CAGR > 0)",
      val: fmtNum((boot.prob_positive_cagr ?? 0) * 100, 1, "%"),
      cls: "text-cyan",
      ok: (boot.prob_positive_cagr ?? 0) >= 0.85,
      rule: `Skew: ${fmtNum(dsr.skewness, 2)} • Kurt: ${fmtNum(dsr.kurtosis, 2)}`,
    },
  ];
  $("fw-summary-grid").innerHTML = fwCards.map((c) => `
    <div class="gate-check-item ${c.ok ? "ok" : "no"}">
      <div class="gate-check-label">${c.label}</div>
      <div class="gate-check-val ${c.cls}">${c.val}</div>
      <div class="gate-check-rule">${c.rule}</div>
    </div>
  `).join("");

  $("fw-dsr-verdict").textContent = dsr.verdict_th || fw.summary_th || "-";
  $("fw-wfer-diagnosis").textContent = wfer.regime_diagnosis_th || "-";

  // WFER per-fold table
  const folds = wfer.folds || [];
  if (folds.length) {
    $("fw-wfer-folds").innerHTML = `
      <thead>
        <tr>
          <th>Fold</th>
          <th>In-Sample Window</th>
          <th>Out-of-Sample Window</th>
          <th class="num">IS Sharpe</th>
          <th class="num">OOS Sharpe</th>
        </tr>
      </thead>
      <tbody>
        ${folds.map((f) => `
          <tr>
            <td class="num">Fold ${f.fold}</td>
            <td class="num">${f.is_range}</td>
            <td class="num">${f.oos_range}</td>
            <td class="num">${fmtNum(f.is_sharpe, 2)}</td>
            <td class="num ${(f.oos_sharpe ?? 0) >= 0.5 ? "text-emerald" : ((f.oos_sharpe ?? 0) < 0 ? "text-rose" : "")}">${fmtNum(f.oos_sharpe, 2)}</td>
          </tr>
        `).join("")}
      </tbody>
    `;
  } else {
    $("fw-wfer-folds").innerHTML = "";
  }
  if (typeof renderDsrSensitivityAndWfm === "function") {
    renderDsrSensitivityAndWfm(dsr, fw.wfm_matrix || null);
  }

  // Alpha Decay Traffic-Light Governance
  const tier = String(dec.tier || "GREEN").toUpperCase();
  const sizePct = dec.recommended_size_pct ?? 100;
  $("decay-tier-badge").innerHTML = govPillHtml(tier);
  $("decay-size-badge").innerHTML = `<span class="badge badge-grade">Recommended Size: ${sizePct}%</span>`;

  const triggers = dec.triggers_th || [];
  if (triggers.length) {
    const chipCls = tier === "RED" ? "kill" : "";
    $("decay-triggers").innerHTML = triggers.map((t) => `<span class="trigger-chip ${chipCls}">⚠ ${t}</span>`).join("");
  } else {
    $("decay-triggers").innerHTML = `<span class="trigger-chip ok">✓ ไม่พบสัญญาณเตือนภัย Alpha Decay — กลยุทธ์ทำงานอยู่ในกรอบสถิติปกติ</span>`;
  }

  // 3-Way Forensic Audit
  const fa = dec.forensic_audit_th || {};
  $("decay-forensic-grid").innerHTML = `
    <div class="forensic-card">
      <h5>💸 1. Execution &amp; Cost Drag Audit</h5>
      <p>${fa.execution_check_th || "-"}</p>
    </div>
    <div class="forensic-card">
      <h5>🌊 2. Market Regime Shift Check</h5>
      <p>${fa.regime_check_th || "-"}</p>
    </div>
    <div class="forensic-card">
      <h5>🔬 3. Structural Signal Decay Check</h5>
      <p>${fa.signal_decay_check_th || "-"}</p>
    </div>
  `;

  // Gradual Drawdown Ladder
  const ladder = dec.ladder_steps || [];
  $("decay-ladder-table").innerHTML = `
    <thead>
      <tr>
        <th>DD vs IS MDD</th>
        <th class="num">Size %</th>
        <th>แนวทางปฏิบัติ (Action)</th>
      </tr>
    </thead>
    <tbody>
      ${ladder.map((st) => `
        <tr style="${st.active ? "background:rgba(56,189,248,0.12);font-weight:600;" : ""}">
          <td class="num">${st.dd_mult}${st.active ? " ◀" : ""}</td>
          <td class="num ${st.size_pct === 0 ? "text-rose" : (st.size_pct < 100 ? "text-amber" : "text-emerald")}">${st.size_pct}%</td>
          <td>${st.action_th}</td>
        </tr>
      `).join("")}
    </tbody>
  `;

  // Cost-Drag / Implementation Shortfall Table
  const cd = dec.cost_drag || {};
  const cdLevels = cd.levels || [];
  $("decay-cost-table").innerHTML = `
    <thead>
      <tr>
        <th>Cost Tier</th>
        <th class="num">bps</th>
        <th class="num">Net CAGR</th>
        <th class="num">Net Sharpe</th>
        <th class="num">Drag/Yr</th>
      </tr>
    </thead>
    <tbody>
      ${cdLevels.map((lv) => `
        <tr>
          <td>${lv.label}</td>
          <td class="num">${fmtNum(lv.cost_bps, 0)}</td>
          <td class="num ${(lv.cagr_pct ?? 0) >= 0 ? "text-emerald" : "text-rose"}">${fmtNum(lv.cagr_pct, 2, "%")}</td>
          <td class="num ${(lv.sharpe ?? 0) >= 0.7 ? "text-cyan" : ((lv.sharpe ?? 0) < 0 ? "text-rose" : "")}">${fmtNum(lv.sharpe, 2)}</td>
          <td class="num text-amber">${fmtNum(lv.ann_cost_drag_pct, 2, "%")}</td>
        </tr>
      `).join("")}
    </tbody>
  `;
  $("decay-cost-summary").textContent =
    `Annual Turnover: ${fmtNum(cd.annual_turnover_pct, 1, "%")} • Drag @10bps: ${fmtNum(cd.annual_cost_drag_pct, 2, "%/yr")} • Breakeven Cost: ${cd.breakeven_cost_bps != null ? `${fmtNum(cd.breakeven_cost_bps, 1)} bps` : ">200 bps"}`;

  // SPRT & BOCPD chip
  const sprt = dec.sprt || {};
  const bocpd = dec.bocpd || {};
  $("decay-sprt-chip").textContent =
    `SPRT: ${sprt.status || "MONITORING"} (LLR ${fmtNum(sprt.current_llr, 2)}) • BOCPD CP: ${fmtNum((bocpd.latest_cp_prob ?? 0) * 100, 1, "%")}`;

  // Inline Alpha Regeneration Preview inside Modal Tab 5
  const mBox = $("modal-regen-box");
  const curSid = STATE.currentDetail?.meta?.id;
  if (mBox && curSid) {
    const plan = STATE.alphaRegen?.plans?.[curSid];
    const tier = String(dec.tier || "GREEN").toUpperCase();
    const topRep = plan?.stage2_replacements?.[0];
    mBox.innerHTML = `
      <div class="panel-header-mini" style="flex-wrap:wrap;gap:8px;">
        <div>
          <h4>🧬 แผนกู้คืน Alpha &amp; ระบบทดแทนอัตโนมัติ (Alpha Regeneration)</h4>
          <p class="panel-sub" style="font-size:12px;">
            ${plan ? _escHtml(plan.primary_headline_th) : (tier === "GREEN" ? "กลยุทธ์ยังอยู่ในโซน GREEN ปกติ — สามารถกดสแกนเชิงลึกเพื่อหาคู่แข่งที่ดีกว่าได้" : "กดปุ่มด้านขวาเพื่อเปิดศูนย์กู้คืน Alpha และสแกน 3 ขั้นตอน (Re-Calibrate + Replace + Synthesize)")}
          </p>
        </div>
        <button type="button" class="btn btn-primary btn-xs" onclick="jumpToAlphaRegen('${_escHtml(curSid)}')">🧬 เปิดในศูนย์กู้คืน Alpha →</button>
      </div>
      ${topRep ? `
        <div class="regen-rec-banner" style="margin-top:8px;font-size:12px;">
          ตัวแทนแนะนำอันดับ 1: <strong>${_escHtml(topRep.name_en)}</strong> (${topRep.tier} • Rob ${topRep.rob_grade} ${fmtNum(topRep.rob_score, 0)}) —
          OOS SR ${fmtNum(topRep.oos_sharpe, 2)} (<span class="text-emerald">${fmtSigned(topRep.delta_oos_sharpe, 2)}</span>) • Corr ${fmtSigned(topRep.corr_with_old, 2)}
        </div>
      ` : ""}
    `;
  }
}

function renderCusumBocpdChart(dec) {
  const ch = getOrCreateChart("chart-modal-cusum-bocpd");
  if (!ch || !dec) return;
  const cusum = dec.cusum || {};
  const bocpd = dec.bocpd || {};
  const dates = cusum.dates || [];
  const cusumVals = cusum.series || [];
  const bocpdDates = bocpd.dates || [];
  const bocpdProbs = bocpd.cp_prob_series || [];

  // Align weekly BOCPD change-point probabilities onto daily CUSUM timeline (LOCF)
  const alignedCp = [];
  let bi = 0;
  let lastVal = 0.0;
  for (let i = 0; i < dates.length; i++) {
    const d = dates[i];
    while (bi < bocpdDates.length && bocpdDates[bi] <= d) {
      lastVal = Number(bocpdProbs[bi] || 0) * 100.0;
      bi++;
    }
    alignedCp.push(Number(lastVal.toFixed(2)));
  }

  const warnT = Number(cusum.threshold_warn ?? 4.5);
  const killT = Number(cusum.threshold_kill ?? 7.5);

  ch.setOption({
    backgroundColor: "transparent",
    tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 12 } },
    legend: { top: 0, left: "center", textStyle: { color: "#94a3b8" }, data: ["Page's Downside CUSUM", "BOCPD P(r≤4) %"] },
    grid: { left: 52, right: 56, top: 36, bottom: 26 },
    xAxis: { type: "category", data: dates, axisLabel: { color: "#94a3b8", fontSize: 10 } },
    yAxis: [
      {
        type: "value",
        name: "CUSUM",
        nameTextStyle: { color: "#94a3b8", fontSize: 10.5 },
        axisLabel: { color: "#94a3b8", fontSize: 10 },
        splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } },
      },
      {
        type: "value",
        name: "CP Prob %",
        min: 0,
        max: 100,
        nameTextStyle: { color: "#94a3b8", fontSize: 10.5 },
        axisLabel: { color: "#94a3b8", fontSize: 10, formatter: (v) => `${v}%` },
        splitLine: { show: false },
      },
    ],
    series: [
      {
        name: "Page's Downside CUSUM",
        type: "line",
        yAxisIndex: 0,
        showSymbol: false,
        lineStyle: { width: 2.2, color: "#38bdf8" },
        areaStyle: { color: "rgba(56, 189, 248, 0.12)" },
        data: cusumVals,
        markLine: {
          silent: true,
          symbol: "none",
          data: [
            { yAxis: warnT, name: "Warn", lineStyle: { color: "#f59e0b", type: "dashed" }, label: { formatter: `Warn (${warnT})`, color: "#f59e0b", fontSize: 10 } },
            { yAxis: killT, name: "Kill", lineStyle: { color: "#f43f5e", type: "dashed" }, label: { formatter: `Kill (${killT})`, color: "#f43f5e", fontSize: 10 } },
          ],
        },
      },
      {
        name: "BOCPD P(r≤4) %",
        type: "line",
        yAxisIndex: 1,
        showSymbol: false,
        lineStyle: { width: 1.6, color: "#f59e0b" },
        areaStyle: { color: "rgba(245, 158, 11, 0.10)" },
        data: alignedCp,
      },
    ],
  }, true);
}

$("btn-run-cpcv").addEventListener("click", async () => {
  if (!STATE.currentDetail) return;
  const sid = STATE.currentDetail.meta.id;
  const bt = STATE.currentDetail.backtest;
  const btn = $("btn-run-cpcv");
  btn.disabled = true;
  btn.textContent = "⏳ กำลังรัน CPCV 70 Splits + Parameter Grid...";
  try {
    const res = await apiFetch(`/api/strategies/${encodeURIComponent(sid)}/firewall-audit`, {
      method: "POST",
      body: JSON.stringify({ cost_bps: bt.cost_bps ?? 10, eval_start: bt.eval_start || "2012-01-03" }),
    });
    $("fw-cpcv-result").classList.remove("hidden");

    const pboColor = res.pbo <= 0.10 ? "text-emerald" : (res.pbo <= 0.30 ? "text-cyan" : (res.pbo <= 0.50 ? "text-amber" : "text-rose"));
    const cpcvCards = [
      {
        label: "PBO (Overfit Prob.)",
        val: fmtNum(res.pbo_pct, 1, "%"),
        cls: pboColor,
        ok: Boolean(res.passed_pbo),
        rule: `Grade: ${res.pbo_grade} • ${res.n_splits} CPCV Splits`,
      },
      {
        label: "Parameter Plateau Ratio",
        val: fmtNum((res.plateau_ratio ?? 0) * 100, 1, "%"),
        cls: res.passed_plateau ? "text-emerald" : "text-amber",
        ok: Boolean(res.passed_plateau),
        rule: `${res.n_configs} Configs • Median Sharpe ${fmtNum(res.median_grid_sharpe, 2)}`,
      },
      {
        label: "IS → OOS Winner Sharpe",
        val: `${fmtNum(res.is_winner_mean_sharpe, 2)} → ${fmtNum(res.oos_winner_mean_sharpe, 2)}`,
        cls: "text-cyan",
        ok: (res.oos_winner_mean_sharpe ?? 0) > 0,
        rule: `Default: ${fmtNum(res.default_sharpe, 2)} • Best: ${fmtNum(res.best_sharpe, 2)}`,
      },
      {
        label: "Median Logit / P(OOS < 0)",
        val: `${fmtNum(res.median_logit, 2)} / ${fmtNum((res.prob_oos_loss ?? 0) * 100, 1, "%")}`,
        cls: (res.median_logit ?? 0) >= 0 ? "text-emerald" : "text-rose",
        ok: (res.median_logit ?? 0) >= 0,
        rule: `Embargo: ${res.embargo_days}d • Blocks: ${res.n_blocks}`,
      },
    ];
    $("fw-cpcv-kpis").innerHTML = cpcvCards.map((c) => `
      <div class="gate-check-item ${c.ok ? "ok" : "no"}">
        <div class="gate-check-label">${c.label}</div>
        <div class="gate-check-val ${c.cls}">${c.val}</div>
        <div class="gate-check-rule">${c.rule}</div>
      </div>
    `).join("");

    $("fw-cpcv-verdict").textContent = res.verdict_th || "";

    const grid = res.grid_results || [];
    $("fw-plateau-table").innerHTML = `
      <thead>
        <tr>
          <th>Parameter Config</th>
          <th class="num">Sharpe</th>
          <th class="num">CAGR %</th>
          <th class="num">Max DD %</th>
        </tr>
      </thead>
      <tbody>
        ${grid.map((g) => `
          <tr style="${g.is_default ? "background:rgba(56,189,248,0.10);font-weight:600;" : ""}">
            <td>${g.label}${g.is_default ? " <span class='badge badge-grade'>Default</span>" : ""}</td>
            <td class="num ${(g.sharpe ?? 0) >= 0.7 ? "text-emerald" : ""}">${fmtNum(g.sharpe, 2)}</td>
            <td class="num">${fmtNum(g.cagr_pct, 2, "%")}</td>
            <td class="num text-rose">${fmtNum(g.max_dd_pct, 2, "%")}</td>
          </tr>
        `).join("")}
      </tbody>
    `;
    showToast(`CPCV/PBO Audit เสร็จสิ้น: PBO = ${fmtNum(res.pbo_pct, 1, "%")} (${res.pbo_grade})`);
  } catch (err) {
    showToast(`CPCV/PBO Audit ผิดพลาด: ${err.message}`);
  } finally {
    btn.disabled = false;
    btn.textContent = "🔍 รัน CPCV / PBO & Parameter Plateau Audit";
  }
});

// ===========================================================================
// Universal Monte Carlo & Parameter Perturbation Robustness Lab Controller
// ===========================================================================
function renderRobustnessTab(rob, meta = null) {
  if (!$("rob-pillar-grid")) return;
  if (!rob || !rob.summary) {
    $("rob-score-pill").innerHTML = `<span class="badge badge-grade">ยังไม่มีผล Robustness</span>`;
    $("rob-verdict-text").textContent = "กดปุ่มด้านล่างเพื่อรัน Monte Carlo Path Simulation, Edge Permutation และ Parameter Perturbation สำหรับกลยุทธ์นี้";
    $("rob-pillar-grid").innerHTML = "";
    if ($("rob-quant-tearsheet")) $("rob-quant-tearsheet").innerHTML = "";
    return;
  }

  const sm = rob.summary || {};
  const ps = sm.pillar_scores || {};
  const mc = rob.mc_paths || {};
  const ed = rob.edge_test || {};
  const ex = rob.execution_stress || {};
  const rg = rob.regime_stability || {};
  const pp = rob.param_perturbation || {};
  const qm = rob.quant_metrics || {};
  const os = ex.outlier_stress || {};
  const gCls = robGradeClass(sm.grade);

  $("rob-score-pill").innerHTML = `
    <span class="badge badge-rob ${gCls}" style="font-size:12.5px;padding:5px 11px;">
      🛡️ Grade ${sm.grade || "-"} • ${fmtNum(sm.score, 1)} / 100
    </span>
  `;
  $("rob-verdict-text").textContent = sm.verdict_th || "-";

  const hasP = Boolean(pp.computed);
  const cards = [
    {
      label: "1. MC Path Survival (P50 / P5)",
      val: `${fmtNum(mc.cagr_p50, 1, "%")} / ${fmtNum(mc.cagr_p5, 1, "%")}`,
      cls: (mc.prob_positive_cagr_pct ?? 0) >= 85 ? "text-emerald" : "text-amber",
      ok: (mc.prob_positive_cagr_pct ?? 0) >= 85,
      rule: `P(CAGR>0): ${fmtNum(mc.prob_positive_cagr_pct, 1, "%")} • DD95: ${fmtNum(mc.mdd_p95, 1, "%")} • ${fmtNum(ps.mc, 1)}/20`,
    },
    {
      label: "2. Edge Permutation (Alpha / Tim p)",
      val: `${fmtNum(ed.alpha_p_value, 3)} / ${fmtNum(ed.timing_p_value, 3)}`,
      cls: (ed.alpha_p_value ?? 1) <= 0.10 ? "text-emerald" : "text-amber",
      ok: (ed.alpha_p_value ?? 1) <= 0.10,
      rule: `${ed.edge_class || "-"} • NW t=${fmtNum(ed.nw_t_stat, 2)} • ${fmtNum(ps.edge, 1)}/25`,
    },
    {
      label: "3. Param Perturbation (Retain / ≥70%)",
      val: hasP ? `${fmtNum(pp.sharpe_retention_pct, 0, "%")} / ${fmtNum(pp.pct_retain_70, 0, "%")}` : "ยังไม่รัน",
      cls: hasP ? (!pp.cliff_flag && (pp.pct_retain_70 ?? 0) >= 60 ? "text-emerald" : "text-rose") : "text-amber",
      ok: hasP && !pp.cliff_flag && (pp.pct_retain_70 ?? 0) >= 60,
      rule: hasP ? `${pp.n_samples} ชุด (±${fmtNum(pp.jitter_pct, 0, "%")}) • ${fmtNum(ps.param, 1)}/25` : "กดปุ่มด้านบนเพื่อรัน Perturbation",
    },
    {
      label: "4. Execution Delay (T+2 / Breakeven)",
      val: `${fmtNum(ex.delay_t2_retention_pct, 0, "%")} / ${fmtNum(ex.breakeven_cost_bps, 0)}bps`,
      cls: (ex.delay_t2_retention_pct ?? 0) >= 75 ? "text-cyan" : "text-amber",
      ok: (ex.delay_t2_retention_pct ?? 0) >= 75 && (ex.breakeven_cost_bps ?? 0) >= 25,
      rule: `Fill-Noise Retain: ${fmtNum(ex.noise_retention_pct, 0, "%")} • ${fmtNum(ps.execution, 1)}/15`,
    },
    {
      label: "5. Crisis & Jackknife Min SR",
      val: `${fmtNum(rg.min_jackknife_sharpe, 2)}`,
      cls: !rg.one_hit_wonder_flag && (rg.min_jackknife_sharpe ?? 0) >= 0.35 ? "text-emerald" : "text-amber",
      ok: !rg.one_hit_wonder_flag && (rg.positive_years_pct ?? 0) >= 65,
      rule: `ปีบวก: ${fmtNum(rg.positive_years_pct, 0, "%")} • Dropปีดีสุด: -${fmtNum(rg.best_year_sharpe_drop_pct, 0, "%")} • ${fmtNum(ps.regime, 1)}/15`,
    },
  ];

  $("rob-pillar-grid").innerHTML = cards.map((c) => `
    <div class="gate-check-item ${c.ok ? "ok" : "no"}">
      <div class="gate-check-label">${c.label}</div>
      <div class="gate-check-val ${c.cls}">${c.val}</div>
      <div class="gate-check-rule">${c.rule}</div>
    </div>
  `).join("");

  $("rob-mc-chip").textContent = `${mc.n_paths || 0} Paths • Block ${mc.avg_block_len || 10}d • Beat Bench ${fmtNum(mc.prob_beat_bench_pct, 1, "%")}`;
  $("rob-edge-chip").textContent = `Actual SR ${fmtNum(ed.actual_sharpe, 2)} (Smart ${fmtNum(ed.smart_sharpe, 2)}) • PSR ${fmtNum(ed.psr_0_pct, 1, "%")} • ${ed.n_perm || 0} Shift / ${ed.sign_perm_count || 0} Flip`;
  $("rob-param-chip").textContent = hasP ? `Default ${fmtNum(pp.default_sharpe, 2)} → Median ${fmtNum(pp.median_sharpe, 2)} (CV ${fmtNum(pp.param_cv, 2)} • IQR ${fmtNum(pp.sharpe_iqr, 2)})` : "รอการรัน Perturbation";
  $("rob-mdd-chip").textContent = `Actual ${fmtNum(mc.actual_mdd_pct, 1, "%")} • DD95 ${fmtNum(mc.mdd_p95, 1, "%")} • DD99 ${fmtNum(mc.mdd_p99, 1, "%")} • UW95 ${mc.mc_underwater_p95_days ?? "-"}d`;

  $("rob-edge-verdict").textContent = ed.verdict_th || "-";
  $("rob-param-verdict").textContent = pp.verdict_th || "-";

  if ($("rob-quant-tearsheet")) {
    const kv = (label, val, cls = "") => `
      <div class="rob-kv-row">
        <span class="rob-kv-label">${label}</span>
        <span class="rob-kv-val ${cls}">${val}</span>
      </div>`;
    $("rob-quant-tearsheet").innerHTML = qm.computed ? `
      <div class="rob-quant-card">
        <h4>📐 1. Return Quality &amp; Statistical Inference</h4>
        <div class="rob-kv-list">
          ${kv("PSR (SR > 0) / PSR (SR > 0.5)", `${fmtNum(ed.psr_0_pct, 1, "%")} / ${fmtNum(ed.psr_05_pct, 1, "%")}`, (ed.psr_0_pct ?? 0) >= 95 ? "text-emerald" : "text-amber")}
          ${kv("Min Track Record (MinTRL vs Actual)", `${fmtNum(ed.min_trl_years, 2)}y / ${fmtNum(ed.actual_years, 1)}y ${ed.trl_sufficient ? "✓" : "⚠"}`, ed.trl_sufficient ? "text-emerald" : "text-rose")}
          ${kv("Smart Sharpe (Lo Autocorrel. Adj)", `${fmtNum(ed.smart_sharpe, 2)} (ρ₁=${fmtNum(ed.lag1_autocorr, 2)})`, (ed.smart_sharpe ?? 0) >= 0.7 ? "text-cyan" : "")}
          ${kv("Sharpe 95% Conf. Interval", `[${fmtNum(ed.sharpe_ci95_low, 2)}, ${fmtNum(ed.sharpe_ci95_high, 2)}]`, "")}
          ${kv("Sortino / Calmar Ratio", `${fmtNum(qm.sortino, 2)} / ${fmtNum(qm.calmar, 2)}`, (qm.sortino ?? 0) >= 1.0 ? "text-emerald" : "")}
          ${kv("Omega Ratio / Gain-to-Pain", `${fmtNum(qm.omega_ratio, 2)} / ${fmtNum(qm.gain_to_pain, 2)}`, (qm.omega_ratio ?? 0) >= 1.25 ? "text-emerald" : "")}
          ${kv("Profit Factor (Daily / Monthly)", `${fmtNum(qm.profit_factor_daily, 2)} / ${fmtNum(qm.profit_factor_monthly, 2)}`, "")}
          ${kv("Tail Ratio / Common-Sense Ratio", `${fmtNum(qm.tail_ratio, 2)} / ${fmtNum(qm.common_sense_ratio, 2)}`, "")}
        </div>
      </div>
      <div class="rob-quant-card">
        <h4>⚠️ 2. Tail Risk, VaR/CVaR &amp; Recovery</h4>
        <div class="rob-kv-list">
          ${kv("Daily VaR 95% / CVaR (ES) 95%", `${fmtNum(qm.var_95_daily_pct, 2, "%")} / ${fmtNum(qm.cvar_95_daily_pct, 2, "%")}`, "text-rose")}
          ${kv("Daily VaR 99% / CVaR (ES) 99%", `${fmtNum(qm.var_99_daily_pct, 2, "%")} / ${fmtNum(qm.cvar_99_daily_pct, 2, "%")}`, "text-rose")}
          ${kv("Cornish-Fisher VaR 95% (Skew/Kurt Adj)", `${fmtNum(qm.cornish_fisher_var_95_pct, 2, "%")}`, "text-amber")}
          ${kv("Skewness / Excess Kurtosis", `${fmtNum(qm.skewness, 2)} / ${fmtNum(qm.excess_kurtosis, 2)}`, "")}
          ${kv("Ulcer Index / Martin Ratio", `${fmtNum(qm.ulcer_index, 2)} / ${fmtNum(qm.martin_ratio, 2)}`, "")}
          ${kv("Recovery Factor (CumRet / MDD)", `${fmtNum(qm.recovery_factor, 2)}x`, (qm.recovery_factor ?? 0) >= 3 ? "text-emerald" : "")}
          ${kv("Max Underwater (Actual / MC P50 / P95)", `${mc.max_underwater_days ?? qm.max_underwater_days ?? 0}d / ${mc.mc_underwater_p50_days ?? 0}d / ${mc.mc_underwater_p95_days ?? 0}d`, "")}
          ${kv("Worst Day / Worst Month", `${fmtNum(qm.worst_day_pct, 2, "%")} / ${fmtNum(qm.worst_month_pct, 2, "%")}`, "text-rose")}
        </div>
      </div>
      <div class="rob-quant-card">
        <h4>🎯 3. Kelly Sizing &amp; Monte Carlo Survival</h4>
        <div class="rob-kv-list">
          ${kv("Kelly Sizing (Full / Half / Quarter)", `${fmtNum(qm.full_kelly_x, 2)}x / ${fmtNum(qm.half_kelly_x, 2)}x / ${fmtNum(qm.quarter_kelly_x, 2)}x`, "text-cyan")}
          ${kv("Win Rate (Daily / Monthly)", `${fmtNum(qm.win_day_pct, 1, "%")} / ${fmtNum(qm.win_month_pct, 1, "%")}`, "")}
          ${kv("Payoff Ratio / Expectancy", `${fmtNum(qm.payoff_ratio, 2)}x / ${fmtSigned(qm.expectancy_bps_day, 2, " bps/d")}`, "")}
          ${kv("Max Consec Loss (Days / Months)", `${qm.max_consec_loss_days ?? 0}d / ${qm.max_consec_loss_months ?? 0}m`, "")}
          ${kv("MC P(CAGR > 0%) / P(CAGR > 10%)", `${fmtNum(mc.prob_positive_cagr_pct, 1, "%")} / ${fmtNum(mc.prob_cagr_gt_10_pct, 1, "%")}`, "text-emerald")}
          ${kv("MC P(SR > 0.5) / P(SR > 1.0)", `${fmtNum(mc.prob_sharpe_gt_05_pct, 1, "%")} / ${fmtNum(mc.prob_sharpe_gt_10_pct, 1, "%")}`, "")}
          ${kv("MC Sortino P50 / Calmar P50", `${fmtNum(mc.sortino_p50, 2)} / ${fmtNum(mc.calmar_p50, 2)}`, "")}
          ${kv("MC Ruin DD ≥15 / 25 / 30 / 50%", `${fmtNum(mc.prob_ruin_15_pct, 1)}% / ${fmtNum(mc.prob_ruin_25_pct, 1)}% / ${fmtNum(mc.prob_ruin_30_pct, 1)}% / ${fmtNum(mc.prob_ruin_50_pct, 1)}%`, (mc.prob_ruin_25_pct ?? 0) > 25 ? "text-rose" : "text-amber")}
        </div>
      </div>
      <div class="rob-quant-card">
        <h4>🧭 4. CAPM Attribution &amp; Outlier / Vol-Shock Stress</h4>
        <div class="rob-kv-list">
          ${kv("CAPM Beta vs SPY / Ann Alpha", `${fmtNum(qm.beta, 2)} / ${fmtSigned(qm.ann_alpha_pct, 2, "%")}`, (qm.ann_alpha_pct ?? 0) > 0 ? "text-emerald" : "text-rose")}
          ${kv("Corr vs SPY / R² / Tracking Err", `${fmtNum(qm.correlation_spy, 2)} / ${fmtNum(qm.r_squared, 2)} / ${fmtNum(qm.tracking_error_pct, 1, "%")}`, "")}
          ${kv("Up Capture / Down Capture vs SPY", `${fmtNum(qm.up_capture_pct, 1, "%")} / ${fmtNum(qm.down_capture_pct, 1, "%")}`, "text-cyan")}
          ${kv("Capture Ratio / Info Ratio", `${fmtNum(qm.capture_ratio, 2)}x / ${fmtNum(qm.information_ratio, 2)}`, "")}
          ${kv("Ex-Best 5 Days (CAGR / SR)", `${fmtNum(os.ex_best_5d_cagr_pct, 2, "%")} / ${fmtNum(os.ex_best_5d_sharpe, 2)}`, (os.ex_best_5d_sharpe ?? 0) >= 0.3 ? "text-emerald" : "text-amber")}
          ${kv("Ex-Best 10 Days (CAGR / SR)", `${fmtNum(os.ex_best_10d_cagr_pct, 2, "%")} / ${fmtNum(os.ex_best_10d_sharpe, 2)}`, "")}
          ${kv("Ex-Worst 5 Days (CAGR / SR)", `${fmtNum(os.ex_worst_5d_cagr_pct, 2, "%")} / ${fmtNum(os.ex_worst_5d_sharpe, 2)}`, "")}
          ${kv("Vol-Shock 1.5x / 2.0x Est. MDD", `${fmtNum(os.vol_shock_15x_mdd_pct, 1, "%")} / ${fmtNum(os.vol_shock_20x_mdd_pct, 1, "%")}`, "text-rose")}
        </div>
      </div>
    ` : "";
  }

  // Per-Parameter Sensitivity Table
  const pSens = pp.per_param_sensitivity || [];
  if (hasP && pSens.length) {
    $("rob-param-sens-table").innerHTML = `
      <thead>
        <tr>
          <th>พารามิเตอร์</th>
          <th class="num">ค่าตั้งต้น</th>
          <th class="num">Min SR</th>
          <th class="num">Max SR</th>
          <th class="num">Spread (Sensitivity)</th>
        </tr>
      </thead>
      <tbody>
        ${pSens.map((p) => `
          <tr>
            <td><strong>${p.label_th}</strong> <span style="color:var(--text-dim);font-size:11px;">(${p.key})</span></td>
            <td class="num">${p.default_value ?? "-"}</td>
            <td class="num">${fmtNum(p.min_sharpe, 2)}</td>
            <td class="num">${fmtNum(p.max_sharpe, 2)}</td>
            <td class="num ${(p.sensitivity_pct ?? 0) > 40 ? "text-rose" : "text-emerald"}">${fmtNum(p.spread_sharpe, 2)} (${fmtNum(p.sensitivity_pct, 0, "%")})</td>
          </tr>
        `).join("")}
      </tbody>
    `;
  } else {
    $("rob-param-sens-table").innerHTML = `<tbody><tr><td style="color:var(--text-muted);padding:12px;">ยังไม่มีข้อมูล Parameter Sensitivity — กดปุ่มรันด้านบนเพื่อทดสอบ</td></tr></tbody>`;
  }

  // Perturbation Samples Table
  const pSamples = pp.samples || [];
  if (hasP && pSamples.length) {
    $("rob-param-samples-table").innerHTML = `
      <thead>
        <tr>
          <th>ชุดพารามิเตอร์</th>
          <th class="num">ห่าง %</th>
          <th class="num">Sharpe</th>
          <th class="num">OOS SR</th>
          <th class="num">CAGR%</th>
          <th class="num">MDD%</th>
        </tr>
      </thead>
      <tbody>
        ${pSamples.map((s) => `
          <tr style="${s.kind === "default" ? "background:rgba(56,189,248,0.10);font-weight:600;" : ""}">
            <td>${s.label}${s.kind === "default" ? " <span class='badge badge-grade'>Default</span>" : ""}</td>
            <td class="num">${fmtNum(s.distance_pct, 1, "%")}</td>
            <td class="num ${(s.sharpe ?? 0) >= (pp.default_sharpe ?? 0) * 0.7 ? "text-emerald" : "text-rose"}">${fmtNum(s.sharpe, 2)}</td>
            <td class="num">${fmtNum(s.oos_sharpe, 2)}</td>
            <td class="num">${fmtNum(s.cagr_pct, 2, "%")}</td>
            <td class="num text-rose">${fmtNum(s.max_dd_pct, 1, "%")}</td>
          </tr>
        `).join("")}
      </tbody>
    `;
  } else {
    $("rob-param-samples-table").innerHTML = `<tbody><tr><td style="color:var(--text-muted);padding:12px;">ยังไม่มีชุดสุ่มพารามิเตอร์</td></tr></tbody>`;
  }

  // Delay & Cost Tables
  const dRows = ex.delay_ladder || [];
  $("rob-delay-table").innerHTML = dRows.length ? `
    <thead>
      <tr>
        <th>Execution Lag</th>
        <th class="num">Sharpe</th>
        <th class="num">CAGR%</th>
        <th class="num">MDD%</th>
        <th class="num">Retention</th>
      </tr>
    </thead>
    <tbody>
      ${dRows.map((d) => `
        <tr>
          <td>${d.label}</td>
          <td class="num">${fmtNum(d.sharpe, 2)}</td>
          <td class="num">${fmtNum(d.cagr_pct, 2, "%")}</td>
          <td class="num text-rose">${fmtNum(d.max_dd_pct, 1, "%")}</td>
          <td class="num ${(d.retention_pct ?? 0) >= 75 ? "text-emerald" : "text-amber"}">${fmtNum(d.retention_pct, 1, "%")}</td>
        </tr>
      `).join("")}
    </tbody>
  ` : "";
  $("rob-noise-summary").textContent =
    `Random Fill-Noise (${ex.n_noise_paths || 1000} เส้นทาง +0–20 bps & ดีเลย์สุ่ม 10%): Median SR = ${fmtNum(ex.noise_sharpe_p50, 2)} • P5 Worst SR = ${fmtNum(ex.noise_sharpe_p5, 2)} • P5 CAGR = ${fmtNum(ex.noise_cagr_p5, 1, "%")} • DD95 = ${fmtNum(ex.noise_mdd_p95, 1, "%")} (Retention ${fmtNum(ex.noise_retention_pct, 1, "%")})`;

  const cRows = ex.cost_ladder || [];
  $("rob-cost-table").innerHTML = cRows.length ? `
    <thead>
      <tr>
        <th>Cost Tier</th>
        <th class="num">Sharpe</th>
        <th class="num">CAGR%</th>
        <th class="num">Max DD%</th>
      </tr>
    </thead>
    <tbody>
      ${cRows.map((c) => `
        <tr>
          <td>${c.cost_bps} bps</td>
          <td class="num ${(c.sharpe ?? 0) >= 0.7 ? "text-emerald" : ((c.sharpe ?? 0) <= 0 ? "text-rose" : "")}">${fmtNum(c.sharpe, 2)}</td>
          <td class="num">${fmtNum(c.cagr_pct, 2, "%")}</td>
          <td class="num text-rose">${fmtNum(c.max_dd_pct, 1, "%")}</td>
        </tr>
      `).join("")}
    </tbody>
  ` : "";
  $("rob-cost-summary").textContent =
    `Breakeven Cost = ${(ex.breakeven_cost_bps ?? 0) >= 200 ? ">200" : fmtNum(ex.breakeven_cost_bps, 1)} bps ต่อรอบการซื้อขาย`;

  // Crisis & Jackknife Table
  $("rob-jackknife-summary").textContent =
    `Leave-One-Year-Out Jackknife: ปีที่ดีที่สุด ${rg.best_year || "-"} (${fmtSigned(rg.best_year_ret_pct, 1, "%")}) • ถ้าตัดปีนี้ออก Sharpe เหลือ ${fmtNum(rg.sharpe_without_best_year, 2)} (Min Jackknife SR = ${fmtNum(rg.min_jackknife_sharpe, 2)}) • Rolling 1Y/3Y บวก ${fmtNum(rg.rolling_1y_pos_pct, 0, "%")} / ${fmtNum(rg.rolling_3y_pos_pct, 0, "%")}${rg.one_hit_wonder_flag ? " • ⚠ พึ่งพาปีเดียวสูง" : ""}`;

  const crRows = rg.crises || [];
  $("rob-crisis-table").innerHTML = crRows.length ? `
    <thead>
      <tr>
        <th>ช่วงวิกฤต / ระบอบตลาด (Macro Regime)</th>
        <th>ช่วงเวลา</th>
        <th class="num">กลยุทธ์</th>
        <th class="num">SPY</th>
        <th class="num">Alpha</th>
        <th class="num">Max DD</th>
        <th class="num">Sharpe</th>
      </tr>
    </thead>
    <tbody>
      ${crRows.map((r) => `
        <tr>
          <td><strong>${r.label}</strong></td>
          <td class="num" style="font-size:11px;">${r.start} → ${r.end}</td>
          <td class="num ${(r.strat_ret_pct ?? 0) >= 0 ? "text-emerald" : "text-rose"}">${fmtSigned(r.strat_ret_pct, 2, "%")}</td>
          <td class="num">${fmtSigned(r.bench_ret_pct, 2, "%")}</td>
          <td class="num ${(r.alpha_pct ?? 0) >= 0 ? "text-cyan" : "text-amber"}">${fmtSigned(r.alpha_pct, 2, "%")}</td>
          <td class="num text-rose">${fmtNum(r.max_dd_pct, 1, "%")}</td>
          <td class="num">${fmtNum(r.sharpe, 2)}</td>
        </tr>
      `).join("")}
    </tbody>
  ` : "";
}

function renderRobustnessCharts(rob) {
  if (!rob) return;
  const mc = rob.mc_paths || {};
  const ed = rob.edge_test || {};
  const pp = rob.param_perturbation || {};

  // 1. Monte Carlo Equity Fan Chart
  const fanCh = getOrCreateChart("chart-rob-fan");
  const fan = mc.fan_chart || {};
  if (fanCh && fan.dates?.length) {
    fanCh.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11.5 } },
      legend: { top: 0, right: 6, textStyle: { color: "#94a3b8", fontSize: 10.5 }, data: ["Actual", "P50 (Median)", "P95", "P5"] },
      grid: { left: 52, right: 16, top: 28, bottom: 24 },
      xAxis: { type: "category", data: fan.dates, axisLabel: { color: "#94a3b8", fontSize: 10 } },
      yAxis: { type: "log", logBase: 10, axisLabel: { color: "#94a3b8", fontSize: 10 }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [
        { name: "P95", type: "line", showSymbol: false, lineStyle: { width: 1.2, type: "dashed", color: "#38bdf8" }, data: fan.p95 },
        { name: "P75", type: "line", showSymbol: false, lineStyle: { width: 1, opacity: 0.45, color: "#38bdf8" }, data: fan.p75 },
        { name: "P50 (Median)", type: "line", showSymbol: false, lineStyle: { width: 2, color: "#f59e0b" }, data: fan.p50 },
        { name: "P25", type: "line", showSymbol: false, lineStyle: { width: 1, opacity: 0.45, color: "#f43f5e" }, data: fan.p25 },
        { name: "P5", type: "line", showSymbol: false, lineStyle: { width: 1.2, type: "dashed", color: "#f43f5e" }, data: fan.p5 },
        { name: "Actual", type: "line", showSymbol: false, lineStyle: { width: 2.5, color: "#10b981" }, data: fan.actual },
      ],
    }, true);
  }

  // 2. Edge Permutation Histogram
  const edgeCh = getOrCreateChart("chart-rob-edge");
  const th = ed.timing_hist || {};
  if (edgeCh && th.bins?.length) {
    const actSr = Number(ed.actual_sharpe || 0);
    const closestBin = th.bins.reduce((best, b) => (Math.abs(b - actSr) < Math.abs(best - actSr) ? b : best), th.bins[0]);
    edgeCh.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11.5 } },
      grid: { left: 42, right: 18, top: 28, bottom: 26 },
      xAxis: { type: "category", data: th.bins.map((b) => b.toFixed(2)), axisLabel: { color: "#94a3b8", fontSize: 10 } },
      yAxis: { type: "value", axisLabel: { color: "#94a3b8", fontSize: 10 }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [
        {
          name: "Random Shift Sharpe",
          type: "bar",
          itemStyle: { color: "rgba(56, 189, 248, 0.55)", borderRadius: [3, 3, 0, 0] },
          data: th.counts,
          markLine: {
            symbol: "none",
            data: [{ xAxis: closestBin.toFixed(2), lineStyle: { color: "#10b981", width: 2.2 }, label: { formatter: `Actual ${actSr.toFixed(2)}`, color: "#10b981", fontSize: 10.5 } }],
          },
        },
      ],
    }, true);
  }

  // 3. Parameter Perturbation Scatter
  const paramCh = getOrCreateChart("chart-rob-param");
  if (paramCh) {
    const samples = pp.samples || [];
    const ptsDefault = samples.filter((s) => s.kind === "default").map((s) => [s.distance_pct, s.sharpe, s.label]);
    const ptsAxial = samples.filter((s) => s.kind === "axial").map((s) => [s.distance_pct, s.sharpe, s.label]);
    const ptsMc = samples.filter((s) => s.kind === "mc_joint").map((s) => [s.distance_pct, s.sharpe, s.label]);
    const plateauLine = (Number(pp.default_sharpe || 0) * 0.70);
    paramCh.setOption({
      backgroundColor: "transparent",
      tooltip: {
        trigger: "item",
        backgroundColor: "#0f172a",
        borderColor: "#334155",
        textStyle: { color: "#e2e8f0", fontSize: 11.5 },
        formatter: (p) => `${p.data[2]}<br/>Distance: ${p.data[0]}% • Sharpe: ${Number(p.data[1]).toFixed(2)}`,
      },
      legend: { top: 0, right: 6, textStyle: { color: "#94a3b8", fontSize: 10.5 }, data: ["Default", "Axial Sweep", "MC Joint"] },
      grid: { left: 44, right: 16, top: 28, bottom: 26 },
      xAxis: { type: "value", name: "Distance %", nameTextStyle: { color: "#94a3b8", fontSize: 10 }, axisLabel: { color: "#94a3b8", fontSize: 10 }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      yAxis: { type: "value", name: "Sharpe", nameTextStyle: { color: "#94a3b8", fontSize: 10 }, axisLabel: { color: "#94a3b8", fontSize: 10 }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [
        {
          name: "Default",
          type: "scatter",
          symbolSize: 13,
          itemStyle: { color: "#10b981" },
          data: ptsDefault,
          markLine: plateauLine > 0 ? {
            symbol: "none",
            data: [{ yAxis: plateauLine, lineStyle: { color: "#f59e0b", type: "dashed" }, label: { formatter: `70% Plateau (${plateauLine.toFixed(2)})`, color: "#f59e0b", fontSize: 10 } }],
          } : undefined,
        },
        { name: "Axial Sweep", type: "scatter", symbolSize: 9, itemStyle: { color: "#38bdf8" }, data: ptsAxial },
        { name: "MC Joint", type: "scatter", symbolSize: 9, itemStyle: { color: "#a855f7" }, data: ptsMc },
      ],
    }, true);
  }

  // 4. Monte Carlo Max Drawdown Distribution
  const mddCh = getOrCreateChart("chart-rob-mdd");
  const mh = mc.mdd_hist || {};
  if (mddCh && mh.bins?.length) {
    const actMdd = Number(mc.actual_mdd_pct || 0);
    const closestMdd = mh.bins.reduce((best, b) => (Math.abs(b - actMdd) < Math.abs(best - actMdd) ? b : best), mh.bins[0]);
    mddCh.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11.5 } },
      grid: { left: 42, right: 18, top: 28, bottom: 26 },
      xAxis: { type: "category", data: mh.bins.map((b) => `${b.toFixed(1)}%`), axisLabel: { color: "#94a3b8", fontSize: 10 } },
      yAxis: { type: "value", axisLabel: { color: "#94a3b8", fontSize: 10 }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [
        {
          name: "MC Path Count",
          type: "bar",
          itemStyle: { color: "rgba(244, 63, 94, 0.58)", borderRadius: [3, 3, 0, 0] },
          data: mh.counts,
          markLine: {
            symbol: "none",
            data: [{ xAxis: `${closestMdd.toFixed(1)}%`, lineStyle: { color: "#f59e0b", width: 2 }, label: { formatter: `Actual ${actMdd.toFixed(1)}%`, color: "#f59e0b", fontSize: 10.5 } }],
          },
        },
      ],
    }, true);
  }
}

$("btn-run-robustness")?.addEventListener("click", async () => {
  if (!STATE.currentDetail) return;
  const sid = STATE.currentDetail.meta.id;
  const bt = STATE.currentDetail.backtest;
  const btn = $("btn-run-robustness");
  btn.disabled = true;
  btn.textContent = "⏳ กำลังรัน Monte Carlo + Perturbation...";
  try {
    const nMc = Number($("rob-mc-paths")?.value || 5000);
    const nPerm = Number($("rob-n-perm")?.value || 1000);
    const nNoise = nMc >= 10000 ? 2000 : 1000;
    const res = await apiFetch(`/api/strategies/${encodeURIComponent(sid)}/robustness`, {
      method: "POST",
      body: JSON.stringify({
        cost_bps: bt.cost_bps ?? 10,
        eval_start: bt.eval_start || "2012-01-03",
        n_mc_paths: nMc,
        n_perm: nPerm,
        n_noise_paths: nNoise,
        avg_block_len: Number($("rob-block-len")?.value || 10),
        jitter_pct: Number($("rob-jitter-pct")?.value || 0.25),
        n_param_samples: Number($("rob-param-samples")?.value || 20),
      }),
    });
    if (res.cloud_snapshot) {
      showToast("โหมด Cloud แสดงผล Snapshot ล่าสุด • รันพารามิเตอร์สุ่มแบบสดได้บนเครื่อง Local");
    }
    STATE.currentDetail.backtest.metrics.robustness = res;
    renderRobustnessTab(res, STATE.currentDetail.meta);
    renderRobustnessCharts(res);
    resizeVisibleCharts();
    if (!res.cloud_snapshot) {
      await Promise.all([loadOverview(), loadRobustnessLeaderboard()]);
      showToast(`รัน Robustness เสร็จสิ้น: Score ${fmtNum(res.summary?.score, 1)} (Grade ${res.summary?.grade})`);
    }
  } catch (err) {
    showToast(`รัน Robustness ไม่สำเร็จ: ${err.message}`);
  } finally {
    btn.disabled = false;
    btn.textContent = "🎲 รัน Monte Carlo & Parameter Perturbation ใหม่";
  }
});

async function loadRobustnessLeaderboard() {
  if (!$("rob-leaderboard-body")) return;
  try {
    const data = await apiFetch("/api/robustness/leaderboard");
    STATE.robustnessLeaderboard = data;
    renderRobustnessLeaderboard();
  } catch (_) {}
}

function renderRobustnessLeaderboard() {
  const lb = STATE.robustnessLeaderboard;
  if (!lb || !$("rob-leaderboard-body")) return;
  const sm = lb.summary || {};
  const gc = sm.grade_counts || {};
  const strongCnt = (gc["A+"] || 0) + (gc["A"] || 0) + (gc["B"] || 0);

  $("rob-lb-kpis").innerHTML = [
    { label: "กลยุทธ์ที่ทดสอบทั้งหมด", val: `${sm.total || 0}`, cls: "text-cyan", ok: true, rule: `Perturbed: ${sm.audited_with_param || 0}/${sm.total || 0}` },
    { label: "คะแนนเฉลี่ย (Mean Score)", val: `${fmtNum(sm.avg_score, 1)}/100`, cls: "text-emerald", ok: (sm.avg_score ?? 0) >= 55, rule: `Grade A+/A/B: ${strongCnt} ตัว` },
    { label: "Edge มีนัยสำคัญ (p ≤ 0.10)", val: `${sm.pass_edge_count || 0}`, cls: "text-emerald", ok: (sm.pass_edge_count || 0) > 0, rule: "Block Sign-Flip + NW HAC" },
    { label: "Plateau แข็งแกร่ง (≥ 60%)", val: `${sm.pass_plateau_count || 0}`, cls: "text-cyan", ok: (sm.pass_plateau_count || 0) > 0, rule: "ไม่พบ Parameter Cliff" },
    { label: "เกรดเปราะบาง (D / F)", val: `${(gc["D"] || 0) + (gc["F"] || 0)}`, cls: "text-rose", ok: ((gc["D"] || 0) + (gc["F"] || 0)) === 0, rule: `D: ${gc["D"] || 0} • F: ${gc["F"] || 0}` },
  ].map((c) => `
    <div class="gate-check-item ${c.ok ? "ok" : "no"}">
      <div class="gate-check-label">${c.label}</div>
      <div class="gate-check-val ${c.cls}">${c.val}</div>
      <div class="gate-check-rule">${c.rule}</div>
    </div>
  `).join("");

  const fVal = $("rob-lb-filter")?.value || "all";
  const sVal = $("rob-lb-sort")?.value || "score";
  let rows = [...(lb.items || [])];
  if (fVal === "passed") rows = rows.filter((r) => r.passed);
  else if (fVal === "strong") rows = rows.filter((r) => ["A+", "A", "B"].includes(r.robustness_grade));
  else if (fVal === "edge_sig") rows = rows.filter((r) => (r.alpha_p_value ?? 1) <= 0.10);
  else if (fVal === "cliff") rows = rows.filter((r) => r.param_cliff_flag || ["D", "F"].includes(r.robustness_grade));

  if (sVal === "edge") rows.sort((a, b) => (a.alpha_p_value ?? 1) - (b.alpha_p_value ?? 1));
  else if (sVal === "psr") rows.sort((a, b) => (b.psr_0_pct ?? -1) - (a.psr_0_pct ?? -1) || (b.smart_sharpe ?? -99) - (a.smart_sharpe ?? -99));
  else if (sVal === "omega") rows.sort((a, b) => (b.omega_ratio ?? -1) - (a.omega_ratio ?? -1));
  else if (sVal === "sortino") rows.sort((a, b) => (b.sortino ?? -99) - (a.sortino ?? -99));
  else if (sVal === "kelly") rows.sort((a, b) => (b.half_kelly_x ?? -1) - (a.half_kelly_x ?? -1));
  else if (sVal === "plateau") rows.sort((a, b) => (b.param_plateau_pct ?? -1) - (a.param_plateau_pct ?? -1));
  else if (sVal === "mc_dd") rows.sort((a, b) => (b.mc_dd_95_pct ?? -999) - (a.mc_dd_95_pct ?? -999));
  else if (sVal === "delay") rows.sort((a, b) => (b.delay_t2_retention_pct ?? -1) - (a.delay_t2_retention_pct ?? -1));
  else rows.sort((a, b) => (b.robustness_score ?? 0) - (a.robustness_score ?? 0));

  $("rob-leaderboard-body").innerHTML = rows.map((r) => {
    const pTxt = r.has_param_perturbation
      ? `${fmtNum(r.param_retention_pct, 0, "%")} / ${fmtNum(r.param_plateau_pct, 0, "%")}${r.param_cliff_flag ? " ⚠" : ""}`
      : `<span style="color:var(--text-dim);">รอคำนวณ</span>`;
    return `
      <tr>
        <td>
          <strong>${r.name_en}</strong> ${r.passed ? `<span class="badge badge-pass" style="font-size:10px;">STOCK</span>` : ""}
          <div style="font-size:11px;color:var(--text-muted);">${r.name_th}</div>
        </td>
        <td>${robBadgeHtml(r.robustness_score, r.robustness_grade, r.has_param_perturbation)}</td>
        <td class="num">${fmtNum(r.mc_cagr_p50, 1, "%")} / <span class="${(r.mc_cagr_p5 ?? 0) >= 0 ? "text-emerald" : "text-rose"}">${fmtNum(r.mc_cagr_p5, 1, "%")}</span></td>
        <td class="num text-rose">${fmtNum(r.mc_dd_95_pct, 1, "%")}</td>
        <td class="num"><span class="${(r.alpha_p_value ?? 1) <= 0.10 ? "text-emerald" : "text-amber"}">${fmtNum(r.alpha_p_value, 3)}</span> / ${fmtNum(r.timing_p_value, 3)}</td>
        <td class="num"><span class="${(r.psr_0_pct ?? 0) >= 95 ? "text-emerald" : "text-amber"}">${fmtNum(r.psr_0_pct, 1, "%")}</span> / ${fmtNum(r.smart_sharpe, 2)}</td>
        <td class="num">${fmtNum(r.omega_ratio, 2)} / <span class="text-rose">${fmtNum(r.cvar_95_daily_pct, 2, "%")}</span> / <span class="text-cyan">${fmtNum(r.half_kelly_x, 2)}x</span></td>
        <td class="num">${pTxt}</td>
        <td class="num ${(r.delay_t2_retention_pct ?? 0) >= 75 ? "text-cyan" : "text-amber"}">${fmtNum(r.delay_t2_retention_pct, 0, "%")}</td>
        <td class="num ${(r.min_jackknife_sharpe ?? 0) >= 0.35 ? "text-emerald" : "text-rose"}">${fmtNum(r.min_jackknife_sharpe, 2)}${r.one_hit_wonder_flag ? " ⚠" : ""}</td>
        <td><button type="button" class="btn btn-outline btn-xs" onclick="openStrategyModal('${r.id}', 'robustness')">เปิด Lab 🎲</button></td>
      </tr>
    `;
  }).join("");
}

$("rob-lb-filter")?.addEventListener("change", renderRobustnessLeaderboard);
$("rob-lb-sort")?.addEventListener("change", renderRobustnessLeaderboard);

$("btn-rob-run-all")?.addEventListener("click", async () => {
  const btn = $("btn-rob-run-all");
  btn.disabled = true;
  const orig = btn.textContent;
  btn.textContent = "⏳ กำลังรัน Monte Carlo + Perturbation ครบทุกกลยุทธ์ (~1-2 นาที)...";
  try {
    const res = await apiFetch("/api/robustness/run-all", {
      method: "POST",
      body: JSON.stringify({ n_mc_paths: 5000, n_perm: 1000, n_noise_paths: 1000, n_param_samples: 14, jitter_pct: 0.25 }),
    });
    STATE.robustnessLeaderboard = res;
    renderRobustnessLeaderboard();
    await loadOverview();
    showToast(`ทดสอบ Robustness ครบทุกกลยุทธ์แล้ว (${res.summary?.total || 0} ตัว • คะแนนเฉลี่ย ${fmtNum(res.summary?.avg_score, 1)})`);
  } catch (err) {
    showToast(`รัน Robustness Leaderboard ไม่สำเร็จ: ${err.message}`);
  } finally {
    btn.disabled = false;
    btn.textContent = orig;
  }
});

// ===========================================================================
// View 5: Quant Factory (HRP Portfolio Builder + Alpha Decay Governance)
// ===========================================================================
function renderFactoryStrategySelector(strategies) {
  const box = $("factory-strat-list");
  if (!box) return;
  const builtin = (strategies || []).filter((s) => !s.is_custom);

  if (!STATE.factorySelectedIds) {
    const passedIds = builtin.filter((s) => s.passed).map((s) => s.id);
    STATE.factorySelectedIds = new Set(passedIds.length >= 2 ? passedIds : builtin.slice(0, 4).map((s) => s.id));
  }

  box.innerHTML = builtin.map((s) => {
    const checked = STATE.factorySelectedIds.has(s.id);
    const tierCls = s.decay_tier === "RED" ? "text-rose" : (s.decay_tier === "YELLOW" ? "text-amber" : "text-emerald");
    return `
      <label class="factory-strat-item ${checked ? "checked" : ""}" data-sid="${s.id}">
        <input type="checkbox" class="factory-strat-chk" value="${s.id}" ${checked ? "checked" : ""} />
        <div class="factory-strat-meta">
          <div class="factory-strat-name" title="${s.name_en}">${s.name_en}</div>
          <div class="factory-strat-sub">
            <span class="${s.passed ? "text-emerald" : "text-rose"}">${s.passed ? "PASS" : "FAIL"}</span>
            <span>Sh ${fmtNum(s.full.sharpe, 2)}</span>
            <span class="${tierCls}">● ${s.decay_tier || "GREEN"}</span>
          </div>
        </div>
      </label>
    `;
  }).join("");

  box.querySelectorAll(".factory-strat-chk").forEach((chk) => {
    chk.addEventListener("change", () => {
      if (chk.checked) STATE.factorySelectedIds.add(chk.value);
      else STATE.factorySelectedIds.delete(chk.value);
      chk.closest(".factory-strat-item")?.classList.toggle("checked", chk.checked);
    });
  });
}

function setFactorySelection(ids) {
  STATE.factorySelectedIds = new Set(ids);
  if (STATE.overview) renderFactoryStrategySelector(STATE.overview.strategies);
}

$("btn-preset-stock")?.addEventListener("click", () => {
  const ids = (STATE.overview?.strategies || []).filter((s) => !s.is_custom && s.passed).map((s) => s.id);
  setFactorySelection(ids);
  showToast(`เลือกเฉพาะกลยุทธ์ที่ผ่าน Stock (${ids.length} กลยุทธ์)`);
});

$("btn-preset-allweather")?.addEventListener("click", () => {
  const allIds = new Set((STATE.overview?.strategies || []).filter((s) => !s.is_custom).map((s) => s.id));
  const target = ["ewmac_carver", "risk_parity", "hmm_regime", "tom_eom_flow"].filter((id) => allIds.has(id));
  setFactorySelection(target);
  showToast(`เลือก All-Weather 4 แขนง (${target.length} กลยุทธ์)`);
});

$("btn-preset-all")?.addEventListener("click", () => {
  const ids = (STATE.overview?.strategies || []).filter((s) => !s.is_custom).map((s) => s.id);
  setFactorySelection(ids);
});

$("btn-preset-clear")?.addEventListener("click", () => {
  setFactorySelection([]);
});

async function buildMultiStrategyPortfolio() {
  const selected = Array.from(STATE.factorySelectedIds || []);
  if (selected.length < 1) {
    showToast("กรุณาเลือกอย่างน้อย 1 กลยุทธ์ก่อนสร้างพอร์ตผสม");
    return;
  }

  const btn = $("btn-build-portfolio");
  btn.disabled = true;
  btn.textContent = "⏳ กำลังประกอบพอร์ต HRP...";
  try {
    const payload = {
      strategy_ids: selected,
      method: $("factory-method").value || "hrp",
      target_vol: parseFloat($("factory-target-vol").value || "12") / 100.0,
      kelly_fraction: parseFloat($("factory-kelly-frac").value || "0.5"),
      inertia_buffer: parseFloat($("factory-inertia").value || "10") / 100.0,
      cost_bps: parseFloat($("factory-cost-bps").value || "10"),
    };
    const res = await apiFetch("/api/portfolio/build", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    STATE.lastPortfolio = res;
    renderPortfolioBuildResult(res);
  } catch (err) {
    showToast(`สร้างพอร์ตไม่สำเร็จ: ${err.message}`);
  } finally {
    btn.disabled = false;
    btn.textContent = "⚡ สร้างพอร์ตผสมด้วย Python";
  }
}

$("btn-build-portfolio")?.addEventListener("click", buildMultiStrategyPortfolio);

function renderPortfolioBuildResult(res) {
  $("factory-portfolio-result").classList.remove("hidden");
  const full = res.portfolio_metrics_full || {};
  const oos = res.portfolio_metrics_oos || {};
  const eqM = res.equal_weight_metrics || {};
  const spyM = res.spy_metrics || {};
  const kelly = res.kelly || {};
  const fa = res.factor_attribution || {};

  // 4 KPI Cards
  $("factory-port-kpis").innerHTML = `
    <div class="kpi-card">
      <div class="kpi-label">Combined CAGR / Sharpe (${String(res.method || "HRP").toUpperCase()})</div>
      <div class="kpi-value text-emerald">${fmtNum(full.cagr_pct, 2, "%")} <span style="font-size:16px;color:var(--cyan);">/ Sh ${fmtNum(full.sharpe, 2)}</span></div>
      <div class="kpi-sub">Equal-Weight Sh ${fmtNum(eqM.sharpe, 2)} • SPY Sh ${fmtNum(spyM.sharpe, 2)}</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">Out-of-Sample Sharpe (2020+)</div>
      <div class="kpi-value text-cyan">${fmtNum(oos.sharpe, 2)}</div>
      <div class="kpi-sub">OOS CAGR ${fmtNum(oos.cagr_pct, 2, "%")} • Calmar ${fmtNum(full.calmar, 2)}</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">Combined Max Drawdown</div>
      <div class="kpi-value text-rose">${fmtNum(full.max_drawdown_pct, 2, "%")}</div>
      <div class="kpi-sub">Ann. Vol ${fmtNum(full.ann_vol_pct, 2, "%")} • Eff. Leverage ${fmtNum(res.effective_leverage, 2)}x</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">Carver Diversification Multiplier</div>
      <div class="kpi-value text-indigo">${fmtNum(res.diversification_multiplier, 2)}x</div>
      <div class="kpi-sub">Rec. Kelly Vol: ${fmtNum(kelly.recommended_target_vol_pct, 1, "%")} (${fmtNum(kelly.recommended_kelly_fraction, 2)}x Kelly)</div>
    </div>
  `;

  $("factory-div-mult").textContent = `Div Multiplier: ${fmtNum(res.diversification_multiplier, 2)}x • Eff. Lev: ${fmtNum(res.effective_leverage, 2)}x`;

  // Optimal Weights Bars
  const namesMap = res.strategy_names || {};
  const wEntries = Object.entries(res.weights || {}).sort((a, b) => Number(b[1]) - Number(a[1]));
  $("factory-weights-bars").innerHTML = wEntries.map(([sid, w]) => {
    const pct = Number(w) * 100.0;
    const label = namesMap[sid] ? namesMap[sid].split("(")[0].trim().slice(0, 26) : sid;
    return `
      <div class="weight-bar-row" style="grid-template-columns: 165px 1fr 56px;">
        <span title="${namesMap[sid] || sid}" style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${label}</span>
        <div class="weight-bar-track"><div class="weight-bar-fill" style="width:${Math.min(pct, 100).toFixed(1)}%"></div></div>
        <span style="text-align:right">${pct.toFixed(1)}%</span>
      </div>
    `;
  }).join("");

  // Kelly & 4-Factor Diagnostics
  const diagCells = [
    ["Full Kelly f*", fmtNum(kelly.full_kelly, 2, "x"), `Half: ${fmtNum(kelly.half_kelly, 2)}x`, "text-cyan"],
    ["Quarter Kelly", fmtNum(kelly.quarter_kelly, 2, "x"), `Rec: ${fmtNum(kelly.recommended_kelly_fraction, 2)}x`, "text-indigo"],
    ["Skew / ExKurt", `${fmtNum(kelly.skewness, 2)} / ${fmtNum(kelly.excess_kurtosis, 1)}`, "Tail-risk check", ""],
    ["4-Factor Alpha", fa.available ? fmtSigned(fa.alpha_ann_pct, 2, "%") : "-", fa.available ? `t=${fmtNum(fa.alpha_tstat, 2)}` : "N/A", (fa.alpha_ann_pct ?? 0) >= 0 ? "text-emerald" : "text-rose"],
    ["Market Beta", fa.available ? fmtNum(fa.beta_mkt, 3) : "-", fa.available ? `R²=${fmtNum(fa.r_squared, 2)}` : "N/A", "text-cyan"],
    ["Momentum Beta", fa.available ? fmtSigned(fa.beta_mom, 3) : "-", fa.available ? `HML ${fmtSigned(fa.beta_hml, 2)}` : "N/A", ""],
  ];
  $("factory-kelly-diag").innerHTML = diagCells.map(([lbl, val, sub, cls]) => `
    <div class="sim-metric-box">
      <div class="mini-metric-label">${lbl}</div>
      <div class="mini-metric-val ${cls}" style="font-size:13.5px;">${val}</div>
      <div style="font-size:10.5px;color:var(--text-dim);">${sub}</div>
    </div>
  `).join("");

  // Extended Full Quant Scorecard for HRP Portfolio
  const exq = res.extra_quant || {};
  if ($("factory-extra-quant")) {
    const exCells = [
      ["Omega Ratio", fmtNum(exq.omega, 2), "Gain / Loss vs Rf", (exq.omega ?? 0) >= 1.2 ? "text-emerald" : ""],
      ["Ulcer / UPI", `${fmtNum(exq.ulcer_index, 1, "%")} / ${fmtNum(exq.upi, 2)}`, "Martin Ratio", (exq.upi ?? 0) >= 1.0 ? "text-emerald" : "text-cyan"],
      ["Pain / Tail", `${fmtNum(exq.pain_ratio, 2)} / ${fmtNum(exq.tail_ratio, 2)}`, `UW max ${exq.max_dd_days ?? "-"}d`, ""],
      ["VaR / CVaR 95%", `${fmtNum(exq.var95_daily_pct, 2, "%")} / ${fmtNum(exq.cvar95_daily_pct, 2, "%")}`, "Daily Tail Risk", "text-rose"],
      ["Info Ratio / TE", `${fmtSigned(exq.info_ratio, 2)} / ${fmtNum(exq.tracking_error_pct, 1, "%")}`, exq.treynor != null ? `Treynor ${fmtNum(exq.treynor, 1)}` : "Low Beta", "text-cyan"],
      ["Up / Down Cap", `${fmtNum(exq.upside_capture_pct, 0, "%")} / ${fmtNum(exq.downside_capture_pct, 0, "%")}`, `+Years ${fmtNum(exq.pos_years_pct, 0, "%")}`, "text-emerald"],
      ["COVID / 2022", `${exq.ret_covid_pct != null ? fmtSigned(exq.ret_covid_pct, 1, "%") : "-"} / ${exq.ret_2022_pct != null ? fmtSigned(exq.ret_2022_pct, 1, "%") : "-"}`, "Stress Windows", "text-amber"],
      ["2026 YTD", exq.ret_2026_ytd_pct != null ? fmtSigned(exq.ret_2026_ytd_pct, 1, "%") : "-", "Latest Year", (exq.ret_2026_ytd_pct ?? 0) >= 0 ? "text-emerald" : "text-rose"],
    ];
    $("factory-extra-quant").innerHTML = exCells.map(([lbl, val, sub, cls]) => `
      <div class="sim-metric-box">
        <div class="mini-metric-label">${lbl}</div>
        <div class="mini-metric-val ${cls}" style="font-size:12.5px;">${val}</div>
        <div style="font-size:10px;color:var(--text-dim);">${sub}</div>
      </div>
    `).join("");
  }

  $("factory-bench-compare").textContent =
    `${String(res.method || "HRP").toUpperCase()} Sh ${fmtNum(full.sharpe, 2)} vs Equal-Wt Sh ${fmtNum(eqM.sharpe, 2)} vs SPY Sh ${fmtNum(spyM.sharpe, 2)}`;

  // Multi-Index Benchmark Matrix Table
  renderFactoryBenchTable(res.benchmark_comparison || []);

  requestAnimationFrame(() => {
    renderFactoryCorrelationChart(res.corr_matrix || [], res.corr_labels || res.strategy_ids || []);
    if (typeof renderFactoryTailCorrPanel === "function") {
      renderFactoryTailCorrPanel(res.tail_correlation || null);
    }
    renderFactoryEquityChart(res.equity || {}, String(res.method || "HRP").toUpperCase(), res.benchmark_equities || {});
    if (typeof renderFactoryOverlayResult === "function" && res.risk_overlay) {
      STATE.lastOverlay = res.risk_overlay;
      renderFactoryOverlayResult(res.risk_overlay);
    }
    resizeVisibleCharts();
  });
}

function renderFactoryCorrelationChart(matrix, labels) {
  const ch = getOrCreateChart("chart-factory-corr");
  if (!ch || !matrix.length) return;
  const shortLabels = labels.map((l) => String(l).slice(0, 14));
  const data = [];
  for (let i = 0; i < matrix.length; i++) {
    for (let j = 0; j < matrix[i].length; j++) {
      data.push([j, i, Number(Number(matrix[i][j]).toFixed(2))]);
    }
  }
  ch.setOption({
    backgroundColor: "transparent",
    tooltip: {
      position: "top",
      backgroundColor: "#0f172a",
      borderColor: "#334155",
      textStyle: { color: "#e2e8f0", fontSize: 11.5 },
      formatter: (p) => `${labels[p.value[1]]} × ${labels[p.value[0]]}<br/>Corr: <b>${p.value[2].toFixed(2)}</b>`,
    },
    grid: { left: 96, right: 20, top: 14, bottom: 72 },
    xAxis: {
      type: "category",
      data: shortLabels,
      axisLabel: { color: "#94a3b8", fontSize: 10, rotate: 35 },
      splitArea: { show: true },
    },
    yAxis: {
      type: "category",
      data: shortLabels,
      axisLabel: { color: "#94a3b8", fontSize: 10 },
      splitArea: { show: true },
    },
    visualMap: {
      min: -1,
      max: 1,
      calculable: false,
      orient: "horizontal",
      left: "center",
      bottom: 0,
      itemWidth: 10,
      itemHeight: 110,
      textStyle: { color: "#94a3b8", fontSize: 10 },
      inRange: { color: ["#1d4ed8", "#0f172a", "#10b981", "#f59e0b", "#ef4444"] },
    },
    series: [
      {
        name: "Correlation",
        type: "heatmap",
        data,
        label: { show: shortLabels.length <= 10, color: "#f8fafc", fontSize: 9.5, formatter: (p) => p.value[2].toFixed(2) },
        emphasis: { itemStyle: { shadowBlur: 8, shadowColor: "rgba(0,0,0,0.5)" } },
      },
    ],
  }, true);
}

function renderFactoryBenchTable(rows) {
  const tbl = $("factory-bench-table");
  if (!tbl) return;
  if ($("factory-bench-count")) $("factory-bench-count").textContent = `${rows.length} Series`;
  if (!rows.length) {
    tbl.innerHTML = `<tbody><tr><td style="text-align:center;color:var(--text-dim);padding:14px;">ยังไม่มีข้อมูลเทียบดัชนี (กดสร้างพอร์ตผสมใหม่)</td></tr></tbody>`;
    return;
  }
  const sCell = (v, suffix = "%") => (v == null || Number.isNaN(Number(v)))
    ? `<span style="color:var(--text-dim);">-</span>`
    : `<span class="${Number(v) >= 0 ? "text-emerald" : "text-rose"}">${fmtSigned(v, 1, suffix)}</span>`;
  tbl.innerHTML = `
    <thead>
      <tr>
        <th>พอร์ต / ดัชนี</th>
        <th>ช่วง</th>
        <th class="num">CAGR</th>
        <th class="num">OOS CAGR</th>
        <th class="num">Vol</th>
        <th class="num">Sharpe</th>
        <th class="num">OOS Sh</th>
        <th class="num">Sortino</th>
        <th class="num">Calmar</th>
        <th class="num">Omega</th>
        <th class="num">MaxDD</th>
        <th class="num">CVaR95(M)</th>
        <th class="num">Corr</th>
        <th class="num">COVID</th>
        <th class="num">2022</th>
        <th class="num">2026 YTD</th>
      </tr>
    </thead>
    <tbody>
      ${rows.map((r) => `
        <tr style="${r.is_portfolio ? "background:rgba(16,185,129,0.12);" : ""}">
          <td><strong>${_escHtml(r.label)}</strong> <span class="badge badge-branch" style="font-size:9.5px;padding:1px 5px;">${_escHtml(r.category)}</span></td>
          <td style="font-size:10.5px;color:var(--text-dim);white-space:nowrap;">${_escHtml(r.coverage || "-")}</td>
          <td class="num ${Number(r.cagr_pct) >= 0 ? "text-emerald" : "text-rose"}"><strong>${fmtNum(r.cagr_pct, 2, "%")}</strong></td>
          <td class="num">${fmtNum(r.oos_cagr_pct, 1, "%")}</td>
          <td class="num">${fmtNum(r.vol_pct, 1, "%")}</td>
          <td class="num ${Number(r.sharpe) >= 1.0 ? "text-emerald" : ""}"><strong>${fmtNum(r.sharpe, 2)}</strong></td>
          <td class="num ${Number(r.oos_sharpe) >= 1.0 ? "text-cyan" : ""}">${fmtNum(r.oos_sharpe, 2)}</td>
          <td class="num">${fmtNum(r.sortino, 2)}</td>
          <td class="num">${fmtNum(r.calmar, 2)}</td>
          <td class="num">${fmtNum(r.omega, 2)}</td>
          <td class="num text-rose">${fmtNum(r.max_dd_pct, 1, "%")}</td>
          <td class="num text-rose">${fmtNum(r.cvar95_monthly_pct, 1, "%")}</td>
          <td class="num">${fmtNum(r.corr_to_port, 2)}</td>
          <td class="num">${sCell(r.ret_covid_pct)}</td>
          <td class="num">${sCell(r.ret_2022_pct)}</td>
          <td class="num">${sCell(r.ret_2026_ytd_pct)}</td>
        </tr>
      `).join("")}
    </tbody>
  `;
}

function renderFactoryEquityChart(eq, methodLabel, benchEquities = {}) {
  const ch = getOrCreateChart("chart-factory-equity");
  if (!ch || !eq.dates) return;
  const pName = `${methodLabel} Portfolio`;
  const idxSpecs = [
    ["QQQ", "QQQ (Nasdaq)", "#a855f7", false],
    ["BAL_60_40", "60/40 (SPY/IEF)", "#f59e0b", true],
    ["GLD", "GLD (Gold)", "#eab308", true],
    ["EFA", "EFA (Intl DM)", "#06b6d4", false],
    ["EEM", "EEM (EM)", "#f97316", false],
    ["TLT", "TLT (20Y+ Bond)", "#60a5fa", false],
    ["DIA", "DIA (Dow 30)", "#ec4899", false],
    ["IWM", "IWM (Russell)", "#fb7185", false],
  ];
  const legendData = [pName, "Equal Weight (1/N)", "SPY Benchmark"];
  const selected = { [pName]: true, "Equal Weight (1/N)": true, "SPY Benchmark": true };
  const series = [
    { name: pName, type: "line", showSymbol: false, lineStyle: { width: 2.6, color: "#10b981" }, data: eq.portfolio_equity },
    { name: "Equal Weight (1/N)", type: "line", showSymbol: false, lineStyle: { width: 1.8, color: "#38bdf8" }, data: eq.equal_equity },
    { name: "SPY Benchmark", type: "line", showSymbol: false, lineStyle: { width: 1.5, color: "#94a3b8", type: "dashed" }, data: eq.benchmark_equity },
  ];
  idxSpecs.forEach(([bid, lbl, clr, defOn]) => {
    const arr = benchEquities?.[bid];
    if (Array.isArray(arr) && arr.length === eq.dates.length) {
      legendData.push(lbl);
      selected[lbl] = defOn;
      series.push({
        name: lbl,
        type: "line",
        showSymbol: false,
        lineStyle: { width: 1.4, color: clr, opacity: 0.85 },
        data: arr,
      });
    }
  });
  ch.setOption({
    backgroundColor: "transparent",
    tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11.5 } },
    legend: { top: 0, right: 6, type: "scroll", textStyle: { color: "#94a3b8", fontSize: 10.5 }, data: legendData, selected },
    grid: { left: 54, right: 18, top: 34, bottom: 26 },
    xAxis: { type: "category", data: eq.dates, axisLabel: { color: "#94a3b8", fontSize: 10 } },
    yAxis: {
      type: "value",
      axisLabel: { color: "#94a3b8", fontSize: 10 },
      splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } },
    },
    series,
  }, true);
}

async function loadGovernanceSummary() {
  try {
    STATE.governance = await apiFetch("/api/governance/summary");
    renderGovernanceDashboard();
  } catch (_) {}
}

function renderGovernanceDashboard() {
  const gov = STATE.governance;
  if (!gov) return;
  const counts = gov.counts || {};
  const ledger = gov.trial_ledger || {};

  $("gov-kpi-green").textContent = counts.GREEN ?? 0;
  $("gov-kpi-yellow").textContent = counts.YELLOW ?? 0;
  $("gov-kpi-red").textContent = counts.RED ?? 0;
  $("gov-kpi-trials").textContent = ledger.total_trials ?? 0;

  if ($("nav-factory-badge")) {
    $("nav-factory-badge").textContent = (counts.RED || 0) > 0 ? `${counts.RED} RED` : `${counts.GREEN || 0} OK`;
  }

  const tierFilter = $("gov-tier-filter")?.value || "all";
  const sortKey = $("gov-sort-select")?.value || "tier";

  let rows = [...(gov.strategies || [])];
  if (tierFilter !== "all") {
    rows = rows.filter((r) => r.tier === tierFilter);
  }

  const tierRank = { RED: 3, YELLOW: 2, GREEN: 1 };
  if (sortKey === "tier") {
    rows.sort((a, b) => (tierRank[b.tier] - tierRank[a.tier]) || ((b.current_cusum || 0) - (a.current_cusum || 0)));
  } else if (sortKey === "dsr") {
    rows.sort((a, b) => (b.dsr || 0) - (a.dsr || 0));
  } else if (sortKey === "cusum") {
    rows.sort((a, b) => (b.current_cusum || 0) - (a.current_cusum || 0));
  } else if (sortKey === "sharpe") {
    rows.sort((a, b) => (b.sharpe || 0) - (a.sharpe || 0));
  }

  const sprtBadge = (st) => {
    if (st === "DECAY_CONFIRMED") return `<span class="badge badge-fail">DECAY</span>`;
    if (st === "EDGE_CONFIRMED") return `<span class="badge badge-pass">EDGE OK</span>`;
    return `<span class="badge badge-branch">MONITOR</span>`;
  };

  const bocpdBadge = (cp, prob) => {
    const pct = fmtNum((prob ?? 0) * 100, 1, "%");
    return cp
      ? `<span class="badge badge-fail">⚠ CP (${pct})</span>`
      : `<span class="badge badge-branch">Stable (${pct})</span>`;
  };

  $("gov-table-body").innerHTML = rows.map((r) => `
    <tr>
      <td>
        <strong>${r.name_en}</strong>
        <div style="font-size:11px;color:var(--text-dim);">${r.branch_name_th.split("(")[0].trim()} • Sh ${fmtNum(r.sharpe, 2)}</div>
      </td>
      <td>${govPillHtml(r.tier)}</td>
      <td class="num ${r.recommended_size_pct === 0 ? "text-rose" : (r.recommended_size_pct < 100 ? "text-amber" : "text-emerald")}"><strong>${r.recommended_size_pct}%</strong></td>
      <td class="num ${r.cusum_kill ? "text-rose" : (r.cusum_warn ? "text-amber" : "")}">${fmtNum(r.current_cusum, 2)}</td>
      <td>${sprtBadge(r.sprt_status)}</td>
      <td>${bocpdBadge(r.bocpd_changepoint, r.bocpd_cp_prob)}</td>
      <td class="num ${r.passed_dsr ? "text-emerald" : "text-amber"}">${fmtNum(r.dsr, 2)}</td>
      <td class="num text-rose">${fmtNum(r.dd_95_pct, 1, "%")}</td>
      <td class="num">${fmtNum(r.wfer, 2)}</td>
      <td class="num ${(r.wfm_pct_positive ?? 0) >= 65 ? "text-emerald" : ((r.wfm_pct_positive ?? 0) < 45 ? "text-rose" : "text-amber")}">${r.wfm_pct_positive !== undefined && r.wfm_pct_positive !== null ? `${fmtNum(r.wfm_pct_positive, 0, "%")} <span style="font-size:10px;color:var(--text-dim);">(${r.wfm_grade || "-"})</span>` : "-"}</td>
      <td style="white-space:nowrap;">
        ${(r.tier === "RED" || r.tier === "YELLOW") ? `<button class="btn btn-primary btn-xs" style="margin-right:4px;" onclick="jumpToAlphaRegen('${r.id}')">🧬 กู้คืน</button>` : ""}
        <button class="btn btn-outline btn-xs" onclick="openStrategyModal('${r.id}', 'firewall')">เจาะลึก →</button>
      </td>
    </tr>
  `).join("");
}

$("gov-tier-filter")?.addEventListener("change", renderGovernanceDashboard);
$("gov-sort-select")?.addEventListener("change", renderGovernanceDashboard);
$("btn-refresh-gov")?.addEventListener("click", async () => {
  await loadGovernanceSummary();
  showToast("อัปเดตตาราง Alpha Decay Governance แล้ว");
});

// ===========================================================================
// Flagship Omni All-Regime Meta-Strategy (5-in-1)
// ===========================================================================
async function loadMetaStrategyReport() {
  try {
    const rep = await apiFetch("/api/meta-strategy/report");
    STATE.metaReport = rep;
    renderMetaStrategyReport(rep);
  } catch (err) {
    if ($("meta-gate-badge")) $("meta-gate-badge").textContent = "โหลดไม่สำเร็จ";
  }
}

async function simulateMetaStrategy() {
  const btn = $("btn-meta-simulate");
  if (!btn) return;
  btn.disabled = true;
  btn.textContent = "กำลังคำนวณ 5 เครื่องยนต์ใน Python...";
  try {
    const rep = await apiFetch("/api/meta-strategy/simulate", {
      method: "POST",
      body: JSON.stringify({
        target_vol: parseFloat($("meta-target-vol").value || "11.5") / 100.0,
        regime_tilt_strength: parseFloat($("meta-tilt-strength").value || "0.7"),
        inertia_buf: parseFloat($("meta-inertia-buf").value || "10") / 100.0,
        dd_ladder_trigger: parseFloat($("meta-dd-trigger").value || "10"),
        cost_bps: parseFloat($("meta-cost-bps").value || "10"),
      }),
    });
    STATE.metaReport = rep;
    renderMetaStrategyReport(rep);
    showToast(`จำลอง Omni Meta เสร็จสิ้น: Sharpe ${fmtNum(rep.backtest?.metrics?.full?.sharpe, 2)} • MaxDD ${fmtNum(rep.backtest?.metrics?.full?.max_drawdown_pct, 2, "%")}`);
  } catch (err) {
    showToast(`จำลองไม่สำเร็จ: ${err.message}`);
  } finally {
    btn.disabled = false;
    btn.textContent = "⚡ จำลองกลยุทธ์รวมศูนย์ด้วย Python";
  }
}

function renderMetaStrategyReport(rep) {
  if (!rep || !$("meta-kpis-grid")) return;
  const bt = rep.backtest || {};
  const m = bt.metrics || {};
  const f = m.full || {};
  const oos = m.out_of_sample || {};
  const fa = m.factor_attribution || {};
  const fw = bt.firewall || {};
  const dc = bt.alpha_decay || {};
  const ev = bt.evaluation || {};
  const net = rep.netting_savings || {};
  const compass = rep.live_compass || {};

  $("meta-gate-badge").className = `badge ${ev.passed ? "badge-pass" : "badge-fail"}`;
  $("meta-gate-badge").textContent = `${ev.passed ? "✓ 5-GATE PASS" : "✕ FAIL"} (${ev.score}/5 • ${ev.grade})`;
  $("meta-netting-badge").textContent = `Trade Netting: ลด Turnover ${fmtNum(net.reduction_pct, 1, "%")}`;

  const kpis = [
    ["CAGR / Sharpe (Full)", `${fmtNum(f.cagr_pct, 2, "%")} / ${fmtNum(f.sharpe, 2)}`, `OOS (2020+): Sh ${fmtNum(oos.sharpe, 2)}`, "text-emerald"],
    ["Max Drawdown / Calmar", `${fmtNum(f.max_drawdown_pct, 2, "%")} / ${fmtNum(f.calmar, 2)}`, `เทียบ SPY: -33.72% / 0.42`, "text-cyan"],
    ["4-Factor Alpha / WFER", `${fmtSigned(fa.alpha_ann_pct, 2, "%")} / ${fmtNum(fw.wfer?.wfer, 2)}`, `Beta ${fmtNum(fa.beta_mkt, 2)} • R² ${fmtNum(fa.r_squared, 2)}`, (fa.alpha_ann_pct || 0) >= 0 ? "text-emerald" : "text-rose"],
    ["Governance / Boot DD95", `${dc.tier || "-"} (${dc.recommended_size_pct ?? 100}%)`, `Block-Boot DD95: ${fmtNum(fw.bootstrap?.dd_95_pct, 1, "%")}`, dc.tier === "RED" ? "text-rose" : (dc.tier === "YELLOW" ? "text-amber" : "text-emerald")],
  ];
  $("meta-kpis-grid").innerHTML = kpis.map(([lbl, val, sub, cls]) => `
    <div class="kpi-card">
      <div class="kpi-label">${lbl}</div>
      <div class="kpi-value ${cls}" style="font-size:20px;">${val}</div>
      <div class="kpi-sub">${sub}</div>
    </div>
  `).join("");

  // Live Compass
  const rInfo = compass.regime_info || {};
  $("meta-live-regime-pill").innerHTML = `<span class="badge ${rInfo.badge_class || "badge-grade"}">${rInfo.name_th || compass.regime_id}</span>`;
  $("meta-live-regime-desc").textContent = rInfo.desc_th || "";
  const sig = compass.signals || {};
  $("meta-live-signals").innerHTML = [
    `VIX: ${fmtNum(sig.vix, 1)}`,
    `BAA10Y: ${fmtNum(sig.baa10y, 2)}% (MA ${fmtNum(sig.baa10y_ma252, 2)}%)`,
    `DGS10: ${fmtNum(sig.dgs10, 2)}% (MA ${fmtNum(sig.dgs10_ma126, 2)}%)`,
    `HYG/IEF: ${sig.hyg_ief_above_ma ? "Healthy" : "Stress"}`,
    `SPY 6M: ${fmtSigned(sig.spy_6m_pct, 1, "%")}`,
  ].map((t) => `<span class="tag-pill">${t}</span>`).join("");

  $("meta-engine-bars").innerHTML = (compass.engine_weights || []).map((e) => `
    <div class="engine-bar-row" title="${e.role_th}">
      <span style="color:${e.color};font-weight:600;">${e.short}</span>
      <div class="weight-bar-track"><div class="weight-bar-fill" style="width:${Math.min(e.weight_pct, 100)}%;background:${e.color};"></div></div>
      <span class="num" style="text-align:right;">${fmtNum(e.weight_pct, 1, "%")}</span>
    </div>
  `).join("");

  $("meta-netting-box").innerHTML = `
    <div>
      <strong>🔀 Trade Netting Savings:</strong>
      <span style="color:var(--text-muted)">Turnover ลดจาก</span> <span class="num">${fmtNum(net.unnetted_turnover_pct, 0, "%")}</span>
      <span style="color:var(--text-muted)">→</span> <span class="num text-emerald">${fmtNum(net.netted_turnover_pct, 0, "%")}/ปี</span>
    </div>
    <span class="badge badge-pass">ประหยัด ${fmtNum(net.reduction_pct, 1, "%")} (~${fmtNum(net.fee_saved_bps_yr, 1)} bps/ปี)</span>
  `;

  // 5-Regime Scorecard Chart & Table
  const sc = rep.regime_scorecard || [];
  $("meta-regime-wins-chip").textContent = `Outperform / Risk-Adj Beat SPY: ${rep.regime_wins || 0}/${sc.length} ช่วงตลาด`;
  $("meta-regime-table").innerHTML = `
    <thead>
      <tr>
        <th>สภาวะตลาด</th>
        <th class="num">Meta %</th>
        <th class="num">SPY %</th>
        <th class="num">Meta Sh</th>
        <th class="num">Meta DD%</th>
        <th class="num">SPY DD%</th>
      </tr>
    </thead>
    <tbody>
      ${sc.map((r) => `
        <tr>
          <td><strong>${r.regime_name}</strong></td>
          <td class="num ${r.meta_cagr_pct >= 0 ? "text-emerald" : "text-rose"}">${fmtSigned(r.meta_cagr_pct, 2, "%")}</td>
          <td class="num">${fmtSigned(r.spy_cagr_pct, 2, "%")}</td>
          <td class="num text-cyan">${fmtNum(r.meta_sharpe, 2)}</td>
          <td class="num text-emerald">${fmtNum(r.meta_mdd_pct, 1, "%")}</td>
          <td class="num text-rose">${fmtNum(r.spy_mdd_pct, 1, "%")}</td>
        </tr>
      `).join("")}
    </tbody>
  `;

  if ($("view-factory")?.classList.contains("active")) {
    requestAnimationFrame(() => {
      const ch = getOrCreateChart("chart-meta-regimes");
      if (!ch || !sc.length) return;
      ch.setOption({
        backgroundColor: "transparent",
        tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11.5 } },
        legend: { top: 0, right: 8, textStyle: { color: "#94a3b8", fontSize: 11 }, data: ["Omni Meta (Ann%)", "SPY Benchmark (Ann%)"] },
        grid: { left: 46, right: 14, top: 30, bottom: 38 },
        xAxis: {
          type: "category",
          data: sc.map((r) => r.regime_name.split("(")[0].trim()),
          axisLabel: { color: "#94a3b8", fontSize: 10.5 },
        },
        yAxis: {
          type: "value",
          axisLabel: { color: "#94a3b8", formatter: (v) => `${v}%`, fontSize: 10.5 },
          splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } },
        },
        series: [
          {
            name: "Omni Meta (Ann%)",
            type: "bar",
            barMaxWidth: 26,
            itemStyle: { color: "#10b981", borderRadius: [4, 4, 0, 0] },
            data: sc.map((r) => r.meta_cagr_pct),
          },
          {
            name: "SPY Benchmark (Ann%)",
            type: "bar",
            barMaxWidth: 26,
            itemStyle: { color: "#64748b", borderRadius: [4, 4, 0, 0] },
            data: sc.map((r) => r.spy_cagr_pct),
          },
        ],
      }, true);
      ch.resize();
    });
  }
}

$("btn-meta-simulate")?.addEventListener("click", simulateMetaStrategy);

// ===========================================================================
// Ray Dalio All Weather Portfolio Live Allocation & 9-Metric Macro Watchlist
// ===========================================================================
async function loadAllWeatherReport() {
  try {
    const rep = await apiFetch("/api/all-weather/report");
    STATE.allWeatherReport = rep;
    renderAllWeatherReport(rep);
  } catch (err) {
    if ($("aw-season-badge")) $("aw-season-badge").textContent = "โหลด All Weather ไม่สำเร็จ";
  }
}

function renderAllWeatherReport(rep) {
  if (!rep || !$("aw-quadrant-grid")) return;
  const season = rep.season || {};
  const allocs = rep.allocations || [];
  const summary = rep.allocation_summary || {};
  const watch = rep.watchlist || [];
  const wCounts = rep.watchlist_counts || {};
  const btList = rep.backtest_comparison || [];

  const dynBt = btList.find((b) => b.id === "dalio_all_weather_dynamic") || {};
  $("aw-season-badge").className = `badge ${season.badge_class || "badge-grade"}`;
  $("aw-season-badge").textContent = `ฤดูปัจจุบัน: ${season.name_th?.split(":")[1]?.trim() || season.active_id || "-"}`;
  $("aw-date-badge").textContent = `ข้อมูล ณ ${rep.as_of_date || "-"}`;
  if ($("aw-dynamic-gate-badge") && dynBt.score !== undefined) {
    $("aw-dynamic-gate-badge").className = `badge ${dynBt.passed ? "badge-pass" : "badge-fail"}`;
    $("aw-dynamic-gate-badge").textContent = `Dynamic Risk Parity: ${dynBt.passed ? "✓ 5-GATE PASS" : "✕ FAIL"} (${dynBt.score}/${dynBt.max_score})`;
  }

  $("aw-quadrant-grid").innerHTML = (season.quadrants || []).map((q) => `
    <div class="aw-quad ${q.is_current ? "active" : ""}">
      <div class="aw-quad-title">${q.is_current ? "★ " : ""}${q.name_th.split(":")[1]?.trim() || q.name_th}</div>
      <div class="aw-quad-meta">Growth: ${q.growth} • Inflation: ${q.inflation}</div>
      <div class="aw-quad-winners">${q.winners_th}</div>
    </div>
  `).join("");

  $("aw-diagnosis-text").textContent = season.diagnosis_th || "";

  $("aw-bt-compare").innerHTML = btList.map((b) => `
    <div class="aw-bt-mini ${b.passed ? "passed" : ""}">
      <div class="panel-header-mini" style="margin-bottom:6px;">
        <strong style="font-size:12px;">${b.id === "dalio_all_weather_dynamic" ? "Dynamic Risk Parity" : "Classic Fixed (30/40/15)"}</strong>
        <span class="badge ${b.passed ? "badge-pass" : "badge-fail"}">${b.passed ? "PASS" : "FAIL"} (${b.score}/${b.max_score})</span>
      </div>
      <div style="font-size:11.5px; color:var(--text-muted); line-height:1.6;">
        CAGR: <strong class="num text-emerald">${fmtNum(b.cagr_pct, 2, "%")}</strong> • Sharpe: <strong class="num text-cyan">${fmtNum(b.sharpe, 2)}</strong><br/>
        OOS Sh: <strong class="num">${fmtNum(b.oos_sharpe, 2)}</strong> • MaxDD: <strong class="num text-rose">${fmtNum(b.max_drawdown_pct, 2, "%")}</strong><br/>
        Calmar: <strong class="num">${fmtNum(b.calmar, 2)}</strong> • Alpha: <strong class="num">${fmtSigned(b.alpha_ann_pct, 2, "%")}</strong> • Beta: <strong class="num">${fmtNum(b.beta_mkt, 2)}</strong>
      </div>
    </div>
  `).join("");

  $("aw-alloc-mode-note").textContent = `100% เงินสด: ${fmtNum(summary.dynamic_cash_gross_pct, 1, "%")} | 10%-Vol Gross: ${fmtNum(summary.dynamic_levered_gross_pct, 1, "%")} (SHY ${fmtSigned(summary.dynamic_financing_pct, 1, "%")})`;

  $("aw-alloc-table").innerHTML = `
    <thead>
      <tr>
        <th>สินทรัพย์</th>
        <th class="num">Classic</th>
        <th class="num text-emerald">Dynamic (100% เงินสด)</th>
        <th class="num text-cyan">Dynamic (10% Vol)</th>
        <th class="num">Vol 60d</th>
        <th>Trend &gt; SMA150</th>
      </tr>
    </thead>
    <tbody>
      ${allocs.map((a) => `
        <tr>
          <td title="${a.season_role_th}">
            <strong style="color:${a.color};">${a.ticker}</strong>
            <div style="font-size:10.5px; color:var(--text-dim);">${a.name_th}</div>
          </td>
          <td class="num">${fmtNum(a.classic_pct, 1, "%")}</td>
          <td class="num text-emerald"><strong>${fmtNum(a.dynamic_cash_pct, 1, "%")}</strong></td>
          <td class="num text-cyan">${fmtSigned(a.dynamic_levered_pct, 1, "%")}</td>
          <td class="num">${fmtNum(a.vol_60d_pct, 1, "%")}</td>
          <td>${a.ticker === "SHY" ? `<span class="badge badge-branch">Cash / Financing</span>` : (a.above_sma150 ? `<span class="badge badge-pass">↑ ขาขึ้น</span>` : `<span class="badge badge-fail">↓ ต่ำกว่า SMA</span>`)}</td>
        </tr>
      `).join("")}
    </tbody>
  `;

  $("aw-watchlist-counts").innerHTML = `
    <span class="badge badge-fail">แจ้งเตือน (Alert): ${wCounts.ALERT ?? 0}</span>
    <span class="badge badge-grade">เฝ้าระวัง (Watch): ${wCounts.WATCH ?? 0}</span>
    <span class="badge badge-pass">ปกติ (OK): ${wCounts.OK ?? 0}</span>
  `;

  $("aw-watchlist-grid").innerHTML = watch.map((w) => {
    const st = String(w.status || "OK").toUpperCase();
    const cls = st === "ALERT" ? "aw-status-alert" : (st === "WATCH" ? "aw-status-watch" : "aw-status-ok");
    const badgeCls = st === "ALERT" ? "badge-fail" : (st === "WATCH" ? "badge-grade" : "badge-pass");
    const valCls = st === "ALERT" ? "text-rose" : (st === "WATCH" ? "text-amber" : "text-emerald");
    return `
      <div class="aw-watch-card ${cls}">
        <div class="aw-watch-top">
          <div>
            <strong style="font-size:12.5px;">${w.name_en}</strong>
            <div style="font-size:11px; color:var(--text-dim);">${w.name_th}</div>
          </div>
          <span class="badge ${badgeCls}">${w.status_label_th}</span>
        </div>
        <div class="aw-watch-val-row">
          <span class="aw-watch-val ${valCls}">${w.value_display}</span>
          <span style="font-size:11px; color:var(--text-muted);">${w.delta_6m_display}</span>
        </div>
        <div style="font-size:11px; color:var(--cyan);">${w.threshold_th}</div>
        <div style="font-size:11.5px; color:var(--text-muted); line-height:1.45;">${w.action_th}</div>
      </div>
    `;
  }).join("");

  if ($("view-factory")?.classList.contains("active")) {
    requestAnimationFrame(() => {
      const ch = getOrCreateChart("chart-all-weather-alloc");
      if (!ch || !allocs.length) return;
      ch.setOption({
        backgroundColor: "transparent",
        tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11.5 } },
        legend: { top: 0, right: 6, textStyle: { color: "#94a3b8", fontSize: 11 }, data: ["Dynamic (100% Cash)", "Dynamic (10% Vol)", "Classic (30/40/15)"] },
        grid: { left: 42, right: 14, top: 30, bottom: 26 },
        xAxis: { type: "category", data: allocs.map((a) => a.ticker), axisLabel: { color: "#cbd5e1", fontSize: 11 } },
        yAxis: {
          type: "value",
          axisLabel: { color: "#94a3b8", formatter: (v) => `${v}%`, fontSize: 10.5 },
          splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } },
        },
        series: [
          {
            name: "Dynamic (100% Cash)",
            type: "bar",
            barMaxWidth: 20,
            itemStyle: { color: "#10b981", borderRadius: [4, 4, 0, 0] },
            data: allocs.map((a) => a.dynamic_cash_pct),
          },
          {
            name: "Dynamic (10% Vol)",
            type: "bar",
            barMaxWidth: 20,
            itemStyle: { color: "#38bdf8", borderRadius: [4, 4, 0, 0] },
            data: allocs.map((a) => a.dynamic_levered_pct),
          },
          {
            name: "Classic (30/40/15)",
            type: "bar",
            barMaxWidth: 20,
            itemStyle: { color: "#f59e0b", borderRadius: [4, 4, 0, 0] },
            data: allocs.map((a) => a.classic_pct),
          },
        ],
      }, true);
      ch.resize();
    });
  }
}

$("btn-jump-all-weather")?.addEventListener("click", async () => {
  const factoryBtn = document.querySelector('.nav-tab[data-view="factory"]');
  if (factoryBtn) factoryBtn.click();
  if (!STATE.allWeatherReport) {
    await loadAllWeatherReport();
  } else {
    renderAllWeatherReport(STATE.allWeatherReport);
  }
  resizeVisibleCharts();
  setTimeout(() => {
    $("all-weather-panel")?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, 120);
});

// ===========================================================================
// 6-Tier Risk x Drawdown Classification & High-Return Rescued Strategies View
// ===========================================================================
function _sortTierStrategies(list, sortKey) {
  const arr = [...list];
  if (sortKey === "sharpe") arr.sort((a, b) => (b.full.sharpe || -99) - (a.full.sharpe || -99));
  else if (sortKey === "oos") arr.sort((a, b) => (b.out_of_sample?.sharpe || -99) - (a.out_of_sample?.sharpe || -99));
  else if (sortKey === "dd") arr.sort((a, b) => (b.full.max_drawdown_pct || -100) - (a.full.max_drawdown_pct || -100));
  else if (sortKey === "calmar") arr.sort((a, b) => (b.full.calmar || -99) - (a.full.calmar || -99));
  else arr.sort((a, b) => (b.full.cagr_pct || -99) - (a.full.cagr_pct || -99));
  return arr;
}

function _buildTierStrategyCardHtml(s) {
  const rp = s.risk_profile || {};
  const statusBadge = s.passed
    ? `<span class="badge badge-pass">✓ PASS (${s.score}/5)</span>`
    : `<span class="badge badge-fail">✕ FAIL (${s.score}/5)</span>`;
  const failReason = !s.passed && s.evaluation?.failure_reasons_th?.length
    ? `<div style="font-size:11px;color:var(--rose);">${s.evaluation.failure_reasons_th[0]}</div>`
    : "";
  const sleeveTip = rp.suggested_sleeve_pct && rp.suggested_sleeve_pct < 100
    ? `<div class="tier-sleeve-tip">💡 <strong>แนะนำจัดขนาดพอร์ต ≤ ${rp.suggested_sleeve_pct}%</strong> (ใช้เป็นพอร์ตเสริม Satellite เพื่อคุม MaxDD ระดับพอร์ตรวมให้อยู่ราว -20%)</div>`
    : "";

  return `
    <article class="stock-card" style="border-top: 3px solid ${rp.tier_color || "#38bdf8"};">
      <div class="stock-card-head">
        <div>
          <div class="badge-group" style="margin-bottom: 6px;">
            ${statusBadge}
            ${riskTierBadgeHtml(rp)}
            ${rescueBadgeHtml(rp)}
            ${aiBadgeHtml(s.id)}
            ${lsBadgeHtml(s.is_bidirectional)}
          </div>
          <h3 class="card-title-en">${s.name_en}</h3>
          <p class="card-title-th">${s.name_th}</p>
        </div>
      </div>

      <div class="mini-metrics" style="grid-template-columns: repeat(3, minmax(0, 1fr));">
        <div><div class="mini-metric-label">CAGR</div><div class="mini-metric-val ${s.full.cagr_pct >= 6 ? "text-emerald" : ""}">${fmtNum(s.full.cagr_pct, 2, "%")}</div></div>
        <div><div class="mini-metric-label">Ann Vol</div><div class="mini-metric-val text-amber">${fmtNum(s.full.ann_vol_pct, 2, "%")}</div></div>
        <div><div class="mini-metric-label">Max DD</div><div class="mini-metric-val ${s.full.max_drawdown_pct >= -20 ? "text-emerald" : "text-rose"}">${fmtNum(s.full.max_drawdown_pct, 2, "%")}</div></div>
        <div><div class="mini-metric-label">Sharpe</div><div class="mini-metric-val text-cyan">${fmtNum(s.full.sharpe, 2)}</div></div>
        <div><div class="mini-metric-label">OOS Sh</div><div class="mini-metric-val">${fmtNum(s.out_of_sample?.sharpe, 2)}</div></div>
        <div><div class="mini-metric-label">Calmar</div><div class="mini-metric-val">${fmtNum(s.full.calmar, 2)}</div></div>
      </div>

      ${failReason}
      ${sleeveTip}
      <p class="card-intuition" style="margin-top:4px;">${s.intuition_th}</p>

      <div class="card-footer">
        <span class="badge badge-branch">${s.branch_name_th.split("(")[0].trim()}</span>
        <button type="button" class="btn btn-outline btn-sm" onclick="openStrategyModal('${s.id}')">เจาะลึก &amp; จำลอง →</button>
      </div>
    </article>
  `;
}

function renderRiskTiersView() {
  const ov = STATE.overview;
  if (!ov || !$("tiers-matrix-grid")) return;
  const tiers = ov.risk_tiers || [];
  const strategies = ov.strategies || [];
  const summary = ov.summary || {};
  const thresholds = ov.risk_tier_thresholds || { vol_low_max: 8.5, vol_med_max: 11.5, dd_low_max: 20.0, strict_dd_limit: 25.0 };

  if ($("tiers-badge-pass")) $("tiers-badge-pass").textContent = `✓ PASS 5 ข้อ: ${summary.passed_count ?? 0}`;
  if ($("tiers-badge-rescued")) $("tiers-badge-rescued").textContent = `💎 กำไรดีที่ถูกปัดตก: ${summary.high_return_dd_reject_count ?? 0}`;
  if ($("tiers-badge-nearmiss")) $("tiers-badge-nearmiss").textContent = `✨ เฉียดเกณฑ์ (4/5): ${summary.near_miss_count ?? 0}`;
  if ($("tiers-badge-total")) $("tiers-badge-total").textContent = `ทั้งหมด: ${summary.total_tested ?? strategies.length}`;

  // 6-Card Matrix
  $("tiers-matrix-grid").innerHTML = tiers.map((t) => {
    const isAct = STATE.selectedRiskTier === t.id;
    return `
      <button type="button" class="tier-matrix-card ${isAct ? "active" : ""}" data-tier-id="${t.id}" style="--tier-color:${t.color}">
        <div class="tier-matrix-top">
          <span class="tier-matrix-title">${t.icon} ${t.name_en}</span>
          <span class="badge badge-grade">${t.count} ตัว</span>
        </div>
        <div style="font-size:12px;font-weight:600;color:${t.color};">${t.name_th}</div>
        <div class="tier-matrix-rule">${t.rule}</div>
        <div class="tier-matrix-stats">
          <div><div style="color:var(--text-dim)">ผ่าน/กู้คืน</div><strong>${t.passed_count} / <span class="text-amber">${t.rescued_count}</span></strong></div>
          <div><div style="color:var(--text-dim)">CAGR เฉลี่ย</div><strong class="text-emerald">${fmtNum(t.avg_cagr_pct, 1, "%")}</strong></div>
          <div><div style="color:var(--text-dim)">Vol เฉลี่ย</div><strong class="text-amber">${fmtNum(t.avg_vol_pct, 1, "%")}</strong></div>
          <div><div style="color:var(--text-dim)">MaxDD เฉลี่ย</div><strong class="text-rose">${fmtNum(t.avg_max_dd_pct, 1, "%")}</strong></div>
        </div>
        <div class="tier-matrix-fit">${t.investor_fit_th}</div>
        <div style="font-size:11px;color:var(--text-dim);">นำกลุ่ม: <strong style="color:var(--text)">${t.top_strategy}</strong> (${fmtNum(t.top_cagr_pct, 1, "%")})</div>
      </button>
    `;
  }).join("");

  $("tiers-matrix-grid").querySelectorAll(".tier-matrix-card").forEach((el) => {
    el.addEventListener("click", () => {
      const tid = el.dataset.tierId;
      STATE.selectedRiskTier = STATE.selectedRiskTier === tid ? null : tid;
      renderRiskTiersView();
    });
  });

  // Mode Pills state
  document.querySelectorAll("#tiers-mode-pills [data-tier-mode]").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.tierMode === STATE.tiersFilterMode);
  });

  // Filter & Render Groups / Filtered Cards
  let pool = [...strategies];
  if (STATE.tiersFilterMode === "rescued") pool = pool.filter((s) => s.risk_profile?.is_rescued);
  else if (STATE.tiersFilterMode === "passed") pool = pool.filter((s) => s.passed);
  if (STATE.selectedRiskTier) pool = pool.filter((s) => s.risk_profile?.tier_id === STATE.selectedRiskTier);

  const selectedMeta = tiers.find((t) => t.id === STATE.selectedRiskTier);
  const modeDesc = STATE.tiersFilterMode === "rescued"
    ? "กำไรดีที่ถูกปัดตก + เฉียดเกณฑ์"
    : (STATE.tiersFilterMode === "passed" ? "ผ่านเกณฑ์ 5 ข้อ" : "ทุกกลยุทธ์");
  if ($("tiers-active-label")) {
    $("tiers-active-label").textContent = selectedMeta
      ? `${selectedMeta.icon} ${selectedMeta.name_en} (${modeDesc}: ${pool.length} ตัว)`
      : `${modeDesc}: ${pool.length} ตัว`;
  }

  const container = $("tiers-cards-container");
  if (!STATE.selectedRiskTier && STATE.tiersFilterMode === "all") {
    container.innerHTML = tiers.map((t) => {
      const tItems = _sortTierStrategies(
        pool.filter((s) => s.risk_profile?.tier_id === t.id),
        STATE.tiersSortBy,
      );
      if (!tItems.length) return "";
      return `
        <section class="tier-group-section">
          <div class="tier-group-header" style="--tier-color:${t.color}">
            <div>
              <strong style="font-size:15px;">${t.icon} ${t.name_en} — ${t.name_th}</strong>
              <span class="badge badge-grade" style="margin-left:8px;">${tItems.length} กลยุทธ์</span>
              <span class="tier-matrix-rule" style="margin-left:8px;">(${t.rule})</span>
              <div style="font-size:12px;color:var(--text-muted);margin-top:2px;">${t.investor_fit_th}</div>
            </div>
            <div style="font-size:12px;color:var(--text-dim);">
              เฉลี่ย CAGR <strong class="text-emerald">${fmtNum(t.avg_cagr_pct, 1, "%")}</strong> • MaxDD <strong class="text-rose">${fmtNum(t.avg_max_dd_pct, 1, "%")}</strong>
            </div>
          </div>
          <div class="tier-cards-grid">${tItems.map(_buildTierStrategyCardHtml).join("")}</div>
        </section>
      `;
    }).join("");
  } else {
    const sorted = _sortTierStrategies(pool, STATE.tiersSortBy);
    container.innerHTML = sorted.length
      ? `<div class="tier-cards-grid">${sorted.map(_buildTierStrategyCardHtml).join("")}</div>`
      : `<div class="panel-card"><p class="panel-sub">ไม่พบกลยุทธ์ในเงื่อนไขที่เลือก</p></div>`;
  }

  // ECharts 6-Zone Quadrant Scatter (Volatility vs |MaxDD|)
  if ($("view-tiers")?.classList.contains("active")) {
    requestAnimationFrame(() => {
      const ch = getOrCreateChart("chart-risk-dd-matrix");
      if (!ch) return;
      const pts = strategies.map((s) => {
        const rp = s.risk_profile || {};
        const cagr = Number(s.full?.cagr_pct || 0);
        const ddAbs = Math.abs(Number(s.full?.max_drawdown_pct || 0));
        const vol = Number(s.full?.ann_vol_pct || 0);
        return {
          name: s.name_en,
          sid: s.id,
          value: [Number(ddAbs.toFixed(2)), Number(vol.toFixed(2)), Number(cagr.toFixed(2))],
          itemStyle: {
            color: s.passed ? "#10b981" : (rp.is_rescued ? "#f59e0b" : "#64748b"),
            borderColor: rp.tier_color || "#e2e8f0",
            borderWidth: rp.is_rescued || s.passed ? 2 : 1,
          },
          symbolSize: Math.max(11, Math.min(30, 10 + Math.max(cagr, 0) * 1.15)),
          metaInfo: {
            tier: `${rp.tier_icon || ""} ${rp.tier_name_en || ""}`,
            sharpe: s.full?.sharpe,
            oos: s.out_of_sample?.sharpe,
            status: s.passed ? "PASS 5/5" : (rp.rescue_label_th || `FAIL (${s.score}/5)`),
          },
        };
      });

      ch.setOption({
        backgroundColor: "transparent",
        tooltip: {
          trigger: "item",
          backgroundColor: "#0f172a",
          borderColor: "#334155",
          textStyle: { color: "#e2e8f0", fontSize: 12 },
          formatter: (p) => {
            const d = p.data;
            const m = d.metaInfo || {};
            return `<strong>${d.name}</strong><br/>กลุ่ม: ${m.tier}<br/>สถานะ: ${m.status}<br/>CAGR: ${d.value[2]}% • Vol: ${d.value[1]}% • MaxDD: -${d.value[0]}%<br/>Sharpe: ${m.sharpe} • OOS: ${m.oos}`;
          },
        },
        grid: { left: 54, right: 24, top: 28, bottom: 42 },
        xAxis: {
          name: "|Max Drawdown| (%)",
          nameLocation: "middle",
          nameGap: 26,
          min: 0,
          max: Math.max(42, Math.ceil(Math.max(...pts.map((p) => p.value[0]), 40) + 4)),
          axisLabel: { color: "#94a3b8", formatter: (v) => `-${v}%` },
          splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } },
        },
        yAxis: {
          name: "Ann Volatility (%)",
          min: 0,
          max: Math.max(18, Math.ceil(Math.max(...pts.map((p) => p.value[1]), 16) + 3)),
          axisLabel: { color: "#94a3b8", formatter: (v) => `${v}%` },
          splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } },
        },
        series: [
          {
            type: "scatter",
            data: pts,
            markLine: {
              silent: true,
              symbol: "none",
              label: { color: "#94a3b8", fontSize: 10.5 },
              data: [
                { xAxis: thresholds.dd_low_max || 20, lineStyle: { color: "#38bdf8", type: "dashed" }, label: { formatter: "DD -20%" } },
                { xAxis: thresholds.strict_dd_limit || 25, lineStyle: { color: "#f43f5e", type: "dashed" }, label: { formatter: "Gate -25%" } },
                { yAxis: thresholds.vol_low_max || 8.5, lineStyle: { color: "#94a3b8", type: "dotted" }, label: { formatter: "Vol 8.5%" } },
                { yAxis: thresholds.vol_med_max || 11.5, lineStyle: { color: "#f59e0b", type: "dotted" }, label: { formatter: "Vol 11.5%" } },
              ],
            },
          },
        ],
      }, true);
      ch.off("click");
      ch.on("click", (params) => {
        if (params?.data?.sid) openStrategyModal(params.data.sid);
      });
      ch.resize();
    });
  }
}

document.querySelectorAll("#tiers-mode-pills [data-tier-mode]").forEach((btn) => {
  btn.addEventListener("click", () => {
    STATE.tiersFilterMode = btn.dataset.tierMode;
    renderRiskTiersView();
  });
});

$("tiers-sort-select")?.addEventListener("change", (e) => {
  STATE.tiersSortBy = e.target.value || "cagr";
  renderRiskTiersView();
});

$("btn-clear-tier-filter")?.addEventListener("click", () => {
  STATE.selectedRiskTier = null;
  STATE.tiersFilterMode = "all";
  renderRiskTiersView();
});

$("btn-tiers-show-rescued")?.addEventListener("click", () => {
  STATE.selectedRiskTier = null;
  STATE.tiersFilterMode = "rescued";
  renderRiskTiersView();
});

$("btn-tiers-show-all")?.addEventListener("click", () => {
  STATE.selectedRiskTier = null;
  STATE.tiersFilterMode = "all";
  renderRiskTiersView();
});

$("btn-jump-risk-tiers")?.addEventListener("click", () => {
  STATE.selectedRiskTier = null;
  STATE.tiersFilterMode = "rescued";
  const tiersTab = document.querySelector('.nav-tab[data-view="tiers"]');
  if (tiersTab) tiersTab.click();
  window.scrollTo({ top: 0, behavior: "smooth" });
});

// ===========================================================================
// Antigravity Uncorrelated 5-Engine Exness Nexus Panel
// ===========================================================================
async function loadExnessNexusReport() {
  try {
    const rep = await apiFetch("/api/exness-nexus/report");
    STATE.exnessNexusReport = rep;
    renderExnessNexusReport(rep);
  } catch (err) {
    if ($("nexus-gate-badge")) $("nexus-gate-badge").textContent = "โหลด Nexus ไม่สำเร็จ";
  }
}

function renderExnessNexusReport(rep) {
  if (!rep || !$("nexus-kpis-grid")) return;
  const cc = rep.cost_comparison || {};
  const m10 = cc.strict_gate_10bps || {};
  const m4 = cc.exness_raw_4bps || {};
  const corr = rep.correlation || {};
  const net = rep.netting || {};
  const engines = rep.engines || [];
  const positions = rep.live_positions || [];

  $("nexus-gate-badge").className = `badge ${m10.passed ? "badge-pass" : "badge-fail"}`;
  $("nexus-gate-badge").textContent = `${m10.passed ? "✓ PASS 5/5 (10 bps)" : "✕ FAIL"} (${m10.score}/${m10.max_score} • ${m10.grade})`;
  $("nexus-corr-badge").textContent = `Mean |ρ|: ${fmtNum(corr.mean_abs_corr, 3)} • IDM: ${fmtNum(corr.idm, 2)}x`;
  $("nexus-netting-badge").textContent = `Trade Netting: ลด Turnover ${fmtNum(net.reduction_pct, 1, "%")}`;
  if ($("nexus-date-chip")) $("nexus-date-chip").textContent = `อัปเดต ณ ${rep.as_of_date || "-"}`;

  const kpis = [
    ["Exness Raw (4 bps/side)", `${fmtNum(m4.cagr_pct, 2, "%")} • Sh ${fmtNum(m4.sharpe, 2)}`, `OOS (2020+): Sh ${fmtNum(m4.oos_sharpe, 2)} • Calmar ${fmtNum(m4.calmar, 2)}`, "text-emerald"],
    ["Strict AlphaVault Gate (10 bps)", `${fmtNum(m10.cagr_pct, 2, "%")} • Sh ${fmtNum(m10.sharpe, 2)}`, `OOS (2020+): Sh ${fmtNum(m10.oos_sharpe, 2)} • Alpha ${fmtSigned(m10.alpha_ann_pct, 2, "%")}`, "text-cyan"],
    ["Max Drawdown / Equity Beta", `${fmtNum(m4.max_drawdown_pct, 2, "%")} (4bps) / ${fmtNum(m10.max_drawdown_pct, 2, "%")}`, `Beta ${fmtNum(m10.beta_mkt, 2)} vs SPY • Vol ${fmtNum(m10.ann_vol_pct, 2, "%")}`, "text-amber"],
    ["Orthogonal Diversification (IDM)", `${fmtNum(corr.idm, 2)}x • |ρ| = ${fmtNum(corr.mean_abs_corr, 3)}`, `Max |ρ| ${fmtNum(corr.max_abs_corr, 3)} • 5 อิสระข้าม 9 สินทรัพย์`, "text-indigo"],
  ];
  $("nexus-kpis-grid").innerHTML = kpis.map(([lbl, val, sub, cls]) => `
    <div class="kpi-card">
      <div class="kpi-label">${lbl}</div>
      <div class="kpi-value ${cls}" style="font-size:19px;">${val}</div>
      <div class="kpi-sub">${sub}</div>
    </div>
  `).join("");

  $("nexus-engines-table").innerHTML = `
    <thead>
      <tr>
        <th>เครื่องยนต์</th>
        <th class="num">HRP%</th>
        <th class="num">CAGR%</th>
        <th class="num">Sh (10/4 bps)</th>
        <th class="num">OOS</th>
        <th class="num">MaxDD%</th>
      </tr>
    </thead>
    <tbody>
      ${engines.map((e) => `
        <tr>
          <td>
            <strong style="color:${e.color};">${e.short}</strong>
            <div style="font-size:10.5px;color:var(--text-dim);">${e.assets.join(", ")}</div>
          </td>
          <td class="num"><strong>${fmtNum(e.hrp_weight_pct, 1, "%")}</strong></td>
          <td class="num text-emerald">${fmtNum(e.cagr_10bps_pct, 2, "%")}</td>
          <td class="num text-cyan">${fmtNum(e.sharpe_10bps, 2)} / ${fmtNum(e.sharpe_4bps, 2)}</td>
          <td class="num">${fmtNum(e.oos_sharpe_10bps, 2)}</td>
          <td class="num text-rose">${fmtNum(e.max_dd_10bps_pct, 1, "%")}</td>
        </tr>
      `).join("")}
    </tbody>
  `;

  $("nexus-positions-table").innerHTML = `
    <thead>
      <tr>
        <th>คู่ Exness</th>
        <th>ทิศทางสุทธิ</th>
        <th class="num">ขนาด / $10k</th>
        <th>แรงส่งจากเครื่องยนต์</th>
        <th class="num">Vol 60d</th>
      </tr>
    </thead>
    <tbody>
      ${positions.map((p) => {
        const badgeCls = p.side === "BUY" ? "badge-pass" : (p.side === "SELL" ? "badge-fail" : "badge-branch");
        const sideLabel = p.side === "FLAT" ? "FLAT (0%)" : `${p.side} ${fmtSigned(p.net_weight_pct, 1, "%")}`;
        const contribsHtml = (p.contributors || []).length
          ? p.contributors.map((c) => `<span class="nexus-contrib-chip">${c.short}: ${fmtSigned(c.weight_pct, 1, "%")}</span>`).join("")
          : `<span style="font-size:11px;color:var(--text-dim);">รอสัญญาณชัดเจน</span>`;
        return `
          <tr>
            <td>
              <strong>${p.symbol}</strong>
              <div style="font-size:10.5px;color:var(--text-dim);">${p.asset_class_th} • $${Number(p.price_last).toLocaleString()}</div>
            </td>
            <td><span class="badge ${badgeCls}">${sideLabel}</span></td>
            <td class="num">$${Number(p.notional_per_10k_usd || 0).toLocaleString()}</td>
            <td>${contribsHtml}</td>
            <td class="num">${fmtNum(p.vol_60d_pct, 1, "%")}</td>
          </tr>
        `;
      }).join("")}
    </tbody>
  `;

  $("nexus-netting-box").innerHTML = `
    <div>
      <strong>🔀 Trade Netting Across 5 Engines:</strong>
      <span style="color:var(--text-muted)">Turnover ลดจาก</span> <span class="num">${fmtNum(net.unnetted_turnover_pct, 0, "%")}</span>
      <span style="color:var(--text-muted)">→</span> <span class="num text-emerald">${fmtNum(net.netted_turnover_pct, 0, "%")}/ปี</span>
    </div>
    <span class="badge badge-pass">ลดต้นทุนเทรด ${fmtNum(net.reduction_pct, 1, "%")} (ประหยัด ~${fmtNum(net.fee_saved_4bps_yr, 1)} bps/ปี @4bps)</span>
  `;

  if ($("view-factory")?.classList.contains("active")) {
    requestAnimationFrame(() => {
      const ch = getOrCreateChart("chart-nexus-corr");
      if (!ch || !corr.labels?.length || !corr.matrix?.length) return;
      const heatData = [];
      for (let r = 0; r < corr.labels.length; r++) {
        for (let c = 0; c < corr.labels.length; c++) {
          heatData.push([c, r, corr.matrix[r][c]]);
        }
      }
      ch.setOption({
        backgroundColor: "transparent",
        tooltip: {
          position: "top",
          backgroundColor: "#0f172a",
          borderColor: "#334155",
          textStyle: { color: "#e2e8f0", fontSize: 11.5 },
          formatter: (p) => `${corr.labels[p.value[1]]} ↔ ${corr.labels[p.value[0]]}<br/>Correlation ρ: <strong>${Number(p.value[2]).toFixed(3)}</strong>`,
        },
        grid: { left: 108, right: 16, top: 14, bottom: 42 },
        xAxis: { type: "category", data: corr.labels, axisLabel: { color: "#cbd5e1", fontSize: 10, rotate: 16 } },
        yAxis: { type: "category", data: corr.labels, axisLabel: { color: "#cbd5e1", fontSize: 10 } },
        visualMap: {
          min: -0.4,
          max: 1.0,
          show: false,
          inRange: { color: ["#38bdf8", "#0f172a", "#f59e0b", "#ef4444"] },
        },
        series: [
          {
            type: "heatmap",
            data: heatData,
            label: {
              show: true,
              color: "#e2e8f0",
              fontSize: 10.5,
              formatter: (p) => Number(p.value[2]).toFixed(2),
            },
            itemStyle: { borderColor: "#0b1220", borderWidth: 2 },
          },
        ],
      }, true);
      ch.resize();
    });
  }
}

$("btn-jump-exness-nexus")?.addEventListener("click", async () => {
  const factoryBtn = document.querySelector('.nav-tab[data-view="factory"]');
  if (factoryBtn) factoryBtn.click();
  if (!STATE.exnessNexusReport) {
    await loadExnessNexusReport();
  } else {
    renderExnessNexusReport(STATE.exnessNexusReport);
  }
  resizeVisibleCharts();
  setTimeout(() => {
    $("exness-nexus-panel")?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, 120);
});

// ===========================================================================
// Live Auto-Sync Status Pill & Background Data-Version Polling
// ===========================================================================
function formatCountdownTh(sec) {
  if (sec === null || sec === undefined || Number.isNaN(Number(sec))) return "-";
  const s = Math.max(0, Math.floor(Number(sec)));
  if (s < 60) return `${s} วินาที`;
  const m = Math.floor(s / 60);
  if (m < 60) return `${m} นาที`;
  const h = Math.floor(m / 60);
  const remM = m % 60;
  return remM > 0 ? `${h} ชม. ${remM} น.` : `${h} ชั่วโมง`;
}

function renderAutoSyncPill(st) {
  if (!st) return;
  STATE.autoSyncStatus = st;
  const pill = $("auto-sync-pill");
  const txt = $("auto-sync-pill-text");
  const nextEl = $("sync-next-run-text");
  if (pill && txt) {
    pill.classList.remove("syncing", "paused");
    if (st.is_syncing) {
      pill.classList.add("syncing");
      txt.textContent = st.stage_th || "กำลังอัปเดตข้อมูล...";
    } else if (!st.enabled) {
      pill.classList.add("paused");
      txt.textContent = "Auto-Sync OFF";
    } else if (st.cloud_mode) {
      const rem = st.next_sync_in_sec;
      txt.textContent = `Cloud 4ชม. • อีก ${formatCountdownTh(rem)}`;
    } else {
      const rem = st.next_sync_in_sec;
      txt.textContent = rem === 0 ? "Auto-Sync: รอบอัปเดตถึงกำหนด" : `Auto-Sync ON • อีก ${formatCountdownTh(rem)}`;
    }
    pill.title = st.cloud_mode
      ? `Cloud Auto-Sync ทุก 4 ชม. (จ–อา รวม BTC 24/7) • อัปเดตล่าสุด ${st.last_backtest_at || "-"} • ${st.feeds_online_count || 0}/${st.feeds_total_count || 10} Data Feeds`
      : `${st.feeds_online_count || 0}/${st.feeds_total_count || 10} Data Feeds ONLINE • v${st.data_version || 1} • คลิกเพื่อไปหน้า Data Hub`;
  }
  if (nextEl) {
    if (st.is_syncing) {
      nextEl.textContent = `สถานะตอนนี้: ${st.stage_th} (v${st.data_version || 1})`;
    } else if (!st.enabled) {
      nextEl.textContent = "ปิด Auto-Sync อัตโนมัติอยู่ (สามารถกดเปิดและบันทึกด้านล่างได้ทันที)";
    } else if (st.cloud_mode) {
      nextEl.textContent = `Cloud Auto-Sync (${st.cloud_schedule_th || "ทุก 4 ชม. จ–อา"}) • รอบถัดไปอีก ${formatCountdownTh(st.next_sync_in_sec)} • ผลเทสล่าสุด ${st.latest_market_date || "-"}`;
    } else {
      nextEl.textContent = `รอบอัปเดตถัดไป: อีก ${formatCountdownTh(st.next_sync_in_sec)} • Data v${st.data_version || 1} • Auto-Backtest ${st.auto_rerun_backtests ? "เปิด" : "ปิด"}`;
    }
  }
}

async function pollAutoSyncStatus() {
  try {
    const st = await apiFetch("/api/auto-sync/status");
    renderAutoSyncPill(st);
    const newVer = Number(st.data_version || 1);
    if (STATE.dataVersion === null) {
      STATE.dataVersion = newVer;
      return;
    }
    if (newVer > STATE.dataVersion) {
      STATE.dataVersion = newVer;
      await loadOverview();
      await Promise.all([
        loadSourcesOverview(),
        loadGovernanceSummary(),
        loadRobustnessLeaderboard(),
        loadMetaStrategyReport(),
        loadAllWeatherReport(),
        loadExnessNexusReport(),
        loadClenowAdaptiveReport(),
        loadGlobalRotationReport(),
        loadKellyCompounderReport(),
        loadVelocitySurgeReport(),
      loadExternalGauntlet(),
        loadQuantVIReport(),
        loadRebalanceTracker(),
        refreshBrokerPlannerAfterSync(),
        refreshExnessPlannerAfterSync(),
        loadMyPortfolioPrices(),
        loadCatalogPapers(),
      ]);
      if (STATE.lastPortfolio && STATE.overview?.strategies?.length) {
        buildMultiStrategyPortfolio();
      }
      showToast(`🔄 ข้อมูลตลาด 10 แหล่ง, USD/THB, กลยุทธ์, Rebalance Tracker และ DCA Planner อัปเดตอัตโนมัติแล้ว (v${newVer})`);
    }
  } catch (_) {}
}

$("auto-sync-pill")?.addEventListener("click", () => {
  const srcTab = document.querySelector('.nav-tab[data-view="sources"]');
  if (srcTab) srcTab.click();
});

// ===========================================================================
// Boot
// ===========================================================================
async function loadOverview() {
  STATE.overview = await apiFetch("/api/overview");
  renderOverview();
}

// ===========================================================================
// Clenow 2.0 Adaptive 11-GICS-Sector Panel Controller
// ===========================================================================
function _clwStatusBadgeHtml(status) {
  const s = String(status || "ACTIVE").toUpperCase();
  if (s === "ACTIVE") return `<span class="badge badge-pass">ACTIVE</span>`;
  if (s === "PROBATION") return `<span class="badge badge-rescue">PROBATION</span>`;
  if (s === "DEMOTED") return `<span class="badge badge-fail">DEMOTED</span>`;
  if (s === "DELISTED") return `<span class="badge badge-fail">DELISTED</span>`;
  return `<span class="badge badge-branch">${s}</span>`;
}

function _clwEventBadgeHtml(ev) {
  const e = String(ev || "").toUpperCase();
  if (e === "DELISTED") return `<span class="badge badge-fail">DELISTED</span>`;
  if (e === "DEMOTED") return `<span class="badge badge-fail">DEMOTED</span>`;
  if (e === "IPO_PROMOTED") return `<span class="badge badge-pass">IPO_PROMOTED</span>`;
  if (e === "RECOVERED") return `<span class="badge badge-nearmiss">RECOVERED</span>`;
  return `<span class="badge badge-branch">${e}</span>`;
}

async function loadClenowAdaptiveReport() {
  if (!STATE.clenowAdaptiveReport && $("clenow-regime-banner")) {
    $("clenow-regime-banner").innerHTML = `<span style="font-size:12px;color:var(--text-muted);">⏳ กำลังคำนวณพอร์ต 11 อุตสาหกรรม (73 หุ้น) &amp; Bankruptcy Stress Test...</span>`;
  }
  try {
    const rep = await apiFetch("/api/clenow-adaptive/report");
    STATE.clenowAdaptiveReport = rep;
    renderClenowAdaptiveReport(rep);
  } catch (err) {
    if ($("clenow-gate-badge")) $("clenow-gate-badge").textContent = "โหลด Clenow 2.0 ไม่สำเร็จ";
    if ($("clenow-regime-banner")) {
      $("clenow-regime-banner").innerHTML = `
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
          <span class="text-rose" style="font-size:12px;">โหลด Clenow 2.0 ไม่สำเร็จ: ${err.message}</span>
          <button type="button" class="btn btn-outline btn-xs" onclick="loadClenowAdaptiveReport()">↻ ลองโหลดอีกครั้ง</button>
        </div>
      `;
    }
  }
}

function _renderClenowSectorsTable(rep) {
  const tbl = $("clenow-sectors-table");
  if (!tbl || !rep) return;
  const secFilter = STATE.clenowSectorFilter || "all";
  const orderRank = { DELISTED: 0, DEMOTED: 1, PROBATION: 2, ACTIVE: 3, UNLISTED: 4 };
  const rows = (rep.stock_snapshots || [])
    .filter((r) => secFilter === "all" || r.sector_id === secFilter)
    .slice()
    .sort((a, b) => {
      const ra = orderRank[a.status] ?? 9;
      const rb = orderRank[b.status] ?? 9;
      if (ra !== rb) return ra - rb;
      return Number(b.clenow_score || -999) - Number(a.clenow_score || -999);
    });

  tbl.innerHTML = `
    <thead>
      <tr>
        <th>หุ้น / กลุ่ม</th>
        <th>สถานะ</th>
        <th class="num">ราคา</th>
        <th class="num">2Y DD</th>
        <th class="num">vs SMA200</th>
        <th class="num">Score</th>
      </tr>
    </thead>
    <tbody>
      ${rows.map((r) => `
        <tr>
          <td>
            <strong style="color:${r.sector_color || "#38bdf8"};">${r.ticker}</strong>
            <span style="font-size:10.5px;color:var(--text-dim);margin-left:4px;">${r.sector_name_th}</span>
            ${r.note_th ? `<div style="font-size:10.5px;color:var(--text-muted);">${r.note_th}</div>` : ""}
          </td>
          <td>${_clwStatusBadgeHtml(r.status)}</td>
          <td class="num">${r.price !== null ? `$${fmtNum(r.price, 2)}` : "-"}</td>
          <td class="num ${r.dd_2y_pct <= -45 ? "text-rose" : "text-muted"}">${fmtNum(r.dd_2y_pct, 1, "%")}</td>
          <td class="num ${r.vs_sma200_pct >= 0 ? "text-emerald" : "text-rose"}">${fmtSigned(r.vs_sma200_pct, 1, "%")}</td>
          <td class="num">${r.clenow_score !== null ? fmtNum(r.clenow_score, 2) : "-"}</td>
        </tr>
      `).join("")}
    </tbody>
  `;
}

function _renderClenowLedgerTable(rep) {
  const tbl = $("clenow-ledger-table");
  if (!tbl || !rep) return;
  const f = STATE.clenowEventFilter || "all";
  const events = (rep.events || []).filter((e) => {
    if (f === "all") return true;
    if (f === "DEMOTED") return e.event === "DEMOTED" || e.event === "DELISTED";
    return e.event === f;
  });

  tbl.innerHTML = `
    <thead>
      <tr>
        <th>วันที่เกิดเหตุ</th>
        <th>หุ้นต้นทาง</th>
        <th>อุตสาหกรรม</th>
        <th>เหตุการณ์</th>
        <th>สาเหตุเชิงปริมาณ (Causal)</th>
        <th>การแทนที่ / จัดการพอร์ต</th>
      </tr>
    </thead>
    <tbody>
      ${events.slice(0, 80).map((e) => `
        <tr>
          <td class="num" style="white-space:nowrap;">${e.date}</td>
          <td><strong>${e.ticker}</strong></td>
          <td style="font-size:11.5px;color:var(--text-muted);">${e.sector_name_th || e.sector_id}</td>
          <td>${_clwEventBadgeHtml(e.event)}</td>
          <td style="font-size:11.5px;color:var(--text-muted);">${e.reason_th}</td>
          <td>
            ${["DEMOTED", "DELISTED"].includes(e.event)
              ? `<span class="badge badge-pass">→ แทนที่ด้วย ${e.replacement}</span>`
              : `<span class="badge badge-branch">✓ ${e.replacement}</span>`}
          </td>
        </tr>
      `).join("")}
    </tbody>
  `;
}

function renderClenowAdaptiveReport(rep) {
  if (!rep || !$("clenow-kpis-grid")) return;
  const cmp = rep.comparison || {};
  const v2 = cmp.adaptive_11sector || {};
  const cls = cmp.classic_22stock || {};
  const sc = rep.status_counts || {};
  const st = rep.stress_test || {};
  const reg = rep.regime || {};

  if ($("clenow-gate-badge")) {
    $("clenow-gate-badge").className = `badge ${v2.passed ? "badge-pass" : "badge-fail"}`;
    $("clenow-gate-badge").textContent = `${v2.passed ? "✓ PASS" : "✕ FAIL"} ${v2.score}/${v2.max_score} • Grade ${v2.grade} (${fmtNum(rep.cost_bps, 0)} bps)`;
  }
  if ($("clenow-status-badge")) {
    $("clenow-status-badge").textContent = `ACTIVE: ${sc.ACTIVE || 0} • PROBATION: ${sc.PROBATION || 0} • DEMOTED: ${(sc.DEMOTED || 0) + (sc.DELISTED || 0)} / ${rep.universe_size || 73}`;
  }
  if ($("clenow-date-chip")) {
    $("clenow-date-chip").textContent = `ณ ${rep.as_of_date || "-"} • ${rep.sector_count || 11} GICS Sectors`;
  }

  const ddDiff = Number(v2.max_drawdown_pct || 0) - Number(cls.max_drawdown_pct || 0);
  const kpis = [
    ["Clenow 2.0 (11 Sectors • 73 หุ้น)", `${fmtNum(v2.cagr_pct, 2, "%")} CAGR • Sh ${fmtNum(v2.sharpe, 2)}`, `OOS (2020+): CAGR ${fmtNum(v2.oos_cagr_pct, 2, "%")} • Sh ${fmtNum(v2.oos_sharpe, 2)} • Calmar ${fmtNum(v2.calmar, 2)}`, "text-cyan"],
    ["Max Drawdown (เทียบแบบเดิม 6 กลุ่ม)", `${fmtNum(v2.max_drawdown_pct, 2, "%")} (เดิม ${fmtNum(cls.max_drawdown_pct, 2, "%")})`, `ลด DD ลึกสุดลง ${fmtNum(Math.abs(ddDiff), 2, "%")} • Alpha ${fmtSigned(v2.alpha_ann_pct, 2, "%")}`, "text-emerald"],
    ["ความครอบคลุมทั้ง 11 อุตสาหกรรม", `${rep.universe_size || 73} หุ้น / 11 GICS`, `Active ${sc.ACTIVE || 0} • Probation ${sc.PROBATION || 0} • ปลดตกชั้น/ล้มละลาย ${(sc.DEMOTED || 0) + (sc.DELISTED || 0)}`, "text-indigo"],
    ["Bankruptcy Guard Stress Test", st?.protected ? `ลด DD ${fmtSigned(st.dd_saved_pct, 2, "%")}` : "พร้อมตรวจสอบ", st?.protected ? `Protected MaxDD ${fmtNum(st.protected.max_drawdown_pct, 2, "%")} vs Unprotected ${fmtNum(st.unprotected.max_drawdown_pct, 2, "%")}` : "-", "text-amber"],
  ];
  $("clenow-kpis-grid").innerHTML = kpis.map(([lbl, val, sub, clsTxt]) => `
    <div class="kpi-card">
      <div class="kpi-label">${lbl}</div>
      <div class="kpi-value ${clsTxt}" style="font-size:18px;">${val}</div>
      <div class="kpi-sub">${sub}</div>
    </div>
  `).join("");

  // Sector pills
  const pillsEl = $("clenow-sector-pills");
  if (pillsEl) {
    const secs = rep.sectors_summary || [];
    const curF = STATE.clenowSectorFilter || "all";
    pillsEl.innerHTML = [
      `<button type="button" class="clw-sec-pill ${curF === "all" ? "active" : ""}" data-clw-sec="all" style="--sec-color:#38bdf8;">ทั้งหมด (${rep.universe_size || 73})</button>`,
      ...secs.map((s) => `
        <button type="button" class="clw-sec-pill ${curF === s.id ? "active" : ""}" data-clw-sec="${s.id}" style="--sec-color:${s.color};">
          ${s.name_th} (${s.active_count}/${s.total_stocks})
        </button>
      `),
    ].join("");
    pillsEl.querySelectorAll("[data-clw-sec]").forEach((btn) => {
      btn.addEventListener("click", () => {
        STATE.clenowSectorFilter = btn.dataset.clwSec;
        pillsEl.querySelectorAll("[data-clw-sec]").forEach((b) => b.classList.toggle("active", b === btn));
        _renderClenowSectorsTable(STATE.clenowAdaptiveReport);
      });
    });
  }

  _renderClenowSectorsTable(rep);
  _renderClenowLedgerTable(rep);

  // Regime banner + Current Holdings + Ready Leaders
  if ($("clenow-regime-banner")) {
    const holdsTxt = (rep.current_holdings || []).map((h) => `<strong>${h.ticker}</strong> ${fmtNum(h.weight_pct, 1, "%")}`).join(" • ");
    $("clenow-regime-banner").innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:4px;">
        <span class="badge ${reg.spy_bull ? "badge-pass" : "badge-rescue"}">${reg.mode_th || "-"}</span>
        <span style="font-size:11px;color:var(--text-dim);">SPY $${fmtNum(reg.spy_price, 2)} vs SMA200 $${fmtNum(reg.spy_sma200, 2)} (${fmtSigned(reg.spy_dist_pct, 1, "%")})</span>
      </div>
      <div style="font-size:11.5px;color:var(--text-muted);">พอร์ตจริง ณ ล่าสุด: ${holdsTxt || "-"}</div>
    `;
  }

  if ($("clenow-live-table")) {
    const leaders = rep.ready_leaders || [];
    const topN = leaders.length || rep.params?.top_k || 8;
    const maxSec = rep.params?.max_per_sector || 2;
    if ($("clenow-live-heading")) {
      $("clenow-live-heading").textContent = `📡 สถานะพอร์ตปัจจุบัน & หุ้นดาวรุ่งอันดับต้น (Top-${topN} Max ${maxSec}/Sector)`;
    }
    $("clenow-live-table").innerHTML = `
      <thead>
        <tr>
          <th>#</th>
          <th>หุ้นดาวรุ่ง (Active Top-${topN})</th>
          <th>อุตสาหกรรม</th>
          <th class="num">Slope×R²</th>
          <th class="num">Bull Target%</th>
          <th class="num">ถือจริง%</th>
        </tr>
      </thead>
      <tbody>
        ${leaders.map((l) => `
          <tr>
            <td class="num">${l.rank}</td>
            <td><strong style="color:${l.sector_color};">${l.ticker}</strong></td>
            <td style="font-size:11.5px;color:var(--text-muted);">${l.sector_name_th}</td>
            <td class="num text-emerald">${fmtNum(l.clenow_score, 2)}</td>
            <td class="num">${fmtNum(l.bull_target_weight_pct, 1, "%")}</td>
            <td class="num ${l.actual_weight_pct > 0 ? "text-cyan" : "text-dim"}">${fmtNum(l.actual_weight_pct, 1, "%")}</td>
          </tr>
        `).join("")}
      </tbody>
    `;
  }

  if ($("clenow-stress-box") && st?.protected && st?.unprotected) {
    const tList = (st.targets || []).map((t) => `${t.ticker} (${t.year})`).join(", ");
    $("clenow-stress-box").innerHTML = `
      <div class="clenow-stress-col safe">
        <div style="font-weight:700;color:#10b981;margin-bottom:4px;">🛡️ เปิด Daily Circuit + Auto-Replace</div>
        <div>CAGR: <strong>${fmtNum(st.protected.cagr_pct, 2, "%")}</strong> • Sharpe: <strong>${fmtNum(st.protected.sharpe, 2)}</strong></div>
        <div>MaxDD: <strong class="text-emerald">${fmtNum(st.protected.max_drawdown_pct, 2, "%")}</strong> • Gate: <strong>${st.protected.passed ? "✓ PASS" : "✕ FAIL"}</strong></div>
        <div style="font-size:10.5px;color:var(--text-dim);margin-top:4px;">หุ้นทดสอบล้มละลาย: ${tList || "-"}</div>
      </div>
      <div class="clenow-stress-col danger">
        <div style="font-weight:700;color:#f43f5e;margin-bottom:4px;">⚠️ ปิดเบรกเกอร์ระหว่างเดือน</div>
        <div>CAGR: <strong>${fmtNum(st.unprotected.cagr_pct, 2, "%")}</strong> • Sharpe: <strong>${fmtNum(st.unprotected.sharpe, 2)}</strong></div>
        <div>MaxDD: <strong class="text-rose">${fmtNum(st.unprotected.max_drawdown_pct, 2, "%")}</strong> • Gate: <strong>${st.unprotected.passed ? "✓ PASS" : "✕ FAIL"}</strong></div>
        <div style="font-size:10.5px;color:#fbbf24;margin-top:4px;">ประหยัดขาดทุน MaxDD ได้ +${fmtNum(st.dd_saved_pct, 2, "%")} &amp; CAGR +${fmtNum(st.cagr_saved_pct, 2, "%")}</div>
      </div>
    `;
  } else if ($("clenow-stress-box")) {
    $("clenow-stress-box").innerHTML = `<div style="font-size:12px;color:var(--text-dim);">ข้ามการทดสอบ Stress Test ในรอบจำลองเร็ว</div>`;
  }

  // ECharts 11-Sector Stacked Health Chart
  if ($("view-factory")?.classList.contains("active")) {
    requestAnimationFrame(() => {
      const ch = getOrCreateChart("chart-clenow-sectors");
      if (!ch || !(rep.sectors_summary || []).length) return;
      const secs = rep.sectors_summary;
      ch.setOption({
        backgroundColor: "transparent",
        tooltip: {
          trigger: "axis",
          axisPointer: { type: "shadow" },
          backgroundColor: "#0f172a",
          borderColor: "#334155",
          textStyle: { color: "#e2e8f0", fontSize: 11.5 },
        },
        legend: {
          top: 0,
          textStyle: { color: "#cbd5e1", fontSize: 11 },
        },
        grid: { left: 32, right: 12, top: 32, bottom: 52 },
        xAxis: {
          type: "category",
          data: secs.map((s) => `${s.etf}`),
          axisLabel: { color: "#cbd5e1", fontSize: 10.5 },
        },
        yAxis: {
          type: "value",
          minInterval: 1,
          axisLabel: { color: "#94a3b8" },
          splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } },
        },
        series: [
          { name: "Active", type: "bar", stack: "s", itemStyle: { color: "#10b981" }, data: secs.map((s) => s.active_count) },
          { name: "Probation", type: "bar", stack: "s", itemStyle: { color: "#f59e0b" }, data: secs.map((s) => s.probation_count) },
          { name: "Demoted/Delisted", type: "bar", stack: "s", itemStyle: { color: "#f43f5e" }, data: secs.map((s) => (s.demoted_count || 0) + (s.delisted_count || 0)) },
        ],
      }, true);
      ch.resize();
    });
  }
}

document.querySelectorAll("#clenow-ledger-filters [data-clw-ev]").forEach((btn) => {
  btn.addEventListener("click", () => {
    STATE.clenowEventFilter = btn.dataset.clwEv;
    document.querySelectorAll("#clenow-ledger-filters [data-clw-ev]").forEach((b) => {
      b.className = b === btn ? "btn btn-primary btn-xs" : "btn btn-ghost btn-xs";
    });
    _renderClenowLedgerTable(STATE.clenowAdaptiveReport);
  });
});

$("btn-clw-simulate")?.addEventListener("click", async () => {
  const btn = $("btn-clw-simulate");
  const orig = btn.textContent;
  btn.disabled = true;
  btn.textContent = "⏳ กำลังคำนวณ 73 หุ้น / 11 อุตสาหกรรม...";
  try {
    const rep = await apiFetch("/api/clenow-adaptive/simulate", {
      method: "POST",
      body: JSON.stringify({
        top_k: Number($("clw-top-k")?.value || 8),
        max_per_sector: Number($("clw-max-sec")?.value || 2),
        target_vol: Number($("clw-target-vol")?.value || 14),
        demote_dd_hard: Number($("clw-demote-dd")?.value || -60),
        circuit_stop: Number($("clw-circuit-stop")?.value || -18),
        cost_bps: Number($("clw-cost-bps")?.value || 10),
        include_stress: true,
      }),
    });
    STATE.clenowAdaptiveReport = rep;
    renderClenowAdaptiveReport(rep);
    if (STATE.rebalanceTracker?.tracks?.clenow_11sec) {
      Object.assign(STATE.rebalanceTracker.tracks.clenow_11sec, {
        cagr_pct: rep.comparison?.adaptive_11sector?.cagr_pct,
        sharpe: rep.comparison?.adaptive_11sector?.sharpe,
        max_drawdown_pct: rep.comparison?.adaptive_11sector?.max_drawdown_pct,
        passed: Boolean(rep.comparison?.adaptive_11sector?.passed),
        monthly_tracker: rep.monthly_tracker || {},
        protection_events: rep.protection_events || [],
        protection_summary: rep.protection_summary || {},
      });
      if (STATE.trackerTrackId === "clenow_11sec") renderRebalanceTracker();
    }
    showToast("จำลอง Clenow 2.0 ข้าม 11 อุตสาหกรรมด้วย Python สำเร็จ");
  } catch (err) {
    showToast(`จำลอง Clenow 2.0 ไม่สำเร็จ: ${err.message}`);
  } finally {
    btn.disabled = false;
    btn.textContent = orig;
  }
});

$("btn-modal-jump-clenow")?.addEventListener("click", async () => {
  $("strategy-modal")?.classList.add("hidden");
  const factoryBtn = document.querySelector('.nav-tab[data-view="factory"]');
  if (factoryBtn) factoryBtn.click();
  if (!STATE.clenowAdaptiveReport) {
    await loadClenowAdaptiveReport();
  } else {
    renderClenowAdaptiveReport(STATE.clenowAdaptiveReport);
  }
  resizeVisibleCharts();
  setTimeout(() => {
    $("clenow-adaptive-panel")?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, 140);
});

async function _loadFactoryReportsQueued() {
  if (!STATE.governance) loadGovernanceSummary();
  if (!STATE.alphaRegen) loadAlphaRegenOverview();
  if (!STATE.cadenceSnap) loadAlphaRegenCadence();
  if (STATE._factoryQueueRunning) return;

  const jobs = [];
  if (!STATE.metaReport) jobs.push(() => loadMetaStrategyReport());
  if (!STATE.allWeatherReport) jobs.push(() => loadAllWeatherReport());
  if (!STATE.exnessNexusReport) jobs.push(() => loadExnessNexusReport());
  if (!STATE.clenowAdaptiveReport) jobs.push(() => loadClenowAdaptiveReport());
  if (!STATE.globalRotationReport) jobs.push(() => loadGlobalRotationReport());
  if (!STATE.kellyCompounderReport) jobs.push(() => loadKellyCompounderReport());
  if (!STATE.velocitySurgeReport) jobs.push(() => loadVelocitySurgeReport());
  if (!STATE.quantVIReport) jobs.push(() => loadQuantVIReport());
  if (!STATE.rebalanceTracker) jobs.push(() => loadRebalanceTracker());
  if (!STATE.brokerPlan) jobs.push(() => loadBrokerPlanner());
  if (!STATE.exnessPlan) jobs.push(() => loadExnessPlanner());
  if (!STATE.mt5BotsReport) jobs.push(() => loadMT5BotsReport());
  if (!STATE.lastPortfolio && STATE.overview?.strategies?.length) jobs.push(() => buildMultiStrategyPortfolio());
  if (!jobs.length) return;

  STATE._factoryQueueRunning = true;
  const maxConc = STATE.autoSyncStatus?.cloud_mode ? 6 : 2;
  let cursor = 0;

  const worker = async () => {
    while (cursor < jobs.length) {
      while (STATE._interactiveBusy) {
        await new Promise((r) => setTimeout(r, 250));
      }
      const idx = cursor++;
      if (idx >= jobs.length) break;
      try {
        await jobs[idx]();
      } catch (_) {}
    }
  };

  try {
    await Promise.all(Array.from({ length: Math.min(maxConc, jobs.length) }, () => worker()));
  } finally {
    STATE._factoryQueueRunning = false;
  }
}

(async function init() {
  try {
    await loadOverview();
    await Promise.all([
      loadSavedPapers(),
      loadCatalogPapers(),
      loadExternalGauntlet(),
      loadQuantpediaScreener(),
      loadQuantAcademy(),
      loadSourcesOverview(),
      loadGovernanceSummary(),
      loadAlphaRegenOverview(),
      loadRobustnessLeaderboard(),
      pollAutoSyncStatus(),
    ]);
    initMyPortfolio();
    setInterval(() => {
      if (!document.hidden) pollAutoSyncStatus();
    }, 20000);
    document.addEventListener("visibilitychange", () => {
      if (!document.hidden) {
        pollAutoSyncStatus();
        if (STATE.myPortfolioSyncKey && Date.now() - Number(STATE.mpSyncLastPullMs || 0) > 12000) {
          _mpCloudPull({ mode: "auto", silent: true });
        }
      }
    });
    window.addEventListener("focus", () => {
      if (STATE.myPortfolioSyncKey && Date.now() - Number(STATE.mpSyncLastPullMs || 0) > 12000) {
        _mpCloudPull({ mode: "auto", silent: true });
      }
    });
    searchPapers("time series momentum");
  } catch (err) {
    showToast(`ไม่สามารถโหลดข้อมูลเริ่มต้นได้: ${err.message}`);
  }
})();

// ===========================================================================
// Global Multi-Asset & BTC Max-Sharpe Rotation Panel Controller
// ===========================================================================
async function loadGlobalRotationReport() {
  if (!STATE.globalRotationReport && $("global-live-banner")) {
    $("global-live-banner").innerHTML = `<span style="font-size:12px;color:var(--text-muted);">⏳ กำลังคำนวณ Global Multi-Asset + BTC Rotation...</span>`;
  }
  try {
    const rep = await apiFetch("/api/global-rotation/report");
    STATE.globalRotationReport = rep;
    renderGlobalRotationReport(rep);
  } catch (err) {
    if ($("global-gate-badge")) $("global-gate-badge").textContent = "โหลด Global Rotation ไม่สำเร็จ";
    if ($("global-live-banner")) {
      $("global-live-banner").innerHTML = `
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
          <span class="text-rose" style="font-size:12px;">โหลด Global Rotation ไม่สำเร็จ: ${err.message}</span>
          <button type="button" class="btn btn-outline btn-xs" onclick="loadGlobalRotationReport()">↻ ลองโหลดอีกครั้ง</button>
        </div>
      `;
    }
  }
}

function renderGlobalRotationReport(rep) {
  if (!rep || !$("global-kpis-grid")) return;
  const cmp = rep.comparison || {};
  const wb = cmp.with_btc || {};
  const nb = cmp.without_btc || {};
  const benches = rep.benchmarks || [];
  const attrib = rep.attribution || [];
  const board = rep.scoreboard || [];
  const hist = rep.rotation_history || [];

  if ($("global-gate-badge")) {
    $("global-gate-badge").className = `badge ${wb.passed ? "badge-pass" : "badge-fail"}`;
    $("global-gate-badge").textContent = `${wb.passed ? "✓ PASS" : "✕ FAIL"} ${wb.score}/${wb.max_score} • Grade ${wb.grade} (${fmtNum(rep.cost_bps, 0)} bps)`;
  }
  if ($("global-calmar-badge")) {
    $("global-calmar-badge").textContent = `Sharpe ${fmtNum(wb.sharpe, 2)} • OOS ${fmtNum(wb.oos_sharpe, 2)} • Calmar ${fmtNum(wb.calmar, 2)}`;
  }
  if ($("global-date-chip")) {
    $("global-date-chip").textContent = `ณ ${rep.as_of_date || "-"} • 13 Assets / 6 Pillars`;
  }

  const kpis = [
    ["ผลตอบแทนปรับความเสี่ยง (Full 2012+)", `${fmtNum(wb.cagr_pct, 2, "%")} CAGR • Sh ${fmtNum(wb.sharpe, 2)}`, `Vol ${fmtNum(wb.ann_vol_pct, 2, "%")} • Alpha ${fmtSigned(wb.alpha_ann_pct, 2, "%")} • Beta ${fmtNum(wb.beta_mkt, 2)}`, "text-emerald"],
    ["ผลงาน Out-of-Sample (2020–ปัจจุบัน)", `OOS Sh ${fmtNum(wb.oos_sharpe, 2)} • CAGR ${fmtNum(wb.oos_cagr_pct, 2, "%")}`, `วิกฤตปี 2022: ${fmtSigned(wb.ret_2022_pct, 1, "%")} (เทียบ S&P 500 -18.2%)`, "text-cyan"],
    ["Max Drawdown & Calmar Ratio", `${fmtNum(wb.max_drawdown_pct, 2, "%")} DD • Calmar ${fmtNum(wb.calmar, 2)}`, `เทียบพอร์ต 60/40 และถือ QQQ/SPY ดัชนีเดียว`, "text-indigo"],
    ["BTC Convexity Boost (มี vs ไม่มี BTC)", `${fmtSigned(cmp.btc_sharpe_boost, 2)} Sharpe • ${fmtSigned(cmp.btc_cagr_boost_pct, 2, "%")} CAGR`, `No-BTC: Sh ${fmtNum(nb.sharpe, 2)} (${fmtNum(nb.cagr_pct, 2, "%")}) • Crash Guard: ${(rep.btc_guard_hits || []).length} ครั้ง`, "text-amber"],
  ];
  $("global-kpis-grid").innerHTML = kpis.map(([lbl, val, sub, clsTxt]) => `
    <div class="kpi-card">
      <div class="kpi-label">${lbl}</div>
      <div class="kpi-value ${clsTxt}" style="font-size:18px;">${val}</div>
      <div class="kpi-sub">${sub}</div>
    </div>
  `).join("");

  // Live banner + Scoreboard
  if ($("global-live-banner")) {
    const holdsHtml = (rep.current_holdings || []).map((h) => `<strong>${h.ticker}</strong> ${fmtNum(h.weight_pct, 1, "%")}`).join(" • ");
    $("global-live-banner").innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:4px;">
        <span class="badge ${wb.passed ? "badge-pass" : "badge-rescue"}">สัดส่วนพอร์ตล่าสุด ณ ${rep.as_of_date || "-"}</span>
        <span style="font-size:11px;color:var(--text-dim);">Turnover ${fmtNum(wb.ann_turnover_pct, 0, "%")}/ปี • Cost ${fmtNum(rep.cost_bps, 0)} bps</span>
      </div>
      <div style="font-size:12px;color:var(--text-muted);">${holdsHtml || "100% SHY"}</div>
    `;
  }

  if ($("global-scoreboard-table")) {
    const stBadge = (st) => {
      if (st === "HELD") return `<span class="badge badge-pass">HELD</span>`;
      if (st === "ELIGIBLE") return `<span class="badge badge-nearmiss">ELIGIBLE</span>`;
      if (st === "SAFE_CASH") return `<span class="badge badge-branch">CASH/SAFE</span>`;
      return `<span class="badge badge-fail">DEFENSE</span>`;
    };
    $("global-scoreboard-table").innerHTML = `
      <thead>
        <tr>
          <th>สินทรัพย์ / เสาหลัก</th>
          <th>สถานะ</th>
          <th class="num">6M%</th>
          <th class="num">vs SMA200</th>
          <th class="num">Score</th>
          <th class="num">ถือ%</th>
        </tr>
      </thead>
      <tbody>
        ${board.map((r) => `
          <tr>
            <td>
              <strong style="color:${r.pillar_color};">${r.ticker}</strong>
              <div style="font-size:10.5px;color:var(--text-dim);">${r.label_th}</div>
            </td>
            <td>${stBadge(r.status)}</td>
            <td class="num ${r.ret_6m_pct >= 0 ? "text-emerald" : "text-rose"}">${fmtSigned(r.ret_6m_pct, 1, "%")}</td>
            <td class="num ${r.vs_sma200_pct >= 0 ? "text-emerald" : "text-rose"}">${fmtSigned(r.vs_sma200_pct, 1, "%")}</td>
            <td class="num">${r.clenow_score !== null ? fmtNum(r.clenow_score, 2) : "-"}</td>
            <td class="num ${r.weight_pct > 0 ? "text-cyan" : "text-dim"}"><strong>${fmtNum(r.weight_pct, 1, "%")}</strong></td>
          </tr>
        `).join("")}
      </tbody>
    `;
  }

  if ($("global-attrib-table")) {
    $("global-attrib-table").innerHTML = `
      <thead>
        <tr>
          <th>สินทรัพย์</th>
          <th class="num">กำไรสะสม (Gross)</th>
          <th class="num">น้ำหนักเฉลี่ย</th>
          <th class="num">วันถือครอง</th>
        </tr>
      </thead>
      <tbody>
        ${attrib.map((a) => `
          <tr>
            <td><strong style="color:${a.color};">${a.ticker}</strong> <span style="font-size:10.5px;color:var(--text-dim);">${a.label_th}</span></td>
            <td class="num ${a.gross_pnl_pct >= 0 ? "text-emerald" : "text-rose"}">${fmtSigned(a.gross_pnl_pct, 1, "%")}</td>
            <td class="num">${fmtNum(a.avg_weight_pct, 1, "%")}</td>
            <td class="num">${fmtNum(a.active_days_pct, 1, "%")}</td>
          </tr>
        `).join("")}
      </tbody>
    `;
  }

  if ($("global-rot-history-table")) {
    $("global-rot-history-table").innerHTML = `
      <thead>
        <tr>
          <th>สิ้นเดือน</th>
          <th class="num">Offensive เข้าเกณฑ์</th>
          <th>BTC Overlay</th>
          <th>สัดส่วนที่ถือ (Portfolio Mix)</th>
        </tr>
      </thead>
      <tbody>
        ${hist.map((h) => `
          <tr>
            <td class="num" style="white-space:nowrap;">${h.date}</td>
            <td class="num">${h.offensive_count} ดัชนี</td>
            <td>${h.btc_active ? `<span class="badge badge-pass">ON</span>` : `<span class="badge badge-branch">OFF</span>`}</td>
            <td>${(h.allocations || []).map((al) => `<span class="nexus-contrib-chip">${al.ticker}: ${fmtNum(al.weight_pct, 1, "%")}</span>`).join("")}</td>
          </tr>
        `).join("")}
      </tbody>
    `;
  }

  if ($("view-factory")?.classList.contains("active")) {
    requestAnimationFrame(() => {
      const ch = getOrCreateChart("chart-global-bench");
      if (!ch || !benches.length) return;
      ch.setOption({
        backgroundColor: "transparent",
        tooltip: {
          trigger: "axis",
          axisPointer: { type: "shadow" },
          backgroundColor: "#0f172a",
          borderColor: "#334155",
          textStyle: { color: "#e2e8f0", fontSize: 11.5 },
        },
        legend: { top: 0, textStyle: { color: "#cbd5e1", fontSize: 11 } },
        grid: { left: 36, right: 14, top: 32, bottom: 56 },
        xAxis: {
          type: "category",
          data: benches.map((b) => (b.id === "global_btc_rot" ? "Global+BTC" : (b.id === "global_no_btc" ? "No-BTC" : b.id.replace("_", "/")))),
          axisLabel: { color: "#cbd5e1", fontSize: 10.5, rotate: 22 },
        },
        yAxis: {
          type: "value",
          axisLabel: { color: "#94a3b8" },
          splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } },
        },
        series: [
          { name: "Sharpe", type: "bar", itemStyle: { color: "#10b981" }, data: benches.map((b) => Number(b.sharpe || 0)) },
          { name: "Calmar", type: "bar", itemStyle: { color: "#38bdf8" }, data: benches.map((b) => Number(b.calmar || 0)) },
        ],
      }, true);
      ch.resize();
    });
  }
}

$("btn-glb-simulate")?.addEventListener("click", async () => {
  const btn = $("btn-glb-simulate");
  const orig = btn.textContent;
  btn.disabled = true;
  btn.textContent = "⏳ กำลังจำลอง Global Multi-Asset...";
  try {
    const rep = await apiFetch("/api/global-rotation/simulate", {
      method: "POST",
      body: JSON.stringify({
        top_k: Number($("glb-top-k")?.value || 4),
        max_equities: Number($("glb-max-eq")?.value || 2),
        slope_window: Number($("glb-slope-win")?.value || 90),
        target_vol: Number($("glb-target-vol")?.value || 13),
        btc_cap: Number($("glb-btc-cap")?.value || 15),
        include_btc: Boolean($("glb-include-btc")?.checked ?? true),
        cost_bps: Number($("glb-cost-bps")?.value || 10),
      }),
    });
    STATE.globalRotationReport = rep;
    renderGlobalRotationReport(rep);
    if (STATE.rebalanceTracker?.tracks?.global_btc) {
      const wb = rep.comparison?.with_btc || {};
      Object.assign(STATE.rebalanceTracker.tracks.global_btc, {
        cagr_pct: wb.cagr_pct,
        sharpe: wb.sharpe,
        max_drawdown_pct: wb.max_drawdown_pct,
        passed: Boolean(wb.passed),
        monthly_tracker: rep.monthly_tracker || {},
        protection_events: rep.protection_events || [],
        protection_summary: rep.protection_summary || {},
      });
      if (STATE.trackerTrackId === "global_btc") renderRebalanceTracker();
    }
    showToast("จำลอง Global Multi-Asset + BTC ด้วย Python สำเร็จ");
  } catch (err) {
    showToast(`จำลอง Global Rotation ไม่สำเร็จ: ${err.message}`);
  } finally {
    btn.disabled = false;
    btn.textContent = orig;
  }
});

$("btn-modal-jump-global")?.addEventListener("click", async () => {
  $("strategy-modal")?.classList.add("hidden");
  const factoryBtn = document.querySelector('.nav-tab[data-view="factory"]');
  if (factoryBtn) factoryBtn.click();
  if (!STATE.globalRotationReport) {
    await loadGlobalRotationReport();
  } else {
    renderGlobalRotationReport(STATE.globalRotationReport);
  }
  resizeVisibleCharts();
  setTimeout(() => {
    $("global-rotation-panel")?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, 140);
});

// ===========================================================================
// Apex Fractional-Kelly Hyper-Compounder Panel Controller
// ===========================================================================
async function loadKellyCompounderReport() {
  if (!STATE.kellyCompounderReport && $("kelly-live-banner")) {
    $("kelly-live-banner").innerHTML = `<span style="font-size:12px;color:var(--text-muted);">⏳ กำลังคำนวณ Kelly Hyper-Compounder &amp; Block-Bootstrap Ruin Audit...</span>`;
  }
  try {
    const rep = await apiFetch("/api/kelly-compounder/report");
    STATE.kellyCompounderReport = rep;
    renderKellyCompounderReport(rep);
  } catch (err) {
    if ($("kelly-hyper-badge")) $("kelly-hyper-badge").textContent = "โหลด Kelly Compounder ไม่สำเร็จ";
    if ($("kelly-live-banner")) {
      $("kelly-live-banner").innerHTML = `
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
          <span class="text-rose" style="font-size:12px;">โหลดไม่สำเร็จ: ${err.message}</span>
          <button type="button" class="btn btn-outline btn-xs" onclick="loadKellyCompounderReport()">↻ ลองโหลดอีกครั้ง</button>
        </div>
      `;
    }
  }
}

function applyKellyPreset(presetId) {
  const rep = STATE.kellyCompounderReport;
  const p = (rep?.presets || []).find((x) => x.id === presetId)?.params;
  if (!p) return;
  if ($("kel-max-gross")) $("kel-max-gross").value = p.max_gross;
  if ($("kel-target-vol")) $("kel-target-vol").value = Math.round(Number(p.target_vol || 0.34) * 100);
  if ($("kel-btc-max")) $("kel-btc-max").value = Math.round(Number(p.btc_max || 0.55) * 100);
  if ($("kel-btc-stop")) $("kel-btc-stop").value = Math.round(Number(p.btc_stop || -0.22) * 100);
  if ($("kel-top-k")) $("kel-top-k").value = p.top_k_stocks || 5;
  if ($("kel-dd1")) $("kel-dd1").value = Math.round(Number(p.dd_brake_1 || -0.16) * 100);
  $("btn-kel-simulate")?.click();
}

function renderKellyCompounderReport(rep) {
  if (!rep || !$("kelly-kpis-grid")) return;
  const act = rep.active || {};
  const sp = rep.safepass || {};
  const diag = rep.diagnostics || {};
  const presets = rep.presets || [];
  const sleeves = rep.sleeve_attribution || [];
  const yearly = rep.yearly || [];
  const wc = rep.wealth_chart || {};

  if ($("kelly-safepass-badge")) {
    $("kelly-safepass-badge").textContent = `Safe-Pass 1.5x: CAGR ${fmtNum(sp.cagr_pct, 1, "%")} • Sh ${fmtNum(sp.sharpe, 2)} (${sp.passed ? "✓ PASS 5/5" : "FAIL"})`;
  }
  if ($("kelly-hyper-badge")) {
    $("kelly-hyper-badge").textContent = `Active (${fmtNum(rep.params?.max_gross, 1, "x")} Cap): ${fmtNum(act.cagr_pct, 2, "%")} CAGR • Sh ${fmtNum(act.sharpe, 2)} • P(Ruin -70%)=${fmtNum(act.prob_dd_70_ruin_pct, 1, "%")}`;
  }
  if ($("kelly-date-chip")) {
    $("kelly-date-chip").textContent = `ณ ${rep.as_of_date || "-"} • Cost ${fmtNum(rep.cost_bps, 0)} bps + SHY Borrowing`;
  }

  const kpis = [
    ["Hyper Growth CAGR ($10k โตเป็น)", `${fmtNum(act.cagr_pct, 2, "%")} (${fmtNum(act.cum_mult, 1, "×")})`, `$10,000 → $${Number(act.wealth_10k_usd || 0).toLocaleString()} • Sharpe ${fmtNum(act.sharpe, 2)}`, "text-rose"],
    ["Safe-Pass 1.5x (ผ่านเกณฑ์ 5/5 อันดับ 1)", `${fmtNum(sp.cagr_pct, 2, "%")} (${fmtNum(sp.cum_mult, 1, "×")})`, `Sharpe ${fmtNum(sp.sharpe, 2)} • OOS ${fmtNum(sp.oos_sharpe, 2)} • MaxDD ${fmtNum(sp.max_drawdown_pct, 2, "%")} • Calmar ${fmtNum(sp.calmar, 2)}`, "text-emerald"],
    ["Anti-Ruin Survival Audit (1,000 Paths)", `MaxDD ${fmtNum(act.max_drawdown_pct, 2, "%")} • P(-70%)=${fmtNum(act.prob_dd_70_ruin_pct, 1, "%")}`, `Worst Day ${fmtNum(act.worst_day_pct, 2, "%")} • Boot DD95 ${fmtNum(act.boot_dd_95_pct, 1, "%")}`, "text-amber"],
    ["ปีวิกฤต 2022 & Leverage จริง", `2022: ${fmtSigned(act.ret_2022_pct, 1, "%")} (SPY -18.2%)`, `Gross เฉลี่ย ${fmtNum(act.avg_gross_leverage, 2, "x")} (Max ${fmtNum(act.max_gross_leverage, 2, "x")}) • Alpha ${fmtSigned(act.alpha_ann_pct, 1, "%")}`, "text-cyan"],
  ];
  $("kelly-kpis-grid").innerHTML = kpis.map(([lbl, val, sub, clsTxt]) => `
    <div class="kpi-card">
      <div class="kpi-label">${lbl}</div>
      <div class="kpi-value ${clsTxt}" style="font-size:17.5px;">${val}</div>
      <div class="kpi-sub">${sub}</div>
    </div>
  `).join("");

  if ($("kelly-presets-table")) {
    const trackMap = {
      cash_1x: "kelly_cash_1x",
      safe_pass_15x: "kelly_safe",
      hyper_20x: "kelly_hyper",
    };
    $("kelly-presets-table").innerHTML = `
      <thead>
        <tr>
          <th>ระดับคันเร่ง (Preset)</th>
          <th class="num">CAGR%</th>
          <th class="num">Sharpe</th>
          <th class="num">MaxDD%</th>
          <th class="num">Calmar</th>
          <th class="num">P(-70%)</th>
          <th></th>
        </tr>
      </thead>
      <tbody>
        ${presets.map((p) => `
          <tr>
            <td>
              <strong>${p.label_en}</strong>
              <div style="font-size:10.5px;color:var(--text-dim);">${p.label_th} • ${p.passed ? "✓ PASS 5/5" : `${p.score}/5`}</div>
            </td>
            <td class="num text-emerald"><strong>${fmtNum(p.cagr_pct, 2, "%")}</strong></td>
            <td class="num text-cyan">${fmtNum(p.sharpe, 2)}</td>
            <td class="num text-rose">${fmtNum(p.max_drawdown_pct, 2, "%")}</td>
            <td class="num">${fmtNum(p.calmar, 2)}</td>
            <td class="num">${fmtNum(p.prob_dd_70_ruin_pct, 1, "%")}</td>
            <td style="white-space:nowrap;">
              ${trackMap[p.id] ? `<button type="button" class="btn btn-ghost btn-xs" title="ดูประวัติปรับสัดส่วนและ DD Brake" onclick="jumpToRebalanceTracker('${trackMap[p.id]}')">📋</button>` : ""}
              <button type="button" class="btn btn-outline btn-xs" onclick="applyKellyPreset('${p.id}')">โหลด</button>
            </td>
          </tr>
        `).join("")}
      </tbody>
    `;
  }

  if ($("kelly-live-banner")) {
    const sw = diag.sleeve_weights_pct || {};
    const holds = (diag.current_holdings || []).map((h) => `<strong>${h.ticker}</strong> ${fmtNum(h.weight_pct, 1, "%")}`).join(" • ");
    const brakeLbl = Number(diag.live_brake_mult || 1.0) < 1.0
      ? `🛡️ BRAKE ACTIVE (${diag.live_brake_mult}x Throttle)`
      : `✓ NORMAL THROTTLE (1.0x)`;
    $("kelly-live-banner").innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:4px;">
        <span class="badge ${Number(diag.live_brake_mult || 1.0) < 1.0 ? "badge-rescue" : "badge-pass"}">${brakeLbl} • Rolling DD ${fmtNum(diag.live_dd_pct, 1, "%")}</span>
        <span style="font-size:11px;color:var(--text-dim);">Brake ทำงานสะสม ${diag.brake_days || 0} วัน • BTC Crash Stop ${diag.btc_stop_count || 0} ครั้ง</span>
      </div>
      <div style="font-size:11.5px;color:var(--text-muted);margin-bottom:4px;">
        สัดส่วน 4 Sleeves ล่าสุด: Stocks <strong>${fmtNum(sw.stocks, 1, "%")}</strong> • BTC <strong>${fmtNum(sw.btc, 1, "%")}</strong> • Macro <strong>${fmtNum(sw.macro, 1, "%")}</strong> • SHY <strong>${fmtNum(sw.shy, 1, "%")}</strong>
      </div>
      <div style="font-size:11px;color:var(--text-dim);">${holds || "-"}</div>
    `;
  }

  if ($("kelly-sleeves-table")) {
    $("kelly-sleeves-table").innerHTML = `
      <thead>
        <tr>
          <th>เครื่องยนต์ (Multi-Asset Sleeve)</th>
          <th class="num">กำไรสะสม (Gross + Financing)</th>
        </tr>
      </thead>
      <tbody>
        ${sleeves.map((s) => `
          <tr>
            <td><strong style="color:${s.color};">${s.label_th}</strong></td>
            <td class="num ${s.gross_pnl_pct >= 0 ? "text-emerald" : "text-rose"}"><strong>${fmtSigned(s.gross_pnl_pct, 1, "%")}</strong></td>
          </tr>
        `).join("")}
      </tbody>
    `;
  }

  if ($("kelly-yearly-table")) {
    $("kelly-yearly-table").innerHTML = `
      <thead>
        <tr>
          <th>ปี</th>
          <th class="num">Active Kelly%</th>
          <th class="num">Safe-Pass 1.5x%</th>
          <th class="num">SPY%</th>
        </tr>
      </thead>
      <tbody>
        ${yearly.slice().reverse().map((y) => `
          <tr>
            <td class="num"><strong>${y.year}</strong></td>
            <td class="num ${y.hyper_pct >= 0 ? "text-emerald" : "text-rose"}"><strong>${fmtSigned(y.hyper_pct, 1, "%")}</strong></td>
            <td class="num ${y.safepass_pct >= 0 ? "text-cyan" : "text-rose"}">${fmtSigned(y.safepass_pct, 1, "%")}</td>
            <td class="num ${y.spy_pct >= 0 ? "text-muted" : "text-rose"}">${fmtSigned(y.spy_pct, 1, "%")}</td>
          </tr>
        `).join("")}
      </tbody>
    `;
  }

  if ($("view-factory")?.classList.contains("active")) {
    requestAnimationFrame(() => {
      const ch = getOrCreateChart("chart-kelly-equity");
      if (!ch || !(wc.dates || []).length) return;
      ch.setOption({
        backgroundColor: "transparent",
        tooltip: {
          trigger: "axis",
          backgroundColor: "#0f172a",
          borderColor: "#334155",
          textStyle: { color: "#e2e8f0", fontSize: 11.5 },
          valueFormatter: (v) => `$${Number(v).toLocaleString()}`,
        },
        legend: { top: 0, textStyle: { color: "#cbd5e1", fontSize: 11 } },
        grid: { left: 60, right: 16, top: 34, bottom: 28 },
        xAxis: { type: "category", data: wc.dates, axisLabel: { color: "#94a3b8", fontSize: 10 } },
        yAxis: {
          type: "log",
          logBase: 10,
          axisLabel: { color: "#94a3b8", formatter: (v) => `$${v >= 1000 ? (v / 1000) + "k" : v}` },
          splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } },
        },
        series: [
          { name: "Active Kelly Compounder", type: "line", showSymbol: false, lineStyle: { width: 2.5, color: "#f43f5e" }, itemStyle: { color: "#f43f5e" }, data: wc.hyper_10k },
          { name: "Safe-Pass 1.5x (PASS 5/5)", type: "line", showSymbol: false, lineStyle: { width: 2.2, color: "#10b981" }, itemStyle: { color: "#10b981" }, data: wc.safepass_10k },
          { name: "SPY Benchmark", type: "line", showSymbol: false, lineStyle: { width: 1.5, type: "dashed", color: "#f59e0b" }, itemStyle: { color: "#f59e0b" }, data: wc.spy_10k },
        ],
      }, true);
      ch.resize();
    });
  }
}

$("btn-kel-simulate")?.addEventListener("click", async () => {
  const btn = $("btn-kel-simulate");
  const orig = btn.textContent;
  btn.disabled = true;
  btn.textContent = "⏳ กำลังจำลอง 85 สินทรัพย์ + Bootstrap Ruin Audit...";
  try {
    const rep = await apiFetch("/api/kelly-compounder/simulate", {
      method: "POST",
      body: JSON.stringify({
        max_gross: Number($("kel-max-gross")?.value || 2.0),
        target_vol: Number($("kel-target-vol")?.value || 34),
        btc_max: Number($("kel-btc-max")?.value || 55),
        btc_stop: Number($("kel-btc-stop")?.value || -22),
        top_k_stocks: Number($("kel-top-k")?.value || 5),
        dd_brake_1: Number($("kel-dd1")?.value || -16),
        cost_bps: Number($("kel-cost-bps")?.value || 10),
      }),
    });
    STATE.kellyCompounderReport = rep;
    renderKellyCompounderReport(rep);
    if (STATE.rebalanceTracker?.tracks?.kelly_hyper) {
      const act = rep.active || {};
      Object.assign(STATE.rebalanceTracker.tracks.kelly_hyper, {
        cagr_pct: act.cagr_pct,
        sharpe: act.sharpe,
        max_drawdown_pct: act.max_drawdown_pct,
        passed: Boolean(act.passed),
        monthly_tracker: rep.monthly_tracker || {},
        protection_events: rep.protection_events || [],
        protection_summary: rep.protection_summary || {},
      });
      if (STATE.trackerTrackId === "kelly_hyper") renderRebalanceTracker();
    }
    showToast("จำลอง Kelly Hyper-Compounder ด้วย Python สำเร็จ");
  } catch (err) {
    showToast(`จำลอง Kelly Compounder ไม่สำเร็จ: ${err.message}`);
  } finally {
    btn.disabled = false;
    btn.textContent = orig;
  }
});

$("btn-modal-jump-kelly")?.addEventListener("click", async () => {
  $("strategy-modal")?.classList.add("hidden");
  const factoryBtn = document.querySelector('.nav-tab[data-view="factory"]');
  if (factoryBtn) factoryBtn.click();
  if (!STATE.kellyCompounderReport) {
    await loadKellyCompounderReport();
  } else {
    renderKellyCompounderReport(STATE.kellyCompounderReport);
  }
  resizeVisibleCharts();
  setTimeout(() => {
    $("kelly-compounder-panel")?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, 140);
});

// ===========================================================================
// Quant VI Financial-Statement Compounder Dashboard Controller
// ===========================================================================
async function loadQuantVIReport() {
  if (!STATE.quantVIReport && $("vi-live-banner")) {
    $("vi-live-banner").innerHTML = `<span style="font-size:12px;color:var(--text-muted);">⏳ กำลังประมวลผลงบ SEC EDGAR 10-K/10-Q ทั้ง 73 บริษัท (F-Score • ROIC • EY • Altman Z)...</span>`;
  }
  try {
    const rep = await apiFetch("/api/quant-vi/report");
    STATE.quantVIReport = rep;
    renderQuantVIReport(rep);
  } catch (err) {
    if ($("vi-active-badge")) $("vi-active-badge").textContent = "โหลด Quant VI ไม่สำเร็จ";
    if ($("vi-live-banner")) {
      $("vi-live-banner").innerHTML = `
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
          <span class="text-rose" style="font-size:12px;">โหลดไม่สำเร็จ: ${err.message}</span>
          <button type="button" class="btn btn-outline btn-xs" onclick="loadQuantVIReport()">↻ ลองโหลดอีกครั้ง</button>
        </div>
      `;
    }
  }
}

window.applyQuantVIPreset = function (presetId) {
  const rep = STATE.quantVIReport;
  const p = (rep?.presets || []).find((x) => x.id === presetId)?.params;
  if (!p) return;
  if ($("vi-top-k")) $("vi-top-k").value = p.top_k || 10;
  if ($("vi-w-val")) $("vi-w-val").value = Math.round(Number(p.w_val || 0.30) * 100);
  if ($("vi-w-qual")) $("vi-w-qual").value = Math.round(Number(p.w_qual || 0.35) * 100);
  if ($("vi-min-f")) $("vi-min-f").value = p.min_f_score ?? 5.5;
  if ($("vi-min-z")) $("vi-min-z").value = p.min_z_score ?? 1.8;
  if ($("vi-target-vol")) $("vi-target-vol").value = Math.round(Number(p.target_vol || 0.18) * 100);
  if ($("vi-dd1")) $("vi-dd1").value = Math.round(Number(p.dd_brake_1 || -0.14) * 100);
  $("btn-vi-simulate")?.click();
};

function renderQuantVIScreenerTable() {
  const tbl = $("vi-screener-table");
  const rep = STATE.quantVIReport;
  if (!tbl || !rep) return;
  const allRows = rep.screener || [];
  const fMode = STATE.viScreenerFilter || "all";
  const q = (STATE.viScreenerSearch || "").trim().toUpperCase();

  if ($("vi-cnt-all")) $("vi-cnt-all").textContent = String(allRows.length);
  if ($("vi-cnt-held")) $("vi-cnt-held").textContent = String(allRows.filter((r) => r.status === "HELD").length);
  if ($("vi-cnt-pass")) $("vi-cnt-pass").textContent = String(allRows.filter((r) => r.status === "PASS" || r.status === "HELD").length);
  if ($("vi-cnt-trap")) $("vi-cnt-trap").textContent = String(allRows.filter((r) => r.status === "TRAP").length);

  const filtered = allRows.filter((r) => {
    if (fMode === "HELD" && r.status !== "HELD") return false;
    if (fMode === "PASS" && r.status !== "PASS" && r.status !== "HELD") return false;
    if (fMode === "TRAP" && r.status !== "TRAP") return false;
    if (q && !(`${r.ticker} ${r.sector_th} ${r.reject_reason || ""}`.toUpperCase().includes(q))) return false;
    return true;
  });

  if (!filtered.length) {
    tbl.innerHTML = `<tbody><tr><td style="text-align:center;color:var(--text-dim);padding:18px;">ไม่พบหุ้นที่ตรงกับตัวกรอง</td></tr></tbody>`;
    return;
  }

  tbl.innerHTML = `
    <thead>
      <tr>
        <th>หุ้น / กลุ่ม GICS</th>
        <th>สถานะ VI</th>
        <th class="num">VI Score</th>
        <th class="num">F-Score</th>
        <th class="num">EY%</th>
        <th class="num">FCF Yield%</th>
        <th class="num">ROIC%</th>
        <th class="num">GP/A%</th>
        <th class="num">Altman Z</th>
        <th class="num">Buyback%</th>
        <th>งบยื่นล่าสุด</th>
      </tr>
    </thead>
    <tbody>
      ${filtered.map((r) => {
        const stHtml = r.status === "HELD"
          ? `<span class="vi-pill-held">★ ถือ ${fmtNum(r.weight_pct, 1, "%")}</span>`
          : (r.status === "PASS"
              ? `<span class="vi-pill-pass">✓ ผ่านเกณฑ์</span>`
              : `<span class="vi-pill-trap" title="${_mpEscHtml(r.reject_reason)}">✕ ${_mpEscHtml(r.reject_reason)}</span>`);
        const fCol = r.f_score >= 7 ? "text-emerald" : (r.f_score >= 5.5 ? "text-cyan" : "text-rose");
        const zCol = r.altman_z >= 3.0 ? "text-emerald" : (r.altman_z >= 1.8 ? "text-muted" : "text-rose");
        return `
          <tr>
            <td>
              <strong>${_mpEscHtml(r.ticker)}</strong>
              <span style="font-size:10px;color:${_mpEscHtml(r.sector_color || "#94a3b8")};display:block;">${_mpEscHtml(r.sector_th)}</span>
            </td>
            <td>${stHtml}</td>
            <td class="num"><strong>${fmtNum(r.vi_score, 1)}</strong></td>
            <td class="num ${fCol}"><strong>${fmtNum(r.f_score, 1)}</strong>/9</td>
            <td class="num ${r.ey_pct >= 5 ? "text-emerald" : ""}">${fmtNum(r.ey_pct, 1, "%")}</td>
            <td class="num ${r.fcf_yield_pct >= 4 ? "text-emerald" : (r.fcf_yield_pct < 0 ? "text-rose" : "")}">${fmtNum(r.fcf_yield_pct, 1, "%")}</td>
            <td class="num ${r.roic_pct >= 15 ? "text-cyan" : (r.roic_pct <= 0 ? "text-rose" : "")}">${fmtNum(r.roic_pct, 1, "%")}</td>
            <td class="num">${fmtNum(r.gpa_pct, 1, "%")}</td>
            <td class="num ${zCol}">${fmtNum(r.altman_z, 2)}</td>
            <td class="num ${r.buyback_yield_pct > 0 ? "text-emerald" : (r.buyback_yield_pct < -1 ? "text-amber" : "")}">${fmtSigned(r.buyback_yield_pct, 1, "%")}</td>
            <td style="font-size:11px;color:var(--text-dim);white-space:nowrap;">${_mpEscHtml(r.filed || "-")}</td>
          </tr>
        `;
      }).join("")}
    </tbody>
  `;
}

function renderQuantVIReport(rep) {
  if (!rep || !$("vi-kpis-grid")) return;
  const act = rep.active || {};
  const mag = rep.magic_formula || {};
  const diag = rep.diagnostics || {};
  const presets = rep.presets || [];
  const pillars = rep.pillars || [];
  const yearly = rep.yearly || [];
  const wc = rep.wealth_chart || {};
  const pf = rep.portfolio_fundamentals || {};

  if ($("vi-pass-badge")) {
    $("vi-pass-badge").textContent = `Active Quant VI: ${act.passed ? "✓ PASS 5/5" : `${act.score}/5`} (Grade ${act.grade || "A"})`;
  }
  if ($("vi-active-badge")) {
    $("vi-active-badge").textContent = `CAGR ${fmtNum(act.cagr_pct, 2, "%")} • Sharpe ${fmtNum(act.sharpe, 2)} • OOS ${fmtNum(act.oos_sharpe, 2)} • MaxDD ${fmtNum(act.max_drawdown_pct, 2, "%")}`;
  }
  if ($("vi-date-chip")) {
    $("vi-date-chip").textContent = `ณ ${rep.as_of_date || "-"} • งบ SEC EDGAR 73 หุ้น`;
  }

  const kpis = [
    ["Quant VI CAGR ($10k โตเป็น)", `${fmtNum(act.cagr_pct, 2, "%")} (${fmtNum(act.cum_mult, 1, "×")})`, `$10,000 → $${Number(act.wealth_10k_usd || 0).toLocaleString()} • Sharpe ${fmtNum(act.sharpe, 2)} • OOS ${fmtNum(act.oos_sharpe, 2)}`, "text-emerald"],
    ["ความเสี่ยง 1.0x Cash & ปีวิกฤต 2022", `MaxDD ${fmtNum(act.max_drawdown_pct, 2, "%")} • Calmar ${fmtNum(act.calmar, 2)}`, `ปี 2022: ${fmtSigned(act.ret_2022_pct, 1, "%")} (SPY -18.2%) • Boot DD95 ${fmtNum(act.boot_dd_95_pct, 1, "%")}`, "text-cyan"],
    ["คุณภาพงบเฉลี่ยในพอร์ต (SEC XBRL)", `F-Score ${fmtNum(pf.f_score, 1)}/9 • ROIC ${fmtNum(pf.roic_pct, 1, "%")}`, `EY ${fmtNum(pf.ey_pct, 1, "%")} • FCF Yield ${fmtNum(pf.fcf_yield_pct, 1, "%")} • GP/A ${fmtNum(pf.gpa_pct, 1, "%")}`, "text-amber"],
    ["เกราะกันกับดักหุ้นถูก & Altman Z", `Altman Z ${fmtNum(pf.altman_z, 2)} • Buyback ${fmtSigned(pf.buyback_yield_pct, 1, "%")}`, `คัดผ่าน ${diag.eligible_count || 0}/${diag.universe_covered || 73} บริษัท • ตัดกับดักทิ้ง ${diag.rejected_traps_count || 0} ตัว`, "text-purple"],
  ];
  $("vi-kpis-grid").innerHTML = kpis.map(([lbl, val, sub, clsTxt]) => `
    <div class="kpi-card">
      <div class="kpi-label">${lbl}</div>
      <div class="kpi-value ${clsTxt}" style="font-size:17.5px;">${val}</div>
      <div class="kpi-sub">${sub}</div>
    </div>
  `).join("");

  if ($("vi-presets-table")) {
    $("vi-presets-table").innerHTML = `
      <thead>
        <tr>
          <th>ตำรา Quant VI (คลิกโหลด)</th>
          <th class="num">CAGR%</th>
          <th class="num">Sharpe</th>
          <th class="num">OOS</th>
          <th class="num">MaxDD%</th>
          <th class="num">Calmar</th>
          <th></th>
        </tr>
      </thead>
      <tbody>
        ${presets.map((p) => `
          <tr>
            <td>
              <strong>${_mpEscHtml(p.label_en)}</strong>
              <div style="font-size:10.5px;color:var(--text-dim);">${_mpEscHtml(p.label_th)} • ${p.passed ? "✓ PASS 5/5" : `${p.score}/5`}</div>
            </td>
            <td class="num text-emerald"><strong>${fmtNum(p.cagr_pct, 2, "%")}</strong></td>
            <td class="num text-cyan">${fmtNum(p.sharpe, 2)}</td>
            <td class="num">${fmtNum(p.oos_sharpe, 2)}</td>
            <td class="num text-rose">${fmtNum(p.max_drawdown_pct, 2, "%")}</td>
            <td class="num">${fmtNum(p.calmar, 2)}</td>
            <td style="white-space:nowrap;">
              <button type="button" class="btn btn-outline btn-xs" onclick="applyQuantVIPreset('${_mpEscHtml(p.id)}')">โหลด</button>
            </td>
          </tr>
        `).join("")}
      </tbody>
    `;
  }

  if ($("vi-live-banner")) {
    const holds = (diag.current_holdings || []).map((h) => `<strong>${_mpEscHtml(h.ticker)}</strong> ${fmtNum(h.weight_pct, 1, "%")}${h.vi_score ? ` <span style="opacity:.75;">(VI ${h.vi_score})</span>` : ""}`).join(" • ");
    const brakeLbl = Number(diag.live_brake_mult || 1.0) < 1.0
      ? `🛡️ DD BRAKE ACTIVE (${diag.live_brake_mult}x)`
      : (diag.live_regime_bear ? `🛡️ REGIME SHIELD (SPY < SMA200)` : `✓ NORMAL 1.0x RISK-ON`);
    $("vi-live-banner").innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:4px;">
        <span class="badge ${Number(diag.live_brake_mult || 1.0) < 1.0 || diag.live_regime_bear ? "badge-rescue" : "badge-pass"}">${brakeLbl} • Rolling DD ${fmtNum(diag.live_dd_pct, 1, "%")}</span>
        <span style="font-size:11px;color:var(--text-dim);">หุ้นถือจริง <strong>${fmtNum(diag.equity_weight_pct, 1, "%")}</strong> • GLD <strong>${fmtNum(diag.gld_weight_pct, 1, "%")}</strong> • SHY <strong>${fmtNum(diag.shy_weight_pct, 1, "%")}</strong></span>
      </div>
      <div style="font-size:11px;color:var(--text-muted);">${holds || "-"}</div>
    `;
  }

  if ($("vi-pillars-table")) {
    $("vi-pillars-table").innerHTML = `
      <thead>
        <tr>
          <th>เสาหลัก &amp; สูตรคณิตศาสตร์</th>
          <th>ค่าเฉลี่ยพอร์ต VI</th>
          <th>ค่ากลาง 73 หุ้น</th>
        </tr>
      </thead>
      <tbody>
        ${pillars.map((pl) => `
          <tr>
            <td>
              <strong style="color:${_mpEscHtml(pl.color)};">${_mpEscHtml(pl.name_th)}</strong>
              <div style="font-size:10px;color:var(--text-dim);">${_mpEscHtml(pl.formula)}</div>
            </td>
            <td style="font-size:11.5px;color:#34d399;font-weight:600;">${_mpEscHtml(pl.port_val)}</td>
            <td style="font-size:11.5px;color:var(--text-dim);">${_mpEscHtml(pl.univ_val)}</td>
          </tr>
        `).join("")}
      </tbody>
    `;
  }

  if ($("vi-yearly-table")) {
    $("vi-yearly-table").innerHTML = `
      <thead>
        <tr>
          <th>ปี</th>
          <th class="num">Active VI%</th>
          <th class="num">Magic Formula%</th>
          <th class="num">SPY%</th>
        </tr>
      </thead>
      <tbody>
        ${yearly.slice().reverse().map((y) => `
          <tr>
            <td class="num"><strong>${y.year}</strong></td>
            <td class="num ${y.vi_pct >= 0 ? "text-emerald" : "text-rose"}"><strong>${fmtSigned(y.vi_pct, 1, "%")}</strong></td>
            <td class="num ${y.magic_pct >= 0 ? "text-cyan" : "text-rose"}">${fmtSigned(y.magic_pct, 1, "%")}</td>
            <td class="num ${y.spy_pct >= 0 ? "text-muted" : "text-rose"}">${fmtSigned(y.spy_pct, 1, "%")}</td>
          </tr>
        `).join("")}
      </tbody>
    `;
  }

  renderQuantVIScreenerTable();

  if ($("view-factory")?.classList.contains("active")) {
    requestAnimationFrame(() => {
      const ch = getOrCreateChart("chart-vi-equity");
      if (!ch || !(wc.dates || []).length) return;
      const compact = typeof isCompactViewport === "function" && isCompactViewport();
      ch.setOption({
        backgroundColor: "transparent",
        tooltip: {
          trigger: "axis",
          confine: true,
          backgroundColor: "#0f172a",
          borderColor: "#334155",
          textStyle: { color: "#e2e8f0", fontSize: 11.5 },
          valueFormatter: (v) => `$${Number(v).toLocaleString()}`,
        },
        legend: { top: 0, type: compact ? "scroll" : "plain", textStyle: { color: "#cbd5e1", fontSize: 11 } },
        grid: { left: compact ? 48 : 60, right: 14, top: 34, bottom: 28 },
        xAxis: { type: "category", data: wc.dates, axisLabel: { color: "#94a3b8", fontSize: 10 } },
        yAxis: {
          type: "log",
          logBase: 10,
          axisLabel: { color: "#94a3b8", formatter: (v) => `$${v >= 1000 ? (v / 1000) + "k" : v}` },
          splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } },
        },
        series: [
          { name: "Active Quant VI", type: "line", showSymbol: false, lineStyle: { width: 2.5, color: "#14b8a6" }, itemStyle: { color: "#14b8a6" }, data: wc.vi_10k },
          { name: "Magic Formula 2.0", type: "line", showSymbol: false, lineStyle: { width: 2.1, color: "#38bdf8" }, itemStyle: { color: "#38bdf8" }, data: wc.magic_10k },
          { name: "SPY Benchmark", type: "line", showSymbol: false, lineStyle: { width: 1.5, type: "dashed", color: "#f59e0b" }, itemStyle: { color: "#f59e0b" }, data: wc.spy_10k },
        ],
      }, true);
      ch.resize();
    });
  }
}

$("vi-screener-filters")?.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-vi-filter]");
  if (!btn) return;
  STATE.viScreenerFilter = btn.dataset.viFilter || "all";
  document.querySelectorAll("#vi-screener-filters [data-vi-filter]").forEach((b) => {
    b.classList.toggle("active", b.dataset.viFilter === STATE.viScreenerFilter);
  });
  renderQuantVIScreenerTable();
});

$("vi-screener-search")?.addEventListener("input", (e) => {
  STATE.viScreenerSearch = e.target.value;
  renderQuantVIScreenerTable();
});

$("btn-vi-simulate")?.addEventListener("click", async () => {
  const btn = $("btn-vi-simulate");
  const orig = btn.textContent;
  btn.disabled = true;
  btn.textContent = "⏳ กำลังคัดงบ SEC EDGAR 73 บริษัท + Bootstrap Audit...";
  try {
    const rep = await apiFetch("/api/quant-vi/simulate", {
      method: "POST",
      body: JSON.stringify({
        top_k: Number($("vi-top-k")?.value || 10),
        w_val: Number($("vi-w-val")?.value || 30),
        w_qual: Number($("vi-w-qual")?.value || 35),
        min_f_score: Number($("vi-min-f")?.value || 5.5),
        min_z_score: Number($("vi-min-z")?.value || 1.8),
        target_vol: Number($("vi-target-vol")?.value || 18),
        dd_brake_1: Number($("vi-dd1")?.value || -14),
        cost_bps: Number($("vi-cost-bps")?.value || 10),
      }),
    });
    STATE.quantVIReport = rep;
    renderQuantVIReport(rep);
    if (STATE.rebalanceTracker?.tracks?.quant_vi) {
      const act = rep.active || {};
      Object.assign(STATE.rebalanceTracker.tracks.quant_vi, {
        cagr_pct: act.cagr_pct,
        sharpe: act.sharpe,
        max_drawdown_pct: act.max_drawdown_pct,
        passed: Boolean(act.passed),
        monthly_tracker: rep.monthly_tracker || {},
        protection_events: rep.protection_events || [],
        protection_summary: rep.protection_summary || {},
      });
      if (STATE.trackerTrackId === "quant_vi") renderRebalanceTracker();
    }
    showToast("จำลอง Quant VI Financial-Statement Compounder สำเร็จ");
  } catch (err) {
    showToast(`จำลอง Quant VI ไม่สำเร็จ: ${err.message}`);
  } finally {
    btn.disabled = false;
    btn.textContent = orig;
  }
});

$("btn-modal-jump-vi")?.addEventListener("click", async () => {
  $("strategy-modal")?.classList.add("hidden");
  const factoryBtn = document.querySelector('.nav-tab[data-view="factory"]');
  if (factoryBtn) factoryBtn.click();
  if (!STATE.quantVIReport) {
    await loadQuantVIReport();
  } else {
    renderQuantVIReport(STATE.quantVIReport);
  }
  resizeVisibleCharts();
  setTimeout(() => {
    $("quant-vi-panel")?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, 140);
});

// ===========================================================================
// Monthly Rebalance & DD-Brake Audit Tracker Controller
// ===========================================================================
async function loadRebalanceTracker() {
  if (!STATE.rebalanceTracker && $("tracker-active-badge")) {
    $("tracker-active-badge").textContent = "⏳ กำลังรวบรวมประวัติปรับสัดส่วน 2012–ปัจจุบัน...";
  }
  try {
    const rep = await apiFetch("/api/rebalance-tracker");
    STATE.rebalanceTracker = rep;
    renderRebalanceTracker();
  } catch (err) {
    if ($("tracker-active-badge")) {
      $("tracker-active-badge").className = "badge badge-fail";
      $("tracker-active-badge").textContent = `โหลด Tracker ไม่สำเร็จ: ${err.message}`;
    }
  }
}

window.jumpToRebalanceTracker = async (trackId) => {
  if (trackId) STATE.trackerTrackId = trackId;
  const factoryBtn = document.querySelector('.nav-tab[data-view="factory"]');
  if (factoryBtn && !factoryBtn.classList.contains("active")) {
    factoryBtn.click();
  }
  if (!STATE.rebalanceTracker) {
    await loadRebalanceTracker();
  } else {
    renderRebalanceTracker();
  }
  resizeVisibleCharts();
  setTimeout(() => {
    $("rebalance-tracker-panel")?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, 140);
};

function _trackerBucketChipHtml(bucketId, pctVal) {
  const meta = {
    stocks: ["หุ้น", "#10b981"],
    indices: ["ดัชนี", "#38bdf8"],
    btc: ["BTC", "#f97316"],
    bonds: ["พันธบัตร", "#818cf8"],
    gold_comm: ["ทอง/Comm", "#eab308"],
    reit_fx: ["REIT/FX", "#ec4899"],
    shy: ["SHY", "#94a3b8"],
  }[bucketId] || [bucketId, "#94a3b8"];
  if (Math.abs(Number(pctVal || 0)) < 0.5) return "";
  return `<span class="bucket-mini-chip" style="border-color:${meta[1]};color:${meta[1]};">${meta[0]} ${fmtNum(pctVal, 1, "%")}</span>`;
}

function _populateTrackerYearOptions(track) {
  const sel = $("tracker-year-filter");
  if (!sel) return;
  const yrs = track?.monthly_tracker?.summary?.available_years || [];
  const prev = STATE.trackerYear || "recent_24";
  sel.innerHTML = `<option value="recent_24">ล่าสุด 24 เดือน (Recent 24M)</option>` +
    `<option value="all">ทุกปี (${yrs.length ? yrs[yrs.length - 1] : 2012}–ปัจจุบัน)</option>` +
    yrs.map((y) => `<option value="${y}">ปี ${y}</option>`).join("");
  if ([...sel.options].some((o) => o.value === prev)) {
    sel.value = prev;
  } else {
    sel.value = "recent_24";
    STATE.trackerYear = "recent_24";
  }
}

function renderRebalanceTracker() {
  const rep = STATE.rebalanceTracker;
  if (!rep || !rep.tracks) return;
  const track = rep.tracks[STATE.trackerTrackId] || rep.tracks.kelly_hyper;
  if (!track) return;
  STATE.trackerTrackId = track.id;

  document.querySelectorAll("#tracker-strategy-pills .tracker-pill").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.trackId === track.id);
  });

  if ($("tracker-active-badge")) {
    $("tracker-active-badge").className = `badge ${track.passed ? "badge-pass" : "badge-rescue"}`;
    $("tracker-active-badge").textContent = `${track.title_th} • CAGR ${fmtNum(track.cagr_pct, 2, "%")} • Sharpe ${fmtNum(track.sharpe, 2)} • MaxDD ${fmtNum(track.max_drawdown_pct, 2, "%")}`;
  }
  if ($("tracker-date-chip")) {
    const sum = track.monthly_tracker?.summary || {};
    $("tracker-date-chip").textContent = `ณ ${rep.as_of_date || "-"} • ${sum.total_months || 0} เดือนที่บันทึก`;
  }
  if ($("tracker-subtitle")) {
    $("tracker-subtitle").textContent = track.subtitle_th || "";
  }

  _populateTrackerYearOptions(track);

  const mSum = track.monthly_tracker?.summary || {};
  const pSum = track.protection_summary || {};
  const topEjectHtml = (pSum.top_ejected_tickers || []).slice(0, 3).map((x) => `${x.ticker} (${x.count}x)`).join(", ") || "-";
  const totalBrakes = Number(pSum.dd_brake_hits || 0) + Number(pSum.btc_stops || 0) + Number(pSum.stock_circuits || 0) + Number(pSum.bear_gate_exits || 0) + Number(pSum.vol_brakes || 0) + Number(pSum.delisted_ejects || 0);

  if ($("tracker-kpi-strip")) {
    const cards = [
      ["จำนวนเดือนที่ติดตาม", `${mSum.total_months || 0} เดือน`, `เดือนล่าสุด: ${mSum.latest_month || "-"} • ครอบคลุม ${mSum.tracked_tickers?.length || 0} สินทรัพย์`, "text-cyan"],
      ["Turnover เฉลี่ยต่อเดือน", `${fmtNum(mSum.avg_monthly_turnover_pct, 1, "%")}`, `คลื่นปรับสัดส่วนข้ามสินทรัพย์ ณ สิ้นเดือน`, "text-emerald"],
      ["เหตุการณ์ DD Brake / Stop", `${totalBrakes} ครั้ง`, `DD Brake ${pSum.dd_brake_hits || 0} • BTC Stop ${pSum.btc_stops || 0} • Stock/Bear ${Number(pSum.stock_circuits || 0) + Number(pSum.bear_gate_exits || 0)} • Vol ${pSum.vol_brakes || 0}`, "text-rose"],
      ["สินทรัพย์ที่ถูกเบรก/ตัดออกบ่อย", `${topEjectHtml}`, `รวมเหตุการณ์บันทึกทั้งหมด ${pSum.total_events || 0} รายการ`, "text-amber"],
    ];
    $("tracker-kpi-strip").innerHTML = cards.map(([lbl, val, sub, clsTxt]) => `
      <div class="kpi-card">
        <div class="kpi-label">${lbl}</div>
        <div class="kpi-value ${clsTxt}" style="font-size:17px;">${val}</div>
        <div class="kpi-sub">${sub}</div>
      </div>
    `).join("");
  }

  renderTrackerTimelineChart(track);
  renderTrackerMonthlyTable(track);
  renderTrackerBrakeTable(track);
}

function renderTrackerTimelineChart(track) {
  if (!$("view-factory")?.classList.contains("active")) return;
  const tc = track?.monthly_tracker?.timeline_chart || {};
  const allMonths = tc.months || [];
  if (!allMonths.length) return;

  const yrFilter = STATE.trackerYear || "recent_24";
  const keepIdx = [];
  allMonths.forEach((m, i) => {
    if (yrFilter === "recent_24") {
      if (i >= Math.max(0, allMonths.length - 24)) keepIdx.push(i);
    } else if (yrFilter === "all") {
      keepIdx.push(i);
    } else if (String(m).startsWith(String(yrFilter))) {
      keepIdx.push(i);
    }
  });

  const pick = (arr) => keepIdx.map((i) => Number((arr || [])[i] || 0));
  const months = keepIdx.map((i) => allMonths[i]);

  if ($("tracker-timeline-note")) {
    $("tracker-timeline-note").textContent = `${months.length} เดือน (${months[0] || "-"} → ${months[months.length - 1] || "-"})`;
  }

  requestAnimationFrame(() => {
    const ch = getOrCreateChart("chart-tracker-timeline");
    if (!ch) return;
    ch.setOption({
      backgroundColor: "transparent",
      tooltip: {
        trigger: "axis",
        axisPointer: { type: "shadow" },
        backgroundColor: "#0f172a",
        borderColor: "#334155",
        textStyle: { color: "#e2e8f0", fontSize: 11.5 },
        valueFormatter: (v) => `${Number(v).toFixed(1)}%`,
      },
      legend: { top: 0, textStyle: { color: "#cbd5e1", fontSize: 10.5 } },
      grid: { left: 48, right: 16, top: 36, bottom: 28 },
      xAxis: { type: "category", data: months, axisLabel: { color: "#94a3b8", fontSize: 10 } },
      yAxis: {
        type: "value",
        axisLabel: { color: "#94a3b8", formatter: (v) => `${v}%` },
        splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } },
      },
      series: [
        { name: "หุ้น 11 กลุ่ม", type: "bar", stack: "alloc", itemStyle: { color: "#10b981" }, data: pick(tc.stocks) },
        { name: "ดัชนีหุ้น", type: "bar", stack: "alloc", itemStyle: { color: "#38bdf8" }, data: pick(tc.indices) },
        { name: "BTC", type: "bar", stack: "alloc", itemStyle: { color: "#f97316" }, data: pick(tc.btc) },
        { name: "พันธบัตร", type: "bar", stack: "alloc", itemStyle: { color: "#818cf8" }, data: pick(tc.bonds) },
        { name: "ทอง/โภคภัณฑ์", type: "bar", stack: "alloc", itemStyle: { color: "#eab308" }, data: pick(tc.gold_comm) },
        { name: "REIT/FX", type: "bar", stack: "alloc", itemStyle: { color: "#ec4899" }, data: pick(tc.reit_fx) },
        { name: "SHY / Margin", type: "bar", stack: "alloc", itemStyle: { color: "#64748b" }, data: pick(tc.shy) },
        {
          name: "Gross Risky %",
          type: "line",
          showSymbol: false,
          lineStyle: { width: 2, type: "dashed", color: "#f8fafc" },
          itemStyle: { color: "#f8fafc" },
          data: pick(tc.gross_risky),
        },
      ],
    }, true);
    ch.resize();
  });
}

function _formatDeltaChipHtml(ch) {
  const act = String(ch.action || "HOLD");
  const cls = act === "NEW"
    ? "delta-new"
    : (act === "INCREASE" ? "delta-inc" : (act === "EXIT" ? "delta-exit" : "delta-dec"));
  const tag = act === "NEW" ? "เข้าใหม่" : (act === "EXIT" ? "ตัดออก" : fmtSigned(ch.delta_pct, 1, "%"));
  return `<span class="delta-chip ${cls}" title="${ch.bucket_label_th || ""}"><strong>${ch.ticker}</strong> ${fmtNum(ch.prev_pct, 1, "%")}→${fmtNum(ch.new_pct, 1, "%")} (${tag})</span>`;
}

function renderTrackerMonthlyTable(track) {
  const tbl = $("tracker-monthly-table");
  if (!tbl) return;
  let rows = track?.monthly_tracker?.monthly_ledger || [];

  const yrFilter = STATE.trackerYear || "recent_24";
  const bFilter = STATE.trackerBucket || "all";
  const q = (STATE.trackerTicker || "").trim().toUpperCase();

  if (yrFilter === "recent_24") {
    rows = rows.slice(0, 24);
  } else if (yrFilter !== "all") {
    rows = rows.filter((r) => String(r.year) === String(yrFilter));
  }

  if (bFilter !== "all") {
    rows = rows.filter((r) =>
      Math.abs(Number(r.buckets?.[bFilter] || 0)) >= 0.5 ||
      (r.changes || []).some((ch) => ch.bucket === bFilter)
    );
  }
  if (q) {
    rows = rows.filter((r) =>
      (r.changes || []).some((ch) => ch.ticker.toUpperCase().includes(q)) ||
      (r.active_holdings || []).some((h) => h.ticker.toUpperCase().includes(q))
    );
  }

  if ($("tracker-monthly-count")) {
    $("tracker-monthly-count").textContent = `แสดง ${rows.length} เดือน`;
  }

  const filterItem = (ch) => {
    if (bFilter !== "all" && ch.bucket !== bFilter) return false;
    if (q && !ch.ticker.toUpperCase().includes(q)) return false;
    return true;
  };

  tbl.innerHTML = `
    <thead>
      <tr>
        <th>เดือน (สิ้นเดือน)</th>
        <th class="num">Gross / SHY</th>
        <th>สัดส่วนแยกกลุ่ม</th>
        <th>🟢 เข้าใหม่ / เพิ่มน้ำหนัก (+Δ%)</th>
        <th>🔴 ลดน้ำหนัก / ตัดออก (-Δ%)</th>
        <th class="num">Turnover</th>
      </tr>
    </thead>
    <tbody>
      ${rows.length ? rows.map((r) => {
        const b = r.buckets || {};
        const bucketHtml = ["stocks", "indices", "btc", "bonds", "gold_comm", "reit_fx", "shy"]
          .map((bk) => _trackerBucketChipHtml(bk, b[bk]))
          .filter(Boolean)
          .join(" ");
        const inc = (r.increases || []).filter(filterItem);
        const dec = (r.decreases || []).filter(filterItem);
        const incHtml = inc.length
          ? `<div class="delta-chips-wrap">${inc.slice(0, 8).map(_formatDeltaChipHtml).join("")}${inc.length > 8 ? `<span class="delta-chip">+${inc.length - 8} ตัว</span>` : ""}</div>`
          : `<span style="color:var(--text-dim);font-size:11px;">- คงสัดส่วนเดิม -</span>`;
        const decHtml = dec.length
          ? `<div class="delta-chips-wrap">${dec.slice(0, 8).map(_formatDeltaChipHtml).join("")}${dec.length > 8 ? `<span class="delta-chip">+${dec.length - 8} ตัว</span>` : ""}</div>`
          : `<span style="color:var(--text-dim);font-size:11px;">- ไม่มีการลด/ตัด -</span>`;
        const shyColor = r.shy_pct < 0 ? "text-rose" : "text-muted";
        return `
          <tr>
            <td><strong>${r.month}</strong><div style="font-size:10.5px;color:var(--text-dim);">${r.date}</div></td>
            <td class="num"><strong class="text-cyan">${fmtNum(r.gross_risky_pct, 1, "%")}</strong><div class="${shyColor}" style="font-size:10.5px;">SHY ${fmtNum(r.shy_pct, 1, "%")}</div></td>
            <td style="min-width:170px;">${bucketHtml || "-"}</td>
            <td style="min-width:220px;">${incHtml}</td>
            <td style="min-width:220px;">${decHtml}</td>
            <td class="num">${fmtNum(r.turnover_pct, 1, "%")}</td>
          </tr>
        `;
      }).join("") : `<tr><td colspan="6" style="text-align:center;padding:16px;color:var(--text-dim);">ไม่พบข้อมูลเดือนที่ตรงกับเงื่อนไขตัวกรอง</td></tr>`}
    </tbody>
  `;
}

function renderTrackerBrakeTable(track) {
  const tbl = $("tracker-brake-table");
  if (!tbl) return;
  let events = track?.protection_events || [];

  const yrFilter = STATE.trackerYear || "recent_24";
  const bFilter = STATE.trackerBucket || "all";
  const q = (STATE.trackerTicker || "").trim().toUpperCase();
  const evFilter = STATE.trackerEventType || "all";

  if (yrFilter !== "recent_24" && yrFilter !== "all") {
    events = events.filter((e) => String(e.year) === String(yrFilter));
  }
  if (evFilter !== "all") {
    if (evFilter === "DD_BRAKE") {
      events = events.filter((e) => String(e.event_type || "").startsWith("DD_BRAKE"));
    } else if (evFilter === "BEAR_GATE_EXIT") {
      events = events.filter((e) => ["BEAR_GATE_EXIT", "DEFENSIVE_CASCADE"].includes(e.event_type));
    } else {
      events = events.filter((e) => e.event_type === evFilter);
    }
  }
  if (bFilter !== "all") {
    events = events.filter((e) => (e.assets_cut || []).some((a) => a.bucket === bFilter));
  }
  if (q) {
    events = events.filter((e) =>
      (e.assets_cut || []).some((a) => String(a.ticker || "").toUpperCase().includes(q)) ||
      String(e.trigger_metric_th || "").toUpperCase().includes(q)
    );
  }

  if ($("tracker-brake-count")) {
    $("tracker-brake-count").textContent = `พบ ${events.length} เหตุการณ์`;
  }

  tbl.innerHTML = `
    <thead>
      <tr>
        <th>วันที่</th>
        <th>กลไกที่ทำงาน</th>
        <th>เงื่อนไข / DD% ที่กระตุ้น</th>
        <th>สินทรัพย์ที่ถูกเอาออก / หั่นลด (ก่อน → หลัง)</th>
        <th>Gross ก่อน → หลัง &amp; ปลายทางเงินทุน</th>
      </tr>
    </thead>
    <tbody>
      ${events.length ? events.map((e) => {
        const sev = e.severity === "critical"
          ? "brake-sev-critical"
          : (e.severity === "recover" ? "brake-sev-recover" : (e.severity === "warn" ? "brake-sev-warn" : "brake-sev-high"));
        const cuts = (e.assets_cut || []).filter((a) => {
          if (bFilter !== "all" && a.bucket !== bFilter) return false;
          if (q && !String(a.ticker || "").toUpperCase().includes(q)) return false;
          return true;
        });
        const displayCuts = cuts.length ? cuts : (e.assets_cut || []);
        const cutsHtml = displayCuts.length
          ? `<div class="delta-chips-wrap">${displayCuts.slice(0, 8).map((a) => {
              const cls = a.delta_pct < 0 ? (a.after_pct <= 0.1 ? "delta-exit" : "delta-cut") : "delta-inc";
              return `<span class="delta-chip ${cls}"><strong>${a.ticker}</strong> ${fmtNum(a.before_pct, 1, "%")}→${fmtNum(a.after_pct, 1, "%")} (${fmtSigned(a.delta_pct, 1, "%")})</span>`;
            }).join("")}${displayCuts.length > 8 ? `<span class="delta-chip">+${displayCuts.length - 8} ตัว</span>` : ""}</div>`
          : `<span style="color:var(--text-dim);font-size:11px;">ปรับลดตามเกณฑ์พอร์ตรวม</span>`;
        return `
          <tr>
            <td><strong>${e.date}</strong></td>
            <td><span class="brake-sev-badge ${sev}">${e.badge_th}</span></td>
            <td style="font-size:11.5px;min-width:190px;">${e.trigger_metric_th || "-"}</td>
            <td style="min-width:240px;">${cutsHtml}</td>
            <td style="font-size:11.5px;min-width:190px;">
              <div>Gross: <strong>${fmtNum(e.gross_before_pct, 1, "%")}</strong> → <strong class="text-cyan">${fmtNum(e.gross_after_pct, 1, "%")}</strong></div>
              <div style="font-size:10.5px;color:var(--text-dim);">${e.destination_th || ""}</div>
            </td>
          </tr>
        `;
      }).join("") : `<tr><td colspan="5" style="text-align:center;padding:16px;color:var(--text-dim);">ไม่พบเหตุการณ์ DD Brake / Crash Stop ที่ตรงกับตัวกรอง (หมายเหตุ: กลยุทธ์นี้อาจไม่เกิดเหตุการณ์ประเภทดังกล่าวในช่วงที่เลือก)</td></tr>`}
    </tbody>
  `;
}

document.querySelectorAll("#tracker-strategy-pills .tracker-pill").forEach((btn) => {
  btn.addEventListener("click", () => {
    STATE.trackerTrackId = btn.dataset.trackId;
    renderRebalanceTracker();
  });
});

$("tracker-year-filter")?.addEventListener("change", (e) => {
  STATE.trackerYear = e.target.value;
  renderRebalanceTracker();
});

$("tracker-bucket-filter")?.addEventListener("change", (e) => {
  STATE.trackerBucket = e.target.value;
  renderRebalanceTracker();
});

$("tracker-event-filter")?.addEventListener("change", (e) => {
  STATE.trackerEventType = e.target.value;
  renderRebalanceTracker();
});

let _trackerSearchTimer = null;
$("tracker-ticker-search")?.addEventListener("input", (e) => {
  clearTimeout(_trackerSearchTimer);
  _trackerSearchTimer = setTimeout(() => {
    STATE.trackerTicker = e.target.value || "";
    const track = STATE.rebalanceTracker?.tracks?.[STATE.trackerTrackId];
    if (track) {
      renderTrackerMonthlyTable(track);
      renderTrackerBrakeTable(track);
    }
  }, 150);
});

$("btn-tracker-open-strategy")?.addEventListener("click", () => {
  const track = STATE.rebalanceTracker?.tracks?.[STATE.trackerTrackId];
  if (track?.strategy_id) {
    openStrategyModal(track.strategy_id, "how");
  }
});

// ===========================================================================
// 100% US Stock & ETF Broker Planner & DCA Calculator Controller
// ===========================================================================
window.jumpToBrokerPlanner = async (strategyKey) => {
  const factoryBtn = document.querySelector('.nav-tab[data-view="factory"]');
  if (factoryBtn && !factoryBtn.classList.contains("active")) {
    factoryBtn.click();
  }
  if (!STATE.brokerPlan) {
    await loadBrokerPlanner();
  }
  if (strategyKey && $("bp-strategy")) {
    $("bp-strategy").value = strategyKey;
    await calculateBrokerPlan();
  } else if (STATE.brokerPlan) {
    renderBrokerPlan(STATE.brokerPlan);
  }
  resizeVisibleCharts();
  setTimeout(() => {
    $("broker-planner-panel")?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, 140);
};

async function loadBrokerPlanner() {
  try {
    const meta = await apiFetch("/api/broker-planner/meta");
    STATE.brokerPlannerMeta = meta;
    if ($("bp-fx-rate") && meta.default_fx_rate && !STATE.bpFxUserEdited) {
      $("bp-fx-rate").value = meta.default_fx_rate;
    }
    if (meta.default_plan) {
      STATE.brokerPlan = meta.default_plan;
      renderBrokerPlan(meta.default_plan);
    }
  } catch (err) {
    if ($("broker-live-regime-note")) {
      $("broker-live-regime-note").innerHTML = `<span class="text-rose">โหลด Broker ETF Planner ไม่สำเร็จ: ${err.message}</span>`;
    }
  }
}

async function refreshBrokerPlannerAfterSync() {
  try {
    const meta = await apiFetch("/api/broker-planner/meta");
    STATE.brokerPlannerMeta = meta;
    if ($("bp-fx-rate") && meta.default_fx_rate && !STATE.bpFxUserEdited) {
      $("bp-fx-rate").value = meta.default_fx_rate;
    }
    await calculateBrokerPlan();
  } catch (_) {}
}

async function calculateBrokerPlan() {
  const btn = $("btn-bp-calculate");
  if (btn && !btn.dataset.origText) {
    btn.dataset.origText = btn.textContent;
  }
  if (btn) {
    btn.disabled = true;
    btn.textContent = "⏳ กำลังคำนวณ...";
  }
  try {
    const plan = await apiFetch("/api/broker-planner/calculate", {
      method: "POST",
      body: JSON.stringify({
        strategy_key: $("bp-strategy")?.value || "kelly_etf_1x",
        basis_mode: $("bp-basis")?.value || "last_active",
        btc_mode: $("bp-btc-mode")?.value || "ibit",
        currency: $("bp-currency")?.value || "THB",
        fx_rate: Number($("bp-fx-rate")?.value || 34.5),
        initial_capital: Number($("bp-initial")?.value || 0),
        monthly_dca: Number($("bp-monthly")?.value || 0),
        dca_mode: $("bp-dca-mode")?.value || "smart_rebalance",
        allow_fractional: Boolean($("bp-fractional")?.checked ?? true),
      }),
    });
    STATE.brokerPlan = plan;
    renderBrokerPlan(plan);
  } catch (err) {
    showToast(`คำนวณจัดพอร์ตไม่สำเร็จ: ${err.message}`);
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.textContent = btn.dataset.origText || "⚡ คำนวณจัดพอร์ต & DCA";
    }
  }
}

function renderBrokerPlan(plan) {
  if (!plan || !$("broker-kpi-strip")) return;
  const st = plan.stats || {};
  const isThb = plan.currency === "THB";
  const fmtMoney = (usd, thb) => `<strong>$${Number(usd || 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</strong> <span style="color:var(--text-dim);font-size:10.5px;">(฿${Number(thb || 0).toLocaleString(undefined, { maximumFractionDigits: 0 })})</span>`;

  if ($("broker-snap-chip")) {
    $("broker-snap-chip").textContent = plan.snapshot_label_th || `ณ ${plan.snapshot_date || "-"}`;
  }
  if ($("broker-etf-badge")) {
    $("broker-etf-badge").textContent = `${plan.strategy_title_th || "-"} • CAGR ${fmtNum(st.cagr_pct, 2, "%")} • Sharpe ${fmtNum(st.sharpe, 2)}`;
  }

  if ($("broker-etf-proof-banner")) {
    const cmp = plan.etf_comparison;
    if (cmp?.etf_only_1x && cmp?.cash_1x) {
      const e = cmp.etf_only_1x;
      const c = cmp.cash_1x;
      $("broker-etf-proof-banner").innerHTML = `
        <div>
          <strong>✅ พิสูจน์ Backtest บนหุ้น &amp; ETF ล้วน (USO + CPER + UUP แทน USOIL/COPPER/USDJPY):</strong>
          CAGR <strong class="text-emerald">${fmtNum(e.cagr_pct, 2, "%")}</strong> • Sharpe <strong class="text-cyan">${fmtNum(e.sharpe, 2)}</strong> • OOS ${fmtNum(e.oos_sharpe, 2)} • MaxDD <strong class="text-rose">${fmtNum(e.max_drawdown_pct, 2, "%")}</strong> • ${e.passed ? "✓ PASS 5/5 (Grade A)" : `${e.score}/5`}
        </div>
        <span style="color:var(--text-dim);">เทียบ FX/Futures เดิม: CAGR ${fmtNum(c.cagr_pct, 2, "%")} • MaxDD ${fmtNum(c.max_drawdown_pct, 2, "%")}</span>
      `;
    }
  }

  if ($("broker-live-regime-note")) {
    $("broker-live-regime-note").innerHTML = `
      <div>${plan.live_regime_note_th || ""}</div>
      ${plan.cash_scaled_note_th ? `<div class="text-amber" style="margin-top:4px;font-size:11.5px;">⚖️ ${plan.cash_scaled_note_th}</div>` : ""}
    `;
  }

  const primaryInit = isThb
    ? `฿${Number(plan.initial_thb || 0).toLocaleString()} ($${Number(plan.initial_usd || 0).toLocaleString(undefined, { maximumFractionDigits: 2 })})`
    : `$${Number(plan.initial_usd || 0).toLocaleString()} (฿${Number(plan.initial_thb || 0).toLocaleString(undefined, { maximumFractionDigits: 0 })})`;
  const primaryDca = isThb
    ? `฿${Number(plan.monthly_thb || 0).toLocaleString()} ($${Number(plan.monthly_usd || 0).toLocaleString(undefined, { maximumFractionDigits: 2 })})`
    : `$${Number(plan.monthly_usd || 0).toLocaleString()} (฿${Number(plan.monthly_thb || 0).toLocaleString(undefined, { maximumFractionDigits: 0 })})`;

  const kpis = [
    ["เงินลงทุนเริ่มต้น (ก้อนแรก)", primaryInit, `อัตราแลกเปลี่ยน ${fmtNum(plan.fx_rate, 2)} บาท/USD • กระจาย ${st.asset_count || 0} ตัว`, "text-emerald"],
    ["เงินเติมเพิ่มต่อเดือน (DCA)", primaryDca, `โหมด: ${plan.dca_mode === "smart_rebalance" ? "Smart Drift-Fill Rebalance" : "Proportional (%)"}`, "text-cyan"],
    ["ผลทดสอบย้อนหลัง (CAGR / Sharpe)", `${fmtNum(st.cagr_pct, 2, "%")} / ${fmtNum(st.sharpe, 2)}`, `MaxDD ${fmtNum(st.max_drawdown_pct, 2, "%")} • 100% Cash (ไม่กู้ Margin)`, "text-amber"],
    ["ตัวแทน Bitcoin & เศษเหลือถ้าซื้อเต็มหุ้น", `${plan.btc_mode === "none" ? "ไม่ถือ Crypto" : plan.btc_mode.toUpperCase()} • เหลือ $${fmtNum(st.whole_leftover_usd, 2)}`, plan.allow_fractional ? "เปิดใช้ Fractional Shares (ซื้อได้ครบทุกบาท)" : "โหมดซื้อเต็มจำนวนหุ้น (Whole Shares)", "text-muted"],
  ];
  $("broker-kpi-strip").innerHTML = kpis.map(([lbl, val, sub, clsTxt]) => `
    <div class="kpi-card">
      <div class="kpi-label">${lbl}</div>
      <div class="kpi-value ${clsTxt}" style="font-size:16.5px;">${val}</div>
      <div class="kpi-sub">${sub}</div>
    </div>
  `).join("");

  renderBrokerAllocChart(plan);

  if ($("broker-proj-grid")) {
    const projs = plan.projections || [];
    $("broker-proj-grid").innerHTML = projs.map((pr) => `
      <div class="broker-proj-card">
        <div style="font-weight:700;color:var(--text);margin-bottom:4px;">ระยะเวลา ${pr.years} ปี</div>
        <div style="color:var(--text-dim);">เงินต้นรวม: $${Number(pr.contributed_usd).toLocaleString()} (฿${Number(pr.contributed_thb).toLocaleString()})</div>
        <div style="margin-top:4px;">อนุรักษนิยม (${pr.conservative_rate_pct}%/ปี): <strong class="text-cyan">$${Number(pr.conservative_usd).toLocaleString()}</strong> <span style="color:var(--text-dim);">(฿${Number(pr.conservative_thb).toLocaleString()})</span></div>
        <div style="margin-top:2px;">ตามสถิติกลยุทธ์ (${pr.historical_rate_pct}%/ปี): <strong class="text-emerald">$${Number(pr.historical_usd).toLocaleString()}</strong> <span style="color:var(--text-dim);">(฿${Number(pr.historical_thb).toLocaleString()})</span></div>
      </div>
    `).join("");
  }

  if ($("broker-conv-notes")) {
    const notes = plan.conversion_notes || [];
    $("broker-conv-notes").innerHTML = notes.length
      ? `<strong>🔄 รายการแปลงอัตโนมัติในแผนนี้:</strong> ` +
        notes.map((n) => `<span class="proxy-tag">${n.from_ticker} → ${n.to_ticker}</span>`).join(" ")
      : `<strong>✓</strong> กลยุทธ์นี้ใช้หุ้น &amp; ETF สหรัฐฯ โดยตรงทั้งหมด ไม่ต้องแปลงสัญลักษณ์`;
  }

  const iRows = plan.initial_rows || [];
  if ($("broker-init-summary")) {
    $("broker-init-summary").textContent = `${iRows.length} หุ้น/ETF • รวม $${Number(plan.initial_usd || 0).toLocaleString(undefined, { maximumFractionDigits: 2 })} (฿${Number(plan.initial_thb || 0).toLocaleString(undefined, { maximumFractionDigits: 0 })})`;
  }
  if ($("broker-initial-table")) {
    $("broker-initial-table").innerHTML = `
      <thead>
        <tr>
          <th>Ticker หุ้น/ETF</th>
          <th>แทนที่จาก</th>
          <th>กลุ่มสินทรัพย์</th>
          <th class="num">สัดส่วน %</th>
          <th class="num">ราคาล่าสุด ($)</th>
          <th class="num">เงินก้อนแรก ($ / ฿)</th>
          <th class="num">${plan.allow_fractional ? "จำนวนหุ้น (Fractional)" : "จำนวนหุ้นเต็ม (Whole)"}</th>
        </tr>
      </thead>
      <tbody>
        ${iRows.map((r) => `
          <tr>
            <td><strong>${r.broker_ticker}</strong>${r.was_converted ? `<span class="proxy-tag">ETF Proxy</span>` : ""}</td>
            <td style="font-size:11px;color:var(--text-dim);">${(r.orig_tickers || []).join(", ")}</td>
            <td><span class="bucket-mini-chip" style="border-color:${r.color};color:${r.color};">${r.bucket_label_th}</span></td>
            <td class="num"><strong>${fmtNum(r.weight_pct, 1, "%")}</strong></td>
            <td class="num">$${fmtNum(r.price_usd, 2)}</td>
            <td class="num">${fmtMoney(r.amount_usd, r.amount_thb)}</td>
            <td class="num">
              ${plan.allow_fractional
                ? `<strong class="text-cyan">${fmtNum(r.exact_shares, 3)} หุ้น</strong> <span style="font-size:10.5px;color:var(--text-dim);">(เต็ม ${r.whole_shares})</span>`
                : `<strong class="text-cyan">${r.whole_shares} หุ้น</strong> <span style="font-size:10.5px;color:var(--text-dim);">(เหลือ $${fmtNum(r.leftover_usd, 2)})</span>`
              }
            </td>
          </tr>
        `).join("")}
      </tbody>
    `;
  }

  const mRows = plan.monthly_rows || [];
  if ($("broker-dca-summary")) {
    $("broker-dca-summary").textContent = `เติมเดือนละ $${Number(plan.monthly_usd || 0).toLocaleString(undefined, { maximumFractionDigits: 2 })} (฿${Number(plan.monthly_thb || 0).toLocaleString(undefined, { maximumFractionDigits: 0 })})`;
  }
  if ($("broker-monthly-table")) {
    $("broker-monthly-table").innerHTML = `
      <thead>
        <tr>
          <th>Ticker หุ้น/ETF</th>
          <th class="num">เป้าหมาย %</th>
          <th class="num">เติมแบบสัดส่วนคงที่ ($ / ฿)</th>
          <th class="num">เติมแบบ Smart Drift-Fill ($ / ฿)</th>
          <th class="num">จำนวนหุ้นที่แนะนำซื้อ/เดือน</th>
          <th>คำแนะนำปรับสมดุล</th>
        </tr>
      </thead>
      <tbody>
        ${mRows.map((r) => {
          const recShares = plan.dca_mode === "smart_rebalance"
            ? (plan.allow_fractional ? r.smart_exact_shares : r.smart_whole_shares)
            : (plan.allow_fractional ? r.prop_exact_shares : r.prop_whole_shares);
          return `
            <tr>
              <td><strong>${r.broker_ticker}</strong></td>
              <td class="num">${fmtNum(r.weight_pct, 1, "%")}</td>
              <td class="num">${fmtMoney(r.prop_usd, r.prop_thb)}</td>
              <td class="num">${fmtMoney(r.smart_usd, r.smart_thb)}</td>
              <td class="num"><strong class="text-emerald">${plan.allow_fractional ? fmtNum(recShares, 3) : recShares} หุ้น</strong></td>
              <td style="font-size:11.5px;color:var(--text-muted);">${r.drift_action_th}</td>
            </tr>
          `;
        }).join("")}
      </tbody>
    `;
  }

  const pRows = plan.proxy_directory || [];
  if ($("broker-proxy-table")) {
    $("broker-proxy-table").innerHTML = `
      <thead>
        <tr>
          <th>สัญลักษณ์เดิม (Forex/CFD/Crypto)</th>
          <th>ETF หลักที่โบรคซื้อได้</th>
          <th>ทางเลือกอื่น (หุ้น / ETF)</th>
          <th>ประเภท</th>
          <th class="num">ราคา ETF ล่าสุด ($)</th>
          <th>คำอธิบาย</th>
        </tr>
      </thead>
      <tbody>
        ${pRows.map((p) => `
          <tr>
            <td><strong>${p.from_ticker}</strong></td>
            <td><span class="proxy-tag" style="margin-left:0;">${p.to_etf}</span></td>
            <td style="font-size:11.5px;color:var(--text-muted);">${p.alt_tickers}</td>
            <td style="font-size:11px;color:var(--text-dim);">${p.asset_type}</td>
            <td class="num text-cyan"><strong>${p.etf_price_usd > 0 ? `$${fmtNum(p.etf_price_usd, 2)}` : "-"}</strong></td>
            <td style="font-size:11.5px;color:var(--text-muted);">${p.name_th}</td>
          </tr>
        `).join("")}
      </tbody>
    `;
  }
}

function renderBrokerAllocChart(plan) {
  if (!$("view-factory")?.classList.contains("active")) return;
  const bs = plan?.bucket_summary || [];
  if ($("broker-bucket-note")) {
    $("broker-bucket-note").textContent = bs.map((b) => `${b.label_th.split(" ")[0]} ${fmtNum(b.weight_pct, 0, "%")}`).join(" • ");
  }
  requestAnimationFrame(() => {
    const ch = getOrCreateChart("chart-broker-alloc");
    if (!ch || !bs.length) return;
    ch.setOption({
      backgroundColor: "transparent",
      tooltip: {
        trigger: "item",
        backgroundColor: "#0f172a",
        borderColor: "#334155",
        textStyle: { color: "#e2e8f0", fontSize: 11.5 },
        formatter: (p) => `${p.name}: <strong>${Number(p.value).toFixed(1)}%</strong> ($${Number(p.data.usd || 0).toLocaleString()})`,
      },
      legend: { orient: "vertical", right: 6, top: "middle", textStyle: { color: "#cbd5e1", fontSize: 10.5 } },
      series: [
        {
          type: "pie",
          radius: ["45%", "74%"],
          center: ["34%", "50%"],
          label: { show: false },
          data: bs.map((b) => ({
            name: b.label_th,
            value: b.weight_pct,
            usd: b.initial_usd,
            itemStyle: { color: b.color },
          })),
        },
      ],
    }, true);
    ch.resize();
  });
}

$("bp-currency")?.addEventListener("change", (e) => {
  const cur = e.target.value;
  if ($("bp-cur-lbl-init")) $("bp-cur-lbl-init").textContent = cur;
  if ($("bp-cur-lbl-dca")) $("bp-cur-lbl-dca").textContent = cur;
  const fx = Number($("bp-fx-rate")?.value || 34.5);
  const initEl = $("bp-initial");
  const dcaEl = $("bp-monthly");
  if (initEl && dcaEl && fx > 1) {
    const curInit = Number(initEl.value || 0);
    const curDca = Number(dcaEl.value || 0);
    if (cur === "USD" && curInit >= 25000) {
      initEl.value = Math.round(curInit / fx);
      dcaEl.value = Math.round(curDca / fx);
    } else if (cur === "THB" && curInit > 0 && curInit <= 20000) {
      initEl.value = Math.round((curInit * fx) / 1000) * 1000;
      dcaEl.value = Math.round((curDca * fx) / 500) * 500;
    }
  }
  calculateBrokerPlan();
});

["bp-strategy", "bp-basis", "bp-btc-mode", "bp-dca-mode", "bp-fractional"].forEach((id) => {
  $(id)?.addEventListener("change", calculateBrokerPlan);
});

$("bp-fx-rate")?.addEventListener("input", () => {
  STATE.bpFxUserEdited = true;
});
$("bp-fx-rate")?.addEventListener("change", calculateBrokerPlan);

$("btn-bp-calculate")?.addEventListener("click", calculateBrokerPlan);

$("btn-bp-open-strategy")?.addEventListener("click", () => {
  const mapSid = {
    kelly_etf_1x: "apex_kelly_etf_1x",
    kelly_cash_1x: "apex_kelly_cash_1x",
    kelly_safe: "apex_kelly_safe_pass",
    kelly_hyper: "apex_kelly_hyper_compounder",
    global_btc: "global_multi_asset_btc_rot",
    clenow_11sec: "stock_clenow_11sector_adaptive",
    all_weather: "dalio_all_weather_dynamic",
  };
  const sid = mapSid[$("bp-strategy")?.value || "kelly_etf_1x"] || "apex_kelly_etf_1x";
  openStrategyModal(sid, "how");
});

// ===========================================================================
// Exness Live Trade Tracker, Entry/Exit & Leverage/Lot-Size Calculator
// ===========================================================================
function fmtExPx(val, dec) {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return "-";
  const d = Math.max(0, Number(dec ?? 2));
  return Number(val).toLocaleString(undefined, { minimumFractionDigits: d, maximumFractionDigits: d });
}

window.jumpToExnessPlanner = async (strategyId) => {
  const factoryBtn = document.querySelector('.nav-tab[data-view="factory"]');
  if (factoryBtn && !factoryBtn.classList.contains("active")) {
    factoryBtn.click();
  }
  if (strategyId && $("ex-strategy")) {
    $("ex-strategy").value = strategyId;
  }
  if (!STATE.exnessPlan) {
    await loadExnessPlanner();
    if (strategyId && $("ex-strategy")) {
      $("ex-strategy").value = strategyId;
      await calculateExnessPlan();
    }
  } else if (strategyId) {
    await calculateExnessPlan();
  } else {
    renderExnessPlanner(STATE.exnessPlan);
  }
  resizeVisibleCharts();
  setTimeout(() => {
    $("exness-trade-planner-panel")?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, 150);
};

async function loadExnessPlanner() {
  try {
    const meta = await apiFetch("/api/exness-planner/meta");
    STATE.exnessPlannerMeta = meta;
    if ($("ex-fx-rate") && meta.default_fx_rate && !STATE.exFxUserEdited) {
      $("ex-fx-rate").value = meta.default_fx_rate;
    }
    if (meta.default_plan) {
      STATE.exnessPlan = meta.default_plan;
      renderExnessPlanner(meta.default_plan);
    }
  } catch (err) {
    if ($("ex-plan-notice-banner")) {
      $("ex-plan-notice-banner").innerHTML = `<span class="text-rose">โหลดศูนย์คำนวณ Lot Exness ไม่สำเร็จ: ${err.message}</span>`;
    }
  }
}

async function refreshExnessPlannerAfterSync() {
  try {
    const meta = await apiFetch("/api/exness-planner/meta");
    STATE.exnessPlannerMeta = meta;
    if ($("ex-fx-rate") && meta.default_fx_rate && !STATE.exFxUserEdited) {
      $("ex-fx-rate").value = meta.default_fx_rate;
    }
    await calculateExnessPlan();
  } catch (_) {}
}

function toggleExnessSizingInputs() {
  const mode = $("ex-sizing-mode")?.value || "portfolio_weight";
  const expWrap = $("ex-exposure-wrap");
  const riskWrap = $("ex-risk-wrap");
  if (expWrap) expWrap.classList.toggle("hidden", mode === "risk_per_trade");
  if (riskWrap) riskWrap.classList.toggle("hidden", mode !== "risk_per_trade");
}

async function calculateExnessPlan() {
  const btn = $("btn-ex-calculate");
  if (btn && !btn.dataset.origText) {
    btn.dataset.origText = btn.textContent;
  }
  if (btn) {
    btn.disabled = true;
    btn.textContent = "⏳ กำลังคำนวณ Lot...";
  }
  try {
    const plan = await apiFetch("/api/exness-planner/calculate", {
      method: "POST",
      body: JSON.stringify({
        strategy_id: $("ex-strategy")?.value || "ai_exness_uncorr_nexus_ls",
        basis_mode: $("ex-basis")?.value || "live",
        currency: $("ex-currency")?.value || "THB",
        capital: Number($("ex-capital")?.value || 100000),
        fx_rate: Number($("ex-fx-rate")?.value || 34.5),
        account_type: $("ex-account-type")?.value || "standard",
        broker_leverage: Number($("ex-broker-lev")?.value || 200),
        sizing_mode: $("ex-sizing-mode")?.value || "portfolio_weight",
        exposure_mult: Number($("ex-exposure-mult")?.value || 1.0),
        max_risk_pct: Number($("ex-max-risk-pct")?.value || 5.0),
        sl_atr_mult: Number($("ex-sl-atr")?.value || 2.0),
        stop_out_pct: Number($("ex-stop-out-pct")?.value || 0.0),
      }),
    });
    STATE.exnessPlan = plan;
    renderExnessPlanner(plan);
  } catch (err) {
    showToast(`คำนวณ Lot Exness ไม่สำเร็จ: ${err.message}`);
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.textContent = btn.dataset.origText || "⚡ คำนวณ Lot & จุดเข้าออก";
    }
  }
}

window.switchExnessToCentAccount = () => {
  if ($("ex-account-type")) {
    $("ex-account-type").value = "cent";
    calculateExnessPlan();
  }
};

function _exTagHtml(tag) {
  const m = {
    NEW_BUY: ["เปิด BUY ใหม่", "delta-new"],
    ADD_BUY: ["เพิ่ม BUY", "delta-inc"],
    FLIP_BUY: ["กลับฝั่ง → BUY", "delta-new"],
    NEW_SELL: ["เปิด SELL ใหม่", "delta-exit"],
    ADD_SELL: ["เพิ่ม SELL", "delta-dec"],
    FLIP_SELL: ["กลับฝั่ง → SELL", "delta-exit"],
    TRIM: ["ลดสัดส่วน", "delta-dec"],
    EXIT: ["ปิดสถานะ (Flat)", "delta-cut"],
  };
  const [lbl, cls] = m[tag] || [tag, ""];
  return [lbl, cls];
}

function renderExnessHistoryTable() {
  const plan = STATE.exnessPlan;
  const tbl = $("ex-history-table");
  if (!plan || !tbl) return;
  const ledger = plan.monthly_ledger || [];
  const yrSel = $("ex-hist-year");
  if (yrSel && yrSel.dataset.forStrategy !== plan.strategy_id) {
    const years = Array.from(new Set(ledger.map((r) => r.year))).sort((a, b) => b - a);
    yrSel.innerHTML = [
      `<option value="recent_24">24 เดือนล่าสุด</option>`,
      `<option value="all">ทั้งหมด (${ledger.length} เดือน)</option>`,
      ...years.map((y) => `<option value="${y}">ปี ${y}</option>`),
    ].join("");
    yrSel.dataset.forStrategy = plan.strategy_id;
    STATE.exHistYear = "recent_24";
    yrSel.value = "recent_24";
  }

  const yrFilter = STATE.exHistYear || "recent_24";
  const q = (STATE.exHistSearch || "").trim().toUpperCase();
  let rows = ledger.slice();
  if (yrFilter === "recent_24") rows = rows.slice(0, 24);
  else if (yrFilter !== "all") rows = rows.filter((r) => String(r.year) === String(yrFilter));
  if (q) {
    rows = rows.filter((r) =>
      (r.opened_or_increased || []).some((x) => x.ticker.includes(q)) ||
      (r.closed_or_reduced || []).some((x) => x.ticker.includes(q)) ||
      (r.active_positions || []).some((x) => x.ticker.includes(q))
    );
  }

  if (!rows.length) {
    tbl.innerHTML = `<tbody><tr><td style="text-align:center;color:var(--text-dim);padding:16px;">ไม่พบประวัติเดือนที่ตรงเงื่อนไข</td></tr></tbody>`;
    return;
  }

  tbl.innerHTML = `
    <thead>
      <tr>
        <th>เดือน (วันที่)</th>
        <th class="num">Long %</th>
        <th class="num">Short %</th>
        <th class="num">Net %</th>
        <th class="num">Turnover</th>
        <th>จุดเข้า / เพิ่มสถานะ / กลับฝั่ง (Entry &amp; Flips)</th>
        <th>จุดออก / ลดสถานะ (Exits &amp; Trims)</th>
        <th>พอร์ตสิ้นเดือน (Active BUY/SELL)</th>
      </tr>
    </thead>
    <tbody>
      ${rows.slice(0, 60).map((r) => {
        const incHtml = (r.opened_or_increased || []).map((c) => {
          const [lbl, cls] = _exTagHtml(c.tag);
          return `<span class="delta-chip ${cls}">${c.ticker} ${lbl} ${fmtSigned(c.delta_pct, 1, "%")} (${c.curr_pct}%)</span>`;
        }).join("") || `<span style="color:var(--text-dim);font-size:11px;">-</span>`;
        const decHtml = (r.closed_or_reduced || []).map((c) => {
          const [lbl, cls] = _exTagHtml(c.tag);
          return `<span class="delta-chip ${cls}">${c.ticker} ${lbl} (${c.prev_pct}% → ${c.curr_pct}%)</span>`;
        }).join("") || `<span style="color:var(--text-dim);font-size:11px;">-</span>`;
        const actHtml = (r.active_positions || []).slice(0, 5).map((a) =>
          `<span class="weight-chip ${a.direction === "BUY" ? "is-long" : "is-short"}">${a.ticker} ${a.direction} ${Math.abs(a.weight_pct).toFixed(1)}%</span>`
        ).join(" ") || `<span style="color:var(--text-dim);font-size:11px;">Flat 0%</span>`;
        return `
          <tr>
            <td style="white-space:nowrap;"><strong>${r.month}</strong><div style="font-size:10px;color:var(--text-dim);">${r.date}</div></td>
            <td class="num text-emerald">+${fmtNum(r.long_pct, 1, "%")}</td>
            <td class="num text-rose">-${fmtNum(r.short_pct, 1, "%")}</td>
            <td class="num">${fmtSigned(r.net_pct, 1, "%")}</td>
            <td class="num">${fmtNum(r.turnover_pct, 1, "%")}</td>
            <td style="min-width:210px;"><div class="delta-chips-wrap">${incHtml}</div></td>
            <td style="min-width:190px;"><div class="delta-chips-wrap">${decHtml}</div></td>
            <td style="min-width:195px;"><div class="weights-chips">${actHtml}</div></td>
          </tr>
        `;
      }).join("")}
    </tbody>
  `;
}

function renderExnessPlanner(plan) {
  if (!plan || !$("ex-kpi-strip")) return;
  const s = plan.summary || {};
  const st = plan.stats || {};
  const orders = plan.orders || [];
  const banner = $("ex-plan-notice-banner");
  const safetyCls = s.safety_level === "safe" ? "ex-safety-safe" : (s.safety_level === "high_risk" ? "ex-safety-danger" : "ex-safety-mod");

  if ($("ex-plan-safety-badge")) {
    $("ex-plan-safety-badge").className = `badge ${s.safety_level === "high_risk" ? "badge-fail" : (s.safety_level === "moderate" ? "badge-rescue" : "badge-pass")}`;
    $("ex-plan-safety-badge").textContent = `${s.safety_label_th || "-"} • Margin Level ${s.margin_level_pct !== null && s.margin_level_pct !== undefined ? fmtNum(s.margin_level_pct, 0, "%") : "∞"}`;
  }
  if ($("ex-plan-asof-chip")) {
    $("ex-plan-asof-chip").textContent = `สัญญาณ ณ ${plan.signal_date || "-"} • 1 USD = ฿${fmtNum(plan.fx_rate, 2)} • ${plan.account_type === "cent" ? "Cent" : "Standard"} 1:${plan.broker_leverage}`;
  }
  if (banner) {
    banner.className = `broker-proof-banner ${safetyCls}`;
    banner.innerHTML = `
      <div>${s.notice_th || "-"}</div>
      ${s.suggest_cent_account ? `<button type="button" class="btn btn-outline btn-xs" onclick="switchExnessToCentAccount()">⚡ สลับเป็นบัญชี Standard Cent (×100 Lots)</button>` : ""}
    `;
  }
  if ($("ex-exit-rule-text")) {
    $("ex-exit-rule-text").textContent = `กฎจุดออกของกลยุทธ์: ${plan.exit_rule_th || "-"} • รอบปรับพอร์ต: ${plan.rebalance_freq_th || "-"}`;
  }

  const kpis = [
    [
      `เงินทุนพอร์ต (${plan.account_type === "cent" ? "Standard Cent" : "Standard / Raw"})`,
      `฿${Number(plan.equity_thb || 0).toLocaleString()} ($${Number(plan.equity_usd || 0).toLocaleString()})`,
      `${plan.strategy_name_en} • CAGR ${fmtNum(st.cagr_pct, 1, "%")} • Sharpe ${fmtNum(st.sharpe, 2)}`,
      "text-cyan",
    ],
    [
      "ขนาดคำสั่งเปิด & Margin ที่ใช้",
      `${fmtNum(s.total_lots, 2, " Lots")} (${s.active_orders_count}/${s.signal_legs_count} ขา)`,
      `ใช้ Margin ฿${Number(s.total_margin_thb || 0).toLocaleString()} ($${fmtNum(s.total_margin_usd, 2)}) • เหลือ Free $${fmtNum(s.free_margin_usd, 2)}`,
      "text-emerald",
    ],
    [
      "Leverage จริงของพอร์ต vs โบรค",
      `${fmtNum(s.effective_portfolio_leverage, 2, "x")} Effective (ตั้ง ${plan.broker_leverage}x)`,
      `Long $${Number(s.long_notional_usd || 0).toLocaleString()} • Short $${Number(s.short_notional_usd || 0).toLocaleString()}`,
      "text-amber",
    ],
    [
      "ความเสี่ยงรวมหากโดน Stop-Loss ทุกขา",
      `-${fmtNum(s.total_sl_risk_pct, 2, "%")} พอร์ต (-฿${Number(s.total_sl_risk_thb || 0).toLocaleString()})`,
      `SL รวม -$${fmtNum(s.total_sl_risk_usd, 2)} • Margin Level ${s.margin_level_pct !== null && s.margin_level_pct !== undefined ? fmtNum(s.margin_level_pct, 0, "%") : "∞"}`,
      Number(s.total_sl_risk_pct || 0) > 15 ? "text-rose" : "text-indigo",
    ],
  ];
  $("ex-kpi-strip").innerHTML = kpis.map(([lbl, val, sub, cls]) => `
    <div class="kpi-card">
      <div class="kpi-label">${lbl}</div>
      <div class="kpi-value ${cls}" style="font-size:17px;">${val}</div>
      <div class="kpi-sub">${sub}</div>
    </div>
  `).join("");

  if ($("ex-orders-summary-chip")) {
    $("ex-orders-summary-chip").textContent = `${s.active_orders_count} Orders เปิดได้ • ข้าม ${s.skipped_below_min || 0} ขา (< 0.01 Lot)`;
  }
  if (typeof renderExnessMarginStress === "function") {
    renderExnessMarginStress(plan.margin_stress || null, `กลยุทธ์เดี่ยว: ${plan.strategy_name_en || plan.strategy_id}`);
  }

  if ($("ex-orders-table")) {
    if (!orders.length) {
      $("ex-orders-table").innerHTML = `<tbody><tr><td style="text-align:center;color:var(--text-dim);padding:18px;">สัญญาณวันนี้พักเงินสด (Flat 0%) — ลองเลือก "สัญญาณ Active ล่าสุด (Fallback)" เพื่อดูตัวอย่างระดับ Lot</td></tr></tbody>`;
    } else {
      $("ex-orders-table").innerHTML = `
        <thead>
          <tr>
            <th>ทิศทาง</th>
            <th>สินทรัพย์ (Exness)</th>
            <th class="num">น้ำหนัก</th>
            <th class="num">ขนาด Lot แนะนำ</th>
            <th class="num">จุดเข้า (Market / Pullback)</th>
            <th class="num">Stop-Loss (SL)</th>
            <th class="num">จุดออก TP1 / TP2</th>
            <th class="num">Trailing Exit</th>
            <th class="num">Margin ใช้ (Lev)</th>
            <th class="num">เสี่ยงโดน SL (Pip$)</th>
          </tr>
        </thead>
        <tbody>
          ${orders.map((o) => {
            const isBuy = o.direction === "BUY";
            const lotBadge = o.below_min_lot
              ? `<span class="lot-pill is-skipped">0.00 Lot</span><div style="font-size:10px;color:var(--amber);">~${fmtNum(o.exact_lots, 4)} (Cent: ${fmtNum(o.cent_equiv_lots, 2)})</div>`
              : `<span class="lot-pill">${fmtNum(o.recommended_lots, 2)} Lots</span><div style="font-size:10px;color:var(--text-dim);">Notional $${Number(o.actual_notional_usd || 0).toLocaleString()}</div>`;
            return `
              <tr>
                <td>
                  <span class="${isBuy ? "dir-badge-buy" : "dir-badge-sell"}">${isBuy ? "▲ BUY" : "▼ SELL"}</span>
                  <div style="font-size:10px;color:var(--text-dim);margin-top:2px;">เปิดมา ${o.holding_days} วัน (${o.since_date})</div>
                </td>
                <td>
                  <strong>${o.ticker}</strong>
                  <div style="font-size:10.5px;color:var(--text-dim);">${o.name_th} • PnL สัญญาณ ${fmtSigned(o.unrealized_pnl_pct, 1, "%")}</div>
                </td>
                <td class="num"><strong>${fmtSigned(o.weight_pct, 1, "%")}</strong><div style="font-size:10px;color:var(--text-dim);">RSI ${o.rsi_14}</div></td>
                <td class="num">${lotBadge}</td>
                <td class="num">
                  <strong>${fmtExPx(o.current_px, o.decimals)}</strong>
                  <div style="font-size:10px;color:var(--cyan);">Limit: ${fmtExPx(o.entry_limit_px, o.decimals)}</div>
                </td>
                <td class="num text-rose">
                  <strong>${fmtExPx(o.stop_loss_px, o.decimals)}</strong>
                  <div style="font-size:10px;color:var(--text-dim);">ATR ${fmtExPx(o.atr_20, o.decimals)} (${o.atr_pct}%)</div>
                </td>
                <td class="num text-emerald">
                  <strong>TP1: ${fmtExPx(o.tp1_px, o.decimals)}</strong> (+$${fmtNum(o.tp1_profit_usd, 1)})
                  <div style="font-size:10px;color:var(--text-muted);">TP2: ${fmtExPx(o.tp2_px, o.decimals)} (+$${fmtNum(o.tp2_profit_usd, 1)})</div>
                </td>
                <td class="num">
                  <strong>${fmtExPx(o.trailing_exit_px, o.decimals)}</strong>
                  <div style="font-size:10px;color:var(--text-dim);">${o.trailing_note_th}</div>
                </td>
                <td class="num">
                  <strong>฿${Number(o.margin_thb || 0).toLocaleString()}</strong>
                  <div style="font-size:10px;color:var(--text-dim);">$${fmtNum(o.margin_usd, 2)} • 1:${o.effective_leverage}${o.lev_capped ? " (Cap)" : ""}</div>
                </td>
                <td class="num">
                  <strong class="${o.sl_risk_pct > 5 ? "text-rose" : "text-amber"}">-${fmtNum(o.sl_risk_pct, 2, "%")} (-฿${Number(o.sl_risk_thb || 0).toLocaleString()})</strong>
                  <div style="font-size:10px;color:var(--text-dim);">-$${fmtNum(o.sl_risk_usd, 2)} • $${fmtNum(o.pip_value_usd, 2)}/pip</div>
                </td>
              </tr>
            `;
          }).join("")}
        </tbody>
      `;
    }
  }

  if ($("ex-exposure-chip")) {
    $("ex-exposure-chip").textContent = `Gross Notional $${Number(s.total_notional_usd || 0).toLocaleString()}`;
  }
  const tl = plan.timeline_chart || {};
  if ($("ex-timeline-chip")) {
    const ms = tl.months || [];
    $("ex-timeline-chip").textContent = ms.length ? `${ms[0]} → ${ms[ms.length - 1]} (${ms.length} เดือน)` : "-";
  }

  requestAnimationFrame(() => {
    const chExp = getOrCreateChart("chart-exness-exposure");
    if (chExp && orders.length) {
      chExp.setOption({
        backgroundColor: "transparent",
        tooltip: {
          trigger: "axis",
          backgroundColor: "#0f172a",
          borderColor: "#334155",
          textStyle: { color: "#e2e8f0", fontSize: 11.5 },
          formatter: (ps) => {
            const p = ps[0];
            const o = orders[p.dataIndex];
            return `${o.ticker} (${o.direction})<br/>Lot: <strong>${o.recommended_lots}</strong> • Margin: $${o.margin_usd}<br/>Notional: $${Number(o.actual_notional_usd || 0).toLocaleString()} (${fmtSigned(o.weight_pct, 1, "%")})`;
          },
        },
        grid: { left: 54, right: 16, top: 18, bottom: 32 },
        xAxis: { type: "category", data: orders.map((o) => o.ticker), axisLabel: { color: "#cbd5e1", fontSize: 10.5 } },
        yAxis: {
          type: "value",
          splitLine: { lineStyle: { color: "#1e293b" } },
          axisLabel: { color: "#94a3b8", fontSize: 10.5, formatter: (v) => `${v}%` },
        },
        series: [
          {
            type: "bar",
            barMaxWidth: 28,
            data: orders.map((o) => ({
              value: o.weight_pct,
              itemStyle: { color: o.direction === "BUY" ? "#10b981" : "#f43f5e", borderRadius: o.direction === "BUY" ? [4, 4, 0, 0] : [0, 0, 4, 4] },
            })),
          },
        ],
      }, true);
      chExp.resize();
    }

    const chTl = getOrCreateChart("chart-exness-timeline");
    if (chTl && (tl.months || []).length) {
      chTl.setOption({
        backgroundColor: "transparent",
        tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11 } },
        legend: { top: 0, textStyle: { color: "#cbd5e1", fontSize: 10.5 } },
        grid: { left: 46, right: 14, top: 32, bottom: 28 },
        xAxis: { type: "category", data: tl.months, axisLabel: { color: "#94a3b8", fontSize: 10 } },
        yAxis: { type: "value", splitLine: { lineStyle: { color: "#1e293b" } }, axisLabel: { color: "#94a3b8", fontSize: 10, formatter: (v) => `${v}%` } },
        series: [
          { name: "BUY (Long %)", type: "bar", stack: "ex", itemStyle: { color: "#10b981" }, data: tl.long_pct || [] },
          { name: "SELL (Short %)", type: "bar", stack: "ex", itemStyle: { color: "#f43f5e" }, data: tl.short_pct || [] },
          { name: "Net Exposure %", type: "line", smooth: true, symbol: "none", lineStyle: { color: "#38bdf8", width: 2 }, data: tl.net_pct || [] },
        ],
      }, true);
      chTl.resize();
    }
  });

  renderExnessHistoryTable();

  if ($("ex-specs-table")) {
    const specsList = plan.contract_specs_list || [];
    $("ex-specs-table").innerHTML = `
      <thead>
        <tr>
          <th>Symbol</th>
          <th>หมวดสินทรัพย์</th>
          <th class="num">1 Standard Lot</th>
          <th class="num">1 Cent Lot</th>
          <th class="num">Min Lot</th>
          <th class="num">Max Leverage บน Exness</th>
        </tr>
      </thead>
      <tbody>
        ${specsList.map((sp) => `
          <tr>
            <td><strong>${sp.ticker}</strong> <span style="color:var(--text-dim);font-size:11px;">${sp.name_th}</span></td>
            <td style="font-size:11.5px;color:var(--text-muted);">${sp.asset_class_th}</td>
            <td class="num">${Number(sp.contract_size).toLocaleString()} ${sp.unit_label}</td>
            <td class="num">${Number(sp.contract_size * 0.01).toLocaleString()} ${sp.unit_label}</td>
            <td class="num">${sp.min_lot} Lot</td>
            <td class="num">1 : ${sp.max_leverage}</td>
          </tr>
        `).join("")}
      </tbody>
    `;
  }
}

$("ex-currency")?.addEventListener("change", (e) => {
  const cur = e.target.value;
  if ($("ex-cur-lbl")) $("ex-cur-lbl").textContent = cur;
  const fx = Number($("ex-fx-rate")?.value || 34.5);
  const capEl = $("ex-capital");
  if (capEl && fx > 1) {
    const curVal = Number(capEl.value || 0);
    if (cur === "USD" && curVal >= 15000) {
      capEl.value = Math.round(curVal / fx);
    } else if (cur === "THB" && curVal > 0 && curVal <= 15000) {
      capEl.value = Math.round((curVal * fx) / 1000) * 1000;
    }
  }
  calculateExnessPlan();
});

$("ex-sizing-mode")?.addEventListener("change", () => {
  toggleExnessSizingInputs();
  calculateExnessPlan();
});

["ex-strategy", "ex-basis", "ex-account-type", "ex-broker-lev", "ex-sl-atr"].forEach((id) => {
  $(id)?.addEventListener("change", calculateExnessPlan);
});

$("ex-fx-rate")?.addEventListener("input", () => {
  STATE.exFxUserEdited = true;
});
$("ex-fx-rate")?.addEventListener("change", calculateExnessPlan);
$("btn-ex-calculate")?.addEventListener("click", calculateExnessPlan);

$("btn-ex-open-strategy")?.addEventListener("click", () => {
  const sid = $("ex-strategy")?.value || "ai_exness_uncorr_nexus_ls";
  openStrategyModal(sid, "how");
});

$("ex-hist-year")?.addEventListener("change", (e) => {
  STATE.exHistYear = e.target.value;
  renderExnessHistoryTable();
});
$("ex-hist-search")?.addEventListener("input", (e) => {
  STATE.exHistSearch = e.target.value;
  renderExnessHistoryTable();
});

// ===========================================================================
// Exness MetaTrader 5 (MT5) Bot Factory & MQL5 Generator Controller
// ===========================================================================
async function loadMT5BotsReport(forceRefresh = false) {
  if (!STATE.mt5BotsReport && $("mt5-mode-badge")) {
    $("mt5-mode-badge").textContent = "⏳ กำลังจำลองบอท MT5 10 สินทรัพย์...";
  }
  try {
    const rep = await apiFetch(forceRefresh ? "/api/mt5-bots/report?refresh=1" : "/api/mt5-bots/report");
    STATE.mt5BotsReport = rep;
    if (rep?.params?.risk_mode) STATE.mt5RiskMode = rep.params.risk_mode;
    renderMT5BotsDashboard();
  } catch (err) {
    if ($("mt5-mode-badge")) {
      $("mt5-mode-badge").className = "badge badge-fail";
      $("mt5-mode-badge").textContent = `โหลดบอท MT5 ไม่สำเร็จ: ${err.message}`;
    }
  }
}

window.jumpToMT5BotFactory = async (sym) => {
  if (sym) STATE.mt5SelectedAsset = String(sym).toUpperCase();
  const factoryBtn = document.querySelector('.nav-tab[data-view="factory"]');
  if (factoryBtn && !factoryBtn.classList.contains("active")) {
    factoryBtn.click();
  }
  if (!STATE.mt5BotsReport) {
    await loadMT5BotsReport();
  } else {
    renderMT5BotsDashboard();
  }
  resizeVisibleCharts();
  setTimeout(() => {
    $("mt5-bot-panel")?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, 150);
};

async function simulateMT5Bots() {
  const btn = $("btn-mt5-simulate");
  const orig = btn?.textContent || "⚡ จำลองบอท MT5 ใหม่";
  if (btn) {
    btn.disabled = true;
    btn.textContent = "⏳ กำลังคำนวณ...";
  }
  try {
    const rep = await apiFetch("/api/mt5-bots/simulate", {
      method: "POST",
      body: JSON.stringify({
        risk_mode: STATE.mt5RiskMode || "balanced",
        initial_capital: Number($("mt5-capital")?.value || 10000),
        account_type: $("mt5-account-type")?.value || "standard",
        leverage: Number($("mt5-leverage")?.value || 200),
        swap_free: ($("mt5-swap-mode")?.value || "1") === "1",
        magic_number: Number($("mt5-magic")?.value || 202600),
      }),
    });
    STATE.mt5BotsReport = rep;
    renderMT5BotsDashboard();
    showToast(`อัปเดตผลบอท Exness MT5 (${rep.active?.mode_meta?.short_th || STATE.mt5RiskMode}) เรียบร้อย`);
  } catch (err) {
    showToast(`จำลองบอท MT5 ไม่สำเร็จ: ${err.message}`);
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.textContent = orig;
    }
  }
}

function renderMT5BotsDashboard() {
  const rep = STATE.mt5BotsReport;
  if (!rep || !rep.bundles) return;
  const activeKey = rep.bundles[STATE.mt5RiskMode] ? STATE.mt5RiskMode : (rep.params?.risk_mode || "balanced");
  STATE.mt5RiskMode = activeKey;
  const bundle = rep.bundles[activeKey] || rep.active;
  if (!bundle) return;

  const rm = bundle.mode_meta || {};
  const m = bundle.master || {};
  const mc = m.mc_audit || {};

  if ($("mt5-mode-badge")) {
    $("mt5-mode-badge").className = "badge badge-pass";
    $("mt5-mode-badge").textContent = `${rm.short_th || activeKey} • 10 บอท MT5 พร้อมรัน`;
  }
  if ($("mt5-ruin-badge")) {
    const ruinOk = Number(mc.ruin_prob_pct || 0) === 0.0;
    $("mt5-ruin-badge").className = `badge ${ruinOk ? "badge-pass" : "badge-warn"}`;
    $("mt5-ruin-badge").textContent = `MC Ruin ${fmtNum(mc.ruin_prob_pct, 1, "%")} • Margin Calls ${m.total_margin_calls || 0}`;
  }
  if ($("mt5-date-badge")) {
    $("mt5-date-badge").textContent = `OHLC ถึง ${rep.as_of_date || "-"} • เลเวอเรจ 1:${rep.params?.leverage || 200}`;
  }

  // Render 3 Risk Mode Preset Cards
  const modeCardsEl = $("mt5-mode-cards");
  if (modeCardsEl) {
    const modesList = rep.risk_modes || [];
    modeCardsEl.innerHTML = modesList.map((modeMeta) => {
      const b = rep.bundles[modeMeta.id];
      const bm = b?.master || {};
      const bmc = bm.mc_audit || {};
      const isAct = modeMeta.id === activeKey;
      return `
        <button type="button" class="mt5-mode-card ${isAct ? "active" : ""}" data-mt5-mode="${_mpEscHtml(modeMeta.id)}">
          <div class="mt5-mode-title">${_mpEscHtml(modeMeta.label_th)}</div>
          <div class="mt5-mode-stats">
            <span>CAGR ${fmtNum(bm.full?.cagr_pct, 1, "%")}</span>
            <span>Sharpe ${fmtNum(bm.full?.sharpe, 2)}</span>
            <span class="text-rose">MaxDD ${fmtNum(bm.full?.max_drawdown_pct, 1, "%")}</span>
            <span class="text-emerald">Ruin ${fmtNum(bmc.ruin_prob_pct, 1, "%")}</span>
          </div>
          <div class="mt5-mode-desc">${_mpEscHtml(modeMeta.desc_th)}</div>
        </button>
      `;
    }).join("");
  }

  // Master Portfolio KPI Strip
  const kpiEl = $("mt5-kpi-grid");
  if (kpiEl) {
    const cap = Number(rep.params?.initial_capital || 10000);
    const finEq = Number(m.final_equity_usd || cap);
    const cards = [
      ["พอร์ตรวม 10 บอท (CAGR / เติบโต)", `${fmtNum(m.full?.cagr_pct, 2, "%")}`, `จาก $${cap.toLocaleString()} → $${Math.round(finEq).toLocaleString()} (${(finEq / Math.max(cap, 1)).toFixed(1)}x)`, "text-emerald"],
      ["Sharpe / OOS Sharpe (2020+)", `${fmtNum(m.full?.sharpe, 2)} / ${fmtNum(m.oos?.sharpe, 2)}`, `Sortino ${fmtNum(m.full?.sortino, 2)} • Calmar ${fmtNum(m.full?.calmar, 2)}`, "text-cyan"],
      ["Max Drawdown & Monte Carlo P99", `${fmtNum(m.full?.max_drawdown_pct, 2, "%")}`, `1,000 Paths 3Y P99 DD: ${fmtNum(mc.p99_max_dd_pct, 1, "%")} • Ruin: ${fmtNum(mc.ruin_prob_pct, 1, "%")}`, "text-rose"],
      ["ความปลอดภัยพอร์ต (Min Margin Level)", `${Number(m.min_margin_level_pct || 0).toLocaleString()}%`, `Margin Calls: ${m.total_margin_calls || 0} ครั้ง • โอกาสกำไร 3 ปี: ${fmtNum(mc.prob_profit_3y_pct, 1, "%")}`, "text-emerald"],
      ["สัญญาณสดวันนี้ & Margin ใช้จริง", `${m.active_signals || 0} / 10 บอทเปิดอยู่`, `Margin $${fmtNum(m.total_live_margin_usd, 1)} • Risk SL รวม $${fmtNum(m.total_live_risk_usd, 1)}`, "text-amber"],
    ];
    kpiEl.innerHTML = cards.map(([lbl, val, sub, cls]) => `
      <div class="kpi-card">
        <div class="kpi-label">${lbl}</div>
        <div class="kpi-value ${cls}" style="font-size:18px;">${val}</div>
        <div class="kpi-sub">${sub}</div>
      </div>
    `).join("");
  }

  // Ensure valid selected asset
  const order = rep.asset_order || Object.keys(bundle.assets || {});
  if (!bundle.assets?.[STATE.mt5SelectedAsset]) {
    STATE.mt5SelectedAsset = order[0] || "XAUUSD";
  }
  if ($("mt5-active-asset-chip")) {
    $("mt5-active-asset-chip").textContent = `กำลังเลือก: ${STATE.mt5SelectedAsset}`;
  }

  // Render 10-Asset Table
  const tbl = $("mt5-assets-table");
  if (tbl) {
    tbl.innerHTML = `
      <thead>
        <tr>
          <th>สินทรัพย์ Exness</th>
          <th>Tier &amp; กลยุทธ์บอท MT5</th>
          <th class="num">สัดส่วน</th>
          <th class="num">CAGR%</th>
          <th class="num">OOS CAGR%</th>
          <th class="num">Sharpe</th>
          <th class="num">OOS Sh</th>
          <th class="num">MaxDD%</th>
          <th class="num">Profit Factor</th>
          <th class="num">Win% / N</th>
          <th class="num">Min ML%</th>
          <th>สัญญาณสด &amp; Lot</th>
          <th>โค้ด</th>
        </tr>
      </thead>
      <tbody>
        ${order.map((sym) => {
          const a = bundle.assets[sym];
          if (!a) return "";
          const isAct = sym === STATE.mt5SelectedAsset;
          const tierCls = a.tier === "S" ? "mt5-tier-s" : (a.tier === "A" ? "mt5-tier-a" : "mt5-tier-b");
          const lv = a.live || {};
          const sigBadge = lv.dir_num === 1
            ? `<span class="dir-badge-buy">BUY ${lv.rec_lots}L</span>`
            : (lv.dir_num === -1 ? `<span class="dir-badge-sell">SELL ${lv.rec_lots}L</span>` : `<span style="color:var(--text-dim);font-size:11px;">FLAT</span>`);
          const symEsc = _mpEscHtml(sym);
          return `
            <tr class="mt5-asset-row ${isAct ? "active" : ""}" data-mt5-sym="${symEsc}">
              <td><strong>${symEsc}</strong><div style="font-size:10px;color:var(--text-dim);">${_mpEscHtml(a.name_th)}</div></td>
              <td>
                <span class="mt5-tier-badge ${tierCls}">${_mpEscHtml(a.tier_label_th)}</span>
                <div style="font-size:11px;margin-top:2px;">${_mpEscHtml(a.engine_name_th)}</div>
              </td>
              <td class="num">${fmtNum(a.portfolio_weight_pct, 0, "%")}</td>
              <td class="num ${a.full.cagr_pct >= 0 ? "text-emerald" : "text-rose"}"><strong>${fmtSigned(a.full.cagr_pct, 1, "%")}</strong></td>
              <td class="num ${a.oos.cagr_pct >= 0 ? "text-cyan" : "text-rose"}">${fmtSigned(a.oos.cagr_pct, 1, "%")}</td>
              <td class="num">${fmtNum(a.full.sharpe, 2)}</td>
              <td class="num">${fmtNum(a.oos.sharpe, 2)}</td>
              <td class="num text-rose">${fmtNum(a.full.max_drawdown_pct, 1, "%")}</td>
              <td class="num ${a.profit_factor >= 1.2 ? "text-emerald" : "text-amber"}"><strong>${fmtNum(a.profit_factor, 2)}</strong></td>
              <td class="num">${fmtNum(a.win_rate_pct, 1, "%")} <span style="color:var(--text-dim);font-size:10px;">(${a.total_trades})</span></td>
              <td class="num text-emerald">${Number(a.min_margin_level_pct || 0).toLocaleString()}%</td>
              <td style="white-space:nowrap;">${sigBadge}</td>
              <td><button type="button" class="btn btn-outline btn-xs" data-mt5-pick="${symEsc}">📋 โค้ด</button></td>
            </tr>
          `;
        }).join("")}
      </tbody>
    `;
  }

  renderMT5SelectedAssetDetails();
  renderMT5Charts();
  renderMT5CodeViewer();
}

function renderMT5SelectedAssetDetails() {
  const rep = STATE.mt5BotsReport;
  const bundle = rep?.bundles?.[STATE.mt5RiskMode];
  const sym = STATE.mt5SelectedAsset;
  const a = bundle?.assets?.[sym];
  if (!a) return;

  const lv = a.live || {};
  if ($("mt5-asset-detail-title")) {
    $("mt5-asset-detail-title").textContent = `🔍 เจาะลึกบอท & สัญญาณสด D1: ${sym} (${a.engine})`;
  }
  if ($("mt5-asset-signal-chip")) {
    $("mt5-asset-signal-chip").textContent = `${lv.signal} • ทุนปลายทาง $${Number(a.final_equity_usd || 0).toLocaleString()}`;
  }
  if ($("mt5-asset-rules")) {
    $("mt5-asset-rules").textContent = a.rules_th || "-";
  }
  if ($("mt5-telemetry-grid")) {
    const tCards = [
      ["ราคาปิดล่าสุด (Close[1])", `${lv.close}`, `ATR(14): ${lv.atr14} • Vol 20D: ${lv.vol20_ann_pct}%`, "text-cyan"],
      ["ขนาด Lot แนะนำ & Margin", `${lv.rec_lots} Lots`, `Margin $${lv.req_margin_usd} • Risk SL $${lv.est_risk_usd}`, "text-emerald"],
      ["Stop-Loss ป้องกันพอร์ต", `${lv.sl_px}`, `Lev แคป 1:${a.eff_leverage} • Max Consec Loss: ${a.max_consec_losses}`, "text-rose"],
    ];
    $("mt5-telemetry-grid").innerHTML = tCards.map(([lbl, val, sub, cls]) => `
      <div class="mt5-mini-box">
        <div class="mt5-mini-lbl">${lbl}</div>
        <div class="mt5-mini-val ${cls}">${val}</div>
        <div style="font-size:10px;color:var(--text-dim);">${sub}</div>
      </div>
    `).join("");
  }
  if ($("mt5-diagnostics-grid")) {
    const dCards = [
      ["Payoff Ratio / Expectancy", `${fmtNum(a.payoff_ratio, 2)}x`, `$${fmtNum(a.expectancy_usd, 2)} / ไม้ (AvgWin $${a.avg_win_usd})`],
      ["Long vs Short P&L (% ทุน)", `${fmtSigned(a.long_pnl_pct, 1, "%")} / ${fmtSigned(a.short_pnl_pct, 1, "%")}`, `ถือเฉลี่ย ${a.avg_hold_days} วัน • ตลาด ${a.time_in_market_pct}%`],
      ["เกราะ DD Brake & อินดิเคเตอร์", `${a.dd_brake_days} วันเบรก`, `RSI2=${lv.rsi2} • IBS=${lv.ibs} • 6M ROC=${lv.roc126_pct}%`],
    ];
    $("mt5-diagnostics-grid").innerHTML = dCards.map(([lbl, val, sub]) => `
      <div class="mt5-mini-box">
        <div class="mt5-mini-lbl">${lbl}</div>
        <div class="mt5-mini-val">${val}</div>
        <div style="font-size:10px;color:var(--text-dim);">${sub}</div>
      </div>
    `).join("");
  }

  // Yearly Table (switches between portfolio and selected asset via mt5ChartScope)
  const usePort = STATE.mt5ChartScope === "portfolio";
  const yRows = (usePort ? bundle.master?.yearly : a.yearly) || [];
  const mc = bundle.master?.mc_audit || {};
  if ($("mt5-yearly-scope-lbl")) {
    $("mt5-yearly-scope-lbl").textContent = usePort ? "พอร์ตรวม 10 บอท" : sym;
  }
  if ($("mt5-mc-chip")) {
    $("mt5-mc-chip").textContent = `MC 3Y Median +${fmtNum(mc.median_3y_return_pct, 0, "%")} • Ruin ${fmtNum(mc.ruin_prob_pct, 1, "%")}`;
  }
  if ($("mt5-yearly-table")) {
    $("mt5-yearly-table").innerHTML = `
      <thead><tr><th>ปี</th><th class="num">Return %</th><th class="num">Intra-Year MaxDD %</th></tr></thead>
      <tbody>
        ${yRows.slice().reverse().map((r) => `
          <tr>
            <td><strong>${r.year}</strong></td>
            <td class="num ${r.return_pct >= 0 ? "text-emerald" : "text-rose"}"><strong>${fmtSigned(r.return_pct, 2, "%")}</strong></td>
            <td class="num text-rose">${fmtNum(r.max_dd_pct, 2, "%")}</td>
          </tr>
        `).join("")}
      </tbody>
    `;
  }
}

function renderMT5Charts() {
  if (!$("view-factory")?.classList.contains("active")) return;
  const rep = STATE.mt5BotsReport;
  const bundle = rep?.bundles?.[STATE.mt5RiskMode];
  if (!bundle) return;

  const isPort = STATE.mt5ChartScope !== "asset";
  const sym = STATE.mt5SelectedAsset;
  const srcObj = isPort ? bundle.master : bundle.assets?.[sym];
  const chData = srcObj?.chart || {};

  document.querySelectorAll("#mt5-chart-scope-pills .topic-chip").forEach((b) => {
    b.classList.toggle("active", b.dataset.scope === (isPort ? "portfolio" : "asset"));
  });

  requestAnimationFrame(() => {
    const chEq = getOrCreateChart("chart-mt5-equity");
    if (chEq && (chData.dates || []).length) {
      const eqSeries = [
        {
          name: isPort ? "พอร์ตรวม 10 บอท MT5 ($)" : `${sym} Bot ($)`,
          type: "line",
          showSymbol: false,
          lineStyle: { width: 2.3, color: "#10b981" },
          areaStyle: { color: "rgba(16, 185, 129, 0.10)" },
          data: chData.equity || [],
        },
        {
          name: "Drawdown %",
          type: "line",
          yAxisIndex: 1,
          showSymbol: false,
          lineStyle: { width: 1.2, color: "#f43f5e", type: "dashed" },
          areaStyle: { color: "rgba(244, 63, 94, 0.12)" },
          data: chData.drawdown_pct || [],
        },
      ];
      if (isPort && (bundle.master?.chart?.spy_equity || []).length) {
        eqSeries.push({
          name: "S&P 500 (SPY $)",
          type: "line",
          showSymbol: false,
          lineStyle: { width: 1.5, color: "#f59e0b", type: "dotted" },
          data: bundle.master.chart.spy_equity,
        });
      }
      chEq.setOption({
        backgroundColor: "transparent",
        tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11 } },
        legend: { top: 0, textStyle: { color: "#cbd5e1", fontSize: 10.5 } },
        grid: { left: 56, right: 44, top: 32, bottom: 26 },
        xAxis: { type: "category", data: chData.dates || [], axisLabel: { color: "#94a3b8", fontSize: 9.5 } },
        yAxis: [
          { type: "value", scale: true, axisLabel: { color: "#94a3b8", fontSize: 9.5, formatter: (v) => `$${v >= 1000 ? (v / 1000).toFixed(0) + "k" : v}` }, splitLine: { lineStyle: { color: "#1e293b" } } },
          { type: "value", max: 0, axisLabel: { color: "#fda4af", fontSize: 9.5, formatter: (v) => `${v}%` }, splitLine: { show: false } },
        ],
        series: eqSeries,
      }, true);
      chEq.resize();
    }

    const chCmp = getOrCreateChart("chart-mt5-compare");
    if (chCmp) {
      const order = rep.asset_order || Object.keys(bundle.assets || {});
      chCmp.setOption({
        backgroundColor: "transparent",
        tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11 } },
        legend: { top: 0, textStyle: { color: "#cbd5e1", fontSize: 10.5 } },
        grid: { left: 42, right: 16, top: 32, bottom: 32 },
        xAxis: { type: "category", data: order, axisLabel: { color: "#cbd5e1", fontSize: 9.5, rotate: 22 } },
        yAxis: { type: "value", axisLabel: { color: "#94a3b8", fontSize: 9.5 }, splitLine: { lineStyle: { color: "#1e293b" } } },
        series: [
          { name: "Sharpe (Full)", type: "bar", data: order.map((s) => Number(bundle.assets[s]?.full?.sharpe || 0)), itemStyle: { color: "#38bdf8", borderRadius: [3, 3, 0, 0] } },
          { name: "OOS Sharpe (2020+)", type: "bar", data: order.map((s) => Number(bundle.assets[s]?.oos?.sharpe || 0)), itemStyle: { color: "#10b981", borderRadius: [3, 3, 0, 0] } },
        ],
      }, true);
      chCmp.resize();
    }
  });
}

function renderMT5CodeViewer() {
  const rep = STATE.mt5BotsReport;
  const bundle = rep?.bundles?.[STATE.mt5RiskMode];
  if (!bundle) return;
  const sym = STATE.mt5SelectedAsset || "XAUUSD";
  const a = bundle.assets?.[sym];
  const tab = STATE.mt5CodeTab || "single";

  document.querySelectorAll("#mt5-code-tabs .topic-chip").forEach((b) => {
    b.classList.toggle("active", b.dataset.ctab === tab);
  });

  let code = "";
  let fname = `AlphaVault_${sym}_MT5.mq5`;
  if (tab === "master") {
    code = bundle.master_mq5_code || "";
    fname = `AlphaVault_Exness_Master_${STATE.mt5RiskMode}.mq5`;
  } else if (tab === "set") {
    code = a?.set_code || "";
    fname = `AlphaVault_${sym}_${STATE.mt5RiskMode}.set`;
  } else {
    code = a?.mq5_code || "";
    fname = `AlphaVault_${sym}_MT5.mq5`;
  }

  if ($("mt5-code-filename")) $("mt5-code-filename").textContent = fname;
  if ($("mt5-code-output")) $("mt5-code-output").textContent = code;
}

function _mt5TriggerBlobDownload(filename, content) {
  const blob = new Blob([content], { type: "text/plain;charset=utf-8" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1500);
}

$("mt5-mode-cards")?.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-mt5-mode]");
  if (!btn) return;
  STATE.mt5RiskMode = btn.dataset.mt5Mode;
  renderMT5BotsDashboard();
});

$("mt5-assets-table")?.addEventListener("click", (e) => {
  const pickBtn = e.target.closest("[data-mt5-pick]");
  const row = e.target.closest("[data-mt5-sym]");
  const sym = pickBtn?.dataset.mt5Pick || row?.dataset.mt5Sym;
  if (!sym) return;
  STATE.mt5SelectedAsset = sym;
  renderMT5BotsDashboard();
  if (pickBtn) {
    $("mt5-code-panel")?.scrollIntoView({ behavior: "smooth", block: "start" });
  }
});

$("mt5-chart-scope-pills")?.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-scope]");
  if (!btn) return;
  STATE.mt5ChartScope = btn.dataset.scope;
  renderMT5Charts();
  renderMT5SelectedAssetDetails();
});

$("mt5-code-tabs")?.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-ctab]");
  if (!btn) return;
  STATE.mt5CodeTab = btn.dataset.ctab;
  renderMT5CodeViewer();
});

$("btn-mt5-simulate")?.addEventListener("click", simulateMT5Bots);

$("btn-mt5-copy-code")?.addEventListener("click", async () => {
  const text = $("mt5-code-output")?.textContent || "";
  if (!text) return;
  try {
    await navigator.clipboard.writeText(text);
  } catch (_) {
    const ta = document.createElement("textarea");
    ta.value = text;
    document.body.appendChild(ta);
    ta.select();
    document.execCommand("copy");
    document.body.removeChild(ta);
  }
  showToast(`คัดลอกโค้ด ${$("mt5-code-filename")?.textContent || ".mq5"} แล้ว — นำไปวางใน MetaEditor (F4 → F7) ได้เลย`);
});

$("btn-mt5-download-mq5")?.addEventListener("click", () => {
  const bundle = STATE.mt5BotsReport?.bundles?.[STATE.mt5RiskMode];
  if (!bundle) return;
  const sym = STATE.mt5SelectedAsset || "XAUUSD";
  const isMaster = STATE.mt5CodeTab === "master";
  const code = isMaster ? (bundle.master_mq5_code || "") : (bundle.assets?.[sym]?.mq5_code || "");
  const fname = isMaster ? `AlphaVault_Exness_Master_${STATE.mt5RiskMode}.mq5` : `AlphaVault_${sym}_MT5.mq5`;
  _mt5TriggerBlobDownload(fname, code);
  showToast(`ดาวน์โหลด ${fname} เรียบร้อย`);
});

$("btn-mt5-download-set")?.addEventListener("click", () => {
  const bundle = STATE.mt5BotsReport?.bundles?.[STATE.mt5RiskMode];
  const sym = STATE.mt5SelectedAsset || "XAUUSD";
  const setText = bundle?.assets?.[sym]?.set_code || "";
  if (!setText) return;
  const fname = `AlphaVault_${sym}_${STATE.mt5RiskMode}.set`;
  _mt5TriggerBlobDownload(fname, setText);
  showToast(`ดาวน์โหลด ${fname} เรียบร้อย`);
});

// ===========================================================================
// Personal Portfolio & Holdings Tracker (Spot + Exness CFD + Live P&L)
// ===========================================================================
const MP_STORAGE_KEY = "alphavault_my_portfolio_v1";
const MP_CUSTOM_PX_KEY = "alphavault_my_custom_px_v1";
const MP_PORTFOLIOS_KEY = "alphavault_my_portfolios_v1";
const MP_ACTIVE_PF_KEY = "alphavault_my_active_pf_v1";
const MP_DISMISSED_SPLITS_KEY = "alphavault_my_portfolio_dismissed_splits_v1";
const MP_SYNC_KEY_STORAGE = "alphavault_my_portfolio_sync_key_v1";
const MP_SYNC_UPDATED_KEY = "alphavault_my_portfolio_updated_at_v1";
const MP_SYNC_LAST_OK_KEY = "alphavault_my_portfolio_last_sync_ok_v1";
const MP_CLOUD_PUBLIC_ORIGIN = "https://alpha-strategy-vault.vercel.app";
const MP_ALL_ID = "__ALL__";

function _mpDefaultPortfolio() {
  return {
    portfolio_id: "pf_main",
    name: "พอร์ตหลัก",
    icon: "💼",
    color: "#a855f7",
    default_mode: "spot",
    compare_strategy: "none",
    note: "พอร์ตลงทุนหลัก",
    created_at: new Date().toISOString(),
  };
}

function _mpEnsureDefaultPortfolios() {
  if (!Array.isArray(STATE.myPortfolios) || !STATE.myPortfolios.length) {
    STATE.myPortfolios = [_mpDefaultPortfolio()];
  }
  const seen = new Set();
  const cleaned = [];
  for (const p of STATE.myPortfolios) {
    if (!p || !p.portfolio_id || seen.has(p.portfolio_id)) continue;
    seen.add(p.portfolio_id);
    cleaned.push({
      portfolio_id: String(p.portfolio_id),
      name: String(p.name || "พอร์ตของฉัน"),
      icon: String(p.icon || "💼"),
      color: String(p.color || "#a855f7"),
      default_mode: p.default_mode === "cfd" ? "cfd" : "spot",
      compare_strategy: String(p.compare_strategy || "none"),
      note: String(p.note || ""),
      created_at: String(p.created_at || new Date().toISOString()),
    });
  }
  STATE.myPortfolios = cleaned.length ? cleaned : [_mpDefaultPortfolio()];
  const validIds = new Set(STATE.myPortfolios.map((p) => p.portfolio_id));
  const fallbackId = STATE.myPortfolios[0].portfolio_id;
  if (!Array.isArray(STATE.myPortfolioTrades)) STATE.myPortfolioTrades = [];
  STATE.myPortfolioTrades = STATE.myPortfolioTrades.map((t) => ({
    ...t,
    portfolio_id: validIds.has(String(t?.portfolio_id || "")) ? String(t.portfolio_id) : fallbackId,
  }));
  if (STATE.myActivePortfolioId !== MP_ALL_ID && !validIds.has(STATE.myActivePortfolioId)) {
    STATE.myActivePortfolioId = fallbackId;
  }
}

function _mpGetPortfolioMap() {
  const m = {};
  for (const p of STATE.myPortfolios || []) m[p.portfolio_id] = p;
  return m;
}

function _mpGetPortfolio(pfId) {
  return (STATE.myPortfolios || []).find((p) => p.portfolio_id === pfId) || (STATE.myPortfolios || [])[0] || _mpDefaultPortfolio();
}

function _mpLoadLocal() {
  try {
    const pfRaw = localStorage.getItem(MP_PORTFOLIOS_KEY);
    STATE.myPortfolios = pfRaw ? JSON.parse(pfRaw) : [];
  } catch (_) {
    STATE.myPortfolios = [];
  }
  try {
    const actRaw = localStorage.getItem(MP_ACTIVE_PF_KEY);
    STATE.myActivePortfolioId = actRaw || "pf_main";
  } catch (_) {
    STATE.myActivePortfolioId = "pf_main";
  }
  try {
    const raw = localStorage.getItem(MP_STORAGE_KEY);
    STATE.myPortfolioTrades = raw ? JSON.parse(raw) : [];
    if (!Array.isArray(STATE.myPortfolioTrades)) STATE.myPortfolioTrades = [];
  } catch (_) {
    STATE.myPortfolioTrades = [];
  }
  try {
    const cpx = localStorage.getItem(MP_CUSTOM_PX_KEY);
    STATE.myPortfolioCustomPrices = cpx ? JSON.parse(cpx) : {};
    if (!STATE.myPortfolioCustomPrices || typeof STATE.myPortfolioCustomPrices !== "object") STATE.myPortfolioCustomPrices = {};
  } catch (_) {
    STATE.myPortfolioCustomPrices = {};
  }
  try {
    const dsp = localStorage.getItem(MP_DISMISSED_SPLITS_KEY);
    STATE.myPortfolioDismissedSplits = dsp ? JSON.parse(dsp) : {};
    if (!STATE.myPortfolioDismissedSplits || typeof STATE.myPortfolioDismissedSplits !== "object") STATE.myPortfolioDismissedSplits = {};
  } catch (_) {
    STATE.myPortfolioDismissedSplits = {};
  }
  try {
    STATE.myPortfolioSyncKey = String(localStorage.getItem(MP_SYNC_KEY_STORAGE) || "").trim();
    STATE.myPortfolioUpdatedAt = String(localStorage.getItem(MP_SYNC_UPDATED_KEY) || "").trim();
    STATE.myPortfolioLastSyncAt = String(localStorage.getItem(MP_SYNC_LAST_OK_KEY) || "").trim();
    if (STATE.myPortfolioSyncKey && STATE.myPortfolioLastSyncAt) {
      STATE.myPortfolioSyncStatus = "synced";
    }
  } catch (_) {}
  _mpEnsureDefaultPortfolios();
  const activePf = STATE.myActivePortfolioId !== MP_ALL_ID ? _mpGetPortfolio(STATE.myActivePortfolioId) : null;
  if (activePf?.compare_strategy) STATE.myPortfolioCompare = activePf.compare_strategy;
}

function _mpSaveLocal(opts = {}) {
  _mpEnsureDefaultPortfolios();
  const updatedAt = opts.updatedAt || (opts.skipTimestamp ? STATE.myPortfolioUpdatedAt : new Date().toISOString());
  if (!opts.skipTimestamp && updatedAt) {
    STATE.myPortfolioUpdatedAt = updatedAt;
  }
  try {
    localStorage.setItem(MP_PORTFOLIOS_KEY, JSON.stringify(STATE.myPortfolios || []));
    localStorage.setItem(MP_ACTIVE_PF_KEY, String(STATE.myActivePortfolioId || "pf_main"));
    localStorage.setItem(MP_STORAGE_KEY, JSON.stringify(STATE.myPortfolioTrades || []));
    localStorage.setItem(MP_CUSTOM_PX_KEY, JSON.stringify(STATE.myPortfolioCustomPrices || {}));
    localStorage.setItem(MP_DISMISSED_SPLITS_KEY, JSON.stringify(STATE.myPortfolioDismissedSplits || {}));
    if (STATE.myPortfolioUpdatedAt) {
      localStorage.setItem(MP_SYNC_UPDATED_KEY, STATE.myPortfolioUpdatedAt);
    }
  } catch (_) {}
  if (!opts.skipCloudPush && !STATE.mpSyncSuppressPush && STATE.myPortfolioSyncKey) {
    _mpScheduleCloudPush();
  }
}

function _mpNormalizeSyncKey(rawKey) {
  const key = String(rawKey || "").trim();
  if (key.length < 6 || key.length > 128) {
    throw new Error("รหัสเชื่อมเครื่องต้องยาว 6–128 ตัวอักษร");
  }
  if (!/^[A-Za-z0-9._-]+$/.test(key)) {
    throw new Error("รหัสเชื่อมเครื่องใช้ได้เฉพาะ A–Z, 0–9, -, _, . เท่านั้น");
  }
  return key;
}

function _mpMaskSyncKey(key) {
  const k = String(key || "").trim();
  if (!k) return "-";
  if (k.length <= 6) return `${k.slice(0, 2)}••••`;
  return `${k.slice(0, 3)}••••${k.slice(-4)}`;
}

function _mpGenerateSyncKey() {
  const alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";
  const bytes = new Uint8Array(12);
  if (window.crypto?.getRandomValues) {
    window.crypto.getRandomValues(bytes);
  } else {
    for (let i = 0; i < bytes.length; i++) bytes[i] = Math.floor(Math.random() * 256);
  }
  const chars = Array.from(bytes, (b) => alphabet[b % alphabet.length]).join("");
  return `AV-${chars.slice(0, 4)}-${chars.slice(4, 8)}-${chars.slice(8, 12)}`;
}

function _mpBuildMagicLink(key) {
  const host = String(window.location.hostname || "").toLowerCase();
  const isLocal = host === "127.0.0.1" || host === "localhost" || host === "0.0.0.0" || !window.location.origin.startsWith("http");
  const origin = isLocal ? MP_CLOUD_PUBLIC_ORIGIN : window.location.origin;
  return `${origin}/?sync=${encodeURIComponent(String(key || "").trim())}#portfolio`;
}

function _mpDetectDeviceLabel() {
  const ua = navigator.userAgent || "";
  const isMob = /Android|iPhone|iPad|iPod|Mobile/i.test(ua);
  const host = String(window.location.hostname || "");
  return `${isMob ? "Mobile" : "PC"} (${host || "web"})`;
}

function _mpCollectPayload(overrideUpdatedAt = null) {
  _mpEnsureDefaultPortfolios();
  const ts = overrideUpdatedAt || STATE.myPortfolioUpdatedAt || new Date().toISOString();
  return {
    version: 2,
    portfolios: JSON.parse(JSON.stringify(STATE.myPortfolios || [])),
    active_portfolio_id: String(STATE.myActivePortfolioId || "pf_main"),
    trades: JSON.parse(JSON.stringify(STATE.myPortfolioTrades || [])),
    custom_prices: JSON.parse(JSON.stringify(STATE.myPortfolioCustomPrices || {})),
    dismissed_splits: JSON.parse(JSON.stringify(STATE.myPortfolioDismissedSplits || {})),
    updated_at: ts,
    device_label: _mpDetectDeviceLabel(),
  };
}

function _mpIsPristineDefaultPortfolio(portfolios, trades) {
  return (
    Array.isArray(portfolios) &&
    portfolios.length === 1 &&
    portfolios[0]?.portfolio_id === "pf_main" &&
    portfolios[0]?.name === "พอร์ตหลัก" &&
    (!Array.isArray(trades) || trades.length === 0)
  );
}

function _mpMergePortfolioPayloads(localData, remoteData) {
  const lp = Array.isArray(localData?.portfolios) ? localData.portfolios : [];
  const rp = Array.isArray(remoteData?.portfolios) ? remoteData.portfolios : [];
  const lt = Array.isArray(localData?.trades) ? localData.trades : [];
  const rt = Array.isArray(remoteData?.trades) ? remoteData.trades : [];

  const localPristine = _mpIsPristineDefaultPortfolio(lp, lt);
  const pfMap = {};
  if (!localPristine) {
    for (const p of lp) {
      if (p?.portfolio_id) pfMap[p.portfolio_id] = p;
    }
  }
  for (const p of rp) {
    if (!p?.portfolio_id) continue;
    if (!pfMap[p.portfolio_id] || localPristine) {
      pfMap[p.portfolio_id] = p;
    }
  }
  const mergedPortfolios = Object.values(pfMap);
  if (!mergedPortfolios.length) mergedPortfolios.push(_mpDefaultPortfolio());

  const trMap = {};
  for (const t of lt) {
    if (t?.trade_id) trMap[t.trade_id] = t;
  }
  for (const t of rt) {
    if (!t?.trade_id) continue;
    const prev = trMap[t.trade_id];
    if (!prev) {
      trMap[t.trade_id] = t;
    } else {
      const tTs = Date.parse(t.updated_at || t.created_at || "") || 0;
      const pTs = Date.parse(prev.updated_at || prev.created_at || "") || 0;
      if (tTs >= pTs) trMap[t.trade_id] = t;
    }
  }
  const mergedTrades = Object.values(trMap);

  const mergedCustomPx = { ...(localData?.custom_prices || {}), ...(remoteData?.custom_prices || {}) };
  const mergedDismissed = { ...(localData?.dismissed_splits || {}), ...(remoteData?.dismissed_splits || {}) };
  const validPfIds = new Set(mergedPortfolios.map((p) => p.portfolio_id));
  let activePfId = remoteData?.active_portfolio_id || localData?.active_portfolio_id || mergedPortfolios[0].portfolio_id;
  if (activePfId !== MP_ALL_ID && !validPfIds.has(activePfId)) {
    activePfId = mergedPortfolios[0].portfolio_id;
  }

  return {
    version: 2,
    portfolios: mergedPortfolios,
    active_portfolio_id: activePfId,
    trades: mergedTrades,
    custom_prices: mergedCustomPx,
    dismissed_splits: mergedDismissed,
    updated_at: new Date().toISOString(),
    device_label: _mpDetectDeviceLabel(),
  };
}

async function _mpSyncLocalSqliteAll() {
  if (STATE.autoSyncStatus?.cloud_mode) return;
  try {
    for (const p of STATE.myPortfolios || []) {
      await apiFetch("/api/my-portfolio/portfolios", { method: "POST", body: JSON.stringify(p) });
    }
    await apiFetch("/api/my-portfolio/trades", { method: "DELETE" });
    for (const t of STATE.myPortfolioTrades || []) {
      await apiFetch("/api/my-portfolio/trades", { method: "POST", body: JSON.stringify(t) });
    }
  } catch (_) {}
}

async function _mpApplyRemotePayload(remoteDoc, { syncSqlite = true } = {}) {
  if (!remoteDoc || typeof remoteDoc !== "object") return;
  STATE.mpSyncSuppressPush = true;
  try {
    if (Array.isArray(remoteDoc.portfolios) && remoteDoc.portfolios.length) {
      STATE.myPortfolios = remoteDoc.portfolios;
    } else {
      STATE.myPortfolios = [_mpDefaultPortfolio()];
    }
    STATE.myPortfolioTrades = Array.isArray(remoteDoc.trades) ? remoteDoc.trades : [];
    STATE.myPortfolioCustomPrices = remoteDoc.custom_prices && typeof remoteDoc.custom_prices === "object" ? remoteDoc.custom_prices : {};
    STATE.myPortfolioDismissedSplits = remoteDoc.dismissed_splits && typeof remoteDoc.dismissed_splits === "object" ? remoteDoc.dismissed_splits : {};
    if (remoteDoc.active_portfolio_id) {
      STATE.myActivePortfolioId = remoteDoc.active_portfolio_id;
    }
    _mpEnsureDefaultPortfolios();
    const activePf = STATE.myActivePortfolioId !== MP_ALL_ID ? _mpGetPortfolio(STATE.myActivePortfolioId) : null;
    STATE.myPortfolioCompare = activePf?.compare_strategy || "none";
    const remoteTs = String(remoteDoc.updated_at || new Date().toISOString());
    _mpSaveLocal({ skipCloudPush: true, updatedAt: remoteTs });
  } finally {
    STATE.mpSyncSuppressPush = false;
  }
  if (syncSqlite) {
    await _mpSyncLocalSqliteAll();
  }
  renderMyPortfolio();
  _mpEnsureCustomTickerSplits();
}

function _mpFormatSyncClock(isoStr) {
  if (!isoStr) return "-";
  const d = new Date(isoStr);
  if (Number.isNaN(d.getTime())) return "-";
  return d.toLocaleTimeString("th-TH", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

function _mpRenderCloudSyncBar() {
  const bar = $("myport-cloud-sync-bar");
  const titleEl = $("mp-cloud-status-text");
  const subEl = $("mp-cloud-status-sub");
  const setupBtn = $("btn-mp-cloud-setup");
  const syncNowBtn = $("btn-mp-cloud-sync-now");
  const copyLinkBtn = $("btn-mp-cloud-copy-link");
  const key = String(STATE.myPortfolioSyncKey || "").trim();

  if (bar) {
    bar.classList.remove("is-synced", "is-syncing", "is-error");
    if (key) {
      if (STATE.myPortfolioSyncStatus === "syncing") bar.classList.add("is-syncing");
      else if (STATE.myPortfolioSyncStatus === "error") bar.classList.add("is-error");
      else bar.classList.add("is-synced");
    }
  }

  if (syncNowBtn) syncNowBtn.classList.toggle("hidden", !key);
  if (copyLinkBtn) copyLinkBtn.classList.toggle("hidden", !key);
  if (setupBtn) setupBtn.textContent = key ? "📱 QR / ตั้งค่าซิงก์" : "☁️ เชื่อมคอม ↔ มือถือ";

  const storageBadge = $("myport-storage-badge");
  if (storageBadge) {
    if (key) {
      storageBadge.textContent = `☁️ Cloud Sync อัตโนมัติ (${_mpMaskSyncKey(key)})`;
    } else {
      storageBadge.textContent = STATE.autoSyncStatus?.cloud_mode
        ? "เฉพาะเครื่องนี้ (ตั้งค่า Cloud Sync ด้านล่างได้)"
        : "SQLite + Browser เครื่องนี้";
    }
  }

  if (!titleEl || !subEl) return;
  if (!key) {
    titleEl.textContent = "☁️ ยังไม่เชื่อมคลาวด์ — ข้อมูลอยู่เฉพาะเครื่องนี้";
    subEl.textContent = "ตั้งรหัสเชื่อมเครื่องครั้งเดียว พอร์ตบนคอมและมือถือจะซิงก์หากันอัตโนมัติ ฟรี 100%";
    return;
  }

  const masked = _mpMaskSyncKey(key);
  const pfCnt = (STATE.myPortfolios || []).length;
  const trCnt = (STATE.myPortfolioTrades || []).length;
  if (STATE.myPortfolioSyncStatus === "syncing") {
    titleEl.textContent = `🔄 กำลังซิงก์พอร์ตกับคลาวด์... (รหัส ${masked})`;
    subEl.textContent = "กำลังรับส่งข้อมูลล่าสุดระหว่างคอม ↔ มือถือ (Vercel Private Blob)";
  } else if (STATE.myPortfolioSyncStatus === "error") {
    titleEl.textContent = `⚠️ ซิงก์คลาวด์ขัดข้องชั่วคราว (รหัส ${masked})`;
    subEl.textContent = STATE.myPortfolioSyncError || "กรุณากด 🔄 ซิงก์ตอนนี้ เพื่อลองอีกครั้ง";
  } else {
    const tStr = _mpFormatSyncClock(STATE.myPortfolioLastSyncAt || STATE.myPortfolioUpdatedAt);
    titleEl.textContent = `🟢 เชื่อมคลาวด์แล้ว • รหัส ${masked} • ซิงก์ล่าสุด ${tStr}`;
    subEl.textContent = `บันทึกและเชื่อมอัตโนมัติทุกอุปกรณ์ (${pfCnt} พอร์ต • ${trCnt} รายการ) — เปิดบนมือถือได้เลย`;
  }
}

async function _mpCloudPush({ silent = false } = {}) {
  const key = String(STATE.myPortfolioSyncKey || "").trim();
  if (!key) return false;
  STATE.myPortfolioSyncStatus = "syncing";
  STATE.myPortfolioSyncError = "";
  _mpRenderCloudSyncBar();
  try {
    if (!STATE.myPortfolioUpdatedAt) {
      STATE.myPortfolioUpdatedAt = new Date().toISOString();
      try { localStorage.setItem(MP_SYNC_UPDATED_KEY, STATE.myPortfolioUpdatedAt); } catch (_) {}
    }
    const payload = _mpCollectPayload(STATE.myPortfolioUpdatedAt);
    const res = await apiFetch("/api/my-portfolio/cloud-sync", {
      method: "POST",
      body: JSON.stringify({ sync_key: key, data: payload }),
    });
    STATE.myPortfolioSyncStatus = "synced";
    STATE.myPortfolioLastSyncAt = res?.server_saved_at || new Date().toISOString();
    try { localStorage.setItem(MP_SYNC_LAST_OK_KEY, STATE.myPortfolioLastSyncAt); } catch (_) {}
    _mpRenderCloudSyncBar();
    if (!silent) {
      showToast(`ซิงก์ขึ้นคลาวด์สำเร็จ (${res?.portfolios_count ?? STATE.myPortfolios.length} พอร์ต • ${res?.trades_count ?? STATE.myPortfolioTrades.length} รายการ)`);
    }
    return true;
  } catch (err) {
    STATE.myPortfolioSyncStatus = "error";
    STATE.myPortfolioSyncError = err.message || "Push error";
    _mpRenderCloudSyncBar();
    if (!silent) showToast(`ซิงก์ขึ้นคลาวด์ไม่สำเร็จ: ${err.message}`);
    return false;
  }
}

async function _mpCloudPull({ mode = "auto", silent = false } = {}) {
  const key = String(STATE.myPortfolioSyncKey || "").trim();
  if (!key) return false;
  STATE.mpSyncLastPullMs = Date.now();
  STATE.myPortfolioSyncStatus = "syncing";
  STATE.myPortfolioSyncError = "";
  _mpRenderCloudSyncBar();
  try {
    const res = await apiFetch(`/api/my-portfolio/cloud-sync?key=${encodeURIComponent(key)}`);
    const found = Boolean(res?.found && res?.data);
    const remoteDoc = res?.data || null;

    if (mode === "pull") {
      if (found && remoteDoc) {
        await _mpApplyRemotePayload(remoteDoc, { syncSqlite: true });
        STATE.myPortfolioSyncStatus = "synced";
        STATE.myPortfolioLastSyncAt = res?.server_saved_at || new Date().toISOString();
        try { localStorage.setItem(MP_SYNC_LAST_OK_KEY, STATE.myPortfolioLastSyncAt); } catch (_) {}
        _mpRenderCloudSyncBar();
        if (!silent) showToast(`ดึงข้อมูลพอร์ตจากคลาวด์สำเร็จ (${(remoteDoc.trades || []).length} รายการ)`);
      } else {
        STATE.myPortfolioSyncStatus = "synced";
        _mpRenderCloudSyncBar();
        if (!silent) showToast("รหัสนี้ยังไม่มีข้อมูลบนคลาวด์มาก่อน — กำลังรอรับข้อมูล");
      }
      return true;
    }

    if (mode === "merge") {
      if (found && remoteDoc) {
        const merged = _mpMergePortfolioPayloads(_mpCollectPayload(), remoteDoc);
        await _mpApplyRemotePayload(merged, { syncSqlite: true });
        await _mpCloudPush({ silent: true });
        if (!silent) showToast(`ผสานและซิงก์พอร์ตทั้ง 2 เครื่องสำเร็จ (${merged.trades.length} รายการ)`);
      } else {
        await _mpCloudPush({ silent });
      }
      return true;
    }

    // Auto timestamp comparison
    const localTs = Date.parse(STATE.myPortfolioUpdatedAt || "") || 0;
    const remoteTs = remoteDoc ? (Date.parse(remoteDoc.updated_at || "") || 0) : 0;
    const localHasData = (STATE.myPortfolioTrades || []).length > 0 || !_mpIsPristineDefaultPortfolio(STATE.myPortfolios, STATE.myPortfolioTrades);

    if (found && remoteDoc && (remoteTs > localTs + 50 || (!localHasData && (remoteDoc.trades || []).length > 0))) {
      await _mpApplyRemotePayload(remoteDoc, { syncSqlite: true });
      STATE.myPortfolioSyncStatus = "synced";
      STATE.myPortfolioLastSyncAt = res?.server_saved_at || new Date().toISOString();
      try { localStorage.setItem(MP_SYNC_LAST_OK_KEY, STATE.myPortfolioLastSyncAt); } catch (_) {}
      _mpRenderCloudSyncBar();
      if (!silent) showToast(`อัปเดตพอร์ตจากอุปกรณ์อื่นแล้ว (${(remoteDoc.trades || []).length} รายการ)`);
    } else if ((!found && localHasData) || (found && localTs > remoteTs + 50 && localHasData)) {
      await _mpCloudPush({ silent });
    } else {
      STATE.myPortfolioSyncStatus = "synced";
      STATE.myPortfolioLastSyncAt = res?.server_saved_at || STATE.myPortfolioLastSyncAt || new Date().toISOString();
      try { localStorage.setItem(MP_SYNC_LAST_OK_KEY, STATE.myPortfolioLastSyncAt); } catch (_) {}
      _mpRenderCloudSyncBar();
      if (!silent) showToast("ข้อมูลพอร์ตตรงกับคลาวด์ล่าสุดแล้ว");
    }
    return true;
  } catch (err) {
    STATE.myPortfolioSyncStatus = "error";
    STATE.myPortfolioSyncError = err.message || "Pull error";
    _mpRenderCloudSyncBar();
    if (!silent) showToast(`ซิงก์พอร์ตไม่สำเร็จ: ${err.message}`);
    return false;
  }
}

function _mpScheduleCloudPush(delayMs = 800) {
  if (!STATE.myPortfolioSyncKey || STATE.mpSyncSuppressPush) return;
  clearTimeout(STATE.mpSyncPushTimer);
  STATE.mpSyncPushTimer = setTimeout(() => {
    _mpCloudPush({ silent: true });
  }, delayMs);
}

function _mpTodayStr() {
  return new Date().toISOString().slice(0, 10);
}

async function initMyPortfolio() {
  _mpLoadLocal();
  if ($("mp-date") && !$("mp-date").value) {
    $("mp-date").value = _mpTodayStr();
  }
  _mpUpdateModeUI();

  // Check 1-Tap Magic Link (?sync=KEY) or #portfolio hash
  const urlParams = new URLSearchParams(window.location.search);
  const urlSyncRaw = (urlParams.get("sync") || "").trim();
  const wantsPortfolioTab = Boolean(urlSyncRaw) || window.location.hash === "#portfolio";
  let magicSyncMode = null;

  if (urlSyncRaw) {
    try {
      const validKey = _mpNormalizeSyncKey(urlSyncRaw);
      STATE.myPortfolioSyncKey = validKey;
      try { localStorage.setItem(MP_SYNC_KEY_STORAGE, validKey); } catch (_) {}
      const cleanUrl = `${window.location.pathname}#portfolio`;
      if (window.history?.replaceState) {
        window.history.replaceState({}, "", cleanUrl);
      }
      const hadLocalTrades = (STATE.myPortfolioTrades || []).length > 0;
      magicSyncMode = hadLocalTrades ? "merge" : "pull";
    } catch (err) {
      showToast(`ลิงก์ซิงก์ไม่ถูกต้อง: ${err.message}`);
    }
  }

  if (wantsPortfolioTab) {
    document.querySelector('.nav-tab[data-view="portfolio"]')?.click();
  }

  await loadMyPortfolioPrices();
  try {
    if (!STATE.autoSyncStatus?.cloud_mode && magicSyncMode !== "pull") {
      const res = await apiFetch("/api/my-portfolio/trades");
      const dbTrades = res?.trades || [];
      const dbPortfolios = res?.portfolios || [];
      if (dbPortfolios.length > STATE.myPortfolios.length || (dbPortfolios.length > 0 && STATE.myPortfolios.length === 1 && STATE.myPortfolios[0].portfolio_id === "pf_main" && dbPortfolios[0].name !== STATE.myPortfolios[0].name)) {
        STATE.myPortfolios = dbPortfolios;
      } else if (!STATE.myPortfolioSyncKey) {
        for (const p of STATE.myPortfolios) {
          await apiFetch("/api/my-portfolio/portfolios", { method: "POST", body: JSON.stringify(p) });
        }
      }
      if (dbTrades.length > 0 && STATE.myPortfolioTrades.length === 0) {
        STATE.myPortfolioTrades = dbTrades;
      } else if (STATE.myPortfolioTrades.length > 0 && dbTrades.length === 0 && !STATE.myPortfolioSyncKey) {
        for (const t of STATE.myPortfolioTrades) {
          await apiFetch("/api/my-portfolio/trades", { method: "POST", body: JSON.stringify(t) });
        }
      }
      _mpEnsureDefaultPortfolios();
      _mpSaveLocal({ skipCloudPush: true, skipTimestamp: true });
    }
  } catch (_) {}

  renderMyPortfolio();

  if (STATE.myPortfolioSyncKey) {
    await _mpCloudPull({
      mode: magicSyncMode || "auto",
      silent: !magicSyncMode,
    });
  }
}

async function loadMyPortfolioPrices(forceRefresh = false) {
  try {
    const data = await apiFetch(forceRefresh ? "/api/portfolio-prices?refresh=1" : "/api/portfolio-prices");
    STATE.myPortfolioPrices = data;
    const dl = $("mp-ticker-list");
    if (dl && data?.prices) {
      const syms = Object.keys(data.prices).sort();
      dl.innerHTML = syms.map((s) => `<option value="${s}">$${data.prices[s]}</option>`).join("");
    }
    if ($("mp-fx-chip") && data?.fx_usdthb) {
      $("mp-fx-chip").textContent = `1 USD = ฿${fmtNum(data.fx_usdthb, 2)} • อัปเดตราคา ${data.as_of_date || "-"}`;
    }
    if ($("myport-sync-badge")) {
      $("myport-sync-badge").textContent = `ราคาตลาด ณ ${data.as_of_date || "-"} • ${Object.keys(data.prices || {}).length} สินทรัพย์`;
    }
    renderMyPortfolio();
    _mpEnsureCustomTickerSplits();
  } catch (err) {
    if ($("myport-sync-badge")) $("myport-sync-badge").textContent = `โหลดราคาไม่สำเร็จ: ${err.message}`;
  }
}

function _mpFormatSplitRatio(ratio) {
  const r = Number(ratio || 1);
  if (!Number.isFinite(r) || r <= 0) return "1:1";
  if (Math.abs(r - Math.round(r)) < 1e-4 && r >= 1) {
    return `${Math.round(r)}:1`;
  }
  if (r < 1) {
    const inv = 1.0 / r;
    if (Math.abs(inv - Math.round(inv)) < 1e-3) {
      return `1:${Math.round(inv)} (รวมพาร์)`;
    }
    return `1:${inv.toFixed(2).replace(/\.?0+$/, "")} (รวมพาร์)`;
  }
  for (const den of [2, 3, 4, 5, 8, 10]) {
    const num = r * den;
    if (Math.abs(num - Math.round(num)) < 1e-3) {
      return `${Math.round(num)}:${den}`;
    }
  }
  return `${r.toFixed(3).replace(/\.?0+$/, "")}:1`;
}

async function _mpEnsureCustomTickerSplits() {
  const priceData = STATE.myPortfolioPrices;
  if (!priceData) return;
  if (!priceData.splits || typeof priceData.splits !== "object") priceData.splits = {};
  const needed = Array.from(new Set(
    (STATE.myPortfolioTrades || [])
      .filter((t) => String(t.mode || "spot").toLowerCase() === "spot" && t.action !== "SPLIT")
      .map((t) => String(t.ticker || "").trim().toUpperCase())
      .filter((sym) => sym && priceData.splits[sym] === undefined && !STATE.mpFetchedSplitTickers.has(sym))
  ));
  if (!needed.length) return;
  let updatedAny = false;
  for (const sym of needed.slice(0, 6)) {
    STATE.mpFetchedSplitTickers.add(sym);
    try {
      const q = await apiFetch(`/api/portfolio-prices/quote?ticker=${encodeURIComponent(sym)}`);
      if (q && Array.isArray(q.splits)) {
        priceData.splits[sym] = q.splits;
        if (q.splits.length > 0) updatedAny = true;
      }
      if (q?.price > 0 && !priceData.prices?.[sym]) {
        if (!priceData.prices) priceData.prices = {};
        priceData.prices[sym] = q.price;
        if (q.prev_close) priceData.prev_prices[sym] = q.prev_close;
        if (q.day_chg_pct !== undefined) priceData.day_chg_pct[sym] = q.day_chg_pct;
        updatedAny = true;
      }
    } catch (_) {}
  }
  if (updatedAny) renderMyPortfolio();
}

function _mpGetContractSpec(ticker) {
  const specs = STATE.myPortfolioPrices?.contract_specs || STATE.exnessPlan?.contract_specs_list?.reduce((a, r) => { a[r.ticker] = r; return a; }, {}) || {};
  return specs[String(ticker || "").toUpperCase()] || null;
}

function _mpEscHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function _mpFormatQty(val, mode = "spot") {
  const n = Number(val);
  if (!Number.isFinite(n) || n <= 0) return "";
  if (mode === "cfd") return n.toFixed(4).replace(/\.?0+$/, "");
  const decimals = n < 0.01 ? 8 : 6;
  return n.toFixed(decimals).replace(/\.?0+$/, "");
}

function _mpComputeAmountUsd({ mode, ticker, price, qty, accountType, leverage }) {
  if (price <= 0 || qty <= 0) return 0;
  if (mode === "cfd") {
    const spec = _mpGetContractSpec(ticker);
    const accMult = accountType === "cent" ? 0.01 : 1.0;
    const rawLev = Math.max(1, Number(leverage || 200));
    const maxLev = spec?.max_leverage ? Number(spec.max_leverage) : 2000;
    const effLev = Math.min(rawLev, maxLev);
    const cSize = (spec?.contract_size ? Number(spec.contract_size) : 1.0) * accMult;
    const notional = (spec?.quote_mode === "usd_base" ? cSize : cSize * price) * qty;
    return notional / effLev;
  }
  return qty * price;
}

function _mpUpdateUndoButton() {
  const btn = $("btn-mp-undo");
  if (!btn) return;
  const count = (STATE.myPortfolioUndoStack || []).length;
  btn.classList.toggle("hidden", count === 0);
  if (count > 0) {
    const last = STATE.myPortfolioUndoStack[count - 1];
    btn.textContent = `↩️ ย้อนกลับ (${count})`;
    btn.title = `ย้อนกลับ: ${last.label}`;
  }
}

function _mpPushUndo(label) {
  if (!Array.isArray(STATE.myPortfolioUndoStack)) STATE.myPortfolioUndoStack = [];
  STATE.myPortfolioUndoStack.push({
    label: String(label || "รายการล่าสุด"),
    portfolios: JSON.parse(JSON.stringify(STATE.myPortfolios || [])),
    activePortfolioId: STATE.myActivePortfolioId || "pf_main",
    trades: JSON.parse(JSON.stringify(STATE.myPortfolioTrades || [])),
    customPrices: JSON.parse(JSON.stringify(STATE.myPortfolioCustomPrices || {})),
    dismissedSplits: JSON.parse(JSON.stringify(STATE.myPortfolioDismissedSplits || {})),
  });
  if (STATE.myPortfolioUndoStack.length > 15) {
    STATE.myPortfolioUndoStack.shift();
  }
  _mpUpdateUndoButton();
}

async function undoMyPortfolioAction() {
  if (!STATE.myPortfolioUndoStack?.length) return;
  const snap = STATE.myPortfolioUndoStack.pop();
  if (Array.isArray(snap.portfolios) && snap.portfolios.length) {
    STATE.myPortfolios = snap.portfolios;
  }
  if (snap.activePortfolioId) {
    STATE.myActivePortfolioId = snap.activePortfolioId;
  }
  STATE.myPortfolioTrades = snap.trades || [];
  STATE.myPortfolioCustomPrices = snap.customPrices || {};
  if (snap.dismissedSplits) {
    STATE.myPortfolioDismissedSplits = snap.dismissedSplits;
  }
  _mpSaveLocal();
  _mpUpdateUndoButton();
  try {
    if (!STATE.autoSyncStatus?.cloud_mode) {
      for (const p of STATE.myPortfolios) {
        await apiFetch("/api/my-portfolio/portfolios", { method: "POST", body: JSON.stringify(p) });
      }
      await apiFetch("/api/my-portfolio/trades", { method: "DELETE" });
      for (const t of STATE.myPortfolioTrades) {
        await apiFetch("/api/my-portfolio/trades", { method: "POST", body: JSON.stringify(t) });
      }
    }
  } catch (_) {}
  renderMyPortfolio();
  showToast(`ย้อนกลับ "${snap.label}" เรียบร้อย`);
}

function _mpSyncModeGrid(prefix) {
  const mode = $(`${prefix}-mode`)?.value || "spot";
  const action = $(`${prefix}-action`)?.value || "BUY";
  const isSplit = action === "SPLIT";
  const cur = $(`${prefix}-input-currency`)?.value || "USD";

  document.querySelectorAll(`.${prefix}-cfd-only`).forEach((el) => el.classList.toggle("hidden", isSplit || mode !== "cfd"));
  [
    `${prefix}-mode`,
    `${prefix}-price`,
    `${prefix}-input-currency`,
    `${prefix}-amount`,
    `${prefix}-fee`,
  ].forEach((id) => {
    const box = $(id)?.closest(".field-box");
    if (box) box.classList.toggle("hidden", isSplit);
  });

  if (isSplit && $(`${prefix}-mode`) && $(`${prefix}-mode`).value !== "spot") {
    $(`${prefix}-mode`).value = "spot";
  }

  if ($(`${prefix}-cur-lbl`)) $(`${prefix}-cur-lbl`).textContent = cur;
  if ($(`${prefix}-amount-label`)) {
    $(`${prefix}-amount-label`).innerHTML = mode === "cfd"
      ? `Margin ที่วาง (<span id="${prefix}-cur-lbl">${cur}</span>)`
      : `จำนวนเงินลงทุน / มูลค่า (<span id="${prefix}-cur-lbl">${cur}</span>)`;
  }
  if ($(`${prefix}-qty-label`)) {
    $(`${prefix}-qty-label`).textContent = isSplit
      ? "อัตราแตกพาร์ (เช่น 10 = 10:1, 0.1 = รวม 1:10)"
      : (mode === "cfd" ? "ขนาด Lot (Exness Lots)" : "จำนวนหุ้น / หน่วย (Shares)");
  }
  if (prefix === "mp" && $("mp-qty")) {
    $("mp-qty").placeholder = isSplit ? "เช่น 10 (แตก 10:1) หรือ 0.2 (รวม 1:5)" : "คำนวณอัตโนมัติ หรือพิมพ์เอง";
  }
}

function _mpRecalcPair(prefix, direction) {
  const mode = $(`${prefix}-mode`)?.value || "spot";
  const px = Number($(`${prefix}-price`)?.value || 0);
  const cur = $(`${prefix}-input-currency`)?.value || "USD";
  const fx = Number(STATE.myPortfolioPrices?.fx_usdthb || 34.5);
  const sym = ($(`${prefix}-ticker`)?.value || "").trim().toUpperCase();
  const accountType = $(`${prefix}-account-type`)?.value || "standard";
  const leverage = Math.max(1, Number($(`${prefix}-leverage`)?.value || 200));

  if (direction === "fromAmount") {
    const amtRaw = Number($(`${prefix}-amount`)?.value || 0);
    const usd = cur === "THB" ? amtRaw / fx : amtRaw;
    if (px <= 0 || usd <= 0 || !$(`${prefix}-qty`)) return;
    if (mode === "cfd") {
      const spec = _mpGetContractSpec(sym);
      const accMult = accountType === "cent" ? 0.01 : 1.0;
      const maxLev = spec?.max_leverage ? Number(spec.max_leverage) : 2000;
      const effLev = Math.min(leverage, maxLev);
      const cSize = (spec?.contract_size ? Number(spec.contract_size) : 1.0) * accMult;
      const notional1 = spec?.quote_mode === "usd_base" ? cSize : cSize * px;
      const lots = (usd * effLev) / Math.max(notional1, 1e-6);
      $(`${prefix}-qty`).value = _mpFormatQty(lots, "cfd");
    } else {
      $(`${prefix}-qty`).value = _mpFormatQty(usd / px, "spot");
    }
    return;
  }

  const qty = Number($(`${prefix}-qty`)?.value || 0);
  if (px <= 0 || qty <= 0 || !$(`${prefix}-amount`)) return;
  const usd = _mpComputeAmountUsd({ mode, ticker: sym, price: px, qty, accountType, leverage });
  const out = cur === "THB" ? usd * fx : usd;
  $(`${prefix}-amount`).value = Math.round(out * 100) / 100;
}

function _mpUpdateModeUI() {
  _mpSyncModeGrid("mp");
}

function _mpRecalcFromAmount() {
  _mpRecalcPair("mp", "fromAmount");
  _mpUpdateFormPreview();
}

function _mpRecalcFromQty() {
  _mpRecalcPair("mp", "fromQty");
  _mpUpdateFormPreview();
}

function _mpUpdateFormPreview() {
  const el = $("mp-form-preview");
  if (!el) return;
  const action = $("mp-action")?.value || "BUY";
  const qty = Number($("mp-qty")?.value || 0);
  if (action === "SPLIT") {
    const sym = ($("mp-ticker")?.value || "").trim().toUpperCase() || "หุ้น";
    el.innerHTML = qty > 0
      ? `✂️ ตัวอย่างแตกพาร์ <strong>${_mpEscHtml(sym)}</strong>: อัตรา <strong>${_mpEscHtml(_mpFormatSplitRatio(qty))}</strong> (จำนวนหุ้น ×${qty}, ราคาทุนเฉลี่ย ÷${qty}, เงินต้นสุทธิคงเดิม)`
      : "กรอกอัตราแตกพาร์ (เช่น 10 สำหรับ 10:1 หรือ 0.1 สำหรับรวมพาร์ 1:10)";
    return;
  }
  const px = Number($("mp-price")?.value || 0);
  const fee = Number($("mp-fee")?.value || 0);
  const mode = $("mp-mode")?.value || "spot";
  const fx = Number(STATE.myPortfolioPrices?.fx_usdthb || 34.5);
  if (px <= 0 || qty <= 0) {
    el.textContent = "กรอกราคา + จำนวนเงิน (หรือจำนวนหน่วย/Lot) เพื่อดูมูลค่าคำนวณก่อนบันทึก";
    return;
  }
  if (mode === "cfd") {
    const sym = ($("mp-ticker")?.value || "").trim().toUpperCase();
    const spec = _mpGetContractSpec(sym);
    const accMult = ($("mp-account-type")?.value || "standard") === "cent" ? 0.01 : 1.0;
    const rawLev = Math.max(1, Number($("mp-leverage")?.value || 200));
    const effLev = spec?.max_leverage ? Math.min(rawLev, Number(spec.max_leverage)) : rawLev;
    const cSize = (spec?.contract_size ? Number(spec.contract_size) : 1.0) * accMult;
    const notional = (spec?.quote_mode === "usd_base" ? cSize : cSize * px) * qty;
    const marginUsd = notional / effLev;
    el.innerHTML = `ตัวอย่างคำสั่ง Exness: <strong>${qty} Lots</strong> • Notional <strong>$${notional.toLocaleString(undefined, { maximumFractionDigits: 2 })}</strong> • Margin ใช้จริง <strong>$${marginUsd.toFixed(2)} (฿${Math.round(marginUsd * fx).toLocaleString()})</strong> @ 1:${effLev} • ค่าคอม $${fee.toFixed(2)}`;
  } else {
    const usd = px * qty;
    el.innerHTML = `ตัวอย่างรายการ Spot: <strong>${qty} หน่วย</strong> @ <strong>$${px}</strong> = <strong>$${usd.toLocaleString(undefined, { maximumFractionDigits: 2 })} (฿${Math.round(usd * fx).toLocaleString()})</strong> • รวมค่าคอมทั้งหมด <strong>$${(usd + fee).toFixed(2)}</strong>`;
  }
}

async function fetchMyPortfolioTickerQuote(overrideTicker) {
  const sym = (overrideTicker || $("mp-ticker")?.value || "").trim().toUpperCase();
  if (!sym) return;
  const btn = $("btn-mp-fetch-quote");
  if (btn && !btn.dataset.origText) btn.dataset.origText = btn.textContent;
  if (btn) {
    btn.disabled = true;
    btn.textContent = "⏳...";
  }
  try {
    const q = await apiFetch(`/api/portfolio-prices/quote?ticker=${encodeURIComponent(sym)}`);
    if (q?.price > 0) {
      if (!STATE.myPortfolioPrices) STATE.myPortfolioPrices = { prices: {}, prev_prices: {}, day_chg_pct: {}, splits: {}, fx_usdthb: 34.5 };
      if (!STATE.myPortfolioPrices.splits) STATE.myPortfolioPrices.splits = {};
      STATE.myPortfolioPrices.prices[sym] = q.price;
      if (q.prev_close) STATE.myPortfolioPrices.prev_prices[sym] = q.prev_close;
      if (q.day_chg_pct !== undefined) STATE.myPortfolioPrices.day_chg_pct[sym] = q.day_chg_pct;
      if (Array.isArray(q.splits)) STATE.myPortfolioPrices.splits[sym] = q.splits;
      STATE.mpFetchedSplitTickers.add(sym);
      if ($("mp-price")) {
        $("mp-price").value = q.price;
        if (Number($("mp-amount")?.value || 0) > 0) _mpRecalcFromAmount();
        else if (Number($("mp-qty")?.value || 0) > 0) _mpRecalcFromQty();
      }
      if (!overrideTicker) showToast(`ดึงราคาล่าสุด ${sym} = $${q.price} (${fmtSigned(q.day_chg_pct, 2, "%")} วันนี้)`);
      renderMyPortfolio();
    }
  } catch (err) {
    if (!overrideTicker) showToast(`ไม่พบราคา ${sym}: ${err.message}`);
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.textContent = btn.dataset.origText || "🔍 ราคาล่าสุด";
    }
  }
}

function computeMyPortfolioAnalytics(trades, priceData, customPrices) {
  const prices = priceData?.prices || {};
  const chgMap = priceData?.day_chg_pct || {};
  const fx = Number(priceData?.fx_usdthb || 34.5);

  const sorted = (trades || []).slice().sort((a, b) => {
    const d = String(a.trade_date || "").localeCompare(String(b.trade_date || ""));
    if (d !== 0) return d;
    const spOrd = (a.action === "SPLIT" ? 0 : 1) - (b.action === "SPLIT" ? 0 : 1);
    if (spOrd !== 0) return spOrd;
    return String(a.created_at || "").localeCompare(String(b.created_at || ""));
  });

  const positions = {};
  const realizedByTicker = {};
  const enrichedTrades = [];
  let totalRealizedUsd = 0.0;
  let totalFeesAllUsd = 0.0;

  for (const t of sorted) {
    const pfId = String(t.portfolio_id || "pf_main");
    const sym = String(t.ticker || "").trim().toUpperCase();
    const mode = String(t.mode || "spot").toLowerCase();
    const action = String(t.action || "BUY").toUpperCase();
    const px = Number(t.price || 0);
    const qty = Number(t.qty || 0);
    const fee = Number(t.fee_usd || 0);
    const swap = Number(t.swap_usd || 0);
    const accType = String(t.account_type || "standard").toLowerCase();
    const lev = Math.max(1, Number(t.leverage || 200));

    totalFeesAllUsd += fee;
    let tradeRealized = null;

    if (mode === "cfd") {
      const spec = _mpGetContractSpec(sym);
      const accMult = accType === "cent" ? 0.01 : 1.0;
      const cSize = (spec?.contract_size ? Number(spec.contract_size) : 1.0) * accMult;
      const effLev = spec?.max_leverage ? Math.min(lev, Number(spec.max_leverage)) : lev;
      const sideTarget = action === "SHORT" ? "SHORT" : "BUY";
      const buyKey = `${pfId}:cfd:${sym}:BUY:${accType}`;
      const shortKey = `${pfId}:cfd:${sym}:SHORT:${accType}`;

      if (action === "BUY" || action === "SHORT") {
        const key = action === "SHORT" ? shortKey : buyKey;
        if (!positions[key]) {
          positions[key] = {
            key, portfolio_id: pfId, ticker: sym, mode: "cfd", side: sideTarget, account_type: accType, leverage: effLev,
            contract_eff: cSize, quote_mode: spec?.quote_mode || "usd_quote",
            qty: 0.0, weighted_px_sum: 0.0, avg_cost: 0.0, fees_open: 0.0, swaps_open: 0.0,
            first_date: t.trade_date, trades_count: 0,
          };
        }
        const pos = positions[key];
        pos.qty += qty;
        pos.weighted_px_sum += qty * px;
        pos.avg_cost = pos.qty > 0 ? pos.weighted_px_sum / pos.qty : px;
        pos.fees_open += fee;
        pos.swaps_open += swap;
        pos.leverage = effLev;
        pos.trades_count += 1;
      } else if (action === "SELL") {
        const pos = positions[buyKey]?.qty > 1e-8 ? positions[buyKey] : (positions[shortKey]?.qty > 1e-8 ? positions[shortKey] : null);
        if (pos && pos.qty > 1e-8) {
          const closeQty = Math.min(qty, pos.qty);
          const dir = pos.side === "BUY" ? 1 : -1;
          const usdPer1Pt = pos.quote_mode === "usd_base" ? (pos.contract_eff / Math.max(px, 1e-6)) : pos.contract_eff;
          const grossRealized = (px - pos.avg_cost) * dir * closeQty * usdPer1Pt;
          const feeShare = pos.fees_open * (closeQty / pos.qty);
          const swapShare = pos.swaps_open * (closeQty / pos.qty);
          tradeRealized = grossRealized - feeShare - fee - swapShare - swap;
          totalRealizedUsd += tradeRealized;
          realizedByTicker[sym] = (realizedByTicker[sym] || 0.0) + tradeRealized;
          pos.qty -= closeQty;
          pos.weighted_px_sum = pos.avg_cost * pos.qty;
          pos.fees_open = Math.max(0.0, pos.fees_open - feeShare);
          pos.swaps_open = Math.max(0.0, pos.swaps_open - swapShare);
        }
      } else if (action === "SPLIT" && qty > 0) {
        [positions[buyKey], positions[shortKey]].forEach((pos) => {
          if (pos && pos.qty > 1e-8) {
            pos.qty = pos.qty * qty;
            pos.avg_cost = pos.avg_cost / qty;
            pos.weighted_px_sum = pos.avg_cost * pos.qty;
          }
        });
      }
    } else {
      const key = `${pfId}:spot:${sym}`;
      if (!positions[key]) {
        positions[key] = {
          key, portfolio_id: pfId, ticker: sym, mode: "spot", side: "BUY",
          qty: 0.0, cost_basis_usd: 0.0, avg_cost: 0.0, fees_open: 0.0, swaps_open: 0.0,
          first_date: t.trade_date, trades_count: 0, splits_applied: [],
        };
      }
      const pos = positions[key];
      if (action === "BUY") {
        pos.qty += qty;
        pos.cost_basis_usd += qty * px;
        pos.avg_cost = pos.qty > 0 ? pos.cost_basis_usd / pos.qty : px;
        pos.fees_open += fee;
        pos.trades_count += 1;
      } else if (action === "SELL" && pos.qty > 1e-8) {
        const sellQty = Math.min(qty, pos.qty);
        const grossRealized = (px - pos.avg_cost) * sellQty;
        const feeShare = pos.fees_open * (sellQty / pos.qty);
        tradeRealized = grossRealized - feeShare - fee;
        totalRealizedUsd += tradeRealized;
        realizedByTicker[sym] = (realizedByTicker[sym] || 0.0) + tradeRealized;
        pos.qty -= sellQty;
        pos.cost_basis_usd = pos.avg_cost * pos.qty;
        pos.fees_open = Math.max(0.0, pos.fees_open - feeShare);
      } else if (action === "SPLIT" && pos.qty > 1e-8 && qty > 0) {
        pos.qty = pos.qty * qty;
        pos.avg_cost = pos.qty > 0 ? pos.cost_basis_usd / pos.qty : pos.avg_cost;
        pos.splits_applied.push({
          date: t.trade_date,
          ratio: qty,
          label: _mpFormatSplitRatio(qty),
        });
      }
    }

    enrichedTrades.push({ ...t, portfolio_id: pfId, realized_pnl_usd: tradeRealized });
  }

  const holdings = [];
  let totalMarketUsd = 0.0;
  let totalCostUsd = 0.0;
  let totalUnrealizedGrossUsd = 0.0;
  let totalUnrealizedNetUsd = 0.0;
  let totalOpenFeesUsd = 0.0;
  let totalDayChgUsd = 0.0;

  for (const pos of Object.values(positions)) {
    if (pos.qty <= 1e-7) continue;
    const sym = pos.ticker;
    const hasCustom = customPrices[sym] !== undefined && Number(customPrices[sym]) > 0;
    const curPx = hasCustom ? Number(customPrices[sym]) : (prices[sym] !== undefined ? Number(prices[sym]) : pos.avg_cost);
    const dayPct = chgMap[sym] !== undefined ? Number(chgMap[sym]) : 0.0;
    const dir = pos.side === "SHORT" ? -1 : 1;
    const priceChgPct = pos.avg_cost > 0 ? ((curPx / pos.avg_cost) - 1.0) * 100.0 * dir : 0.0;

    let costUsd = 0.0;
    let marketUsd = 0.0;
    let grossUnrUsd = 0.0;
    let notionalUsd = 0.0;
    let dayChgUsd = 0.0;

    if (pos.mode === "cfd") {
      const notionalNow = (pos.quote_mode === "usd_base" ? pos.contract_eff : pos.contract_eff * curPx) * pos.qty;
      const marginNow = notionalNow / Math.max(1, pos.leverage);
      const usdPer1Pt = pos.quote_mode === "usd_base" ? (pos.contract_eff / Math.max(curPx, 1e-6)) : pos.contract_eff;
      grossUnrUsd = (curPx - pos.avg_cost) * dir * pos.qty * usdPer1Pt;
      costUsd = marginNow;
      marketUsd = marginNow + grossUnrUsd - pos.fees_open - pos.swaps_open;
      notionalUsd = notionalNow;
      const prevPxEst = curPx / (1.0 + dayPct / 100.0);
      dayChgUsd = (curPx - prevPxEst) * dir * pos.qty * usdPer1Pt;
    } else {
      costUsd = pos.cost_basis_usd;
      marketUsd = pos.qty * curPx;
      grossUnrUsd = marketUsd - costUsd;
      notionalUsd = marketUsd;
      dayChgUsd = marketUsd - marketUsd / (1.0 + dayPct / 100.0);
    }

    const netUnrUsd = grossUnrUsd - pos.fees_open - (pos.swaps_open || 0.0);
    const netPct = costUsd > 0 ? (netUnrUsd / costUsd) * 100.0 : 0.0;

    totalCostUsd += costUsd;
    totalMarketUsd += marketUsd;
    totalUnrealizedGrossUsd += grossUnrUsd;
    totalUnrealizedNetUsd += netUnrUsd;
    totalOpenFeesUsd += pos.fees_open;
    totalDayChgUsd += dayChgUsd;

    holdings.push({
      ...pos,
      current_px: curPx,
      has_custom_px: hasCustom,
      day_chg_pct: dayPct,
      price_chg_pct: priceChgPct,
      cost_usd: costUsd,
      cost_thb: costUsd * fx,
      market_usd: marketUsd,
      market_thb: marketUsd * fx,
      notional_usd: notionalUsd,
      gross_unrealized_usd: grossUnrUsd,
      net_unrealized_usd: netUnrUsd,
      net_unrealized_thb: netUnrUsd * fx,
      net_pct: netPct,
      day_chg_usd: dayChgUsd,
      day_chg_thb: dayChgUsd * fx,
      realized_usd: realizedByTicker[sym] || 0.0,
    });
  }

  for (const h of holdings) {
    h.weight_pct = totalMarketUsd > 0 ? (Math.max(0, h.market_usd) / totalMarketUsd) * 100.0 : 0.0;
  }
  holdings.sort((a, b) => b.market_usd - a.market_usd);

  const totalNetAllPnlUsd = totalUnrealizedNetUsd + totalRealizedUsd;
  const totalUnrPct = totalCostUsd > 0 ? (totalUnrealizedNetUsd / totalCostUsd) * 100.0 : 0.0;
  const totalDayPct = (totalMarketUsd - totalDayChgUsd) > 0 ? (totalDayChgUsd / (totalMarketUsd - totalDayChgUsd)) * 100.0 : 0.0;

  return {
    fx,
    holdings,
    trades: enrichedTrades.reverse(),
    realizedByTicker,
    summary: {
      total_market_usd: totalMarketUsd,
      total_market_thb: totalMarketUsd * fx,
      total_cost_usd: totalCostUsd,
      total_cost_thb: totalCostUsd * fx,
      total_unrealized_net_usd: totalUnrealizedNetUsd,
      total_unrealized_net_thb: totalUnrealizedNetUsd * fx,
      total_unrealized_pct: totalUnrPct,
      total_realized_usd: totalRealizedUsd,
      total_realized_thb: totalRealizedUsd * fx,
      total_net_pnl_usd: totalNetAllPnlUsd,
      total_net_pnl_thb: totalNetAllPnlUsd * fx,
      total_day_chg_usd: totalDayChgUsd,
      total_day_chg_thb: totalDayChgUsd * fx,
      total_day_chg_pct: totalDayPct,
      total_fees_all_usd: totalFeesAllUsd,
      total_fees_all_thb: totalFeesAllUsd * fx,
      open_count: holdings.length,
    },
  };
}

function _mpGetCompareTargetMap(compareId) {
  if (!compareId || compareId === "none") return {};
  if (compareId === "exness_nexus") {
    const pos = STATE.exnessNexusReport?.live_positions || [];
    const m = {};
    for (const p of pos) m[String(p.ticker).toUpperCase()] = Number(p.weight_pct || 0);
    return m;
  }
  if (compareId === "all_weather") {
    const al = STATE.allWeatherReport?.allocations || [];
    const m = {};
    for (const a of al) m[String(a.ticker).toUpperCase()] = Number(a.dynamic_cash_pct || 0);
    return m;
  }
  const tr = STATE.rebalanceTracker?.tracks?.[compareId];
  const row = tr?.monthly_tracker?.monthly_ledger?.[0];
  const m = {};
  if (row?.active_holdings) {
    for (const h of row.active_holdings) m[String(h.ticker).toUpperCase()] = Number(h.weight_pct || 0);
  }
  return m;
}

function _mpRenderPortfolioControls(perPfStats, allAnalytics) {
  const portfolios = STATE.myPortfolios || [];
  const activeId = STATE.myActivePortfolioId || (portfolios[0]?.portfolio_id || "pf_main");
  const isAll = activeId === MP_ALL_ID;

  const tabsEl = $("mp-portfolio-tabs");
  if (tabsEl) {
    const allMkt = allAnalytics.summary.total_market_usd;
    const allTab = `
      <button type="button" class="mp-pf-tab ${isAll ? "active" : ""}" data-pf="${MP_ALL_ID}" style="--pf-color:#38bdf8;">
        <span>🌐 รวมทุกพอร์ต</span>
        <span class="mp-pf-val">$${Math.round(allMkt).toLocaleString()}</span>
        <span class="mp-pf-cnt">${portfolios.length} พอร์ต</span>
      </button>
    `;
    const pfTabs = portfolios.map((pf) => {
      const st = perPfStats[pf.portfolio_id] || { market_usd: 0, open_count: 0 };
      const act = !isAll && pf.portfolio_id === activeId ? "active" : "";
      const col = _mpEscHtml(pf.color || "#a855f7");
      return `
        <button type="button" class="mp-pf-tab ${act}" data-pf="${_mpEscHtml(pf.portfolio_id)}" style="--pf-color:${col};">
          <span>${_mpEscHtml(pf.icon || "💼")} ${_mpEscHtml(pf.name)}</span>
          <span class="mp-pf-val">$${Math.round(st.market_usd).toLocaleString()}</span>
          <span class="mp-pf-cnt">${st.open_count}</span>
        </button>
      `;
    }).join("");
    tabsEl.innerHTML = allTab + pfTabs;
  }

  const editBtn = $("btn-mp-edit-portfolio");
  if (editBtn) {
    editBtn.classList.toggle("hidden", isAll);
  }
  const clearBtn = $("btn-mp-clear-all");
  if (clearBtn) {
    clearBtn.textContent = isAll ? "🗑️ ล้างทุกพอร์ต" : "🗑️ ล้างพอร์ตนี้";
  }

  // Sync portfolio dropdowns in entry form & quick-edit modal
  const optsHtml = portfolios.map((pf) =>
    `<option value="${_mpEscHtml(pf.portfolio_id)}">${_mpEscHtml(pf.icon || "💼")} ${_mpEscHtml(pf.name)}</option>`
  ).join("");
  const targetDefaultPf = isAll ? (portfolios[0]?.portfolio_id || "pf_main") : activeId;
  if ($("mp-portfolio-id")) {
    const curVal = $("mp-portfolio-id").value;
    $("mp-portfolio-id").innerHTML = optsHtml;
    $("mp-portfolio-id").value = !isAll ? activeId : (portfolios.some((p) => p.portfolio_id === curVal) ? curVal : targetDefaultPf);
  }
  if ($("mpe-portfolio-id")) {
    const prevVal = $("mpe-portfolio-id").value;
    $("mpe-portfolio-id").innerHTML = optsHtml;
    if (prevVal && portfolios.some((p) => p.portfolio_id === prevVal)) {
      $("mpe-portfolio-id").value = prevVal;
    }
  }
  if ($("mp-compare-strategy")) {
    $("mp-compare-strategy").value = STATE.myPortfolioCompare || "none";
  }

  const breakdownEl = $("myport-all-breakdown");
  if (breakdownEl) {
    if (!isAll) {
      breakdownEl.classList.add("hidden");
      breakdownEl.innerHTML = "";
    } else {
      breakdownEl.classList.remove("hidden");
      const fx = allAnalytics.fx;
      breakdownEl.innerHTML = portfolios.map((pf) => {
        const st = perPfStats[pf.portfolio_id] || { market_usd: 0, cost_usd: 0, net_pnl_usd: 0, net_pct: 0, open_count: 0 };
        const sharePct = allAnalytics.summary.total_market_usd > 0
          ? (Math.max(0, st.market_usd) / allAnalytics.summary.total_market_usd) * 100.0
          : 0.0;
        const col = _mpEscHtml(pf.color || "#a855f7");
        const pnlCls = st.net_pnl_usd >= 0 ? "text-emerald" : "text-rose";
        return `
          <div class="mp-pf-summary-card" data-pf="${_mpEscHtml(pf.portfolio_id)}" style="--pf-color:${col};">
            <div class="mp-pf-card-head">
              <strong>${_mpEscHtml(pf.icon || "💼")} ${_mpEscHtml(pf.name)}</strong>
              <span class="mp-pf-share">${sharePct.toFixed(1)}% ของรวม</span>
            </div>
            <div class="mp-pf-card-val">$${st.market_usd.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })} <span class="mp-pf-thb">≈ ฿${Math.round(st.market_usd * fx).toLocaleString()}</span></div>
            <div class="mp-pf-card-sub">
              <span class="${pnlCls}">${st.net_pnl_usd >= 0 ? "+" : "-"}$${Math.abs(st.net_pnl_usd).toFixed(2)} (${fmtSigned(st.net_pct, 1, "%")})</span>
              <span>${st.open_count} สินทรัพย์</span>
            </div>
          </div>
        `;
      }).join("");
    }
  }
}

function selectMyPortfolio(portfolioId) {
  _mpEnsureDefaultPortfolios();
  const valid = portfolioId === MP_ALL_ID || STATE.myPortfolios.some((p) => p.portfolio_id === portfolioId);
  STATE.myActivePortfolioId = valid ? portfolioId : STATE.myPortfolios[0].portfolio_id;
  const activePf = STATE.myActivePortfolioId !== MP_ALL_ID ? _mpGetPortfolio(STATE.myActivePortfolioId) : null;
  if (activePf) {
    STATE.myPortfolioCompare = activePf.compare_strategy || "none";
    if ($("mp-mode") && !Number($("mp-amount")?.value || 0) && !Number($("mp-qty")?.value || 0)) {
      $("mp-mode").value = activePf.default_mode || "spot";
      _mpUpdateModeUI();
    }
  } else {
    STATE.myPortfolioCompare = "none";
  }
  _mpSaveLocal({ skipCloudPush: true, skipTimestamp: true });
  renderMyPortfolio();
}

function _mpDetectPendingSplits(viewTrades, priceData, customPrices) {
  const splitsMap = priceData?.splits || {};
  const prices = priceData?.prices || {};
  const dismissed = STATE.myPortfolioDismissedSplits || {};
  const sorted = (viewTrades || [])
    .filter((t) => String(t.mode || "spot").toLowerCase() === "spot")
    .slice()
    .sort((a, b) => {
      const d = String(a.trade_date || "").localeCompare(String(b.trade_date || ""));
      if (d !== 0) return d;
      return (a.action === "SPLIT" ? 0 : 1) - (b.action === "SPLIT" ? 0 : 1);
    });

  // Group trades by (pfId, ticker)
  const groups = {};
  for (const t of sorted) {
    const pfId = String(t.portfolio_id || "pf_main");
    const sym = String(t.ticker || "").trim().toUpperCase();
    if (!sym || !Array.isArray(splitsMap[sym]) || !splitsMap[sym].length) continue;
    const gKey = `${pfId}:${sym}`;
    if (!groups[gKey]) groups[gKey] = { pfId, sym, trades: [] };
    groups[gKey].trades.push(t);
  }

  const pending = [];
  const DAY_MS = 86400 * 1000;
  for (const g of Object.values(groups)) {
    const evs = splitsMap[g.sym] || [];
    const manualSplits = g.trades.filter((t) => String(t.action || "").toUpperCase() === "SPLIT");
    for (const [splitDate, rawRatio] of evs) {
      const ratio = Number(rawRatio || 1);
      if (!splitDate || ratio <= 0 || Math.abs(ratio - 1.0) <= 1e-4) continue;
      const disKey = `${g.pfId}:${g.sym}:${splitDate}`;
      if (dismissed[disKey]) continue;

      const spTs = Date.parse(splitDate);
      const hasSplitNear = manualSplits.some((t) => {
        const tTs = Date.parse(t.trade_date || "");
        return Number.isFinite(spTs) && Number.isFinite(tTs) && Math.abs(tTs - spTs) <= 14 * DAY_MS;
      });
      if (hasSplitNear) continue;

      // Simulate position strictly BEFORE splitDate
      let qty = 0.0;
      let costBasis = 0.0;
      let avgCost = 0.0;
      for (const t of g.trades) {
        if (String(t.trade_date || "") >= splitDate) break;
        const act = String(t.action || "").toUpperCase();
        const tq = Number(t.qty || 0);
        const tp = Number(t.price || 0);
        if (act === "BUY") {
          qty += tq;
          costBasis += tq * tp;
          avgCost = qty > 0 ? costBasis / qty : tp;
        } else if (act === "SELL" && qty > 1e-8) {
          const sq = Math.min(tq, qty);
          qty -= sq;
          costBasis = avgCost * qty;
        } else if (act === "SPLIT" && qty > 1e-8 && tq > 0) {
          qty *= tq;
          avgCost = qty > 0 ? costBasis / qty : avgCost;
        }
      }
      if (qty <= 1e-7 || avgCost <= 0) continue;

      const hasCustom = customPrices?.[g.sym] !== undefined && Number(customPrices[g.sym]) > 0;
      const curPx = hasCustom ? Number(customPrices[g.sym]) : Number(prices[g.sym] || avgCost);
      const likelyUnadjusted =
        (ratio > 1 && avgCost > curPx * Math.max(1.5, ratio * 0.35)) ||
        (ratio < 1 && curPx > avgCost * Math.max(1.5, (1.0 / ratio) * 0.35));

      pending.push({
        key: disKey,
        portfolio_id: g.pfId,
        ticker: g.sym,
        split_date: splitDate,
        ratio,
        ratio_label: _mpFormatSplitRatio(ratio),
        qty_before: qty,
        qty_after: qty * ratio,
        avg_before: avgCost,
        avg_after: avgCost / ratio,
        cost_basis: costBasis,
        current_px: curPx,
        likely_unadjusted: likelyUnadjusted,
      });
    }
  }
  return pending;
}

function renderMyPortfolioSplitAlert(pendingSplits, pfMap) {
  const el = $("myport-split-alert");
  if (!el) return;
  if (!pendingSplits || !pendingSplits.length) {
    el.classList.add("hidden");
    el.innerHTML = "";
    return;
  }
  el.classList.remove("hidden");
  const multiBtn = pendingSplits.length > 1
    ? `<button type="button" class="btn btn-primary btn-xs" data-sp-act="apply-all">✂️ ปรับแตกพาร์ทั้งหมด (${pendingSplits.length})</button>`
    : "";
  el.innerHTML = `
    <div class="mp-split-alert-head">
      <div>
        <div class="mp-split-alert-title">✂️ ตรวจพบหุ้นในพอร์ตที่ซื้อก่อนวันแตกพาร์ / รวมพาร์ (${pendingSplits.length} รายการ)</div>
        <div class="mp-split-alert-sub">ระบบจะปรับเฉพาะ <strong>จำนวนหุ้น</strong> และ <strong>ราคาทุนเฉลี่ย</strong> (เงินต้นลงทุนสุทธิคงเดิม ไม่เกิดกำไร/ขาดทุนหลอก) — หากคุณกรอกราคาหลังแตกพาร์ไว้แล้วสามารถกดข้ามได้</div>
      </div>
      ${multiBtn}
    </div>
    <div class="mp-split-alert-list">
      ${pendingSplits.map((p) => {
        const pfObj = pfMap[p.portfolio_id] || _mpGetPortfolio(p.portfolio_id);
        const pfTag = STATE.myActivePortfolioId === MP_ALL_ID
          ? ` <span class="mp-pf-badge" style="--pf-color:${_mpEscHtml(pfObj.color || "#a855f7")};">${_mpEscHtml(pfObj.icon || "💼")} ${_mpEscHtml(pfObj.name)}</span>`
          : "";
        const hintBadge = p.likely_unadjusted
          ? `<span class="badge badge-warn" style="margin-left:6px;">⚠️ ทุนเดิม ($${fmtExPx(p.avg_before, 2)}) ห่างราคาตลาด ($${fmtExPx(p.current_px, 2)}) — แนะนำปรับ</span>`
          : "";
        return `
          <div class="mp-split-alert-row">
            <div class="mp-split-alert-info">
              <strong>${_mpEscHtml(p.ticker)}</strong>${pfTag} • <span class="mp-split-badge">✂️ ${_mpEscHtml(p.ratio_label)}</span> ณ <strong>${_mpEscHtml(p.split_date)}</strong>${hintBadge}
              <div style="color:var(--text-muted);margin-top:2px;">
                จาก ${_mpFormatQty(p.qty_before, "spot")} หุ้น @ $${fmtExPx(p.avg_before, 2)} → <strong class="text-cyan">${_mpFormatQty(p.qty_after, "spot")} หุ้น @ $${fmtExPx(p.avg_after, p.avg_after < 10 ? 4 : 2)}</strong> (ทุนรวม $${p.cost_basis.toLocaleString(undefined, { maximumFractionDigits: 2 })} เท่าเดิม)
              </div>
            </div>
            <div class="mp-split-alert-actions">
              <button type="button" class="btn btn-primary btn-xs" data-sp-act="apply-one" data-pf="${_mpEscHtml(p.portfolio_id)}" data-ticker="${_mpEscHtml(p.ticker)}" data-date="${_mpEscHtml(p.split_date)}" data-ratio="${p.ratio}">✂️ ปรับตัวนี้</button>
              <button type="button" class="btn btn-ghost btn-xs" data-sp-act="dismiss-one" data-key="${_mpEscHtml(p.key)}">ข้าม (กรอกหลังแตกพาร์แล้ว)</button>
            </div>
          </div>
        `;
      }).join("")}
    </div>
  `;
}

function renderMyPortfolio() {
  _mpEnsureDefaultPortfolios();
  _mpRenderCloudSyncBar();
  const pfMap = _mpGetPortfolioMap();
  const allTrades = STATE.myPortfolioTrades || [];
  const allAnalytics = computeMyPortfolioAnalytics(allTrades, STATE.myPortfolioPrices, STATE.myPortfolioCustomPrices);

  // Per-portfolio rollup for Switcher Tabs & All-Portfolios summary cards
  const perPfStats = {};
  for (const pf of STATE.myPortfolios) {
    const pfTrades = allTrades.filter((t) => t.portfolio_id === pf.portfolio_id);
    const pfAn = computeMyPortfolioAnalytics(pfTrades, STATE.myPortfolioPrices, STATE.myPortfolioCustomPrices);
    perPfStats[pf.portfolio_id] = {
      market_usd: pfAn.summary.total_market_usd,
      cost_usd: pfAn.summary.total_cost_usd,
      net_pnl_usd: pfAn.summary.total_net_pnl_usd,
      net_pct: pfAn.summary.total_unrealized_pct,
      open_count: pfAn.summary.open_count,
    };
  }

  _mpRenderPortfolioControls(perPfStats, allAnalytics);

  const activeId = STATE.myActivePortfolioId;
  const isAll = activeId === MP_ALL_ID;
  const viewTrades = isAll ? allTrades : allTrades.filter((t) => t.portfolio_id === activeId);
  const analytics = isAll
    ? allAnalytics
    : computeMyPortfolioAnalytics(viewTrades, STATE.myPortfolioPrices, STATE.myPortfolioCustomPrices);

  const s = analytics.summary;
  const fx = analytics.fx;

  if ($("nav-portfolio-count")) {
    $("nav-portfolio-count").textContent = String(allAnalytics.summary.open_count);
  }

  const kpiEl = $("myport-kpi-grid");
  if (kpiEl) {
    const activePf = !isAll ? _mpGetPortfolio(activeId) : null;
    const scopeText = isAll ? `รวม ${STATE.myPortfolios.length} พอร์ต` : `${activePf.icon || "💼"} ${activePf.name}`;
    const kpis = [
      [
        `มูลค่าพอร์ตปัจจุบัน (${scopeText})`,
        `$${s.total_market_usd.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`,
        `≈ ฿${Math.round(s.total_market_thb).toLocaleString()} • ถืออยู่ ${s.open_count} รายการ`,
        "text-cyan",
      ],
      [
        "เงินต้นลงทุนสุทธิ (Cost / Margin)",
        `$${s.total_cost_usd.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`,
        `≈ ฿${Math.round(s.total_cost_thb).toLocaleString()} • 1 USD = ฿${fx.toFixed(2)}`,
        "",
      ],
      [
        "กำไร / ขาดทุนที่ถืออยู่ (Unrealized Net)",
        `${s.total_unrealized_net_usd >= 0 ? "+" : "-"}$${Math.abs(s.total_unrealized_net_usd).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })} (${fmtSigned(s.total_unrealized_pct, 2, "%")})`,
        `≈ ${s.total_unrealized_net_thb >= 0 ? "+" : "-"}฿${Math.abs(Math.round(s.total_unrealized_net_thb)).toLocaleString()} (หักค่าคอมแล้ว)`,
        s.total_unrealized_net_usd >= 0 ? "text-emerald" : "text-rose",
      ],
      [
        "กำไร / ขาดทุนที่ขายรับรู้แล้ว (Realized)",
        `${s.total_realized_usd >= 0 ? "+" : "-"}$${Math.abs(s.total_realized_usd).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`,
        `≈ ${s.total_realized_thb >= 0 ? "+" : "-"}฿${Math.abs(Math.round(s.total_realized_thb)).toLocaleString()} • รวมสุทธิทั้งพอร์ต ${s.total_net_pnl_usd >= 0 ? "+" : "-"}$${Math.abs(s.total_net_pnl_usd).toFixed(2)}`,
        s.total_realized_usd >= 0 ? "text-emerald" : "text-rose",
      ],
      [
        "การเปลี่ยนแปลงวันนี้ (Today 1D)",
        `${s.total_day_chg_usd >= 0 ? "+" : "-"}$${Math.abs(s.total_day_chg_usd).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })} (${fmtSigned(s.total_day_chg_pct, 2, "%")})`,
        `≈ ${s.total_day_chg_thb >= 0 ? "+" : "-"}฿${Math.abs(Math.round(s.total_day_chg_thb)).toLocaleString()} เทียบราคาปิดก่อนหน้า`,
        s.total_day_chg_usd >= 0 ? "text-emerald" : "text-rose",
      ],
      [
        "ค่าคอมมิชชันสะสมทั้งหมด (Commissions)",
        `$${s.total_fees_all_usd.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`,
        `≈ ฿${Math.round(s.total_fees_all_thb).toLocaleString()} • จาก ${viewTrades.length} รายการ`,
        "text-amber",
      ],
    ];
    kpiEl.innerHTML = kpis.map(([lbl, val, sub, cls]) => `
      <div class="kpi-card">
        <div class="kpi-label">${lbl}</div>
        <div class="kpi-value ${cls}" style="font-size:18px;">${val}</div>
        <div class="kpi-sub">${sub}</div>
      </div>
    `).join("");
  }

  const hTbl = $("myport-holdings-table");
  const pendingSplits = _mpDetectPendingSplits(viewTrades, STATE.myPortfolioPrices, STATE.myPortfolioCustomPrices);
  renderMyPortfolioSplitAlert(pendingSplits, pfMap);
  const targetMap = _mpGetCompareTargetMap(STATE.myPortfolioCompare);
  const showTarget = STATE.myPortfolioCompare && STATE.myPortfolioCompare !== "none";
  if (hTbl) {
    if (!analytics.holdings.length) {
      hTbl.innerHTML = `<tbody><tr><td style="text-align:center;color:var(--text-dim);padding:24px;">ยังไม่มีสินทรัพย์ที่ถืออยู่ในพอร์ตนี้ — กรอกฟอร์มด้านบนเพื่อเพิ่มรายการ หรือกดปุ่ม <strong>✨ โหลดตัวอย่าง</strong> เพื่อทดลองใช้งาน</td></tr></tbody>`;
    } else {
      hTbl.innerHTML = `
        <thead>
          <tr>
            <th>สินทรัพย์</th>
            <th class="num">จำนวน / Lot</th>
            <th class="num">ราคาซื้อเฉลี่ย</th>
            <th class="num">ราคาตลาดล่าสุด</th>
            <th class="num">เปลี่ยนจากทุน</th>
            <th class="num">วันนี้ (1D)</th>
            <th class="num">เงินลงทุน (Cost)</th>
            <th class="num">มูลค่าปัจจุบัน</th>
            <th class="num">ค่าคอม</th>
            <th class="num">P&amp;L สุทธิ</th>
            <th class="num">สัดส่วน</th>
            ${showTarget ? `<th class="num">เทียบเป้า (Drift)</th>` : ""}
            <th>จัดการ</th>
          </tr>
        </thead>
        <tbody>
          ${analytics.holdings.map((h) => {
            const qtyTxt = h.mode === "cfd"
              ? `${Number(h.qty).toFixed(2)} Lots<div style="font-size:10px;color:var(--text-dim);">${h.account_type === "cent" ? "Cent" : "Std"} 1:${h.leverage}</div>`
              : `${Number(h.qty).toLocaleString(undefined, { maximumFractionDigits: 4 })}`;
            const modeBadge = h.mode === "cfd"
              ? `<span class="${h.side === "SHORT" ? "dir-badge-sell" : "dir-badge-buy"}">${h.side === "SHORT" ? "CFD SELL" : "CFD BUY"}</span>`
              : `<span class="badge badge-pass">SPOT</span>`;
            const pfObj = pfMap[h.portfolio_id] || _mpGetPortfolio(h.portfolio_id);
            const pfPill = isAll
              ? `<span class="mp-pf-badge" style="--pf-color:${_mpEscHtml(pfObj.color || "#a855f7")};">${_mpEscHtml(pfObj.icon || "💼")} ${_mpEscHtml(pfObj.name)}</span>`
              : "";
            const splitBadge = h.splits_applied?.length
              ? `<span class="mp-split-badge" title="${_mpEscHtml(h.splits_applied.map((sp) => `${sp.label} (${sp.date})`).join(", "))}">✂️ ${_mpEscHtml(h.splits_applied.map((sp) => sp.label).join(" × "))}</span>`
              : "";
            const targetW = targetMap[h.ticker] || 0;
            const driftVal = h.weight_pct - targetW;
            const driftCol = Math.abs(driftVal) <= 2 ? "text-emerald" : (driftVal > 0 ? "text-amber" : "text-cyan");
            const symEsc = _mpEscHtml(h.ticker);
            const accType = _mpEscHtml(h.account_type || "standard");
            const sideVal = h.side === "SHORT" ? "SHORT" : "BUY";
            const pfAttr = _mpEscHtml(h.portfolio_id || "pf_main");
            const holdAttrs = `data-ticker="${symEsc}" data-mode="${_mpEscHtml(h.mode)}" data-side="${sideVal}" data-account="${accType}" data-pf="${pfAttr}"`;
            return `
              <tr>
                <td>
                  <strong>${symEsc}</strong> ${modeBadge} ${splitBadge} ${pfPill}
                  <div style="font-size:10px;color:var(--text-dim);">ถือตั้งแต่ ${h.first_date || "-"}${h.has_custom_px ? " • ราคาที่กรอกเอง" : ""}</div>
                </td>
                <td class="num mp-editable-cell" data-action="edit-holding" ${holdAttrs} title="คลิกเพื่อแก้ไขจำนวน / Lot">${qtyTxt}</td>
                <td class="num mp-editable-cell" data-action="edit-holding" ${holdAttrs} title="คลิกเพื่อแก้ไขราคาที่ซื้อ">$${fmtExPx(h.avg_cost, h.avg_cost < 10 ? 4 : 2)}</td>
                <td class="num">
                  <strong>$${fmtExPx(h.current_px, h.current_px < 10 ? 4 : 2)}</strong>
                  <button type="button" class="btn btn-ghost btn-xs" title="แก้ไขราคาตลาดปัจจุบัน" data-action="edit-market-px" ${holdAttrs} style="padding:1px 5px;margin-left:3px;">✏️</button>
                </td>
                <td class="num ${h.price_chg_pct >= 0 ? "text-emerald" : "text-rose"}"><strong>${fmtSigned(h.price_chg_pct, 2, "%")}</strong></td>
                <td class="num ${h.day_chg_pct >= 0 ? "text-emerald" : "text-rose"}">${fmtSigned(h.day_chg_pct, 2, "%")}</td>
                <td class="num mp-editable-cell" data-action="edit-holding" ${holdAttrs} title="คลิกเพื่อแก้ไขเงินลงทุน">$${h.cost_usd.toLocaleString(undefined, { maximumFractionDigits: 2 })}<div style="font-size:10px;color:var(--text-dim);">฿${Math.round(h.cost_thb).toLocaleString()}</div></td>
                <td class="num"><strong>$${h.market_usd.toLocaleString(undefined, { maximumFractionDigits: 2 })}</strong><div style="font-size:10px;color:var(--text-dim);">฿${Math.round(h.market_thb).toLocaleString()}</div></td>
                <td class="num text-amber mp-editable-cell" data-action="edit-holding" ${holdAttrs} title="คลิกเพื่อแก้ไขค่าคอมมิชชัน">$${h.fees_open.toFixed(2)}</td>
                <td class="num ${h.net_unrealized_usd >= 0 ? "text-emerald" : "text-rose"}">
                  <strong>${h.net_unrealized_usd >= 0 ? "+" : "-"}$${Math.abs(h.net_unrealized_usd).toFixed(2)}</strong>
                  <div style="font-size:10px;">${fmtSigned(h.net_pct, 2, "%")} • ${h.net_unrealized_thb >= 0 ? "+" : "-"}฿${Math.abs(Math.round(h.net_unrealized_thb)).toLocaleString()}</div>
                </td>
                <td class="num"><strong>${h.weight_pct.toFixed(1)}%</strong></td>
                ${showTarget ? `<td class="num ${driftCol}">เป้า ${targetW.toFixed(1)}%<div style="font-size:10px;">${fmtSigned(driftVal, 1, "%")}</div></td>` : ""}
                <td style="white-space:nowrap;">
                  <button type="button" class="btn btn-outline btn-xs mp-btn-edit" data-action="edit-holding" ${holdAttrs} title="แก้ไขราคา จำนวน หรือค่าคอม">✏️ แก้ไข</button>
                  ${h.mode === "spot" ? `<button type="button" class="btn btn-outline btn-xs mp-btn-split" data-action="split-holding" ${holdAttrs} title="บันทึกแตกพาร์ / รวมพาร์">✂️ แตกพาร์</button>` : ""}
                  <button type="button" class="btn btn-outline btn-xs" data-action="quick-buy" ${holdAttrs} data-px="${h.current_px}" title="ซื้อเพิ่ม / DCA">+</button>
                  <button type="button" class="btn btn-danger-ghost btn-xs" data-action="quick-sell" ${holdAttrs} data-px="${h.current_px}" data-qty="${h.qty}">ขาย</button>
                </td>
              </tr>
            `;
          }).join("")}
        </tbody>
      `;
    }
  }

  const lTbl = $("myport-trades-table");
  if (lTbl) {
    const fType = STATE.myPortfolioFilterType || "all";
    const fq = (STATE.myPortfolioFilterSearch || "").trim().toUpperCase();
    const filtered = analytics.trades.filter((t) => {
      if (fType === "cfd" && t.mode !== "cfd") return false;
      if (fType !== "all" && fType !== "cfd" && t.action !== fType) return false;
      if (fq && !(`${t.ticker} ${t.note || ""}`.toUpperCase().includes(fq))) return false;
      return true;
    });
    if (!filtered.length) {
      lTbl.innerHTML = `<tbody><tr><td style="text-align:center;color:var(--text-dim);padding:18px;">ไม่มีรายการประวัติในพอร์ตนี้</td></tr></tbody>`;
    } else {
      lTbl.innerHTML = `
        <thead>
          <tr>
            <th>วันที่</th>
            ${isAll ? `<th>พอร์ต</th>` : ""}
            <th>ตลาด / ฝั่ง</th>
            <th>สินทรัพย์</th>
            <th class="num">ราคา</th>
            <th class="num">จำนวน / Lot</th>
            <th class="num">ยอดเงิน ($)</th>
            <th class="num">ค่าคอม ($)</th>
            <th class="num">Realized P&amp;L</th>
            <th>หมายเหตุ</th>
            <th>จัดการ</th>
          </tr>
        </thead>
        <tbody>
          ${filtered.map((t) => {
            const isSplit = t.action === "SPLIT";
            const actBadge = isSplit
              ? `<span class="mp-split-badge">✂️ SPLIT ${_mpEscHtml(_mpFormatSplitRatio(t.qty))}</span>`
              : `<span class="${t.action === "BUY" ? "dir-badge-buy" : "dir-badge-sell"}">${t.mode === "cfd" ? `CFD ${_mpEscHtml(t.action)}` : _mpEscHtml(t.action)}</span>`;
            const rl = t.realized_pnl_usd;
            const rlHtml = rl === null || rl === undefined
              ? `<span style="color:var(--text-dim);">-</span>`
              : `<strong class="${rl >= 0 ? "text-emerald" : "text-rose"}">${rl >= 0 ? "+" : "-"}$${Math.abs(rl).toFixed(2)}</strong>`;
            const tidEsc = _mpEscHtml(t.trade_id);
            const pfObj = pfMap[t.portfolio_id] || _mpGetPortfolio(t.portfolio_id);
            const pxCell = isSplit
              ? `<td class="num" style="color:var(--text-dim);">-</td>`
              : `<td class="num mp-editable-cell" data-action="edit-trade" data-tid="${tidEsc}" title="คลิกเพื่อแก้ไขราคา">$${fmtExPx(t.price, Number(t.price) < 10 ? 4 : 2)}</td>`;
            const qtyCell = isSplit
              ? `<td class="num mp-editable-cell" data-action="edit-trade" data-tid="${tidEsc}" title="คลิกเพื่อแก้ไขอัตราแตกพาร์">×${Number(t.qty).toLocaleString(undefined, { maximumFractionDigits: 4 })} <span style="color:var(--text-dim);font-size:10.5px;">(${_mpEscHtml(_mpFormatSplitRatio(t.qty))})</span></td>`
              : `<td class="num mp-editable-cell" data-action="edit-trade" data-tid="${tidEsc}" title="คลิกเพื่อแก้ไขจำนวน / Lot">${t.mode === "cfd" ? `${Number(t.qty).toFixed(2)} Lots` : Number(t.qty).toLocaleString(undefined, { maximumFractionDigits: 4 })}</td>`;
            const amtCell = isSplit
              ? `<td class="num" style="color:var(--text-dim);">-</td>`
              : `<td class="num mp-editable-cell" data-action="edit-trade" data-tid="${tidEsc}" title="คลิกเพื่อแก้ไขยอดเงิน">$${Number(t.amount_usd || 0).toLocaleString(undefined, { maximumFractionDigits: 2 })}</td>`;
            return `
              <tr>
                <td class="num" style="white-space:nowrap;">${_mpEscHtml(t.trade_date)}</td>
                ${isAll ? `<td><span class="mp-pf-badge" style="--pf-color:${_mpEscHtml(pfObj.color || "#a855f7")};">${_mpEscHtml(pfObj.icon || "💼")} ${_mpEscHtml(pfObj.name)}</span></td>` : ""}
                <td>${actBadge}</td>
                <td><strong>${_mpEscHtml(t.ticker)}</strong></td>
                ${pxCell}
                ${qtyCell}
                ${amtCell}
                <td class="num text-amber mp-editable-cell" data-action="edit-trade" data-tid="${tidEsc}" title="คลิกเพื่อแก้ไขค่าคอม">$${Number(t.fee_usd || 0).toFixed(2)}</td>
                <td class="num">${rlHtml}</td>
                <td style="font-size:11.5px;color:var(--text-muted);max-width:200px;">${t.journal_tag ? `<span class="badge" style="font-size:9.5px;padding:1px 5px;margin-right:4px;background:rgba(168,85,247,0.16);color:#d8b4fe;">${_mpEscHtml(String(t.journal_tag).replace(/_/g, " "))}</span>` : ""}${_mpEscHtml(t.note || "-")}</td>
                <td style="white-space:nowrap;">
                  <button type="button" class="btn btn-outline btn-xs mp-btn-edit" data-action="edit-trade" data-tid="${tidEsc}">✏️ แก้ไข</button>
                  <button type="button" class="btn btn-danger-ghost btn-xs" data-action="delete-trade" data-tid="${tidEsc}">ลบ</button>
                </td>
              </tr>
            `;
          }).join("")}
        </tbody>
      `;
    }
  }

  if ($("myport-alloc-chip")) {
    $("myport-alloc-chip").textContent = `${analytics.holdings.length} Holdings • $${Math.round(s.total_market_usd).toLocaleString()}`;
  }
  if ($("myport-pnl-chip")) {
    $("myport-pnl-chip").textContent = `รวมสุทธิ ${s.total_net_pnl_usd >= 0 ? "+" : "-"}$${Math.abs(s.total_net_pnl_usd).toFixed(2)}`;
  }

  requestAnimationFrame(() => {
    const chAlloc = getOrCreateChart("chart-myport-alloc");
    if (chAlloc) {
      if (!analytics.holdings.length) {
        chAlloc.clear();
      } else {
        chAlloc.setOption({
          backgroundColor: "transparent",
          tooltip: { trigger: "item", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11.5 }, formatter: (p) => `${p.name}: <strong>${Number(p.percent).toFixed(1)}%</strong> ($${Number(p.value).toLocaleString(undefined, { maximumFractionDigits: 2 })})` },
          legend: { orient: "vertical", right: 6, top: "middle", textStyle: { color: "#cbd5e1", fontSize: 10.5 } },
          series: [{
            type: "pie",
            radius: ["44%", "74%"],
            center: ["35%", "50%"],
            label: { show: false },
            data: analytics.holdings.map((h) => {
              const pfObj = pfMap[h.portfolio_id] || _mpGetPortfolio(h.portfolio_id);
              const labelBase = `${h.ticker} (${h.mode === "cfd" ? h.side : "SPOT"})`;
              return {
                name: isAll ? `${pfObj.icon || "💼"} ${labelBase}` : labelBase,
                value: Math.max(0.01, Number(h.market_usd.toFixed(2))),
              };
            }),
          }],
        }, true);
        chAlloc.resize();
      }
    }

    const chPnl = getOrCreateChart("chart-myport-pnl");
    if (chPnl) {
      const symsSet = Array.from(new Set([...analytics.holdings.map((h) => h.ticker), ...Object.keys(analytics.realizedByTicker)]));
      if (!symsSet.length) {
        chPnl.clear();
      } else {
        const pnlSeries = symsSet.map((sym) => {
          const unr = analytics.holdings.filter((h) => h.ticker === sym).reduce((acc, h) => acc + h.net_unrealized_usd, 0);
          const rl = analytics.realizedByTicker[sym] || 0;
          return { sym, val: Number((unr + rl).toFixed(2)) };
        });
        chPnl.setOption({
          backgroundColor: "transparent",
          tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11.5 }, formatter: (ps) => `${ps[0].name}: <strong>${ps[0].value >= 0 ? "+" : "-"}$${Math.abs(ps[0].value).toFixed(2)}</strong>` },
          grid: { left: 52, right: 16, top: 18, bottom: 28 },
          xAxis: { type: "category", data: pnlSeries.map((x) => x.sym), axisLabel: { color: "#cbd5e1", fontSize: 10.5 } },
          yAxis: { type: "value", splitLine: { lineStyle: { color: "#1e293b" } }, axisLabel: { color: "#94a3b8", fontSize: 10, formatter: (v) => `$${v}` } },
          series: [{
            type: "bar",
            barMaxWidth: 32,
            data: pnlSeries.map((x) => ({
              value: x.val,
              itemStyle: { color: x.val >= 0 ? "#10b981" : "#f43f5e", borderRadius: x.val >= 0 ? [4, 4, 0, 0] : [0, 0, 4, 4] },
            })),
          }],
        }, true);
        chPnl.resize();
      }
    }
  });
}

function _mpResetForm() {
  if ($("mp-edit-id")) $("mp-edit-id").value = "";
  if ($("mp-form-title")) $("mp-form-title").textContent = "➕ บันทึกรายการซื้อ / ขายสินทรัพย์เข้าพอร์ต";
  if ($("btn-mp-save-trade")) $("btn-mp-save-trade").textContent = "+ บันทึกรายการเข้าพอร์ต";
  $("btn-mp-cancel-edit")?.classList.add("hidden");
  if ($("mp-amount")) $("mp-amount").value = "";
  if ($("mp-qty")) $("mp-qty").value = "";
  if ($("mp-fee")) $("mp-fee").value = "0";
  if ($("mp-swap")) $("mp-swap").value = "0";
  if ($("mp-note")) $("mp-note").value = "";
  if ($("mp-journal-tag")) $("mp-journal-tag").value = "follow_signal";
  if ($("mp-signal-px")) $("mp-signal-px").value = "";
  _mpUpdateFormPreview();
}

async function saveMyPortfolioTrade() {
  const ticker = ($("mp-ticker")?.value || "").trim().toUpperCase();
  const action = $("mp-action")?.value || "BUY";
  const isSplit = action === "SPLIT";
  const mode = isSplit ? "spot" : ($("mp-mode")?.value || "spot");
  const trade_date = $("mp-date")?.value || _mpTodayStr();
  const price = isSplit ? 0.0 : Number($("mp-price")?.value || 0);
  const qty = Number($("mp-qty")?.value || 0);
  const fee_usd = isSplit ? 0.0 : Math.max(0, Number($("mp-fee")?.value || 0));
  const swap_usd = isSplit ? 0.0 : Number($("mp-swap")?.value || 0);
  const account_type = $("mp-account-type")?.value || "standard";
  const leverage = Math.max(1, Number($("mp-leverage")?.value || 200));
  const rawNote = ($("mp-note")?.value || "").trim();
  const note = rawNote || (isSplit ? `แตกพาร์ ${_mpFormatSplitRatio(qty)}` : "");
  const journal_tag = ($("mp-journal-tag")?.value || "follow_signal").trim();
  const signal_px = isSplit ? 0.0 : Math.max(0, Number($("mp-signal-px")?.value || 0));
  const fx = Number(STATE.myPortfolioPrices?.fx_usdthb || 34.5);

  if (isSplit) {
    if (!ticker || !Number.isFinite(qty) || qty <= 0) {
      showToast("กรุณากรอกชื่อหุ้นและอัตราแตกพาร์ (มากกว่า 0)");
      return;
    }
  } else if (!ticker || price <= 0 || qty <= 0) {
    showToast("กรุณากรอกชื่อสินทรัพย์ ราคา และจำนวนเงิน/จำนวนหน่วยให้ครบ");
    return;
  }

  let amount_usd = isSplit ? 0.0 : _mpComputeAmountUsd({ mode, ticker, price, qty, accountType: account_type, leverage });
  if (!isSplit && mode === "spot" && $("mp-input-currency")?.value === "THB" && Number($("mp-amount")?.value || 0) > 0) {
    amount_usd = Number($("mp-amount").value) / fx;
  }

  const editId = ($("mp-edit-id")?.value || "").trim();
  const existing = editId ? STATE.myPortfolioTrades.find((x) => x.trade_id === editId) : null;
  const fallbackPf = STATE.myActivePortfolioId !== MP_ALL_ID
    ? STATE.myActivePortfolioId
    : (STATE.myPortfolios[0]?.portfolio_id || "pf_main");
  const portfolio_id = $("mp-portfolio-id")?.value || existing?.portfolio_id || fallbackPf;
  _mpPushUndo(existing ? `แก้ไข ${ticker}` : `เพิ่ม ${action} ${ticker}`);

  const trade = {
    trade_id: editId || `tr_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
    portfolio_id,
    ticker,
    mode,
    action,
    trade_date,
    price,
    qty,
    amount_usd: Number(amount_usd.toFixed(4)),
    fee_usd,
    swap_usd,
    account_type,
    leverage,
    note,
    journal_tag,
    signal_px,
    created_at: existing?.created_at || new Date().toISOString(),
  };

  if (existing) {
    STATE.myPortfolioTrades = STATE.myPortfolioTrades.map((x) => (x.trade_id === editId ? trade : x));
  } else {
    STATE.myPortfolioTrades.push(trade);
  }
  _mpSaveLocal();
  try {
    if (!STATE.autoSyncStatus?.cloud_mode) {
      await apiFetch("/api/my-portfolio/trades", { method: "POST", body: JSON.stringify(trade) });
    }
  } catch (_) {}

  _mpResetForm();
  if ($("mp-action")) $("mp-action").value = "BUY";
  _mpSyncModeGrid("mp");
  STATE.mpFormLastField = "amount";
  renderMyPortfolio();
  if (!STATE.myPortfolioPrices?.prices?.[ticker]) {
    fetchMyPortfolioTickerQuote(ticker);
  }
  showToast(existing ? `อัปเดตรายการ ${ticker} เรียบร้อย` : (isSplit ? `บันทึกแตกพาร์ ${ticker} (${_mpFormatSplitRatio(qty)}) แล้ว` : `บันทึก ${action} ${ticker} เข้าพอร์ตแล้ว`));
}

function closeMyPortfolioEditModal() {
  $("myport-edit-modal")?.classList.add("hidden");
  STATE.mpeContextTrades = [];
  STATE.mpeOriginalTrade = null;
}

function _mpeSetLockMode(lockMode) {
  STATE.mpeLockMode = lockMode || "qty";
  document.querySelectorAll("#mpe-lock-bar .mp-lock-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.lock === STATE.mpeLockMode);
  });
  _mpeRenderDiff();
}

function _mpeRenderTradePills(selectedId) {
  const wrap = $("mpe-trade-pills-wrap");
  const container = $("mpe-trade-pills");
  if (!wrap || !container) return;
  const list = STATE.mpeContextTrades || [];
  if (list.length <= 1) {
    wrap.classList.add("hidden");
    container.innerHTML = "";
    return;
  }
  wrap.classList.remove("hidden");
  container.innerHTML = list.map((tr) => {
    const active = tr.trade_id === selectedId ? "active" : "";
    const qtyLabel = tr.mode === "cfd" ? `${Number(tr.qty).toFixed(2)}L` : _mpFormatQty(tr.qty, "spot");
    return `<button type="button" class="mp-trade-pill ${active}" data-tid="${_mpEscHtml(tr.trade_id)}">${_mpEscHtml(tr.trade_date)} • ${_mpEscHtml(tr.action)} ${qtyLabel} @ $${fmtExPx(tr.price, Number(tr.price) < 10 ? 4 : 2)}</button>`;
  }).join("");
}

function _mpeUpdateMarketPriceCard(ticker) {
  const sym = String(ticker || "").trim().toUpperCase();
  const autoPx = STATE.myPortfolioPrices?.prices?.[sym];
  const customPx = STATE.myPortfolioCustomPrices?.[sym];
  if ($("mpe-auto-px-chip")) {
    const autoText = autoPx !== undefined ? `$${fmtExPx(autoPx, Number(autoPx) < 10 ? 4 : 2)}` : "ไม่มีในฟีดอัตโนมัติ";
    $("mpe-auto-px-chip").textContent = customPx > 0
      ? `กำหนดเอง: $${customPx} (อัตโนมัติ: ${autoText})`
      : `ราคาอัตโนมัติ: ${autoText}`;
  }
  if ($("mpe-custom-px")) {
    $("mpe-custom-px").value = customPx > 0 ? String(customPx) : "";
    $("mpe-custom-px").placeholder = autoPx !== undefined
      ? `ราคาอัตโนมัติตอนนี้ $${autoPx} (กรอกใหม่ถ้าต้องการแก้)`
      : "กรอกราคาตลาดปัจจุบัน (USD)";
  }
}

function _mpeRenderSplitPreview() {
  const el = $("mpe-split-preview");
  if (!el) return;
  const sym = ($("mpe-ticker")?.value || STATE.mpeTicker || "").trim().toUpperCase();
  const pfId = $("mpe-portfolio-id")?.value || STATE.mpeOriginalTrade?.portfolio_id || "pf_main";
  const nNew = Number($("mpe-split-new")?.value || 0);
  const nOld = Number($("mpe-split-old")?.value || 0);
  const ratio = nNew > 0 && nOld > 0 ? nNew / nOld : 0;
  if (!sym || ratio <= 0) {
    el.textContent = "กรอกอัตราส่วน หุ้นใหม่ : หุ้นเดิม (เช่น 10 : 1 หรือ 1 : 5 สำหรับรวมพาร์)";
    return;
  }
  const pfTrades = (STATE.myPortfolioTrades || []).filter((t) => (t.portfolio_id || "pf_main") === pfId && t.ticker === sym);
  const an = computeMyPortfolioAnalytics(pfTrades, STATE.myPortfolioPrices, STATE.myPortfolioCustomPrices);
  const h = an.holdings.find((x) => x.mode === "spot" && x.ticker === sym);
  const ratioTxt = _mpFormatSplitRatio(ratio);
  if (!h || h.qty <= 1e-8) {
    el.innerHTML = `อัตราคูณ: <strong>×${ratio.toFixed(4).replace(/\.?0+$/, "")}</strong> (${_mpEscHtml(ratioTxt)})`;
    return;
  }
  const newQty = h.qty * ratio;
  const newAvg = h.avg_cost / ratio;
  el.innerHTML = `อัตรา <strong>${_mpEscHtml(ratioTxt)}</strong> (×${ratio.toFixed(4).replace(/\.?0+$/, "")}): ถือ <strong>${_mpFormatQty(h.qty, "spot")}</strong> @ $${fmtExPx(h.avg_cost, 2)} → <strong class="text-cyan">${_mpFormatQty(newQty, "spot")} หุ้น @ $${fmtExPx(newAvg, newAvg < 10 ? 4 : 2)}</strong> (ทุนรวม $${h.cost_usd.toFixed(2)} เท่าเดิม)`;
}

function _mpeUpdateSplitCard(ticker, mode) {
  const card = $("mpe-split-card");
  if (!card) return;
  const sym = String(ticker || "").trim().toUpperCase();
  const isSpot = String(mode || "spot").toLowerCase() === "spot";
  card.classList.toggle("hidden", !isSpot);
  if (!isSpot) return;
  if ($("mpe-split-ticker-chip")) {
    $("mpe-split-ticker-chip").textContent = sym ? `${sym} • ปรับจำนวนหุ้น & ทุนเฉลี่ย` : "ปรับจำนวนหุ้น & ทุนเฉลี่ย";
  }
  if ($("mpe-split-date") && !$("mpe-split-date").value) {
    $("mpe-split-date").value = _mpTodayStr();
  }
  const knownWrap = $("mpe-known-splits");
  const evs = STATE.myPortfolioPrices?.splits?.[sym] || [];
  if (knownWrap) {
    if (!evs.length) {
      knownWrap.classList.add("hidden");
      knownWrap.innerHTML = "";
    } else {
      knownWrap.classList.remove("hidden");
      knownWrap.innerHTML = `<span style="color:var(--text-dim);">ประวัติแตกพาร์ของ ${sym}:</span>` + evs.map(([dt, r]) =>
        `<button type="button" class="topic-chip mpe-known-sp-btn" data-date="${_mpEscHtml(dt)}" data-ratio="${r}">${_mpEscHtml(dt)} (${_mpEscHtml(_mpFormatSplitRatio(r))})</button>`
      ).join("");
    }
  }
  _mpeRenderSplitPreview();
}

function _mpeRenderDiff() {
  const box = $("mpe-diff-box");
  const orig = STATE.mpeOriginalTrade;
  if (!box || !orig) return;
  const action = $("mpe-action")?.value || "BUY";
  const sym = ($("mpe-ticker")?.value || "").trim().toUpperCase() || orig.ticker;
  const qty = Number($("mpe-qty")?.value || 0);
  if (action === "SPLIT") {
    box.innerHTML = `<div><span style="color:var(--cyan);font-weight:600;">รายการแตกพาร์:</span> <strong>${_mpEscHtml(sym)}</strong> • อัตรา <strong>${_mpEscHtml(_mpFormatSplitRatio(qty))}</strong> (×${qty || 0}) วันที่ <strong>${_mpEscHtml($("mpe-date")?.value || orig.trade_date)}</strong></div>`;
    return;
  }
  const mode = $("mpe-mode")?.value || "spot";
  const px = Number($("mpe-price")?.value || 0);
  const fee = Math.max(0, Number($("mpe-fee")?.value || 0));
  const cur = $("mpe-input-currency")?.value || "USD";
  const fx = Number(STATE.myPortfolioPrices?.fx_usdthb || 34.5);
  const amtEntered = Number($("mpe-amount")?.value || 0);
  const amtEnteredUsd = cur === "THB" ? amtEntered / fx : amtEntered;
  const accountType = $("mpe-account-type")?.value || "standard";
  const leverage = Math.max(1, Number($("mpe-leverage")?.value || 200));
  const computedUsd = _mpComputeAmountUsd({ mode, ticker: sym, price: px, qty, accountType, leverage });

  const oldQtyStr = orig.mode === "cfd" ? `${Number(orig.qty).toFixed(2)} Lots` : _mpFormatQty(orig.qty, "spot");
  const newQtyStr = mode === "cfd" ? `${Number(qty || 0).toFixed(2)} Lots` : (_mpFormatQty(qty, "spot") || "0");
  const pxChanged = Math.abs(px - Number(orig.price || 0)) > 1e-6;
  const qtyChanged = Math.abs(qty - Number(orig.qty || 0)) > 1e-7;
  const amtChanged = Math.abs(computedUsd - Number(orig.amount_usd || 0)) > 0.01;
  const feeChanged = Math.abs(fee - Number(orig.fee_usd || 0)) > 1e-4;

  const mismatchSpot = mode === "spot" && px > 0 && qty > 0 && Math.abs(computedUsd - amtEnteredUsd) > 0.05;
  const mismatchHtml = mismatchSpot
    ? `<div style="margin-top:6px;color:#fbbf24;display:flex;flex-wrap:wrap;gap:6px;align-items:center;">
        <span>⚠️ ยอดเงินที่กรอก ($${amtEnteredUsd.toFixed(2)}) ≠ จำนวน × ราคา ($${computedUsd.toFixed(2)})</span>
        <button type="button" class="btn btn-outline btn-xs" id="btn-mpe-sync-amt">ตั้งยอดเงิน = $${computedUsd.toFixed(2)}</button>
        <button type="button" class="btn btn-outline btn-xs" id="btn-mpe-sync-qty">ตั้งจำนวน = ${_mpFormatQty(amtEnteredUsd / px, "spot")}</button>
      </div>`
    : "";

  box.innerHTML = `
    <div style="display:flex;flex-wrap:wrap;gap:10px;justify-content:space-between;align-items:center;">
      <div>
        <span style="color:var(--text-dim);">ก่อนแก้:</span>
        <span>${_mpEscHtml(orig.ticker)} @ $${fmtExPx(orig.price, Number(orig.price) < 10 ? 4 : 2)}</span> •
        <span>${oldQtyStr}</span> •
        <span>$${Number(orig.amount_usd || 0).toFixed(2)}</span> •
        <span>คอม $${Number(orig.fee_usd || 0).toFixed(2)}</span>
      </div>
      <div>
        <span style="color:var(--cyan);font-weight:600;">หลังแก้:</span>
        <strong class="${pxChanged ? "text-amber" : ""}">${_mpEscHtml(sym)} @ $${px > 0 ? fmtExPx(px, px < 10 ? 4 : 2) : "-"}</strong> •
        <strong class="${qtyChanged ? "text-amber" : ""}">${newQtyStr}</strong> •
        <strong class="${amtChanged ? "text-emerald" : ""}">$${computedUsd.toFixed(2)} (฿${Math.round(computedUsd * fx).toLocaleString()})</strong> •
        <strong class="${feeChanged ? "text-amber" : ""}">คอม $${fee.toFixed(2)}</strong>
      </div>
    </div>
    ${mismatchHtml}
  `;
}

function _mpeLoadTradeIntoModal(t) {
  if (!t) return;
  STATE.mpeOriginalTrade = { ...t };
  STATE.mpeTicker = t.ticker;
  if ($("mpe-trade-id")) $("mpe-trade-id").value = t.trade_id;
  if ($("mpe-portfolio-id")) $("mpe-portfolio-id").value = t.portfolio_id || (STATE.myPortfolios[0]?.portfolio_id || "pf_main");
  if ($("mpe-modal-title")) $("mpe-modal-title").textContent = `✏️ แก้ไขรายการ ${t.ticker} (${t.trade_date || "-"})`;
  if ($("mpe-mode")) $("mpe-mode").value = t.mode || "spot";
  if ($("mpe-input-currency")) $("mpe-input-currency").value = "USD";
  _mpSyncModeGrid("mpe");
  if ($("mpe-action")) $("mpe-action").value = t.action || "BUY";
  if ($("mpe-ticker")) $("mpe-ticker").value = t.ticker;
  if ($("mpe-date")) $("mpe-date").value = t.trade_date || _mpTodayStr();
  if ($("mpe-price")) $("mpe-price").value = t.price;
  if ($("mpe-qty")) $("mpe-qty").value = t.qty;
  if ($("mpe-amount")) $("mpe-amount").value = Number(t.amount_usd || 0);
  if ($("mpe-fee")) $("mpe-fee").value = t.fee_usd || 0;
  if ($("mpe-account-type")) $("mpe-account-type").value = t.account_type || "standard";
  if ($("mpe-leverage")) $("mpe-leverage").value = t.leverage || 200;
  if ($("mpe-swap")) $("mpe-swap").value = t.swap_usd || 0;
  if ($("mpe-note")) $("mpe-note").value = t.note || "";
  _mpSyncModeGrid("mpe");
  _mpeSetLockMode("qty");
  _mpeRenderTradePills(t.trade_id);
  _mpeUpdateMarketPriceCard(t.ticker);
  _mpeUpdateSplitCard(t.ticker, t.mode || "spot");
  _mpeRenderDiff();
}

function openEditHoldingModal(ticker, mode, side, accountType, focusMarketPrice = false, portfolioId = "") {
  const sym = String(ticker || "").trim().toUpperCase();
  const targetMode = mode ? String(mode).toLowerCase() : "";
  const targetAcc = String(accountType || "standard").toLowerCase();
  const targetPf = portfolioId || (STATE.myActivePortfolioId !== MP_ALL_ID ? STATE.myActivePortfolioId : "");
  let matched = (STATE.myPortfolioTrades || []).filter((t) => {
    if (String(t.ticker || "").trim().toUpperCase() !== sym) return false;
    if (targetPf && String(t.portfolio_id || "pf_main") !== targetPf) return false;
    if (!targetMode) return true;
    if (targetMode === "cfd") {
      return String(t.mode || "spot").toLowerCase() === "cfd" && String(t.account_type || "standard").toLowerCase() === targetAcc;
    }
    return String(t.mode || "spot").toLowerCase() === "spot";
  });
  if (!matched.length) {
    showToast(`ไม่พบรายการเทรดของ ${sym}`);
    return;
  }
  matched = matched.slice().sort((a, b) => {
    const aMatchSide = side && String(a.action || "").toUpperCase() === String(side).toUpperCase() ? 0 : 1;
    const bMatchSide = side && String(b.action || "").toUpperCase() === String(side).toUpperCase() ? 0 : 1;
    if (aMatchSide !== bMatchSide) return aMatchSide - bMatchSide;
    const d = String(b.trade_date || "").localeCompare(String(a.trade_date || ""));
    if (d !== 0) return d;
    return String(b.created_at || "").localeCompare(String(a.created_at || ""));
  });
  STATE.mpeContextTrades = matched;
  const preferred = matched.find((x) => x.action !== "SELL" && x.action !== "SPLIT") || matched[0];
  _mpeLoadTradeIntoModal(preferred);
  $("myport-edit-modal")?.classList.remove("hidden");
  requestAnimationFrame(() => {
    if (focusMarketPrice === "split") {
      $("mpe-split-card")?.scrollIntoView({ behavior: "smooth", block: "center" });
      $("mpe-split-new")?.focus();
      $("mpe-split-new")?.select?.();
    } else if (focusMarketPrice === true || focusMarketPrice === "market_price") {
      $("mpe-mpx-card")?.scrollIntoView({ behavior: "smooth", block: "center" });
      $("mpe-custom-px")?.focus();
      $("mpe-custom-px")?.select?.();
    } else {
      $("mpe-price")?.focus();
      $("mpe-price")?.select?.();
    }
  });
}

window.editMyPortfolioTrade = (tradeId) => {
  const t = (STATE.myPortfolioTrades || []).find((x) => x.trade_id === tradeId);
  if (!t) return;
  const tPf = t.portfolio_id || "pf_main";
  const siblings = (STATE.myPortfolioTrades || []).filter((x) => {
    if ((x.portfolio_id || "pf_main") !== tPf) return false;
    if (x.ticker !== t.ticker || (x.mode || "spot") !== (t.mode || "spot")) return false;
    if ((t.mode || "spot") === "cfd") return (x.account_type || "standard") === (t.account_type || "standard");
    return true;
  }).sort((a, b) => String(b.trade_date || "").localeCompare(String(a.trade_date || "")));
  STATE.mpeContextTrades = siblings;
  _mpeLoadTradeIntoModal(t);
  $("myport-edit-modal")?.classList.remove("hidden");
  requestAnimationFrame(() => {
    $("mpe-price")?.focus();
    $("mpe-price")?.select?.();
  });
};

async function saveEditedPortfolioTrade() {
  const editId = ($("mpe-trade-id")?.value || "").trim();
  const existing = (STATE.myPortfolioTrades || []).find((x) => x.trade_id === editId);
  if (!existing) return;

  const portfolio_id = $("mpe-portfolio-id")?.value || existing.portfolio_id || "pf_main";
  const ticker = ($("mpe-ticker")?.value || "").trim().toUpperCase();
  const action = $("mpe-action")?.value || "BUY";
  const isSplit = action === "SPLIT";
  const mode = isSplit ? "spot" : ($("mpe-mode")?.value || "spot");
  const trade_date = $("mpe-date")?.value || _mpTodayStr();
  const price = isSplit ? 0.0 : Number($("mpe-price")?.value || 0);
  const qty = Number($("mpe-qty")?.value || 0);
  const fee_usd = isSplit ? 0.0 : Math.max(0, Number($("mpe-fee")?.value || 0));
  const swap_usd = isSplit ? 0.0 : Number($("mpe-swap")?.value || 0);
  const account_type = $("mpe-account-type")?.value || "standard";
  const leverage = Math.max(1, Number($("mpe-leverage")?.value || 200));
  const note = ($("mpe-note")?.value || "").trim() || (isSplit ? `แตกพาร์ ${_mpFormatSplitRatio(qty)}` : "");

  if (isSplit) {
    if (!ticker || !Number.isFinite(qty) || qty <= 0) {
      showToast("กรุณากรอกชื่อหุ้นและอัตราแตกพาร์ที่มากกว่า 0");
      return;
    }
  } else if (!ticker || price <= 0 || qty <= 0) {
    showToast("กรุณากรอกชื่อสินทรัพย์ ราคา และจำนวนหน่วย/Lot ที่มากกว่า 0");
    return;
  }

  const amount_usd = isSplit ? 0.0 : _mpComputeAmountUsd({ mode, ticker, price, qty, accountType: account_type, leverage });
  _mpPushUndo(`แก้ไข ${ticker}`);

  const updated = {
    trade_id: editId,
    portfolio_id,
    ticker,
    mode,
    action,
    trade_date,
    price,
    qty,
    amount_usd: Number(amount_usd.toFixed(4)),
    fee_usd,
    swap_usd,
    account_type,
    leverage,
    note,
    created_at: existing.created_at || new Date().toISOString(),
  };

  STATE.myPortfolioTrades = STATE.myPortfolioTrades.map((x) => (x.trade_id === editId ? updated : x));
  _mpSaveLocal();
  try {
    if (!STATE.autoSyncStatus?.cloud_mode) {
      await apiFetch("/api/my-portfolio/trades", { method: "POST", body: JSON.stringify(updated) });
    }
  } catch (_) {}

  closeMyPortfolioEditModal();
  renderMyPortfolio();
  if (!STATE.myPortfolioPrices?.prices?.[ticker]) {
    fetchMyPortfolioTickerQuote(ticker);
  }
  showToast(`บันทึกตัวเลขใหม่ของ ${ticker} เรียบร้อย`);
}

window.deleteMyPortfolioTrade = async (tradeId) => {
  const target = (STATE.myPortfolioTrades || []).find((x) => x.trade_id === tradeId);
  if (target) _mpPushUndo(`ลบ ${target.ticker}`);
  STATE.myPortfolioTrades = STATE.myPortfolioTrades.filter((x) => x.trade_id !== tradeId);
  _mpSaveLocal();
  try {
    if (!STATE.autoSyncStatus?.cloud_mode) {
      await apiFetch(`/api/my-portfolio/trades/${encodeURIComponent(tradeId)}`, { method: "DELETE" });
    }
  } catch (_) {}
  renderMyPortfolio();
  showToast("ลบรายการออกจากพอร์ตแล้ว");
};

window.prefillMyPortfolioTrade = (ticker, mode, action, px, qty) => {
  _mpResetForm();
  if ($("mp-mode")) $("mp-mode").value = mode || "spot";
  _mpUpdateModeUI();
  if ($("mp-action")) $("mp-action").value = action || "BUY";
  if ($("mp-ticker")) $("mp-ticker").value = ticker;
  if ($("mp-date")) $("mp-date").value = _mpTodayStr();
  if ($("mp-price")) $("mp-price").value = px || "";
  if (qty && $("mp-qty")) {
    $("mp-qty").value = qty;
    STATE.mpFormLastField = "qty";
    _mpRecalcFromQty();
  }
  $("myport-form-card")?.scrollIntoView({ behavior: "smooth", block: "start" });
};

window.editCustomPortfolioPrice = (ticker) => {
  openEditHoldingModal(ticker, undefined, undefined, undefined, true);
};

// Portfolio Manage Modal (Create / Rename / Customize / Delete)
function _mpfSetIcon(icon) {
  if ($("mpf-icon")) $("mpf-icon").value = icon || "💼";
  document.querySelectorAll("#mpf-icon-pills .mpf-icon-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.icon === icon);
  });
}

function _mpfSetColor(color) {
  if ($("mpf-color")) $("mpf-color").value = color || "#a855f7";
  document.querySelectorAll("#mpf-color-dots .mpf-color-dot").forEach((b) => {
    b.classList.toggle("active", b.dataset.color === color);
  });
}

function closePortfolioManageModal() {
  $("myport-manage-modal")?.classList.add("hidden");
}

function openPortfolioManageModal(editId = null) {
  _mpEnsureDefaultPortfolios();
  const existing = editId ? STATE.myPortfolios.find((p) => p.portfolio_id === editId) : null;
  if ($("mpf-id")) $("mpf-id").value = existing ? existing.portfolio_id : "";
  if ($("mpf-modal-title")) $("mpf-modal-title").textContent = existing ? `⚙️ แก้ไขพอร์ต: ${existing.name}` : "➕ สร้างพอร์ตลงทุนใหม่";
  if ($("mpf-name")) $("mpf-name").value = existing ? existing.name : "";
  if ($("mpf-default-mode")) $("mpf-default-mode").value = existing ? (existing.default_mode || "spot") : "spot";
  if ($("mpf-compare-strategy")) $("mpf-compare-strategy").value = existing ? (existing.compare_strategy || "none") : "none";
  if ($("mpf-note")) $("mpf-note").value = existing ? (existing.note || "") : "";
  _mpfSetIcon(existing ? (existing.icon || "💼") : "💼");
  _mpfSetColor(existing ? (existing.color || "#a855f7") : "#38bdf8");

  if ($("mpf-presets-wrap")) {
    $("mpf-presets-wrap").classList.toggle("hidden", Boolean(existing));
  }
  const canDelete = Boolean(existing && STATE.myPortfolios.length > 1);
  $("btn-mpf-delete")?.classList.toggle("hidden", !canDelete);
  const pfTradesCount = existing ? STATE.myPortfolioTrades.filter((t) => t.portfolio_id === existing.portfolio_id).length : 0;
  $("mpf-delete-hint")?.classList.toggle("hidden", !(canDelete && pfTradesCount > 0));
  if (canDelete && pfTradesCount > 0 && $("mpf-move-trades-label")) {
    const target = STATE.myPortfolios.find((p) => p.portfolio_id !== existing.portfolio_id);
    $("mpf-move-trades-label").textContent = `ย้ายรายการเทรด ${pfTradesCount} รายการในพอร์ตนี้ไปไว้ที่ "${target?.name || "พอร์ตหลัก"}" แทนการลบทิ้ง`;
    if ($("mpf-move-trades-on-delete")) $("mpf-move-trades-on-delete").checked = true;
  }

  $("myport-manage-modal")?.classList.remove("hidden");
  requestAnimationFrame(() => {
    $("mpf-name")?.focus();
    if (existing) $("mpf-name")?.select?.();
  });
}

async function savePortfolioManageModal() {
  const editId = ($("mpf-id")?.value || "").trim();
  const name = ($("mpf-name")?.value || "").trim();
  if (!name) {
    showToast("กรุณาตั้งชื่อพอร์ต");
    $("mpf-name")?.focus();
    return;
  }
  const icon = $("mpf-icon")?.value || "💼";
  const color = $("mpf-color")?.value || "#a855f7";
  const default_mode = $("mpf-default-mode")?.value || "spot";
  const compare_strategy = $("mpf-compare-strategy")?.value || "none";
  const note = ($("mpf-note")?.value || "").trim();

  const existing = editId ? STATE.myPortfolios.find((p) => p.portfolio_id === editId) : null;
  _mpPushUndo(existing ? `แก้ไขพอร์ต ${existing.name}` : `สร้างพอร์ต ${name}`);

  const pf = {
    portfolio_id: editId || `pf_${Date.now()}_${Math.random().toString(36).slice(2, 5)}`,
    name,
    icon,
    color,
    default_mode,
    compare_strategy,
    note,
    created_at: existing?.created_at || new Date().toISOString(),
  };

  if (existing) {
    STATE.myPortfolios = STATE.myPortfolios.map((p) => (p.portfolio_id === editId ? pf : p));
  } else {
    STATE.myPortfolios.push(pf);
  }
  _mpSaveLocal();
  try {
    if (!STATE.autoSyncStatus?.cloud_mode) {
      await apiFetch("/api/my-portfolio/portfolios", { method: "POST", body: JSON.stringify(pf) });
    }
  } catch (_) {}

  closePortfolioManageModal();
  selectMyPortfolio(pf.portfolio_id);
  showToast(existing ? `อัปเดตพอร์ต "${name}" แล้ว` : `สร้างพอร์ตใหม่ "${icon} ${name}" แล้ว`);
}

async function deletePortfolioFromModal() {
  const editId = ($("mpf-id")?.value || "").trim();
  if (!editId || STATE.myPortfolios.length <= 1) {
    showToast("ต้องมีอย่างน้อย 1 พอร์ตในระบบ");
    return;
  }
  const target = STATE.myPortfolios.find((p) => p.portfolio_id === editId);
  if (!target) return;

  const rem = STATE.myPortfolios.filter((p) => p.portfolio_id !== editId);
  const moveTarget = rem[0];
  const shouldMove = $("mpf-move-trades-on-delete")?.checked !== false;

  _mpPushUndo(`ลบพอร์ต ${target.name}`);
  if (shouldMove) {
    STATE.myPortfolioTrades = STATE.myPortfolioTrades.map((t) =>
      t.portfolio_id === editId ? { ...t, portfolio_id: moveTarget.portfolio_id } : t
    );
  } else {
    STATE.myPortfolioTrades = STATE.myPortfolioTrades.filter((t) => t.portfolio_id !== editId);
  }
  STATE.myPortfolios = rem;
  if (STATE.myActivePortfolioId === editId) {
    STATE.myActivePortfolioId = moveTarget.portfolio_id;
  }
  _mpSaveLocal();
  try {
    if (!STATE.autoSyncStatus?.cloud_mode) {
      const qs = shouldMove ? `?reassign_to=${encodeURIComponent(moveTarget.portfolio_id)}` : "";
      await apiFetch(`/api/my-portfolio/portfolios/${encodeURIComponent(editId)}${qs}`, { method: "DELETE" });
    }
  } catch (_) {}

  closePortfolioManageModal();
  renderMyPortfolio();
  showToast(`ลบพอร์ต "${target.name}" แล้ว (กด ↩️ ย้อนกลับ หากต้องการกู้คืน)`);
}

// Delegated click listeners for Switcher Bar, All-Portfolios cards, Holdings & Ledger tables
$("mp-portfolio-tabs")?.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-pf]");
  if (btn) selectMyPortfolio(btn.dataset.pf);
});
$("myport-all-breakdown")?.addEventListener("click", (e) => {
  const card = e.target.closest("[data-pf]");
  if (card) selectMyPortfolio(card.dataset.pf);
});
$("btn-mp-new-portfolio")?.addEventListener("click", () => openPortfolioManageModal(null));
$("btn-mp-edit-portfolio")?.addEventListener("click", () => {
  const id = STATE.myActivePortfolioId;
  if (id && id !== MP_ALL_ID) openPortfolioManageModal(id);
});
$("btn-close-mpf-modal")?.addEventListener("click", closePortfolioManageModal);
$("btn-mpf-cancel")?.addEventListener("click", closePortfolioManageModal);
$("myport-manage-modal")?.addEventListener("click", (e) => {
  if (e.target === $("myport-manage-modal")) closePortfolioManageModal();
});
$("mpf-icon-pills")?.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-icon]");
  if (btn) _mpfSetIcon(btn.dataset.icon);
});
$("mpf-color-dots")?.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-color]");
  if (btn) _mpfSetColor(btn.dataset.color);
});
$("mpf-presets")?.addEventListener("click", (e) => {
  const btn = e.target.closest(".mpf-preset-btn");
  if (!btn) return;
  if ($("mpf-name")) $("mpf-name").value = btn.dataset.name || "";
  if ($("mpf-default-mode")) $("mpf-default-mode").value = btn.dataset.mode || "spot";
  if ($("mpf-compare-strategy")) $("mpf-compare-strategy").value = btn.dataset.compare || "none";
  if ($("mpf-note")) $("mpf-note").value = btn.dataset.note || "";
  _mpfSetIcon(btn.dataset.icon || "💼");
  _mpfSetColor(btn.dataset.color || "#38bdf8");
});
$("btn-mpf-save")?.addEventListener("click", savePortfolioManageModal);
$("btn-mpf-delete")?.addEventListener("click", deletePortfolioFromModal);

$("myport-holdings-table")?.addEventListener("click", (e) => {
  const el = e.target.closest("[data-action]");
  if (!el) return;
  const act = el.dataset.action;
  const ticker = el.dataset.ticker;
  const mode = el.dataset.mode;
  const side = el.dataset.side;
  const account = el.dataset.account;
  const pfId = el.dataset.pf || "";
  if (act === "edit-holding") {
    openEditHoldingModal(ticker, mode, side, account, false, pfId);
  } else if (act === "edit-market-px") {
    openEditHoldingModal(ticker, mode, side, account, true, pfId);
  } else if (act === "split-holding") {
    openEditHoldingModal(ticker, mode, side, account, "split", pfId);
  } else if (act === "quick-buy") {
    if (pfId && $("mp-portfolio-id")) $("mp-portfolio-id").value = pfId;
    prefillMyPortfolioTrade(ticker, mode, side === "SHORT" ? "SHORT" : "BUY", Number(el.dataset.px || 0));
  } else if (act === "quick-sell") {
    if (pfId && $("mp-portfolio-id")) $("mp-portfolio-id").value = pfId;
    prefillMyPortfolioTrade(ticker, mode, "SELL", Number(el.dataset.px || 0), Number(el.dataset.qty || 0));
  }
});

$("myport-trades-table")?.addEventListener("click", (e) => {
  const el = e.target.closest("[data-action]");
  if (!el) return;
  if (el.dataset.action === "edit-trade") {
    window.editMyPortfolioTrade(el.dataset.tid);
  } else if (el.dataset.action === "delete-trade") {
    window.deleteMyPortfolioTrade(el.dataset.tid);
  }
});

// Quick-Edit Modal events
$("btn-close-mpe-modal")?.addEventListener("click", closeMyPortfolioEditModal);
$("btn-mpe-cancel")?.addEventListener("click", closeMyPortfolioEditModal);
$("myport-edit-modal")?.addEventListener("click", (e) => {
  if (e.target === $("myport-edit-modal")) closeMyPortfolioEditModal();
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") {
    if ($("myport-sync-modal") && !$("myport-sync-modal").classList.contains("hidden")) {
      closeMyPortfolioSyncModal();
    } else if ($("myport-manage-modal") && !$("myport-manage-modal").classList.contains("hidden")) {
      closePortfolioManageModal();
    } else if ($("myport-edit-modal") && !$("myport-edit-modal").classList.contains("hidden")) {
      closeMyPortfolioEditModal();
    }
  }
});

$("mpe-trade-pills")?.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-tid]");
  if (!btn) return;
  const target = (STATE.myPortfolioTrades || []).find((x) => x.trade_id === btn.dataset.tid);
  if (target) _mpeLoadTradeIntoModal(target);
});

$("mpe-lock-bar")?.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-lock]");
  if (btn) _mpeSetLockMode(btn.dataset.lock);
});

$("mpe-mode")?.addEventListener("change", () => {
  _mpSyncModeGrid("mpe");
  if (STATE.mpeLockMode === "amount") _mpRecalcPair("mpe", "fromAmount");
  else if (STATE.mpeLockMode === "qty") _mpRecalcPair("mpe", "fromQty");
  _mpeRenderDiff();
});
$("mpe-input-currency")?.addEventListener("change", () => {
  _mpSyncModeGrid("mpe");
  if (Number($("mpe-qty")?.value || 0) > 0) _mpRecalcPair("mpe", "fromQty");
  _mpeRenderDiff();
});
$("mpe-amount")?.addEventListener("input", () => {
  if (STATE.mpeLockMode !== "free") _mpRecalcPair("mpe", "fromAmount");
  _mpeRenderDiff();
});
$("mpe-qty")?.addEventListener("input", () => {
  if (STATE.mpeLockMode !== "free") _mpRecalcPair("mpe", "fromQty");
  _mpeRenderDiff();
});
["mpe-price", "mpe-leverage", "mpe-account-type"].forEach((id) => {
  $(id)?.addEventListener("input", () => {
    if (STATE.mpeLockMode === "qty") _mpRecalcPair("mpe", "fromQty");
    else if (STATE.mpeLockMode === "amount") _mpRecalcPair("mpe", "fromAmount");
    _mpeRenderDiff();
  });
});
["mpe-fee", "mpe-swap", "mpe-date", "mpe-action", "mpe-ticker", "mpe-note"].forEach((id) => {
  $(id)?.addEventListener("input", () => {
    if (id === "mpe-ticker") {
      _mpeUpdateMarketPriceCard($("mpe-ticker")?.value);
      _mpeUpdateSplitCard($("mpe-ticker")?.value, $("mpe-mode")?.value);
    }
    if (id === "mpe-action") _mpSyncModeGrid("mpe");
    _mpeRenderDiff();
  });
});
$("mpe-action")?.addEventListener("change", () => {
  _mpSyncModeGrid("mpe");
  _mpeRenderDiff();
});
$("mpe-diff-box")?.addEventListener("click", (e) => {
  if (e.target.id === "btn-mpe-sync-amt") {
    _mpRecalcPair("mpe", "fromQty");
    _mpeRenderDiff();
  } else if (e.target.id === "btn-mpe-sync-qty") {
    _mpRecalcPair("mpe", "fromAmount");
    _mpeRenderDiff();
  }
});

$("btn-mpe-fetch-quote")?.addEventListener("click", async () => {
  const sym = ($("mpe-ticker")?.value || "").trim().toUpperCase();
  if (!sym) return;
  const btn = $("btn-mpe-fetch-quote");
  btn.disabled = true;
  try {
    const q = await apiFetch(`/api/portfolio-prices/quote?ticker=${encodeURIComponent(sym)}`);
    if (q?.price > 0) {
      if (!STATE.myPortfolioPrices) STATE.myPortfolioPrices = { prices: {}, prev_prices: {}, day_chg_pct: {}, splits: {}, fx_usdthb: 34.5 };
      if (!STATE.myPortfolioPrices.splits) STATE.myPortfolioPrices.splits = {};
      STATE.myPortfolioPrices.prices[sym] = q.price;
      if (q.prev_close) STATE.myPortfolioPrices.prev_prices[sym] = q.prev_close;
      if (q.day_chg_pct !== undefined) STATE.myPortfolioPrices.day_chg_pct[sym] = q.day_chg_pct;
      if (Array.isArray(q.splits)) STATE.myPortfolioPrices.splits[sym] = q.splits;
      STATE.mpFetchedSplitTickers.add(sym);
      if ($("mpe-price")) $("mpe-price").value = q.price;
      if (STATE.mpeLockMode === "qty") _mpRecalcPair("mpe", "fromQty");
      else if (STATE.mpeLockMode === "amount") _mpRecalcPair("mpe", "fromAmount");
      _mpeUpdateMarketPriceCard(sym);
      _mpeUpdateSplitCard(sym, $("mpe-mode")?.value);
      _mpeRenderDiff();
      renderMyPortfolio();
      showToast(`ดึงราคาล่าสุด ${sym} = $${q.price}`);
    }
  } catch (err) {
    showToast(`ไม่พบราคา ${sym}: ${err.message}`);
  } finally {
    btn.disabled = false;
  }
});

$("btn-mpe-save")?.addEventListener("click", saveEditedPortfolioTrade);
$("btn-mpe-delete")?.addEventListener("click", async () => {
  const editId = ($("mpe-trade-id")?.value || "").trim();
  if (!editId) return;
  await window.deleteMyPortfolioTrade(editId);
  closeMyPortfolioEditModal();
});
$("btn-mpe-apply-px")?.addEventListener("click", () => {
  const sym = ($("mpe-ticker")?.value || STATE.mpeTicker || "").trim().toUpperCase();
  const num = Number($("mpe-custom-px")?.value || 0);
  if (!sym || !Number.isFinite(num) || num <= 0) {
    showToast("กรุณากรอกตัวเลขราคาตลาดที่มากกว่า 0");
    return;
  }
  _mpPushUndo(`ตั้งราคาตลาด ${sym}`);
  STATE.myPortfolioCustomPrices[sym] = num;
  _mpSaveLocal();
  _mpeUpdateMarketPriceCard(sym);
  renderMyPortfolio();
  showToast(`ตั้งราคาตลาด ${sym} = $${num} เรียบร้อย`);
});
$("btn-mpe-reset-px")?.addEventListener("click", () => {
  const sym = ($("mpe-ticker")?.value || STATE.mpeTicker || "").trim().toUpperCase();
  if (!sym) return;
  if (STATE.myPortfolioCustomPrices[sym] !== undefined) {
    _mpPushUndo(`รีเซ็ตราคา ${sym}`);
    delete STATE.myPortfolioCustomPrices[sym];
    _mpSaveLocal();
    renderMyPortfolio();
  }
  _mpeUpdateMarketPriceCard(sym);
  showToast(`กลับไปใช้ราคาตลาดอัตโนมัติสำหรับ ${sym} แล้ว`);
});

// Quick-Edit Modal Stock Split Controls & Auto-Split Banner Actions
$("mpe-split-presets")?.addEventListener("click", (e) => {
  const btn = e.target.closest(".mpe-sp-preset");
  if (!btn) return;
  if ($("mpe-split-new")) $("mpe-split-new").value = btn.dataset.new || "2";
  if ($("mpe-split-old")) $("mpe-split-old").value = btn.dataset.old || "1";
  _mpeRenderSplitPreview();
});
$("mpe-known-splits")?.addEventListener("click", (e) => {
  const btn = e.target.closest(".mpe-known-sp-btn");
  if (!btn) return;
  const r = Number(btn.dataset.ratio || 1);
  if ($("mpe-split-date") && btn.dataset.date) $("mpe-split-date").value = btn.dataset.date;
  if (r >= 1) {
    if ($("mpe-split-new")) $("mpe-split-new").value = String(Number(r.toFixed(4)));
    if ($("mpe-split-old")) $("mpe-split-old").value = "1";
  } else if (r > 0) {
    if ($("mpe-split-new")) $("mpe-split-new").value = "1";
    if ($("mpe-split-old")) $("mpe-split-old").value = String(Number((1 / r).toFixed(4)));
  }
  _mpeRenderSplitPreview();
});
["mpe-split-new", "mpe-split-old", "mpe-portfolio-id"].forEach((id) => {
  $(id)?.addEventListener("input", _mpeRenderSplitPreview);
  $(id)?.addEventListener("change", _mpeRenderSplitPreview);
});
$("btn-mpe-apply-split")?.addEventListener("click", async () => {
  const sym = ($("mpe-ticker")?.value || STATE.mpeTicker || "").trim().toUpperCase();
  const pfId = $("mpe-portfolio-id")?.value || STATE.mpeOriginalTrade?.portfolio_id || "pf_main";
  const nNew = Number($("mpe-split-new")?.value || 0);
  const nOld = Number($("mpe-split-old")?.value || 0);
  const ratio = nNew > 0 && nOld > 0 ? nNew / nOld : 0;
  const spDate = $("mpe-split-date")?.value || _mpTodayStr();
  if (!sym || !Number.isFinite(ratio) || ratio <= 0) {
    showToast("กรุณากรอกอัตราส่วนแตกพาร์ หุ้นใหม่ : หุ้นเดิม ให้ถูกต้อง");
    return;
  }
  const ratioLabel = _mpFormatSplitRatio(ratio);
  _mpPushUndo(`แตกพาร์ ${sym} ${ratioLabel}`);
  const spTrade = {
    trade_id: `sp_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
    portfolio_id: pfId,
    ticker: sym,
    mode: "spot",
    action: "SPLIT",
    trade_date: spDate,
    price: 0.0,
    qty: Number(ratio.toFixed(6)),
    amount_usd: 0.0,
    fee_usd: 0.0,
    swap_usd: 0.0,
    account_type: "standard",
    leverage: 1,
    note: `แตกพาร์ ${ratioLabel}`,
    created_at: new Date().toISOString(),
  };
  STATE.myPortfolioTrades.push(spTrade);
  _mpSaveLocal();
  try {
    if (!STATE.autoSyncStatus?.cloud_mode) {
      await apiFetch("/api/my-portfolio/trades", { method: "POST", body: JSON.stringify(spTrade) });
    }
  } catch (_) {}
  closeMyPortfolioEditModal();
  renderMyPortfolio();
  showToast(`ปรับแตกพาร์ ${sym} (${ratioLabel}) วันที่ ${spDate} สำเร็จ`);
});

$("myport-split-alert")?.addEventListener("click", async (e) => {
  const btn = e.target.closest("[data-sp-act]");
  if (!btn) return;
  const act = btn.dataset.spAct;
  if (act === "dismiss-one") {
    const k = btn.dataset.key;
    if (!k) return;
    _mpPushUndo("ข้ามการแตกพาร์");
    STATE.myPortfolioDismissedSplits[k] = true;
    _mpSaveLocal();
    renderMyPortfolio();
    showToast("ข้ามรายการแตกพาร์นี้แล้ว (กด ↩️ ย้อนกลับ ได้)");
    return;
  }
  if (act === "apply-one") {
    const pfId = btn.dataset.pf || "pf_main";
    const sym = btn.dataset.ticker;
    const spDate = btn.dataset.date;
    const ratio = Number(btn.dataset.ratio || 0);
    if (!sym || !spDate || ratio <= 0) return;
    const ratioLabel = _mpFormatSplitRatio(ratio);
    _mpPushUndo(`ปรับแตกพาร์ ${sym} ${ratioLabel}`);
    const spTrade = {
      trade_id: `sp_${pfId}_${sym}_${spDate}`,
      portfolio_id: pfId,
      ticker: sym,
      mode: "spot",
      action: "SPLIT",
      trade_date: spDate,
      price: 0.0,
      qty: Number(ratio.toFixed(6)),
      amount_usd: 0.0,
      fee_usd: 0.0,
      swap_usd: 0.0,
      account_type: "standard",
      leverage: 1,
      note: `Auto Split ${ratioLabel}`,
      created_at: new Date().toISOString(),
    };
    STATE.myPortfolioTrades.push(spTrade);
    _mpSaveLocal();
    try {
      if (!STATE.autoSyncStatus?.cloud_mode) {
        await apiFetch("/api/my-portfolio/trades", { method: "POST", body: JSON.stringify(spTrade) });
      }
    } catch (_) {}
    renderMyPortfolio();
    showToast(`ปรับแตกพาร์ ${sym} (${ratioLabel}) อัตโนมัติแล้ว`);
    return;
  }
  if (act === "apply-all") {
    const viewTrades = STATE.myActivePortfolioId === MP_ALL_ID
      ? (STATE.myPortfolioTrades || [])
      : (STATE.myPortfolioTrades || []).filter((t) => t.portfolio_id === STATE.myActivePortfolioId);
    const pending = _mpDetectPendingSplits(viewTrades, STATE.myPortfolioPrices, STATE.myPortfolioCustomPrices);
    if (!pending.length) return;
    _mpPushUndo(`ปรับแตกพาร์ ${pending.length} รายการ`);
    const created = [];
    for (const p of pending) {
      const spTrade = {
        trade_id: `sp_${p.portfolio_id}_${p.ticker}_${p.split_date}`,
        portfolio_id: p.portfolio_id,
        ticker: p.ticker,
        mode: "spot",
        action: "SPLIT",
        trade_date: p.split_date,
        price: 0.0,
        qty: Number(p.ratio.toFixed(6)),
        amount_usd: 0.0,
        fee_usd: 0.0,
        swap_usd: 0.0,
        account_type: "standard",
        leverage: 1,
        note: `Auto Split ${p.ratio_label}`,
        created_at: new Date().toISOString(),
      };
      STATE.myPortfolioTrades.push(spTrade);
      created.push(spTrade);
    }
    _mpSaveLocal();
    if (!STATE.autoSyncStatus?.cloud_mode) {
      for (const spTrade of created) {
        try { await apiFetch("/api/my-portfolio/trades", { method: "POST", body: JSON.stringify(spTrade) }); } catch (_) {}
      }
    }
    renderMyPortfolio();
    showToast(`ปรับแตกพาร์ครบ ${created.length} รายการเรียบร้อย`);
  }
});

// Top entry form smart recalc listeners
$("mp-action")?.addEventListener("change", () => {
  _mpUpdateModeUI();
  _mpUpdateFormPreview();
});
$("mp-mode")?.addEventListener("change", () => {
  _mpUpdateModeUI();
  if (STATE.mpFormLastField === "qty" && Number($("mp-qty")?.value || 0) > 0) _mpRecalcFromQty();
  else _mpRecalcFromAmount();
});
$("mp-input-currency")?.addEventListener("change", () => {
  _mpUpdateModeUI();
  if (Number($("mp-qty")?.value || 0) > 0) {
    _mpRecalcFromQty();
  } else {
    _mpUpdateFormPreview();
  }
});
$("mp-amount")?.addEventListener("input", () => {
  STATE.mpFormLastField = "amount";
  _mpRecalcFromAmount();
});
$("mp-qty")?.addEventListener("input", () => {
  STATE.mpFormLastField = "qty";
  _mpRecalcFromQty();
});
["mp-price", "mp-leverage", "mp-account-type"].forEach((id) => {
  $(id)?.addEventListener("input", () => {
    if (STATE.mpFormLastField === "qty" && Number($("mp-qty")?.value || 0) > 0) _mpRecalcFromQty();
    else if (Number($("mp-amount")?.value || 0) > 0) _mpRecalcFromAmount();
    else _mpUpdateFormPreview();
  });
});
["mp-fee", "mp-swap"].forEach((id) => {
  $(id)?.addEventListener("input", _mpUpdateFormPreview);
});
$("mp-ticker")?.addEventListener("change", () => {
  const sym = ($("mp-ticker")?.value || "").trim().toUpperCase();
  if (!sym) return;
  $("mp-ticker").value = sym;
  const known = STATE.myPortfolioPrices?.prices?.[sym];
  if (known && !Number($("mp-price")?.value || 0)) {
    $("mp-price").value = known;
    if (STATE.mpFormLastField === "qty" && Number($("mp-qty")?.value || 0) > 0) _mpRecalcFromQty();
    else if (Number($("mp-amount")?.value || 0) > 0) _mpRecalcFromAmount();
    else _mpUpdateFormPreview();
  }
});
$("btn-mp-fetch-quote")?.addEventListener("click", () => fetchMyPortfolioTickerQuote());
$("btn-mp-save-trade")?.addEventListener("click", saveMyPortfolioTrade);
$("btn-mp-cancel-edit")?.addEventListener("click", _mpResetForm);
$("btn-mp-undo")?.addEventListener("click", undoMyPortfolioAction);

$("btn-mp-refresh-prices")?.addEventListener("click", async () => {
  await loadMyPortfolioPrices(true);
  showToast("อัปเดตราคาตลาดล่าสุดครบแล้ว");
});

$("btn-mp-load-demo")?.addEventListener("click", async () => {
  _mpEnsureDefaultPortfolios();
  const targetPfId = STATE.myActivePortfolioId !== MP_ALL_ID
    ? STATE.myActivePortfolioId
    : (STATE.myPortfolios[0]?.portfolio_id || "pf_main");
  const targetPf = _mpGetPortfolio(targetPfId);
  const existingInPf = (STATE.myPortfolioTrades || []).filter((t) => t.portfolio_id === targetPfId);
  if (existingInPf.length > 0) {
    _mpPushUndo(`โหลดตัวอย่างเข้า ${targetPf.name}`);
  }
  const p = STATE.myPortfolioPrices?.prices || {};
  const demo = targetPf.default_mode === "cfd"
    ? [
        { trade_id: `${targetPfId}_demo_xau`, portfolio_id: targetPfId, ticker: "XAUUSD", mode: "cfd", action: "BUY", trade_date: "2026-08-18", price: Number(((p.XAUUSD || 3650) * 0.96).toFixed(2)), qty: 0.03, amount_usd: Number((((p.XAUUSD || 3650) * 0.96 * 3) / 200).toFixed(2)), fee_usd: 2.5, swap_usd: 0, account_type: "standard", leverage: 200, note: "Demo • Exness ทองคำ BUY" },
        { trade_id: `${targetPfId}_demo_us500`, portfolio_id: targetPfId, ticker: "US500", mode: "cfd", action: "BUY", trade_date: "2026-09-10", price: Number(((p.US500 || 6400) * 0.97).toFixed(2)), qty: 0.2, amount_usd: Number((((p.US500 || 6400) * 0.97 * 0.2) / 400).toFixed(2)), fee_usd: 1.5, swap_usd: 0, account_type: "standard", leverage: 400, note: "Demo • Exness S&P500 1:400" },
        { trade_id: `${targetPfId}_demo_btc`, portfolio_id: targetPfId, ticker: "BTCUSD", mode: "cfd", action: "BUY", trade_date: "2026-10-05", price: Number(((p.BTCUSD || 94000) * 0.95).toFixed(2)), qty: 0.02, amount_usd: Number((((p.BTCUSD || 94000) * 0.95 * 0.02) / 400).toFixed(2)), fee_usd: 2.0, swap_usd: 0, account_type: "standard", leverage: 400, note: "Demo • Exness BTCUSD 1:400" },
      ]
    : [
        { trade_id: `${targetPfId}_demo_nvda_1`, portfolio_id: targetPfId, ticker: "NVDA", mode: "spot", action: "BUY", trade_date: "2025-11-03", price: Number(((p.NVDA || 120) * 0.86).toFixed(2)), qty: 10, amount_usd: Number(((p.NVDA || 120) * 8.6).toFixed(2)), fee_usd: 1.5, swap_usd: 0, account_type: "standard", leverage: 1, note: "Demo • หุ้นสหรัฐฯ 11 กลุ่ม" },
        { trade_id: `${targetPfId}_demo_gld_1`, portfolio_id: targetPfId, ticker: "GLD", mode: "spot", action: "BUY", trade_date: "2026-02-02", price: Number(((p.GLD || 330) * 0.91).toFixed(2)), qty: 4, amount_usd: Number(((p.GLD || 330) * 3.64).toFixed(2)), fee_usd: 1.0, swap_usd: 0, account_type: "standard", leverage: 1, note: "Demo • ทองคำ Safe-Haven" },
        { trade_id: `${targetPfId}_demo_ibit_1`, portfolio_id: targetPfId, ticker: "IBIT", mode: "spot", action: "BUY", trade_date: "2026-06-15", price: Number(((p.IBIT || 26) * 0.94).toFixed(2)), qty: 30, amount_usd: Number(((p.IBIT || 26) * 28.2).toFixed(2)), fee_usd: 1.0, swap_usd: 0, account_type: "standard", leverage: 1, note: "Demo • Bitcoin ETF" },
        { trade_id: `${targetPfId}_demo_xau_cfd`, portfolio_id: targetPfId, ticker: "XAUUSD", mode: "cfd", action: "BUY", trade_date: "2026-09-01", price: Number(((p.XAUUSD || 3650) * 0.97).toFixed(2)), qty: 0.02, amount_usd: Number((((p.XAUUSD || 3650) * 0.97 * 2) / 200).toFixed(2)), fee_usd: 2.0, swap_usd: 0, account_type: "standard", leverage: 200, note: "Demo • Exness CFD 1:200" },
      ];
  STATE.myPortfolioTrades = (STATE.myPortfolioTrades || [])
    .filter((t) => t.portfolio_id !== targetPfId)
    .concat(demo);
  _mpSaveLocal();
  if (!STATE.autoSyncStatus?.cloud_mode) {
    try { await apiFetch(`/api/my-portfolio/trades?portfolio_id=${encodeURIComponent(targetPfId)}`, { method: "DELETE" }); } catch (_) {}
    for (const d of demo) {
      try { await apiFetch("/api/my-portfolio/trades", { method: "POST", body: JSON.stringify(d) }); } catch (_) {}
    }
  }
  renderMyPortfolio();
  showToast(`โหลดตัวอย่าง ${demo.length} รายการเข้าพอร์ต "${targetPf.name}" แล้ว`);
});

$("btn-mp-export-json")?.addEventListener("click", () => {
  const payload = {
    version: 2,
    exported_at: new Date().toISOString(),
    portfolios: STATE.myPortfolios,
    active_portfolio_id: STATE.myActivePortfolioId,
    trades: STATE.myPortfolioTrades,
    custom_prices: STATE.myPortfolioCustomPrices,
    dismissed_splits: STATE.myPortfolioDismissedSplits,
  };
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `alphavault-portfolio-${_mpTodayStr()}.json`;
  a.click();
});

$("btn-mp-import-json")?.addEventListener("click", () => $("mp-import-file")?.click());
$("mp-import-file")?.addEventListener("change", async (e) => {
  const file = e.target.files?.[0];
  if (!file) return;
  try {
    const parsed = JSON.parse(await file.text());
    const arr = Array.isArray(parsed) ? parsed : (parsed.trades || []);
    if (!Array.isArray(arr)) throw new Error("รูปแบบไฟล์ JSON ไม่ถูกต้อง");
    _mpPushUndo("นำเข้า JSON");
    if (Array.isArray(parsed.portfolios) && parsed.portfolios.length) {
      STATE.myPortfolios = parsed.portfolios;
    }
    const targetPfId = STATE.myActivePortfolioId !== MP_ALL_ID
      ? STATE.myActivePortfolioId
      : (STATE.myPortfolios[0]?.portfolio_id || "pf_main");
    STATE.myPortfolioTrades = arr.map((tr) => ({
      ...tr,
      portfolio_id: tr.portfolio_id || targetPfId,
    }));
    if (parsed.active_portfolio_id) STATE.myActivePortfolioId = parsed.active_portfolio_id;
    if (parsed.custom_prices) STATE.myPortfolioCustomPrices = parsed.custom_prices;
    if (parsed.dismissed_splits) STATE.myPortfolioDismissedSplits = parsed.dismissed_splits;
    _mpSaveLocal();
    if (!STATE.autoSyncStatus?.cloud_mode) {
      for (const p of STATE.myPortfolios) {
        try { await apiFetch("/api/my-portfolio/portfolios", { method: "POST", body: JSON.stringify(p) }); } catch (_) {}
      }
      try { await apiFetch("/api/my-portfolio/trades", { method: "DELETE" }); } catch (_) {}
      for (const tr of STATE.myPortfolioTrades) {
        try { await apiFetch("/api/my-portfolio/trades", { method: "POST", body: JSON.stringify(tr) }); } catch (_) {}
      }
    }
    renderMyPortfolio();
    showToast(`นำเข้า ${STATE.myPortfolios.length} พอร์ต • ${arr.length} รายการสำเร็จ`);
  } catch (err) {
    showToast(`นำเข้าไม่สำเร็จ: ${err.message}`);
  } finally {
    e.target.value = "";
  }
});

$("btn-mp-export-csv")?.addEventListener("click", () => {
  const pfMap = _mpGetPortfolioMap();
  const isAll = STATE.myActivePortfolioId === MP_ALL_ID;
  const viewTrades = isAll
    ? STATE.myPortfolioTrades
    : (STATE.myPortfolioTrades || []).filter((t) => t.portfolio_id === STATE.myActivePortfolioId);
  const analytics = computeMyPortfolioAnalytics(viewTrades, STATE.myPortfolioPrices, STATE.myPortfolioCustomPrices);
  const header = ["portfolio", "trade_date", "mode", "action", "ticker", "price", "qty", "amount_usd", "fee_usd", "swap_usd", "leverage", "realized_pnl_usd", "note"];
  const lines = [header.join(",")].concat(
    analytics.trades.map((t) => {
      const row = { ...t, portfolio: pfMap[t.portfolio_id]?.name || t.portfolio_id || "pf_main" };
      return header.map((k) => `"${String(row[k] ?? "").replace(/"/g, '""')}"`).join(",");
    })
  );
  const blob = new Blob(["\uFEFF" + lines.join("\n")], { type: "text/csv;charset=utf-8;" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `alphavault-trades-${_mpTodayStr()}.csv`;
  a.click();
});

$("btn-mp-clear-all")?.addEventListener("click", async () => {
  _mpEnsureDefaultPortfolios();
  const activeId = STATE.myActivePortfolioId;
  const isAll = activeId === MP_ALL_ID;
  const targetTrades = isAll
    ? (STATE.myPortfolioTrades || [])
    : (STATE.myPortfolioTrades || []).filter((t) => t.portfolio_id === activeId);
  if (!targetTrades.length) return;
  const pfName = isAll ? "ทุกพอร์ต" : _mpGetPortfolio(activeId).name;
  if (!window.confirm(`ต้องการล้างรายการทั้งหมดใน "${pfName}" ใช่หรือไม่? (สามารถกดปุ่ม ↩️ ย้อนกลับ ได้)`)) return;
  _mpPushUndo(`ล้างพอร์ต ${pfName}`);
  if (isAll) {
    STATE.myPortfolioTrades = [];
    STATE.myPortfolioCustomPrices = {};
  } else {
    STATE.myPortfolioTrades = STATE.myPortfolioTrades.filter((t) => t.portfolio_id !== activeId);
  }
  _mpSaveLocal();
  try {
    if (!STATE.autoSyncStatus?.cloud_mode) {
      const qs = isAll ? "" : `?portfolio_id=${encodeURIComponent(activeId)}`;
      await apiFetch(`/api/my-portfolio/trades${qs}`, { method: "DELETE" });
    }
  } catch (_) {}
  renderMyPortfolio();
  showToast(`ล้างรายการใน "${pfName}" เรียบร้อยแล้ว (กด ↩️ ย้อนกลับ หากต้องการกู้คืน)`);
});

$("mp-compare-strategy")?.addEventListener("change", async (e) => {
  STATE.myPortfolioCompare = e.target.value;
  if (STATE.myActivePortfolioId && STATE.myActivePortfolioId !== MP_ALL_ID) {
    const pf = _mpGetPortfolio(STATE.myActivePortfolioId);
    if (pf) {
      pf.compare_strategy = e.target.value;
      _mpSaveLocal();
      try {
        if (!STATE.autoSyncStatus?.cloud_mode) {
          await apiFetch("/api/my-portfolio/portfolios", { method: "POST", body: JSON.stringify(pf) });
        }
      } catch (_) {}
    }
  }
  renderMyPortfolio();
});
$("mp-filter-type")?.addEventListener("change", (e) => {
  STATE.myPortfolioFilterType = e.target.value;
  renderMyPortfolio();
});
$("mp-filter-search")?.addEventListener("input", (e) => {
  STATE.myPortfolioFilterSearch = e.target.value;
  renderMyPortfolio();
});

// ===========================================================================
// Cross-Device Portfolio Cloud Sync Modal & Event Wiring
// ===========================================================================
function _mpsCopyText(text, okMsg) {
  const val = String(text || "").trim();
  if (!val) return;
  if (navigator.clipboard?.writeText) {
    navigator.clipboard.writeText(val).then(() => showToast(okMsg)).catch(() => {
      _mpsFallbackCopy(val, okMsg);
    });
    return;
  }
  _mpsFallbackCopy(val, okMsg);
}

function _mpsFallbackCopy(val, okMsg) {
  const ta = document.createElement("textarea");
  ta.value = val;
  ta.style.position = "fixed";
  ta.style.opacity = "0";
  document.body.appendChild(ta);
  ta.select();
  try { document.execCommand("copy"); } catch (_) {}
  document.body.removeChild(ta);
  showToast(okMsg);
}

function _mpsSetFeedback(msg, kind = "") {
  const el = $("mps-feedback");
  if (!el) return;
  el.classList.remove("hidden", "is-ok", "is-err");
  if (!msg) {
    el.classList.add("hidden");
    el.textContent = "";
    return;
  }
  if (kind === "ok") el.classList.add("is-ok");
  if (kind === "err") el.classList.add("is-err");
  el.textContent = msg;
}

function _mpRenderSyncModalPreview(rawKey) {
  const key = String(rawKey || "").trim();
  const card = $("mps-handoff-card");
  const linkEl = $("mps-magic-link");
  const qrBox = $("mps-qr-box");
  const shareBtn = $("btn-mps-share-link");

  if (!card) return;
  let valid = false;
  try {
    _mpNormalizeSyncKey(key);
    valid = true;
  } catch (_) {}

  card.classList.toggle("hidden", !valid);
  if (!valid) return;

  const magicLink = _mpBuildMagicLink(key);
  if (linkEl) linkEl.value = magicLink;
  if (shareBtn) shareBtn.classList.toggle("hidden", !navigator.share);

  if (qrBox) {
    if (typeof window.qrcode === "function") {
      try {
        const qr = window.qrcode(0, "M");
        qr.addData(magicLink);
        qr.make();
        qrBox.innerHTML = qr.createSvgTag({ cellSize: 4, margin: 2, scalable: true });
      } catch (_) {
        qrBox.innerHTML = `<span style="font-size:11px;color:#334155;text-align:center;">ใช้ลิงก์ด้านข้างเพื่อเปิดบนมือถือได้เลย</span>`;
      }
    } else {
      qrBox.innerHTML = `<span style="font-size:11px;color:#334155;text-align:center;">ใช้ลิงก์ด้านข้างเพื่อเปิดบนมือถือได้เลย</span>`;
    }
  }
}

function closeMyPortfolioSyncModal() {
  $("myport-sync-modal")?.classList.add("hidden");
}

function openMyPortfolioSyncModal() {
  const modal = $("myport-sync-modal");
  if (!modal) return;
  const curKey = String(STATE.myPortfolioSyncKey || "").trim();
  if ($("mps-key-input")) {
    $("mps-key-input").value = curKey;
  }
  if ($("btn-mps-disconnect")) {
    $("btn-mps-disconnect").classList.toggle("hidden", !curKey);
  }
  if ($("mps-sync-mode")) {
    $("mps-sync-mode").value = (STATE.myPortfolioTrades || []).length > 0 ? "merge" : "pull";
  }
  if (curKey) {
    _mpsSetFeedback(`🟢 เครื่องนี้เชื่อมกับรหัส ${_mpMaskSyncKey(curKey)} อยู่แล้ว — สแกน QR หรือส่งลิงก์ด้านล่างให้มือถือเปิดได้ทันที`, "ok");
  } else {
    _mpsSetFeedback("");
  }
  _mpRenderSyncModalPreview(curKey);
  modal.classList.remove("hidden");
  requestAnimationFrame(() => {
    $("mps-key-input")?.focus();
  });
}

$("btn-mp-cloud-setup")?.addEventListener("click", openMyPortfolioSyncModal);
$("btn-close-mps-modal")?.addEventListener("click", closeMyPortfolioSyncModal);
$("myport-sync-modal")?.addEventListener("click", (e) => {
  if (e.target === $("myport-sync-modal")) closeMyPortfolioSyncModal();
});

$("btn-mp-cloud-sync-now")?.addEventListener("click", async () => {
  if (!STATE.myPortfolioSyncKey) {
    openMyPortfolioSyncModal();
    return;
  }
  await _mpCloudPull({ mode: "auto", silent: false });
});

$("btn-mp-cloud-copy-link")?.addEventListener("click", () => {
  if (!STATE.myPortfolioSyncKey) return;
  _mpsCopyText(_mpBuildMagicLink(STATE.myPortfolioSyncKey), "คัดลอกลิงก์เชื่อมมือถือแล้ว — ส่งเข้า LINE / เปิดบนมือถือได้เลย");
});

$("mps-key-input")?.addEventListener("input", (e) => {
  _mpsSetFeedback("");
  _mpRenderSyncModalPreview(e.target.value);
});

$("btn-mps-gen-key")?.addEventListener("click", () => {
  const newKey = _mpGenerateSyncKey();
  if ($("mps-key-input")) $("mps-key-input").value = newKey;
  if ($("mps-sync-mode") && (STATE.myPortfolioTrades || []).length > 0) {
    $("mps-sync-mode").value = "push";
  }
  _mpsSetFeedback(`สุ่มรหัสปลอดภัย ${newKey} แล้ว — กด "☁️ เชื่อมต่อ & ซิงก์เดี๋ยวนี้" เพื่อบันทึกลงคลาวด์`, "");
  _mpRenderSyncModalPreview(newKey);
});

$("btn-mps-connect")?.addEventListener("click", async () => {
  const btn = $("btn-mps-connect");
  const orig = btn?.textContent || "☁️ เชื่อมต่อ & ซิงก์เดี๋ยวนี้";
  let key = "";
  try {
    key = _mpNormalizeSyncKey($("mps-key-input")?.value || "");
  } catch (err) {
    _mpsSetFeedback(err.message, "err");
    return;
  }
  const mode = $("mps-sync-mode")?.value || "merge";
  if (btn) {
    btn.disabled = true;
    btn.textContent = "⏳ กำลังซิงก์กับคลาวด์...";
  }
  STATE.myPortfolioSyncKey = key;
  try { localStorage.setItem(MP_SYNC_KEY_STORAGE, key); } catch (_) {}

  let ok = false;
  if (mode === "push") {
    STATE.myPortfolioUpdatedAt = new Date().toISOString();
    try { localStorage.setItem(MP_SYNC_UPDATED_KEY, STATE.myPortfolioUpdatedAt); } catch (_) {}
    ok = await _mpCloudPush({ silent: false });
  } else {
    ok = await _mpCloudPull({ mode, silent: false });
  }

  if (btn) {
    btn.disabled = false;
    btn.textContent = orig;
  }
  if (ok) {
    if ($("btn-mps-disconnect")) $("btn-mps-disconnect").classList.remove("hidden");
    _mpRenderSyncModalPreview(key);
    _mpsSetFeedback(`🟢 เชื่อมคลาวด์สำเร็จ! ใช้รหัส ${key} หรือสแกน QR / เปิดลิงก์ด้านล่างบนมือถือได้เลย`, "ok");
  } else {
    _mpsSetFeedback(STATE.myPortfolioSyncError || "ไม่สามารถเชื่อมต่อคลาวด์ได้", "err");
  }
  _mpRenderCloudSyncBar();
});

$("btn-mps-disconnect")?.addEventListener("click", () => {
  clearTimeout(STATE.mpSyncPushTimer);
  STATE.myPortfolioSyncKey = "";
  STATE.myPortfolioLastSyncAt = "";
  STATE.myPortfolioSyncStatus = "idle";
  STATE.myPortfolioSyncError = "";
  try {
    localStorage.removeItem(MP_SYNC_KEY_STORAGE);
    localStorage.removeItem(MP_SYNC_LAST_OK_KEY);
  } catch (_) {}
  if ($("mps-key-input")) $("mps-key-input").value = "";
  if ($("btn-mps-disconnect")) $("btn-mps-disconnect").classList.add("hidden");
  _mpRenderSyncModalPreview("");
  _mpRenderCloudSyncBar();
  _mpsSetFeedback("ยกเลิกการเชื่อมคลาวด์บนเครื่องนี้แล้ว (ข้อมูลเดิมบนเครื่องและคลาวด์ยังไม่ถูกลบ)", "");
  showToast("ยกเลิกการเชื่อมคลาวด์บนเครื่องนี้แล้ว");
});

$("btn-mps-copy-link")?.addEventListener("click", () => {
  const link = $("mps-magic-link")?.value || "";
  _mpsCopyText(link, "คัดลอกลิงก์เปิดบนมือถือแล้ว — เปิดใน Safari / Chrome บนมือถือได้เลย");
});

$("btn-mps-copy-key")?.addEventListener("click", () => {
  const key = ($("mps-key-input")?.value || STATE.myPortfolioSyncKey || "").trim();
  _mpsCopyText(key, `คัดลอกรหัส ${key} แล้ว`);
});

$("btn-mps-share-link")?.addEventListener("click", async () => {
  const link = $("mps-magic-link")?.value || "";
  if (!link || !navigator.share) return;
  try {
    await navigator.share({
      title: "AlphaVault — ซิงก์พอร์ตของฉัน",
      text: "เปิดลิงก์นี้บนมือถือเพื่อเชื่อมข้อมูลพอร์ต AlphaVault อัตโนมัติ",
      url: link,
    });
  } catch (_) {}
});

// ===========================================================================
// View 8: Market Pulse, Live News Sentiment & Strategy Head-to-Head Arena
// ===========================================================================
const _ARENA_PALETTE = ["#38bdf8", "#10b981", "#f59e0b", "#a855f7", "#f43f5e", "#22d3ee"];

function _escHtml(txt) {
  return String(txt || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

async function loadMarketPulse(force = false) {
  try {
    if ($("pulse-regime-verdict") && !STATE.marketPulse) {
      $("pulse-regime-verdict").textContent = "⏳ กำลังโหลดข้อมูลมหภาค FRED, Breadth 73 หุ้น และข้อมูล 54 กลยุทธ์...";
    }
    const qs = force ? "?refresh=1" : "";
    const data = await apiFetch(`/api/market-pulse${qs}`);
    STATE.marketPulse = data;
    if (!STATE.pulseNewsData && data.news_snapshot) {
      STATE.pulseNewsData = data.news_snapshot;
    }
    renderMarketPulse();
    if (force || !STATE.pulseNewsData) {
      await loadMarketPulseNews({ force });
    }
  } catch (err) {
    if ($("pulse-regime-verdict")) {
      $("pulse-regime-verdict").textContent = `โหลด Market Pulse ไม่สำเร็จ: ${err.message}`;
    }
  }
}

function renderMarketPulse() {
  const mp = STATE.marketPulse;
  if (!mp) return;
  const rg = mp.macro_regime || {};

  if ($("pulse-regime-pill")) {
    $("pulse-regime-pill").textContent = rg.regime_label || "-";
    $("pulse-regime-pill").style.borderColor = rg.regime_color || "#38bdf8";
    $("pulse-regime-pill").style.color = rg.regime_color || "#38bdf8";
  }
  if ($("pulse-asof-chip")) $("pulse-asof-chip").textContent = `ข้อมูล ณ ${mp.as_of_date || "-"}`;
  if ($("pulse-regime-score")) {
    $("pulse-regime-score").textContent = fmtNum(rg.regime_score, 0);
    $("pulse-regime-score").style.color = rg.regime_color || "#22d3ee";
  }
  if ($("pulse-regime-verdict")) $("pulse-regime-verdict").textContent = rg.verdict_th || "-";
  if ($("pulse-tracked-chip")) $("pulse-tracked-chip").textContent = `Tracked: ${mp.market_map?.total_assets_tracked || 0} Assets`;

  if ($("pulse-macro-grid")) {
    $("pulse-macro-grid").innerHTML = (rg.macro_cards || []).map((c) => `
      <div class="pulse-macro-card tone-${c.tone || "warn"}">
        <div class="kpi-label">${_escHtml(c.label)}</div>
        <div class="kpi-value" style="font-size:20px;margin:2px 0;">${_escHtml(c.value)}</div>
        <div class="kpi-sub">${_escHtml(c.sub)}</div>
      </div>
    `).join("");
  }

  if ($("pulse-regime-picks")) {
    $("pulse-regime-picks").innerHTML = (rg.regime_picks || []).map((p) => `
      <button type="button" class="pulse-pick-card" onclick="openStrategyModal('${_escHtml(p.id)}', 'robustness')">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;margin-bottom:4px;">
          <span class="badge badge-rob ${robGradeClass(p.rob_grade)}" style="font-size:10px;">Rob ${p.rob_grade || "-"} (${fmtNum(p.rob_score, 0)})</span>
          <span style="font-size:10.5px;color:${p.passed ? "#34d399" : "#94a3b8"};">${p.passed ? "STOCK ✓" : "LAB"}</span>
        </div>
        <div style="font-size:12.5px;font-weight:700;color:var(--text-main);line-height:1.3;">${_escHtml(p.name_en)}</div>
        <div style="font-size:11px;color:var(--text-muted);margin:3px 0 6px;">${_escHtml(p.name_th)}</div>
        <div style="font-family:var(--font-mono);font-size:11.5px;display:flex;justify-content:space-between;">
          <span class="text-emerald">CAGR ${fmtNum(p.cagr_pct, 1, "%")}</span>
          <span class="text-cyan">SR ${fmtNum(p.sharpe, 2)}</span>
          <span class="text-rose">${fmtNum(p.max_dd_pct, 1, "%")}</span>
        </div>
      </button>
    `).join("");
  }

  renderPulseAssetTable();
  renderPulseSectorChart();
  if (typeof renderPulseRegimeAllocation === "function") renderPulseRegimeAllocation();
  if (typeof renderPulseTailCorrChart === "function") renderPulseTailCorrChart();
  renderPulseNews();
  renderPulseConsensus();
  renderPulseArena();
  resizeVisibleCharts();
}

function renderPulseAssetTable() {
  const mp = STATE.marketPulse;
  const tbl = $("pulse-asset-table");
  if (!mp || !tbl) return;
  const mm = mp.market_map || {};
  const tab = STATE.pulseAssetTab || "indices_bonds";
  const isMovers = tab === "movers";
  $("pulse-movers-controls")?.classList.toggle("hidden", !isMovers);

  const fmtPctCell = (v) => {
    const n = Number(v);
    const cls = n > 0 ? "text-emerald" : (n < 0 ? "text-rose" : "");
    return `<td class="num ${cls}">${fmtSigned(n, 2, "%")}</td>`;
  };

  if (tab === "sectors") {
    if ($("pulse-table-title")) $("pulse-table-title").textContent = "🏭 11 กลุ่มอุตสาหกรรม GICS (คลิกกลุ่มเพื่อดูข่าวหุ้นนำกลุ่ม)";
    const rows = mm.sectors || [];
    tbl.innerHTML = `
      <thead>
        <tr>
          <th>GICS Sector / ETF</th>
          <th class="num">1D%</th>
          <th class="num">1M%</th>
          <th class="num">YTD%</th>
          <th class="num">&gt;SMA200</th>
          <th class="num">Leader</th>
        </tr>
      </thead>
      <tbody>
        ${rows.map((s) => `
          <tr onclick="pulseFilterNewsByQuery('${_escHtml(s.etf)} OR ${_escHtml(s.leader_ticker)}')">
            <td>
              <strong>${_escHtml(s.name_en)}</strong> <span class="badge badge-branch" style="font-size:10px;">${_escHtml(s.etf)}</span>
              <div style="font-size:11px;color:var(--text-muted);">${_escHtml(s.name_th)} (${s.n_stocks} หุ้น)</div>
            </td>
            ${fmtPctCell(s.chg_1d)}
            ${fmtPctCell(s.chg_1m)}
            ${fmtPctCell(s.chg_ytd)}
            <td class="num ${s.above_sma200_pct >= 60 ? "text-emerald" : (s.above_sma200_pct < 40 ? "text-rose" : "text-amber")}">${fmtNum(s.above_sma200_pct, 0, "%")}</td>
            <td class="num text-cyan">${_escHtml(s.leader_ticker)} (${fmtSigned(s.leader_1m, 1, "%")})</td>
          </tr>
        `).join("")}
      </tbody>
    `;
    return;
  }

  let rows = [];
  if (tab === "indices_bonds") {
    if ($("pulse-table-title")) $("pulse-table-title").textContent = "🏛️ ดัชนีตลาดโลกและพันธบัตร (คลิกแถวเพื่อดึงข่าว)";
    rows = mm.indices_bonds || [];
  } else if (tab === "commodities_fx_crypto") {
    if ($("pulse-table-title")) $("pulse-table-title").textContent = "🪙 ทองคำ ฟอเร็กซ์ โภคภัณฑ์ และคริปโต (คลิกแถวเพื่อดึงข่าว)";
    rows = mm.commodities_fx_crypto || [];
  } else {
    const tf = STATE.pulseMoverTf || "1m";
    if ($("pulse-table-title")) $("pulse-table-title").textContent = `🔥 Top Gainers & Losers (${tf.toUpperCase()}) ทั่วทั้งจักรวาลสินทรัพย์`;
    const mv = (mm.movers || {})[tf] || {};
    rows = [...(mv.gainers || []), ...(mv.losers || [])];
  }

  tbl.innerHTML = `
    <thead>
      <tr>
        <th>สินทรัพย์</th>
        <th class="num">ราคาล่าสุด</th>
        <th class="num">1D%</th>
        <th class="num">1M%</th>
        <th class="num">YTD%</th>
        <th class="num">RSI(14)</th>
        <th class="num">52W Range</th>
      </tr>
    </thead>
    <tbody>
      ${rows.map((r) => `
        <tr onclick="pulseFilterNewsByQuery('${_escHtml(r.ticker)}')" title="คลิกเพื่อดึงข่าวล่าสุดของ ${_escHtml(r.ticker)}">
          <td>
            <strong>${_escHtml(r.ticker)}</strong>
            <div style="font-size:11px;color:var(--text-muted);">${_escHtml(r.name)}</div>
          </td>
          <td class="num">${r.price}</td>
          ${fmtPctCell(r.chg_1d)}
          ${fmtPctCell(r.chg_1m)}
          ${fmtPctCell(r.chg_ytd)}
          <td class="num ${r.rsi14 >= 70 ? "text-rose" : (r.rsi14 <= 30 ? "text-emerald" : "")}">${fmtNum(r.rsi14, 0)}</td>
          <td class="num">
            <span class="pulse-52w-wrap">
              <span class="pulse-52w-track"><span class="pulse-52w-fill" style="width:${Math.min(100, Math.max(4, r.pos_52w_pct || 0))}%;"></span></span>
              <span style="font-size:10.5px;">${fmtNum(r.pos_52w_pct, 0, "%")}</span>
            </span>
          </td>
        </tr>
      `).join("")}
    </tbody>
  `;
}

function renderPulseSectorChart() {
  const sectors = STATE.marketPulse?.market_map?.sectors || [];
  const ch = getOrCreateChart("chart-pulse-sectors");
  if (!ch || !sectors.length) return;
  const sorted = [...sectors].reverse();
  const secShort = {
    tech: "XLK Tech",
    comm: "XLC Comm",
    cons_disc: "XLY Disc",
    cons_staples: "XLP Stap",
    health: "XLV Health",
    financials: "XLF Fin",
    industrials: "XLI Ind",
    energy: "XLE Energy",
    materials: "XLB Mat",
    utilities: "XLU Util",
    real_estate: "VNQ REIT",
  };
  ch.setOption({
    backgroundColor: "transparent",
    tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11.5 } },
    legend: { data: ["ผลตอบแทน 1M %", "% หุ้นเหนือ SMA200"], textStyle: { color: "#cbd5e1", fontSize: 11 }, top: 0 },
    grid: { left: 82, right: 20, top: 28, bottom: 26 },
    xAxis: [
      { type: "value", name: "1M%", axisLabel: { color: "#94a3b8", fontSize: 10, formatter: "{value}%" }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      { type: "value", name: "Breadth", min: 0, max: 100, show: false },
    ],
    yAxis: { type: "category", data: sorted.map((s) => secShort[s.id] || `${s.etf} ${s.name_en.split(" ")[0]}`), axisLabel: { color: "#cbd5e1", fontSize: 10.5 } },
    series: [
      {
        name: "ผลตอบแทน 1M %",
        type: "bar",
        xAxisIndex: 0,
        data: sorted.map((s) => ({ value: s.chg_1m, itemStyle: { color: s.chg_1m >= 0 ? "#10b981" : "#f43f5e", borderRadius: [0, 3, 3, 0] } })),
      },
      {
        name: "% หุ้นเหนือ SMA200",
        type: "line",
        xAxisIndex: 1,
        smooth: true,
        symbolSize: 6,
        lineStyle: { color: "#38bdf8", width: 2 },
        itemStyle: { color: "#38bdf8" },
        data: sorted.map((s) => s.above_sma200_pct),
      },
    ],
  }, true);
}

async function loadMarketPulseNews({ topic = null, query = null, force = false } = {}) {
  const activeTopic = topic !== null ? topic : (STATE.pulseNewsTopic || "market");
  const activeQuery = query !== null ? query : (STATE.pulseNewsQuery || "");
  STATE.pulseNewsTopic = activeTopic;
  STATE.pulseNewsQuery = activeQuery;

  document.querySelectorAll("#pulse-news-topics .topic-chip").forEach((b) => {
    b.classList.toggle("active", !activeQuery && b.dataset.ntopic === activeTopic);
  });

  if ($("pulse-news-grid")) {
    $("pulse-news-grid").innerHTML = `<div style="color:var(--text-muted);font-size:12.5px;padding:12px;">⏳ กำลังดึงข่าวสดจาก Google News Finance RSS และวิเคราะห์ Sentiment...</div>`;
  }

  try {
    const params = new URLSearchParams({ topic: activeTopic, limit: "20" });
    if (activeQuery) params.set("q", activeQuery);
    if (force) params.set("refresh", "1");
    if (activeTopic === "portfolio") {
      const held = Array.from(new Set((STATE.myPortfolioTrades || []).map((t) => String(t.ticker || "").trim().toUpperCase()).filter(Boolean)));
      params.set("tickers", (held.length ? held : ["NVDA", "SPY", "QQQ", "GLD", "IBIT"]).slice(0, 8).join(","));
    }
    const data = await apiFetch(`/api/market-pulse/news?${params.toString()}`);
    STATE.pulseNewsData = data;
    renderPulseNews();
  } catch (err) {
    if ($("pulse-news-grid")) {
      $("pulse-news-grid").innerHTML = `<div class="text-rose" style="font-size:12.5px;padding:12px;">ไม่สามารถดึงข่าวได้: ${_escHtml(err.message)}</div>`;
    }
  }
}

window.pulseFilterNewsByQuery = function pulseFilterNewsByQuery(q) {
  if ($("pulse-news-search")) $("pulse-news-search").value = q;
  loadMarketPulseNews({ query: q });
  $("pulse-news-form")?.scrollIntoView({ behavior: "smooth", block: "nearest" });
};

function renderPulseNews() {
  const nd = STATE.pulseNewsData;
  if (!nd || !$("pulse-news-grid")) return;
  const sm = nd.summary || {};

  if ($("pulse-news-meta")) {
    $("pulse-news-meta").textContent =
      `${nd.source || "Google News Finance RSS"} • ${nd.topic_label_th || "-"} • อัปเดต ${(nd.fetched_at || "").slice(0, 19).replace("T", " ")} UTC${nd.snapshot_fallback ? " (Snapshot)" : ""}`;
  }

  if ($("pulse-sentiment-bar")) {
    const moodCls = sm.mood_label === "BULLISH" ? "text-emerald" : (sm.mood_label === "BEARISH" ? "text-rose" : "text-cyan");
    $("pulse-sentiment-bar").innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;font-size:12px;">
        <span>ความเชื่อมั่นข่าว (${sm.total || 0} ข่าว): <strong class="${moodCls}">${sm.mood_label || "NEUTRAL"} (${fmtSigned(sm.net_sentiment_score, 1)})</strong></span>
        <span style="font-family:var(--font-mono);font-size:11.5px;">
          <span class="text-emerald">▲ Bullish ${sm.bullish_count || 0} (${fmtNum(sm.bullish_pct, 0, "%")})</span> •
          <span style="color:var(--text-muted);">● Neutral ${sm.neutral_count || 0} (${fmtNum(sm.neutral_pct, 0, "%")})</span> •
          <span class="text-rose">▼ Bearish ${sm.bearish_count || 0} (${fmtNum(sm.bearish_pct, 0, "%")})</span>
        </span>
      </div>
      <div class="pulse-sent-track">
        <div class="pulse-sent-bull" style="width:${sm.bullish_pct || 0}%"></div>
        <div class="pulse-sent-neut" style="width:${sm.neutral_pct || 0}%"></div>
        <div class="pulse-sent-bear" style="width:${sm.bearish_pct || 0}%"></div>
      </div>
    `;
  }

  const items = nd.items || [];
  if (!items.length) {
    $("pulse-news-grid").innerHTML = `<div style="color:var(--text-muted);font-size:12.5px;padding:12px;">ไม่พบข่าวสำหรับคำค้นหานี้ ลองเปลี่ยนหัวข้อหรือคำค้นด้านบนครับ</div>`;
    return;
  }

  $("pulse-news-grid").innerHTML = items.map((it) => `
    <a class="pulse-news-card" href="${_escHtml(it.url)}" target="_blank" rel="noopener noreferrer">
      <div class="pulse-news-title">${_escHtml(it.title)}</div>
      <div class="pulse-news-meta">
        <span>
          <strong>${_escHtml(it.source)}</strong> • ${_escHtml(it.age_label)}
          ${(it.matched_tickers || []).map((tk) => `<span class="badge badge-branch" style="font-size:9.5px;margin-left:4px;">${_escHtml(tk)}</span>`).join("")}
        </span>
        <span class="pulse-sent-pill ${_escHtml(it.sentiment)}">${_escHtml(it.sentiment)}</span>
      </div>
    </a>
  `).join("");
}

function renderPulseConsensus() {
  const con = STATE.marketPulse?.consensus;
  const ch = getOrCreateChart("chart-pulse-consensus");
  if (!con || !ch) return;
  if ($("pulse-consensus-chip")) {
    $("pulse-consensus-chip").textContent = `สกัดจาก Top ${con.n_strategies_sampled || 0} กลยุทธ์ (Passed & Grade A+/A)`;
  }
  const rows = [...(con.top_holdings || [])].slice(0, 12).reverse();
  ch.setOption({
    backgroundColor: "transparent",
    tooltip: {
      trigger: "axis",
      axisPointer: { type: "shadow" },
      backgroundColor: "#0f172a",
      borderColor: "#334155",
      textStyle: { color: "#e2e8f0", fontSize: 11.5 },
      formatter: (params) => {
        const idx = params?.[0]?.dataIndex ?? 0;
        const r = rows[idx];
        if (!r) return "";
        const holders = (r.strategies || []).slice(0, 4).map((h) => `${h.name_en}: ${h.weight_pct}%`).join("<br/>");
        return `<strong>${r.ticker}</strong><br/>ถือครองโดย ${r.strategy_count}/${con.n_strategies_sampled} กลยุทธ์ (${r.pct_of_top_strategies}%)<br/>น้ำหนักเฉลี่ย: ${r.avg_weight_pct}% (สูงสุด ${r.max_weight_pct}%)<hr style="margin:4px 0;border-color:#334155"/>${holders}`;
      },
    },
    grid: { left: 76, right: 32, top: 14, bottom: 26 },
    xAxis: { type: "value", axisLabel: { color: "#94a3b8", fontSize: 10, formatter: "{value}%" }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
    yAxis: { type: "category", data: rows.map((r) => `${r.ticker} (${r.strategy_count}x)`), axisLabel: { color: "#e2e8f0", fontSize: 11 } },
    series: [
      {
        name: "Consensus %",
        type: "bar",
        data: rows.map((r) => ({ value: r.pct_of_top_strategies, itemStyle: { color: r.avg_weight_pct >= 0 ? "#22d3ee" : "#f43f5e", borderRadius: [0, 4, 4, 0] } })),
        label: { show: true, position: "right", formatter: ({ dataIndex }) => `avg ${rows[dataIndex].avg_weight_pct}%`, color: "#94a3b8", fontSize: 10 },
      },
    ],
  }, true);
}

function _computePairwiseReturnCorr(strats) {
  const n = strats.length;
  const retsList = strats.map((s) => {
    const eq = s.equity || [];
    const r = [];
    for (let i = 1; i < eq.length; i++) {
      if (eq[i] !== null && eq[i - 1] !== null && eq[i - 1] > 0) r.push((eq[i] / eq[i - 1]) - 1.0);
      else r.push(null);
    }
    return r;
  });
  const cells = [];
  for (let i = 0; i < n; i++) {
    for (let j = 0; j < n; j++) {
      if (i === j) {
        cells.push([i, j, 1.0]);
        continue;
      }
      const xs = [];
      const ys = [];
      const ri = retsList[i];
      const rj = retsList[j];
      for (let k = 0; k < ri.length; k++) {
        if (ri[k] !== null && rj[k] !== null) {
          xs.push(ri[k]);
          ys.push(rj[k]);
        }
      }
      let corr = 0.0;
      if (xs.length >= 10) {
        const mx = xs.reduce((a, b) => a + b, 0) / xs.length;
        const my = ys.reduce((a, b) => a + b, 0) / ys.length;
        let num = 0;
        let vx = 0;
        let vy = 0;
        for (let k = 0; k < xs.length; k++) {
          const dx = xs[k] - mx;
          const dy = ys[k] - my;
          num += dx * dy;
          vx += dx * dx;
          vy += dy * dy;
        }
        const den = Math.sqrt(vx * vy);
        corr = den > 1e-12 ? num / den : 0.0;
      }
      cells.push([i, j, Number(corr.toFixed(2))]);
    }
  }
  return cells;
}

function renderPulseArena() {
  const arena = STATE.marketPulse?.arena;
  if (!arena || !arena.strategies?.length) return;
  const allStrats = arena.strategies;
  const byId = Object.fromEntries(allStrats.map((s) => [s.id, s]));

  if (!STATE.pulseArenaIds || !STATE.pulseArenaIds.length) {
    STATE.pulseArenaIds = allStrats.slice(0, 5).map((s) => s.id);
  }
  const activeIds = STATE.pulseArenaIds.filter((id) => Boolean(byId[id])).slice(0, 6);
  const selected = activeIds.map((id) => byId[id]);

  if ($("pulse-arena-count-chip")) {
    $("pulse-arena-count-chip").textContent = `กำลังเทียบ ${selected.length} / 6 กลยุทธ์`;
  }

  if ($("pulse-arena-picker")) {
    $("pulse-arena-picker").innerHTML = allStrats.map((s) => {
      const on = activeIds.includes(s.id);
      return `<button type="button" class="pulse-arena-chip ${on ? "active" : ""}" data-asid="${_escHtml(s.id)}">${_escHtml(s.name_en)} (${s.rob_grade || "-"})</button>`;
    }).join("");
  }

  const dates = arena.dates || [];
  const eqCh = getOrCreateChart("chart-pulse-arena-eq");
  if (eqCh) {
    eqCh.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11.5 } },
      legend: { type: "scroll", textStyle: { color: "#cbd5e1", fontSize: 10.5 }, top: 0 },
      grid: { left: 48, right: 16, top: 34, bottom: 26 },
      xAxis: { type: "category", data: dates, axisLabel: { color: "#94a3b8", fontSize: 10 } },
      yAxis: {
        type: STATE.pulseArenaScale === "log" ? "log" : "value",
        scale: true,
        axisLabel: { color: "#94a3b8", fontSize: 10 },
        splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } },
      },
      series: selected.map((s, idx) => ({
        name: s.name_en,
        type: "line",
        showSymbol: false,
        smooth: false,
        lineStyle: { width: 2, color: _ARENA_PALETTE[idx % _ARENA_PALETTE.length] },
        itemStyle: { color: _ARENA_PALETTE[idx % _ARENA_PALETTE.length] },
        data: s.equity,
      })),
    }, true);
  }

  const ddCh = getOrCreateChart("chart-pulse-arena-dd");
  if (ddCh) {
    ddCh.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11.5 } },
      legend: { type: "scroll", textStyle: { color: "#cbd5e1", fontSize: 10.5 }, top: 0 },
      grid: { left: 46, right: 16, top: 34, bottom: 26 },
      xAxis: { type: "category", data: dates, axisLabel: { color: "#94a3b8", fontSize: 10 } },
      yAxis: { type: "value", max: 0, axisLabel: { color: "#94a3b8", fontSize: 10, formatter: "{value}%" }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: selected.map((s, idx) => ({
        name: s.name_en,
        type: "line",
        showSymbol: false,
        lineStyle: { width: 1.8, color: _ARENA_PALETTE[idx % _ARENA_PALETTE.length] },
        itemStyle: { color: _ARENA_PALETTE[idx % _ARENA_PALETTE.length] },
        data: s.dd,
      })),
    }, true);
  }

  const corrCh = getOrCreateChart("chart-pulse-arena-corr");
  if (corrCh && selected.length) {
    const shortNames = selected.map((s) => s.name_en.slice(0, 14));
    const matrixData = _computePairwiseReturnCorr(selected);
    corrCh.setOption({
      backgroundColor: "transparent",
      tooltip: {
        position: "top",
        backgroundColor: "#0f172a",
        borderColor: "#334155",
        textStyle: { color: "#e2e8f0", fontSize: 11.5 },
        formatter: (p) => `${selected[p.value[0]].name_en} vs ${selected[p.value[1]].name_en}<br/>Corr = <strong>${p.value[2]}</strong>`,
      },
      grid: { left: 96, right: 16, top: 14, bottom: 48 },
      xAxis: { type: "category", data: shortNames, axisLabel: { color: "#cbd5e1", fontSize: 9.5, rotate: 22 } },
      yAxis: { type: "category", data: shortNames, axisLabel: { color: "#cbd5e1", fontSize: 9.5 } },
      visualMap: {
        min: -0.5,
        max: 1.0,
        show: false,
        inRange: { color: ["#10b981", "#1e293b", "#f59e0b", "#f43f5e"] },
      },
      series: [
        {
          type: "heatmap",
          data: matrixData,
          label: { show: true, color: "#f8fafc", fontSize: 10.5 },
        },
      ],
    }, true);
  }

  if ($("pulse-arena-table")) {
    $("pulse-arena-table").innerHTML = `
      <thead>
        <tr>
          <th>กลยุทธ์</th>
          <th class="num">Rob</th>
          <th class="num">CAGR</th>
          <th class="num">Sharpe / Smart</th>
          <th class="num">PSR</th>
          <th class="num">Omega / Sortino</th>
          <th class="num">MDD / MC95</th>
          <th class="num">Kelly½</th>
        </tr>
      </thead>
      <tbody>
        ${selected.map((s) => `
          <tr style="cursor:pointer;" onclick="openStrategyModal('${_escHtml(s.id)}', 'robustness')">
            <td><strong>${_escHtml(s.name_en)}</strong></td>
            <td class="num"><span class="badge badge-rob ${robGradeClass(s.rob_grade)}" style="font-size:10px;">${s.rob_grade || "-"} (${fmtNum(s.rob_score, 0)})</span></td>
            <td class="num text-emerald">${fmtNum(s.cagr_pct, 1, "%")}</td>
            <td class="num">${fmtNum(s.sharpe, 2)} / ${fmtNum(s.smart_sharpe, 2)}</td>
            <td class="num text-cyan">${fmtNum(s.psr_0_pct, 1, "%")}</td>
            <td class="num">${fmtNum(s.omega_ratio, 2)} / ${fmtNum(s.sortino, 2)}</td>
            <td class="num text-rose">${fmtNum(s.max_dd_pct, 1, "%")} / ${fmtNum(s.mc_dd_95_pct, 1, "%")}</td>
            <td class="num text-cyan">${fmtNum(s.half_kelly_x, 2, "x")}</td>
          </tr>
        `).join("")}
      </tbody>
    `;
  }
}

$("btn-pulse-refresh")?.addEventListener("click", () => loadMarketPulse(true));

document.querySelectorAll("#pulse-asset-tabs .topic-chip").forEach((btn) => {
  btn.addEventListener("click", () => {
    STATE.pulseAssetTab = btn.dataset.patab || "indices_bonds";
    document.querySelectorAll("#pulse-asset-tabs .topic-chip").forEach((b) => b.classList.toggle("active", b === btn));
    renderPulseAssetTable();
  });
});

$("pulse-mover-tf")?.addEventListener("change", (e) => {
  STATE.pulseMoverTf = e.target.value || "1m";
  renderPulseAssetTable();
});

document.querySelectorAll("#pulse-news-topics .topic-chip").forEach((btn) => {
  btn.addEventListener("click", () => {
    if ($("pulse-news-search")) $("pulse-news-search").value = "";
    loadMarketPulseNews({ topic: btn.dataset.ntopic || "market", query: "" });
  });
});

$("pulse-news-form")?.addEventListener("submit", (e) => {
  e.preventDefault();
  loadMarketPulseNews({ query: $("pulse-news-search")?.value?.trim() || "" });
});

$("btn-pulse-news-clear")?.addEventListener("click", () => {
  if ($("pulse-news-search")) $("pulse-news-search").value = "";
  loadMarketPulseNews({ topic: "market", query: "" });
});

$("pulse-arena-picker")?.addEventListener("click", (e) => {
  const chip = e.target.closest("[data-asid]");
  if (!chip) return;
  const sid = chip.dataset.asid;
  let cur = [...(STATE.pulseArenaIds || [])];
  if (cur.includes(sid)) {
    if (cur.length <= 2) {
      showToast("ต้องเลือกกลยุทธ์อย่างน้อย 2 ตัวใน Arena");
      return;
    }
    cur = cur.filter((x) => x !== sid);
  } else {
    if (cur.length >= 6) {
      cur.shift();
    }
    cur.push(sid);
  }
  STATE.pulseArenaIds = cur;
  renderPulseArena();
});

document.querySelectorAll("#pulse-arena-presets [data-apreset]").forEach((btn) => {
  btn.addEventListener("click", () => {
    const all = STATE.marketPulse?.arena?.strategies || [];
    const byId = Object.fromEntries(all.map((s) => [s.id, s]));
    const mode = btn.dataset.apreset;
    if (mode === "top5") {
      STATE.pulseArenaIds = all.slice(0, 5).map((s) => s.id);
    } else if (mode === "flagship") {
      STATE.pulseArenaIds = ["apex_kelly_cash_1x", "quant_vi_quality_compounder", "stock_clenow_mom_rot", "dalio_all_weather_dynamic"].filter((x) => byId[x]);
    } else if (mode === "exness") {
      STATE.pulseArenaIds = ["ai_exness_uncorr_nexus_ls", "ai_exness_apex_macro_ls", "exness_xau_macro_ls", "ai_exness_gold_barbell_ls", "exness_tsmom_ls"].filter((x) => byId[x]);
    }
    renderPulseArena();
  });
});

$("btn-arena-linear")?.addEventListener("click", () => {
  STATE.pulseArenaScale = "linear";
  $("btn-arena-linear")?.classList.add("active");
  $("btn-arena-log")?.classList.remove("active");
  renderPulseArena();
});

$("btn-arena-log")?.addEventListener("click", () => {
  STATE.pulseArenaScale = "log";
  $("btn-arena-log")?.classList.add("active");
  $("btn-arena-linear")?.classList.remove("active");
  renderPulseArena();
});

// ===========================================================================
// Alpha Regeneration & Self-Healing Replacement Engine Controller
// ===========================================================================
async function loadAlphaRegenOverview(force = false) {
  try {
    if ($("regen-status-badge") && !STATE.alphaRegen) {
      $("regen-status-badge").textContent = "กำลังโหลดแผนกู้คืน...";
    }
    const qs = force ? "?refresh=1" : "";
    const data = await apiFetch(`/api/alpha-regen/overview${qs}`);
    STATE.alphaRegen = data;
    if (!STATE.regenSelectedId) {
      STATE.regenSelectedId = (data.red_ids || [])[0] || (data.yellow_ids || [])[0] || null;
    }
    renderAlphaRegenDashboard();
  } catch (err) {
    if ($("regen-status-badge")) $("regen-status-badge").textContent = `โหลดไม่สำเร็จ: ${err.message}`;
  }
}

function renderAlphaRegenDashboard() {
  const ar = STATE.alphaRegen;
  if (!ar || !$("regen-kpi-grid")) return;
  const sm = ar.summary || {};
  const sh = ar.self_healing || {};
  const ap = sh.alpha_preserved || {};

  if ($("regen-status-badge")) {
    $("regen-status-badge").textContent = `Deep Plans: ${sm.deep_plans_built || 0}/${sm.red_count || 0} RED • Overrides: ${sm.active_overrides_count || 0}`;
  }
  if ($("regen-overrides-chip")) {
    $("regen-overrides-chip").textContent = `Active Overrides: ${sm.active_overrides_count || 0} • Events: ${sm.history_count || 0}`;
  }

  $("regen-kpi-grid").innerHTML = `
    <div class="kpi-card gov-kpi-red-card">
      <div class="kpi-label">🔴/🟡 กลยุทธ์ที่รอฟื้นฟู / ทดแทน</div>
      <div class="kpi-value text-rose">${sm.red_count || 0} <span style="font-size:15px;color:var(--amber);">RED / ${sm.yellow_count || 0} YEL</span></div>
      <div class="kpi-sub">Recalibrate OK: ${sm.recalibrate_ok_count || 0} • Challenger Wins: ${sm.challenger_win_count || 0}</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">⚡ Self-Healing OOS Sharpe Gain</div>
      <div class="kpi-value ${(ap.oos_sharpe_gain ?? 0) >= 0 ? "text-emerald" : "text-amber"}">${fmtSigned(ap.oos_sharpe_gain, 2)}</div>
      <div class="kpi-sub">Full SR: ${fmtNum(sh.static_basket?.full?.sharpe, 2)} → ${fmtNum(sh.self_healing?.full?.sharpe, 2)} (${fmtSigned(ap.sharpe_gain, 2)})</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">🛡️ Self-Healing MaxDD Protection</div>
      <div class="kpi-value text-cyan">${fmtNum(sh.self_healing?.full?.max_dd_pct, 1, "%")}</div>
      <div class="kpi-sub">Static RED DD: ${fmtNum(sh.static_basket?.full?.max_dd_pct, 1, "%")} (Δ ${fmtSigned(ap.dd_saved_pct, 2, "%")})</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">🔁 จำนวนการสลับอัตโนมัติ (Causal)</div>
      <div class="kpi-value text-indigo">${ap.n_switches || 0} <span style="font-size:14px;color:var(--text-muted);">ครั้ง</span></div>
      <div class="kpi-sub">CAGR: ${fmtNum(sh.static_basket?.full?.cagr_pct, 1, "%")} → ${fmtNum(sh.self_healing?.full?.cagr_pct, 1, "%")}</div>
    </div>
  `;

  if ($("regen-healing-chip")) {
    $("regen-healing-chip").textContent = `${sh.n_slots || 0} Slots • OOS SR Δ ${fmtSigned(ap.oos_sharpe_gain, 2)}`;
  }
  const cv = sh.curves || {};
  const healCh = getOrCreateChart("chart-regen-healing");
  if (healCh && cv.dates?.length) {
    healCh.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11.5 } },
      legend: { top: 0, textStyle: { color: "#cbd5e1", fontSize: 10.5 }, data: ["Self-Healing Auto-Replace", "Static RED Basket", "SPY"] },
      grid: { left: 48, right: 16, top: 30, bottom: 24 },
      xAxis: { type: "category", data: cv.dates, axisLabel: { color: "#94a3b8", fontSize: 10 } },
      yAxis: { type: "value", scale: true, axisLabel: { color: "#94a3b8", fontSize: 10 }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [
        { name: "Self-Healing Auto-Replace", type: "line", showSymbol: false, lineStyle: { width: 2.4, color: "#10b981" }, data: cv.healing_eq },
        { name: "Static RED Basket", type: "line", showSymbol: false, lineStyle: { width: 1.8, color: "#f43f5e", type: "dashed" }, data: cv.static_eq },
        { name: "SPY", type: "line", showSymbol: false, lineStyle: { width: 1.3, color: "#94a3b8", type: "dotted" }, data: cv.spy_eq },
      ],
    }, true);
  }

  const sws = sh.switch_events || [];
  if ($("regen-switches-chip")) $("regen-switches-chip").textContent = `${ap.n_switches || 0} Switches`;
  if ($("regen-switches-table")) {
    $("regen-switches-table").innerHTML = sws.length ? `
      <thead><tr><th>วันที่</th><th>ออกจาก (Decaying)</th><th>สลับไป (Healthy)</th><th class="num">SR เดิม → ใหม่</th></tr></thead>
      <tbody>
        ${sws.slice(0, 18).map((ev) => `
          <tr>
            <td class="num" style="font-size:11px;">${_escHtml(ev.date)}</td>
            <td class="text-rose" style="font-size:11px;">${_escHtml(String(ev.old_name || ev.old_id).slice(0, 22))}</td>
            <td class="text-emerald" style="font-size:11px;">${_escHtml(String(ev.new_name || ev.new_id).slice(0, 22))}</td>
            <td class="num" style="font-size:11px;">${fmtNum(ev.old_1y_sharpe, 2)} → ${fmtNum(ev.new_1y_sharpe, 2)}</td>
          </tr>
        `).join("")}
      </tbody>
    ` : `<tbody><tr><td style="color:var(--text-muted);padding:12px;">ยังไม่พบการสลับในรอบจำลอง</td></tr></tbody>`;
  }

  // Populate strategy selector & quick RED chips
  const allStrats = STATE.overview?.strategies || [];
  const sel = $("regen-strategy-select");
  if (sel) {
    const redSet = new Set(ar.red_ids || []);
    const yelSet = new Set(ar.yellow_ids || []);
    const ordered = [...allStrats].sort((a, b) => {
      const ra = redSet.has(a.id) ? 3 : (yelSet.has(a.id) ? 2 : 1);
      const rb = redSet.has(b.id) ? 3 : (yelSet.has(b.id) ? 2 : 1);
      return rb - ra || (a.oos_sharpe ?? 0) - (b.oos_sharpe ?? 0);
    });
    sel.innerHTML = ordered.map((s) => {
      const tag = redSet.has(s.id) ? "🔴" : (yelSet.has(s.id) ? "🟡" : "🟢");
      return `<option value="${_escHtml(s.id)}">${tag} ${_escHtml(s.name_en)} (${s.id})</option>`;
    }).join("");
    if (STATE.regenSelectedId) sel.value = STATE.regenSelectedId;
  }

  if ($("regen-red-chips")) {
    $("regen-red-chips").innerHTML = (ar.red_ids || []).map((sid) => {
      const p = ar.plans?.[sid];
      const lbl = p?.name_en ? p.name_en.split("(")[0].trim().slice(0, 22) : sid;
      const act = p?.primary_action === "RECALIBRATE" ? "🧪" : (p?.primary_action === "SYNTHESIZE" ? "🚀" : "🔄");
      return `<button type="button" class="regen-chip ${sid === STATE.regenSelectedId ? "active" : ""}" data-rsid="${_escHtml(sid)}">${act} ${_escHtml(lbl)}</button>`;
    }).join("");
  }

  const hist = ar.history || [];
  if ($("regen-history-table")) {
    $("regen-history-table").innerHTML = hist.length ? `
      <thead><tr><th>เวลา</th><th>กลยุทธ์</th><th>การกระทำ</th><th>สรุปผล</th></tr></thead>
      <tbody>
        ${hist.map((h) => `
          <tr>
            <td class="num" style="font-size:11px;">${_escHtml(String(h.created_at || "").slice(0, 19).replace("T", " "))}</td>
            <td><strong>${_escHtml(h.strategy_id)}</strong></td>
            <td><span class="badge badge-branch" style="font-size:10px;">${_escHtml(h.action_type)}</span></td>
            <td style="font-size:11.5px;">${_escHtml(h.summary_th)}</td>
          </tr>
        `).join("")}
      </tbody>
    ` : `<tbody><tr><td style="color:var(--text-muted);padding:10px;">ยังไม่มีประวัติการบันทึกพารามิเตอร์ใหม่หรือบรรจุ Challenger — เลือกกลยุทธ์ด้านบนเพื่อเริ่มกู้คืนได้ทันที</td></tr></tbody>`;
  }

  if (STATE.regenSelectedId) {
    renderRegenActivePlan(ar.plans?.[STATE.regenSelectedId] || STATE.regenActivePlan);
  }
}

function renderRegenActivePlan(plan) {
  STATE.regenActivePlan = plan || null;
  if (!$("regen-recommendation-banner")) return;
  if (!plan) {
    $("regen-recommendation-banner").textContent = "กดปุ่ม '🧬 สแกน 3 ขั้นตอนสด' เพื่อค้นหาพารามิเตอร์ใหม่และผู้ท้าชิงรุ่นใหม่สำหรับกลยุทธ์นี้";
    $("regen-stage1-body").innerHTML = "-";
    $("regen-stage2-body").innerHTML = "-";
    $("regen-stage3-body").innerHTML = "-";
    $("btn-regen-apply-params")?.classList.add("hidden");
    $("btn-regen-revert-params")?.classList.add("hidden");
    return;
  }

  const cm = plan.current_metrics || {};
  $("regen-recommendation-banner").innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
      <div>
        <strong>${_escHtml(plan.name_en)}</strong> ${govPillHtml(plan.tier)}
        ${plan.has_override ? `<span class="badge badge-ai" style="font-size:10px;">OVERRIDE ACTIVE</span>` : ""}
        <div style="margin-top:3px;">${_escHtml(plan.primary_headline_th)}</div>
      </div>
      <div style="font-family:var(--font-mono);font-size:11.5px;color:var(--text-muted);">
        OOS SR: ${fmtNum(cm.oos_sharpe, 2)} • CUSUM: ${fmtNum(cm.cusum, 2)} • MDD: ${fmtNum(cm.max_dd_pct, 1, "%")}
      </div>
    </div>
  `;

  // Stage 1: Walk-Forward Re-Calibration
  const s1 = plan.stage1_recalibration || {};
  const hasS1 = s1.before_metrics && s1.after_metrics;
  if (hasS1) {
    const bm = s1.before_metrics;
    const am = s1.after_metrics;
    const dlt = s1.deltas || {};
    const paramPills = Object.entries(s1.best_params || {}).map(([k, v]) =>
      `<span class="regen-params-pill">${_escHtml(k)}=${_escHtml(v)}</span>`
    ).join(" ");
    $("regen-stage1-body").innerHTML = `
      <div style="margin-bottom:6px;">
        <span class="badge ${s1.status === "RECALIBRATE_OK" ? "badge-pass" : "badge-rescue"}">${_escHtml(s1.status)}</span>
        <span style="font-size:11px;color:var(--text-muted);margin-left:6px;">สแกน ${s1.candidates_tested || 0} ชุด</span>
      </div>
      <p style="margin:4px 0 8px;">${_escHtml(s1.verdict_th || "")}</p>
      <table class="data-table compact" style="margin-bottom:6px;">
        <thead><tr><th>ตัวชี้วัด</th><th class="num">เดิม</th><th class="num">ใหม่</th><th class="num">Δ</th></tr></thead>
        <tbody>
          <tr><td>OOS Sharpe</td><td class="num">${fmtNum(bm.oos_sharpe, 2)}</td><td class="num text-emerald">${fmtNum(am.oos_sharpe, 2)}</td><td class="num ${(dlt.oos_sharpe ?? 0) >= 0 ? "text-emerald" : "text-rose"}">${fmtSigned(dlt.oos_sharpe, 2)}</td></tr>
          <tr><td>CAGR %</td><td class="num">${fmtNum(bm.cagr_pct, 1, "%")}</td><td class="num">${fmtNum(am.cagr_pct, 1, "%")}</td><td class="num">${fmtSigned(dlt.cagr_pct, 1, "%")}</td></tr>
          <tr><td>CUSUM / Tier</td><td class="num">${fmtNum(bm.cusum, 2)} (${bm.tier})</td><td class="num">${fmtNum(am.cusum, 2)} (${am.tier})</td><td class="num">${fmtSigned(dlt.cusum, 2)}</td></tr>
          <tr><td>WFER</td><td class="num">${fmtNum(bm.wfer, 2)}</td><td class="num">${fmtNum(am.wfer, 2)}</td><td class="num">${fmtSigned((am.wfer ?? 0) - (bm.wfer ?? 0), 2)}</td></tr>
        </tbody>
      </table>
      <div style="display:flex;flex-wrap:wrap;gap:4px;">${paramPills}</div>
    `;
    const eqCmp = s1.equity_comparison || {};
    const cmpCh = getOrCreateChart("chart-regen-compare");
    if (cmpCh && eqCmp.dates?.length) {
      cmpCh.setOption({
        backgroundColor: "transparent",
        tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11 } },
        legend: { top: 0, textStyle: { color: "#cbd5e1", fontSize: 10 }, data: ["เดิม", "ใหม่ (Re-Cal)"] },
        grid: { left: 40, right: 10, top: 24, bottom: 20 },
        xAxis: { type: "category", data: eqCmp.dates, axisLabel: { color: "#94a3b8", fontSize: 9 } },
        yAxis: { type: "value", scale: true, axisLabel: { color: "#94a3b8", fontSize: 9 }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
        series: [
          { name: "เดิม", type: "line", showSymbol: false, lineStyle: { color: "#f43f5e", width: 1.5, type: "dashed" }, data: eqCmp.before_eq },
          { name: "ใหม่ (Re-Cal)", type: "line", showSymbol: false, lineStyle: { color: "#10b981", width: 2 }, data: eqCmp.after_eq },
        ],
      }, true);
    }
    $("btn-regen-apply-params")?.classList.toggle("hidden", !s1.best_params);
  } else {
    $("regen-stage1-body").innerHTML = `<p style="color:var(--text-muted);">${_escHtml(s1.verdict_th || "รอการสแกน 3 ขั้นตอนสด")}</p>`;
    $("btn-regen-apply-params")?.classList.add("hidden");
  }
  $("btn-regen-revert-params")?.classList.toggle("hidden", !plan.has_override);

  // Stage 2: Drop-In Replacements
  const reps = plan.stage2_replacements || [];
  $("regen-stage2-body").innerHTML = reps.length ? reps.map((r) => `
    <div class="regen-item-card">
      <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;">
        <strong>${_escHtml(r.name_en)}</strong>
        ${govPillHtml(r.tier)}
      </div>
      <div style="font-size:11px;color:var(--text-muted);margin:2px 0 5px;">${_escHtml(r.reason_th)}</div>
      <div style="font-family:var(--font-mono);font-size:11px;display:flex;gap:8px;flex-wrap:wrap;margin-bottom:6px;">
        <span class="text-emerald">OOS ${fmtNum(r.oos_sharpe, 2)}</span>
        <span class="text-cyan">CAGR ${fmtNum(r.cagr_pct, 1, "%")}</span>
        <span class="text-rose">MDD ${fmtNum(r.max_dd_pct, 1, "%")}</span>
        <span>Corr ${fmtSigned(r.corr_with_old, 2)}</span>
      </div>
      <div class="inline-actions" style="flex-wrap:wrap;">
        <button type="button" class="btn btn-primary btn-xs" onclick="swapRegenIntoHrp('${_escHtml(plan.strategy_id)}', '${_escHtml(r.id)}')">🔄 สลับเข้า HRP Factory</button>
        <button type="button" class="btn btn-outline btn-xs" onclick="openStrategyModal('${_escHtml(r.id)}', 'robustness')">เจาะลึก</button>
      </div>
    </div>
  `).join("") : `<div style="color:var(--text-muted);">ไม่พบตัวแทนสุขภาพดีในตอนนี้</div>`;

  // Stage 3: Next-Gen Synthesized Challengers
  const chs = plan.stage3_challengers || [];
  $("regen-stage3-body").innerHTML = chs.length ? chs.map((c, idx) => `
    <div class="regen-item-card">
      <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;">
        <strong>${_escHtml(c.name_en)}</strong>
        <span class="badge ${c.beats_baseline ? "badge-pass" : "badge-branch"}" style="font-size:10px;">${c.beats_baseline ? "BEATS OLD" : c.tier}</span>
      </div>
      <div style="font-size:11px;color:var(--text-muted);margin:2px 0 5px;">${_escHtml(c.summary_th)}</div>
      <div style="font-family:var(--font-mono);font-size:11px;display:flex;gap:8px;flex-wrap:wrap;margin-bottom:6px;">
        <span class="text-emerald">OOS ${fmtNum(c.oos_sharpe, 2)}</span>
        <span class="text-cyan">CAGR ${fmtNum(c.cagr_pct, 1, "%")}</span>
        <span class="text-rose">MDD ${fmtNum(c.max_dd_pct, 1, "%")}</span>
      </div>
      <button type="button" class="btn btn-outline btn-xs" onclick="promoteRegenChallenger('${_escHtml(plan.strategy_id)}', ${idx})">🚀 สร้าง &amp; บรรจุเข้า Strategy Stock</button>
    </div>
  `).join("") : `<div style="color:var(--text-muted);">กดปุ่ม '🧬 สแกน 3 ขั้นตอนสด' เพื่อสังเคราะห์สถาปัตยกรรมรุ่นใหม่บนสินทรัพย์ชุดเดียวกับตัวเดิม</div>`;

  resizeVisibleCharts();
}

async function runDeepRegenScan(sid) {
  if (!sid) return;
  const btn = $("btn-regen-scan");
  if (btn) {
    btn.disabled = true;
    btn.textContent = "⏳ กำลังสแกน 3 ขั้นตอน...";
  }
  STATE._interactiveBusy = true;
  try {
    const plan = await apiFetch(`/api/alpha-regen/diagnose/${encodeURIComponent(sid)}`, {
      method: "POST",
      body: JSON.stringify({ max_candidates: 8 }),
    });
    if (STATE.alphaRegen) {
      STATE.alphaRegen.plans = STATE.alphaRegen.plans || {};
      STATE.alphaRegen.plans[sid] = plan;
    }
    STATE.regenSelectedId = sid;
    renderRegenActivePlan(plan);
    showToast(plan.cloud_snapshot ? "แสดงแผนกู้คืนจาก Cloud Snapshot ล่าสุด" : `สแกน 3 ขั้นตอนของ ${sid} เสร็จสิ้น: ${plan.primary_action}`);
  } catch (err) {
    showToast(`สแกน 3 ขั้นตอนไม่สำเร็จ: ${err.message}`);
  } finally {
    STATE._interactiveBusy = false;
    if (btn) {
      btn.disabled = false;
      btn.textContent = "🧬 สแกน 3 ขั้นตอนสด";
    }
  }
}

async function applyRegenParams() {
  const plan = STATE.regenActivePlan;
  const bestParams = plan?.stage1_recalibration?.best_params;
  if (!plan || !bestParams) return;
  const btn = $("btn-regen-apply-params");
  if (btn) { btn.disabled = true; btn.textContent = "⏳ กำลังบันทึก & ตรวจ Robustness..."; }
  STATE._interactiveBusy = true;
  try {
    const res = await apiFetch("/api/alpha-regen/apply", {
      method: "POST",
      body: JSON.stringify({ action: "apply_params", strategy_id: plan.strategy_id, params: bestParams, reason_th: plan.stage1_recalibration?.verdict_th || "" }),
    });
    STATE.overview = res.overview;
    STATE.governance = res.governance;
    if (STATE.alphaRegen) {
      STATE.alphaRegen.overrides = res.overrides;
      STATE.alphaRegen.history = res.history;
      STATE.alphaRegen.summary.active_overrides_count = Object.keys(res.overrides || {}).length;
    }
    renderOverview();
    renderGovernanceDashboard();
    await loadAlphaRegenOverview(true);
    showToast(`บันทึกพารามิเตอร์ใหม่ให้ ${plan.strategy_id} และอัปเดตผลทดสอบแล้ว`);
  } catch (err) {
    showToast(`ไม่สามารถบันทึกได้: ${err.message}`);
  } finally {
    STATE._interactiveBusy = false;
    if (btn) { btn.disabled = false; btn.textContent = "💾 บันทึกพารามิเตอร์ใหม่แทนตัวเก่า"; }
  }
}

async function revertRegenParams() {
  const plan = STATE.regenActivePlan;
  if (!plan) return;
  STATE._interactiveBusy = true;
  try {
    const res = await apiFetch("/api/alpha-regen/apply", {
      method: "POST",
      body: JSON.stringify({ action: "revert_params", strategy_id: plan.strategy_id }),
    });
    STATE.overview = res.overview;
    STATE.governance = res.governance;
    renderOverview();
    renderGovernanceDashboard();
    await loadAlphaRegenOverview(true);
    showToast(`คืนค่าตั้งต้น (Default) ให้ ${plan.strategy_id} เรียบร้อยแล้ว`);
  } catch (err) {
    showToast(`คืนค่าตั้งต้นไม่สำเร็จ: ${err.message}`);
  } finally {
    STATE._interactiveBusy = false;
  }
}

window.promoteRegenChallenger = async function promoteRegenChallenger(sid, idx) {
  const ch = STATE.regenActivePlan?.stage3_challengers?.[idx];
  if (!ch) return;
  STATE._interactiveBusy = true;
  try {
    const res = await apiFetch("/api/alpha-regen/apply", {
      method: "POST",
      body: JSON.stringify({ action: "promote_challenger", strategy_id: sid, challenger: ch }),
    });
    STATE.overview = res.overview;
    STATE.governance = res.governance;
    renderOverview();
    renderGovernanceDashboard();
    await loadAlphaRegenOverview(true);
    showToast(`บรรจุกลยุทธ์รุ่นใหม่ ${ch.name_en} เข้าคลังเรียบร้อยแล้ว!`);
  } catch (err) {
    showToast(`บรรจุกลยุทธ์ใหม่ไม่สำเร็จ: ${err.message}`);
  } finally {
    STATE._interactiveBusy = false;
  }
};

window.swapRegenIntoHrp = function swapRegenIntoHrp(oldId, newId) {
  if (!STATE.factorySelectedIds) STATE.factorySelectedIds = new Set();
  STATE.factorySelectedIds.delete(oldId);
  STATE.factorySelectedIds.add(newId);
  if (STATE.overview?.strategies) {
    renderFactoryStrategySelector(STATE.overview.strategies);
  }
  buildMultiStrategyPortfolio();
  $("hrp-builder-panel")?.scrollIntoView({ behavior: "smooth", block: "start" });
  showToast(`สลับ ${oldId} → ${newId} เข้า HRP Factory และสร้างพอร์ตใหม่แล้ว`);
};

window.jumpToAlphaRegen = async function jumpToAlphaRegen(sid) {
  $("strategy-modal")?.classList.add("hidden");
  const factoryBtn = document.querySelector('.nav-tab[data-view="factory"]');
  if (factoryBtn && !factoryBtn.classList.contains("active")) factoryBtn.click();
  STATE.regenSelectedId = sid;
  if (!STATE.alphaRegen) {
    await loadAlphaRegenOverview(false);
  } else {
    renderAlphaRegenDashboard();
  }
  $("alpha-regen-panel")?.scrollIntoView({ behavior: "smooth", block: "start" });
  const existing = STATE.alphaRegen?.plans?.[sid];
  if (!existing || !existing.deep_scanned) {
    runDeepRegenScan(sid);
  }
};

$("btn-regen-refresh")?.addEventListener("click", () => loadAlphaRegenOverview(true));
$("regen-strategy-select")?.addEventListener("change", (e) => {
  STATE.regenSelectedId = e.target.value;
  document.querySelectorAll("#regen-red-chips .regen-chip").forEach((c) => c.classList.toggle("active", c.dataset.rsid === STATE.regenSelectedId));
  renderRegenActivePlan(STATE.alphaRegen?.plans?.[STATE.regenSelectedId] || null);
});
$("regen-red-chips")?.addEventListener("click", (e) => {
  const chip = e.target.closest("[data-rsid]");
  if (!chip) return;
  const sid = chip.dataset.rsid;
  STATE.regenSelectedId = sid;
  if ($("regen-strategy-select")) $("regen-strategy-select").value = sid;
  document.querySelectorAll("#regen-red-chips .regen-chip").forEach((c) => c.classList.toggle("active", c === chip));
  renderRegenActivePlan(STATE.alphaRegen?.plans?.[sid] || null);
});
$("btn-regen-scan")?.addEventListener("click", () => runDeepRegenScan($("regen-strategy-select")?.value || STATE.regenSelectedId));
$("btn-regen-apply-params")?.addEventListener("click", applyRegenParams);
$("btn-regen-revert-params")?.addEventListener("click", revertRegenParams);

// ===========================================================================
// Alpha Regeneration: Walk-Forward Re-Optimization Cadence Lab
// ===========================================================================
const CADENCE_LINE_STYLE = {
  static: { label: "Static (ไม่เปลี่ยน)", color: "#94a3b8", width: 2.0, dashed: true },
  "1M":   { label: "1M (รายเดือน)", color: "#f43f5e", width: 1.5, dashed: false },
  "3M":   { label: "3M (รายไตรมาส)", color: "#f59e0b", width: 1.6, dashed: false },
  "1Y":   { label: "1Y (รายปี)", color: "#10b981", width: 2.3, dashed: false },
  "3Y":   { label: "3Y (ทุก 3 ปี)", color: "#38bdf8", width: 2.1, dashed: false },
  "5Y":   { label: "5Y (ทุก 5 ปี)", color: "#a855f7", width: 1.9, dashed: false },
};

async function loadAlphaRegenCadence(force = false) {
  try {
    const snap = await apiFetch(force ? "/api/alpha-regen/cadence-study?refresh=1" : "/api/alpha-regen/cadence-study");
    STATE.cadenceSnap = snap;
    _populateCadenceStrategySelect(snap);
    if (snap.default_aggregate) {
      renderCadencePanel(snap.default_aggregate);
    }
  } catch (err) {
    if ($("cadence-verdict-banner")) {
      $("cadence-verdict-banner").textContent = `โหลดข้อมูลห้องทดลองความถี่ไม่สำเร็จ: ${err.message}`;
    }
  }
}

function _populateCadenceStrategySelect(snap) {
  const sel = $("cadence-strategy-select");
  if (!sel || !snap) return;
  const instantIds = new Set(snap.available_instant_ids || snap.benchmark_ids || []);
  const allStrats = STATE.overview?.strategies || [];
  const prev = sel.value || "ALL";
  const opts = [`<option value="ALL">📊 ภาพรวมเฉลี่ย ${instantIds.size || 8} กลยุทธ์ (Cross-Strategy Proof)</option>`];
  const instItems = [];
  const otherItems = [];
  (allStrats.length ? allStrats : Array.from(instantIds).map((id) => ({ id, name_en: id }))).forEach((s) => {
    if (instantIds.has(s.id)) instItems.push(s);
    else otherItems.push(s);
  });
  if (instItems.length) {
    opts.push(`<optgroup label="⚡ โหลดทันที (Instant on Local & Cloud)">` +
      instItems.map((s) => `<option value="${_escHtml(s.id)}">⚡ ${_escHtml(String(s.name_en || s.id).slice(0, 38))} (${_escHtml(s.id)})</option>`).join("") +
      `</optgroup>`);
  }
  if (otherItems.length) {
    opts.push(`<optgroup label="🧪 คำนวณสดบน Local (69 กลยุทธ์)">` +
      otherItems.map((s) => `<option value="${_escHtml(s.id)}">🧪 ${_escHtml(String(s.name_en || s.id).slice(0, 38))} (${_escHtml(s.id)})</option>`).join("") +
      `</optgroup>`);
  }
  sel.innerHTML = opts.join("");
  if ([...sel.options].some((o) => o.value === prev)) sel.value = prev;
}

function renderCadencePanel(res) {
  if (!res || res.error) return;
  STATE.cadenceActiveRes = res;
  const rows = res.comparison_rows || [];
  const rowMap = Object.fromEntries(rows.map((r) => [r.id, r]));
  const bestR = rowMap[res.best_cadence_id] || rows[0] || {};
  const bestOosR = rowMap[res.best_oos_cadence_id] || rows[0] || {};
  const bestRobR = rowMap[res.best_rob_cadence_id] || rows[0] || {};
  const stR = rowMap.static || rows[0] || {};
  const r1m = rowMap["1M"] || {};

  if ($("cadence-best-badge")) {
    $("cadence-best-badge").textContent = `ชนะ: ${bestR.label || "-"} (SR ${fmtNum(bestR.sharpe, 2)} • Rob ${fmtNum(bestRobR.wf_rob_score, 0)})`;
  }
  if ($("cadence-verdict-banner")) {
    $("cadence-verdict-banner").innerHTML = `<strong>${_escHtml(res.strategy_name || "")}</strong> • ${_escHtml(res.verdict_th || "")}`;
  }
  if ($("cadence-kpi-grid")) {
    const isAgg = res.mode === "aggregate";
    $("cadence-kpi-grid").innerHTML = `
      <div class="kpi-card">
        <div class="kpi-label">ชนะเลิศ Sharpe / OOS 2020+</div>
        <div class="kpi-value text-emerald" style="font-size:16px;">${_escHtml(bestR.label || "-")}</div>
        <div class="kpi-sub">SR ${fmtNum(bestR.sharpe, 2)} (${fmtSigned(bestR.delta_sharpe, 2)} vs Static) • OOS Best: ${_escHtml(bestOosR.id || "-")} (${fmtNum(bestOosR.oos_sharpe, 2)})</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Robustness สูงสุด (5-Pillar)</div>
        <div class="kpi-value text-cyan" style="font-size:16px;">${_escHtml(bestRobR.id || "-").toUpperCase()} • ${fmtNum(bestRobR.wf_rob_score, 1)} (${_escHtml(bestRobR.wf_rob_grade || "-")})</div>
        <div class="kpi-sub">DSR ${fmtNum(bestRobR.dsr_pct, 1, "%")} • ${bestRobR.pbo_pct != null ? `PBO ${fmtNum(bestRobR.pbo_pct, 0, "%")}` : "No Search Overfit"}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Overfit Decay (1M: Train → Fwd SR)</div>
        <div class="kpi-value text-amber" style="font-size:17px;">${fmtSigned(r1m.overfit_decay_sr, 2)} SR</div>
        <div class="kpi-sub">1M PBO ${fmtNum(r1m.pbo_pct, 0, "%")} • WFE ${fmtNum(r1m.wfe_pct, 0, "%")} • ${_escHtml(r1m.overfit_verdict || "-")}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">ชนะ Static หลังเปลี่ยน (${_escHtml(bestR.id === "static" ? "1Y" : bestR.id)})</div>
        <div class="kpi-value text-emerald" style="font-size:17px;">${fmtNum((bestR.id === "static" ? rowMap["1Y"]?.post_change_beat_static_pct : bestR.post_change_beat_static_pct), 1, "%")}</div>
        <div class="kpi-sub">${isAgg ? `ชนะ Static ${bestR.id === "static" ? (rowMap["1Y"]?.beat_static_strat_count ?? 0) : (bestR.beat_static_strat_count ?? 0)}/${res.n_strategies || 8} ตัว` : `1M สลับ ${fmtNum(r1m.n_switches, 0)} ครั้ง (~${fmtNum(r1m.est_extra_fee_drag_pct, 2, "%/ปี")})`}</div>
      </div>
    `;
  }

  // 6-Cadence Comparison Table (enriched with WF Rob, PBO%, Overfit Badge)
  const isAgg = res.mode === "aggregate";
  const ovBadge = (v) => {
    if (v === "GENUINE") return `<span class="badge badge-pass" style="font-size:9px;padding:1px 5px;">GENUINE</span>`;
    if (v === "OVERFIT") return `<span class="badge badge-fail" style="font-size:9px;padding:1px 5px;">OVERFIT</span>`;
    return `<span class="badge badge-rescue" style="font-size:9px;padding:1px 5px;">${_escHtml(v || "MOD")}</span>`;
  };
  if ($("cadence-compare-table")) {
    $("cadence-compare-table").innerHTML = `
      <thead>
        <tr>
          <th>ความถี่</th>
          <th class="num">CAGR</th>
          <th class="num">ΔCAGR</th>
          <th class="num">Sharpe</th>
          <th class="num">ΔSR</th>
          <th class="num">OOS Sh</th>
          <th class="num">MaxDD</th>
          <th class="num">WF Rob</th>
          <th class="num">PBO %</th>
          <th>Verdict</th>
          <th class="num">เปลี่ยน</th>
          <th class="num">% ชนะ</th>
          <th class="num">Fee/ปี</th>
          ${isAgg ? `<th class="num">#1 Win</th><th class="num">ชนะ Static</th>` : ""}
        </tr>
      </thead>
      <tbody>
        ${rows.map((r) => {
          const isBest = r.id === res.best_cadence_id;
          const isStat = r.id === "static";
          return `
            <tr style="${isBest ? "background:rgba(16,185,129,0.12);" : (isStat ? "background:rgba(148,163,184,0.06);" : "")}">
              <td><strong>${_escHtml(r.label)}</strong> ${isBest ? `<span class="badge badge-pass" style="font-size:9px;padding:1px 5px;">BEST</span>` : ""}</td>
              <td class="num">${fmtNum(r.cagr_pct, 2, "%")}</td>
              <td class="num ${(r.delta_cagr_pct ?? 0) > 0 ? "text-emerald" : ((r.delta_cagr_pct ?? 0) < 0 ? "text-rose" : "")}">${isStat ? "-" : fmtSigned(r.delta_cagr_pct, 2, "%")}</td>
              <td class="num"><strong>${fmtNum(r.sharpe, 2)}</strong></td>
              <td class="num ${(r.delta_sharpe ?? 0) > 0 ? "text-emerald" : ((r.delta_sharpe ?? 0) < 0 ? "text-rose" : "")}">${isStat ? "-" : fmtSigned(r.delta_sharpe, 2)}</td>
              <td class="num ${r.id === res.best_oos_cadence_id ? "text-cyan" : ""}"><strong>${fmtNum(r.oos_sharpe, 2)}</strong></td>
              <td class="num text-rose">${fmtNum(r.max_dd_pct, 1, "%")}</td>
              <td class="num ${r.id === res.best_rob_cadence_id ? "text-emerald" : ""}"><strong>${fmtNum(r.wf_rob_score, 1)}</strong> <span style="font-size:10px;color:var(--text-dim);">(${_escHtml(r.wf_rob_grade || "-")})</span></td>
              <td class="num ${(r.pbo_pct ?? 0) >= 60 ? "text-rose" : ((r.pbo_pct ?? 100) <= 42 ? "text-emerald" : "text-amber")}">${r.pbo_pct != null ? fmtNum(r.pbo_pct, 0, "%") : "-"}</td>
              <td>${ovBadge(r.overfit_verdict)}</td>
              <td class="num">${isStat ? "0" : `${fmtNum(r.n_switches, 0)}/${fmtNum(r.n_reopts, 0)}`}</td>
              <td class="num">${r.post_change_beat_static_pct != null ? fmtNum(r.post_change_beat_static_pct, 1, "%") : "-"}</td>
              <td class="num">${fmtNum(r.est_extra_fee_drag_pct, 2, "%")}</td>
              ${isAgg ? `<td class="num"><strong>${r.win_count ?? 0}/${res.n_strategies ?? 8}</strong></td><td class="num">${isStat ? "-" : `${r.beat_static_strat_count ?? 0}/${res.n_strategies ?? 8}`}</td>` : ""}
            </tr>
          `;
        }).join("")}
      </tbody>
    `;
  }

  // Per-strategy breakdown (Aggregate mode) vs Post-Change Forward Ledger (Single / Swap mode)
  const psWrap = $("cadence-perstrat-wrap");
  const pcBox = $("cadence-postchange-box");
  if (isAgg && (res.per_strategy || []).length) {
    psWrap?.classList.remove("hidden");
    pcBox?.classList.add("hidden");
    if ($("cadence-perstrat-table")) {
      $("cadence-perstrat-table").innerHTML = `
        <thead>
          <tr><th>กลยุทธ์</th><th>Tier</th><th class="num">Static SR</th><th class="num">1M</th><th class="num">3M</th><th class="num">1Y</th><th class="num">3Y</th><th class="num">5Y</th><th>ชนะ (Full)</th><th class="num">ΔSR</th><th>ชนะ (OOS)</th></tr>
        </thead>
        <tbody>
          ${res.per_strategy.map((ps) => `
            <tr class="cad-ps-row" data-csid="${_escHtml(ps.strategy_id)}" style="cursor:pointer;">
              <td><strong>${_escHtml(String(ps.strategy_name || ps.strategy_id).slice(0, 34))}</strong></td>
              <td>${govPillHtml(ps.tier)}</td>
              <td class="num">${fmtNum(ps.static_sr, 2)}</td>
              <td class="num">${fmtNum(ps.sr_1m, 2)}</td>
              <td class="num">${fmtNum(ps.sr_3m, 2)}</td>
              <td class="num">${fmtNum(ps.sr_1y, 2)}</td>
              <td class="num">${fmtNum(ps.sr_3y, 2)}</td>
              <td class="num">${fmtNum(ps.sr_5y, 2)}</td>
              <td><span class="badge badge-pass" style="font-size:10px;">${_escHtml(ps.best_cadence_id)}</span></td>
              <td class="num ${ps.delta_sr > 0 ? "text-emerald" : ""}">${fmtSigned(ps.delta_sr, 2)}</td>
              <td><span class="badge badge-ai" style="font-size:10px;">${_escHtml(ps.oos_best_id)}</span></td>
            </tr>
          `).join("")}
        </tbody>
      `;
      $("cadence-perstrat-table").querySelectorAll(".cad-ps-row").forEach((tr) => {
        tr.addEventListener("click", () => {
          const csid = tr.dataset.csid;
          if ($("cadence-strategy-select")) $("cadence-strategy-select").value = csid;
          const cachedSt = STATE.cadenceSnap?.default_studies?.[csid];
          if (cachedSt && Number($("cadence-train-select")?.value) === 36 && ($("cadence-obj-select")?.value === "sharpe_dd") && Number($("cadence-hyst-select")?.value) === 0.05 && Number($("cadence-cost-input")?.value) === 15) {
            renderCadencePanel(cachedSt);
          } else {
            runCadenceStudy();
          }
        });
      });
    }
  } else {
    psWrap?.classList.add("hidden");
    pcBox?.classList.remove("hidden");
    renderCadencePostChangeLedger(res, STATE.cadenceInspectFreq);
  }

  renderCadenceEquityChart(res);
  renderCadenceBarsChart(res);
  renderCadenceRobustnessTab(res);
  renderCadenceFullQuantTab(res);
  _syncCadenceSubTabs();
  resizeVisibleCharts();
}

function _syncCadenceSubTabs() {
  const tab = STATE.cadenceSubTab || "overview";
  document.querySelectorAll("#cadence-subtabs button").forEach((b) => {
    b.classList.toggle("active", b.dataset.cstab === tab);
  });
  $("cadence-pane-overview")?.classList.toggle("hidden", tab !== "overview");
  $("cadence-pane-robustness")?.classList.toggle("hidden", tab !== "robustness");
  $("cadence-pane-fullquant")?.classList.toggle("hidden", tab !== "fullquant");
}

function renderCadenceRobustnessTab(res) {
  const rows = res?.comparison_rows || [];
  if (!rows.length) return;
  const ovBadge = (v) => {
    if (v === "GENUINE") return `<span class="badge badge-pass" style="font-size:9.5px;">GENUINE</span>`;
    if (v === "OVERFIT") return `<span class="badge badge-fail" style="font-size:9.5px;">OVERFIT</span>`;
    return `<span class="badge badge-rescue" style="font-size:9.5px;">${_escHtml(v || "MODERATE")}</span>`;
  };
  if ($("cadence-rob-chip")) {
    const br = rows.find((r) => r.id === res.best_rob_cadence_id) || rows[0];
    $("cadence-rob-chip").textContent = `Top Robustness: ${String(br.id).toUpperCase()} (${fmtNum(br.wf_rob_score, 1)}/100 • ${br.wf_rob_grade || "-"})`;
  }
  if ($("cadence-rob-table")) {
    $("cadence-rob-table").innerHTML = `
      <thead>
        <tr>
          <th>ความถี่</th>
          <th class="num">WF Rob (0–100)</th>
          <th>Overfit Verdict</th>
          <th class="num">WFE %</th>
          <th class="num">PBO %</th>
          <th class="num">IS→OOS ρ</th>
          <th class="num">DSR % (N_eff)</th>
          <th class="num">Paired Beat % (p)</th>
          <th class="num">Boot SR P05</th>
          <th class="num">Boot MDD P95</th>
          <th class="num">Regime +Blocks</th>
          <th class="num">2× Cost SR</th>
          <th class="num">Overfit ΔSR</th>
        </tr>
      </thead>
      <tbody>
        ${rows.map((r) => {
          const isBestRob = r.id === res.best_rob_cadence_id;
          const isStat = r.id === "static";
          return `
            <tr style="${isBestRob ? "background:rgba(16,185,129,0.12);" : ""}">
              <td><strong>${_escHtml(r.label)}</strong> ${isBestRob ? `<span class="badge badge-pass" style="font-size:9px;padding:1px 4px;">TOP</span>` : ""}</td>
              <td class="num"><strong>${fmtNum(r.wf_rob_score, 1)}</strong> <span class="badge badge-branch" style="font-size:9.5px;">${_escHtml(r.wf_rob_grade || "-")}</span></td>
              <td>${ovBadge(r.overfit_verdict)}</td>
              <td class="num ${(r.wfe_pct ?? 0) >= 65 ? "text-emerald" : ((r.wfe_pct ?? 0) < 45 ? "text-rose" : "text-amber")}">${fmtNum(r.wfe_pct, 1, "%")}</td>
              <td class="num ${r.pbo_pct == null ? "" : ((r.pbo_pct >= 60) ? "text-rose" : (r.pbo_pct <= 42 ? "text-emerald" : "text-amber"))}"><strong>${r.pbo_pct != null ? fmtNum(r.pbo_pct, 1, "%") : "N/A"}</strong></td>
              <td class="num ${(r.is_oos_rank_corr ?? 0) >= 0.15 ? "text-emerald" : ((r.is_oos_rank_corr ?? 0) < 0 ? "text-rose" : "")}">${r.is_oos_rank_corr != null ? fmtSigned(r.is_oos_rank_corr, 3) : "N/A"}</td>
              <td class="num ${(r.dsr_pct ?? 0) >= 50 ? "text-emerald" : "text-amber"}">${fmtNum(r.dsr_pct, 1, "%")} <span style="font-size:10px;color:var(--text-dim);">(${r.n_eff_trials ?? "-"})</span></td>
              <td class="num">${isStat ? "-" : `${fmtNum(r.boot_beat_static_pct, 1, "%")} <span style="font-size:10px;color:var(--text-dim);">(${fmtNum(r.boot_pvalue, 3)})</span>`}</td>
              <td class="num ${(r.boot_sr_p05 ?? 0) >= 0.2 ? "text-emerald" : "text-rose"}">${fmtNum(r.boot_sr_p05, 2)}</td>
              <td class="num text-rose">${fmtNum(r.boot_mdd_p95_pct, 1, "%")}</td>
              <td class="num">${fmtNum(r.regime_pos_pct, 0, "%")} ${r.regime_pos_blocks ? `<span style="font-size:10px;color:var(--text-dim);">(${_escHtml(r.regime_pos_blocks)})</span>` : ""}</td>
              <td class="num">${fmtNum(r.cost_stress_2x_sr, 2)}</td>
              <td class="num ${(r.overfit_decay_sr ?? 0) >= 0.45 ? "text-rose" : "text-amber"}">${r.overfit_decay_sr != null ? fmtSigned(r.overfit_decay_sr, 2) : "-"}</td>
            </tr>
          `;
        }).join("")}
      </tbody>
    `;
  }
  const ch = getOrCreateChart("chart-cadence-robustness");
  if (ch) {
    ch.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11 } },
      legend: { data: ["WF Robustness (0–100)", "DSR %", "WFE % (cap 120)", "PBO Overfit %"], textStyle: { color: "#cbd5e1", fontSize: 10 }, top: 0 },
      grid: { left: 46, right: 16, top: 32, bottom: 26 },
      xAxis: { type: "category", data: rows.map((r) => r.id.toUpperCase()), axisLabel: { color: "#cbd5e1", fontSize: 10.5 } },
      yAxis: { type: "value", min: 0, max: 120, axisLabel: { color: "#94a3b8", fontSize: 9.5 }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [
        { name: "WF Robustness (0–100)", type: "bar", barMaxWidth: 18, itemStyle: { color: "#10b981" }, data: rows.map((r) => r.wf_rob_score) },
        { name: "DSR %", type: "bar", barMaxWidth: 18, itemStyle: { color: "#38bdf8" }, data: rows.map((r) => r.dsr_pct) },
        { name: "WFE % (cap 120)", type: "bar", barMaxWidth: 18, itemStyle: { color: "#a855f7" }, data: rows.map((r) => (r.wfe_pct != null ? Math.max(0, Math.min(120, r.wfe_pct)) : 0)) },
        { name: "PBO Overfit %", type: "bar", barMaxWidth: 18, itemStyle: { color: "#f43f5e" }, data: rows.map((r) => (r.pbo_pct != null ? r.pbo_pct : 0)) },
      ],
    }, true);
  }
}

function renderCadenceFullQuantTab(res) {
  const tbl = $("cadence-fullquant-table");
  const rows = res?.comparison_rows || [];
  if (!tbl || !rows.length) return;

  // [sectionTitle, [[label, key, format, higherIsBetter], ...]]
  const groups = [
    ["📈 Return & Risk-Adjusted", [
      ["CAGR (%)", "cagr_pct", "pct2", true],
      ["Total Return (%)", "total_return_pct", "pct1", true],
      ["OOS CAGR 2020+ (%)", "oos_cagr_pct", "pct2", true],
      ["Annualized Vol (%)", "vol_pct", "pct2", false],
      ["Downside Vol (%)", "downside_vol_pct", "pct2", false],
      ["Sharpe Ratio", "sharpe", "num2", true],
      ["OOS Sharpe (2020+)", "oos_sharpe", "num2", true],
      ["Sortino Ratio", "sortino", "num2", true],
      ["OOS Sortino (2020+)", "oos_sortino", "num2", true],
      ["Calmar Ratio", "calmar", "num2", true],
      ["Omega Ratio", "omega", "num2", true],
      ["Ulcer Performance Index (UPI)", "upi", "num2", true],
      ["Pain Ratio", "pain_ratio", "num2", true],
    ]],
    ["🛡️ Tail Risk & Drawdown", [
      ["Max Drawdown (%)", "max_dd_pct", "pct2", true],
      ["OOS Max Drawdown (%)", "oos_max_dd_pct", "pct2", true],
      ["Max Underwater (เดือน)", "max_dd_months", "int", false],
      ["Ulcer Index (%)", "ulcer_index", "pct2", false],
      ["Pain Index (%)", "pain_index", "pct2", false],
      ["VaR 95% Monthly (%)", "var95_pct", "pct2", true],
      ["CVaR 95% Monthly (%)", "cvar95_pct", "pct2", true],
      ["Tail Ratio (|P95|/|P05|)", "tail_ratio", "num2", true],
      ["Skewness", "skewness", "sig2", true],
      ["Excess Kurtosis", "excess_kurtosis", "num2", false],
    ]],
    ["🎯 Relative to S&P 500 (SPY)", [
      ["Correlation vs SPY", "corr_spy", "num2", false],
      ["Beta vs SPY", "beta_spy", "num2", false],
      ["CAPM Alpha (%/ปี)", "alpha_ann_pct", "spct2", true],
      ["Tracking Error (%/ปี)", "tracking_error_pct", "pct2", false],
      ["Information Ratio", "info_ratio", "sig2", true],
      ["Treynor Ratio", "treynor", "num2", true],
      ["Upside Capture (%)", "upside_capture_pct", "pct1", true],
      ["Downside Capture (%)", "downside_capture_pct", "pct1", false],
      ["Beat SPY Months (%)", "win_vs_spy_pct", "pct1", true],
    ]],
    ["🔥 Consistency & Crisis Stress", [
      ["Winning Months (%)", "win_month_pct", "pct1", true],
      ["Profit Factor", "profit_factor", "num2", true],
      ["Positive Years (%)", "pos_years_pct", "pct1", true],
      ["Best Month (%)", "best_month_pct", "spct2", true],
      ["Worst Month (%)", "worst_month_pct", "spct2", true],
      ["Best Year (%)", "best_year_pct", "spct2", true],
      ["Worst Year (%)", "worst_year_pct", "spct2", true],
      ["COVID Feb–Mar 2020 (%)", "ret_covid_pct", "spct2", true],
      ["Bear 2022 (%)", "ret_2022_pct", "spct2", true],
      ["2025 (%)", "ret_2025_pct", "spct2", true],
      ["2026 YTD (%)", "ret_2026_ytd_pct", "spct2", true],
    ]],
  ];

  const fmtFq = (v, kind) => {
    if (v == null || Number.isNaN(Number(v))) return "-";
    if (kind === "pct2") return fmtNum(v, 2, "%");
    if (kind === "pct1") return fmtNum(v, 1, "%");
    if (kind === "spct2") return fmtSigned(v, 2, "%");
    if (kind === "sig2") return fmtSigned(v, 2);
    if (kind === "int") return `${Math.round(Number(v))}`;
    return fmtNum(v, 2);
  };

  let metricCount = 0;
  let bodyHtml = "";
  groups.forEach(([secTitle, items]) => {
    bodyHtml += `<tr style="background:rgba(56,189,248,0.10);"><td colspan="${rows.length + 1}" style="font-weight:700;color:#38bdf8;font-size:11px;padding:6px 8px;">${_escHtml(secTitle)}</td></tr>`;
    items.forEach(([lbl, key, kind, hiGood]) => {
      metricCount++;
      const vals = rows.map((r) => {
        const fq = r.full_quant || {};
        const v = fq[key];
        return v == null || Number.isNaN(Number(v)) ? null : Number(v);
      });
      const finite = vals.filter((x) => x !== null);
      const bestVal = finite.length ? (hiGood ? Math.max(...finite) : Math.min(...finite)) : null;
      bodyHtml += `<tr>
        <td style="font-size:11.5px;white-space:nowrap;">${_escHtml(lbl)}</td>
        ${vals.map((v) => {
          const isBest = v !== null && bestVal !== null && Math.abs(v - bestVal) < 1e-9;
          return `<td class="num" style="${isBest ? "background:rgba(16,185,129,0.14);color:#34d399;font-weight:700;" : ""}">${fmtFq(v, kind)}</td>`;
        }).join("")}
      </tr>`;
    });
  });

  if ($("cadence-fq-chip")) $("cadence-fq-chip").textContent = `${metricCount} Metrics × ${rows.length} Cadences`;
  tbl.innerHTML = `
    <thead>
      <tr>
        <th>ตัวชี้วัด (Quant Metric)</th>
        ${rows.map((r) => `<th class="num">${_escHtml(r.id.toUpperCase())}</th>`).join("")}
      </tr>
    </thead>
    <tbody>${bodyHtml}</tbody>
  `;
}

function renderCadenceEquityChart(res) {
  const ch = getOrCreateChart("chart-cadence-equity");
  const cv = res?.curves || {};
  if (!ch || !(cv.dates || []).length) return;
  const isDD = STATE.cadenceChartMode === "dd";
  const src = isDD ? (cv.dds || {}) : (cv.navs || {});
  const ids = ["static", "1M", "3M", "1Y", "3Y", "5Y"];
  const legendData = [];
  const series = [];
  ids.forEach((cid) => {
    const arr = src[cid];
    if (!Array.isArray(arr) || !arr.length) return;
    const st = CADENCE_LINE_STYLE[cid] || { label: cid, color: "#94a3b8", width: 1.5, dashed: false };
    legendData.push(st.label);
    series.push({
      name: st.label,
      type: "line",
      showSymbol: false,
      lineStyle: { color: st.color, width: cid === res.best_cadence_id ? 2.8 : st.width, type: st.dashed ? "dashed" : "solid" },
      data: arr,
    });
  });
  ch.setOption({
    backgroundColor: "transparent",
    tooltip: {
      trigger: "axis",
      backgroundColor: "#0f172a",
      borderColor: "#334155",
      textStyle: { color: "#e2e8f0", fontSize: 11 },
      valueFormatter: (v) => (isDD ? `${Number(v).toFixed(2)}%` : Number(v).toFixed(1)),
    },
    legend: { data: legendData, type: "scroll", textStyle: { color: "#cbd5e1", fontSize: 10 }, top: 0 },
    grid: { left: 48, right: 12, top: 30, bottom: 24 },
    xAxis: { type: "category", data: cv.dates, axisLabel: { color: "#94a3b8", fontSize: 9.5 } },
    yAxis: {
      type: "value",
      axisLabel: { color: "#94a3b8", fontSize: 9.5, formatter: (v) => (isDD ? `${v}%` : v) },
      splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } },
    },
    series,
  }, true);
}

function renderCadenceBarsChart(res) {
  const ch = getOrCreateChart("chart-cadence-bars");
  const rows = res?.comparison_rows || [];
  if (!ch || !rows.length) return;
  ch.setOption({
    backgroundColor: "transparent",
    tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11 } },
    legend: { data: ["Full Sharpe", "OOS Sharpe (2020+)", "% ชนะ Static"], textStyle: { color: "#cbd5e1", fontSize: 10 }, top: 0 },
    grid: { left: 42, right: 44, top: 30, bottom: 24 },
    xAxis: { type: "category", data: rows.map((r) => r.id.toUpperCase()), axisLabel: { color: "#cbd5e1", fontSize: 10.5 } },
    yAxis: [
      { type: "value", axisLabel: { color: "#94a3b8", fontSize: 9.5 }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      { type: "value", min: 0, max: 100, axisLabel: { color: "#38bdf8", fontSize: 9.5, formatter: "{value}%" }, splitLine: { show: false } },
    ],
    series: [
      { name: "Full Sharpe", type: "bar", barMaxWidth: 20, itemStyle: { color: "#10b981" }, data: rows.map((r) => r.sharpe) },
      { name: "OOS Sharpe (2020+)", type: "bar", barMaxWidth: 20, itemStyle: { color: "#a855f7" }, data: rows.map((r) => r.oos_sharpe) },
      { name: "% ชนะ Static", type: "line", yAxisIndex: 1, smooth: false, symbolSize: 7, lineStyle: { color: "#38bdf8", width: 2 }, itemStyle: { color: "#38bdf8" }, data: rows.map((r) => (r.post_change_beat_static_pct != null ? r.post_change_beat_static_pct : null)) },
    ],
  }, true);
}

function renderCadencePostChangeLedger(res, freq) {
  const useFreq = (freq && res?.windows_by_cadence?.[freq]) ? freq : "1Y";
  STATE.cadenceInspectFreq = useFreq;
  document.querySelectorAll("#cadence-inspect-chips button").forEach((b) => {
    b.classList.toggle("active", b.dataset.cfreq === useFreq);
  });
  const wins = res?.windows_by_cadence?.[useFreq] || [];
  const ch = getOrCreateChart("chart-cadence-postbar");
  if (ch) {
    if (!wins.length) {
      ch.setOption({ backgroundColor: "transparent", title: { text: "ไม่มีข้อมูลหน้าต่างย่อย", left: "center", top: "middle", textStyle: { color: "#64748b", fontSize: 12 } } }, true);
    } else {
      ch.setOption({
        backgroundColor: "transparent",
        tooltip: {
          trigger: "axis",
          backgroundColor: "#0f172a",
          borderColor: "#334155",
          textStyle: { color: "#e2e8f0", fontSize: 11 },
          formatter: (ps) => {
            const p = ps[0];
            const w = wins[p.dataIndex];
            if (!w) return "";
            return `<strong>${_escHtml(w.reopt_date)} → ${_escHtml(w.fwd_end_date)}</strong> (${w.switched ? "เปลี่ยนค่า" : "คงเดิม"})<br/>` +
              `หลังเปลี่ยน: ${fmtSigned(w.fwd_ret_pct, 2, "%")} vs Static: ${fmtSigned(w.fwd_static_ret_pct, 2, "%")}<br/>` +
              `ส่วนต่าง Δ: <b>${fmtSigned(w.fwd_delta_pct, 2, "%")}</b><br/>${_escHtml(w.param_diff || "")}`;
          },
        },
        grid: { left: 48, right: 12, top: 20, bottom: 26 },
        xAxis: { type: "category", data: wins.map((w) => w.reopt_date), axisLabel: { color: "#94a3b8", fontSize: 9.5 } },
        yAxis: { type: "value", axisLabel: { color: "#94a3b8", fontSize: 9.5, formatter: (v) => `${v}%` }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
        series: [{
          name: "Forward Δ vs Static (%)",
          type: "bar",
          barMaxWidth: 24,
          data: wins.map((w) => ({
            value: w.fwd_delta_pct,
            itemStyle: {
              color: w.switched ? (w.fwd_delta_pct >= 0 ? "#10b981" : "#f43f5e") : "rgba(148,163,184,0.45)",
              borderRadius: w.fwd_delta_pct >= 0 ? [3, 3, 0, 0] : [0, 0, 3, 3],
            },
          })),
        }],
      }, true);
    }
  }
  const tbl = $("cadence-windows-table");
  if (tbl) {
    tbl.innerHTML = wins.length ? `
      <thead><tr><th>วันที่เปลี่ยน</th><th>ช่วงถือต่อ</th><th>การเปลี่ยนค่า / สลับตัว</th><th class="num">Train SR</th><th class="num">หลังเปลี่ยน</th><th class="num">Static</th><th class="num">ส่วนต่าง Δ</th><th>ผลลัพธ์</th></tr></thead>
      <tbody>
        ${[...wins].reverse().map((w) => `
          <tr style="${w.switched ? "" : "opacity:0.72;"}">
            <td class="num" style="white-space:nowrap;">${_escHtml(w.reopt_date)}</td>
            <td class="num" style="white-space:nowrap;font-size:10.5px;color:var(--text-dim);">${_escHtml(w.fwd_end_date)} (${w.months}M)</td>
            <td style="font-size:11px;">${w.switched ? `<span class="badge badge-ai" style="font-size:9px;margin-right:4px;">SWAP</span>` : ""}${_escHtml(w.param_diff || "-")}</td>
            <td class="num">${fmtNum(w.train_sr_new, 2)}</td>
            <td class="num ${(w.fwd_ret_pct ?? 0) >= 0 ? "text-emerald" : "text-rose"}">${fmtSigned(w.fwd_ret_pct, 2, "%")}</td>
            <td class="num">${fmtSigned(w.fwd_static_ret_pct, 2, "%")}</td>
            <td class="num ${(w.fwd_delta_pct ?? 0) > 0 ? "text-emerald" : ((w.fwd_delta_pct ?? 0) < 0 ? "text-rose" : "")}"><strong>${fmtSigned(w.fwd_delta_pct, 2, "%")}</strong></td>
            <td>${w.switched ? (w.beat_static ? `<span class="badge badge-pass" style="font-size:9.5px;">WIN</span>` : `<span class="badge badge-fail" style="font-size:9.5px;">LOSE</span>`) : `<span style="font-size:10.5px;color:var(--text-dim);">HOLD</span>`}</td>
          </tr>
        `).join("")}
      </tbody>
    ` : `<tbody><tr><td style="text-align:center;color:var(--text-dim);padding:12px;">ไม่มีหน้าต่างการเปลี่ยนค่าในโหมดนี้</td></tr></tbody>`;
  }
  requestAnimationFrame(() => resizeVisibleCharts());
}

async function runCadenceStudy() {
  const btn = $("btn-cadence-run");
  if (btn) { btn.disabled = true; btn.textContent = "⏳ กำลังคำนวณ..."; }
  STATE._interactiveBusy = true;
  try {
    const res = await apiFetch("/api/alpha-regen/cadence-study", {
      method: "POST",
      body: JSON.stringify({
        mode: STATE.cadenceMode,
        strategy_id: $("cadence-strategy-select")?.value || "ALL",
        train_months: Number($("cadence-train-select")?.value ?? 36),
        objective: $("cadence-obj-select")?.value || "sharpe_dd",
        hysteresis: Number($("cadence-hyst-select")?.value ?? 0.05),
        switch_cost_bps: Number($("cadence-cost-input")?.value ?? 15),
        top_k: Number($("cadence-topk-select")?.value ?? 4),
      }),
    });
    if (res.cloud_fallback) {
      showToast(res.message_th || "โหมด Cloud รองรับ 8 กลยุทธ์หลัก + สลับตัวกลยุทธ์");
      return;
    }
    if (res.error) {
      showToast(`ไม่สามารถคำนวณได้: ${res.error}`);
      return;
    }
    renderCadencePanel(res);
  } catch (err) {
    showToast(`รันเทียบความถี่ไม่สำเร็จ: ${err.message}`);
  } finally {
    STATE._interactiveBusy = false;
    if (btn) { btn.disabled = false; btn.textContent = "🧪 รันเทียบความถี่"; }
  }
}

$("btn-cadence-run")?.addEventListener("click", runCadenceStudy);
$("cadence-mode-btns")?.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-cmode]");
  if (!btn) return;
  STATE.cadenceMode = btn.dataset.cmode;
  document.querySelectorAll("#cadence-mode-btns button").forEach((b) => b.classList.toggle("active", b === btn));
  const isSwap = STATE.cadenceMode === "strategy_swap";
  $("cadence-strat-wrap")?.classList.toggle("hidden", isSwap);
  $("cadence-topk-wrap")?.classList.toggle("hidden", !isSwap);
  if (isSwap && STATE.cadenceSnap?.default_strategy_swap && Number($("cadence-train-select")?.value) === 36) {
    renderCadencePanel(STATE.cadenceSnap.default_strategy_swap);
  } else if (!isSwap && STATE.cadenceSnap?.default_aggregate && ($("cadence-strategy-select")?.value || "ALL") === "ALL") {
    renderCadencePanel(STATE.cadenceSnap.default_aggregate);
  } else {
    runCadenceStudy();
  }
});
$("cadence-chart-mode-btns")?.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-ccmode]");
  if (!btn) return;
  STATE.cadenceChartMode = btn.dataset.ccmode;
  document.querySelectorAll("#cadence-chart-mode-btns button").forEach((b) => b.classList.toggle("active", b === btn));
  renderCadenceEquityChart(STATE.cadenceActiveRes);
});
$("cadence-inspect-chips")?.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-cfreq]");
  if (!btn) return;
  renderCadencePostChangeLedger(STATE.cadenceActiveRes, btn.dataset.cfreq);
});
$("cadence-subtabs")?.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-cstab]");
  if (!btn) return;
  STATE.cadenceSubTab = btn.dataset.cstab;
  _syncCadenceSubTabs();
  if (STATE.cadenceActiveRes) {
    if (STATE.cadenceSubTab === "robustness") renderCadenceRobustnessTab(STATE.cadenceActiveRes);
    if (STATE.cadenceSubTab === "fullquant") renderCadenceFullQuantTab(STATE.cadenceActiveRes);
  }
  requestAnimationFrame(() => resizeVisibleCharts());
});
$("cadence-strategy-select")?.addEventListener("change", () => {
  if (STATE.cadenceMode !== "param") return;
  const sid = $("cadence-strategy-select")?.value || "ALL";
  const isDef = Number($("cadence-train-select")?.value) === 36 && $("cadence-obj-select")?.value === "sharpe_dd" && Number($("cadence-hyst-select")?.value) === 0.05 && Number($("cadence-cost-input")?.value) === 15;
  if (isDef && sid === "ALL" && STATE.cadenceSnap?.default_aggregate) {
    renderCadencePanel(STATE.cadenceSnap.default_aggregate);
  } else if (isDef && STATE.cadenceSnap?.default_studies?.[sid]) {
    renderCadencePanel(STATE.cadenceSnap.default_studies[sid]);
  }
});

// ===========================================================================
// 1. DSR Sensitivity Ladder & Rolling Walk-Forward Matrix (Modal Tab 5)
// ===========================================================================
function renderDsrSensitivityAndWfm(dsr, wfm) {
  const luckPct = dsr?.luck_probability_pct ?? (dsr?.dsr !== undefined ? Math.max(0, (1 - Number(dsr.dsr)) * 100) : null);
  if ($("fw-dsr-luck-chip")) {
    $("fw-dsr-luck-chip").textContent = luckPct !== null ? `Luck Risk: ${fmtNum(luckPct, 1, "%")} • N=${dsr?.n_trials ?? "-"}` : "-";
  }
  const ch = getOrCreateChart("chart-modal-dsr-sens");
  const curve = dsr?.sensitivity_curve || [];
  if (ch && curve.length) {
    ch.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11 } },
      grid: { left: 42, right: 44, top: 24, bottom: 28 },
      xAxis: { type: "category", data: curve.map((c) => `N=${c.n_trials}`), axisLabel: { color: "#94a3b8", fontSize: 10 } },
      yAxis: [
        { type: "value", min: 0, max: 100, axisLabel: { color: "#94a3b8", fontSize: 10, formatter: "{value}%" }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
        { type: "value", axisLabel: { color: "#fbbf24", fontSize: 10 }, splitLine: { show: false } },
      ],
      series: [
        {
          name: "DSR %",
          type: "bar",
          barMaxWidth: 26,
          data: curve.map((c) => ({ value: c.dsr_pct, itemStyle: { color: c.passed ? "#10b981" : (c.dsr_pct >= 75 ? "#f59e0b" : "#f43f5e"), borderRadius: [4, 4, 0, 0] } })),
        },
        {
          name: "SR0 Hurdle",
          type: "line",
          yAxisIndex: 1,
          smooth: true,
          symbolSize: 6,
          lineStyle: { color: "#fbbf24", width: 2 },
          itemStyle: { color: "#fbbf24" },
          data: curve.map((c) => c.sr0_ann),
        },
      ],
    }, true);
    requestAnimationFrame(() => ch.resize());
  }

  if ($("fw-wfm-grade-chip")) {
    $("fw-wfm-grade-chip").textContent = wfm?.computed
      ? `Grade ${wfm.consistency_grade} • Pos OOS ${fmtNum(wfm.pct_positive_oos, 0, "%")} (${wfm.n_windows} windows)`
      : "ไม่มีข้อมูล WFM";
  }
  if ($("fw-wfm-grid-summary")) {
    $("fw-wfm-grid-summary").innerHTML = (wfm?.grid_summary || []).map((g) => `
      <span class="tail-kpi-pill ${g.pct_positive_oos >= 65 ? "good" : (g.pct_positive_oos < 50 ? "bad" : "warn")}">
        ${_escHtml(g.label)}: <strong>${fmtNum(g.pct_positive_oos, 0, "%")}</strong> pos • Med SR ${fmtNum(g.median_oos_sharpe, 2)}
      </span>
    `).join("");
  }
  if ($("fw-wfm-table")) {
    const wins = wfm?.windows || [];
    if (!wins.length) {
      $("fw-wfm-table").innerHTML = `<tbody><tr><td style="color:var(--text-dim);padding:10px;text-align:center;">กด "รัน Python Backtest ทั้งหมดใหม่" เพื่อเติมข้อมูล Rolling 2Y/6M Matrix</td></tr></tbody>`;
    } else {
      $("fw-wfm-table").innerHTML = `
        <thead>
          <tr>
            <th>OOS Window</th>
            <th>Regime</th>
            <th class="num">IS SR</th>
            <th class="num">OOS SR</th>
            <th class="num">OOS DD</th>
            <th class="num">WFE</th>
          </tr>
        </thead>
        <tbody>
          ${wins.map((w) => `
            <tr>
              <td class="num" style="font-size:10.5px;">${w.test_range}</td>
              <td><span class="badge badge-branch" style="font-size:9.5px;">${_escHtml(w.regime_tag)}</span></td>
              <td class="num">${fmtNum(w.train_sharpe, 2)}</td>
              <td class="num ${w.test_sharpe >= 0.5 ? "text-emerald" : (w.test_sharpe < 0 ? "text-rose" : "text-amber")}"><strong>${fmtNum(w.test_sharpe, 2)}</strong></td>
              <td class="num text-rose">${fmtNum(w.test_mdd_pct, 1, "%")}</td>
              <td class="num">${fmtNum(w.wfe_ratio, 2)}</td>
            </tr>
          `).join("")}
        </tbody>
      `;
    }
  }
}

// ===========================================================================
// 2. Dynamic Tail-5% Crisis Correlation Toggle (HRP Factory)
// ===========================================================================
function renderFactoryTailCorrPanel(tc) {
  const sumEl = $("factory-tail-summary");
  const pairEl = $("factory-tail-pairs");
  if (!sumEl) return;
  if (!tc || !tc.computed) {
    sumEl.innerHTML = `<span class="tail-kpi-pill">สร้างพอร์ตผสมเพื่อคำนวณ Crisis Tail-5% Correlation</span>`;
    if (pairEl) pairEl.innerHTML = "";
    return;
  }
  const spike = Number(tc.corr_spike || 0);
  const colPct = Number(tc.diversification_collapse_pct || 0);
  sumEl.innerHTML = `
    <span class="tail-kpi-pill good">Normal Avg Corr: <strong>${fmtNum(tc.avg_normal_corr, 2)}</strong> (${tc.n_normal_days}d)</span>
    <span class="tail-kpi-pill ${tc.avg_crisis_corr >= 0.45 ? "bad" : "warn"}">Tail 5% Avg Corr: <strong>${fmtNum(tc.avg_crisis_corr, 2)}</strong> (${tc.n_crisis_days}d)</span>
    <span class="tail-kpi-pill ${spike >= 0.2 ? "bad" : (spike >= 0.08 ? "warn" : "good")}">Spike Δ: <strong>${fmtSigned(spike, 2)}</strong></span>
    <span class="tail-kpi-pill ${colPct >= 30 ? "bad" : "warn"}">Div Collapse: <strong>${fmtNum(colPct, 0, "%")}</strong></span>
  `;
  const mode = STATE.corrViewMode || "normal";
  const mat = mode === "crisis" ? (tc.crisis_matrix || []) : (mode === "delta" ? (tc.delta_matrix || []) : (tc.normal_matrix || []));
  const labels = tc.labels || STATE.lastPortfolio?.corr_labels || [];
  if (mat.length && labels.length) {
    renderFactoryCorrelationChart(mat, labels);
  }
  if (pairEl) {
    pairEl.innerHTML = (tc.worst_pairs || []).slice(0, 4).map((p) => `
      <div class="tail-pair-row">
        <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${_escHtml(p.label.slice(0, 42))}</span>
        <span style="font-family:var(--font-mono);white-space:nowrap;">
          ${fmtNum(p.normal_corr, 2)} → <strong class="${p.crisis_corr >= 0.55 ? "text-rose" : "text-amber"}">${fmtNum(p.crisis_corr, 2)}</strong>
          <span class="text-cyan">(${fmtSigned(p.delta_corr, 2)})</span>
        </span>
      </div>
    `).join("");
  }
}

$("factory-corr-tabs")?.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-cmode]");
  if (!btn) return;
  STATE.corrViewMode = btn.dataset.cmode;
  document.querySelectorAll("#factory-corr-tabs .topic-chip").forEach((b) => b.classList.toggle("active", b === btn));
  renderFactoryTailCorrPanel(STATE.lastPortfolio?.tail_correlation || null);
});

// ===========================================================================
// 3. Equity-Curve Circuit Breaker & Profit-Skimming Vault Simulator
// ===========================================================================
async function runPortfolioOverlaySim() {
  const btn = $("btn-run-overlay");
  if (btn) { btn.disabled = true; btn.textContent = "⏳ กำลังจำลอง Overlay..."; }
  try {
    const selected = Array.from(STATE.factorySelectedIds || []);
    const payload = {
      strategy_ids: selected,
      method: $("factory-method")?.value || "hrp",
      target_vol: parseFloat($("factory-target-vol")?.value || "12") / 100.0,
      kelly_fraction: parseFloat($("factory-kelly-frac")?.value || "0.5"),
      inertia_buffer: parseFloat($("factory-inertia")?.value || "10") / 100.0,
      cost_bps: parseFloat($("factory-cost-bps")?.value || "10"),
      initial_capital: parseFloat($("ov-init-cap")?.value || "100000"),
      sweep_trigger_pct: parseFloat($("ov-sweep-trig")?.value || "15"),
      skim_ratio_pct: parseFloat($("ov-skim-pct")?.value || "50"),
      park_asset: $("ov-park-asset")?.value || "SHY",
      max_active_cap_usd: parseFloat($("ov-max-cap")?.value || "0"),
      ec_ma_days: parseInt($("ov-ec-ma")?.value || "100", 10),
      derisk_mult: parseFloat($("ov-derisk-mult")?.value || "0.5"),
      dd_hard_stop_pct: parseFloat($("ov-hard-dd")?.value || "0"),
    };
    const res = await apiFetch("/api/portfolio/overlay-simulate", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    STATE.lastOverlay = res.overlay;
    renderFactoryOverlayResult(res.overlay);
    if (res.cloud_snapshot) {
      showToast("จำลอง Circuit Breaker + Profit-Sweep บน Snapshot ล่าสุดสำเร็จ (Cloud Mode)");
    }
  } catch (err) {
    showToast(`จำลอง Overlay ไม่สำเร็จ: ${err.message}`);
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = "⚡ จำลอง Breaker + Profit-Sweep"; }
  }
}

$("btn-run-overlay")?.addEventListener("click", runPortfolioOverlaySim);

function renderFactoryOverlayResult(ov) {
  if (!ov || !ov.computed || !$("ov-kpi-grid")) return;
  const m = ov.metrics || {};
  const raw = m.raw || {};
  const sw = m.sweep_only || {};
  const brk = m.breaker_only || {};
  const cb = m.combined || {};
  const p = ov.params || {};

  $("ov-kpi-grid").innerHTML = `
    <div class="kpi-card">
      <div class="kpi-label">Raw Compounding (ไม่เบรก/ไม่ริน)</div>
      <div class="kpi-value" style="font-size:16px;">$${Number(raw.final_wealth || 0).toLocaleString()}</div>
      <div class="kpi-sub">CAGR ${fmtNum(raw.cagr_pct, 1, "%")} • SR ${fmtNum(raw.sharpe, 2)} • DD ${fmtNum(raw.max_dd_pct, 1, "%")}</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">Combined (Breaker + Sweep → ${p.park_asset || "SHY"})</div>
      <div class="kpi-value text-emerald" style="font-size:16px;">$${Number(cb.final_wealth || 0).toLocaleString()}</div>
      <div class="kpi-sub">CAGR ${fmtNum(cb.cagr_pct, 1, "%")} • SR ${fmtNum(cb.sharpe, 2)} (Δ ${fmtSigned(cb.sharpe_gain, 2)})</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">ลด Max Drawdown ได้ (Protection)</div>
      <div class="kpi-value text-cyan" style="font-size:16px;">${fmtNum(cb.max_dd_pct, 1, "%")}</div>
      <div class="kpi-sub">ประหยัด DD ${fmtSigned(cb.dd_saved_pct, 2, "%")} • De-risk ${fmtNum(cb.time_derisked_pct, 1, "%")} เวลา (${cb.n_switches || 0} ครั้ง)</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">กำไรที่รินเก็บใน Vault (${cb.n_sweeps || 0} ครั้ง)</div>
      <div class="kpi-value text-indigo" style="font-size:16px;">$${Number(cb.vault_final || 0).toLocaleString()} (${fmtNum(cb.vault_pct_of_wealth, 0, "%")})</div>
      <div class="kpi-sub">Active คงเหลือ $${Number(cb.active_final || 0).toLocaleString()} • รินออกรวม $${Number(cb.total_swept || 0).toLocaleString()}</div>
    </div>
  `;

  const c = ov.curves || {};
  const ch = getOrCreateChart("chart-factory-overlay");
  if (ch && (c.dates || []).length) {
    ch.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11 } },
      legend: { data: ["Raw Compounding", "Sweep Only", "Breaker Only", "Combined Total", "Vault Balance"], textStyle: { color: "#cbd5e1", fontSize: 10.5 }, top: 0 },
      grid: { left: 62, right: 16, top: 30, bottom: 26 },
      xAxis: { type: "category", data: c.dates, axisLabel: { color: "#94a3b8", fontSize: 10 } },
      yAxis: { type: "value", axisLabel: { color: "#94a3b8", fontSize: 10, formatter: (v) => `$${(v / 1000).toFixed(0)}k` }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [
        { name: "Raw Compounding", type: "line", showSymbol: false, lineStyle: { color: "#64748b", width: 1.5, type: "dashed" }, data: c.raw },
        { name: "Sweep Only", type: "line", showSymbol: false, lineStyle: { color: "#a855f7", width: 1.6 }, data: c.sweep_only },
        { name: "Breaker Only", type: "line", showSymbol: false, lineStyle: { color: "#38bdf8", width: 1.6 }, data: c.breaker_only },
        { name: "Combined Total", type: "line", showSymbol: false, lineStyle: { color: "#10b981", width: 2.3 }, data: c.combined },
        { name: "Vault Balance", type: "line", showSymbol: false, areaStyle: { color: "rgba(129,140,248,0.16)" }, lineStyle: { color: "#818cf8", width: 1.4 }, data: c.combined_vault },
      ],
    }, true);
    requestAnimationFrame(() => ch.resize());
  }

  if ($("ov-ledger-table")) {
    const ldg = ov.sweep_ledger || [];
    if (!ldg.length) {
      $("ov-ledger-table").innerHTML = `<tbody><tr><td style="text-align:center;color:var(--text-dim);padding:12px;">ยังไม่มีเหตุการณ์รินกำไรตาม Trigger ที่ตั้งไว้ (ลองลด Trigger % เช่น 10%)</td></tr></tbody>`;
    } else {
      $("ov-ledger-table").innerHTML = `
        <thead>
          <tr>
            <th>วันที่</th>
            <th>เงื่อนไข Trigger</th>
            <th class="num">จำนวนที่รินออก</th>
            <th class="num">ปลายทาง</th>
            <th class="num">ยอด Vault สะสม</th>
            <th class="num">ทุน Active หลังริน</th>
            <th class="num">Total Wealth</th>
          </tr>
        </thead>
        <tbody>
          ${ldg.map((r) => `
            <tr>
              <td class="num">${r.date}</td>
              <td><span class="badge badge-pass" style="font-size:10px;">${_escHtml(r.reason)}</span></td>
              <td class="num text-emerald">+$${Number(r.swept_amount || 0).toLocaleString()}</td>
              <td class="num">${_escHtml(r.park_asset)}</td>
              <td class="num text-indigo">$${Number(r.vault_total || 0).toLocaleString()}</td>
              <td class="num">$${Number(r.active_after || 0).toLocaleString()}</td>
              <td class="num"><strong>$${Number(r.total_wealth || 0).toLocaleString()}</strong></td>
            </tr>
          `).join("")}
        </tbody>
      `;
    }
  }
}

// ===========================================================================
// 4. Combined Exness Margin & Stop-Out Stress Tester
// ===========================================================================
function renderExnessMarginStress(stress, titleNote = "") {
  const tbl = $("ex-stress-table");
  if (!tbl) return;
  if (!stress || !(stress.scenarios || []).length) {
    tbl.innerHTML = `<tbody><tr><td style="text-align:center;color:var(--text-dim);padding:12px;">ไม่มีสถานะ Exness ที่เปิดอยู่สำหรับทำ Stress-Test</td></tr></tbody>`;
    if ($("ex-stress-worst-badge")) $("ex-stress-worst-badge").textContent = "FLAT";
    return;
  }
  const stClsMap = { SAFE: "stress-pill-safe", WARNING: "stress-pill-warn", MARGIN_CALL: "stress-pill-mc", STOP_OUT: "stress-pill-so" };
  const worst = stress.worst_status || "SAFE";
  if ($("ex-stress-worst-badge")) {
    $("ex-stress-worst-badge").className = `badge ${worst === "STOP_OUT" || worst === "MARGIN_CALL" ? "badge-fail" : (worst === "WARNING" ? "badge-rescue" : "badge-pass")}`;
    $("ex-stress-worst-badge").textContent = `Worst: ${worst} (SO ${stress.stop_out_pct}%)`;
  }
  if ($("ex-stress-safe-mult")) {
    $("ex-stress-safe-mult").textContent = `Max Safe Exp (5-ATR): ${fmtNum(stress.max_safe_exposure_mult, 2, "x")}`;
  }
  const scs = stress.scenarios || [];
  tbl.innerHTML = `
    <thead>
      <tr>
        <th>สถานการณ์จำลอง ${titleNote ? `<span style="font-weight:400;color:var(--text-dim);">(${_escHtml(titleNote.slice(0, 32))})</span>` : ""}</th>
        <th class="num">ขาดทุนจำลอง</th>
        <th class="num">Equity คงเหลือ</th>
        <th class="num">Margin Level</th>
        <th>สถานะ</th>
      </tr>
    </thead>
    <tbody>
      ${scs.map((s) => `
        <tr>
          <td>
            <strong>${_escHtml(s.label_th)}</strong>
            <div style="font-size:10px;color:var(--text-dim);">${_escHtml(s.label_en)} • Margin ×${s.margin_mult}</div>
          </td>
          <td class="num text-rose">-$${Number(s.shock_loss_usd || 0).toLocaleString()} <span style="font-size:10px;">(-${fmtNum(s.loss_pct_equity, 1, "%")})</span></td>
          <td class="num">$${Number(s.remaining_equity_usd || 0).toLocaleString()}</td>
          <td class="num ${s.stop_out_triggered ? "text-rose" : (s.margin_call_triggered ? "text-amber" : "text-emerald")}"><strong>${s.margin_level_pct >= 9999 ? "∞" : `${fmtNum(s.margin_level_pct, 0, "%")}`}</strong></td>
          <td><span class="${stClsMap[s.status] || ""}">${s.status}</span></td>
        </tr>
      `).join("")}
    </tbody>
  `;
  const ch = getOrCreateChart("chart-exness-stress");
  if (ch) {
    ch.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11 } },
      grid: { left: 48, right: 14, top: 20, bottom: 52 },
      xAxis: { type: "category", data: scs.map((s) => s.id === "all_sl" ? "All SL" : (s.id === "swing_15" ? "1.5 ATR" : (s.id === "spike_3atr" ? "3 ATR" : (s.id === "hmr_vol2x" ? "HMR ×2" : "5 ATR")))), axisLabel: { color: "#cbd5e1", fontSize: 10.5 } },
      yAxis: { type: "value", axisLabel: { color: "#94a3b8", fontSize: 10, formatter: "{value}%" }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [{
        name: "Loss % of Equity",
        type: "bar",
        barMaxWidth: 32,
        data: scs.map((s) => ({
          value: s.loss_pct_equity,
          itemStyle: { color: s.stop_out_triggered ? "#f43f5e" : (s.margin_call_triggered ? "#fb923c" : (s.status === "WARNING" ? "#fbbf24" : "#10b981")), borderRadius: [4, 4, 0, 0] },
        })),
      }],
    }, true);
    requestAnimationFrame(() => ch.resize());
  }
}

async function runMultiEngineExnessStress() {
  const checked = Array.from(document.querySelectorAll(".ex-multi-chk:checked")).map((el) => el.value);
  if (!checked.length) { showToast("กรุณาเลือกอย่างน้อย 1 Engine"); return; }
  const btn = $("btn-ex-multi-stress");
  if (btn) { btn.disabled = true; btn.textContent = "⏳ กำลังจำลอง..."; }
  try {
    const res = await apiFetch("/api/exness-planner/multi-stress", {
      method: "POST",
      body: JSON.stringify({
        strategy_ids: checked,
        basis_mode: $("ex-basis")?.value || "live",
        currency: $("ex-currency")?.value || "THB",
        capital: Number($("ex-capital")?.value || 100000),
        fx_rate: Number($("ex-fx-rate")?.value || 34.5),
        account_type: $("ex-account-type")?.value || "standard",
        broker_leverage: Number($("ex-broker-lev")?.value || 200),
        exposure_mult: Number($("ex-exposure-mult")?.value || 1.0),
        sl_atr_mult: Number($("ex-sl-atr")?.value || 2.0),
        stop_out_pct: Number($("ex-stop-out-pct")?.value || 0.0),
      }),
    });
    STATE.exMultiStress = res;
    renderExnessMarginStress(res.margin_stress, `รวม ${res.engine_count} Engines • ${res.active_orders_count} ขา • Eff ${res.effective_leverage}x`);
    showToast(`Stress-Test รวม ${res.engine_count} Engines (${res.active_orders_count} ขา) เรียบร้อย`);
  } catch (err) {
    showToast(`Stress-Test รวมไม่สำเร็จ: ${err.message}`);
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = "⚡ Stress-Test รวมหลาย Engine"; }
  }
}

$("btn-ex-multi-stress")?.addEventListener("click", runMultiEngineExnessStress);
$("ex-stop-out-pct")?.addEventListener("change", () => calculateExnessPlan());

// ===========================================================================
// 5. Market Pulse Regime-Switching Allocation Map & Cross-Asset Tail Corr
// ===========================================================================
function renderPulseRegimeAllocation() {
  const ra = STATE.marketPulse?.regime_allocation;
  if (!ra || !ra.computed || !$("pulse-ralloc-matrix")) return;
  if ($("pulse-ralloc-badge")) {
    $("pulse-ralloc-badge").textContent = `${ra.current_regime_label} (${ra.current_regime_id})`;
    $("pulse-ralloc-badge").style.borderColor = ra.current_regime_color || "#10b981";
    $("pulse-ralloc-badge").style.color = ra.current_regime_color || "#10b981";
  }
  const sg = ra.signals || {};
  if ($("pulse-ralloc-signals")) {
    $("pulse-ralloc-signals").textContent = `SPY vs SMA200: ${fmtSigned(sg.spy_dist_sma200_pct, 1, "%")} • VIX: ${sg.vix_latest ?? "-"} • ER20: ${fmtNum(sg.kaufman_er20, 2)}`;
  }
  const bks = ["trend", "momentum", "mean_rev", "all_weather", "exness_ls", "cash_shy"];
  const hdr = ["Trend", "Mom", "MR", "AW/Vol", "Exness", "SHY"];
  $("pulse-ralloc-matrix").innerHTML = `
    <thead>
      <tr>
        <th>Regime (Hist %)</th>
        ${hdr.map((h) => `<th class="num">${h}</th>`).join("")}
      </tr>
    </thead>
    <tbody>
      ${(ra.matrix || []).map((row) => `
        <tr class="${row.is_active ? "regime-row-active" : ""}">
          <td>
            <strong style="color:${row.color};">${row.is_active ? "▶ " : ""}${_escHtml(row.label)}</strong>
            <div style="font-size:10px;color:var(--text-dim);">${fmtNum(row.hist_pct, 0, "%")} ของเวลา • ${_escHtml(row.rule_th)}</div>
          </td>
          ${bks.map((k) => `<td class="num">${fmtNum((row.weights_pct || {})[k], 0, "%")}</td>`).join("")}
        </tr>
      `).join("")}
    </tbody>
  `;
  if ($("pulse-ralloc-weights")) {
    $("pulse-ralloc-weights").innerHTML = (ra.live_engine_weights || []).map((w) => `
      <div class="weight-bar-row" style="grid-template-columns: 185px 1fr 54px;">
        <span title="${_escHtml(w.name_en)}" style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-size:11.5px;">
          <strong style="color:${w.color};">${_escHtml(w.bucket_label.split(" ")[0])}</strong>: ${_escHtml(w.name_en.split("(")[0].trim().slice(0, 18))}
        </span>
        <div class="weight-bar-track"><div class="weight-bar-fill" style="width:${Math.min(100, w.weight_pct).toFixed(0)}%;background:${w.color};"></div></div>
        <span style="text-align:right;font-family:var(--font-mono);">${fmtNum(w.weight_pct, 0, "%")}</span>
      </div>
    `).join("");
  }
  const bt = ra.backtest || {};
  const sw = bt.regime_switched || {};
  const st = bt.static_equal || {};
  if ($("pulse-ralloc-bt-chip")) {
    $("pulse-ralloc-bt-chip").textContent = `Switched SR ${fmtNum(sw.sharpe, 2)} (DD ${fmtNum(sw.max_dd_pct, 1, "%")}) vs Static SR ${fmtNum(st.sharpe, 2)} (DD ${fmtNum(st.max_dd_pct, 1, "%")}) • ${bt.n_switches || 0} switches`;
  }
  const c = bt.curves || {};
  const ch = getOrCreateChart("chart-pulse-regime-bt");
  if (ch && (c.dates || []).length) {
    ch.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11 } },
      legend: { data: ["Regime-Switched", "Static Equal", "SPY"], textStyle: { color: "#cbd5e1", fontSize: 11 }, top: 0 },
      grid: { left: 48, right: 16, top: 28, bottom: 26 },
      xAxis: { type: "category", data: c.dates, axisLabel: { color: "#94a3b8", fontSize: 10 } },
      yAxis: { type: "value", axisLabel: { color: "#94a3b8", fontSize: 10 }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [
        { name: "Regime-Switched", type: "line", showSymbol: false, lineStyle: { color: "#10b981", width: 2.3 }, data: c.regime_eq },
        { name: "Static Equal", type: "line", showSymbol: false, lineStyle: { color: "#38bdf8", width: 1.7 }, data: c.static_eq },
        { name: "SPY", type: "line", showSymbol: false, lineStyle: { color: "#fbbf24", width: 1.3, type: "dashed" }, data: c.spy_eq },
      ],
    }, true);
    requestAnimationFrame(() => ch.resize());
  }
}

$("btn-pulse-send-hrp")?.addEventListener("click", () => {
  const ids = STATE.marketPulse?.regime_allocation?.hrp_seed_ids || [];
  if (!ids.length) { showToast("ไม่พบชุดกลยุทธ์จาก Regime Map"); return; }
  const factoryBtn = document.querySelector('.nav-tab[data-view="factory"]');
  if (factoryBtn && !factoryBtn.classList.contains("active")) factoryBtn.click();
  STATE.factorySelectedIds = new Set(ids);
  if (STATE.overview?.strategies) renderFactoryStrategySelector(STATE.overview.strategies);
  buildMultiStrategyPortfolio();
  $("hrp-builder-panel")?.scrollIntoView({ behavior: "smooth", block: "start" });
  showToast(`ส่ง ${ids.length} กลยุทธ์ที่ตรงกับ ${STATE.marketPulse.regime_allocation.current_regime_label} เข้า HRP Builder แล้ว`);
});

function renderPulseTailCorrChart() {
  const tc = STATE.marketPulse?.asset_tail_correlation;
  if (!tc || !tc.computed) return;
  const mode = STATE.pulseTailCorrMode || "crisis";
  if ($("pulse-tail-summary")) {
    $("pulse-tail-summary").innerHTML = `
      <span class="tail-kpi-pill good">Normal Avg Corr: <strong>${fmtNum(tc.avg_normal_corr, 2)}</strong> (${tc.n_normal_days}d)</span>
      <span class="tail-kpi-pill ${tc.avg_crisis_corr >= 0.35 ? "bad" : "warn"}">Tail 5% Avg Corr: <strong>${fmtNum(tc.avg_crisis_corr, 2)}</strong> (${tc.n_crisis_days}d, cutoff ${fmtNum(tc.tail_threshold_daily_pct, 2, "%")})</span>
      <span class="tail-kpi-pill ${tc.corr_spike >= 0.15 ? "bad" : "warn"}">Crisis Spike Δ: <strong>${fmtSigned(tc.corr_spike, 2)}</strong></span>
      <span class="tail-kpi-pill">Div Collapse: <strong>${fmtNum(tc.diversification_collapse_pct, 0, "%")}</strong></span>
    `;
  }
  if ($("pulse-tail-pairs")) {
    $("pulse-tail-pairs").innerHTML = (tc.worst_pairs || []).map((p) => `
      <div class="tail-pair-row">
        <span><strong>${_escHtml(p.label)}</strong></span>
        <span style="font-family:var(--font-mono);">
          ปกติ ${fmtNum(p.normal_corr, 2)} → วิกฤต <strong class="${p.crisis_corr >= 0.5 ? "text-rose" : "text-amber"}">${fmtNum(p.crisis_corr, 2)}</strong>
          <span class="text-cyan">(${fmtSigned(p.delta_corr, 2)})</span>
        </span>
      </div>
    `).join("");
  }
  const mat = mode === "normal" ? (tc.normal_matrix || []) : (mode === "delta" ? (tc.delta_matrix || []) : (tc.crisis_matrix || []));
  const labels = tc.labels || [];
  const ch = getOrCreateChart("chart-pulse-tail-corr");
  if (ch && mat.length && labels.length) {
    const data = [];
    for (let i = 0; i < mat.length; i++) {
      for (let j = 0; j < mat[i].length; j++) data.push([j, i, Number(Number(mat[i][j]).toFixed(2))]);
    }
    ch.setOption({
      backgroundColor: "transparent",
      tooltip: { position: "top", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11 }, formatter: (p) => `${labels[p.value[1]]} × ${labels[p.value[0]]}: <b>${p.value[2].toFixed(2)}</b>` },
      grid: { left: 68, right: 16, top: 14, bottom: 58 },
      xAxis: { type: "category", data: labels, axisLabel: { color: "#94a3b8", fontSize: 10, rotate: 30 } },
      yAxis: { type: "category", data: labels, axisLabel: { color: "#94a3b8", fontSize: 10 } },
      visualMap: { min: -1, max: 1, orient: "horizontal", left: "center", bottom: 0, itemWidth: 10, itemHeight: 110, textStyle: { color: "#94a3b8", fontSize: 10 }, inRange: { color: ["#38bdf8", "#1e293b", "#f43f5e"] } },
      series: [{ type: "heatmap", data, label: { show: labels.length <= 10, fontSize: 9.5, color: "#e2e8f0" } }],
    }, true);
    requestAnimationFrame(() => ch.resize());
  }
}

$("pulse-tail-tabs")?.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-ptmode]");
  if (!btn) return;
  STATE.pulseTailCorrMode = btn.dataset.ptmode;
  document.querySelectorAll("#pulse-tail-tabs .topic-chip").forEach((b) => b.classList.toggle("active", b === btn));
  renderPulseTailCorrChart();
});

// ===========================================================================
// 6. Webhook Alerts Center (Telegram / Discord) in Data Hub
// ===========================================================================
function renderAlertSettingsUI(data) {
  if (!data) return;
  const s = data.settings || {};
  STATE.alertSettings = s;
  if ($("alert-enabled-toggle")) $("alert-enabled-toggle").checked = Boolean(s.enabled);
  if ($("alert-regime-toggle")) $("alert-regime-toggle").checked = s.notify_on_regime_shift !== false;
  if ($("alert-feed-toggle")) $("alert-feed-toggle").checked = s.notify_on_feed_stale !== false;
  if ($("alert-dd-toggle")) $("alert-dd-toggle").checked = s.notify_on_dd_breach !== false;
  if ($("alert-tg-chat")) $("alert-tg-chat").value = s.telegram_chat_id || "";
  if ($("alert-tg-token")) $("alert-tg-token").placeholder = s.telegram_configured ? `ตั้งค่าแล้ว (${s.telegram_token_masked || "••••"}) — พิมพ์ใหม่เพื่อเปลี่ยน` : "123456:ABC-DEF...";
  if ($("alert-discord-url")) $("alert-discord-url").placeholder = s.discord_configured ? `ตั้งค่าแล้ว (${s.discord_webhook_masked || "••••"}) — พิมพ์ใหม่เพื่อเปลี่ยน` : "https://discord.com/api/webhooks/...";
  if ($("alert-stale-hours")) $("alert-stale-hours").value = s.stale_feed_hours ?? 36;
  if ($("alert-max-dd")) $("alert-max-dd").value = s.max_dd_alert_pct ?? -10;
  if ($("alert-cooldown")) $("alert-cooldown").value = s.cooldown_minutes ?? 180;

  if ($("alert-status-badge")) {
    const chTxt = [s.telegram_configured ? "TG" : null, s.discord_configured ? "Discord" : null].filter(Boolean).join(" + ");
    $("alert-status-badge").className = `badge ${chTxt ? "badge-pass" : "badge-branch"}`;
    $("alert-status-badge").textContent = chTxt ? `พร้อมส่ง (${chTxt}${s.enabled ? " • ON" : " • Manual"})` : "ยังไม่ผูก Webhook";
  }
  renderAlertHistory(data.history || []);
}

function renderAlertHistory(history) {
  if (!$("alert-history-body")) return;
  if (!history.length) {
    $("alert-history-body").innerHTML = `<tr><td colspan="6" style="text-align:center;color:var(--text-dim);padding:10px;">ยังไม่มีประวัติการแจ้งเตือน</td></tr>`;
    return;
  }
  $("alert-history-body").innerHTML = history.map((h) => `
    <tr>
      <td class="num">${(h.created_at || "").slice(0, 19).replace("T", " ")}</td>
      <td><span class="badge badge-branch" style="font-size:10px;">${_escHtml(h.alert_type)}</span></td>
      <td><span class="badge ${h.severity === "CRITICAL" ? "badge-fail" : (h.severity === "WARNING" ? "badge-rescue" : "badge-pass")}" style="font-size:10px;">${_escHtml(h.severity)}</span></td>
      <td>${_escHtml(h.channel || "-")}</td>
      <td><span class="badge ${h.status === "sent" ? "badge-pass" : "badge-fail"}" style="font-size:10px;">${_escHtml(h.status)}</span></td>
      <td style="font-size:11px;color:var(--text-muted);">${_escHtml(h.message)}</td>
    </tr>
  `).join("");
}

async function loadAlertSettings() {
  try {
    const data = await apiFetch("/api/alerts/settings");
    renderAlertSettingsUI(data);
  } catch (_) {}
}

async function saveAlertSettings() {
  const payload = {
    enabled: Boolean($("alert-enabled-toggle")?.checked),
    notify_on_regime_shift: Boolean($("alert-regime-toggle")?.checked),
    notify_on_feed_stale: Boolean($("alert-feed-toggle")?.checked),
    notify_on_dd_breach: Boolean($("alert-dd-toggle")?.checked),
    telegram_chat_id: $("alert-tg-chat")?.value?.trim() || "",
    stale_feed_hours: Number($("alert-stale-hours")?.value || 36),
    max_dd_alert_pct: Number($("alert-max-dd")?.value || -10),
    cooldown_minutes: Number($("alert-cooldown")?.value || 180),
  };
  const tgTok = $("alert-tg-token")?.value?.trim();
  const discUrl = $("alert-discord-url")?.value?.trim();
  if (tgTok) payload.telegram_bot_token = tgTok;
  if (discUrl) payload.discord_webhook_url = discUrl;
  try {
    const res = await apiFetch("/api/alerts/settings", { method: "POST", body: JSON.stringify(payload) });
    if ($("alert-tg-token")) $("alert-tg-token").value = "";
    if ($("alert-discord-url")) $("alert-discord-url").value = "";
    renderAlertSettingsUI(res);
    showToast("บันทึกตั้งค่า Webhook Alert เรียบร้อยแล้ว");
  } catch (err) {
    showToast(err.message);
  }
}

async function evaluateAlertsNow() {
  const ddVal = $("alert-check-dd")?.value?.trim();
  try {
    const res = await apiFetch("/api/alerts/evaluate", {
      method: "POST",
      body: JSON.stringify({
        stale_feed_hours: Number($("alert-stale-hours")?.value || 36),
        max_dd_alert_pct: Number($("alert-max-dd")?.value || -10),
        notify_on_regime_shift: Boolean($("alert-regime-toggle")?.checked),
        notify_on_feed_stale: Boolean($("alert-feed-toggle")?.checked),
        notify_on_dd_breach: Boolean($("alert-dd-toggle")?.checked),
        portfolio_dd_pct: ddVal ? Number(ddVal) : null,
      }),
    });
    const box = $("alert-eval-box");
    if (box) {
      if (res.ok) {
        box.innerHTML = `<span class="text-emerald">✓ ระบบปกติทั้งหมด</span> • Regime ปัจจุบัน: <strong>${_escHtml(res.current_regime_label || "-")}</strong> • ตรวจเมื่อ ${res.checked_at}`;
      } else {
        box.innerHTML = (res.alerts || []).map((a) => `<div style="margin-bottom:3px;"><span class="badge ${a.severity === "CRITICAL" ? "badge-fail" : "badge-rescue"}" style="font-size:10px;">${a.severity}</span> <strong>${_escHtml(a.title)}</strong> — ${_escHtml(a.message_th)}</div>`).join("");
      }
    }
    if (res.history) renderAlertHistory(res.history);
  } catch (err) {
    showToast(`ตรวจเงื่อนไขไม่สำเร็จ: ${err.message}`);
  }
}

async function sendAlertTest() {
  const btn = $("btn-alert-test");
  if (btn) { btn.disabled = true; btn.textContent = "⏳ กำลังส่ง..."; }
  try {
    const res = await apiFetch("/api/alerts/test", {
      method: "POST",
      body: JSON.stringify({
        telegram_bot_token: $("alert-tg-token")?.value?.trim() || "",
        telegram_chat_id: $("alert-tg-chat")?.value?.trim() || "",
        discord_webhook_url: $("alert-discord-url")?.value?.trim() || "",
      }),
    });
    if (res.sent) showToast("ส่งข้อความทดสอบ Webhook สำเร็จ!");
    else showToast(`ส่งไม่สำเร็จ: ${res.error || JSON.stringify(res.results || [])}`);
    if (res.history) renderAlertHistory(res.history);
  } catch (err) {
    showToast(`ส่งทดสอบไม่สำเร็จ: ${err.message}`);
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = "📨 ส่งข้อความทดสอบ"; }
  }
}

$("btn-alert-save")?.addEventListener("click", saveAlertSettings);
$("btn-alert-evaluate")?.addEventListener("click", evaluateAlertsNow);
$("btn-alert-test")?.addEventListener("click", sendAlertTest);

// ===========================================================================
// 7. Apex Velocity Surge (Daily Breakout Rocket Screener & Rotator)
// ===========================================================================
async function loadVelocitySurgeReport() {
  if (!STATE.velocitySurgeReport && $("vel-live-banner")) {
    $("vel-live-banner").innerHTML = `<span style="font-size:12px;color:var(--text-muted);">⏳ กำลังสแกน ~106 หุ้น &amp; ETF เพื่อคัดกรองจรวดพุ่งแรงรายวัน...</span>`;
  }
  try {
    const rep = await apiFetch("/api/velocity-surge/report");
    STATE.velocitySurgeReport = rep;
    renderVelocitySurgeReport(rep);
  } catch (err) {
    if ($("vel-live-banner")) {
      $("vel-live-banner").innerHTML = `<span class="text-rose" style="font-size:12px;">โหลด Velocity Surge ไม่สำเร็จ: ${_escHtml(err.message)}</span>`;
    }
  }
}

function applyVelocityPreset(presetId) {
  const rep = STATE.velocitySurgeReport;
  const p = (rep?.presets || []).find((x) => x.id === presetId)?.params;
  if (!p) return;
  if ($("vel-max-gross")) $("vel-max-gross").value = p.max_gross;
  if ($("vel-top-k")) $("vel-top-k").value = p.top_k;
  if ($("vel-trail-stop")) $("vel-trail-stop").value = Math.round(Number(p.trail_stop || -0.14) * 100);
  if ($("vel-swap-margin")) $("vel-swap-margin").value = p.swap_margin;
  if ($("vel-min-hold")) $("vel-min-hold").value = p.min_hold;
  if ($("vel-target-vol")) $("vel-target-vol").value = Math.round(Number(p.target_vol || 0.44) * 100);
  if ($("vel-include-btc")) $("vel-include-btc").checked = Boolean(p.include_btc);
  simulateVelocitySurge(presetId);
}

async function simulateVelocitySurge(presetId = "") {
  const btn = $("btn-vel-simulate");
  if (btn) { btn.disabled = true; btn.textContent = "⏳ กำลังจำลองรายวัน..."; }
  try {
    const body = {
      preset_id: presetId || undefined,
      max_gross: Number($("vel-max-gross")?.value || 2.0),
      top_k: Number($("vel-top-k")?.value || 5),
      trail_stop: Number($("vel-trail-stop")?.value || -14),
      swap_margin: Number($("vel-swap-margin")?.value || 1.55),
      min_hold: Number($("vel-min-hold")?.value || 7),
      target_vol: Number($("vel-target-vol")?.value || 44),
      cost_bps: Number($("vel-cost-bps")?.value || 10),
      include_btc: Boolean($("vel-include-btc")?.checked),
    };
    const rep = await apiFetch("/api/velocity-surge/simulate", { method: "POST", body: JSON.stringify(body) });
    STATE.velocitySurgeReport = rep;
    renderVelocitySurgeReport(rep);
    if (rep.cloud_snapshot) {
      showToast("โหลดPreset Velocity Surge ล่าสุดแล้ว (รันพารามิเตอร์อิสระได้บนเครื่อง Local)");
    } else {
      showToast(`จำลอง Velocity Surge เสร็จ: CAGR ${fmtNum(rep.active?.cagr_pct, 1, "%")} • Sharpe ${fmtNum(rep.active?.sharpe, 2)}`);
    }
  } catch (err) {
    showToast(`จำลอง Velocity Surge ไม่สำเร็จ: ${err.message}`);
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = "⚡ จำลอง Velocity Surge"; }
  }
}

$("btn-vel-simulate")?.addEventListener("click", () => simulateVelocitySurge(""));

function renderVelocitySurgeReport(rep) {
  if (!rep || !$("vel-kpis-grid")) return;
  const act = rep.active || {};
  const p1 = rep.pure_1x || {};
  const diag = rep.diagnostics || {};

  if ($("vel-pure-badge")) {
    $("vel-pure-badge").className = `badge ${p1.passed ? "badge-pass" : "badge-rescue"}`;
    $("vel-pure-badge").textContent = `Pure 1.0x Stock/ETF: CAGR ${fmtNum(p1.cagr_pct, 1, "%")} • OOS ${fmtNum(p1.oos_cagr_pct, 1, "%")}`;
  }
  if ($("vel-hyper-badge")) {
    $("vel-hyper-badge").textContent = `Active ${fmtNum(rep.params?.max_gross, 1)}x: CAGR ${fmtNum(act.cagr_pct, 1, "%")} • Calmar ${fmtNum(act.calmar, 2)}`;
  }
  if ($("vel-date-chip")) {
    $("vel-date-chip").textContent = `${diag.universe_size || 105} Assets • ณ ${rep.as_of_date || "-"}`;
  }

  $("vel-kpis-grid").innerHTML = `
    <div class="kpi-card">
      <div class="kpi-label">Active CAGR / OOS (2020+)</div>
      <div class="kpi-value text-emerald">${fmtNum(act.cagr_pct, 1, "%")} <span style="font-size:15px;color:var(--cyan);">/ OOS ${fmtNum(act.oos_cagr_pct, 1, "%")}</span></div>
      <div class="kpi-sub">1.0x ล้วน: ${fmtNum(p1.cagr_pct, 1, "%")} (OOS ${fmtNum(p1.oos_cagr_pct, 1, "%")}) • $10k → $${Number(act.wealth_10k_usd || 0).toLocaleString()}</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">Sharpe / Calmar (หลังหัก 10 bps)</div>
      <div class="kpi-value text-cyan">${fmtNum(act.sharpe, 2)} <span style="font-size:15px;color:var(--indigo);">/ Cal ${fmtNum(act.calmar, 2)}</span></div>
      <div class="kpi-sub">OOS Sharpe ${fmtNum(act.oos_sharpe, 2)} • ปี 2022: ${fmtSigned(act.ret_2022_pct, 1, "%")}</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">Max Drawdown / Boot DD95%</div>
      <div class="kpi-value text-rose">${fmtNum(act.max_drawdown_pct, 1, "%")}</div>
      <div class="kpi-sub">Boot DD95: ${fmtNum(act.boot_dd_95_pct, 1, "%")} • P(Ruin -70%): ${fmtNum(act.prob_dd_70_ruin_pct, 1, "%")}</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">Daily Rotation / Avg Hold</div>
      <div class="kpi-value text-amber">${fmtNum(diag.avg_hold_days, 1, " วัน")}</div>
      <div class="kpi-sub">Swaps: ${diag.total_swaps || 0} ครั้ง • Turnover: ${fmtNum(act.ann_turnover_x, 1, "x/yr")}</div>
    </div>
  `;

  if ($("vel-live-banner")) {
    const holds = (diag.current_holdings || []).filter((h) => h.ticker !== "SHY").map((h) => `<strong>${h.ticker}</strong> ${fmtNum(h.weight_pct, 1, "%")}`).join(" • ") || "พัก SHY 100%";
    const shyPct = fmtNum(diag.shy_pct, 1, "%");
    $("vel-live-banner").innerHTML = `
      <div style="font-size:12px;line-height:1.6;">
        <div><strong>สถานะตลาด:</strong> ${diag.spy_above_sma200 ? '<span class="text-emerald">▲ SPY > SMA200 (Bull Full Slots)</span>' : '<span class="text-amber">▼ SPY ≤ SMA200 (Defensive Slots)</span>'} • Rolling DD: <strong class="${(diag.live_dd_pct || 0) <= -12 ? "text-rose" : "text-cyan"}">${fmtNum(diag.live_dd_pct, 1, "%")}</strong> • DD Brake: <strong>${fmtNum(diag.live_brake_mult, 2, "x")}</strong></div>
        <div style="margin-top:4px;"><strong>จรวดที่ถือครองตอนนี้:</strong> ${holds} <span style="color:var(--text-dim);">• SHY/Margin: ${shyPct}</span></div>
      </div>
    `;
  }

  // Presets table
  if ($("vel-presets-table")) {
    $("vel-presets-table").innerHTML = `
      <thead>
        <tr>
          <th>โหมดคันเร่ง (คลิกโหลด)</th>
          <th class="num">CAGR</th>
          <th class="num">OOS</th>
          <th class="num">Sharpe</th>
          <th class="num">MaxDD</th>
          <th class="num">2022</th>
          <th class="num">$10k→</th>
        </tr>
      </thead>
      <tbody>
        ${(rep.presets || []).map((p) => `
          <tr style="cursor:pointer;" onclick="applyVelocityPreset('${_escHtml(p.id)}')" title="${_escHtml(p.label_th)}">
            <td><strong>${_escHtml(p.label_en)}</strong><div style="font-size:10px;color:var(--text-dim);">${_escHtml(p.label_th)}</div></td>
            <td class="num text-emerald"><strong>${fmtNum(p.cagr_pct, 1, "%")}</strong></td>
            <td class="num text-cyan">${fmtNum(p.oos_cagr_pct, 1, "%")}</td>
            <td class="num">${fmtNum(p.sharpe, 2)}</td>
            <td class="num text-rose">${fmtNum(p.max_drawdown_pct, 1, "%")}</td>
            <td class="num ${p.ret_2022_pct >= 0 ? "text-emerald" : "text-amber"}">${fmtSigned(p.ret_2022_pct, 1, "%")}</td>
            <td class="num">$${Number(p.wealth_10k_usd || 0).toLocaleString()}</td>
          </tr>
        `).join("")}
      </tbody>
    `;
  }

  // Yearly returns table
  if ($("vel-yearly-table")) {
    const yrs = [...(rep.yearly || [])].reverse();
    $("vel-yearly-table").innerHTML = `
      <thead>
        <tr>
          <th>ปี</th>
          <th class="num">Hyper 2x</th>
          <th class="num">Pure 1x</th>
          <th class="num">QQQ</th>
          <th class="num">SPY</th>
        </tr>
      </thead>
      <tbody>
        ${yrs.map((y) => `
          <tr>
            <td class="num"><strong>${y.year}</strong></td>
            <td class="num ${y.hyper_pct >= 0 ? "text-emerald" : "text-rose"}"><strong>${fmtSigned(y.hyper_pct, 1, "%")}</strong></td>
            <td class="num ${y.pure1x_pct >= 0 ? "text-emerald" : "text-rose"}">${fmtSigned(y.pure1x_pct, 1, "%")}</td>
            <td class="num ${y.qqq_pct >= 0 ? "text-cyan" : "text-rose"}">${fmtSigned(y.qqq_pct, 1, "%")}</td>
            <td class="num ${y.spy_pct >= 0 ? "" : "text-rose"}">${fmtSigned(y.spy_pct, 1, "%")}</td>
          </tr>
        `).join("")}
      </tbody>
    `;
  }

  // Log-scale wealth chart
  const wc = rep.wealth_chart || {};
  const ch = getOrCreateChart("chart-vel-equity");
  if (ch && (wc.dates || []).length) {
    ch.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11 } },
      legend: { data: ["Velocity 2.0x", "Pure 1.0x", "QQQ", "SPY"], textStyle: { color: "#cbd5e1", fontSize: 10.5 }, top: 0 },
      grid: { left: 60, right: 16, top: 28, bottom: 26 },
      xAxis: { type: "category", data: wc.dates, axisLabel: { color: "#94a3b8", fontSize: 10 } },
      yAxis: { type: "log", min: 5000, axisLabel: { color: "#94a3b8", fontSize: 10, formatter: (v) => v >= 1e6 ? `$${(v / 1e6).toFixed(1)}M` : `$${(v / 1e3).toFixed(0)}k` }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [
        { name: "Velocity 2.0x", type: "line", showSymbol: false, lineStyle: { color: "#f97316", width: 2.3 }, data: wc.hyper_10k },
        { name: "Pure 1.0x", type: "line", showSymbol: false, lineStyle: { color: "#10b981", width: 2.0 }, data: wc.pure1x_10k },
        { name: "QQQ", type: "line", showSymbol: false, lineStyle: { color: "#38bdf8", width: 1.5 }, data: wc.qqq_10k },
        { name: "SPY", type: "line", showSymbol: false, lineStyle: { color: "#94a3b8", width: 1.3, type: "dashed" }, data: wc.spy_10k },
      ],
    }, true);
    requestAnimationFrame(() => ch.resize());
  }

  renderVelRadarTable();

  // Daily swap ledger
  const swaps = diag.daily_swaps || [];
  if ($("vel-swaps-chip")) $("vel-swaps-chip").textContent = `${swaps.length} รายการล่าสุด (จากทั้งหมด ${diag.total_swaps || 0} ครั้ง)`;
  if ($("vel-swaps-table")) {
    const actCls = { ROCKET_TAKEOVER: "vel-act-takeover", NEW_BREAKOUT: "vel-act-breakout", TRAILING_STOP: "vel-act-stop", SMA50_BREAK: "vel-act-stop", RANK_FADE: "vel-act-fade", REGIME_TRIM: "vel-act-fade" };
    $("vel-swaps-table").innerHTML = `
      <thead>
        <tr>
          <th>วันที่</th>
          <th>เหตุการณ์</th>
          <th>สินทรัพย์ (เข้า/ออก)</th>
          <th class="num">ราคา</th>
          <th class="num">ถือ (วัน)</th>
          <th class="num">PnL ไม้เก่า</th>
          <th>เหตุผล</th>
        </tr>
      </thead>
      <tbody>
        ${swaps.map((s) => `
          <tr>
            <td class="num">${s.date}</td>
            <td><span class="${actCls[s.action] || ""}">${_escHtml(s.action)}</span></td>
            <td><strong>${_escHtml(s.ticker)}</strong>${s.replaced_ticker ? ` <span style="color:var(--text-dim);">← ${_escHtml(s.replaced_ticker)}</span>` : ""}</td>
            <td class="num">$${fmtNum(s.price, 2)}</td>
            <td class="num">${s.hold_days ?? "-"}</td>
            <td class="num ${(s.trade_pnl_pct ?? 0) > 0 ? "text-emerald" : ((s.trade_pnl_pct ?? 0) < 0 ? "text-rose" : "")}">${s.trade_pnl_pct !== null && s.trade_pnl_pct !== undefined ? fmtSigned(s.trade_pnl_pct, 1, "%") : "-"}</td>
            <td style="font-size:11px;color:var(--text-muted);">${_escHtml(s.reason_th)}</td>
          </tr>
        `).join("")}
      </tbody>
    `;
  }
}

function renderVelRadarTable() {
  const tbl = $("vel-radar-table");
  const rowsAll = STATE.velocitySurgeReport?.diagnostics?.live_radar || [];
  if (!tbl) return;
  const f = STATE.velRadarFilter || "all";
  const rows = rowsAll.filter((r) => {
    if (f === "all") return true;
    if (f === "IN_PORTFOLIO") return r.status === "IN_PORTFOLIO";
    if (f === "Stock") return r.asset_type === "Stock";
    return r.asset_type !== "Stock";
  });
  const stHtml = (r) => {
    if (r.status === "IN_PORTFOLIO") return `<span class="vel-pill-hold">IN PORT ${fmtNum(r.weight_pct, 1, "%")}</span>`;
    if (r.status === "BREAKOUT_READY") return `<span class="vel-pill-ready">🔥 BREAKOUT</span>`;
    return `<span class="vel-pill-watch">WATCH</span>`;
  };
  tbl.innerHTML = `
    <thead>
      <tr>
        <th class="num">#</th>
        <th>Ticker / กลุ่ม</th>
        <th>ประเภท</th>
        <th class="num">ราคา</th>
        <th class="num">5D%</th>
        <th class="num">10D%</th>
        <th class="num">21D%</th>
        <th class="num">63D%</th>
        <th class="num">Accel</th>
        <th class="num">%52W Hi</th>
        <th class="num">Score</th>
        <th class="num">Stop Px</th>
        <th>สถานะ</th>
      </tr>
    </thead>
    <tbody>
      ${rows.map((r) => `
        <tr>
          <td class="num">${r.rank}</td>
          <td><strong>${_escHtml(r.ticker)}</strong><div style="font-size:10px;color:var(--text-dim);">${_escHtml(r.sector_th)}</div></td>
          <td><span class="badge badge-branch" style="font-size:9.5px;">${_escHtml(r.asset_type)}</span></td>
          <td class="num">$${fmtNum(r.price, 2)}</td>
          <td class="num ${r.r5_pct >= 0 ? "text-emerald" : "text-rose"}">${fmtSigned(r.r5_pct, 1, "%")}</td>
          <td class="num ${r.r10_pct >= 0 ? "text-emerald" : "text-rose"}">${fmtSigned(r.r10_pct, 1, "%")}</td>
          <td class="num ${r.r21_pct >= 0 ? "text-emerald" : "text-rose"}"><strong>${fmtSigned(r.r21_pct, 1, "%")}</strong></td>
          <td class="num ${r.r63_pct >= 0 ? "text-emerald" : "text-rose"}">${fmtSigned(r.r63_pct, 1, "%")}</td>
          <td class="num ${r.accel_pct >= 0 ? "text-cyan" : "text-amber"}">${fmtSigned(r.accel_pct, 1, "%")}</td>
          <td class="num">${fmtNum(r.prox252_pct, 0, "%")}</td>
          <td class="num"><strong>${fmtNum(r.surge_score, 2)}</strong></td>
          <td class="num text-rose">$${fmtNum(r.trail_stop_px, 2)}</td>
          <td>${stHtml(r)}</td>
        </tr>
      `).join("")}
    </tbody>
  `;
}

$("vel-radar-filters")?.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-vrf]");
  if (!btn) return;
  STATE.velRadarFilter = btn.dataset.vrf;
  document.querySelectorAll("#vel-radar-filters .topic-chip").forEach((b) => b.classList.toggle("active", b === btn));
  renderVelRadarTable();
});

// ===========================================================================
// External Strategy Scout Gauntlet (YouTube, Google, Quant Blogs, GitHub)
// ===========================================================================
async function loadExternalGauntlet() {
  try {
    const rep = await apiFetch("/api/external-scout/gauntlet");
    STATE.externalGauntlet = rep;
    renderExternalGauntlet(rep);
  } catch (err) {
    if ($("ext-gauntlet-date-badge")) {
      $("ext-gauntlet-date-badge").textContent = "โหลดไม่สำเร็จ";
    }
  }
}

function renderExternalGauntlet(rep) {
  const tbl = $("ext-gauntlet-table");
  if (!rep || !tbl) return;
  const sm = rep.summary || {};
  if ($("ext-gauntlet-date-badge")) {
    $("ext-gauntlet-date-badge").textContent = `${sm.total_tested || 0} ระบบ • ณ ${rep.as_of_date || "-"}`;
  }
  if ($("ext-gauntlet-kpis")) {
    $("ext-gauntlet-kpis").innerHTML = `
      <div class="kpi-card">
        <div class="kpi-label">ทดสอบทั้งหมด (External Scout)</div>
        <div class="kpi-value text-cyan">${sm.total_tested || 0} <span style="font-size:14px;color:var(--text-muted);">ระบบ</span></div>
        <div class="kpi-sub">${(sm.sources_covered || []).join(" • ")}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">ผ่าน 5/5 &amp; บรรจุเข้าคลังแล้ว</div>
        <div class="kpi-value text-emerald">${sm.promoted_count || 0} <span style="font-size:14px;">กลยุทธ์</span></div>
        <div class="kpi-sub">เพิ่มเข้า Strategy Stock &amp; Validation Lab แล้ว</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">เฉียดเกณฑ์ / คัดตกโปร่งใส</div>
        <div class="kpi-value text-amber">${sm.borderline_count || 0} <span style="font-size:14px;color:var(--rose);">/ ${sm.rejected_count || 0}</span></div>
        <div class="kpi-sub">ไม่ผ่านเกณฑ์ 5 ข้อ (ไม่นำเข้าคลังจริง)</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">ตรวจ Look-Ahead Leakage</div>
        <div class="kpi-value text-emerald">${sm.zero_lookahead_passed || 0}/${sm.total_tested || 0}</div>
        <div class="kpi-sub">T+1 Strictly Causal • 10 bps/side • SHY จริง</div>
      </div>
    `;
  }

  const f = STATE.extGauntletFilter || "all";
  const rows = (rep.candidates || []).filter((r) => {
    if (f === "all") return true;
    if (f === "PROMOTED") return r.status === "PROMOTED";
    if (f === "NON_PROMOTED") return r.status !== "PROMOTED";
    if (f === "YouTube") return String(r.platform || "") === "YouTube" || String(r.source_label || "").includes("YouTube");
    if (f === "GoogleBlogs") return ["Google", "Quantpedia", "Allocate Smartly", "Alpha Architect", "GitHub"].includes(r.platform);
    return true;
  });

  const srcBadge = (p) => {
    if (p === "YouTube") return "ext-src-yt";
    if (p === "Google") return "ext-src-google";
    if (p === "GitHub") return "ext-src-gh";
    return "ext-src-blog";
  };
  const stPill = (s) => {
    if (s === "PROMOTED") return `<span class="ext-status-promoted">✓ เข้าคลังแล้ว</span>`;
    if (s === "BORDERLINE_WATCH") return `<span class="ext-status-watch">⚠ เฉียดเกณฑ์</span>`;
    return `<span class="ext-status-rejected">✕ คัดตก</span>`;
  };

  tbl.innerHTML = `
    <thead>
      <tr>
        <th>กลยุทธ์ / ผู้คิดค้น</th>
        <th>แหล่งที่มา</th>
        <th>สถานะ</th>
        <th class="num">เกรด</th>
        <th class="num">CAGR</th>
        <th class="num">OOS</th>
        <th class="num">Sharpe / OOS</th>
        <th class="num">MaxDD</th>
        <th class="num">2022</th>
        <th class="num">Leak</th>
        <th>การจัดการ / เหตุผล</th>
      </tr>
    </thead>
    <tbody>
      ${rows.map((r) => `
        <tr>
          <td>
            <strong>${_escHtml(r.name_en)}</strong>
            <div style="font-size:10.5px;color:var(--text-dim);">${_escHtml(r.name_th)} • ${_escHtml(r.author)}</div>
          </td>
          <td>
            <span class="badge ${srcBadge(r.platform)}" style="font-size:10px;">${_escHtml(r.platform)}</span>
            ${r.source_url ? ` <a href="${_escHtml(r.source_url)}" target="_blank" rel="noopener noreferrer" style="font-size:10px;color:var(--cyan);">ต้นทาง ↗</a>` : ""}
          </td>
          <td>${stPill(r.status)}</td>
          <td class="num"><strong>${_escHtml(r.grade)}</strong> (${r.score}/${r.max_score})</td>
          <td class="num ${r.cagr_pct >= 6 ? "text-emerald" : "text-amber"}"><strong>${fmtNum(r.cagr_pct, 1, "%")}</strong></td>
          <td class="num text-cyan">${fmtNum(r.oos_cagr_pct, 1, "%")}</td>
          <td class="num">${fmtNum(r.sharpe, 2)} / ${fmtNum(r.oos_sharpe, 2)}</td>
          <td class="num ${r.max_drawdown_pct >= -25 ? "text-emerald" : "text-rose"}">${fmtNum(r.max_drawdown_pct, 1, "%")}</td>
          <td class="num ${r.ret_2022_pct >= 0 ? "text-emerald" : "text-amber"}">${fmtSigned(r.ret_2022_pct, 1, "%")}</td>
          <td class="num text-emerald">${Number(r.lookahead_leak || 0) <= 1e-10 ? "0.0" : fmtNum(r.lookahead_leak, 4)}</td>
          <td>
            ${r.strategy_id
              ? `<button type="button" class="btn btn-primary btn-xs" onclick="openStrategyModal('${_escHtml(r.strategy_id)}', 'perf')">เปิดดูในคลัง →</button>`
              : `<div style="font-size:10.5px;color:var(--text-muted);max-width:220px;">${_escHtml(r.verdict_th)}</div>`}
          </td>
        </tr>
      `).join("")}
    </tbody>
  `;
}

$("ext-gauntlet-filters")?.addEventListener("click", (e) => {
  const btn = e.target.closest(".ext-gauntlet-pill");
  if (!btn) return;
  STATE.extGauntletFilter = btn.dataset.extFilter || "all";
  document.querySelectorAll("#ext-gauntlet-filters .ext-gauntlet-pill").forEach((b) => b.classList.toggle("active", b === btn));
  if (STATE.externalGauntlet) renderExternalGauntlet(STATE.externalGauntlet);
});

// ===========================================================================
// Live Trading Cockpit (6 Hedge-Fund Systems)
// ===========================================================================
$("btn-jump-dsl-from-research")?.addEventListener("click", () => {
  const btn = document.querySelector('.nav-tab[data-view="cockpit"]');
  if (btn) btn.click();
  setTimeout(() => $("cockpit-dsl-panel")?.scrollIntoView({ behavior: "smooth", block: "start" }), 180);
});

document.querySelectorAll(".cockpit-jump-pill").forEach((pill) => {
  pill.addEventListener("click", () => {
    const sel = pill.dataset.cjump;
    if (!sel) return;
    if (typeof window._avJumpToCockpitPanel === "function") {
      window._avJumpToCockpitPanel(sel);
      return;
    }
    const target = document.querySelector(sel);
    if (!target) return;
    document.querySelectorAll(".cockpit-jump-pill").forEach((p) => p.classList.toggle("active", p === pill));
    target.scrollIntoView({ behavior: "smooth", block: "start" });
  });
});

let _cockpitLoadedOnce = false;
let _cockpitConsensusSettled = false;
async function loadLiveCockpitAll(force = false) {
  if (_cockpitLoadedOnce && !force) {
    resizeVisibleCharts();
    return;
  }
  _cockpitLoadedOnce = true;
  await Promise.allSettled([
    loadCockpitOverview(),
    loadCockpitEventRisk(),
    loadCockpitForwardTest(),
    loadCockpitCrisisReplay(),
    loadCockpitDslPresets(),
    loadCockpitThaiReality(),
    loadCockpitQFLab(),
    loadCockpitTextbookLab(),
    loadCockpitFactorLab(),
    loadCockpitIntradayFunding(),
    loadCockpitSurvivorshipDigest(),
    loadCockpitAiDesk(),
    loadCockpitMedsoopa(),
    loadCockpitGlobalIntel(),
    loadCockpitWhaleFlows(),
    loadCockpitFrontierQuant(),
  ]);
  _cockpitConsensusSettled = true;
  renderCockpitConsensus();
  resizeVisibleCharts();
}

// --- System 1: Trade Diff & Morning Brief ---
async function loadCockpitOverview() {
  try {
    const ov = await apiFetch("/api/cockpit/overview");
    STATE.cockpitOverview = ov;
    STATE.cockpitTicket = ov.default_ticket;
    if ($("cockpit-regime-badge")) $("cockpit-regime-badge").textContent = ov.regime_label || "Neutral";
    if ($("cockpit-date-badge")) $("cockpit-date-badge").textContent = `ณ ${ov.as_of_date || "-"} • FX ${fmtNum(ov.fx_usdthb, 2)}`;
    if ($("ck-td-mp-badge")) {
      $("ck-td-mp-badge").textContent = (ov.actual_positions_count || 0) > 0
        ? `ดึงจริงจาก My Portfolio (${ov.actual_positions_count} ไม้)`
        : "จำลองจากเงินทุนตั้งต้น";
    }
    if ($("ck-td-strategy") && (ov.model_list || []).length) {
      $("ck-td-strategy").innerHTML = ov.model_list.map((m) => `<option value="${_escHtml(m.key)}">${_escHtml(m.label_th)}</option>`).join("");
      $("ck-td-strategy").value = ov.default_strategy_key || ov.model_list[0].key;
    }
    if (ov.default_ticket) renderCockpitTradeTicket(ov.default_ticket);
  } catch (_) {}
}

function renderCockpitTradeTicket(tk) {
  if (!tk || !$("ck-td-table")) return;
  const sm = tk.summary || {};
  if ($("ck-td-kpis")) {
    $("ck-td-kpis").innerHTML = `
      <div class="kpi-card"><div class="kpi-label">มูลค่าพอร์ตอ้างอิง</div><div class="kpi-value text-cyan">$${Number(sm.total_equity_usd || 0).toLocaleString()}</div><div class="kpi-sub">฿${Number(sm.total_equity_thb || 0).toLocaleString()} (@ ${fmtNum(sm.fx_usdthb, 2)})</div></div>
      <div class="kpi-card"><div class="kpi-label">Portfolio Drift รวม</div><div class="kpi-value text-amber">${fmtNum(sm.l1_drift_pct, 1, "%")}</div><div class="kpi-sub">ต้องส่งคำสั่ง ${sm.trade_count || 0} รายการ</div></div>
      <div class="kpi-card"><div class="kpi-label">ยอด BUY / SELL รวม</div><div class="kpi-value text-emerald">$${Number(sm.buy_total_usd || 0).toLocaleString()}</div><div class="kpi-sub">ขาย $${Number(sm.sell_total_usd || 0).toLocaleString()}</div></div>
      <div class="kpi-card"><div class="kpi-label">ค่าธรรมเนียมประมาณการ</div><div class="kpi-value text-rose">$${fmtNum(sm.est_fee_usd, 2)}</div><div class="kpi-sub">฿${Number(sm.est_fee_thb || 0).toLocaleString()}</div></div>
    `;
  }
  const actBadge = (a) => a === "BUY" ? '<span class="ext-status-promoted">BUY</span>' : (a === "SELL" ? '<span class="ext-status-rejected">SELL</span>' : '<span class="badge badge-branch">HOLD</span>');
  $("ck-td-table").innerHTML = `
    <thead><tr><th>Action</th><th>Ticker</th><th class="num">Actual%</th><th class="num">Target%</th><th class="num">Δ Qty</th><th class="num">Δ USD</th><th class="num">Δ THB</th><th>เหตุผล</th></tr></thead>
    <tbody>
      ${(tk.rows || []).map((r) => `
        <tr>
          <td>${actBadge(r.action)}</td>
          <td><strong>${_escHtml(r.ticker)}</strong></td>
          <td class="num">${fmtNum(r.actual_weight_pct, 1, "%")}</td>
          <td class="num">${fmtNum(r.target_weight_pct, 1, "%")}</td>
          <td class="num ${r.delta_qty > 0 ? "text-emerald" : (r.delta_qty < 0 ? "text-rose" : "")}">${fmtSigned(r.delta_qty, 3)}</td>
          <td class="num">${r.delta_usd >= 0 ? "+" : "-"}$${Math.abs(Math.round(r.delta_usd || 0)).toLocaleString()}</td>
          <td class="num">${r.delta_thb >= 0 ? "+" : "-"}฿${Math.abs(Math.round(r.delta_thb || 0)).toLocaleString()}</td>
          <td style="font-size:10.5px;color:var(--text-muted);">${_escHtml(r.reason_th)}</td>
        </tr>
      `).join("")}
    </tbody>
  `;
  if ($("ck-td-brief")) $("ck-td-brief").textContent = tk.morning_brief_text || "";
}

$("btn-ck-calc-diff")?.addEventListener("click", async () => {
  try {
    const tk = await apiFetch("/api/cockpit/trade-diff", {
      method: "POST",
      body: JSON.stringify({
        strategy_key: $("ck-td-strategy")?.value || "velocity_surge_1x",
        capital_thb: Number($("ck-td-capital")?.value || 100000),
        extra_cash_usd: Number($("ck-td-cash")?.value || 0),
        commission_bps: Number($("ck-td-comm")?.value || 10),
        use_my_portfolio: Boolean($("ck-td-use-mp")?.checked),
      }),
    });
    STATE.cockpitTicket = tk;
    renderCockpitTradeTicket(tk);
    showToast(`คำนวณใบสั่งซื้อ/ขายสำเร็จ: ${tk.summary?.trade_count || 0} รายการ`);
  } catch (err) {
    showToast(`คำนวณ Trade Diff ไม่สำเร็จ: ${err.message}`);
  }
});

$("btn-ck-copy-csv")?.addEventListener("click", () => {
  const txt = STATE.cockpitTicket?.csv_text || "";
  if (!txt) return;
  navigator.clipboard?.writeText(txt).then(() => showToast("คัดลอก CSV ใบสั่งซื้อ/ขายแล้ว")).catch(() => showToast("คัดลอกไม่สำเร็จ"));
});

$("btn-ck-send-brief")?.addEventListener("click", async () => {
  const msg = STATE.cockpitTicket?.morning_brief_text || "";
  if (!msg) return;
  try {
    const res = await apiFetch("/api/cockpit/send-brief", {
      method: "POST",
      body: JSON.stringify({ title: "📋 AlphaVault Morning Brief", message: msg }),
    });
    showToast(res.dispatched ? "ส่ง Morning Brief เข้า Telegram/Discord สำเร็จ!" : (res.reason || "ยังไม่ได้ตั้งค่า Webhook ในแท็บ Data Hub"));
  } catch (err) {
    showToast(`ส่งไม่สำเร็จ: ${err.message}`);
  }
});

// --- System 2: Earnings & Macro Event Risk Guard ---
async function loadCockpitEventRisk() {
  try {
    const rep = await apiFetch("/api/cockpit/event-risk");
    STATE.cockpitEventRisk = rep;
    if (STATE.fqErrors) delete STATE.fqErrors.macro_vix;
    renderCockpitEventRisk(rep);
    if (_cockpitConsensusSettled) renderCockpitConsensus();
  } catch (err) {
    if (STATE.fqErrors) STATE.fqErrors.macro_vix = err?.message || "Load failed";
    if (_cockpitConsensusSettled) renderCockpitConsensus();
  }
}

function renderCockpitEventRisk(rep) {
  if (!rep) return;
  const vt = rep.vix_term || {};
  const sm = rep.summary || {};
  if ($("ck-ev-vix-badge")) $("ck-ev-vix-badge").textContent = `VIX/VIX3M ${fmtNum(vt.term_ratio, 3)} (${vt.contango_pct >= 0 ? "Contango" : "Backwardation"})`;
  if ($("ck-ev-kpis")) {
    $("ck-ev-kpis").innerHTML = `
      <div class="kpi-card"><div class="kpi-label">VIX Spot / VIX3M</div><div class="kpi-value text-cyan">${fmtNum(vt.vix_spot, 1)} <span style="font-size:14px;color:var(--text-muted);">/ ${fmtNum(vt.vix3m, 1)}</span></div><div class="kpi-sub">${_escHtml(vt.regime_th || "")}</div></div>
      <div class="kpi-card"><div class="kpi-label">Vol Risk Premium (IV−RV)</div><div class="kpi-value ${vt.vol_risk_premium >= 0 ? "text-emerald" : "text-rose"}">${fmtSigned(vt.vol_risk_premium, 1)}</div><div class="kpi-sub">SPY RV20: ${fmtNum(vt.realized_spy_vol20, 1, "%")} • Hedge แนะนำ: ${fmtNum(vt.tail_hedge_budget_pct, 0, "%")}</div></div>
      <div class="kpi-card"><div class="kpi-label">หุ้นใกล้งบออก (≤ 14 วัน)</div><div class="kpi-value text-amber">${sm.earnings_within_14d || 0} <span style="font-size:14px;">/ ${sm.stocks_monitored || 0}</span></div><div class="kpi-sub">ถืออยู่ในพอร์ต: <strong class="${(sm.held_earnings_alerts || 0) > 0 ? "text-rose" : "text-emerald"}">${sm.held_earnings_alerts || 0} ตัว</strong></div></div>
      <div class="kpi-card"><div class="kpi-label">ข่าวเศรษฐกิจใหญ่ถัดไป</div><div class="kpi-value text-cyan" style="font-size:18px;">${_escHtml(sm.next_macro_event?.event || "-")}</div><div class="kpi-sub">${_escHtml(sm.next_macro_event?.date || "-")} (อีก ${sm.next_macro_event?.days_away ?? "-"} วัน)</div></div>
    `;
  }
  const ch = getOrCreateChart("chart-cockpit-vix");
  const vc = vt.chart || {};
  if (ch && (vc.dates || []).length) {
    ch.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11 } },
      legend: { data: ["VIX", "VIX3M"], textStyle: { color: "#cbd5e1", fontSize: 10.5 }, top: 0 },
      grid: { left: 40, right: 16, top: 28, bottom: 26 },
      xAxis: { type: "category", data: vc.dates, axisLabel: { color: "#94a3b8", fontSize: 10 } },
      yAxis: { type: "value", axisLabel: { color: "#94a3b8", fontSize: 10 }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [
        { name: "VIX", type: "line", showSymbol: false, lineStyle: { color: "#f97316", width: 2 }, data: vc.vix },
        { name: "VIX3M", type: "line", showSymbol: false, lineStyle: { color: "#38bdf8", width: 1.8, type: "dashed" }, data: vc.vix3m },
      ],
    }, true);
    requestAnimationFrame(() => ch.resize());
  }
  if ($("ck-ev-macro-table")) {
    $("ck-ev-macro-table").innerHTML = `
      <thead><tr><th>วันที่</th><th>เหตุการณ์</th><th>ระดับ</th><th class="num">อีก(วัน)</th><th>คำแนะนำ</th></tr></thead>
      <tbody>
        ${(rep.macro_events || []).map((m) => `
          <tr>
            <td class="num">${m.date}</td>
            <td><strong>${_escHtml(m.event)}</strong><div style="font-size:10px;color:var(--text-dim);">${_escHtml(m.affected_assets)}</div></td>
            <td><span class="event-${_escHtml(m.impact)}">${_escHtml(m.impact)}</span></td>
            <td class="num">${m.days_away}</td>
            <td style="font-size:10.5px;color:var(--text-muted);">${_escHtml(m.playbook_th)}</td>
          </tr>
        `).join("")}
      </tbody>
    `;
  }
  const hs = rep.halving_sim || {};
  if ($("ck-ev-halving-box") && hs.baseline) {
    $("ck-ev-halving-box").innerHTML = `🛡️ <strong>ผลจำลอง Pre-Earnings Size-Halving (${_escHtml(hs.strategy_label || "")}):</strong> ${_escHtml(hs.rule_th || "")} → ปกติ CAGR <strong>${fmtNum(hs.baseline.cagr_pct, 1, "%")}</strong> / MDD <strong class="text-rose">${fmtNum(hs.baseline.max_drawdown_pct, 1, "%")}</strong> / Worst Day <strong>${fmtNum(hs.baseline.worst_day_pct, 1, "%")}</strong> vs กันชนงบ CAGR <strong>${fmtNum(hs.guarded.cagr_pct, 1, "%")}</strong> / MDD <strong class="text-emerald">${fmtNum(hs.guarded.max_drawdown_pct, 1, "%")}</strong> / Worst Day <strong>${fmtNum(hs.guarded.worst_day_pct, 1, "%")}</strong>`;
  }
  renderCockpitEarningsTable();
}

function renderCockpitEarningsTable() {
  const tbl = $("ck-ev-earnings-table");
  const all = STATE.cockpitEventRisk?.earnings_radar || [];
  if (!tbl) return;
  const f = STATE.cockpitEvFilter || "all";
  const rows = all.filter((r) => f === "all" ? true : (f === "held" ? r.is_held : r.days_to_earnings <= 14));
  tbl.innerHTML = `
    <thead><tr><th>Ticker</th><th>ถือ?</th><th>งบล่าสุด</th><th class="num">คาดงบถัดไป</th><th class="num">อีก(วัน)</th><th>ความเสี่ยง</th><th>คำแนะนำ</th></tr></thead>
    <tbody>
      ${rows.map((r) => `
        <tr>
          <td><strong>${_escHtml(r.ticker)}</strong> <span style="font-size:10px;color:var(--text-dim);">${_escHtml(r.sector_id)}</span></td>
          <td>${r.is_held ? '<span class="ext-status-promoted">HOLDING</span>' : "-"}</td>
          <td class="num">${_escHtml(r.last_form)} ${r.last_filed}</td>
          <td class="num">${r.est_next_earnings}</td>
          <td class="num"><strong>${r.days_to_earnings}</strong></td>
          <td><span class="event-${_escHtml(r.risk_level)}">${_escHtml(r.risk_level)}</span></td>
          <td style="font-size:10.5px;color:var(--text-muted);">${_escHtml(r.advice_th)}</td>
        </tr>
      `).join("")}
    </tbody>
  `;
}

$("ck-ev-filters")?.addEventListener("click", (e) => {
  const btn = e.target.closest(".cockpit-filter-pill");
  if (!btn) return;
  STATE.cockpitEvFilter = btn.dataset.evf || "all";
  document.querySelectorAll("#ck-ev-filters .cockpit-filter-pill").forEach((b) => b.classList.toggle("active", b === btn));
  renderCockpitEarningsTable();
});

// --- System 3: Live Forward-Test / Shadow Paper-Trading ---
async function loadCockpitForwardTest() {
  try {
    const rep = await apiFetch("/api/cockpit/forward-test");
    STATE.cockpitForward = rep;
    if (!STATE.cockpitSelectedFwdId && (rep.strategies || []).length) {
      STATE.cockpitSelectedFwdId = rep.strategies[0].strategy_id;
    }
    renderCockpitForwardTest(rep);
  } catch (_) {}
}

function renderCockpitForwardTest(rep) {
  if (!rep || !$("ck-fw-table")) return;
  const sm = rep.summary || {};
  if ($("ck-fw-badge")) $("ck-fw-badge").textContent = `${sm.total_tracked || 0} กลยุทธ์ • เริ่ม ${rep.default_inception_date || "-"}`;
  if ($("ck-fw-kpis")) {
    $("ck-fw-kpis").innerHTML = `
      <div class="kpi-card"><div class="kpi-label">ติดตามกลยุทธ์ผ่านเกณฑ์</div><div class="kpi-value text-cyan">${sm.total_tracked || 0} <span style="font-size:14px;">ตัว</span></div><div class="kpi-sub">ผลตอบแทนสดเฉลี่ย: ${fmtSigned(sm.avg_live_return_pct, 2, "%")}</div></div>
      <div class="kpi-card"><div class="kpi-label">Outperforming / On-Track</div><div class="kpi-value text-emerald">${sm.outperforming || 0} <span style="font-size:14px;color:var(--cyan);">/ ${sm.on_track || 0}</span></div><div class="kpi-sub">ยังอยู่ในกรอบคาดหวัง Backtest</div></div>
      <div class="kpi-card"><div class="kpi-label">Watch Drift / Alert -2σ</div><div class="kpi-value text-amber">${sm.watch_drift || 0} <span style="font-size:14px;color:var(--rose);">/ ${sm.alert_2sigma || 0}</span></div><div class="kpi-sub">Drift Z-Score เฉลี่ย: ${fmtSigned(sm.avg_drift_z, 2)}</div></div>
      <div class="kpi-card"><div class="kpi-label">ข้อมูลถึงวันที่</div><div class="kpi-value text-cyan" style="font-size:20px;">${_escHtml(rep.as_of_date || "-")}</div><div class="kpi-sub">ล็อก Inception Date ถาวรใน SQLite</div></div>
    `;
  }
  const rows = rep.strategies || [];
  $("ck-fw-table").innerHTML = `
    <thead><tr><th>กลยุทธ์ (คลิกดูกรวย)</th><th class="num">วัน</th><th class="num">Live%</th><th class="num">Live/BT SR</th><th class="num">Drift Z</th><th>สถานะ</th></tr></thead>
    <tbody>
      ${rows.map((r) => `
        <tr style="cursor:pointer;${r.strategy_id === STATE.cockpitSelectedFwdId ? "background:rgba(56,189,248,0.12);" : ""}" data-fwid="${_escHtml(r.strategy_id)}">
          <td><strong>${_escHtml(r.name_en)}</strong><div style="font-size:10px;color:var(--text-dim);">Grade ${r.grade} • Inception ${r.inception_date}</div></td>
          <td class="num">${r.live_days}</td>
          <td class="num ${r.live_return_pct >= 0 ? "text-emerald" : "text-rose"}"><strong>${fmtSigned(r.live_return_pct, 2, "%")}</strong></td>
          <td class="num">${fmtNum(r.live_sharpe, 2)} / ${fmtNum(r.backtest_sharpe, 2)}</td>
          <td class="num">${fmtSigned(r.drift_z_score, 2)}</td>
          <td><span class="drift-${_escHtml(r.health_status)}">${_escHtml(r.health_status)}</span></td>
        </tr>
      `).join("")}
    </tbody>
  `;
  $("ck-fw-table").querySelectorAll("tr[data-fwid]").forEach((tr) => {
    tr.addEventListener("click", () => {
      STATE.cockpitSelectedFwdId = tr.dataset.fwid;
      renderCockpitForwardTest(STATE.cockpitForward);
    });
  });
  const sel = rows.find((r) => r.strategy_id === STATE.cockpitSelectedFwdId) || rows[0];
  if (sel) {
    if ($("ck-fw-chart-title")) $("ck-fw-chart-title").textContent = `📈 ${sel.name_en} — Live NAV vs Expected Cone (±1σ / -2σ)`;
    const cc = sel.cone_chart || {};
    const ch = getOrCreateChart("chart-cockpit-cone");
    if (ch && (cc.dates || []).length) {
      ch.setOption({
        backgroundColor: "transparent",
        tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11 } },
        legend: { data: ["Live NAV", "Expected", "+1σ", "-1σ", "-2σ Alert"], textStyle: { color: "#cbd5e1", fontSize: 10 }, top: 0 },
        grid: { left: 46, right: 16, top: 28, bottom: 26 },
        xAxis: { type: "category", data: cc.dates, axisLabel: { color: "#94a3b8", fontSize: 10 } },
        yAxis: { type: "value", scale: true, axisLabel: { color: "#94a3b8", fontSize: 10 }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
        series: [
          { name: "Live NAV", type: "line", showSymbol: false, lineStyle: { color: "#10b981", width: 2.5 }, data: cc.actual_nav },
          { name: "Expected", type: "line", showSymbol: false, lineStyle: { color: "#38bdf8", width: 1.6, type: "dashed" }, data: cc.expected_nav },
          { name: "+1σ", type: "line", showSymbol: false, lineStyle: { color: "#94a3b8", width: 1, type: "dotted" }, data: cc.upper_1s },
          { name: "-1σ", type: "line", showSymbol: false, lineStyle: { color: "#fbbf24", width: 1, type: "dotted" }, data: cc.lower_1s },
          { name: "-2σ Alert", type: "line", showSymbol: false, lineStyle: { color: "#fb7185", width: 1.4, type: "dashed" }, data: cc.lower_2s },
        ],
      }, true);
      requestAnimationFrame(() => ch.resize());
    }
  }
}

// --- System 4: Crisis Replay & Custom Macro Shock ---
async function loadCockpitCrisisReplay() {
  try {
    const rep = await apiFetch("/api/cockpit/crisis-replay");
    STATE.cockpitCrisis = rep;
    if ((rep.episodes || []).length && !rep.episodes.some((e) => e.id === STATE.cockpitCrisisId)) {
      STATE.cockpitCrisisId = rep.episodes[0].id;
    }
    const gfc = rep.gfc_2008_context_mdd_pct || {};
    if ($("ck-cr-gfc-badge") && gfc.SPY !== undefined) {
      $("ck-cr-gfc-badge").textContent = `2008 GFC อ้างอิง: SPY ${gfc.SPY}% • GLD ${gfc.GLD ?? "-"}%`;
    }
    renderCockpitCrisisEpisode();
    if (rep.default_shock) renderCockpitShock(rep.default_shock);
  } catch (_) {}
}

function renderCockpitCrisisEpisode() {
  const rep = STATE.cockpitCrisis;
  if (!rep || !$("ck-cr-pills")) return;
  const eps = rep.episodes || [];
  $("ck-cr-pills").innerHTML = eps.map((e) => `<button type="button" class="cockpit-filter-pill ${e.id === STATE.cockpitCrisisId ? "active" : ""}" data-crid="${_escHtml(e.id)}">${_escHtml(e.name_en)}</button>`).join("");
  $("ck-cr-pills").querySelectorAll("[data-crid]").forEach((b) => {
    b.addEventListener("click", () => {
      STATE.cockpitCrisisId = b.dataset.crid;
      renderCockpitCrisisEpisode();
    });
  });
  const ep = eps.find((e) => e.id === STATE.cockpitCrisisId) || eps[0];
  if (!ep) return;
  if ($("ck-cr-desc")) $("ck-cr-desc").textContent = `${ep.name_th} (${ep.start} → ${ep.end}): ${ep.desc_th}`;
  const ch = getOrCreateChart("chart-cockpit-crisis");
  if (ch && (ep.dates || []).length) {
    ch.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11 } },
      legend: { data: (ep.curves || []).map((c) => c.name), textStyle: { color: "#cbd5e1", fontSize: 9.5 }, top: 0 },
      grid: { left: 46, right: 14, top: 44, bottom: 26 },
      xAxis: { type: "category", data: ep.dates, axisLabel: { color: "#94a3b8", fontSize: 10 } },
      yAxis: { type: "value", scale: true, axisLabel: { color: "#94a3b8", fontSize: 10 }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: (ep.curves || []).map((c) => ({ name: c.name, type: "line", showSymbol: false, lineStyle: { color: c.color, width: c.name.includes("SPY") ? 1.5 : 2, type: c.name.includes("SPY") ? "dashed" : "solid" }, data: c.data })),
    }, true);
    requestAnimationFrame(() => ch.resize());
  }
  if ($("ck-cr-table")) {
    $("ck-cr-table").innerHTML = `
      <thead><tr><th>พอร์ต</th><th class="num">Return%</th><th class="num">MaxDD%</th><th class="num">vs SPY</th><th class="num">ฟื้นตัว(วัน)</th></tr></thead>
      <tbody>
        ${(ep.rows || []).map((r) => `
          <tr>
            <td><span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:${r.color};margin-right:6px;"></span><strong>${_escHtml(r.label)}</strong></td>
            <td class="num ${r.return_pct >= 0 ? "text-emerald" : "text-rose"}">${fmtSigned(r.return_pct, 1, "%")}</td>
            <td class="num text-rose">${fmtNum(r.max_dd_pct, 1, "%")}</td>
            <td class="num ${r.dd_saved_vs_spy_pct >= 0 ? "text-emerald" : "text-rose"}">${fmtSigned(r.dd_saved_vs_spy_pct, 1, "%")}</td>
            <td class="num">${r.recovery_days !== null && r.recovery_days !== undefined ? r.recovery_days : "ยังไม่ฟื้น"}</td>
          </tr>
        `).join("")}
      </tbody>
    `;
  }
}

["sk-eq", "sk-dy", "sk-gold", "sk-btc", "sk-fx"].forEach((id) => {
  $(id)?.addEventListener("input", () => {
    const v = Number($(id).value);
    const lbl = { "sk-eq": `${v >= 0 ? "+" : ""}${v}%`, "sk-dy": `${v >= 0 ? "+" : ""}${v} bps`, "sk-gold": `${v >= 0 ? "+" : ""}${v}%`, "sk-btc": `${v >= 0 ? "+" : ""}${v}%`, "sk-fx": `${v >= 0 ? "+" : ""}${v}%` }[id];
    const el = $("lbl-" + id);
    if (el) el.textContent = lbl;
  });
});

function renderCockpitShock(res) {
  if (!res || !$("ck-sk-kpis")) return;
  $("ck-sk-kpis").innerHTML = `
    <div class="kpi-card"><div class="kpi-label">ผลกระทบเป็น USD</div><div class="kpi-value ${res.usd_impact_pct >= 0 ? "text-emerald" : "text-rose"}">${fmtSigned(res.usd_impact_pct, 2, "%")}</div><div class="kpi-sub">${res.pnl_usd >= 0 ? "+" : "-"}$${Math.abs(Math.round(res.pnl_usd || 0)).toLocaleString()}</div></div>
    <div class="kpi-card"><div class="kpi-label">ผลกระทบสุทธิเป็น THB</div><div class="kpi-value ${res.thb_impact_pct >= 0 ? "text-emerald" : "text-rose"}">${fmtSigned(res.thb_impact_pct, 2, "%")}</div><div class="kpi-sub">${res.pnl_thb >= 0 ? "+" : "-"}฿${Math.abs(Math.round(res.pnl_thb || 0)).toLocaleString()}</div></div>
    <div class="kpi-card"><div class="kpi-label">กันชนจากอัตราแลกเปลี่ยน (FX)</div><div class="kpi-value ${res.fx_offset_pct >= 0 ? "text-cyan" : "text-amber"}">${fmtSigned(res.fx_offset_pct, 2, "%")}</div><div class="kpi-sub">พอร์ตหลัง Shock: ฿${Math.round(res.post_value_thb || 0).toLocaleString()}</div></div>
  `;
  if ($("ck-sk-hedge")) $("ck-sk-hedge").textContent = `🛡️ คำแนะนำ Hedge: ${res.hedge_prescription_th || ""}`;
}

$("btn-ck-run-shock")?.addEventListener("click", async () => {
  try {
    const res = await apiFetch("/api/cockpit/macro-shock", {
      method: "POST",
      body: JSON.stringify({
        strategy_key: $("sk-strategy")?.value || "velocity_surge_1x",
        capital_thb: Number($("sk-capital")?.value || 500000),
        shocks: {
          us_equity_pct: Number($("sk-eq")?.value || -25),
          bond_yield_bps: Number($("sk-dy")?.value || 100),
          gold_pct: Number($("sk-gold")?.value || 12),
          btc_pct: Number($("sk-btc")?.value || -40),
          usdthb_pct: Number($("sk-fx")?.value || 6),
        },
      }),
    });
    renderCockpitShock(res);
  } catch (err) {
    showToast(`จำลอง Shock ไม่สำเร็จ: ${err.message}`);
  }
});

// --- System 5: Safe Rule-to-Backtest DSL Builder ---
async function loadCockpitDslPresets() {
  try {
    const rep = await apiFetch("/api/dsl-builder/presets");
    STATE.cockpitDslPresets = rep.presets || [];
    if ($("ck-dsl-presets")) {
      $("ck-dsl-presets").innerHTML = (rep.presets || []).map((p, idx) => `<button type="button" class="cockpit-filter-pill ${idx === 0 ? "active" : ""}" data-dslidx="${idx}">${_escHtml(p.label_th)}</button>`).join("");
      $("ck-dsl-presets").querySelectorAll("[data-dslidx]").forEach((b) => {
        b.addEventListener("click", () => {
          const item = (STATE.cockpitDslPresets || [])[Number(b.dataset.dslidx)];
          if (!item) return;
          document.querySelectorAll("#ck-dsl-presets .cockpit-filter-pill").forEach((x) => x.classList.toggle("active", x === b));
          if ($("dsl-prompt")) $("dsl-prompt").value = item.prompt || "";
          if ($("dsl-json-box")) $("dsl-json-box").value = JSON.stringify(item.result?.dsl_spec || {}, null, 2);
          if ($("dsl-py-preview")) $("dsl-py-preview").textContent = item.result?.python_preview || "";
          if (item.result) renderDslResult(item.result);
        });
      });
    }
    const first = (rep.presets || [])[0];
    if (first && first.result) {
      if ($("dsl-prompt")) $("dsl-prompt").value = first.prompt || "";
      if ($("dsl-json-box")) $("dsl-json-box").value = JSON.stringify(first.result.dsl_spec || {}, null, 2);
      if ($("dsl-py-preview")) $("dsl-py-preview").textContent = first.result.python_preview || "";
      renderDslResult(first.result);
    }
  } catch (_) {}
}

function renderDslResult(res) {
  if (!res || !$("dsl-result-kpis")) return;
  const f = res.full || {};
  const o = res.out_of_sample || {};
  const ev = res.evaluation || {};
  $("dsl-result-kpis").innerHTML = `
    <div class="kpi-card"><div class="kpi-label">ผลตรวจเกณฑ์ 5 ข้อ</div><div class="kpi-value ${ev.passed ? "text-emerald" : "text-amber"}">${ev.passed ? "✓ PASS" : "✕ FAIL"} (${ev.score ?? 0}/5)</div><div class="kpi-sub">เกรด ${ev.grade || "-"} • ${res.cloud_snapshot ? "Snapshot Preset" : "Live Python Backtest"}</div></div>
    <div class="kpi-card"><div class="kpi-label">CAGR / OOS (2020+)</div><div class="kpi-value text-emerald">${fmtNum(f.cagr_pct, 2, "%")}</div><div class="kpi-sub">OOS CAGR: ${fmtNum(o.cagr_pct, 2, "%")}</div></div>
    <div class="kpi-card"><div class="kpi-label">Sharpe / Max Drawdown</div><div class="kpi-value text-cyan">${fmtNum(f.sharpe, 2)} <span style="font-size:14px;color:var(--rose);">/ ${fmtNum(f.max_drawdown_pct, 1, "%")}</span></div><div class="kpi-sub">OOS Sharpe: ${fmtNum(o.sharpe, 2)} • Calmar: ${fmtNum(f.calmar, 2)}</div></div>
    <div class="kpi-card"><div class="kpi-label">Zero Look-Ahead Check</div><div class="kpi-value ${res.zero_lookahead_pass ? "text-emerald" : "text-rose"}">${res.zero_lookahead_pass ? "0.0 PASS" : "LEAK"}</div><div class="kpi-sub">Cutoff 2022-06-30 • T+1 • 10 bps/side</div></div>
  `;
  const ec = res.equity_chart || {};
  const ch = getOrCreateChart("chart-cockpit-dsl");
  if (ch && (ec.dates || []).length) {
    ch.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11 } },
      legend: { data: ["DSL Strategy", "SPY Benchmark"], textStyle: { color: "#cbd5e1", fontSize: 10.5 }, top: 0 },
      grid: { left: 48, right: 16, top: 28, bottom: 26 },
      xAxis: { type: "category", data: ec.dates, axisLabel: { color: "#94a3b8", fontSize: 10 } },
      yAxis: { type: "value", scale: true, axisLabel: { color: "#94a3b8", fontSize: 10 }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [
        { name: "DSL Strategy", type: "line", showSymbol: false, lineStyle: { color: "#10b981", width: 2.2 }, data: ec.strategy },
        { name: "SPY Benchmark", type: "line", showSymbol: false, lineStyle: { color: "#94a3b8", width: 1.5, type: "dashed" }, data: ec.benchmark },
      ],
    }, true);
    requestAnimationFrame(() => ch.resize());
  }
}

$("btn-dsl-parse")?.addEventListener("click", async () => {
  try {
    const out = await apiFetch("/api/dsl-builder/parse", {
      method: "POST",
      body: JSON.stringify({ prompt: $("dsl-prompt")?.value || "", youtube_url: $("dsl-yt-url")?.value || "" }),
    });
    if ($("dsl-json-box")) $("dsl-json-box").value = JSON.stringify(out.dsl_spec || {}, null, 2);
    if ($("dsl-py-preview")) $("dsl-py-preview").textContent = out.python_preview || "";
    if ($("dsl-status-msg")) $("dsl-status-msg").textContent = `✓ แปลงสำเร็จ: ${out.rules_summary_th || ""}${(out.warnings || []).length ? " • หมายเหตุ: " + out.warnings.join(" / ") : ""}`;
  } catch (err) {
    showToast(`แปลง DSL ไม่สำเร็จ: ${err.message}`);
  }
});

$("btn-dsl-test")?.addEventListener("click", async () => {
  try {
    const spec = JSON.parse($("dsl-json-box")?.value || "{}");
    const res = await apiFetch("/api/dsl-builder/test", { method: "POST", body: JSON.stringify({ dsl_spec: spec }) });
    renderDslResult(res);
    if ($("dsl-status-msg")) {
      $("dsl-status-msg").textContent = res.cloud_snapshot
        ? `ℹ️ แสดงผลพรีเซ็ตใกล้เคียง (${res.matched_preset_label || ""}) — รันกติกาใหม่เต็มรูปแบบได้ที่ Local Server`
        : `✓ Backtest เสร็จ: CAGR ${fmtNum(res.full?.cagr_pct, 2, "%")} • Sharpe ${fmtNum(res.full?.sharpe, 2)} • Leak ${res.lookahead_leak}`;
    }
  } catch (err) {
    showToast(`รันทดสอบไม่สำเร็จ: ${err.message}`);
  }
});

$("btn-dsl-promote")?.addEventListener("click", async () => {
  try {
    const spec = JSON.parse($("dsl-json-box")?.value || "{}");
    const res = await apiFetch("/api/dsl-builder/promote", {
      method: "POST",
      body: JSON.stringify({ dsl_spec: spec, youtube_url: $("dsl-yt-url")?.value || "" }),
    });
    if (res.cloud_readonly) {
      showToast(res.message_th || "การบันทึกเข้าคลังถาวรต้องรันบนเครื่อง Local");
      return;
    }
    if (res.overview) {
      STATE.overview = res.overview;
      renderOverview();
    }
    showToast(`🏆 บรรจุกลยุทธ์ ${res.strategy_id} เข้าคลังเรียบร้อยแล้ว!`);
  } catch (err) {
    showToast(`บรรจุไม่สำเร็จ: ${err.message}`);
  }
});

// --- System 6: Thai Investor Tax, WHT, UCITS & USD/THB Reality ---
async function loadCockpitThaiReality() {
  try {
    const rep = await apiFetch("/api/cockpit/thai-reality");
    STATE.cockpitThai = rep;
    const fx = rep.fx_stats || {};
    if ($("ck-th-fx-badge")) {
      $("ck-th-fx-badge").textContent = `USD/THB ${fmtNum(fx.current_fx, 2)} • Drift ${fmtSigned(fx.fx_cagr_pct, 2, "%/yr")} • Vol ${fmtNum(fx.fx_vol_pct, 1, "%")}`;
    }
    if ($("th-strategy") && (rep.strategies || []).length) {
      $("th-strategy").innerHTML = rep.strategies.map((s) => `<option value="${_escHtml(s.id)}">${_escHtml(s.label_th)} (USD ${fmtNum(s.cagr_pct, 1, "%")})</option>`).join("");
      $("th-strategy").value = rep.default_strategy_id || rep.strategies[0].id;
    }
    if ($("ck-th-hist-table")) {
      $("ck-th-hist-table").innerHTML = `
        <thead><tr><th>กลยุทธ์</th><th class="num">CAGR (USD)</th><th class="num">CAGR (THB)</th><th class="num">FX Tailwind</th><th class="num">MDD (USD)</th><th class="num">MDD (THB)</th><th class="num">Div Yield</th></tr></thead>
        <tbody>
          ${(rep.strategies || []).map((s) => `
            <tr>
              <td><strong>${_escHtml(s.label_th)}</strong></td>
              <td class="num text-cyan">${fmtNum(s.cagr_pct, 2, "%")}</td>
              <td class="num text-emerald"><strong>${fmtNum(s.cagr_thb_pct, 2, "%")}</strong></td>
              <td class="num ${s.fx_tailwind_pct >= 0 ? "text-emerald" : "text-rose"}">${fmtSigned(s.fx_tailwind_pct, 2, "%")}</td>
              <td class="num text-rose">${fmtNum(s.max_dd_usd_pct, 1, "%")}</td>
              <td class="num text-rose">${fmtNum(s.max_dd_thb_pct, 1, "%")}</td>
              <td class="num">${fmtNum(s.div_yield_pct, 1, "%")}</td>
            </tr>
          `).join("")}
        </tbody>
      `;
    }
    if (rep.default_simulation) renderThaiSim(rep.default_simulation);
  } catch (_) {}
}

function renderThaiSim(sim) {
  if (!sim || !$("ck-th-kpis")) return;
  const sm = sim.summary || {};
  $("ck-th-kpis").innerHTML = `
    <div class="kpi-card"><div class="kpi-label">เงินสุทธิปลายทาง (THB)</div><div class="kpi-value text-emerald">฿${Math.round(sm.final_net_thb || 0).toLocaleString()}</div><div class="kpi-sub">เงินต้นสะสม ฿${Math.round(sm.total_contributed_thb || 0).toLocaleString()} (~$${Math.round(sm.final_usd_equiv || 0).toLocaleString()})</div></div>
    <div class="kpi-card"><div class="kpi-label">ต้นทุน WHT + FX Spread</div><div class="kpi-value text-rose">-฿${Math.round((sm.wht_drag_thb || 0) + (sm.fx_spread_cost_thb || 0)).toLocaleString()}</div><div class="kpi-sub">WHT: ฿${Math.round(sm.wht_drag_thb || 0).toLocaleString()} • Spread: ฿${Math.round(sm.fx_spread_cost_thb || 0).toLocaleString()}</div></div>
    <div class="kpi-card"><div class="kpi-label">ภาษีนำกลับ &amp; ผลค่าเงิน FX</div><div class="kpi-value text-amber">฿${Math.round(sm.remittance_tax_thb || 0).toLocaleString()}</div><div class="kpi-sub">ผลจาก FX Drift: ${sm.fx_effect_thb >= 0 ? "+" : "-"}฿${Math.abs(Math.round(sm.fx_effect_thb || 0)).toLocaleString()}</div></div>
    <div class="kpi-card"><div class="kpi-label">ส่วนต่าง Irish UCITS vs US ETF</div><div class="kpi-value ${sm.ucits_advantage_thb >= 0 ? "text-cyan" : "text-amber"}">${sm.ucits_advantage_thb >= 0 ? "+" : "-"}฿${Math.abs(Math.round(sm.ucits_advantage_thb || 0)).toLocaleString()}</div><div class="kpi-sub">UCITS ฿${Math.round(sm.ucits_final_thb || 0).toLocaleString()} • Hedged ฿${Math.round(sm.hedged_final_thb || 0).toLocaleString()}</div></div>
  `;
  const ys = sim.yearly_series || {};
  const ch = getOrCreateChart("chart-cockpit-thai");
  if (ch && (ys.years || []).length) {
    ch.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11 } },
      legend: { data: ["Gross Ref (THB)", "US ETF Net (Unhedged)", "Irish UCITS Net", "FX Hedged Net"], textStyle: { color: "#cbd5e1", fontSize: 10 }, top: 0 },
      grid: { left: 68, right: 16, top: 28, bottom: 26 },
      xAxis: { type: "category", data: ys.years, axisLabel: { color: "#94a3b8", fontSize: 10 } },
      yAxis: { type: "value", axisLabel: { color: "#94a3b8", fontSize: 10, formatter: (v) => v >= 1e6 ? `฿${(v / 1e6).toFixed(1)}M` : `฿${(v / 1e3).toFixed(0)}k` }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [
        { name: "Gross Ref (THB)", type: "line", showSymbol: false, lineStyle: { color: "#94a3b8", width: 1.4, type: "dashed" }, data: ys.gross_usd_in_thb },
        { name: "US ETF Net (Unhedged)", type: "line", showSymbol: false, lineStyle: { color: "#38bdf8", width: 2 }, data: ys.unhedged_thb_net },
        { name: "Irish UCITS Net", type: "line", showSymbol: false, lineStyle: { color: "#10b981", width: 2.3 }, data: ys.ucits_ireland_net },
        { name: "FX Hedged Net", type: "line", showSymbol: false, lineStyle: { color: "#f97316", width: 1.7 }, data: ys.hedged_thb_net },
      ],
    }, true);
    requestAnimationFrame(() => ch.resize());
  }
  if ($("ck-th-estate-warn")) $("ck-th-estate-warn").textContent = `⚠️ ${sim.estate_tax_warning_th || ""}`;
}

$("btn-ck-run-thai")?.addEventListener("click", async () => {
  try {
    const sim = await apiFetch("/api/cockpit/thai-reality/simulate", {
      method: "POST",
      body: JSON.stringify({
        strategy_id: $("th-strategy")?.value || "apex_kelly_etf_1x",
        initial_thb: Number($("th-init")?.value || 300000),
        monthly_dca_thb: Number($("th-dca")?.value || 15000),
        horizon_years: Number($("th-years")?.value || 10),
        wrapper: $("th-wrapper")?.value || "US_ETF_WHT15",
        fx_mode: $("th-fx-mode")?.value || "UNHEDGED_THB",
        broker_fx_spread_pct: Number($("th-spread")?.value || 0.25),
        remittance_tax_mode: $("th-tax-mode")?.value || "DEFER_OVERSEAS",
        pit_bracket_pct: Number($("th-pit")?.value || 15),
      }),
    });
    renderThaiSim(sim);
    showToast(`จำลองพอร์ตเงินบาท ${sim.params?.horizon_years || 10} ปีเรียบร้อย!`);
  } catch (err) {
    showToast(`จำลองไม่สำเร็จ: ${err.message}`);
  }
});

// --- System 7: QuantFinanceToGo Lab (@quantfinancetogo Parts 62-92) ---
async function loadCockpitQFLab() {
  try {
    const rep = await apiFetch("/api/cockpit/qf-lab");
    STATE.cockpitQFLab = rep;
    renderCockpitQFLab(rep);
  } catch (_) {}
}

function renderCockpitQFLab(rep) {
  if (!rep) return;
  const sb = rep.stock_bond_corr || {};
  if ($("ck-qf-corr-badge")) $("ck-qf-corr-badge").textContent = `Corr(SPY,TLT) 126d: ${fmtSigned(sb.corr_126d, 3)}`;
  if ($("ck-qf-corr-note")) {
    $("ck-qf-corr-note").innerHTML = `<strong>${_escHtml(sb.regime_th || "")}</strong> • 63d: ${fmtSigned(sb.corr_63d, 3)} | 252d: ${fmtSigned(sb.corr_252d, 3)} — ${_escHtml(sb.hedge_playbook_th || "")}`;
  }
  const sbc = sb.chart || {};
  const chCorr = getOrCreateChart("chart-cockpit-sbcorr");
  if (chCorr && (sbc.dates || []).length) {
    chCorr.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11 } },
      grid: { left: 42, right: 14, top: 20, bottom: 26 },
      xAxis: { type: "category", data: sbc.dates, axisLabel: { color: "#94a3b8", fontSize: 10 } },
      yAxis: { type: "value", min: -0.9, max: 0.9, axisLabel: { color: "#94a3b8", fontSize: 10 }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [{ name: "Corr 126d", type: "line", showSymbol: false, lineStyle: { color: "#a855f7", width: 2 }, markLine: { silent: true, lineStyle: { color: "#f97316", type: "dashed" }, data: [{ yAxis: 0.15 }, { yAxis: 0 }] }, data: sbc.corr_126d }],
    }, true);
    requestAnimationFrame(() => chCorr.resize());
  }

  // Hurst Exponent Radar
  if ($("ck-qf-hurst-table")) {
    const hBadge = (r) => r === "TREND" ? '<span class="ext-status-promoted">TREND</span>' : (r === "MEAN_REV" ? '<span class="ext-status-watch">MEAN_REV</span>' : '<span class="badge badge-branch">RANDOM</span>');
    $("ck-qf-hurst-table").innerHTML = `
      <thead><tr><th>Asset</th><th class="num">H (252d)</th><th class="num">H (126d)</th><th>สภาวะ</th><th>กลยุทธ์ที่เหมาะ</th></tr></thead>
      <tbody>
        ${(rep.hurst_radar || []).map((r) => `
          <tr>
            <td><strong>${_escHtml(r.ticker)}</strong></td>
            <td class="num"><strong>${fmtNum(r.hurst_252d, 3)}</strong></td>
            <td class="num">${fmtNum(r.hurst_126d, 3)}</td>
            <td>${hBadge(r.regime)}</td>
            <td style="font-size:10.5px;color:var(--text-muted);">${_escHtml(r.strategy_fit_th)}</td>
          </tr>
        `).join("")}
      </tbody>
    `;
  }

  // Selectors for Beta Hedger & Itô Leverage
  const profs = rep.ito_profiles || [];
  ["qf-beta-strategy", "qf-ito-strategy"].forEach((sid) => {
    const el = $(sid);
    if (el && profs.length) {
      el.innerHTML = profs.map((p) => `<option value="${_escHtml(p.id)}">${_escHtml(p.label_th)} (${sid.includes("beta") ? "β=" + p.beta : "L*=" + p.optimal_leverage + "x"})</option>`).join("");
    }
  });
  if (rep.default_beta_hedge) renderBetaHedge(rep.default_beta_hedge);
  if (rep.default_ito_curve) renderItoCurve(rep.default_ito_curve);

  // Merton Jump-Diffusion Table
  if ($("ck-qf-merton-table")) {
    $("ck-qf-merton-table").innerHTML = `
      <thead><tr><th>พอร์ต/สินทรัพย์</th><th class="num">λ/ปี</th><th class="num">Jump μ/σ</th><th class="num">Kurt</th><th class="num">GBM VaR99</th><th class="num">Merton VaR99</th><th class="num">P(DD≤-25%)</th></tr></thead>
      <tbody>
        ${(rep.merton_jumps || []).map((j) => `
          <tr>
            <td><strong>${_escHtml(j.label)}</strong></td>
            <td class="num">${fmtNum(j.lambda_yr, 1)}</td>
            <td class="num">${fmtSigned(j.jump_mean_pct, 1, "%")} / ${fmtNum(j.jump_std_pct, 1, "%")}</td>
            <td class="num">${fmtNum(j.kurtosis, 1)}</td>
            <td class="num text-cyan">${fmtNum(j.gbm_var99_pct, 1, "%")}</td>
            <td class="num text-rose"><strong>${fmtNum(j.merton_var99_pct, 1, "%")}</strong></td>
            <td class="num text-amber">${fmtNum(j.merton_prob_dd25_pct, 1, "%")}</td>
          </tr>
        `).join("")}
      </tbody>
    `;
  }

  // Fixed Income, Credit PD & Convexity
  const fi = rep.fixed_income_credit || {};
  if ($("ck-qf-fi-kpis")) {
    $("ck-qf-fi-kpis").innerHTML = `
      <div class="kpi-card" style="padding:8px 10px;"><div class="kpi-label">Yield 10Y / 10Y-2Y</div><div class="kpi-value text-cyan" style="font-size:16px;">${fmtNum(fi.yield_10y_pct, 2, "%")} / ${fmtSigned(fi.spread_10y2y_pct, 2, "%")}</div><div class="kpi-sub">${_escHtml(fi.curve_status_th || "")}</div></div>
      <div class="kpi-card" style="padding:8px 10px;"><div class="kpi-label">Fisher Real / Implied PD</div><div class="kpi-value text-emerald" style="font-size:16px;">${fmtNum(fi.fisher_real_rate_pct, 2, "%")} / ${fmtNum(fi.implied_default_pd_pct, 2, "%")}</div><div class="kpi-sub">CPI ~${fmtNum(fi.assumed_cpi_pct, 1, "%")} • BAA ${fmtNum(fi.baa_spread_pct, 2, "%")}</div></div>
    `;
  }
  if ($("ck-qf-cvx-table")) {
    $("ck-qf-cvx-table").innerHTML = `
      <thead><tr><th>Bond</th><th class="num">ModDur</th><th class="num">Convex</th><th class="num">+100bp Lin</th><th class="num">+100bp Cvx</th><th class="num">-100bp Cvx</th></tr></thead>
      <tbody>
        ${(fi.convexity_table || []).map((c) => `
          <tr>
            <td><strong>${_escHtml(c.ticker)}</strong></td>
            <td class="num">${fmtNum(c.mod_dur, 1)}</td>
            <td class="num">${fmtNum(c.convexity, 1)}</td>
            <td class="num text-rose">${fmtSigned(c.shock_plus100_linear_pct, 2, "%")}</td>
            <td class="num text-amber">${fmtSigned(c.shock_plus100_convex_pct, 2, "%")}</td>
            <td class="num text-emerald">${fmtSigned(c.shock_minus100_convex_pct, 2, "%")}</td>
          </tr>
        `).join("")}
      </tbody>
    `;
  }

  // Santa Claus Rally Audit (Part 92)
  const sa = rep.santa_audit || {};
  if ($("ck-qf-santa-box") && sa.spy_full) {
    $("ck-qf-santa-box").innerHTML = `🎅 <strong>Part 92 Santa Claus Rally Audit:</strong> ${_escHtml(sa.rule_th || "")}<br/>• <strong>SPY (2008–2026):</strong> ${fmtSigned(sa.spy_full.santa_avg_bps, 1, " bps/d")} vs อื่นๆ ${fmtSigned(sa.spy_full.other_avg_bps, 1, " bps/d")} (t=${sa.spy_full.t_stat}, p=${sa.spy_full.p_value} — ${sa.spy_full.significant_95 ? '<span class="text-emerald">มีนัยสำคัญ</span>' : '<span class="text-amber">ไม่ผ่าน 95% (ระวัง Data Snooping)</span>'})<br/>• <strong>SPY OOS (2020–2026):</strong> ${fmtSigned(sa.spy_oos.santa_avg_bps, 1, " bps/d")} (t=${sa.spy_oos.t_stat}, p=${sa.spy_oos.p_value}) | <strong>QQQ (Full):</strong> ${fmtSigned(sa.qqq_full.santa_avg_bps, 1, " bps/d")} (t=${sa.qqq_full.t_stat}, p=${sa.qqq_full.p_value})`;
  }
}

function renderBetaHedge(res) {
  if (!res || !$("ck-qf-beta-kpis")) return;
  $("ck-qf-beta-kpis").innerHTML = `
    <div class="kpi-card" style="padding:8px 10px;"><div class="kpi-label">Beta เดิม → เป้าหมาย</div><div class="kpi-value text-cyan" style="font-size:16px;">${fmtNum(res.portfolio_beta, 2)} → ${fmtNum(res.target_beta, 2)}</div><div class="kpi-sub">Hedge: $${Math.round(res.hedge_notional_usd || 0).toLocaleString()}</div></div>
    <div class="kpi-card" style="padding:8px 10px;"><div class="kpi-label">Short SPY / Exness US500</div><div class="kpi-value text-amber" style="font-size:16px;">${fmtNum(res.short_spy_shares, 2)} sh / ${fmtNum(res.short_us500_lots, 2)} lot</div><div class="kpi-sub">ประหยัดขาดทุน (-20%): ฿${Math.round(res.crash_loss_saved_thb || 0).toLocaleString()}</div></div>
  `;
  if ($("ck-qf-beta-note")) $("ck-qf-beta-note").textContent = res.summary_th || "";
}

function renderItoCurve(res) {
  if (!res) return;
  if ($("ck-qf-ito-note")) $("ck-qf-ito-note").textContent = res.explanation_th || "";
  const cv = res.curve || {};
  const ch = getOrCreateChart("chart-cockpit-ito");
  if (ch && (cv.leverages || []).length) {
    ch.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11 } },
      legend: { data: ["Net Compound g(L)", "Gross Linear Drift", "Vol Drag (-½L²σ²)"], textStyle: { color: "#cbd5e1", fontSize: 9.5 }, top: 0 },
      grid: { left: 46, right: 14, top: 30, bottom: 26 },
      xAxis: { type: "category", data: (cv.leverages || []).map((v) => `${v}x`), axisLabel: { color: "#94a3b8", fontSize: 10 } },
      yAxis: { type: "value", axisLabel: { color: "#94a3b8", fontSize: 10, formatter: (v) => `${v}%` }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [
        { name: "Net Compound g(L)", type: "line", smooth: true, showSymbol: false, lineStyle: { color: "#10b981", width: 2.4 }, data: cv.net_compound_pct },
        { name: "Gross Linear Drift", type: "line", showSymbol: false, lineStyle: { color: "#38bdf8", width: 1.5, type: "dashed" }, data: cv.gross_drift_pct },
        { name: "Vol Drag (-½L²σ²)", type: "line", smooth: true, showSymbol: false, lineStyle: { color: "#fb7185", width: 1.8 }, data: cv.vol_drag_pct },
      ],
    }, true);
    requestAnimationFrame(() => ch.resize());
  }
}

$("qf-target-beta")?.addEventListener("input", () => {
  if ($("lbl-qf-tgt-beta")) $("lbl-qf-tgt-beta").textContent = Number($("qf-target-beta").value).toFixed(2);
});

$("btn-qf-beta-calc")?.addEventListener("click", async () => {
  try {
    const res = await apiFetch("/api/cockpit/beta-hedge", {
      method: "POST",
      body: JSON.stringify({
        strategy_id: $("qf-beta-strategy")?.value || "qf_ito_vol_drag_optimal",
        portfolio_value_usd: Number($("qf-beta-usd")?.value || 10000),
        target_beta: Number($("qf-target-beta")?.value || 0.0),
      }),
    });
    renderBetaHedge(res);
  } catch (err) {
    showToast(`คำนวณ Beta Hedge ไม่สำเร็จ: ${err.message}`);
  }
});

$("qf-ito-strategy")?.addEventListener("change", async () => {
  try {
    const res = await apiFetch("/api/cockpit/ito-curve", {
      method: "POST",
      body: JSON.stringify({ strategy_id: $("qf-ito-strategy").value }),
    });
    renderItoCurve(res);
  } catch (err) {
    showToast(`คำนวณ Itô Curve ไม่สำเร็จ: ${err.message}`);
  }
});

// --- System 8: Textbook & Global Quant Models Lab ---
async function loadCockpitTextbookLab() {
  try {
    const rep = await apiFetch("/api/cockpit/textbook-lab");
    STATE.cockpitTextbookLab = rep;
    renderCockpitTextbookLab(rep);
  } catch (_) {}
}

function renderCockpitTextbookLab(rep) {
  if (!rep) return;
  // 1. Marchenko-Pastur RMT Denoising
  const mp = rep.marchenko_pastur || {};
  if ($("ck-tb-rmt-badge") && mp.n_assets) {
    $("ck-tb-rmt-badge").textContent = `RMT Signal: ${mp.n_signal}/${mp.n_assets} (Gain ${mp.stability_gain_x}×)`;
  }
  if ($("ck-tb-rmt-kpis") && mp.n_assets) {
    $("ck-tb-rmt-kpis").innerHTML = `
      <div class="kpi-card" style="padding:7px 8px;"><div class="kpi-label">Signal / Noise</div><div class="kpi-value text-emerald" style="font-size:15px;">${mp.n_signal} / ${mp.n_noise}</div><div class="kpi-sub">λ₊ = ${mp.lam_plus}</div></div>
      <div class="kpi-card" style="padding:7px 8px;"><div class="kpi-label">Raw Cond #</div><div class="kpi-value text-rose" style="font-size:15px;">${Number(mp.raw_condition_num || 0).toLocaleString()}</div><div class="kpi-sub">${mp.n_assets} ETFs</div></div>
      <div class="kpi-card" style="padding:7px 8px;"><div class="kpi-label">Denoised Cond #</div><div class="kpi-value text-cyan" style="font-size:15px;">${Number(mp.denoised_condition_num || 0).toLocaleString()}</div><div class="kpi-sub">RMT Cleaned</div></div>
      <div class="kpi-card" style="padding:7px 8px;"><div class="kpi-label">Stability Gain</div><div class="kpi-value text-amber" style="font-size:15px;">${mp.stability_gain_x}×</div><div class="kpi-sub">${Number(mp.t_bars || 0).toLocaleString()} วัน</div></div>
    `;
  }
  if ($("ck-tb-rmt-note")) $("ck-tb-rmt-note").textContent = mp.note_th || "";
  const mpc = mp.mp_curve || {};
  const chMp = getOrCreateChart("chart-cockpit-mp");
  if (chMp && (mpc.x_bins || []).length) {
    const rawEvalView = (mp.raw_eigs || []).slice(0, 12);
    const denEvalView = (mp.denoised_eigs || []).slice(0, 12);
    chMp.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11 } },
      legend: { data: ["Empirical Eigenvalues", "MP Noise PDF"], textStyle: { color: "#cbd5e1", fontSize: 10 }, top: 0 },
      grid: { left: 40, right: 42, top: 30, bottom: 26 },
      xAxis: { type: "category", data: (mpc.x_bins || []).map((x) => Number(x).toFixed(2)), axisLabel: { color: "#94a3b8", fontSize: 9.5, interval: 3 } },
      yAxis: [
        { type: "value", name: "Count", nameTextStyle: { color: "#94a3b8", fontSize: 9 }, axisLabel: { color: "#94a3b8", fontSize: 9.5 }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
        { type: "value", name: "MP PDF", nameTextStyle: { color: "#f97316", fontSize: 9 }, axisLabel: { color: "#f97316", fontSize: 9.5 }, splitLine: { show: false } },
      ],
      series: [
        { name: "Empirical Eigenvalues", type: "bar", data: mpc.empirical_counts, itemStyle: { color: "#38bdf8", borderRadius: [3, 3, 0, 0] } },
        { name: "MP Noise PDF", type: "line", yAxisIndex: 1, smooth: true, showSymbol: false, lineStyle: { color: "#f97316", width: 2.2 }, areaStyle: { color: "rgba(249,115,22,0.14)" }, data: mpc.mp_pdf },
      ],
      graphic: rawEvalView.length ? [{ type: "text", right: 48, top: 34, style: { text: `Top 4 Signal λ: ${(mp.top_signal_eigs || []).slice(0, 4).join(", ")}\nλ₊ Cutoff: ${mp.lam_plus}`, fill: "#cbd5e1", font: "10px monospace", backgroundColor: "rgba(15,23,42,0.75)", padding: [4, 6], borderRadius: 4 } }] : [],
    }, true);
    requestAnimationFrame(() => chMp.resize());
  }

  // 2. Black-Litterman default result
  if (rep.black_litterman && rep.black_litterman.default_result) {
    renderBlackLitterman(rep.black_litterman.default_result);
  }

  // 3. OU Half-Life 10-Pair Scanner
  if ($("ck-tb-ou-table")) {
    const vBadge = (v) => v === "MEAN_REV" ? '<span class="ext-status-promoted">MEAN_REV</span>' : (v === "SLOW" ? '<span class="ext-status-watch">SLOW</span>' : '<span class="badge" style="background:rgba(244,63,94,0.16);color:#fda4af;">NO_MR</span>');
    $("ck-tb-ou-table").innerHTML = `
      <thead><tr><th>คู่สินทรัพย์</th><th>กลุ่ม</th><th class="num">β</th><th class="num">Half-Life</th><th class="num">t-stat</th><th class="num">Z(126d)</th><th>สถานะ</th></tr></thead>
      <tbody>
        ${(rep.ou_halflife_scanner || []).map((r) => `
          <tr title="${_escHtml(r.note_th)}">
            <td><strong>${_escHtml(r.pair)}</strong></td>
            <td style="font-size:10.5px;color:var(--text-muted);">${_escHtml(r.category)}</td>
            <td class="num">${fmtNum(r.hedge_beta, 2)}</td>
            <td class="num"><strong>${r.half_life_d >= 999 ? "∞" : fmtNum(r.half_life_d, 1) + "d"}</strong></td>
            <td class="num">${fmtNum(r.t_stat, 2)}</td>
            <td class="num ${Math.abs(r.z_score_126d) >= 1.5 ? "text-amber" : ""}">${fmtSigned(r.z_score_126d, 2)}</td>
            <td>${vBadge(r.verdict)}</td>
          </tr>
        `).join("")}
      </tbody>
    `;
  }

  // 4. Grinold & Kahn Fundamental Law default
  if (rep.fundamental_law_default) renderFundamentalLaw(rep.fundamental_law_default);

  // 5. CPPI Simulator default
  if (rep.cppi_lab && rep.cppi_lab.default_sim) renderCppiSim(rep.cppi_lab.default_sim);
}

function renderBlackLitterman(res) {
  if (!res || !res.rows) return;
  if ($("ck-tb-bl-note")) $("ck-tb-bl-note").textContent = res.summary_th || "";
  const ch = getOrCreateChart("chart-cockpit-bl");
  if (ch && res.rows.length) {
    ch.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11 } },
      legend: { data: ["Market Prior %", "BL Posterior %"], textStyle: { color: "#cbd5e1", fontSize: 10 }, top: 0 },
      grid: { left: 42, right: 14, top: 30, bottom: 26 },
      xAxis: { type: "category", data: res.rows.map((r) => r.asset), axisLabel: { color: "#e2e8f0", fontSize: 10.5 } },
      yAxis: { type: "value", axisLabel: { color: "#94a3b8", fontSize: 10, formatter: (v) => `${v}%` }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [
        { name: "Market Prior %", type: "bar", data: res.rows.map((r) => r.prior_w_pct), itemStyle: { color: "#475569", borderRadius: [3, 3, 0, 0] } },
        { name: "BL Posterior %", type: "bar", data: res.rows.map((r) => r.post_w_pct), itemStyle: { color: "#10b981", borderRadius: [3, 3, 0, 0] } },
      ],
    }, true);
    requestAnimationFrame(() => ch.resize());
  }
}

function renderFundamentalLaw(res) {
  if (!res || !$("ck-tb-fl-kpis")) return;
  $("ck-tb-fl-kpis").innerHTML = `
    <div class="kpi-card" style="padding:6px 8px;"><div class="kpi-label">IR</div><div class="kpi-value text-cyan" style="font-size:15px;">${fmtNum(res.ir, 2)}</div></div>
    <div class="kpi-card" style="padding:6px 8px;"><div class="kpi-label">Active Ret</div><div class="kpi-value text-emerald" style="font-size:15px;">${fmtSigned(res.active_return_pct, 1, "%")}</div></div>
    <div class="kpi-card" style="padding:6px 8px;"><div class="kpi-label">Hit Rate</div><div class="kpi-value text-amber" style="font-size:15px;">${fmtNum(res.hit_rate_pct, 1, "%")}</div></div>
    <div class="kpi-card" style="padding:6px 8px;"><div class="kpi-label">ระดับ</div><div class="kpi-value" style="font-size:11.5px;color:#e2e8f0;line-height:1.25;">${_escHtml(res.rating || "-")}</div></div>
  `;
  if ($("ck-tb-fl-note")) $("ck-tb-fl-note").textContent = res.summary_th || "";
}

function renderCppiSim(res) {
  if (!res || !res.dates) return;
  const cs = res.cppi_stats || {};
  const bs = res.bh_stats || {};
  if ($("ck-tb-cppi-kpis")) {
    $("ck-tb-cppi-kpis").innerHTML = `
      <div class="kpi-card" style="padding:6px 8px;"><div class="kpi-label">CPPI CAGR</div><div class="kpi-value text-emerald" style="font-size:14px;">${fmtNum(cs.cagr_pct, 1, "%")}</div><div class="kpi-sub">B&H ${fmtNum(bs.cagr_pct, 1, "%")}</div></div>
      <div class="kpi-card" style="padding:6px 8px;"><div class="kpi-label">CPPI MaxDD</div><div class="kpi-value text-cyan" style="font-size:14px;">${fmtNum(cs.max_dd_pct, 1, "%")}</div><div class="kpi-sub">B&H ${fmtNum(bs.max_dd_pct, 1, "%")}</div></div>
      <div class="kpi-card" style="padding:6px 8px;"><div class="kpi-label">Sharpe</div><div class="kpi-value text-amber" style="font-size:14px;">${fmtNum(cs.sharpe, 2)}</div><div class="kpi-sub">B&H ${fmtNum(bs.sharpe, 2)}</div></div>
      <div class="kpi-card" style="padding:6px 8px;"><div class="kpi-label">Avg Risky%</div><div class="kpi-value" style="font-size:14px;color:#e2e8f0;">${fmtNum(res.avg_risky_pct, 0, "%")}</div><div class="kpi-sub">Lock ${res.cash_lock_weeks || 0} wk</div></div>
    `;
  }
  const ch = getOrCreateChart("chart-cockpit-cppi");
  if (ch && res.dates.length) {
    ch.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 10.5 } },
      legend: { data: [`CPPI (${res.asset})`, `Buy & Hold`, "Floor"], textStyle: { color: "#cbd5e1", fontSize: 9.5 }, top: 0 },
      grid: { left: 42, right: 12, top: 26, bottom: 22 },
      xAxis: { type: "category", data: res.dates, axisLabel: { color: "#94a3b8", fontSize: 9.5 } },
      yAxis: { type: "value", axisLabel: { color: "#94a3b8", fontSize: 9.5 }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [
        { name: `CPPI (${res.asset})`, type: "line", showSymbol: false, lineStyle: { color: "#10b981", width: 2.2 }, data: res.cppi_nav },
        { name: "Buy & Hold", type: "line", showSymbol: false, lineStyle: { color: "#64748b", width: 1.5, type: "dashed" }, data: res.bh_nav },
        { name: "Floor", type: "line", showSymbol: false, lineStyle: { color: "#f59e0b", width: 1.2 }, data: res.floor_nav },
      ],
    }, true);
    requestAnimationFrame(() => ch.resize());
  }
}

[
  ["tb-bl-qqq-spy", "lbl-tb-bl-qqq", (v) => `${v >= 0 ? "+" : ""}${Number(v).toFixed(1)}%`],
  ["tb-bl-gld", "lbl-tb-bl-gld", (v) => `${Number(v).toFixed(1)}%`],
  ["tb-bl-btc", "lbl-tb-bl-btc", (v) => `${Number(v).toFixed(1)}%`],
  ["tb-bl-conf", "lbl-tb-bl-conf", (v) => `${Number(v).toFixed(0)}%`],
  ["tb-fl-ic", "lbl-tb-fl-ic", (v) => Number(v).toFixed(2)],
  ["tb-fl-br", "lbl-tb-fl-br", (v) => `${Number(v).toFixed(0)}`],
  ["tb-fl-tc", "lbl-tb-fl-tc", (v) => Number(v).toFixed(2)],
  ["tb-cppi-floor", "lbl-tb-cppi-floor", (v) => `${Number(v).toFixed(0)}%`],
  ["tb-cppi-mult", "lbl-tb-cppi-mult", (v) => `${Number(v).toFixed(1)}x`],
].forEach(([inId, lblId, fmtFn]) => {
  $(inId)?.addEventListener("input", () => {
    if ($(lblId)) $(lblId).textContent = fmtFn($(inId).value);
  });
});

$("btn-tb-bl-calc")?.addEventListener("click", async () => {
  try {
    const res = await apiFetch("/api/cockpit/textbook-calc", {
      method: "POST",
      body: JSON.stringify({
        mode: "black_litterman",
        qqq_vs_spy_pct: Number($("tb-bl-qqq-spy")?.value ?? 2),
        gld_view_pct: Number($("tb-bl-gld")?.value ?? 8),
        btc_view_pct: Number($("tb-bl-btc")?.value ?? 18),
        confidence_pct: Number($("tb-bl-conf")?.value ?? 50),
      }),
    });
    renderBlackLitterman(res);
  } catch (err) {
    showToast(`คำนวณ Black-Litterman ไม่สำเร็จ: ${err.message}`);
  }
});

$("btn-tb-fl-calc")?.addEventListener("click", async () => {
  try {
    const res = await apiFetch("/api/cockpit/textbook-calc", {
      method: "POST",
      body: JSON.stringify({
        mode: "fundamental_law",
        ic: Number($("tb-fl-ic")?.value ?? 0.05),
        breadth: Number($("tb-fl-br")?.value ?? 100),
        tc: Number($("tb-fl-tc")?.value ?? 0.8),
      }),
    });
    renderFundamentalLaw(res);
  } catch (err) {
    showToast(`คำนวณ Fundamental Law ไม่สำเร็จ: ${err.message}`);
  }
});

$("btn-tb-cppi-calc")?.addEventListener("click", async () => {
  try {
    const res = await apiFetch("/api/cockpit/textbook-calc", {
      method: "POST",
      body: JSON.stringify({
        mode: "cppi",
        asset: $("tb-cppi-asset")?.value || "QQQ",
        floor_pct: Number($("tb-cppi-floor")?.value ?? 85),
        multiplier: Number($("tb-cppi-mult")?.value ?? 4.0),
      }),
    });
    renderCppiSim(res);
  } catch (err) {
    showToast(`จำลอง CPPI ไม่สำเร็จ: ${err.message}`);
  }
});

// ===========================================================================
// 5-SYSTEM QUANT EXPANSION:
// A) My Portfolio Attribution, Journal & 1-Page Factsheet
// B) Quant Factory 2-5 Strategy Blender & FIRE Sequence Simulator
// C) System 9: Cross-Sectional Factor Lab (73 Stocks + PIT SEC EDGAR)
// D) System 10: Intraday 1H Alpha & Binance Perpetual Funding Carry
// E) System 11: Survivorship/Bankruptcy Stress & Weekly Quant Digest
// ===========================================================================

function _mpPopulateAttributionModels() {
  const sel = $("mp-attr-model");
  if (!sel) return;
  const list = STATE.blenderSnap?.strategies || [];
  if (!list.length) return;
  const prev = sel.value || "qf_ito_vol_drag_optimal";
  sel.innerHTML = list.map((s) => `<option value="${_escHtml(s.id)}">${_escHtml(s.short_name)} (${_escHtml(s.grade)}, SR ${s.sharpe})</option>`).join("");
  if (list.some((s) => s.id === prev)) sel.value = prev;
}

async function runPortfolioAttribution() {
  try {
    const activeId = STATE.myActivePortfolioId;
    const isAll = activeId === MP_ALL_ID;
    const allTrades = STATE.myPortfolioTrades || [];
    const viewTrades = isAll ? allTrades : allTrades.filter((t) => t.portfolio_id === activeId);
    const analytics = computeMyPortfolioAnalytics(viewTrades, STATE.myPortfolioPrices, STATE.myPortfolioCustomPrices);
    const res = await apiFetch("/api/my-portfolio/attribution", {
      method: "POST",
      body: JSON.stringify({
        model_id: $("mp-attr-model")?.value || "qf_ito_vol_drag_optimal",
        trades: analytics.trades,
        holdings: analytics.holdings,
        latest_prices: STATE.myPortfolioPrices?.prices || {},
        fx_usdthb: Number(STATE.myPortfolioPrices?.fx_usdthb || 34.5),
      }),
    });
    renderPortfolioAttribution(res);
  } catch (err) {
    showToast(`คำนวณ Attribution ไม่สำเร็จ: ${err.message}`);
  }
}

function renderPortfolioAttribution(res) {
  if (!res) return;
  if ($("mp-attr-kpis")) {
    const alphaCls = res.behavioral_alpha_pct >= 0 ? "text-emerald" : "text-rose";
    $("mp-attr-kpis").innerHTML = `
      <div class="kpi-card"><div class="kpi-label">Real vs Model (${res.matched_months}M)</div><div class="kpi-value text-cyan" style="font-size:17px;">${fmtSigned(res.real_return_pct, 2, "%")} vs ${fmtSigned(res.model_return_pct, 2, "%")}</div><div class="kpi-sub">อ้างอิง: ${_escHtml(res.model_label)}</div></div>
      <div class="kpi-card"><div class="kpi-label">Behavioral Alpha</div><div class="kpi-value ${alphaCls}" style="font-size:18px;">${fmtSigned(res.behavioral_alpha_pct, 2, "%")}</div><div class="kpi-sub">ส่วนต่าง Real − Model</div></div>
      <div class="kpi-card"><div class="kpi-label">Discipline Score</div><div class="kpi-value text-emerald" style="font-size:18px;">${fmtNum(res.discipline_score, 0)} / 100</div><div class="kpi-sub">จาก ${res.total_trades} รายการ</div></div>
      <div class="kpi-card"><div class="kpi-label">Avg Slippage (vs Signal)</div><div class="kpi-value text-amber" style="font-size:18px;">${fmtSigned(res.avg_slippage_bps, 1, " bps")}</div><div class="kpi-sub">Sample: ${res.slippage_sample_count} ไม้ ($${fmtNum(res.est_slippage_cost_usd, 2)})</div></div>
    `;
  }
  if ($("mp-attr-note")) $("mp-attr-note").textContent = res.diagnosis_th || "";
  const rows = res.tag_breakdown || [];
  if ($("mp-journal-tag-table")) {
    $("mp-journal-tag-table").innerHTML = rows.length ? `
      <thead><tr><th>Journal Tag</th><th class="num">ไม้</th><th class="num">Win%</th><th class="num">Slip(bps)</th><th class="num">Net P&amp;L ($)</th></tr></thead>
      <tbody>${rows.map((r) => `<tr><td>${_escHtml(r.label)}</td><td class="num">${r.count}</td><td class="num">${fmtNum(r.win_rate_pct, 1, "%")}</td><td class="num">${fmtSigned(r.avg_slip_bps, 1)}</td><td class="num ${r.pnl_usd >= 0 ? "text-emerald" : "text-rose"}"><strong>${r.pnl_usd >= 0 ? "+" : "-"}$${Math.abs(r.pnl_usd).toFixed(2)}</strong></td></tr>`).join("")}</tbody>
    ` : `<tbody><tr><td style="text-align:center;color:var(--text-dim);padding:16px;">ยังไม่มีรายการเทรด</td></tr></tbody>`;
  }
  const ch = getOrCreateChart("chart-mp-journal");
  if (ch) {
    if (!rows.length) {
      ch.setOption({ backgroundColor: "transparent", title: { text: "ยังไม่มีข้อมูล Journal Tag", left: "center", top: "middle", textStyle: { color: "#64748b", fontSize: 12 } } }, true);
    } else {
      ch.setOption({
        backgroundColor: "transparent",
        tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11 } },
        grid: { left: 48, right: 12, top: 18, bottom: 28 },
        xAxis: { type: "category", data: rows.map((r) => r.tag.replace(/_/g, " ")), axisLabel: { color: "#cbd5e1", fontSize: 10 } },
        yAxis: { type: "value", axisLabel: { color: "#94a3b8", fontSize: 10, formatter: (v) => `$${v}` }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
        series: [{ type: "bar", barMaxWidth: 36, data: rows.map((r) => ({ value: r.pnl_usd, itemStyle: { color: r.pnl_usd >= 0 ? "#10b981" : "#f43f5e", borderRadius: r.pnl_usd >= 0 ? [4, 4, 0, 0] : [0, 0, 4, 4] } })) }],
      }, true);
    }
    requestAnimationFrame(() => ch.resize());
  }
}

$("btn-mp-attr-run")?.addEventListener("click", () => runPortfolioAttribution());
$("btn-mp-factsheet")?.addEventListener("click", () => {
  const activeId = STATE.myActivePortfolioId;
  const isAll = activeId === MP_ALL_ID;
  const allTrades = STATE.myPortfolioTrades || [];
  const viewTrades = isAll ? allTrades : allTrades.filter((t) => t.portfolio_id === activeId);
  const an = computeMyPortfolioAnalytics(viewTrades, STATE.myPortfolioPrices, STATE.myPortfolioCustomPrices);
  const s = an.summary;
  const html = `<!doctype html><html lang="th"><head><meta charset="utf-8"/><title>AlphaVault 1-Page Factsheet</title><style>body{font-family:Inter,system-ui,sans-serif;max-width:900px;margin:28px auto;color:#0f172a;padding:0 20px;}h1{margin:0 0 4px;}table{width:100%;border-collapse:collapse;margin-top:12px;font-size:12.5px;}th,td{border:1px solid #cbd5e1;padding:6px 8px;text-align:right;}th:first-child,td:first-child{text-align:left;}.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin:16px 0;}.kpi{border:1px solid #cbd5e1;border-radius:8px;padding:10px;background:#f8fafc;}.lbl{font-size:11px;color:#475569;}.val{font-size:18px;font-weight:700;margin-top:2px;}</style></head><body><h1>AlphaVault 1-Page Portfolio Factsheet</h1><div style="color:#475569;font-size:12px;">Generated: ${new Date().toISOString().slice(0, 10)} • Holdings: ${s.open_count} • 1 USD = ฿${an.fx.toFixed(2)}</div><div class="kpis"><div class="kpi"><div class="lbl">Portfolio Value</div><div class="val">$${s.total_market_usd.toLocaleString(undefined,{maximumFractionDigits:2})}</div></div><div class="kpi"><div class="lbl">Net Cost Basis</div><div class="val">$${s.total_cost_usd.toLocaleString(undefined,{maximumFractionDigits:2})}</div></div><div class="kpi"><div class="lbl">Total Net P&amp;L</div><div class="val">${s.total_net_pnl_usd>=0?"+":"-"}$${Math.abs(s.total_net_pnl_usd).toFixed(2)}</div></div><div class="kpi"><div class="lbl">Commissions</div><div class="val">$${s.total_fees_all_usd.toFixed(2)}</div></div></div><h3>Current Holdings</h3><table><thead><tr><th>Ticker</th><th>Qty/Lot</th><th>Avg Cost</th><th>Last Px</th><th>Value ($)</th><th>Net P&amp;L ($)</th><th>Weight%</th></tr></thead><tbody>${an.holdings.map((h)=>`<tr><td><strong>${_escHtml(h.ticker)}</strong></td><td>${Number(h.qty).toFixed(4)}</td><td>$${Number(h.avg_cost).toFixed(2)}</td><td>$${Number(h.current_px).toFixed(2)}</td><td>$${Number(h.market_usd).toFixed(2)}</td><td>${h.net_unrealized_usd>=0?"+":"-"}$${Math.abs(h.net_unrealized_usd).toFixed(2)}</td><td>${h.weight_pct.toFixed(1)}%</td></tr>`).join("")}</tbody></table></body></html>`;
  const blob = new Blob([html], { type: "text/html;charset=utf-8" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `alphavault-factsheet-${new Date().toISOString().slice(0, 10)}.html`;
  a.click();
  showToast("ดาวน์โหลด 1-Page Factsheet HTML เรียบร้อย (เปิดแล้วกด Ctrl+P เพื่อพิมพ์ PDF)");
});

// --- B) Quant Factory: Custom 2-5 Strategy Blender & FIRE Simulator ---
async function loadBlenderSnapshot() {
  try {
    const rep = await apiFetch("/api/factory/blender");
    STATE.blenderSnap = rep;
    renderBlenderPanel(rep);
    _mpPopulateAttributionModels();
  } catch (_) {}
}

function _getBlenderSelections() {
  const sids = [];
  const wts = [];
  for (let i = 0; i < 5; i++) {
    const sid = $(`bl-slot-sid-${i}`)?.value || "";
    const wt = Number($(`bl-slot-wt-${i}`)?.value || 0);
    if (sid && wt > 0) {
      sids.push(sid);
      wts.push(wt);
    }
  }
  return { sids, wts };
}

function renderBlenderPanel(rep) {
  if (!rep || !rep.strategies) return;
  const presets = rep.presets || [];
  if ($("blender-preset-btns")) {
    $("blender-preset-btns").innerHTML = presets.map((p) => `<button type="button" class="btn btn-outline btn-xs bl-preset-btn" data-pid="${_escHtml(p.id)}" title="${_escHtml(p.desc_th)}">${_escHtml(p.label)}</button>`).join("");
    document.querySelectorAll(".bl-preset-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const pr = presets.find((x) => x.id === btn.dataset.pid);
        if (!pr) return;
        for (let i = 0; i < 5; i++) {
          if ($(`bl-slot-sid-${i}`)) $(`bl-slot-sid-${i}`).value = pr.strategy_ids[i] || "";
          if ($(`bl-slot-wt-${i}`)) $(`bl-slot-wt-${i}`).value = pr.weights_pct[i] != null ? pr.weights_pct[i] : 0;
        }
        runBlenderSim("blend");
      });
    });
  }
  if ($("blender-slot-rows") && !$("blender-slot-rows").children.length) {
    const p0 = presets[0] || { strategy_ids: [], weights_pct: [] };
    const opts = `<option value="">-- ไม่เลือก --</option>` + rep.strategies.map((s) => `<option value="${_escHtml(s.id)}">${_escHtml(s.short_name)} (${_escHtml(s.grade)}, SR ${s.sharpe})</option>`).join("");
    $("blender-slot-rows").innerHTML = [0, 1, 2, 3, 4].map((i) => `
      <div style="display:flex;gap:6px;align-items:center;background:rgba(15,23,42,0.5);padding:6px 8px;border-radius:8px;border:1px solid var(--border);">
        <select id="bl-slot-sid-${i}" class="select-input" style="font-size:11px;flex:1;min-width:0;">${opts}</select>
        <input type="number" id="bl-slot-wt-${i}" value="${p0.weights_pct[i] ?? 0}" min="0" max="100" step="5" style="width:54px;font-size:11px;" title="น้ำหนัก %" />
      </div>
    `).join("");
    [0, 1, 2, 3, 4].forEach((i) => {
      if ($(`bl-slot-sid-${i}`)) $(`bl-slot-sid-${i}`).value = p0.strategy_ids[i] || "";
    });
  }
  if (rep.default_blend) renderBlenderResult(rep.default_blend);
  if (rep.default_fire) renderBlenderFire(rep.default_fire);
}

const BLENDER_BENCH_STYLE = {
  SPY: { short: "SPY", name: "S&P 500 (SPY)", color: "#94a3b8", dashed: true },
  QQQ: { short: "QQQ", name: "Nasdaq-100 (QQQ)", color: "#a855f7", dashed: false },
  BAL_60_40: { short: "60/40", name: "60/40 Balanced", color: "#f59e0b", dashed: false },
  GLD: { short: "GLD", name: "Gold (GLD)", color: "#eab308", dashed: false },
  DIA: { short: "DIA", name: "Dow 30 (DIA)", color: "#ec4899", dashed: false },
  IWM: { short: "IWM", name: "Russell 2000 (IWM)", color: "#fb7185", dashed: false },
  EFA: { short: "EFA", name: "Dev Intl (EFA)", color: "#06b6d4", dashed: false },
  EEM: { short: "EEM", name: "Emerging (EEM)", color: "#f97316", dashed: false },
  TLT: { short: "TLT", name: "20Y+ Bonds (TLT)", color: "#60a5fa", dashed: false },
  BTCUSD: { short: "BTC", name: "Bitcoin (BTC)", color: "#38bdf8", dashed: true },
};

function renderBlenderEquityOrDDChart(res) {
  const ch = getOrCreateChart("chart-blender-equity");
  if (!ch || !res || !(res.dates || []).length) return;
  const isDD = STATE.blenderChartMode === "dd";
  const srcMap = isDD ? (res.benchmark_dds || {}) : (res.benchmark_navs || {});
  const legendData = ["Blended Portfolio"];
  const series = [
    {
      name: "Blended Portfolio",
      type: "line",
      showSymbol: false,
      lineStyle: { color: "#10b981", width: 2.5 },
      areaStyle: isDD ? { color: "rgba(16,185,129,0.12)" } : undefined,
      data: isDD ? (res.blended_dd_pct || []) : (res.blended_nav || []),
    },
  ];
  STATE.blenderBenchActive.forEach((bid) => {
    const arr = srcMap[bid] || (bid === "SPY" && !isDD ? res.spy_nav : null);
    if (!Array.isArray(arr) || !arr.length) return;
    const st = BLENDER_BENCH_STYLE[bid] || { name: bid, color: "#94a3b8", dashed: false };
    legendData.push(st.name);
    series.push({
      name: st.name,
      type: "line",
      showSymbol: false,
      connectNulls: false,
      lineStyle: { color: st.color, width: 1.5, type: st.dashed ? "dashed" : "solid", opacity: 0.9 },
      data: arr,
    });
  });
  ch.setOption({
    backgroundColor: "transparent",
    tooltip: {
      trigger: "axis",
      backgroundColor: "#0f172a",
      borderColor: "#334155",
      textStyle: { color: "#e2e8f0", fontSize: 11 },
      valueFormatter: (v) => (v == null ? "-" : (isDD ? `${Number(v).toFixed(2)}%` : Number(v).toFixed(1))),
    },
    legend: { data: legendData, type: "scroll", textStyle: { color: "#cbd5e1", fontSize: 10 }, top: 0 },
    grid: { left: 48, right: 12, top: 30, bottom: 24 },
    xAxis: { type: "category", data: res.dates, axisLabel: { color: "#94a3b8", fontSize: 9.5 } },
    yAxis: {
      type: "value",
      axisLabel: { color: "#94a3b8", fontSize: 9.5, formatter: (v) => (isDD ? `${v}%` : v) },
      splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } },
    },
    series,
  }, true);
  requestAnimationFrame(() => ch.resize());
}

function renderBlenderBenchChips(res) {
  const wrap = $("blender-bench-chips");
  if (!wrap) return;
  const rows = (res?.benchmark_comparison || []).filter((r) => !r.is_portfolio);
  wrap.innerHTML = rows.map((r) => {
    const st = BLENDER_BENCH_STYLE[r.id] || { short: r.id, color: "#94a3b8" };
    const active = STATE.blenderBenchActive.has(r.id);
    return `<button type="button" class="topic-chip bl-bchip ${active ? "active" : ""}" data-bid="${_escHtml(r.id)}" style="font-size:10.5px;padding:2px 8px;${active ? `border-color:${st.color};` : ""}">
      <span style="display:inline-block;width:7px;height:7px;border-radius:99px;background:${st.color};margin-right:4px;"></span>${_escHtml(st.short)}
    </button>`;
  }).join("");
  wrap.querySelectorAll(".bl-bchip").forEach((btn) => {
    btn.addEventListener("click", () => {
      const bid = btn.dataset.bid;
      if (STATE.blenderBenchActive.has(bid)) STATE.blenderBenchActive.delete(bid);
      else STATE.blenderBenchActive.add(bid);
      renderBlenderBenchChips(STATE.lastBlenderRes);
      renderBlenderEquityOrDDChart(STATE.lastBlenderRes);
    });
  });
}

function renderBlenderAnnualChart(annualRows) {
  const ch = getOrCreateChart("chart-blender-annual");
  if (!ch || !(annualRows || []).length) return;
  const yrs = annualRows.map((r) => r.year);
  ch.setOption({
    backgroundColor: "transparent",
    tooltip: {
      trigger: "axis",
      axisPointer: { type: "shadow" },
      backgroundColor: "#0f172a",
      borderColor: "#334155",
      textStyle: { color: "#e2e8f0", fontSize: 11 },
      valueFormatter: (v) => (v == null ? "-" : `${Number(v) >= 0 ? "+" : ""}${Number(v).toFixed(1)}%`),
    },
    legend: { data: ["Blended", "SPY", "60/40", "GLD"], textStyle: { color: "#cbd5e1", fontSize: 10 }, top: 0 },
    grid: { left: 46, right: 12, top: 28, bottom: 24 },
    xAxis: { type: "category", data: yrs, axisLabel: { color: "#94a3b8", fontSize: 10 } },
    yAxis: { type: "value", axisLabel: { color: "#94a3b8", fontSize: 9.5, formatter: (v) => `${v}%` }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
    series: [
      { name: "Blended", type: "bar", barMaxWidth: 18, itemStyle: { color: "#10b981" }, data: annualRows.map((r) => r.blend) },
      { name: "SPY", type: "bar", barMaxWidth: 14, itemStyle: { color: "#94a3b8" }, data: annualRows.map((r) => r.SPY) },
      { name: "60/40", type: "bar", barMaxWidth: 14, itemStyle: { color: "#f59e0b" }, data: annualRows.map((r) => r.BAL_60_40) },
      { name: "GLD", type: "bar", barMaxWidth: 14, itemStyle: { color: "#eab308" }, data: annualRows.map((r) => r.GLD) },
    ],
  }, true);
  requestAnimationFrame(() => ch.resize());
}

function renderBlenderResult(res) {
  if (!res || res.error) return;
  STATE.lastBlenderRes = res;
  const b = res.blended_stats || {};
  const bo = res.blended_oos_stats || {};
  const sp = res.spy_stats || {};
  if ($("blender-corr-badge")) $("blender-corr-badge").textContent = `Avg Corr: ${fmtNum(res.avg_pairwise_corr, 2)}`;
  if ($("blender-summary-note")) $("blender-summary-note").textContent = res.summary_th || "";
  if ($("blender-oos-badge")) $("blender-oos-badge").textContent = `OOS 2020+: CAGR ${fmtNum(bo.cagr_pct, 1, "%")} • Sharpe ${fmtNum(bo.sharpe, 2)}`;
  if ($("blender-kpi-grid")) {
    $("blender-kpi-grid").innerHTML = `
      <div class="kpi-card"><div class="kpi-label">Blended CAGR / SPY</div><div class="kpi-value text-emerald" style="font-size:17px;">${fmtNum(b.cagr_pct, 2, "%")} <span style="font-size:12px;color:var(--text-dim);">/ ${fmtNum(sp.cagr_pct, 1, "%")}</span></div><div class="kpi-sub">Total ${fmtNum(b.total_return_pct, 0, "%")} • Vol ${fmtNum(b.vol_pct, 1, "%")}</div></div>
      <div class="kpi-card"><div class="kpi-label">Sharpe / Sortino / Calmar</div><div class="kpi-value text-cyan" style="font-size:16.5px;">${fmtNum(b.sharpe, 2)} / ${fmtNum(b.sortino, 2)} / ${fmtNum(b.calmar, 2)}</div><div class="kpi-sub">OOS Sh ${fmtNum(bo.sharpe, 2)} • SPY Sh ${fmtNum(sp.sharpe, 2)}</div></div>
      <div class="kpi-card"><div class="kpi-label">MaxDD / ปี 2022</div><div class="kpi-value text-amber" style="font-size:17px;">${fmtNum(b.max_dd_pct, 1, "%")} / ${fmtSigned(res.ret_2022_pct, 1, "%")}</div><div class="kpi-sub">COVID: ${fmtSigned(res.ret_covid_pct, 1, "%")} • 2026: ${b.ret_2026_ytd_pct != null ? fmtSigned(b.ret_2026_ytd_pct, 1, "%") : "-"}</div></div>
      <div class="kpi-card"><div class="kpi-label">Diversification Benefit</div><div class="kpi-value text-emerald" style="font-size:17px;">-${fmtNum(res.div_benefit_pct, 1, "%")} Vol</div><div class="kpi-sub">Avg Corr ${fmtNum(res.avg_pairwise_corr, 2)} • W.Avg Vol ${fmtNum(res.weighted_avg_vol_pct, 1, "%")}</div></div>
    `;
  }
  if ($("blender-quant-grid")) {
    const qCells = [
      ["OOS Sharpe / CAGR", `${fmtNum(bo.sharpe, 2)} / ${fmtNum(bo.cagr_pct, 1, "%")}`, `OOS DD ${fmtNum(bo.max_dd_pct, 1, "%")}`, "text-cyan"],
      ["Sortino / Omega", `${fmtNum(b.sortino, 2)} / ${fmtNum(b.omega, 2)}`, `DownVol ${fmtNum(b.downside_vol_pct, 1, "%")}`, "text-emerald"],
      ["Ulcer Index / UPI", `${fmtNum(b.ulcer_index, 1, "%")} / ${fmtNum(b.upi, 2)}`, "Martin Ratio", (b.upi ?? 0) >= 1.0 ? "text-emerald" : ""],
      ["Pain Ratio / Tail", `${fmtNum(b.pain_ratio, 2)} / ${fmtNum(b.tail_ratio, 2)}`, `Pain ${fmtNum(b.pain_index, 1, "%")}`, ""],
      ["VaR 95% / CVaR 95%", `${fmtNum(b.var95_pct, 1, "%")} / ${fmtNum(b.cvar95_pct, 1, "%")}`, "Monthly Tail Risk", "text-rose"],
      ["Max Underwater", `${b.max_dd_months ?? 0} เดือน`, `Worst Mo ${fmtNum(b.worst_month_pct, 1, "%")}`, "text-amber"],
      ["Skew / Ex-Kurtosis", `${fmtSigned(b.skewness, 2)} / ${fmtNum(b.excess_kurtosis, 2)}`, `Best Mo ${fmtSigned(b.best_month_pct, 1, "%")}`, ""],
      ["CAPM Alpha / Beta", `${fmtSigned(b.alpha_ann_pct, 2, "%")} / ${fmtNum(b.beta_spy, 2)}`, `Corr SPY ${fmtNum(b.corr_spy, 2)}`, (b.alpha_ann_pct ?? 0) >= 0 ? "text-emerald" : "text-rose"],
      ["Info Ratio / TE", `${fmtSigned(b.info_ratio, 2)} / ${fmtNum(b.tracking_error_pct, 1, "%")}`, b.treynor != null ? `Treynor ${fmtNum(b.treynor, 1)}` : "Low Beta", "text-cyan"],
      ["Up / Down Capture", `${fmtNum(b.upside_capture_pct, 0, "%")} / ${fmtNum(b.downside_capture_pct, 0, "%")}`, "vs SPY Monthly", "text-emerald"],
      ["Win Mo / Beat SPY", `${fmtNum(b.win_month_pct, 1, "%")} / ${fmtNum(b.win_vs_spy_pct, 1, "%")}`, `${b.months ?? 0} Months`, ""],
      ["Profit Factor / +Yr", `${fmtNum(b.profit_factor, 2)} / ${fmtNum(b.pos_years_pct, 0, "%")}`, "Annual Hit Rate", "text-emerald"],
      ["Best / Worst Year", `${fmtSigned(b.best_year_pct, 1, "%")} / ${fmtSigned(b.worst_year_pct, 1, "%")}`, "Full Calendar Yrs", ""],
      ["COVID Feb–Mar 20", b.ret_covid_pct != null ? fmtSigned(b.ret_covid_pct, 1, "%") : "-", "Crash Stress", (b.ret_covid_pct ?? 0) >= 0 ? "text-emerald" : "text-rose"],
      ["Bear 2022 / 2025", `${b.ret_2022_pct != null ? fmtSigned(b.ret_2022_pct, 1, "%") : "-"} / ${b.ret_2025_pct != null ? fmtSigned(b.ret_2025_pct, 1, "%") : "-"}`, "Rate-Hike & Post", "text-amber"],
      ["2026 YTD", b.ret_2026_ytd_pct != null ? fmtSigned(b.ret_2026_ytd_pct, 1, "%") : "-", `Total ${fmtNum(b.total_return_pct, 0, "%")}`, (b.ret_2026_ytd_pct ?? 0) >= 0 ? "text-emerald" : "text-rose"],
    ];
    $("blender-quant-grid").innerHTML = qCells.map(([lbl, val, sub, cls]) => `
      <div class="sim-metric-box" style="padding:7px 9px;">
        <div class="mini-metric-label" style="font-size:10px;">${lbl}</div>
        <div class="mini-metric-val ${cls}" style="font-size:12.5px;">${val}</div>
        <div style="font-size:9.8px;color:var(--text-dim);">${sub}</div>
      </div>
    `).join("");
  }
  const tks = res.unified_tickers || [];
  if ($("blender-tickers-chip")) $("blender-tickers-chip").textContent = `${tks.length} Tickers`;
  if ($("blender-tickers-table")) {
    $("blender-tickers-table").innerHTML = `
      <thead><tr><th>Ticker</th><th class="num">น้ำหนักรวม</th><th>มาจากกลยุทธ์</th></tr></thead>
      <tbody>${tks.map((r) => `<tr><td><strong>${_escHtml(r.ticker)}</strong></td><td class="num text-cyan"><strong>${fmtNum(r.weight_pct, 1, "%")}</strong></td><td style="font-size:10.5px;color:var(--text-muted);">${_escHtml(r.contributors)}</td></tr>`).join("")}</tbody>
    `;
  }

  // Interactive benchmark chips + chart mode toggle + chart
  renderBlenderBenchChips(res);
  document.querySelectorAll("#blender-chart-mode-btns button").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.bmode === STATE.blenderChartMode);
    btn.onclick = () => {
      STATE.blenderChartMode = btn.dataset.bmode;
      document.querySelectorAll("#blender-chart-mode-btns button").forEach((x) => x.classList.toggle("active", x.dataset.bmode === STATE.blenderChartMode));
      renderBlenderEquityOrDDChart(STATE.lastBlenderRes);
    };
  });
  renderBlenderEquityOrDDChart(res);

  // Full 10-index benchmark comparison table
  const bRows = res.benchmark_comparison || [];
  if ($("blender-bench-chip")) $("blender-bench-chip").textContent = `${bRows.length} Rows (Blended + ${Math.max(0, bRows.length - 1)} Indices)`;
  if ($("blender-bench-table") && bRows.length) {
    const sCell = (v) => (v == null || Number.isNaN(Number(v)))
      ? `<span style="color:var(--text-dim);">-</span>`
      : `<span class="${Number(v) >= 0 ? "text-emerald" : "text-rose"}">${fmtSigned(v, 1, "%")}</span>`;
    $("blender-bench-table").innerHTML = `
      <thead>
        <tr>
          <th>พอร์ต / ดัชนี</th>
          <th>ช่วง</th>
          <th class="num">CAGR</th>
          <th class="num">OOS CAGR</th>
          <th class="num">Vol</th>
          <th class="num">Sharpe</th>
          <th class="num">OOS Sh</th>
          <th class="num">Sortino</th>
          <th class="num">Calmar</th>
          <th class="num">Omega</th>
          <th class="num">UPI</th>
          <th class="num">MaxDD</th>
          <th class="num">CVaR95</th>
          <th class="num">Corr</th>
          <th class="num">COVID</th>
          <th class="num">2022</th>
          <th class="num">2026 YTD</th>
        </tr>
      </thead>
      <tbody>
        ${bRows.map((r) => `
          <tr style="${r.is_portfolio ? "background:rgba(16,185,129,0.12);" : ""}">
            <td><strong>${_escHtml(r.label)}</strong> <span class="badge badge-branch" style="font-size:9.5px;padding:1px 5px;">${_escHtml(r.category)}</span></td>
            <td style="font-size:10.5px;color:var(--text-dim);white-space:nowrap;">${_escHtml(r.coverage || "-")}</td>
            <td class="num ${Number(r.cagr_pct) >= 0 ? "text-emerald" : "text-rose"}"><strong>${fmtNum(r.cagr_pct, 2, "%")}</strong></td>
            <td class="num">${fmtNum(r.oos_cagr_pct, 1, "%")}</td>
            <td class="num">${fmtNum(r.vol_pct, 1, "%")}</td>
            <td class="num ${Number(r.sharpe) >= 1.0 ? "text-emerald" : ""}"><strong>${fmtNum(r.sharpe, 2)}</strong></td>
            <td class="num ${Number(r.oos_sharpe) >= 1.0 ? "text-cyan" : ""}">${fmtNum(r.oos_sharpe, 2)}</td>
            <td class="num">${fmtNum(r.sortino, 2)}</td>
            <td class="num">${fmtNum(r.calmar, 2)}</td>
            <td class="num">${fmtNum(r.omega, 2)}</td>
            <td class="num">${fmtNum(r.upi, 2)}</td>
            <td class="num text-rose">${fmtNum(r.max_dd_pct, 1, "%")}</td>
            <td class="num text-rose">${fmtNum(r.cvar95_pct, 1, "%")}</td>
            <td class="num">${fmtNum(r.corr_to_blend, 2)}</td>
            <td class="num">${sCell(r.ret_covid_pct)}</td>
            <td class="num">${sCell(r.ret_2022_pct)}</td>
            <td class="num">${sCell(r.ret_2026_ytd_pct)}</td>
          </tr>
        `).join("")}
      </tbody>
    `;
  }

  // Annual Return Grouped Bar Chart
  renderBlenderAnnualChart(res.annual_comparison || []);
}

function renderBlenderFire(res) {
  if (!res || res.error) return;
  if ($("blender-fire-badge")) $("blender-fire-badge").textContent = `${res.verdict} (${fmtNum(res.survival_rate_pct, 0, "%")})`;
  if ($("blender-fire-note")) $("blender-fire-note").textContent = res.summary_th || "";
  if ($("blender-fire-kpis")) {
    $("blender-fire-kpis").innerHTML = `
      <div class="kpi-card" style="padding:7px 9px;"><div class="kpi-label">Median Wealth (${res.years_accum}Y)</div><div class="kpi-value text-emerald" style="font-size:15px;">฿${(res.p50_accum_thb / 1e6).toFixed(2)}M</div><div class="kpi-sub">Real: ฿${(res.p50_accum_real_thb / 1e6).toFixed(2)}M</div></div>
      <div class="kpi-card" style="padding:7px 9px;"><div class="kpi-label">P10 โชคร้าย</div><div class="kpi-value text-amber" style="font-size:15px;">฿${(res.p10_accum_thb / 1e6).toFixed(2)}M</div><div class="kpi-sub">P90: ฿${(res.p90_accum_thb / 1e6).toFixed(2)}M</div></div>
      <div class="kpi-card" style="padding:7px 9px;"><div class="kpi-label">โอกาสรอด (${res.years_retire}Y)</div><div class="kpi-value text-cyan" style="font-size:15px;">${fmtNum(res.survival_rate_pct, 1, "%")}</div><div class="kpi-sub">SWR ${res.swr_pct}%/ปี</div></div>
      <div class="kpi-card" style="padding:7px 9px;"><div class="kpi-label">รายได้เกษียณจริง/ด.</div><div class="kpi-value text-emerald" style="font-size:15px;">฿${Math.round(res.safe_monthly_real_thb || 0).toLocaleString()}</div><div class="kpi-sub">กำลังซื้อวันนี้</div></div>
    `;
  }
  const ch = getOrCreateChart("chart-blender-fire");
  if (ch && (res.timeline_labels || []).length) {
    ch.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 10.5 }, valueFormatter: (v) => `฿${(Number(v) / 1e6).toFixed(2)}M` },
      legend: { data: ["P90 (โชคดี)", "Median (P50)", "P10 (ลำดับร้าย)"], textStyle: { color: "#cbd5e1", fontSize: 10 }, top: 0 },
      grid: { left: 54, right: 14, top: 28, bottom: 24 },
      xAxis: { type: "category", data: res.timeline_labels, axisLabel: { color: "#94a3b8", fontSize: 9.5 } },
      yAxis: { type: "value", axisLabel: { color: "#94a3b8", fontSize: 9.5, formatter: (v) => `${(v / 1e6).toFixed(1)}M` }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [
        { name: "P90 (โชคดี)", type: "line", showSymbol: false, lineStyle: { color: "#38bdf8", width: 1.5, type: "dashed" }, data: res.p90_path },
        { name: "Median (P50)", type: "line", showSymbol: false, lineStyle: { color: "#10b981", width: 2.3 }, data: res.p50_path },
        { name: "P10 (ลำดับร้าย)", type: "line", showSymbol: false, lineStyle: { color: "#f43f5e", width: 1.8 }, data: res.p10_path },
      ],
    }, true);
    requestAnimationFrame(() => ch.resize());
  }
}

async function runBlenderSim(mode = "blend") {
  const { sids, wts } = _getBlenderSelections();
  if (sids.length < 2) {
    showToast("กรุณาเลือกกลยุทธ์อย่างน้อย 2 ตัวที่มีน้ำหนัก > 0%");
    return;
  }
  try {
    const res = await apiFetch("/api/factory/blender/simulate", {
      method: "POST",
      body: JSON.stringify({
        mode,
        strategy_ids: sids,
        weights_pct: wts,
        initial_thb: Number($("fire-init-thb")?.value ?? 500000),
        monthly_dca_thb: Number($("fire-dca-thb")?.value ?? 15000),
        years_accum: Number($("fire-y-accum")?.value ?? 10),
        years_retire: Number($("fire-y-retire")?.value ?? 20),
        swr_pct: Number($("fire-swr")?.value ?? 4.0),
        inflation_pct: Number($("fire-infl")?.value ?? 2.5),
      }),
    });
    if (mode === "fire") renderBlenderFire(res);
    else renderBlenderResult(res);
  } catch (err) {
    showToast(`คำนวณ Blender ไม่สำเร็จ: ${err.message}`);
  }
}
$("btn-blender-run")?.addEventListener("click", () => runBlenderSim("blend"));
$("btn-blender-fire-run")?.addEventListener("click", () => runBlenderSim("fire"));

// --- C) System 9: Cross-Sectional Factor Lab ---
async function loadCockpitFactorLab() {
  try {
    const rep = await apiFetch("/api/cockpit/factor-lab");
    STATE.cockpitFactorLab = rep;
    renderCockpitFactorLab(rep);
  } catch (_) {}
}

function renderCockpitFactorLab(rep) {
  if (!rep || !rep.factors) return;
  if ($("ck-flab-badge")) $("ck-flab-badge").textContent = `${rep.universe_count} Stocks • ${rep.sample_months} Months`;
  if ($("ck-flab-summary-table")) {
    $("ck-flab-summary-table").innerHTML = `
      <thead><tr><th>Factor</th><th>กลุ่ม</th><th class="num">Mean IC</th><th class="num">IC-IR</th><th class="num">Hit%</th><th class="num">Q5−Q1 Ann%</th><th class="num">5d</th><th class="num">21d</th><th class="num">63d</th><th class="num">126d</th></tr></thead>
      <tbody>${rep.factors.map((f) => `
        <tr>
          <td><strong>${_escHtml(f.label)}</strong></td>
          <td><span class="badge badge-branch">${_escHtml(f.category)}</span></td>
          <td class="num ${f.mean_ic >= 0 ? "text-emerald" : "text-rose"}">${fmtSigned(f.mean_ic, 4)}</td>
          <td class="num"><strong>${fmtSigned(f.ic_ir, 2)}</strong></td>
          <td class="num">${fmtNum(f.hit_pct, 1, "%")}</td>
          <td class="num ${f.spread_ann_pct >= 0 ? "text-emerald" : "text-rose"}"><strong>${fmtSigned(f.spread_ann_pct, 1, "%")}</strong></td>
          <td class="num">${fmtSigned(f.decay?.["5d"], 3)}</td>
          <td class="num">${fmtSigned(f.decay?.["21d"], 3)}</td>
          <td class="num">${fmtSigned(f.decay?.["63d"], 3)}</td>
          <td class="num">${fmtSigned(f.decay?.["126d"], 3)}</td>
        </tr>
      `).join("")}</tbody>
    `;
  }
  const sel = $("flab-factor-select");
  if (sel) {
    sel.innerHTML = rep.factors.map((f) => `<option value="${_escHtml(f.id)}">${_escHtml(f.label)}</option>`).join("");
    sel.onchange = () => renderFactorQuintileChart(rep, sel.value);
    renderFactorQuintileChart(rep, sel.value || rep.factors[0]?.id);
  }
  if ($("ck-flab-sliders")) {
    const dw = rep.default_weights || {};
    $("ck-flab-sliders").innerHTML = rep.factors.map((f) => {
      const shortLbl = String(f.label || f.id).replace(/^SEC PIT\s+/, "").replace(/\s*\([^)]*\)/g, "").replace(/\s+Ratio$/, "");
      return `
      <label class="field-box" style="padding:4px 6px;">
        <span style="font-size:10px;">${_escHtml(shortLbl)}: <strong id="lbl-fw-${_escHtml(f.id)}">${Number(dw[f.id] ?? 0).toFixed(2)}</strong></span>
        <input type="range" class="flab-wt-slider" data-fid="${_escHtml(f.id)}" min="-0.3" max="0.5" step="0.05" value="${dw[f.id] ?? 0}" />
      </label>
    `;
    }).join("");
    document.querySelectorAll(".flab-wt-slider").forEach((el) => {
      el.addEventListener("input", () => {
        const lbl = $(`lbl-fw-${el.dataset.fid}`);
        if (lbl) lbl.textContent = Number(el.value).toFixed(2);
      });
    });
  }
  if (rep.default_combined) renderFactorCombined(rep.default_combined);
}

function renderFactorQuintileChart(rep, fid) {
  const qs = (rep.quintile_returns || {})[fid] || [];
  const ch = getOrCreateChart("chart-cockpit-factor-q");
  if (ch && qs.length) {
    ch.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11 } },
      grid: { left: 46, right: 14, top: 22, bottom: 26 },
      xAxis: { type: "category", data: ["Q1 (Low)", "Q2", "Q3", "Q4", "Q5 (High)"], axisLabel: { color: "#e2e8f0", fontSize: 10.5 } },
      yAxis: { type: "value", axisLabel: { color: "#94a3b8", fontSize: 10, formatter: (v) => `${v}%` }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [{ type: "bar", barMaxWidth: 42, data: qs.map((v, idx) => ({ value: v, itemStyle: { color: idx === 4 ? "#10b981" : (idx === 0 ? "#f43f5e" : "#38bdf8"), borderRadius: v >= 0 ? [4, 4, 0, 0] : [0, 0, 4, 4] } })) }],
    }, true);
    requestAnimationFrame(() => ch.resize());
  }
}

function renderFactorCombined(res) {
  if (!res || res.error) return;
  if ($("ck-flab-comb-note")) $("ck-flab-comb-note").textContent = res.summary_th || "";
  if ($("ck-flab-comb-kpis")) {
    $("ck-flab-comb-kpis").innerHTML = `
      <div class="kpi-card" style="padding:6px 8px;"><div class="kpi-label">Composite IC</div><div class="kpi-value text-emerald" style="font-size:15px;">${fmtSigned(res.composite_ic, 4)}</div></div>
      <div class="kpi-card" style="padding:6px 8px;"><div class="kpi-label">Composite IC-IR</div><div class="kpi-value text-cyan" style="font-size:15px;">${fmtSigned(res.composite_ic_ir, 2)}</div></div>
      <div class="kpi-card" style="padding:6px 8px;"><div class="kpi-label">Effective Factors</div><div class="kpi-value text-amber" style="font-size:15px;">${fmtNum(res.effective_factors, 2)}</div></div>
    `;
  }
  if ($("ck-flab-top10-table")) {
    $("ck-flab-top10-table").innerHTML = `
      <thead><tr><th>#</th><th>Ticker</th><th class="num">Composite Z</th></tr></thead>
      <tbody>${(res.top10 || []).map((r) => `<tr><td>${r.rank}</td><td><strong>${_escHtml(r.ticker)}</strong></td><td class="num text-emerald"><strong>${fmtSigned(r.score, 2)}</strong></td></tr>`).join("")}</tbody>
    `;
  }
}

$("btn-flab-combine")?.addEventListener("click", async () => {
  const weights_map = {};
  document.querySelectorAll(".flab-wt-slider").forEach((el) => {
    weights_map[el.dataset.fid] = Number(el.value);
  });
  try {
    const res = await apiFetch("/api/cockpit/expansion-calc", {
      method: "POST",
      body: JSON.stringify({ mode: "factor_combine", weights_map }),
    });
    renderFactorCombined(res);
  } catch (err) {
    showToast(`คำนวณ Composite Factor ไม่สำเร็จ: ${err.message}`);
  }
});

// --- D) System 10: Intraday 1H Alpha & Crypto Funding Carry ---
async function loadCockpitIntradayFunding() {
  try {
    const rep = await apiFetch("/api/cockpit/intraday-funding");
    STATE.cockpitIntradayFunding = rep;
    renderCockpitIntradayFunding(rep);
  } catch (_) {}
}

function renderCockpitIntradayFunding(rep) {
  if (!rep) return;
  const fl = rep.funding_lab || {};
  const ih = rep.intraday_1h || {};
  if ($("ck-intra-badge")) $("ck-intra-badge").textContent = `Funding ${fl.window_days || 0}d • 1H Corr ${ih.avg_corr_spy ?? 0}`;
  if ($("ck-intra-funding-table")) {
    $("ck-intra-funding-table").innerHTML = `
      <thead><tr><th>Perp</th><th class="num">APY%</th><th class="num">8h bps</th><th class="num">Pos%</th><th class="num">Sharpe</th><th class="num">MaxNeg</th></tr></thead>
      <tbody>${(fl.coin_stats || []).map((r) => `
        <tr><td><strong>${_escHtml(r.symbol)}</strong></td><td class="num text-emerald"><strong>${fmtSigned(r.apy_pct, 2, "%")}</strong></td><td class="num">${fmtSigned(r.mean_8h_bps, 2)}</td><td class="num">${fmtNum(r.pos_days_pct, 1, "%")}</td><td class="num">${fmtNum(r.sharpe, 2)}</td><td class="num">${r.max_neg_streak_d}d</td></tr>
      `).join("")}</tbody>
    `;
  }
  if (fl.default_sim) renderFundingCarry(fl.default_sim);
  if ($("ck-intra-1h-note")) $("ck-intra-1h-note").textContent = `${ih.source || ""} • |Corr vs SPY| เฉลี่ยเพียง ${ih.avg_corr_spy ?? 0} (กระจายความเสี่ยงออกจากกราฟ Day)`;
  if ($("ck-intra-1h-table")) {
    $("ck-intra-1h-table").innerHTML = `
      <thead><tr><th>Strategy</th><th>Asset</th><th class="num">Ret%</th><th class="num">Win%</th><th class="num">PF</th><th class="num">SR</th><th class="num">MDD</th><th class="num">Corr</th></tr></thead>
      <tbody>${(ih.results || []).map((r) => `
        <tr><td>${_escHtml(r.strategy)}</td><td><strong>${_escHtml(r.asset)}</strong></td><td class="num ${r.ret_pct >= 0 ? "text-emerald" : "text-rose"}"><strong>${fmtSigned(r.ret_pct, 2, "%")}</strong></td><td class="num">${fmtNum(r.win_pct, 1, "%")}</td><td class="num">${fmtNum(r.pf, 2)}</td><td class="num">${fmtNum(r.sharpe, 2)}</td><td class="num text-rose">${fmtNum(r.max_dd_pct, 1, "%")}</td><td class="num text-cyan">${fmtSigned(r.corr_spy, 2)}</td></tr>
      `).join("")}</tbody>
    `;
  }
}

function renderFundingCarry(res) {
  if (!res || res.error) return;
  if ($("ck-intra-fund-note")) $("ck-intra-fund-note").textContent = res.summary_th || "";
  const ch = getOrCreateChart("chart-cockpit-funding");
  if (ch && (res.dates || []).length) {
    ch.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 10.5 } },
      grid: { left: 52, right: 12, top: 18, bottom: 22 },
      xAxis: { type: "category", data: res.dates, axisLabel: { color: "#94a3b8", fontSize: 9.5 } },
      yAxis: { type: "value", scale: true, axisLabel: { color: "#94a3b8", fontSize: 9.5, formatter: (v) => `$${Math.round(v)}` }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [{ name: "Carry NAV ($)", type: "line", showSymbol: false, lineStyle: { color: "#f59e0b", width: 2.2 }, areaStyle: { color: "rgba(245,158,11,0.12)" }, data: res.nav }],
    }, true);
    requestAnimationFrame(() => ch.resize());
  }
}

$("btn-intra-fund-calc")?.addEventListener("click", async () => {
  try {
    const res = await apiFetch("/api/cockpit/expansion-calc", {
      method: "POST",
      body: JSON.stringify({
        mode: "funding_carry",
        capital_usd: Number($("intra-fund-cap")?.value ?? 10000),
        leverage: Number($("intra-fund-lev")?.value ?? 1.0),
        neg_stop_pct: Number($("intra-fund-stop")?.value ?? -0.03),
      }),
    });
    renderFundingCarry(res);
  } catch (err) {
    showToast(`จำลอง Funding Carry ไม่สำเร็จ: ${err.message}`);
  }
});

// --- E) System 11: Survivorship/Bankruptcy Stress & Weekly Quant Digest ---
async function loadCockpitSurvivorshipDigest() {
  try {
    const rep = await apiFetch("/api/cockpit/survivorship-digest");
    STATE.cockpitSurvDigest = rep;
    renderCockpitSurvivorshipDigest(rep);
  } catch (_) {}
}

function renderCockpitSurvivorshipDigest(rep) {
  if (!rep) return;
  const sa = rep.survivorship_audit || {};
  const rows = sa.rows || [];
  if ($("surv-strategy") && rows.length) {
    $("surv-strategy").innerHTML = rows.map((r) => `<option value="${_escHtml(r.id)}">${_escHtml(r.name)} (${_escHtml(r.grade)})</option>`).join("");
  }
  if ($("ck-surv-table")) {
    const vBadge = (v) => v === "SURVIVES" ? '<span class="ext-status-promoted">SURVIVES</span>' : (v === "WATCH" ? '<span class="ext-status-watch">WATCH</span>' : '<span class="badge" style="background:rgba(244,63,94,0.18);color:#fda4af;">FRAGILE</span>');
    $("ck-surv-table").innerHTML = `
      <thead><tr><th>กลยุทธ์</th><th class="num">Base</th><th class="num">Std (-90%)</th><th class="num">Sev (-95%)</th><th class="num">SR→Std</th><th>สถานะ</th></tr></thead>
      <tbody>${rows.map((r) => `
        <tr><td><strong>${_escHtml(r.name)}</strong></td><td class="num">${fmtNum(r.base_cagr_pct, 1, "%")}</td><td class="num text-amber">${fmtNum(r.std_cagr_pct, 1, "%")}</td><td class="num text-rose">${fmtNum(r.sev_cagr_pct, 1, "%")}</td><td class="num">${fmtNum(r.base_sharpe, 2)}→${fmtNum(r.std_sharpe, 2)}</td><td>${vBadge(r.verdict)}</td></tr>
      `).join("")}</tbody>
    `;
  }
  if (sa.default_sim) renderSurvivorshipSim(sa.default_sim);

  const dg = rep.weekly_digest || {};
  if ($("ck-digest-rebal-badge")) $("ck-digest-rebal-badge").textContent = `Rebalance: ${dg.next_rebalance_date || "-"} (${dg.days_to_rebalance ?? "-"}d)`;
  if ($("ck-digest-chips")) {
    $("ck-digest-chips").innerHTML = `
      <span class="badge badge-pass">คลัง ${dg.passed_strategies ?? 0}/${dg.total_strategies ?? 0}</span>
      <span class="badge ${dg.rebalance_alert ? "badge-ai" : "badge-branch"}">Rebal อีก ${dg.days_to_rebalance ?? "-"} วัน</span>
      <span class="badge" style="background:rgba(244,63,94,0.16);color:#fda4af;">Decay RED: ${dg.red_decay_count ?? 0}</span>
      <span class="badge badge-branch">Feeds: ${dg.feeds_online ?? 0}/${dg.feeds_total ?? 0}</span>
      <span class="badge badge-branch">Earnings 7d: ${dg.earnings_warnings_count ?? 0}</span>
    `;
  }
  if ($("ck-digest-preview")) $("ck-digest-preview").textContent = dg.digest_text || "";
}

function renderSurvivorshipSim(res) {
  if (!res) return;
  if ($("ck-surv-note")) $("ck-surv-note").textContent = res.summary_th || "";
  if ($("ck-surv-kpis")) {
    $("ck-surv-kpis").innerHTML = `
      <div class="kpi-card" style="padding:6px 8px;"><div class="kpi-label">Base → Stress CAGR</div><div class="kpi-value text-amber" style="font-size:14px;">${fmtNum(res.base_cagr_pct, 1, "%")} → ${fmtNum(res.stressed_cagr_p50_pct, 1, "%")}</div></div>
      <div class="kpi-card" style="padding:6px 8px;"><div class="kpi-label">Drag ต่อปี</div><div class="kpi-value text-rose" style="font-size:14px;">${fmtSigned(res.annual_drag_pct, 2, "%")}</div></div>
      <div class="kpi-card" style="padding:6px 8px;"><div class="kpi-label">Stressed SR / MDD95</div><div class="kpi-value text-cyan" style="font-size:14px;">${fmtNum(res.stressed_sharpe_p50, 2)} / ${fmtNum(res.stressed_mdd_p95_pct, 1, "%")}</div></div>
      <div class="kpi-card" style="padding:6px 8px;"><div class="kpi-label">Verdict</div><div class="kpi-value text-emerald" style="font-size:13px;">${_escHtml(res.verdict || "-")}</div></div>
    `;
  }
}

$("btn-surv-stress-calc")?.addEventListener("click", async () => {
  try {
    const res = await apiFetch("/api/cockpit/expansion-calc", {
      method: "POST",
      body: JSON.stringify({
        mode: "survivorship",
        strategy_id: $("surv-strategy")?.value || "",
        annual_bankruptcy_pct: Number($("surv-bank-pct")?.value ?? 2.0),
        delist_loss_pct: Number($("surv-loss-pct")?.value ?? -90),
        haircut_bps: Number($("surv-haircut-bps")?.value ?? 100),
      }),
    });
    renderSurvivorshipSim(res);
  } catch (err) {
    showToast(`ทดสอบ Survivorship ไม่สำเร็จ: ${err.message}`);
  }
});

$("btn-digest-copy")?.addEventListener("click", () => {
  const txt = $("ck-digest-preview")?.textContent || "";
  if (txt && navigator.clipboard) {
    navigator.clipboard.writeText(txt).then(() => showToast("คัดลอก Weekly Quant Digest แล้ว"));
  }
});

$("btn-digest-send")?.addEventListener("click", async () => {
  try {
    const txt = $("ck-digest-preview")?.textContent || "";
    const res = await apiFetch("/api/cockpit/weekly-digest/send", {
      method: "POST",
      body: JSON.stringify({ digest_text: txt }),
    });
    showToast(res.dispatched ? "ส่ง Weekly Digest เรียบร้อย!" : (res.reason || "ยังไม่ได้ตั้งค่า Webhook"));
  } catch (err) {
    showToast(`ส่ง Digest ไม่สำเร็จ: ${err.message}`);
  }
});

// ===========================================================================
// System 12: AI Trading Desk (5-in-1 from @wavaai.feeds 16-Repo Stack)
// ===========================================================================
async function loadCockpitAiDesk(force = false) {
  try {
    const rep = await apiFetch(force ? "/api/cockpit/ai-desk?refresh=1" : "/api/cockpit/ai-desk");
    STATE.cockpitAiDesk = rep;
    if (STATE.fqErrors) delete STATE.fqErrors.ai_desk;
    renderCockpitAiDesk(rep);
    if (_cockpitConsensusSettled) renderCockpitConsensus();
  } catch (err) {
    if (STATE.fqErrors) STATE.fqErrors.ai_desk = err?.message || "Load failed";
    if ($("aidesk-status-badge")) $("aidesk-status-badge").textContent = "ERROR";
    if (_cockpitConsensusSettled) renderCockpitConsensus();
    if (force) showToast(`รีเฟรช AI Desk ไม่สำเร็จ: ${err?.message || "Network error"}`);
  }
}

function _stopAiDesk3dSpin() {
  STATE.aiDesk3dSpin = false;
  if (STATE.aiDesk3dRaf) {
    cancelAnimationFrame(STATE.aiDesk3dRaf);
    STATE.aiDesk3dRaf = null;
  }
  const sb = $("btn-ad-iv3d-spin");
  if (sb) {
    sb.classList.remove("btn-primary");
    sb.classList.add("btn-outline");
    sb.textContent = "🔄 หมุนอัตโนมัติ";
  }
}

function _syncAiDeskSubTabs() {
  const tab = STATE.aiDeskSubTab || "committee";
  document.querySelectorAll("#aidesk-subtabs button").forEach((b) => {
    b.classList.toggle("active", b.dataset.adtab === tab);
  });
  $("aidesk-pane-committee")?.classList.toggle("hidden", tab !== "committee");
  $("aidesk-pane-forecast")?.classList.toggle("hidden", tab !== "forecast");
  $("aidesk-pane-orderflow")?.classList.toggle("hidden", tab !== "orderflow");
  $("aidesk-pane-options")?.classList.toggle("hidden", tab !== "options");
  if (tab !== "options") {
    _stopAiDesk3dSpin();
  } else if (STATE.aiDeskOptMode === "3d") {
    requestAnimationFrame(() => renderAiDeskIv3d());
  }
}

function _adActionBadge(act) {
  if (act === "LONG") return `<span class="badge badge-pass" style="font-size:10px;">LONG</span>`;
  if (act === "SHORT") return `<span class="badge badge-fail" style="font-size:10px;">SHORT</span>`;
  return `<span class="badge badge-rescue" style="font-size:10px;">WAIT</span>`;
}

function renderCockpitAiDesk(rep) {
  if (!rep || !rep.assets) return;
  const order = rep.asset_order || Object.keys(rep.assets);
  if (!rep.assets[STATE.aiDeskSymbol] && order.length) STATE.aiDeskSymbol = order[0];
  if ($("aidesk-status-badge")) {
    const liveOf = Object.values(rep.order_flow || {}).filter((x) => x.status === "LIVE").length;
    const liveOpt = Object.values(rep.deribit_options || {}).filter((x) => x.status === "LIVE").length;
    const optPart = (rep.deribit_options_currencies || []).length ? ` • ${liveOpt}/${rep.deribit_options_currencies.length} Opt LIVE` : "";
    $("aidesk-status-badge").textContent = `OHLC ${rep.as_of_date || "-"} • ${liveOf}/${(rep.order_flow_symbols || []).length} OF LIVE${optPart}`;
  }

  if ($("aidesk-scanner-cards")) {
    $("aidesk-scanner-cards").innerHTML = order.map((sym) => {
      const a = rep.assets[sym];
      const fv = a?.committee?.final_verdict || {};
      const sel = sym === STATE.aiDeskSymbol;
      const chgCls = (a.chg_1d_pct ?? 0) >= 0 ? "text-emerald" : "text-rose";
      return `
        <button type="button" class="kpi-card ad-scan-card" data-adsym="${_escHtml(sym)}" style="text-align:left;cursor:pointer;padding:9px 11px;border-color:${sel ? "rgba(168,85,247,0.85)" : "var(--border)"};background:${sel ? "rgba(168,85,247,0.14)" : ""};">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:4px;">
            <strong style="font-size:12.5px;color:#f8fafc;">${_escHtml(sym)}</strong>
            ${_adActionBadge(fv.action)}
          </div>
          <div style="font-family:var(--font-mono);font-size:14.5px;font-weight:700;margin:4px 0 2px;color:#e2e8f0;">
            ${Number(a.last_price).toLocaleString(undefined, { maximumFractionDigits: a.decimals ?? 2 })}
            <span class="${chgCls}" style="font-size:10.5px;">${fmtSigned(a.chg_1d_pct, 2, "%")}</span>
          </div>
          <div style="font-size:10.5px;color:var(--text-muted);">
            Score <strong class="text-cyan">${fv.setup_score ?? "-"}/100</strong> • SMC ${a.smc?.bias || "-"} • ${fmtNum(a.size_mult, 2, "x")}
          </div>
        </button>
      `;
    }).join("");
    $("aidesk-scanner-cards").querySelectorAll(".ad-scan-card").forEach((card) => {
      card.addEventListener("click", () => {
        STATE.aiDeskSymbol = card.dataset.adsym;
        renderCockpitAiDesk(STATE.cockpitAiDesk);
      });
    });
  }

  const asset = rep.assets[STATE.aiDeskSymbol];
  if (asset) {
    renderAiDeskCommitteeAndSmc(asset);
    _fillAiDeskReplayInputs(asset);
    renderAiDeskForecast(asset.default_replay, asset);
  }
  const ofSyms = rep.order_flow_symbols || Object.keys(rep.order_flow || {});
  if (ofSyms.length) {
    if (!ofSyms.includes(STATE.aiDeskOfSym)) STATE.aiDeskOfSym = ofSyms[0];
    renderAiDeskOrderFlow(STATE.aiDeskOfSym);
  }
  const optCcys = rep.deribit_options_currencies || Object.keys(rep.deribit_options || {});
  if (optCcys.length) {
    if (!optCcys.includes(STATE.aiDeskOptCcy)) STATE.aiDeskOptCcy = optCcys[0];
    renderAiDeskOptions(STATE.aiDeskOptCcy);
  }
  _syncAiDeskSubTabs();
  requestAnimationFrame(() => resizeVisibleCharts());
}

function renderAiDeskCommitteeAndSmc(asset) {
  const c = asset.committee || {};
  const bull = c.bull_analyst || {};
  const bear = c.bear_analyst || {};
  const risk = c.risk_officer || {};
  const fv = c.final_verdict || {};
  const smc = asset.smc || {};
  const dec = asset.decimals ?? 2;

  if ($("aidesk-smc-title")) $("aidesk-smc-title").textContent = `📊 ${asset.symbol} Daily Candles + ICT SMC Structure`;
  if ($("aidesk-smc-bias")) $("aidesk-smc-bias").textContent = `SMC: ${smc.bias || "-"} • ${(smc.active_fvgs || []).length} Open FVGs`;

  if ($("aidesk-committee-box")) {
    $("aidesk-committee-box").innerHTML = `
      <div class="panel-header-mini" style="margin-bottom:8px;">
        <h4>🏛️ 4-Agent Quant Committee Debate (${_escHtml(asset.symbol)})</h4>
        ${_adActionBadge(fv.action)}
      </div>
      <div class="regen-rec-banner" style="margin-bottom:10px;border-color:rgba(168,85,247,0.45);">
        <strong>⚖️ Final Verdict:</strong> ${_escHtml(fv.headline_th || "-")}
        <div style="font-family:var(--font-mono);font-size:11.5px;margin-top:6px;display:flex;gap:10px;flex-wrap:wrap;">
          <span>Entry: <strong>${Number(fv.entry).toFixed(dec)}</strong></span>
          <span class="text-rose">Stop: <strong>${Number(fv.stop).toFixed(dec)}</strong></span>
          <span class="text-emerald">T1 (1.5R): <strong>${Number(fv.t1).toFixed(dec)}</strong></span>
          <span class="text-cyan">T2 (3.0R): <strong>${Number(fv.t2).toFixed(dec)}</strong></span>
        </div>
      </div>
      <div style="display:grid;gap:8px;">
        <div class="regen-item-card" style="border-left:3px solid #10b981;">
          <div style="display:flex;justify-content:space-between;"><strong>🐂 Bull Analyst</strong><span class="text-emerald" style="font-family:var(--font-mono);font-size:11.5px;">${bull.score ?? 0}/100 (${_escHtml(bull.stance || "-")})</span></div>
          <ul style="margin:4px 0 0 16px;padding:0;font-size:11.5px;color:#cbd5e1;">${(bull.points_th || []).map((p) => `<li>${_escHtml(p)}</li>`).join("")}</ul>
        </div>
        <div class="regen-item-card" style="border-left:3px solid #f43f5e;">
          <div style="display:flex;justify-content:space-between;"><strong>🐻 Bear Analyst</strong><span class="text-rose" style="font-family:var(--font-mono);font-size:11.5px;">${bear.score ?? 0}/100 (${_escHtml(bear.stance || "-")})</span></div>
          <ul style="margin:4px 0 0 16px;padding:0;font-size:11.5px;color:#cbd5e1;">${(bear.points_th || []).map((p) => `<li>${_escHtml(p)}</li>`).join("")}</ul>
        </div>
        <div class="regen-item-card" style="border-left:3px solid #38bdf8;">
          <div style="display:flex;justify-content:space-between;"><strong>🛡️ Vol-Forecast Risk Officer</strong><span class="text-cyan" style="font-family:var(--font-mono);font-size:11.5px;">Size ${fmtNum(risk.size_mult, 2, "x")} • Vol ${fmtNum(risk.forecast_vol_pct, 1, "%")}</span></div>
          <div style="font-size:11.5px;color:#cbd5e1;margin-top:4px;">${_escHtml(risk.verdict_th || "-")}</div>
        </div>
        ${asset.options_guard ? (() => {
          const og = asset.options_guard;
          const regCol = og.regime === "PANIC_BACKWARDATION" ? "#f43f5e" : (og.regime === "ELEVATED_FEAR" ? "#f59e0b" : "#10b981");
          return `
        <div class="regen-item-card" id="aidesk-btc-options-guard-card" style="border-left:3px solid ${regCol};background:rgba(15,23,42,0.75);">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap;">
            <strong>🎯 Deribit Options Risk Guard (${_escHtml(og.currency || "BTC")})</strong>
            <span style="font-family:var(--font-mono);font-size:11px;color:${regCol};">${_escHtml(og.regime || "-")} • Opt ${fmtNum(og.options_size_mult, 2, "x")} → Eff ${fmtNum(og.effective_size_mult, 2, "x")}</span>
          </div>
          <div style="font-family:var(--font-mono);font-size:10.8px;color:#e2e8f0;margin-top:5px;display:flex;gap:10px;flex-wrap:wrap;">
            <span>ATM 1M: <strong>${fmtNum(og.atm_iv_1m, 1, "%")}</strong> vs RV ${fmtNum(og.rv_30d_pct, 1, "%")}</span>
            <span>25d Skew: <strong class="${(og.skew_25d_1m ?? 0) < -5 ? "text-rose" : "text-cyan"}">${fmtSigned(og.skew_25d_1m, 2, "%")}</strong></span>
            <span>Term: <strong>${_escHtml(og.term_regime || "-")}</strong> (${fmtSigned(og.term_3m_minus_1w, 1, "%")})</span>
            <span>Max Pain 1W: <strong>${og.weekly_max_pain != null ? Number(og.weekly_max_pain).toLocaleString() : "-"}</strong> (${fmtSigned(og.weekly_max_pain_dist_pct, 1, "%")})</span>
          </div>
          <div style="margin-top:6px;">
            <button type="button" class="btn btn-outline btn-xs" id="btn-ad-jump-options">เปิดแท็บ Deribit Options Guard →</button>
          </div>
        </div>`;
        })() : ""}
      </div>
      <div style="margin-top:10px;display:grid;grid-template-columns:repeat(4,1fr);gap:6px;font-size:11px;text-align:center;">
        <div class="sim-metric-box"><div class="mini-metric-label">Setup Score</div><div class="mini-metric-val text-cyan">${fv.setup_score ?? "-"}/100</div></div>
        <div class="sim-metric-box"><div class="mini-metric-label">Confluence</div><div class="mini-metric-val text-emerald">${fv.confluence ?? 0}/5</div></div>
        <div class="sim-metric-box"><div class="mini-metric-label">RSI(14)</div><div class="mini-metric-val">${fmtNum(asset.rsi14, 1)}</div></div>
        <div class="sim-metric-box"><div class="mini-metric-label">ADX(14)</div><div class="mini-metric-val">${fmtNum(asset.adx14, 1)}</div></div>
      </div>
    `;
  }

  // SMC Table
  const sRows = smc.table_rows || [];
  if ($("aidesk-smc-table")) {
    $("aidesk-smc-table").innerHTML = sRows.length ? `
      <thead><tr><th>วันที่</th><th>โครงสร้าง / โซน</th><th>ฝั่ง</th><th class="num">ระดับราคา</th><th>สถานะ</th></tr></thead>
      <tbody>${sRows.map((r) => `
        <tr>
          <td class="num" style="font-size:10.5px;">${_escHtml(r.date)}</td>
          <td><strong>${_escHtml(r.type)}</strong></td>
          <td class="${r.dir === "BULL" ? "text-emerald" : "text-rose"}">${_escHtml(r.dir)}</td>
          <td class="num" style="font-family:var(--font-mono);font-size:10.5px;">${_escHtml(r.zone)}</td>
          <td><span class="badge badge-branch" style="font-size:9px;">${_escHtml(r.status)}</span></td>
        </tr>
      `).join("")}</tbody>
    ` : `<tbody><tr><td style="text-align:center;color:var(--text-dim);padding:12px;">ไม่พบโซน SMC ล่าสุด</td></tr></tbody>`;
  }

  // Candlestick + EMA50/200 + Entry/Stop/T1/T2 + FVG markAreas
  const ch = getOrCreateChart("chart-aidesk-smc");
  const ct = asset.chart || {};
  if (ch && (ct.dates || []).length) {
    const fvgAreas = (smc.active_fvgs || []).slice(-3).map((f) => ([
      { yAxis: f.low, itemStyle: { color: f.dir === "BULL" ? "rgba(16,185,129,0.12)" : "rgba(244,63,94,0.12)" } },
      { yAxis: f.high },
    ]));
    const markLines = [
      { yAxis: fv.entry, name: "Entry", lineStyle: { color: "#e2e8f0", type: "dashed", width: 1.2 }, label: { formatter: `Entry ${Number(fv.entry).toFixed(dec)}`, color: "#e2e8f0", fontSize: 9.5 } },
      { yAxis: fv.stop, name: "Stop", lineStyle: { color: "#f43f5e", type: "dashed", width: 1.2 }, label: { formatter: `SL ${Number(fv.stop).toFixed(dec)}`, color: "#fb7185", fontSize: 9.5 } },
      { yAxis: fv.t1, name: "T1", lineStyle: { color: "#10b981", type: "dotted", width: 1.2 }, label: { formatter: `T1 ${Number(fv.t1).toFixed(dec)}`, color: "#34d399", fontSize: 9.5 } },
    ];
    ch.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", axisPointer: { type: "cross" }, backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 10.5 } },
      legend: { data: [asset.symbol, "EMA50", "EMA200"], textStyle: { color: "#cbd5e1", fontSize: 10 }, top: 0 },
      grid: { left: 56, right: 64, top: 28, bottom: 26 },
      xAxis: { type: "category", data: ct.dates, axisLabel: { color: "#94a3b8", fontSize: 9.5 }, boundaryGap: true },
      yAxis: { type: "value", scale: true, axisLabel: { color: "#94a3b8", fontSize: 9.5 }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [
        {
          name: asset.symbol,
          type: "candlestick",
          data: ct.ohlc,
          itemStyle: { color: "#10b981", color0: "#f43f5e", borderColor: "#10b981", borderColor0: "#f43f5e" },
          markArea: { silent: true, data: fvgAreas },
          markLine: { symbol: "none", silent: true, data: markLines },
        },
        { name: "EMA50", type: "line", showSymbol: false, lineStyle: { color: "#38bdf8", width: 1.4 }, data: ct.ema50 },
        { name: "EMA200", type: "line", showSymbol: false, lineStyle: { color: "#f59e0b", width: 1.4, type: "dashed" }, data: ct.ema200 },
      ],
    }, true);
  }
}

function _fillAiDeskReplayInputs(asset) {
  const fv = asset?.committee?.final_verdict || {};
  if ($("ad-rp-side")) $("ad-rp-side").value = fv.pref_side || "LONG";
  if ($("ad-rp-entry")) $("ad-rp-entry").value = fv.entry ?? asset.last_price ?? "";
  if ($("ad-rp-stop")) $("ad-rp-stop").value = fv.stop ?? "";
  if ($("ad-rp-t1")) $("ad-rp-t1").value = fv.t1 ?? "";
  if ($("ad-rp-t2")) $("ad-rp-t2").value = fv.t2 ?? "";
}

function renderAiDeskForecast(res, asset) {
  if (!res || res.error) return;
  if ($("aidesk-forecast-title")) $("aidesk-forecast-title").textContent = `🔮 ${res.symbol} — ${res.n_paths} Forecast Paths (${res.horizon_days} วัน, ${res.side})`;
  if ($("aidesk-forecast-verdict")) $("aidesk-forecast-verdict").textContent = res.verdict || "-";
  if ($("aidesk-forecast-note")) $("aidesk-forecast-note").textContent = res.summary_th || "";
  if ($("aidesk-forecast-kpis")) {
    const evCls = (res.expected_r ?? 0) >= 0.15 ? "text-emerald" : ((res.expected_r ?? 0) >= 0 ? "text-amber" : "text-rose");
    $("aidesk-forecast-kpis").innerHTML = `
      <div class="kpi-card"><div class="kpi-label">P(Up) / P(Down)</div><div class="kpi-value text-cyan" style="font-size:16px;">${fmtNum(res.p_up_pct, 1, "%")} / ${fmtNum(res.p_down_pct, 1, "%")}</div><div class="kpi-sub">Median P50: ${fmtSigned(res.median_chg_pct, 2, "%")}</div></div>
      <div class="kpi-card"><div class="kpi-label">Hit T1 / Hit T2</div><div class="kpi-value text-emerald" style="font-size:16px;">${fmtNum(res.hit_t1_pct, 1, "%")} / ${fmtNum(res.hit_t2_pct, 1, "%")}</div><div class="kpi-sub">Win Rate ${fmtNum(res.win_rate_pct, 1, "%")}</div></div>
      <div class="kpi-card"><div class="kpi-label">Hit Stop / Time-Exit</div><div class="kpi-value text-rose" style="font-size:16px;">${fmtNum(res.hit_stop_pct, 1, "%")} / ${fmtNum(res.time_exit_pct, 1, "%")}</div><div class="kpi-sub">R:R T1=${res.rr_t1} / T2=${res.rr_t2}</div></div>
      <div class="kpi-card"><div class="kpi-label">Expected R (Pre-Trade)</div><div class="kpi-value ${evCls}" style="font-size:17px;">${fmtSigned(res.expected_r, 2, "R")}</div><div class="kpi-sub">${_escHtml(res.verdict || "-")}</div></div>
    `;
  }
  const ch = getOrCreateChart("chart-aidesk-forecast");
  if (!ch || !(res.labels || []).length) return;
  const dec = asset?.decimals ?? 2;
  const series = (res.sample_paths || []).map((pts) => ({
    type: "line",
    showSymbol: false,
    silent: true,
    lineStyle: { color: "rgba(148,163,184,0.18)", width: 1 },
    data: pts,
  }));
  series.push(
    { name: "P90", type: "line", showSymbol: false, lineStyle: { color: "#38bdf8", width: 1.6, type: "dashed" }, data: res.p90 },
    { name: "P75", type: "line", showSymbol: false, lineStyle: { color: "rgba(56,189,248,0.55)", width: 1 }, data: res.p75 },
    {
      name: "P50 (Median)", type: "line", showSymbol: false,
      lineStyle: { color: "#a855f7", width: 2.5 },
      data: res.p50,
      markLine: {
        symbol: "none", silent: true,
        data: [
          { yAxis: res.entry_px, lineStyle: { color: "#e2e8f0", type: "dashed" }, label: { formatter: `Entry ${Number(res.entry_px).toFixed(dec)}`, color: "#e2e8f0", fontSize: 9.5 } },
          { yAxis: res.stop_px, lineStyle: { color: "#f43f5e", type: "dashed" }, label: { formatter: `SL ${Number(res.stop_px).toFixed(dec)}`, color: "#fb7185", fontSize: 9.5 } },
          { yAxis: res.t1_px, lineStyle: { color: "#10b981", type: "dotted" }, label: { formatter: `T1 ${Number(res.t1_px).toFixed(dec)}`, color: "#34d399", fontSize: 9.5 } },
          { yAxis: res.t2_px, lineStyle: { color: "#38bdf8", type: "dotted" }, label: { formatter: `T2 ${Number(res.t2_px).toFixed(dec)}`, color: "#7dd3fc", fontSize: 9.5 } },
        ],
      },
    },
    { name: "P25", type: "line", showSymbol: false, lineStyle: { color: "rgba(244,63,94,0.5)", width: 1 }, data: res.p25 },
    { name: "P10", type: "line", showSymbol: false, lineStyle: { color: "#f43f5e", width: 1.6, type: "dashed" }, data: res.p10 },
  );
  ch.setOption({
    backgroundColor: "transparent",
    tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 10.5 } },
    legend: { data: ["P90", "P50 (Median)", "P10"], textStyle: { color: "#cbd5e1", fontSize: 10 }, top: 0 },
    grid: { left: 56, right: 64, top: 28, bottom: 24 },
    xAxis: { type: "category", data: res.labels, axisLabel: { color: "#94a3b8", fontSize: 9.5 } },
    yAxis: { type: "value", scale: true, axisLabel: { color: "#94a3b8", fontSize: 9.5 }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
    series,
  }, true);
}

async function runAiDeskReplay() {
  const btn = $("btn-ad-replay-run");
  if (btn) { btn.disabled = true; btn.textContent = "⏳ กำลังจำลอง..."; }
  try {
    const res = await apiFetch("/api/cockpit/ai-desk/replay", {
      method: "POST",
      body: JSON.stringify({
        symbol: STATE.aiDeskSymbol,
        side: $("ad-rp-side")?.value || "LONG",
        horizon_days: Number($("ad-rp-horizon")?.value || 20),
        entry_px: Number($("ad-rp-entry")?.value || 0),
        stop_px: Number($("ad-rp-stop")?.value || 0),
        t1_px: Number($("ad-rp-t1")?.value || 0),
        t2_px: Number($("ad-rp-t2")?.value || 0),
        n_paths: 1000,
      }),
    });
    if (res.error) {
      showToast(`Replay error: ${res.error}`);
      return;
    }
    renderAiDeskForecast(res, STATE.cockpitAiDesk?.assets?.[STATE.aiDeskSymbol]);
  } catch (err) {
    showToast(`จำลอง 1,000 เส้นทางไม่สำเร็จ: ${err.message}`);
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = "🔮 จำลอง 1,000 เส้นทาง"; }
  }
}

function renderAiDeskOrderFlow(sym) {
  const rep = STATE.cockpitAiDesk;
  if (!rep || !rep.order_flow) return;
  const syms = rep.order_flow_symbols || Object.keys(rep.order_flow);
  if ($("aidesk-of-chips")) {
    $("aidesk-of-chips").innerHTML = syms.map((s) => {
      const st = rep.order_flow[s]?.status === "LIVE" ? "🟢" : "⚪";
      return `<button type="button" class="topic-chip ad-of-chip ${s === sym ? "active" : ""}" data-ofsym="${_escHtml(s)}">${st} ${_escHtml(s)}</button>`;
    }).join("");
    $("aidesk-of-chips").querySelectorAll(".ad-of-chip").forEach((b) => {
      b.addEventListener("click", () => {
        STATE.aiDeskOfSym = b.dataset.ofsym;
        renderAiDeskOrderFlow(STATE.aiDeskOfSym);
      });
    });
  }
  const d = rep.order_flow[sym];
  if (!d || d.status !== "LIVE") {
    if ($("aidesk-of-kpis")) $("aidesk-of-kpis").innerHTML = `<div class="kpi-card"><div class="kpi-label">${_escHtml(sym)}</div><div class="kpi-value text-rose">OFFLINE</div><div class="kpi-sub">${_escHtml(d?.error || "No data")}</div></div>`;
    return;
  }
  if ($("aidesk-of-src")) $("aidesk-of-src").textContent = d.source || "Binance";
  if ($("aidesk-of-verdict")) $("aidesk-of-verdict").textContent = d.flow_verdict || "-";
  const bw = d.top_bid_wall || {};
  const aw = d.top_ask_wall || {};
  if ($("aidesk-of-kpis")) {
    const imbCls = (d.imbalance_pct ?? 0) >= 0 ? "text-emerald" : "text-rose";
    const dCls = (d.delta_24h_musd ?? 0) >= 0 ? "text-emerald" : "text-rose";
    $("aidesk-of-kpis").innerHTML = `
      <div class="kpi-card"><div class="kpi-label">Mid Price / Imbalance</div><div class="kpi-value ${imbCls}" style="font-size:15.5px;">$${Number(d.mid_price).toLocaleString()} (${fmtSigned(d.imbalance_pct, 1, "%")})</div><div class="kpi-sub">Bid $${(d.bid_liq_usd / 1e6).toFixed(2)}M vs Ask $${(d.ask_liq_usd / 1e6).toFixed(2)}M</div></div>
      <div class="kpi-card"><div class="kpi-label">Biggest Bid / Ask Wall</div><div class="kpi-value text-cyan" style="font-size:13.5px;">${bw.price ? `$${Number(bw.price).toLocaleString()}` : "-"} / ${aw.price ? `$${Number(aw.price).toLocaleString()}` : "-"}</div><div class="kpi-sub">Bid $${((bw.usd || 0) / 1e3).toFixed(0)}K • Ask $${((aw.usd || 0) / 1e3).toFixed(0)}K</div></div>
      <div class="kpi-card"><div class="kpi-label">24h Net Taker Delta</div><div class="kpi-value ${dCls}" style="font-size:16px;">${(d.delta_24h_musd ?? 0) >= 0 ? "+" : "-"}$${Math.abs(Number(d.delta_24h_musd ?? 0)).toFixed(2)}M</div><div class="kpi-sub">Verdict: ${_escHtml(d.flow_verdict)}</div></div>
      <div class="kpi-card"><div class="kpi-label">Open Interest (USD)</div><div class="kpi-value text-amber" style="font-size:16px;">${d.oi_usd != null ? `$${(d.oi_usd / 1e9).toFixed(2)}B` : "Spot N/A"}</div><div class="kpi-sub">${d.oi_coin != null ? `${Number(d.oi_coin).toLocaleString()} coins` : "No Perp OI"}</div></div>
    `;
  }
  if ($("aidesk-walls-table")) {
    $("aidesk-walls-table").innerHTML = `
      <thead><tr><th>ฝั่ง</th><th class="num">ราคา</th><th class="num">ขนาด</th><th class="num">มูลค่า ($)</th><th class="num">ห่าง%</th></tr></thead>
      <tbody>${(d.walls || []).map((w) => `
        <tr>
          <td class="${w.side === "BID" ? "text-emerald" : "text-rose"}"><strong>${w.side}</strong></td>
          <td class="num" style="font-family:var(--font-mono);">$${Number(w.price).toLocaleString()}</td>
          <td class="num">${w.qty}</td>
          <td class="num">$${(Number(w.usd) / 1e3).toFixed(0)}K</td>
          <td class="num">${fmtSigned(w.dist_pct, 3, "%")}</td>
        </tr>
      `).join("")}</tbody>
    `;
  }
  const chDepth = getOrCreateChart("chart-aidesk-depth");
  const dp = d.depth_profile || [];
  if (chDepth && dp.length) {
    chDepth.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 10.5 } },
      legend: { data: ["Bid Wall ($K)", "Ask Wall ($K)"], textStyle: { color: "#cbd5e1", fontSize: 10 }, top: 0 },
      grid: { left: 48, right: 12, top: 28, bottom: 26 },
      xAxis: { type: "category", data: dp.map((x) => x.px), axisLabel: { color: "#94a3b8", fontSize: 9, rotate: 30 } },
      yAxis: { type: "value", axisLabel: { color: "#94a3b8", fontSize: 9.5, formatter: (v) => `$${v}K` }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [
        { name: "Bid Wall ($K)", type: "bar", stack: "d", itemStyle: { color: "#10b981" }, data: dp.map((x) => x.bid) },
        { name: "Ask Wall ($K)", type: "bar", stack: "d", itemStyle: { color: "#f43f5e" }, data: dp.map((x) => x.ask) },
      ],
    }, true);
  }
  const chCvd = getOrCreateChart("chart-aidesk-cvd");
  if (chCvd && (d.klines_dates || []).length) {
    chCvd.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 10.5 } },
      legend: { data: ["1H Delta ($M)", "CVD ($M)"], textStyle: { color: "#cbd5e1", fontSize: 10 }, top: 0 },
      grid: { left: 46, right: 46, top: 28, bottom: 26 },
      xAxis: { type: "category", data: d.klines_dates, axisLabel: { color: "#94a3b8", fontSize: 9 } },
      yAxis: [
        { type: "value", axisLabel: { color: "#94a3b8", fontSize: 9.5, formatter: (v) => `${v}M` }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
        { type: "value", axisLabel: { color: "#38bdf8", fontSize: 9.5, formatter: (v) => `${v}M` }, splitLine: { show: false } },
      ],
      series: [
        { name: "1H Delta ($M)", type: "bar", data: (d.delta_musd || []).map((v) => ({ value: v, itemStyle: { color: v >= 0 ? "rgba(16,185,129,0.75)" : "rgba(244,63,94,0.75)" } })) },
        { name: "CVD ($M)", type: "line", yAxisIndex: 1, showSymbol: false, lineStyle: { color: "#38bdf8", width: 2.2 }, data: d.cvd_musd || [] },
      ],
    }, true);
  }
  requestAnimationFrame(() => resizeVisibleCharts());
}

$("aidesk-subtabs")?.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-adtab]");
  if (!btn) return;
  STATE.aiDeskSubTab = btn.dataset.adtab;
  _syncAiDeskSubTabs();
  requestAnimationFrame(() => resizeVisibleCharts());
});
$("btn-aidesk-refresh")?.addEventListener("click", async () => {
  const btn = $("btn-aidesk-refresh");
  if (btn) { btn.disabled = true; btn.textContent = "⏳ กำลังดึงข้อมูลสด..."; }
  await loadCockpitAiDesk(true);
  if (btn) { btn.disabled = false; btn.textContent = "🔄 รีเฟรช Order Flow สด"; }
  showToast("อัปเดต AI Trading Desk & Binance Order Flow สดเรียบร้อย");
});
$("btn-ad-replay-run")?.addEventListener("click", runAiDeskReplay);

// ---------------------------------------------------------------------------
// System 12 Sub-Tab 4: Deribit Options Risk Guard (2D ECharts + 3D IV Surface)
// ---------------------------------------------------------------------------
function _ivColorRamp(t) {
  const c = Math.max(0, Math.min(1, t));
  const stops = [
    [0.0, [30, 58, 138]],    // deep indigo/blue (low IV)
    [0.25, [14, 165, 233]],  // cyan
    [0.5, [16, 185, 129]],   // emerald
    [0.75, [245, 158, 11]],  // amber
    [1.0, [244, 63, 94]],    // rose/magenta (high IV)
  ];
  for (let i = 0; i < stops.length - 1; i++) {
    const [t0, c0] = stops[i];
    const [t1, c1] = stops[i + 1];
    if (c >= t0 && c <= t1) {
      const f = (c - t0) / Math.max(1e-6, t1 - t0);
      const r = Math.round(c0[0] + f * (c1[0] - c0[0]));
      const g = Math.round(c0[1] + f * (c1[1] - c0[1]));
      const b = Math.round(c0[2] + f * (c1[2] - c0[2]));
      return `rgb(${r},${g},${b})`;
    }
  }
  return "rgb(244,63,94)";
}

function _renderAiDeskMaxPainChart(d, expKey) {
  const prof = (d.max_pain_profiles || {})[expKey];
  if (!prof) return;
  if ($("aidesk-opt-mp-chip")) {
    $("aidesk-opt-mp-chip").textContent = `Max Pain: ${prof.max_pain != null ? Number(prof.max_pain).toLocaleString() : "-"} (${fmtSigned(prof.dist_pct, 1, "%")}) • P/C ${fmtNum(prof.pcr, 2)}`;
  }
  const ch = getOrCreateChart("chart-aidesk-opt-maxpain");
  const st = prof.strikes || [];
  if (!ch || !st.length) return;
  const mpLabel = prof.max_pain != null ? String(Number.isInteger(prof.max_pain) ? prof.max_pain : prof.max_pain) : null;
  ch.setOption({
    backgroundColor: "transparent",
    tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 10.5 } },
    legend: { data: ["Call OI", "Put OI", "Total Payout ($M)"], textStyle: { color: "#cbd5e1", fontSize: 10 }, top: 0 },
    grid: { left: 52, right: 52, top: 28, bottom: 32 },
    xAxis: { type: "category", data: st.map((x) => String(x.k)), axisLabel: { color: "#94a3b8", fontSize: 9, rotate: 30 } },
    yAxis: [
      { type: "value", name: "OI", nameTextStyle: { color: "#94a3b8", fontSize: 9 }, axisLabel: { color: "#94a3b8", fontSize: 9 }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      { type: "value", name: "Pain $M", nameTextStyle: { color: "#facc15", fontSize: 9 }, axisLabel: { color: "#facc15", fontSize: 9 }, splitLine: { show: false } },
    ],
    series: [
      { name: "Call OI", type: "bar", itemStyle: { color: "rgba(16,185,129,0.78)" }, data: st.map((x) => x.call_oi) },
      { name: "Put OI", type: "bar", itemStyle: { color: "rgba(244,63,94,0.78)" }, data: st.map((x) => x.put_oi) },
      {
        name: "Total Payout ($M)",
        type: "line",
        yAxisIndex: 1,
        smooth: true,
        showSymbol: false,
        lineStyle: { color: "#facc15", width: 2.2 },
        data: st.map((x) => x.pain_musd),
        markLine: mpLabel ? {
          symbol: "none",
          silent: true,
          data: [{ xAxis: mpLabel, lineStyle: { color: "#38bdf8", type: "dashed", width: 1.8 }, label: { formatter: `Max Pain\n${Number(prof.max_pain).toLocaleString()}`, color: "#7dd3fc", fontSize: 9.5 } }],
        } : undefined,
      },
    ],
  }, true);
}

function renderAiDeskIv3d() {
  const canvas = $("canvas-aidesk-iv3d");
  if (!canvas) return;
  const rep = STATE.cockpitAiDesk;
  const ccy = STATE.aiDeskOptCcy || "BTC";
  const d = (rep?.deribit_options || {})[ccy];
  const s3 = d?.surface_3d;
  if (!d || d.status !== "LIVE" || !s3 || !(s3.z_iv || []).length) {
    if ($("aidesk-iv3d-hud")) $("aidesk-iv3d-hud").textContent = `${ccy} 3D IV Surface: ไม่มีข้อมูลสด`;
    return;
  }

  // Bind pointer drag rotation once
  if (!canvas.dataset.bound) {
    canvas.dataset.bound = "1";
    let dragging = false;
    let lastX = 0;
    let lastY = 0;
    canvas.addEventListener("pointerdown", (ev) => {
      dragging = true;
      lastX = ev.clientX;
      lastY = ev.clientY;
      _stopAiDesk3dSpin();
      canvas.style.cursor = "grabbing";
      try { canvas.setPointerCapture(ev.pointerId); } catch (_) {}
    });
    canvas.addEventListener("pointermove", (ev) => {
      if (!dragging) return;
      const dx = ev.clientX - lastX;
      const dy = ev.clientY - lastY;
      lastX = ev.clientX;
      lastY = ev.clientY;
      STATE.aiDesk3dYaw += dx * 0.0085;
      STATE.aiDesk3dPitch = Math.max(0.12, Math.min(1.28, STATE.aiDesk3dPitch + dy * 0.007));
      renderAiDeskIv3d();
    });
    const endDrag = () => {
      dragging = false;
      canvas.style.cursor = "grab";
    };
    canvas.addEventListener("pointerup", endDrag);
    canvas.addEventListener("pointercancel", endDrag);
  }

  const rect = canvas.getBoundingClientRect();
  const cssW = Math.max(320, rect.width || canvas.clientWidth || 760);
  const cssH = Math.max(300, rect.height || canvas.clientHeight || 430);
  const dpr = Math.min(2, window.devicePixelRatio || 1);
  if (canvas.width !== Math.round(cssW * dpr) || canvas.height !== Math.round(cssH * dpr)) {
    canvas.width = Math.round(cssW * dpr);
    canvas.height = Math.round(cssH * dpr);
  }
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, cssW, cssH);

  const ms = s3.moneyness || [];
  const tenors = s3.tenors || [];
  const zMat = s3.z_iv || [];
  const nT = tenors.length;
  const nM = ms.length;
  if (nT < 2 || nM < 2) return;

  const zMin = Number(s3.z_min ?? 20);
  const zMax = Math.max(zMin + 1, Number(s3.z_max ?? 90));
  if ($("aidesk-iv3d-hud")) {
    $("aidesk-iv3d-hud").textContent = `${ccy} · σ(K,T) · ${nM}×${nT} grid | ATM 1M ${fmtNum(s3.atm_1m, 1, "%")} | 25d Skew ${fmtSigned(s3.skew_1m, 2, "%")} | Term 3M−1W ${fmtSigned(s3.term_3m_1w, 1, "%")}`;
  }

  const yaw = STATE.aiDesk3dYaw;
  const pitch = STATE.aiDesk3dPitch;
  const cy = Math.cos(yaw), sy = Math.sin(yaw);
  const cp = Math.cos(pitch), sp = Math.sin(pitch);
  const scale = Math.min(cssW * 0.40, cssH * 0.56);
  const cx0 = cssW * 0.47;
  const cy0 = cssH * 0.55;
  const camDist = 4.2;

  const proj = (x, y, z) => {
    const rx = x * cy - y * sy;
    const ry = x * sy + y * cy;
    const rz = z;
    const py = ry * cp - rz * sp;
    const pz = ry * sp + rz * cp;
    const f = camDist / Math.max(1.2, camDist + py);
    return { sx: cx0 + rx * f * scale, sy: cy0 - pz * f * scale, depth: py };
  };

  const toX = (mIdx) => -1.0 + (2.0 * mIdx) / (nM - 1);
  const toY = (tIdx) => -1.0 + (2.0 * tIdx) / (nT - 1);
  const toZ = (iv) => -0.62 + (1.35 * (iv - zMin)) / (zMax - zMin);

  // Floor & subtle back-grid
  ctx.lineWidth = 0.8;
  ctx.strokeStyle = "rgba(148,163,184,0.16)";
  for (let i = 0; i <= 4; i++) {
    const g = -1 + i * 0.5;
    const a = proj(g, -1, -0.62), b = proj(g, 1, -0.62);
    ctx.beginPath(); ctx.moveTo(a.sx, a.sy); ctx.lineTo(b.sx, b.sy); ctx.stroke();
    const c = proj(-1, g, -0.62), e = proj(1, g, -0.62);
    ctx.beginPath(); ctx.moveTo(c.sx, c.sy); ctx.lineTo(e.sx, e.sy); ctx.stroke();
  }
  // Vertical IV axis ribs on back corners
  const zTicks = 4;
  ctx.font = "10px monospace";
  ctx.fillStyle = "#94a3b8";
  for (let i = 0; i <= zTicks; i++) {
    const ivVal = zMin + (i / zTicks) * (zMax - zMin);
    const zPos = toZ(ivVal);
    const p1 = proj(-1, 1, zPos), p2 = proj(1, 1, zPos), p3 = proj(1, -1, zPos);
    ctx.strokeStyle = "rgba(148,163,184,0.14)";
    ctx.beginPath(); ctx.moveTo(p1.sx, p1.sy); ctx.lineTo(p2.sx, p2.sy); ctx.lineTo(p3.sx, p3.sy); ctx.stroke();
    ctx.textAlign = "right";
    ctx.fillText(`${ivVal.toFixed(0)}%`, p1.sx - 6, p1.sy + 3);
  }

  // Build & depth-sort quads back-to-front (painter's algorithm)
  const quads = [];
  for (let t = 0; t < nT - 1; t++) {
    for (let m = 0; m < nM - 1; m++) {
      const z00 = Number(zMat[t][m]), z10 = Number(zMat[t][m + 1]);
      const z11 = Number(zMat[t + 1][m + 1]), z01 = Number(zMat[t + 1][m]);
      const p00 = proj(toX(m), toY(t), toZ(z00));
      const p10 = proj(toX(m + 1), toY(t), toZ(z10));
      const p11 = proj(toX(m + 1), toY(t + 1), toZ(z11));
      const p01 = proj(toX(m), toY(t + 1), toZ(z01));
      const avgD = 0.25 * (p00.depth + p10.depth + p11.depth + p01.depth);
      const avgZ = 0.25 * (z00 + z10 + z11 + z01);
      quads.push({ pts: [p00, p10, p11, p01], avgD, avgZ });
    }
  }
  quads.sort((a, b) => b.avgD - a.avgD);

  for (const q of quads) {
    const norm = (q.avgZ - zMin) / (zMax - zMin);
    ctx.beginPath();
    ctx.moveTo(q.pts[0].sx, q.pts[0].sy);
    ctx.lineTo(q.pts[1].sx, q.pts[1].sy);
    ctx.lineTo(q.pts[2].sx, q.pts[2].sy);
    ctx.lineTo(q.pts[3].sx, q.pts[3].sy);
    ctx.closePath();
    ctx.globalAlpha = 0.84;
    ctx.fillStyle = _ivColorRamp(norm);
    ctx.fill();
    ctx.globalAlpha = 0.42;
    ctx.strokeStyle = "#f8fafc";
    ctx.lineWidth = 0.65;
    ctx.stroke();
  }
  ctx.globalAlpha = 1.0;

  // Highlight ATM ridge (K/S == 1.00)
  const atmIdx = ms.findIndex((x) => Math.abs(x - 1.0) < 0.005);
  if (atmIdx >= 0) {
    ctx.beginPath();
    for (let t = 0; t < nT; t++) {
      const p = proj(toX(atmIdx), toY(t), toZ(Number(zMat[t][atmIdx])) + 0.015);
      if (t === 0) ctx.moveTo(p.sx, p.sy);
      else ctx.lineTo(p.sx, p.sy);
    }
    ctx.strokeStyle = "#f8fafc";
    ctx.lineWidth = 2.6;
    ctx.shadowColor = "#38bdf8";
    ctx.shadowBlur = 8;
    ctx.stroke();
    ctx.shadowBlur = 0;
  }

  // Axis labels: Strike K/S & Tenor expiries
  ctx.font = "10px monospace";
  ctx.fillStyle = "#cbd5e1";
  ctx.textAlign = "center";
  [0, Math.floor(nM / 4), atmIdx >= 0 ? atmIdx : Math.floor(nM / 2), Math.floor((3 * nM) / 4), nM - 1].forEach((mIdx) => {
    const p = proj(toX(mIdx), -1.08, -0.64);
    ctx.fillText(Number(ms[mIdx]).toFixed(2), p.sx, p.sy + 10);
  });
  const mTitle = proj(0, -1.26, -0.68);
  ctx.fillStyle = "#7dd3fc";
  ctx.fillText("Strike / Forward (K/S)", mTitle.sx, mTitle.sy + 14);

  ctx.fillStyle = "#cbd5e1";
  ctx.textAlign = "left";
  tenors.forEach((lbl, tIdx) => {
    if (tIdx === 0 || tIdx === nT - 1 || tIdx === Math.floor(nT / 2) || nT <= 5) {
      const p = proj(1.08, toY(tIdx), -0.64);
      ctx.fillText(lbl, p.sx + 4, p.sy + 4);
    }
  });
  const tTitle = proj(1.24, 0, -0.72);
  ctx.fillStyle = "#7dd3fc";
  ctx.fillText("Tenor", tTitle.sx + 4, tTitle.sy + 12);

  // Right-side IV% colorbar
  const barX = cssW - 44;
  const barY = 48;
  const barH = Math.min(260, cssH - 96);
  const grad = ctx.createLinearGradient(0, barY + barH, 0, barY);
  grad.addColorStop(0.0, _ivColorRamp(0.0));
  grad.addColorStop(0.25, _ivColorRamp(0.25));
  grad.addColorStop(0.5, _ivColorRamp(0.5));
  grad.addColorStop(0.75, _ivColorRamp(0.75));
  grad.addColorStop(1.0, _ivColorRamp(1.0));
  ctx.fillStyle = grad;
  ctx.fillRect(barX, barY, 12, barH);
  ctx.strokeStyle = "rgba(226,232,240,0.4)";
  ctx.strokeRect(barX, barY, 12, barH);
  ctx.fillStyle = "#e2e8f0";
  ctx.textAlign = "left";
  ctx.font = "10px monospace";
  ctx.fillText(`${zMax.toFixed(0)}%`, barX + 16, barY + 6);
  ctx.fillText(`${((zMax + zMin) * 0.5).toFixed(0)}%`, barX + 16, barY + barH * 0.5 + 3);
  ctx.fillText(`${zMin.toFixed(0)}%`, barX + 16, barY + barH + 3);
  ctx.fillStyle = "#94a3b8";
  ctx.textAlign = "center";
  ctx.fillText("IV%", barX + 6, barY - 8);
}

function renderAiDeskOptions(ccy) {
  const rep = STATE.cockpitAiDesk;
  const opts = rep?.deribit_options || {};
  const ccys = (rep?.deribit_options_currencies || Object.keys(opts));
  if (!ccys.length) return;
  if (!opts[ccy]) ccy = ccys[0];
  STATE.aiDeskOptCcy = ccy;

  if ($("aidesk-opt-chips")) {
    $("aidesk-opt-chips").innerHTML = ccys.map((c) => {
      const st = opts[c]?.status === "LIVE" ? "🟢" : "⚪";
      return `<button type="button" class="topic-chip ad-opt-chip ${c === ccy ? "active" : ""}" data-optccy="${_escHtml(c)}">${st} ${_escHtml(c)} Options</button>`;
    }).join("");
    $("aidesk-opt-chips").querySelectorAll(".ad-opt-chip").forEach((b) => {
      b.addEventListener("click", () => {
        STATE.aiDeskOptCcy = b.dataset.optccy;
        STATE.aiDeskOptMpExp = null;
        renderAiDeskOptions(STATE.aiDeskOptCcy);
      });
    });
  }

  const mode = STATE.aiDeskOptMode || "2d";
  $("btn-ad-opt-mode-2d")?.classList.toggle("btn-primary", mode === "2d");
  $("btn-ad-opt-mode-2d")?.classList.toggle("btn-outline", mode !== "2d");
  $("btn-ad-opt-mode-3d")?.classList.toggle("btn-primary", mode === "3d");
  $("btn-ad-opt-mode-3d")?.classList.toggle("btn-outline", mode !== "3d");
  $("aidesk-opt-2d-wrap")?.classList.toggle("hidden", mode !== "2d");
  $("aidesk-opt-3d-wrap")?.classList.toggle("hidden", mode !== "3d");
  if (mode !== "3d") _stopAiDesk3dSpin();

  const d = opts[ccy];
  if (!d || d.status !== "LIVE") {
    if ($("aidesk-opt-kpis")) $("aidesk-opt-kpis").innerHTML = `<div class="kpi-card"><div class="kpi-label">${_escHtml(ccy)} Deribit</div><div class="kpi-value text-rose">OFFLINE</div><div class="kpi-sub">${_escHtml(d?.error || "No data")}</div></div>`;
    if ($("aidesk-opt-guard-banner")) $("aidesk-opt-guard-banner").textContent = "ไม่สามารถดึงข้อมูล Deribit Options ได้ในขณะนี้";
    return;
  }

  const rg = d.risk_guard || {};
  if ($("aidesk-opt-src-chip")) $("aidesk-opt-src-chip").textContent = `${d.n_options_scanned || 0} สัญญา • ${d.n_expiries || 0} วันหมดอายุ • Spot $${Number(d.spot).toLocaleString()}`;
  if ($("aidesk-opt-smile-chip")) $("aidesk-opt-smile-chip").textContent = `1M 25d Skew ${fmtSigned(d.skew_25d_1m, 2, "%")}`;
  if ($("aidesk-opt-term-chip")) $("aidesk-opt-term-chip").textContent = `${d.term_regime || "-"} (${fmtSigned(d.term_3m_minus_1w, 1, "%")})`;

  const vrpCls = (d.vrp_1m_pct ?? 0) >= 0 ? "text-emerald" : "text-rose";
  const skCls = (d.skew_25d_1m ?? 0) <= -6 ? "text-rose" : ((d.skew_25d_1m ?? 0) >= 6 ? "text-amber" : "text-cyan");
  const tmCls = d.term_regime === "BACKWARDATION" ? "text-rose" : (d.term_regime === "CONTANGO" ? "text-emerald" : "text-amber");
  if ($("aidesk-opt-kpis")) {
    $("aidesk-opt-kpis").innerHTML = `
      <div class="kpi-card"><div class="kpi-label">ATM IV (1M) vs RV30 / VRP</div><div class="kpi-value ${vrpCls}" style="font-size:15.5px;">${fmtNum(d.atm_iv_1m, 1, "%")} <span style="font-size:11.5px;color:#94a3b8;">vs ${fmtNum(d.rv_30d_pct, 1, "%")}</span></div><div class="kpi-sub">VRP (IV−RV): <strong>${fmtSigned(d.vrp_1m_pct, 2, "%")}</strong> • 1W ${fmtNum(d.atm_iv_1w, 1, "%")}</div></div>
      <div class="kpi-card"><div class="kpi-label">25-Delta Skew (Call−Put)</div><div class="kpi-value ${skCls}" style="font-size:16px;">${fmtSigned(d.skew_25d_1m, 2, "%")}</div><div class="kpi-sub">1W ${fmtSigned(d.skew_25d_1w, 1, "%")} • 3M ${fmtSigned(d.skew_25d_3m, 1, "%")}</div></div>
      <div class="kpi-card"><div class="kpi-label">IV Term Structure (3M−1W)</div><div class="kpi-value ${tmCls}" style="font-size:15px;">${_escHtml(d.term_regime || "-")} (${fmtSigned(d.term_3m_minus_1w, 1, "%")})</div><div class="kpi-sub">1M−1W: ${fmtSigned(d.term_1m_minus_1w, 1, "%")} • Risk Mult <strong>${fmtNum(rg.risk_mult, 2, "×")}</strong></div></div>
      <div class="kpi-card"><div class="kpi-label">Max Pain &amp; Put/Call OI</div><div class="kpi-value text-amber" style="font-size:15px;">${d.weekly_max_pain != null ? `$${Number(d.weekly_max_pain).toLocaleString()}` : "-"} <span style="font-size:11px;">(${fmtSigned(d.weekly_max_pain_dist_pct, 1, "%")})</span></div><div class="kpi-sub">1W ${d.weekly_max_pain_exp} P/C ${fmtNum(d.weekly_pcr, 2)} • 1M ${d.monthly_max_pain != null ? `$${Number(d.monthly_max_pain).toLocaleString()}` : "-"}</div></div>
    `;
  }

  if ($("aidesk-opt-guard-banner")) {
    const borderCol = rg.regime === "PANIC_BACKWARDATION" ? "rgba(244,63,94,0.65)" : (rg.regime === "ELEVATED_FEAR" ? "rgba(245,158,11,0.55)" : "rgba(16,185,129,0.5)");
    $("aidesk-opt-guard-banner").style.borderColor = borderCol;
    const warns = (rg.warnings_th || []).length
      ? `<ul style="margin:6px 0 0 18px;padding:0;font-size:11.5px;color:#fde68a;">${rg.warnings_th.map((w) => `<li>${_escHtml(w)}</li>`).join("")}</ul>`
      : `<div style="font-size:11px;color:#6ee7b7;margin-top:4px;">✅ ไม่พบสัญญาณตื่นตระหนกผิดปกติในโครงสร้างออปชัน Deribit สามารถใช้ขนาดไม้ปกติได้</div>`;
    $("aidesk-opt-guard-banner").innerHTML = `<strong>🎯 Options Risk Filter:</strong> ${_escHtml(rg.summary_th || "-")}${warns}`;
  }

  if (mode === "3d") {
    requestAnimationFrame(() => renderAiDeskIv3d());
    return;
  }

  // 2D Smile Curves
  const chSmile = getOrCreateChart("chart-aidesk-opt-smile");
  const scs = d.smile_curves || [];
  if (chSmile && scs.length) {
    const colors = ["#38bdf8", "#a855f7", "#f59e0b"];
    chSmile.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 10.5 } },
      legend: { data: scs.map((s) => s.label), textStyle: { color: "#cbd5e1", fontSize: 9.5 }, top: 0 },
      grid: { left: 46, right: 16, top: 30, bottom: 26 },
      xAxis: { type: "category", data: (scs[0].moneyness || []).map((m) => Number(m).toFixed(2)), axisLabel: { color: "#94a3b8", fontSize: 9 } },
      yAxis: { type: "value", scale: true, axisLabel: { color: "#94a3b8", fontSize: 9.5, formatter: (v) => `${v}%` }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: scs.map((s, idx) => ({
        name: s.label,
        type: "line",
        smooth: true,
        lineStyle: { color: colors[idx % colors.length], width: idx === 1 ? 2.4 : 1.7 },
        itemStyle: { color: colors[idx % colors.length] },
        data: s.ivs,
        markLine: idx === 0 ? { symbol: "none", silent: true, data: [{ xAxis: "1.00", lineStyle: { color: "rgba(226,232,240,0.45)", type: "dashed" }, label: { formatter: "ATM", color: "#cbd5e1", fontSize: 9 } }] } : undefined,
      })),
    }, true);
  }

  // 2D Term Structure vs 30d Realized Vol
  const chTerm = getOrCreateChart("chart-aidesk-opt-term");
  const tc = d.term_curve || {};
  if (chTerm && (tc.labels || []).length) {
    chTerm.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 10.5 } },
      legend: { data: ["ATM IV (%)", "RV30 (%)", "25d Skew (%)"], textStyle: { color: "#cbd5e1", fontSize: 9.5 }, top: 0 },
      grid: { left: 44, right: 42, top: 30, bottom: 26 },
      xAxis: { type: "category", data: tc.labels, axisLabel: { color: "#94a3b8", fontSize: 8.8, rotate: 28 } },
      yAxis: [
        { type: "value", scale: true, axisLabel: { color: "#94a3b8", fontSize: 9, formatter: (v) => `${v}%` }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
        { type: "value", axisLabel: { color: "#fb7185", fontSize: 9, formatter: (v) => `${v}%` }, splitLine: { show: false } },
      ],
      series: [
        { name: "ATM IV (%)", type: "line", smooth: true, lineStyle: { color: "#10b981", width: 2.3 }, itemStyle: { color: "#10b981" }, data: tc.atm_ivs },
        { name: "RV30 (%)", type: "line", showSymbol: false, lineStyle: { color: "#eab308", width: 1.5, type: "dashed" }, data: tc.labels.map(() => tc.rv_30d_pct) },
        { name: "25d Skew (%)", type: "bar", yAxisIndex: 1, itemStyle: { color: "rgba(244,63,94,0.45)" }, data: tc.skews_25d },
      ],
    }, true);
  }

  // Max Pain expiry dropdown + chart
  const mpOrder = d.max_pain_order || Object.keys(d.max_pain_profiles || {});
  const mpSel = $("aidesk-opt-mp-exp");
  if (mpOrder.length) {
    if (!STATE.aiDeskOptMpExp || !mpOrder.includes(STATE.aiDeskOptMpExp)) {
      STATE.aiDeskOptMpExp = mpOrder[0];
    }
    if (mpSel) {
      mpSel.innerHTML = mpOrder.map((k) => {
        const p = d.max_pain_profiles[k];
        return `<option value="${_escHtml(k)}">${_escHtml(k)} (${p.dte}d • OI ${Number(p.total_oi).toLocaleString()})</option>`;
      }).join("");
      mpSel.value = STATE.aiDeskOptMpExp;
    }
    _renderAiDeskMaxPainChart(d, STATE.aiDeskOptMpExp);
  }

  // Expiry Summary Table
  if ($("aidesk-opt-table")) {
    const rows = d.expiry_table || [];
    $("aidesk-opt-table").innerHTML = rows.length ? `
      <thead><tr><th>Expiry</th><th class="num">DTE</th><th class="num">ATM IV</th><th class="num">25d Skew</th><th class="num">Max Pain</th><th class="num">ห่าง Spot</th><th class="num">Total OI</th><th class="num">P/C</th><th class="num">Call Wall</th><th class="num">Put Wall</th></tr></thead>
      <tbody>${rows.map((r) => `
        <tr>
          <td><strong>${_escHtml(r.expiry)}</strong></td>
          <td class="num">${r.dte}d</td>
          <td class="num text-cyan">${fmtNum(r.atm_iv, 1, "%")}</td>
          <td class="num ${(r.skew_25d ?? 0) < -5 ? "text-rose" : "text-emerald"}">${fmtSigned(r.skew_25d, 2, "%")}</td>
          <td class="num text-amber">${r.max_pain != null ? `$${Number(r.max_pain).toLocaleString()}` : "-"}</td>
          <td class="num">${fmtSigned(r.dist_pct, 1, "%")}</td>
          <td class="num">${Number(r.tot_oi).toLocaleString()}</td>
          <td class="num ${(r.pcr ?? 0) >= 1.25 ? "text-rose" : ""}">${fmtNum(r.pcr, 2)}</td>
          <td class="num text-emerald">${r.top_call_wall != null ? `$${Number(r.top_call_wall).toLocaleString()}` : "-"}</td>
          <td class="num text-rose">${r.top_put_wall != null ? `$${Number(r.top_put_wall).toLocaleString()}` : "-"}</td>
        </tr>
      `).join("")}</tbody>
    ` : `<tbody><tr><td style="text-align:center;color:var(--text-dim);padding:12px;">ไม่มีข้อมูลสัญญา Deribit</td></tr></tbody>`;
  }
  requestAnimationFrame(() => resizeVisibleCharts());
}

$("aidesk-opt-mp-exp")?.addEventListener("change", (e) => {
  STATE.aiDeskOptMpExp = e.target.value;
  const d = (STATE.cockpitAiDesk?.deribit_options || {})[STATE.aiDeskOptCcy];
  if (d) _renderAiDeskMaxPainChart(d, STATE.aiDeskOptMpExp);
});

$("btn-ad-opt-mode-2d")?.addEventListener("click", () => {
  STATE.aiDeskOptMode = "2d";
  renderAiDeskOptions(STATE.aiDeskOptCcy);
});

$("btn-ad-opt-mode-3d")?.addEventListener("click", () => {
  STATE.aiDeskOptMode = "3d";
  renderAiDeskOptions(STATE.aiDeskOptCcy);
});

$("btn-ad-opt-refresh")?.addEventListener("click", async () => {
  const btn = $("btn-ad-opt-refresh");
  if (btn) { btn.disabled = true; btn.textContent = "⏳ กำลังดึง Deribit..."; }
  try {
    const res = await apiFetch("/api/cockpit/ai-desk/options?refresh=1");
    if (res && res.options) {
      if (!STATE.cockpitAiDesk) STATE.cockpitAiDesk = {};
      STATE.cockpitAiDesk.deribit_options = res.options;
      STATE.cockpitAiDesk.deribit_options_currencies = res.currencies || Object.keys(res.options);
      renderAiDeskOptions(STATE.aiDeskOptCcy);
      if (res.fallback) showToast("Deribit ออฟไลน์ชั่วคราว — ใช้ข้อมูล Snapshot ล่าสุด");
      else showToast("อัปเดต Deribit Options (BTC/ETH) สดเรียบร้อย");
    }
  } catch (err) {
    showToast(`รีเฟรช Deribit ไม่สำเร็จ: ${err.message}`);
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = "🔄 รีเฟรช Deribit สด"; }
  }
});

document.addEventListener("click", (e) => {
  if (e.target.closest("#btn-ad-jump-options")) {
    STATE.aiDeskSubTab = "options";
    STATE.aiDeskOptCcy = "BTC";
    _syncAiDeskSubTabs();
    renderAiDeskOptions("BTC");
    $("aidesk-subtabs")?.scrollIntoView({ behavior: "smooth", block: "nearest" });
    return;
  }
  const viewBtn = e.target.closest("[data-iv3d-view]");
  if (!viewBtn) return;
  const v = viewBtn.dataset.iv3dView;
  if (v === "default") {
    _stopAiDesk3dSpin();
    STATE.aiDesk3dYaw = -0.62;
    STATE.aiDesk3dPitch = 0.48;
    renderAiDeskIv3d();
  } else if (v === "smile") {
    _stopAiDesk3dSpin();
    STATE.aiDesk3dYaw = 0.0;
    STATE.aiDesk3dPitch = 0.24;
    renderAiDeskIv3d();
  } else if (v === "term") {
    _stopAiDesk3dSpin();
    STATE.aiDesk3dYaw = -1.52;
    STATE.aiDesk3dPitch = 0.28;
    renderAiDeskIv3d();
  } else if (v === "spin") {
    if (STATE.aiDesk3dSpin) {
      _stopAiDesk3dSpin();
    } else {
      STATE.aiDesk3dSpin = true;
      viewBtn.classList.add("btn-primary");
      viewBtn.classList.remove("btn-outline");
      viewBtn.textContent = "⏸ หยุดหมุน";
      const tick = () => {
        if (!STATE.aiDesk3dSpin || STATE.aiDeskSubTab !== "options" || STATE.aiDeskOptMode !== "3d") {
          _stopAiDesk3dSpin();
          return;
        }
        STATE.aiDesk3dYaw += 0.012;
        renderAiDeskIv3d();
        STATE.aiDesk3dRaf = requestAnimationFrame(tick);
      };
      STATE.aiDesk3dRaf = requestAnimationFrame(tick);
    }
  }
});

// ===========================================================================
// System 13: MedSoopa Quant Research Lab (TikTok @med.soopa)
// ===========================================================================
async function loadCockpitMedsoopa() {
  try {
    const rep = await apiFetch("/api/cockpit/medsoopa-lab");
    STATE.cockpitMedsoopa = rep;
    if (STATE.fqErrors) delete STATE.fqErrors.medsoopa;
    renderCockpitMedsoopa(rep);
    if (_cockpitConsensusSettled) renderCockpitConsensus();
  } catch (err) {
    if (STATE.fqErrors) STATE.fqErrors.medsoopa = err?.message || "Load failed";
    if ($("ms-status-badge")) $("ms-status-badge").textContent = "ERROR";
    if (_cockpitConsensusSettled) renderCockpitConsensus();
  }
}

function _syncMedsoopaSubTabs() {
  const tab = STATE.msSubTab || "har";
  document.querySelectorAll("#ms-subtabs button").forEach((b) => {
    b.classList.toggle("active", b.dataset.mstab === tab);
  });
  $("ms-pane-har")?.classList.toggle("hidden", tab !== "har");
  $("ms-pane-tails")?.classList.toggle("hidden", tab !== "tails");
  $("ms-pane-tests")?.classList.toggle("hidden", tab !== "tests");
  $("ms-pane-calc")?.classList.toggle("hidden", tab !== "calc");
}

function renderCockpitMedsoopa(rep) {
  if (!rep || !rep.headline_kpis) return;
  const hk = rep.headline_kpis;
  if ($("ms-status-badge")) {
    $("ms-status-badge").textContent = `${hk.n_assets || 0} สินทรัพย์ • ${hk.n_pairs || 0} คู่ • ณ ${rep.as_of_date || "-"}`;
  }
  if ($("ms-kpis")) {
    const hkCls = hk.spy_contagion === "CONTAGION_ALERT" ? "text-rose" : (hk.spy_contagion === "ELEVATED" ? "text-amber" : "text-emerald");
    $("ms-kpis").innerHTML = `
      <div class="kpi-card"><div class="kpi-label">SPY HAR-RV OOS R²</div><div class="kpi-value text-emerald" style="font-size:16px;">${fmtSigned(hk.spy_har_r2, 3)} <span style="font-size:11px;color:#94a3b8;">vs RW ${fmtSigned(hk.spy_rw_r2, 3)}</span></div><div class="kpi-sub">พยากรณ์ Vol 5d ล่วงหน้าแม่นกว่า Naive</div></div>
      <div class="kpi-card"><div class="kpi-label">SPY Hawkes Crash Intensity</div><div class="kpi-value ${hkCls}" style="font-size:16px;">${fmtNum(hk.spy_hawkes_exc_x, 2, "×")} <span style="font-size:11px;">(n=${fmtNum(hk.spy_hawkes_br, 2)})</span></div><div class="kpi-sub">${_escHtml(hk.spy_contagion || "-")} • Branching Ratio α/β</div></div>
      <div class="kpi-card"><div class="kpi-label">SPY Hill Tail Index (α)</div><div class="kpi-value text-rose" style="font-size:16px;">α = ${fmtNum(hk.spy_hill_alpha, 2)}</div><div class="kpi-sub">เกิด ≥3σ: ${hk.spy_3s_count ?? 0} วัน • ≥4σ: ${hk.spy_4s_count ?? 0} วัน</div></div>
      <div class="kpi-card"><div class="kpi-label">SPY/QQQ t-Copula Tail λ<sub>L</sub></div><div class="kpi-value text-amber" style="font-size:16px;">${fmtNum(hk.spy_qqq_tail_dep_pct, 1, "%")}</div><div class="kpi-sub">Gaussian สมมติ 0.0% (พลาดตอนพัง)</div></div>
    `;
  }
  renderMsHarAndProof(rep);
  renderMsTailsAndCopula(rep);
  renderMsStatTests(rep);
  if (rep.default_bayesian) renderMsBayesian(rep.default_bayesian);
  if (rep.default_fee_drag) renderMsFeeDrag(rep.default_fee_drag);
  _syncMedsoopaSubTabs();
  requestAnimationFrame(() => resizeVisibleCharts());
}

function renderMsHarAndProof(rep) {
  const rows = rep.har_hawkes || [];
  if ($("ms-har-table")) {
    $("ms-har-table").innerHTML = rows.length ? `
      <thead><tr><th>Asset</th><th class="num">HAR OOS R²</th><th class="num">RW R²</th><th class="num">HAR Fcst 5d</th><th class="num">RV5 / RV22</th><th>Vol Cascade</th><th class="num">Hawkes α/β</th><th class="num">Half-Life</th><th class="num">λ(t)/μ</th><th>Contagion</th><th class="num">ZEROLINE D</th><th>Regime</th></tr></thead>
      <tbody>${rows.map((r) => {
        const cCls = r.contagion_status === "CONTAGION_ALERT" ? "text-rose" : (r.contagion_status === "ELEVATED" ? "text-amber" : "text-emerald");
        const casCls = r.cascade === "BREAKOUT" ? "text-rose" : (r.cascade === "COOLING" ? "text-emerald" : "text-cyan");
        return `
          <tr>
            <td><strong>${_escHtml(r.symbol)}</strong></td>
            <td class="num text-emerald"><strong>${fmtSigned(r.har_oos_r2, 3)}</strong></td>
            <td class="num" style="color:#94a3b8;">${fmtSigned(r.rw_oos_r2, 3)}</td>
            <td class="num text-cyan"><strong>${fmtNum(r.har_fc_5d_pct, 1, "%")}</strong></td>
            <td class="num">${fmtNum(r.rv5_now_pct, 1, "%")} / ${fmtNum(r.rv22_now_pct, 1, "%")}</td>
            <td class="${casCls}">${_escHtml(r.cascade)}</td>
            <td class="num">${fmtNum(r.hawkes_br, 2)}</td>
            <td class="num">${fmtNum(r.hawkes_hl_days, 1)}d</td>
            <td class="num ${cCls}"><strong>${fmtNum(r.hawkes_exc_x, 2, "×")}</strong></td>
            <td><span class="badge ${r.contagion_status === "CONTAGION_ALERT" ? "badge-fail" : (r.contagion_status === "ELEVATED" ? "badge-rescue" : "badge-pass")}" style="font-size:9px;">${_escHtml(r.contagion_status)}</span></td>
            <td class="num">${fmtNum(r.zeroline_d, 2)}</td>
            <td style="font-size:10.5px;">${_escHtml(r.zeroline_regime)}</td>
          </tr>`;
      }).join("")}</tbody>
    ` : "";
  }

  const hc = rep.spy_har_chart || {};
  const chHar = getOrCreateChart("chart-ms-har");
  if (chHar && (hc.dates || []).length) {
    chHar.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 10.5 } },
      legend: { data: ["RV5 จริง (%)", "HAR-RV Forecast (%)", "Hawkes λ/μ"], textStyle: { color: "#cbd5e1", fontSize: 9.5 }, top: 0 },
      grid: { left: 42, right: 40, top: 28, bottom: 24 },
      xAxis: { type: "category", data: hc.dates, axisLabel: { color: "#94a3b8", fontSize: 9 } },
      yAxis: [
        { type: "value", axisLabel: { color: "#94a3b8", fontSize: 9, formatter: (v) => `${v}%` }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
        { type: "value", axisLabel: { color: "#fb7185", fontSize: 9, formatter: (v) => `${v}×` }, splitLine: { show: false } },
      ],
      series: [
        { name: "RV5 จริง (%)", type: "line", showSymbol: false, lineStyle: { color: "#38bdf8", width: 1.7 }, data: hc.rv5_actual },
        { name: "HAR-RV Forecast (%)", type: "line", showSymbol: false, lineStyle: { color: "#10b981", width: 2.0 }, data: hc.har_pred },
        { name: "Hawkes λ/μ", type: "bar", yAxisIndex: 1, itemStyle: { color: "rgba(244,63,94,0.35)" }, data: hc.hawkes_exc },
      ],
    }, true);
  }

  const cp = rep.causal_proof || {};
  if ($("ms-proof-chip") && cp.live_spy_eq_weight_pct !== undefined) {
    $("ms-proof-chip").textContent = `Live Eq Wt ${cp.live_spy_eq_weight_pct}% • Damp ${cp.live_spy_hawkes_damp}×`;
  }
  const chPf = getOrCreateChart("chart-ms-proof");
  if (chPf && (cp.dates || []).length) {
    chPf.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 10.5 } },
      legend: { data: ["HAR-RV+Hawkes (1.0x)", "Naive VT12% (SPY)", "SPY B&H"], textStyle: { color: "#cbd5e1", fontSize: 9.5 }, top: 0 },
      grid: { left: 48, right: 14, top: 28, bottom: 24 },
      xAxis: { type: "category", data: cp.dates, axisLabel: { color: "#94a3b8", fontSize: 9 } },
      yAxis: { type: "value", scale: true, axisLabel: { color: "#94a3b8", fontSize: 9 }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [
        { name: "HAR-RV+Hawkes (1.0x)", type: "line", showSymbol: false, lineStyle: { color: "#10b981", width: 2.4 }, data: cp.har_hawkes_nav },
        { name: "Naive VT12% (SPY)", type: "line", showSymbol: false, lineStyle: { color: "#38bdf8", width: 1.7, type: "dashed" }, data: cp.naive_nav },
        { name: "SPY B&H", type: "line", showSymbol: false, lineStyle: { color: "#94a3b8", width: 1.4 }, data: cp.spy_nav },
      ],
    }, true);
  }
  if ($("ms-proof-table") && (cp.rows || []).length) {
    $("ms-proof-table").innerHTML = `
      <thead><tr><th>กลยุทธ์ (${_escHtml(cp.window || "")}, Strict T+1, 10 bps)</th><th class="num">Full CAGR</th><th class="num">Full Vol</th><th class="num">Full SR</th><th class="num">Full MDD</th><th class="num">OOS 2020+ SR</th><th class="num">OOS MDD</th><th class="num">ปี 2020</th><th class="num">ปี 2022</th></tr></thead>
      <tbody>${cp.rows.map((r) => `
        <tr style="${r.key === "HAR_HAWKES" ? "background:rgba(16,185,129,0.08);" : ""}">
          <td><strong>${_escHtml(r.label)}</strong></td>
          <td class="num">${fmtNum(r.full.cagr_pct, 1, "%")}</td>
          <td class="num">${fmtNum(r.full.vol_pct, 1, "%")}</td>
          <td class="num ${r.key === "HAR_HAWKES" ? "text-emerald" : ""}"><strong>${fmtNum(r.full.sharpe, 2)}</strong></td>
          <td class="num text-rose">${fmtNum(r.full.max_dd_pct, 1, "%")}</td>
          <td class="num ${r.key === "HAR_HAWKES" ? "text-cyan" : ""}"><strong>${fmtNum(r.oos.sharpe, 2)}</strong></td>
          <td class="num text-rose">${fmtNum(r.oos.max_dd_pct, 1, "%")}</td>
          <td class="num">${fmtSigned(r.ret_2020_pct, 1, "%")}</td>
          <td class="num">${fmtSigned(r.ret_2022_pct, 1, "%")}</td>
        </tr>
      `).join("")}</tbody>
    `;
  }
}

function renderMsTailsAndCopula(rep) {
  const hr = rep.hill_tails || [];
  if ($("ms-hill-table")) {
    $("ms-hill-table").innerHTML = hr.length ? `
      <thead><tr><th>Asset</th><th class="num">Hill α</th><th>Tail Class</th><th class="num">≥3σ</th><th class="num">≥4σ</th><th class="num">≥5σ</th><th class="num">≥6σ</th><th class="num">Worst Day</th></tr></thead>
      <tbody>${hr.map((r) => `
        <tr>
          <td><strong>${_escHtml(r.symbol)}</strong></td>
          <td class="num ${r.hill_alpha < 3.0 ? "text-rose" : (r.hill_alpha < 4.0 ? "text-amber" : "text-emerald")}"><strong>${fmtNum(r.hill_alpha, 2)}</strong></td>
          <td style="font-size:10px;">${_escHtml(r.tail_class)}</td>
          <td class="num">${r.cnt_3s}</td>
          <td class="num text-amber">${r.cnt_4s}</td>
          <td class="num text-rose">${r.cnt_5s}</td>
          <td class="num text-rose"><strong>${r.cnt_6s}</strong></td>
          <td class="num text-rose">${fmtNum(r.worst_day_pct, 1, "%")} (${r.worst_sigma}σ)</td>
        </tr>
      `).join("")}</tbody>
    ` : "";
  }
  const sc = rep.spy_sigma_chart || {};
  if ($("ms-sigma-chip") && sc.years) $("ms-sigma-chip").textContent = `${sc.years} ปีข้อมูลจริง`;
  const chSig = getOrCreateChart("chart-ms-sigma");
  if (chSig && (sc.labels || []).length) {
    chSig.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 10.5 } },
      legend: { data: ["เกิดจริง (SPY)", "ทำนายโดย Gaussian"], textStyle: { color: "#cbd5e1", fontSize: 10 }, top: 0 },
      grid: { left: 42, right: 16, top: 28, bottom: 26 },
      xAxis: { type: "category", data: sc.labels, axisLabel: { color: "#cbd5e1", fontSize: 10 } },
      yAxis: { type: "value", axisLabel: { color: "#94a3b8", fontSize: 9.5 }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [
        { name: "เกิดจริง (SPY)", type: "bar", itemStyle: { color: "#f43f5e", borderRadius: [4, 4, 0, 0] }, data: sc.observed_actual },
        { name: "ทำนายโดย Gaussian", type: "bar", itemStyle: { color: "#38bdf8", borderRadius: [4, 4, 0, 0] }, data: sc.gaussian_expected },
      ],
    }, true);
  }

  const tc = rep.t_copula || [];
  if ($("ms-copula-table")) {
    $("ms-copula-table").innerHTML = tc.length ? `
      <thead><tr><th>Pair</th><th class="num">ρ</th><th class="num">df (ν)</th><th class="num">t-Copula λ<sub>L</sub></th><th class="num">Empirical 5%</th><th>สรุปความเสี่ยงวิกฤต</th></tr></thead>
      <tbody>${tc.map((r) => `
        <tr>
          <td><strong>${_escHtml(r.pair)}</strong></td>
          <td class="num">${fmtSigned(r.rho, 2)}</td>
          <td class="num">${fmtNum(r.df_nu, 1)}</td>
          <td class="num ${r.t_lam_l_pct >= 30 ? "text-rose" : (r.t_lam_l_pct >= 12 ? "text-amber" : "text-emerald")}"><strong>${fmtNum(r.t_lam_l_pct, 1, "%")}</strong></td>
          <td class="num text-cyan">${fmtNum(r.emp_tail5_pct, 1, "%")}</td>
          <td style="font-size:10.5px;">${_escHtml(r.verdict_th)}</td>
        </tr>
      `).join("")}</tbody>
    ` : "";
  }
  const chCop = getOrCreateChart("chart-ms-copula");
  if (chCop && tc.length) {
    chCop.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 10.5 } },
      legend: { data: ["t-Copula λL (%)", "Empirical Bottom 5% (%)"], textStyle: { color: "#cbd5e1", fontSize: 10 }, top: 0 },
      grid: { left: 42, right: 16, top: 28, bottom: 32 },
      xAxis: { type: "category", data: tc.map((r) => r.pair), axisLabel: { color: "#94a3b8", fontSize: 9, rotate: 18 } },
      yAxis: { type: "value", axisLabel: { color: "#94a3b8", fontSize: 9.5, formatter: (v) => `${v}%` }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [
        { name: "t-Copula λL (%)", type: "bar", itemStyle: { color: "#f59e0b", borderRadius: [4, 4, 0, 0] }, data: tc.map((r) => r.t_lam_l_pct) },
        { name: "Empirical Bottom 5% (%)", type: "bar", itemStyle: { color: "#38bdf8", borderRadius: [4, 4, 0, 0] }, data: tc.map((r) => r.emp_tail5_pct) },
      ],
    }, true);
  }
}

function renderMsStatTests(rep) {
  const rows = rep.stat_tests || [];
  if ($("ms-stat-table")) {
    $("ms-stat-table").innerHTML = rows.length ? `
      <thead><tr><th>Asset</th><th class="num">ADF Level t</th><th>Level</th><th class="num">ADF Return t</th><th>Return</th><th class="num">Ljung-Box Q (p)</th><th class="num">Jarque-Bera (p)</th><th class="num">ARCH-LM (p)</th><th>ข้อสรุปการใช้โมเดล</th></tr></thead>
      <tbody>${rows.map((r) => `
        <tr>
          <td><strong>${_escHtml(r.symbol)}</strong></td>
          <td class="num">${fmtNum(r.adf_lvl_t, 2)}</td>
          <td><span class="badge ${r.adf_lvl_nonstat ? "badge-rescue" : "badge-pass"}" style="font-size:9px;">${r.adf_lvl_nonstat ? "NON-STAT" : "STAT"}</span></td>
          <td class="num text-emerald">${fmtNum(r.adf_ret_t, 1)}</td>
          <td><span class="badge ${r.adf_ret_stat ? "badge-pass" : "badge-fail"}" style="font-size:9px;">${r.adf_ret_stat ? "STAT ✓" : "FAIL"}</span></td>
          <td class="num ${r.lb_sig ? "text-cyan" : ""}">${fmtNum(r.lb_q, 1)} (${_escHtml(r.lb_p_txt)})</td>
          <td class="num text-rose">${Number(r.jb_stat).toLocaleString()} (${_escHtml(r.jb_p_txt)})</td>
          <td class="num text-amber">${fmtNum(r.arch_lm, 1)} (${_escHtml(r.arch_p_txt)})</td>
          <td style="font-size:10.5px;">${_escHtml(r.verdict_th)}</td>
        </tr>
      `).join("")}</tbody>
    ` : "";
  }
}

function renderMsBayesian(res) {
  if (!res || res.error) return;
  if ($("ms-bayes-badge")) $("ms-bayes-badge").textContent = res.verdict || "-";
  const pCls = res.post_adj_pct >= 60 ? "text-emerald" : (res.post_adj_pct >= 30 ? "text-amber" : "text-rose");
  if ($("ms-bayes-kpis")) {
    $("ms-bayes-kpis").innerHTML = `
      <div class="kpi-card" style="padding:7px 9px;"><div class="kpi-label">Posterior รอบเดียว</div><div class="kpi-value text-cyan" style="font-size:15px;">${fmtNum(res.single_post_pct, 1, "%")}</div></div>
      <div class="kpi-card" style="padding:7px 9px;"><div class="kpi-label">Adjusted (N=${res.n_trials})</div><div class="kpi-value ${pCls}" style="font-size:15px;">${fmtNum(res.post_adj_pct, 1, "%")}</div></div>
      <div class="kpi-card" style="padding:7px 9px;"><div class="kpi-label">โอกาสหลอก (FDR)</div><div class="kpi-value text-rose" style="font-size:15px;">${fmtNum(res.fdr_pct, 1, "%")}</div></div>
    `;
  }
  if ($("ms-bayes-note")) $("ms-bayes-note").textContent = res.summary_th || "";
  const ch = getOrCreateChart("chart-ms-bayes");
  if (ch && (res.trial_counts || []).length) {
    ch.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 10.5 } },
      legend: { data: ["โอกาสเก่งจริง (%)", "โอกาสหลอก FDR (%)"], textStyle: { color: "#cbd5e1", fontSize: 9.5 }, top: 0 },
      grid: { left: 42, right: 14, top: 26, bottom: 24 },
      xAxis: { type: "category", data: res.trial_counts.map((x) => `${x} รอบ`), axisLabel: { color: "#94a3b8", fontSize: 9 } },
      yAxis: { type: "value", min: 0, max: 100, axisLabel: { color: "#94a3b8", fontSize: 9, formatter: (v) => `${v}%` }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [
        { name: "โอกาสเก่งจริง (%)", type: "line", smooth: true, lineStyle: { color: "#10b981", width: 2.2 }, itemStyle: { color: "#10b981" }, data: res.post_curve_pct },
        { name: "โอกาสหลอก FDR (%)", type: "line", smooth: true, lineStyle: { color: "#f43f5e", width: 2.0, type: "dashed" }, itemStyle: { color: "#f43f5e" }, data: res.fdr_curve_pct },
      ],
    }, true);
  }
}

function renderMsFeeDrag(res) {
  if (!res || res.error) return;
  if ($("ms-fee-badge")) $("ms-fee-badge").textContent = `${res.asset_label} • 0/0 vs ${res.mgmt_fee_pct}/${res.perf_fee_pct}`;
  if ($("ms-fee-kpis")) {
    $("ms-fee-kpis").innerHTML = `
      <div class="kpi-card" style="padding:7px 9px;"><div class="kpi-label">ทำเอง (0/0)</div><div class="kpi-value text-emerald" style="font-size:15px;">$${Number(res.final_gross_usd).toLocaleString()}</div><div class="kpi-sub">${res.gross_mult}× (${fmtNum(res.gross_cagr_pct, 1, "%")}/yr)</div></div>
      <div class="kpi-card" style="padding:7px 9px;"><div class="kpi-label">หลังหัก HWM Fee</div><div class="kpi-value text-amber" style="font-size:15px;">$${Number(res.final_net_usd).toLocaleString()}</div><div class="kpi-sub">${res.net_mult}× (${fmtNum(res.net_cagr_pct, 1, "%")}/yr)</div></div>
      <div class="kpi-card" style="padding:7px 9px;"><div class="kpi-label">ค่าธรรมเนียมรวม</div><div class="kpi-value text-rose" style="font-size:15px;">$${Number(res.total_fees_usd).toLocaleString()}</div><div class="kpi-sub">กินกำไรไป ${fmtNum(res.manager_profit_share_pct, 1, "%")}</div></div>
    `;
  }
  if ($("ms-fee-note")) $("ms-fee-note").textContent = res.summary_th || "";
  const ch = getOrCreateChart("chart-ms-fee");
  if (ch && (res.dates || []).length) {
    ch.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 10.5 } },
      legend: { data: ["ทำเอง (0/0)", `หลังหัก ${res.mgmt_fee_pct}/${res.perf_fee_pct} HWM`], textStyle: { color: "#cbd5e1", fontSize: 9.5 }, top: 0 },
      grid: { left: 52, right: 14, top: 26, bottom: 24 },
      xAxis: { type: "category", data: res.dates, axisLabel: { color: "#94a3b8", fontSize: 9 } },
      yAxis: { type: "value", scale: true, axisLabel: { color: "#94a3b8", fontSize: 9, formatter: (v) => `$${Number(v).toLocaleString()}` }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [
        { name: "ทำเอง (0/0)", type: "line", showSymbol: false, lineStyle: { color: "#10b981", width: 2.2 }, data: res.gross_nav },
        { name: `หลังหัก ${res.mgmt_fee_pct}/${res.perf_fee_pct} HWM`, type: "line", showSymbol: false, lineStyle: { color: "#f43f5e", width: 2.0, type: "dashed" }, data: res.net_nav },
      ],
    }, true);
  }
}

async function runMsBayesianLive() {
  const btn = $("btn-ms-bayes-run");
  if (btn) { btn.disabled = true; btn.textContent = "⏳"; }
  try {
    const res = await apiFetch("/api/cockpit/medsoopa-calc", {
      method: "POST",
      body: JSON.stringify({
        mode: "bayesian",
        prior_pct: Number($("ms-bayes-prior")?.value || 5),
        power_pct: Number($("ms-bayes-power")?.value || 80),
        alpha_pct: Number($("ms-bayes-alpha")?.value || 5),
        n_trials: Number($("ms-bayes-trials")?.value || 50),
      }),
    });
    renderMsBayesian(res);
  } catch (err) {
    showToast(`คำนวณ Bayesian ไม่สำเร็จ: ${err.message}`);
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = "คำนวณ"; }
  }
}

async function runMsFeeDragLive() {
  const btn = $("btn-ms-fee-run");
  if (btn) { btn.disabled = true; btn.textContent = "⏳"; }
  try {
    const res = await apiFetch("/api/cockpit/medsoopa-calc", {
      method: "POST",
      body: JSON.stringify({
        mode: "fee_drag",
        asset: $("ms-fee-asset")?.value || "SPY",
        mgmt_fee_pct: Number($("ms-fee-mgmt")?.value ?? 2),
        perf_fee_pct: Number($("ms-fee-perf")?.value ?? 20),
        capital_usd: Number($("ms-fee-cap")?.value || 10000),
      }),
    });
    renderMsFeeDrag(res);
  } catch (err) {
    showToast(`จำลองค่าธรรมเนียม HWM ไม่สำเร็จ: ${err.message}`);
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = "จำลอง"; }
  }
}

$("ms-subtabs")?.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-mstab]");
  if (!btn) return;
  STATE.msSubTab = btn.dataset.mstab;
  _syncMedsoopaSubTabs();
  requestAnimationFrame(() => resizeVisibleCharts());
});
$("btn-ms-bayes-run")?.addEventListener("click", runMsBayesianLive);
$("btn-ms-fee-run")?.addEventListener("click", runMsFeeDragLive);

// ===========================================================================
// System 14: Global Free-Data Intel (6 Verified Zero-Key Institutional Feeds)
// ===========================================================================
async function loadCockpitGlobalIntel(force = false) {
  try {
    const rep = await apiFetch(force ? "/api/cockpit/global-intel?refresh=1" : "/api/cockpit/global-intel");
    STATE.cockpitGlobalIntel = rep;
    if (STATE.fqErrors) delete STATE.fqErrors.global_intel;
    renderCockpitGlobalIntel(rep);
    if (_cockpitConsensusSettled) renderCockpitConsensus();
    return rep;
  } catch (err) {
    const msg = err?.message || "Network error";
    if (STATE.fqErrors) STATE.fqErrors.global_intel = msg;
    if ($("gi-status-badge")) $("gi-status-badge").textContent = "OFFLINE / ERROR";
    if (_cockpitConsensusSettled) renderCockpitConsensus();
    showToast(`โหลด Global Free Intel ไม่สำเร็จ: ${msg}`, 4200);
    return null;
  }
}

function _syncGlobalIntelSubTabs() {
  const tab = STATE.giSubTab || "audit";
  document.querySelectorAll("#gi-subtabs button").forEach((b) => {
    b.classList.toggle("active", b.dataset.gitab === tab);
  });
  $("gi-pane-audit")?.classList.toggle("hidden", tab !== "audit");
  $("gi-pane-liquidity")?.classList.toggle("hidden", tab !== "liquidity");
  $("gi-pane-cot")?.classList.toggle("hidden", tab !== "cot");
  $("gi-pane-onchain")?.classList.toggle("hidden", tab !== "onchain");
}

function renderCockpitGlobalIntel(rep) {
  if (!rep) return;
  const ul = rep.usd_liquidity || {};
  const cot = rep.cftc_cot || {};
  const df = rep.defillama || {};
  const mp = rep.mempool || {};
  const st = rep.sentiment || {};

  if ($("gi-status-badge")) {
    $("gi-status-badge").textContent = `${rep.live_count ?? 0}/${rep.total_sources ?? 6} LIVE • ${rep.adopted_count ?? 6} ADOPTED / ${rep.skipped_count ?? 5} SKIPPED`;
  }
  if ($("gi-top-kpis")) {
    const scCls = (rep.composite_score ?? 50) >= 62 ? "text-emerald" : ((rep.composite_score ?? 50) <= 42 ? "text-rose" : "text-amber");
    const lqCls = ul.regime === "EXPANDING" ? "text-emerald" : (ul.regime === "CONTRACTING" ? "text-rose" : "text-cyan");
    const hrCls = mp.ribbon_status === "MINER_CAPITULATION" ? "text-rose" : (mp.ribbon_status === "RECOVERY_BUY" ? "text-emerald" : "text-cyan");
    $("gi-top-kpis").innerHTML = `
      <div class="kpi-card"><div class="kpi-label">Global Risk-On Composite</div><div class="kpi-value ${scCls}" style="font-size:17px;">${rep.composite_score ?? "-"}/100 <span style="font-size:11px;">${_escHtml(rep.composite_regime || "-")}</span></div><div class="kpi-sub">${(rep.drivers_th || []).length} สัญญาณขับเคลื่อนหลัก</div></div>
      <div class="kpi-card"><div class="kpi-label">USD Net Liquidity (Fed−TGA−RRP)</div><div class="kpi-value ${lqCls}" style="font-size:16px;">${ul.net_liq_t != null ? `$${fmtNum(ul.net_liq_t, 3)}T` : "-"} <span style="font-size:11px;">(${fmtSigned(ul.chg_90d_pct, 2, "%")})</span></div><div class="kpi-sub">SOFR ${fmtNum(ul.sofr_pct, 2, "%")} • Spread ${fmtSigned(ul.sofr_effr_spread_bps, 1, " bps")}</div></div>
      <div class="kpi-card"><div class="kpi-label">CFTC COT Extremes (9 Futures)</div><div class="kpi-value text-amber" style="font-size:16px;">${cot.crowded_long_count ?? 0} Crowded / ${cot.washed_out_count ?? 0} Washed</div><div class="kpi-sub">รายงาน ณ ${_escHtml(cot.report_date || "-")}</div></div>
      <div class="kpi-card"><div class="kpi-label">Crypto F&amp;G / Hash Ribbons</div><div class="kpi-value ${hrCls}" style="font-size:15px;">F&amp;G ${st.fng_value ?? "-"} • ${_escHtml(mp.ribbon_status || "-")}</div><div class="kpi-sub">Stablecoins ${df.total_usd_b != null ? `$${fmtNum(df.total_usd_b, 1)}B` : "-"} (${fmtSigned(df.chg_30d_pct, 2, "%")}/30d)</div></div>
    `;
  }

  renderGiAudit(rep);
  renderGiLiquidity(rep);
  renderGiCot(rep);
  renderGiOnchain(rep);
  _syncGlobalIntelSubTabs();
  requestAnimationFrame(() => resizeVisibleCharts());
}

function renderGiAudit(rep) {
  if ($("gi-asset-guidance")) {
    $("gi-asset-guidance").innerHTML = (rep.asset_guidance || []).map((g) => {
      const col = g.bias === "SUPPORTIVE" || g.bias === "CONSTRUCTIVE" || g.bias === "ACCUMULATE"
        ? "#10b981"
        : (g.bias === "CROWDED_WATCH" || g.bias === "CAUTIOUS_DCA" ? "#f59e0b" : "#38bdf8");
      return `
        <div class="regen-item-card" style="border-left:3px solid ${col};">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;">
            <strong>${_escHtml(g.asset)}</strong>
            <span class="badge badge-branch" style="font-size:9.5px;color:${col};border-color:${col};">${_escHtml(g.bias)}</span>
          </div>
          <div style="font-size:11px;color:#cbd5e1;margin-top:4px;line-height:1.45;">${_escHtml(g.note_th)}</div>
        </div>
      `;
    }).join("");
  }
  if ($("gi-audit-table")) {
    const rows = rep.source_audit_rows || [];
    $("gi-audit-table").innerHTML = `
      <thead><tr><th>แหล่งข้อมูลฟรีทั่วโลก (Zero API Key)</th><th>หมวด</th><th>ผลคัดกรอง</th><th>เกรด</th><th>สถานะ</th><th>Latency</th><th>ผลพิสูจน์เชิงปริมาณ (Empirical Proof)</th><th>เหตุผล</th></tr></thead>
      <tbody>${rows.map((r) => `
        <tr style="${r.decision === "ADOPTED" ? "background:rgba(16,185,129,0.05);" : "opacity:0.78;"}">
          <td><strong>${_escHtml(r.source)}</strong></td>
          <td style="font-size:10.5px;">${_escHtml(r.category)}</td>
          <td><span class="badge ${r.decision === "ADOPTED" ? "badge-pass" : "badge-fail"}" style="font-size:9px;">${_escHtml(r.decision)}</span></td>
          <td class="num"><strong>${_escHtml(r.grade)}</strong></td>
          <td style="font-size:10px;font-family:var(--font-mono);">${_escHtml(r.status)}</td>
          <td class="num" style="font-size:10.5px;">${_escHtml(r.latency)}</td>
          <td style="font-size:10.5px;color:#e2e8f0;">${_escHtml(r.edge_proof_th)}</td>
          <td style="font-size:10.5px;color:var(--text-muted);">${_escHtml(r.reason_th)}</td>
        </tr>
      `).join("")}</tbody>
    `;
  }
}

function renderGiLiquidity(rep) {
  const ul = rep.usd_liquidity || {};
  const lp = (rep.empirical_proofs || {}).liquidity || {};
  if ($("gi-liq-chip")) $("gi-liq-chip").textContent = `ณ ${ul.as_of_date || "-"} • ${ul.regime || "-"}`;
  if ($("gi-liq-kpis")) {
    $("gi-liq-kpis").innerHTML = `
      <div class="kpi-card"><div class="kpi-label">Fed SOMA Assets</div><div class="kpi-value text-cyan" style="font-size:16px;">${ul.soma_t != null ? `$${fmtNum(ul.soma_t, 3)}T` : "-"}</div><div class="kpi-sub">งบดุลหลักทรัพย์ NY Fed</div></div>
      <div class="kpi-card"><div class="kpi-label">Treasury TGA / RRP</div><div class="kpi-value text-amber" style="font-size:15px;">$${fmtNum(ul.tga_b, 0)}B / $${fmtNum(ul.rrp_b, 1)}B</div><div class="kpi-sub">เงินพักที่หักออกจากระบบ</div></div>
      <div class="kpi-card"><div class="kpi-label">Net Liq 30d / 90d Change</div><div class="kpi-value ${(ul.chg_90d_b ?? 0) >= 0 ? "text-emerald" : "text-rose"}" style="font-size:15px;">${fmtSigned(ul.chg_30d_b, 0, "B")} / ${fmtSigned(ul.chg_90d_b, 0, "B")}</div><div class="kpi-sub">90d: ${fmtSigned(ul.chg_90d_pct, 2, "%")}</div></div>
      <div class="kpi-card"><div class="kpi-label">US Public Debt / EFFR</div><div class="kpi-value" style="font-size:15px;">${ul.debt_total_t != null ? `$${fmtNum(ul.debt_total_t, 2)}T` : "-"}</div><div class="kpi-sub">EFFR ${fmtNum(ul.effr_pct, 2, "%")} • SOFR ${fmtNum(ul.sofr_pct, 2, "%")}</div></div>
    `;
  }
  const ch = ul.chart || {};
  const chLiq = getOrCreateChart("chart-gi-liq");
  if (chLiq && (ch.dates || []).length) {
    const series = [
      { name: "USD Net Liquidity ($T)", type: "line", showSymbol: false, lineStyle: { color: "#10b981", width: 2.4 }, data: ch.net_liq_t },
    ];
    if (ch.spy_norm) series.push({ name: "SPY (Base 100)", type: "line", yAxisIndex: 1, showSymbol: false, lineStyle: { color: "#38bdf8", width: 1.7 }, data: ch.spy_norm });
    if (ch.btc_norm) series.push({ name: "BTC (Base 100)", type: "line", yAxisIndex: 1, showSymbol: false, lineStyle: { color: "#f59e0b", width: 1.6, type: "dashed" }, data: ch.btc_norm });
    chLiq.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 10.5 } },
      legend: { data: series.map((s) => s.name), textStyle: { color: "#cbd5e1", fontSize: 9.5 }, top: 0 },
      grid: { left: 46, right: 48, top: 30, bottom: 26 },
      xAxis: { type: "category", data: ch.dates, axisLabel: { color: "#94a3b8", fontSize: 9 } },
      yAxis: [
        { type: "value", scale: true, axisLabel: { color: "#10b981", fontSize: 9, formatter: (v) => `$${v}T` }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
        { type: "value", scale: true, axisLabel: { color: "#38bdf8", fontSize: 9 }, splitLine: { show: false } },
      ],
      series,
    }, true);
  }
  const chPf = getOrCreateChart("chart-gi-liq-proof");
  if (chPf && lp.available) {
    if ($("gi-liq-proof-chip")) $("gi-liq-proof-chip").textContent = `n=${lp.n_days} วัน (${lp.expanding_n} ขยาย / ${lp.contracting_n} หด)`;
    chPf.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 10.5 } },
      legend: { data: ["Liquidity ขยายตัว (>0%/90d)", "Liquidity หดตัว (≤0%/90d)"], textStyle: { color: "#cbd5e1", fontSize: 10 }, top: 0 },
      grid: { left: 44, right: 16, top: 30, bottom: 28 },
      xAxis: { type: "category", data: ["SPY (60d Fwd)", "BTC (60d Fwd)"], axisLabel: { color: "#cbd5e1", fontSize: 10.5 } },
      yAxis: { type: "value", axisLabel: { color: "#94a3b8", fontSize: 9.5, formatter: (v) => `${v}%` }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [
        { name: "Liquidity ขยายตัว (>0%/90d)", type: "bar", itemStyle: { color: "#10b981", borderRadius: [4, 4, 0, 0] }, data: [lp.spy_expanding_pct, lp.btc_expanding_pct] },
        { name: "Liquidity หดตัว (≤0%/90d)", type: "bar", itemStyle: { color: "#f43f5e", borderRadius: [4, 4, 0, 0] }, data: [lp.spy_contracting_pct, lp.btc_contracting_pct] },
      ],
    }, true);
  }
}

function renderGiCot(rep) {
  const cot = rep.cftc_cot || {};
  const ms = cot.markets || [];
  if ($("gi-cot-date")) $("gi-cot-date").textContent = `CFTC ณ ${cot.report_date || "-"}`;
  if ($("gi-cot-table")) {
    $("gi-cot-table").innerHTML = ms.length ? `
      <thead><tr><th>ตลาด</th><th class="num">Spec Net</th><th class="num">WoW</th><th class="num">% OI</th><th class="num">3Y Idx</th><th>สถานะ</th></tr></thead>
      <tbody>${ms.map((m) => `
        <tr>
          <td><strong>${_escHtml(m.label)}</strong><div style="font-size:9.5px;color:var(--text-muted);">${_escHtml(m.category)} • Comm ${Number(m.comm_net).toLocaleString()}</div></td>
          <td class="num ${m.spec_net >= 0 ? "text-emerald" : "text-rose"}" style="font-family:var(--font-mono);">${m.spec_net >= 0 ? "+" : ""}${Number(m.spec_net).toLocaleString()}</td>
          <td class="num ${m.wow_change >= 0 ? "text-cyan" : "text-amber"}" style="font-family:var(--font-mono);font-size:10px;">${m.wow_change >= 0 ? "+" : ""}${Number(m.wow_change).toLocaleString()}</td>
          <td class="num">${fmtSigned(m.spec_net_pct_oi, 1, "%")}</td>
          <td class="num"><strong>${fmtNum(m.cot_index_3y, 1)}%</strong></td>
          <td><span class="badge ${m.status === "CROWDED_LONG" ? "badge-fail" : (m.status === "WASHED_OUT_SHORT" ? "badge-pass" : "badge-branch")}" style="font-size:9px;">${_escHtml(m.status)}</span></td>
        </tr>
      `).join("")}</tbody>
    ` : "";
  }
  const chCot = getOrCreateChart("chart-gi-cot");
  if (chCot && ms.length) {
    const rev = [...ms].reverse();
    chCot.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 10.5 } },
      grid: { left: 122, right: 20, top: 18, bottom: 26 },
      xAxis: { type: "value", min: 0, max: 100, axisLabel: { color: "#94a3b8", fontSize: 9.5, formatter: (v) => `${v}%` }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      yAxis: { type: "category", data: rev.map((m) => m.label), axisLabel: { color: "#cbd5e1", fontSize: 9.5 } },
      series: [{
        type: "bar",
        barMaxWidth: 20,
        data: rev.map((m) => ({
          value: m.cot_index_3y,
          itemStyle: { color: m.cot_index_3y >= 85 ? "#f43f5e" : (m.cot_index_3y <= 15 ? "#10b981" : "#38bdf8"), borderRadius: [0, 4, 4, 0] },
        })),
        markLine: {
          symbol: "none", silent: true,
          data: [
            { xAxis: 15, lineStyle: { color: "#10b981", type: "dashed" }, label: { formatter: "15% Low", color: "#34d399", fontSize: 9 } },
            { xAxis: 85, lineStyle: { color: "#f43f5e", type: "dashed" }, label: { formatter: "85% High", color: "#fb7185", fontSize: 9 } },
          ],
        },
      }],
    }, true);
  }
}

function renderGiOnchain(rep) {
  const df = rep.defillama || {};
  const mp = rep.mempool || {};
  const st = rep.sentiment || {};
  const cr = rep.crowding || {};
  const btcCr = (cr.rows || []).find((x) => x.symbol === "BTCUSDT") || {};

  if ($("gi-oc-kpis")) {
    const fngCls = (st.fng_value ?? 50) <= 25 ? "text-rose" : ((st.fng_value ?? 50) >= 75 ? "text-amber" : "text-cyan");
    const hrCls = mp.ribbon_status === "MINER_CAPITULATION" ? "text-rose" : "text-emerald";
    $("gi-oc-kpis").innerHTML = `
      <div class="kpi-card"><div class="kpi-label">Stablecoin Dry Powder</div><div class="kpi-value text-emerald" style="font-size:16px;">${df.total_usd_b != null ? `$${fmtNum(df.total_usd_b, 2)}B` : "-"}</div><div class="kpi-sub">30d ${fmtSigned(df.chg_30d_b, 2, "B")} (${fmtSigned(df.chg_30d_pct, 2, "%")}) • TVL $${fmtNum(df.tvl_b, 1)}B</div></div>
      <div class="kpi-card"><div class="kpi-label">BTC Hashrate &amp; Diff Retarget</div><div class="kpi-value ${hrCls}" style="font-size:15.5px;">${fmtNum(mp.current_eh, 1)} EH/s <span style="font-size:11px;">(${fmtSigned(mp.spread_pct, 1, "%")})</span></div><div class="kpi-sub">${_escHtml(mp.ribbon_status || "-")} • Diff ${fmtSigned(mp.difficulty_change_pct, 2, "%")} (${mp.difficulty_progress_pct}%)</div></div>
      <div class="kpi-card"><div class="kpi-label">Fear &amp; Greed / Dominance</div><div class="kpi-value ${fngCls}" style="font-size:15.5px;">${st.fng_value ?? "-"} (${_escHtml(st.fng_class || "-")})</div><div class="kpi-sub">BTC Dom ${fmtNum(st.btc_dom_pct, 1, "%")} • ETH ${fmtNum(st.eth_dom_pct, 1, "%")}</div></div>
      <div class="kpi-card"><div class="kpi-label">BTC Top Trader vs Retail</div><div class="kpi-value ${(btcCr.smart_vs_retail_gap_pct ?? 0) < -5 ? "text-rose" : "text-cyan"}" style="font-size:15.5px;">${btcCr.top_long_pct ?? "-"}% vs ${btcCr.retail_long_pct ?? "-"}%</div><div class="kpi-sub">Gap: ${fmtSigned(btcCr.smart_vs_retail_gap_pct, 1, "%")} • ${_escHtml(btcCr.signal || "-")}</div></div>
    `;
  }

  // Hash Ribbons chart
  const hc = mp.chart || {};
  const chHr = getOrCreateChart("chart-gi-hash");
  if (chHr && (hc.dates || []).length) {
    if ($("gi-hr-chip")) $("gi-hr-chip").textContent = `${mp.ribbon_status} (${mp.days_in_state}d)`;
    chHr.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 10.5 } },
      legend: { data: ["Hashrate (EH/s)", "SMA 30d", "SMA 60d"], textStyle: { color: "#cbd5e1", fontSize: 9.5 }, top: 0 },
      grid: { left: 48, right: 14, top: 28, bottom: 24 },
      xAxis: { type: "category", data: hc.dates, axisLabel: { color: "#94a3b8", fontSize: 9 } },
      yAxis: { type: "value", scale: true, axisLabel: { color: "#94a3b8", fontSize: 9 }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [
        { name: "Hashrate (EH/s)", type: "line", showSymbol: false, lineStyle: { color: "rgba(148,163,184,0.4)", width: 1 }, data: hc.hr_eh },
        { name: "SMA 30d", type: "line", showSymbol: false, lineStyle: { color: "#10b981", width: 2.0 }, data: hc.sma30 },
        { name: "SMA 60d", type: "line", showSymbol: false, lineStyle: { color: "#f43f5e", width: 1.8, type: "dashed" }, data: hc.sma60 },
      ],
    }, true);
  }

  // Stablecoin supply chart
  const sc = df.chart || {};
  const chSt = getOrCreateChart("chart-gi-stable");
  if (chSt && (sc.dates || []).length) {
    if ($("gi-st-chip")) $("gi-st-chip").textContent = `${df.flow_regime} (${fmtSigned(df.chg_30d_pct, 2, "%")})`;
    chSt.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 10.5 } },
      legend: { data: ["Supply ($B)", "30d Flow (%)"], textStyle: { color: "#cbd5e1", fontSize: 9.5 }, top: 0 },
      grid: { left: 48, right: 42, top: 28, bottom: 24 },
      xAxis: { type: "category", data: sc.dates, axisLabel: { color: "#94a3b8", fontSize: 9 } },
      yAxis: [
        { type: "value", scale: true, axisLabel: { color: "#10b981", fontSize: 9, formatter: (v) => `$${v}B` }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
        { type: "value", axisLabel: { color: "#38bdf8", fontSize: 9, formatter: (v) => `${v}%` }, splitLine: { show: false } },
      ],
      series: [
        { name: "Supply ($B)", type: "line", showSymbol: false, areaStyle: { color: "rgba(16,185,129,0.12)" }, lineStyle: { color: "#10b981", width: 2.2 }, data: sc.supply_b },
        { name: "30d Flow (%)", type: "bar", yAxisIndex: 1, itemStyle: { color: "rgba(56,189,248,0.45)" }, data: sc.chg30_pct },
      ],
    }, true);
  }

  // Fear & Greed chart
  const fc = st.chart || {};
  const chFg = getOrCreateChart("chart-gi-fng");
  if (chFg && (fc.dates || []).length) {
    if ($("gi-fng-chip")) $("gi-fng-chip").textContent = `30d Avg: ${st.fng_avg_30d ?? "-"}`;
    chFg.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 10.5 } },
      grid: { left: 36, right: 16, top: 20, bottom: 24 },
      xAxis: { type: "category", data: fc.dates, axisLabel: { color: "#94a3b8", fontSize: 9 } },
      yAxis: { type: "value", min: 0, max: 100, axisLabel: { color: "#94a3b8", fontSize: 9 }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [{
        name: "F&G Index",
        type: "line",
        showSymbol: false,
        smooth: true,
        lineStyle: { color: "#f59e0b", width: 2.2 },
        areaStyle: { color: "rgba(245,158,11,0.12)" },
        data: fc.values,
        markLine: {
          symbol: "none", silent: true,
          data: [
            { yAxis: 20, lineStyle: { color: "#f43f5e", type: "dashed" }, label: { formatter: "20 Fear", color: "#fb7185", fontSize: 9 } },
            { yAxis: 80, lineStyle: { color: "#10b981", type: "dashed" }, label: { formatter: "80 Greed", color: "#34d399", fontSize: 9 } },
          ],
        },
      }],
    }, true);
  }

  // Binance crowding table
  if ($("gi-crowding-table")) {
    const rows = cr.rows || [];
    $("gi-crowding-table").innerHTML = rows.length ? `
      <thead><tr><th>Symbol</th><th class="num">Top Trader Long%</th><th class="num">Retail Long%</th><th class="num">Gap</th><th>สัญญาณ Crowding</th></tr></thead>
      <tbody>${rows.map((r) => `
        <tr>
          <td><strong>${_escHtml(r.symbol)}</strong></td>
          <td class="num text-cyan">${fmtNum(r.top_long_pct, 1, "%")} (${r.top_ls_ratio})</td>
          <td class="num">${fmtNum(r.retail_long_pct, 1, "%")} (${r.retail_ls_ratio})</td>
          <td class="num ${r.smart_vs_retail_gap_pct <= -7 ? "text-rose" : (r.smart_vs_retail_gap_pct >= 7 ? "text-emerald" : "")}"><strong>${fmtSigned(r.smart_vs_retail_gap_pct, 1, "%")}</strong></td>
          <td><span class="badge ${r.signal === "RETAIL_CROWDED_LONG" ? "badge-fail" : (r.signal === "WHALES_ACCUMULATING" ? "badge-pass" : "badge-branch")}" style="font-size:9px;">${_escHtml(r.signal)}</span></td>
        </tr>
      `).join("")}</tbody>
    ` : "";
  }
}

$("gi-subtabs")?.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-gitab]");
  if (!btn) return;
  STATE.giSubTab = btn.dataset.gitab;
  _syncGlobalIntelSubTabs();
  requestAnimationFrame(() => resizeVisibleCharts());
});

$("btn-gi-refresh")?.addEventListener("click", async () => {
  const btn = $("btn-gi-refresh");
  if (btn) { btn.disabled = true; btn.classList.add("is-loading"); btn.setAttribute("aria-busy", "true"); btn.textContent = "กำลังดึงข้อมูลฟรีทั่วโลก..."; }
  const res = await loadCockpitGlobalIntel(true);
  if (btn) { btn.disabled = false; btn.classList.remove("is-loading"); btn.removeAttribute("aria-busy"); btn.textContent = "🔄 รีเฟรชข้อมูลฟรีทั่วโลกสด"; }
  if (!res) return;
  const lc = Number(res.live_count ?? 0);
  const ts = Number(res.total_sources ?? 6);
  if (res.fallback || lc === 0) showToast(`⚠ Global Intel ดึงสดไม่สำเร็จ (${lc}/${ts} LIVE) — แสดงข้อมูล Snapshot ล่าสุด`, 4200);
  else if (lc < ts) showToast(`⚠ อัปเดต Global Intel บางส่วน (${lc}/${ts} LIVE) — แหล่งที่ออฟไลน์ใช้แคชเดิม`, 4000);
  else showToast(`อัปเดตข้อมูลฟรีทั่วโลกสดสำเร็จ (${lc}/${ts} LIVE)`);
});

// ===========================================================================
// System 15: Institutional & Government Flow Tracker
// ===========================================================================
async function loadCockpitWhaleFlows(force = false) {
  try {
    const rep = await apiFetch(force ? "/api/cockpit/whale-flows?refresh=1" : "/api/cockpit/whale-flows");
    STATE.cockpitWhaleFlows = rep;
    if (STATE.fqErrors) delete STATE.fqErrors.whale_flows;
    renderCockpitWhaleFlows(rep);
    if (_cockpitConsensusSettled) renderCockpitConsensus();
    return rep;
  } catch (err) {
    const msg = err?.message || "Network error";
    if (STATE.fqErrors) STATE.fqErrors.whale_flows = msg;
    if ($("wf-status-badge")) $("wf-status-badge").textContent = "OFFLINE / ERROR";
    if (_cockpitConsensusSettled) renderCockpitConsensus();
    showToast(`โหลด Whale & Gov Flows ไม่สำเร็จ: ${msg}`, 4200);
    return null;
  }
}

function _wfFmtPct(pct, act) {
  if (act === "NEW_BUY" || pct === null || pct === undefined) return `<span class="badge badge-pass" style="font-size:9px;">NEW</span>`;
  if (act === "SOLD_OUT" || pct <= -99.9) return `<span class="badge badge-fail" style="font-size:9px;">SOLD -100%</span>`;
  const cls = pct > 0 ? "text-emerald" : (pct < 0 ? "text-rose" : "");
  return `<span class="${cls}" style="font-family:var(--font-mono);font-size:10.5px;"><strong>${pct >= 0 ? "+" : ""}${Number(pct).toFixed(1)}%</strong></span>`;
}

function _wfFmtFlowM(val) {
  const n = Number(val || 0);
  const sign = n >= 0 ? "+" : "-";
  const abs = Math.abs(n);
  if (abs >= 1000) return `${sign}$${(abs / 1000).toFixed(2)}B`;
  return `${sign}$${abs.toFixed(1)}M`;
}

function _syncWhaleFlowsSubTabs() {
  const tab = STATE.wfSubTab || "consensus";
  document.querySelectorAll("#wf-subtabs button").forEach((b) => {
    b.classList.toggle("active", b.dataset.wftab === tab);
  });
  $("wf-pane-consensus")?.classList.toggle("hidden", tab !== "consensus");
  $("wf-pane-entities")?.classList.toggle("hidden", tab !== "entities");
  $("wf-pane-bonds")?.classList.toggle("hidden", tab !== "bonds");
  $("wf-pane-commodities")?.classList.toggle("hidden", tab !== "commodities");
  $("wf-pane-crypto")?.classList.toggle("hidden", tab !== "crypto");
}

function renderCockpitWhaleFlows(rep) {
  if (!rep) return;
  const ents = rep.entities || [];
  const tic = rep.tic_bonds || {};
  const dis = rep.cftc_disagg || {};
  const btcT = (rep.crypto_treasuries || {}).bitcoin || {};

  if ($("wf-status-badge")) {
    $("wf-status-badge").textContent = `${rep.n_entities ?? ents.length} สถาบัน/รัฐบาล • 13F งวด ${rep.latest_13f_period || "-"} • TIC ${tic.as_of_month || "-"}`;
  }
  if ($("wf-top-kpis")) {
    const holders = tic.holders || [];
    const topBuy = [...holders].sort((a, b) => b.chg_12m_b - a.chg_12m_b)[0];
    const topSell = [...holders].sort((a, b) => a.chg_12m_b - b.chg_12m_b)[0];
    const comms = dis.commodities || [];
    const topHf = [...comms].sort((a, b) => Math.abs(b.managed_money.chg_4w_pct) - Math.abs(a.managed_money.chg_4w_pct))[0];
    $("wf-top-kpis").innerHTML = `
      <div class="kpi-card"><div class="kpi-label">13F Institutions &amp; Govs</div><div class="kpi-value text-cyan" style="font-size:16px;">${rep.n_entities ?? ents.length} แห่ง • $${fmtNum(rep.total_13f_aum_b, 1)}B</div><div class="kpi-sub">เทียบ ${rep.prev_13f_period || "-"} → ${rep.latest_13f_period || "-"}</div></div>
      <div class="kpi-card"><div class="kpi-label">Top Gov Bond Buyer / Seller (YoY)</div><div class="kpi-value text-emerald" style="font-size:13.5px;">${topBuy ? `${_escHtml(topBuy.country.slice(0, 12))} +$${topBuy.chg_12m_b}B` : "-"}</div><div class="kpi-sub text-rose">${topSell ? `${_escHtml(topSell.country.slice(0, 16))} ${topSell.chg_12m_b}B (${topSell.chg_12m_pct}%)` : "-"}</div></div>
      <div class="kpi-card"><div class="kpi-label">Hedge Funds Top Commodity Move</div><div class="kpi-value text-amber" style="font-size:14.5px;">${topHf ? `${_escHtml(topHf.label)}` : "-"}</div><div class="kpi-sub">${topHf ? `4W Δ: ${fmtSigned(topHf.managed_money.chg_4w_pct, 1, "%")} (${topHf.managed_money.chg_4w >= 0 ? "+" : ""}${Number(topHf.managed_money.chg_4w).toLocaleString()} สัญญา)` : "-"}</div></div>
      <div class="kpi-card"><div class="kpi-label">Public Corporate BTC Treasuries</div><div class="kpi-value text-emerald" style="font-size:15.5px;">${btcT.total_holdings ? `${Number(btcT.total_holdings).toLocaleString(undefined, { maximumFractionDigits: 0 })} BTC` : "-"}</div><div class="kpi-sub">${btcT.n_companies ?? 0} บริษัทมหาชน • $${fmtNum(btcT.total_value_b, 2)}B</div></div>
    `;
  }

  renderWfConsensus(rep);
  if (!ents.some((e) => e.id === STATE.wfEntityId) && ents.length) STATE.wfEntityId = ents[0].id;
  renderWfEntity(rep, STATE.wfEntityId);
  renderWfBonds(rep);
  renderWfCommodities(rep);
  renderWfCrypto(rep);
  _syncWhaleFlowsSubTabs();
  requestAnimationFrame(() => resizeVisibleCharts());
}

function renderWfConsensus(rep) {
  if ($("wf-cons-period")) $("wf-cons-period").textContent = `${rep.prev_13f_period || "-"} → ${rep.latest_13f_period || "-"}`;
  const buys = rep.consensus_buys || [];
  const sells = rep.consensus_sells || [];

  const renderWho = (arr) => (arr || []).map((p) => {
    const pctTxt = (p.action === "NEW_BUY" || p.pct_chg === null) ? "NEW" : `${p.pct_chg >= 0 ? "+" : ""}${p.pct_chg}%`;
    return `<div style="font-size:10px;color:#cbd5e1;white-space:nowrap;">• <strong>${_escHtml(p.entity)}</strong>: ${_wfFmtFlowM(p.flow_m)} (${pctTxt})</div>`;
  }).join("");

  if ($("wf-cons-buys-table")) {
    $("wf-cons-buys-table").innerHTML = `
      <thead><tr><th>หุ้น / ETF</th><th class="num">#ซื้อ</th><th class="num">Net Flow</th><th>สถาบัน/รัฐบาลที่ซื้อเพิ่ม (%Δ)</th></tr></thead>
      <tbody>${buys.map((r) => `
        <tr>
          <td><strong>${_escHtml(r.issuer)}</strong><div style="font-size:9.5px;color:var(--text-muted);">รวมถือ $${Number(r.total_val_m).toLocaleString()}M</div></td>
          <td class="num text-emerald"><strong>${r.n_buyers}</strong></td>
          <td class="num text-emerald" style="font-family:var(--font-mono);"><strong>${_wfFmtFlowM(r.net_flow_m)}</strong></td>
          <td>${renderWho(r.participants)}</td>
        </tr>
      `).join("")}</tbody>
    `;
  }
  if ($("wf-cons-sells-table")) {
    $("wf-cons-sells-table").innerHTML = `
      <thead><tr><th>หุ้น / ETF</th><th class="num">#ขาย</th><th class="num">Net Flow</th><th>สถาบัน/รัฐบาลที่ขายออก (%Δ)</th></tr></thead>
      <tbody>${sells.map((r) => `
        <tr>
          <td><strong>${_escHtml(r.issuer)}</strong><div style="font-size:9.5px;color:var(--text-muted);">รวมถือ $${Number(r.total_val_m).toLocaleString()}M</div></td>
          <td class="num text-rose"><strong>${r.n_sellers}</strong></td>
          <td class="num text-rose" style="font-family:var(--font-mono);"><strong>${_wfFmtFlowM(r.net_flow_m)}</strong></td>
          <td>${renderWho(r.participants)}</td>
        </tr>
      `).join("")}</tbody>
    `;
  }
  const ch = getOrCreateChart("chart-wf-consensus");
  if (ch && (buys.length || sells.length)) {
    const items = [
      ...buys.slice(0, 7).map((x) => ({ name: x.issuer.slice(0, 18), val: x.net_flow_m })),
      ...sells.slice(0, 7).reverse().map((x) => ({ name: x.issuer.slice(0, 18), val: x.net_flow_m })),
    ];
    ch.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 10.5 } },
      grid: { left: 48, right: 16, top: 18, bottom: 48 },
      xAxis: { type: "category", data: items.map((x) => x.name), axisLabel: { color: "#cbd5e1", fontSize: 9, rotate: 28 } },
      yAxis: { type: "value", axisLabel: { color: "#94a3b8", fontSize: 9, formatter: (v) => `$${v}M` }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [{
        type: "bar",
        barMaxWidth: 26,
        data: items.map((x) => ({ value: x.val, itemStyle: { color: x.val >= 0 ? "#10b981" : "#f43f5e", borderRadius: x.val >= 0 ? [4, 4, 0, 0] : [0, 0, 4, 4] } })),
      }],
    }, true);
  }
}

function renderWfEntity(rep, eid) {
  const ents = rep.entities || [];
  if ($("wf-entity-chips")) {
    $("wf-entity-chips").innerHTML = ents.map((e) => {
      const icon = e.entity_type.includes("Central") || e.entity_type.includes("Sovereign") || e.entity_type.includes("Gov") ? "🏛️" : "🏦";
      return `<button type="button" class="topic-chip wf-ent-chip ${e.id === eid ? "active" : ""}" data-wfeid="${_escHtml(e.id)}">${icon} ${_escHtml(e.short_name)}</button>`;
    }).join("");
    $("wf-entity-chips").querySelectorAll(".wf-ent-chip").forEach((b) => {
      b.addEventListener("click", () => {
        STATE.wfEntityId = b.dataset.wfeid;
        renderWfEntity(STATE.cockpitWhaleFlows, STATE.wfEntityId);
      });
    });
  }
  const ent = ents.find((e) => e.id === eid);
  if (!ent) return;
  if ($("wf-entity-summary")) {
    $("wf-entity-summary").innerHTML = `<strong>${_escHtml(ent.name)}</strong> (${_escHtml(ent.entity_type)} • ${_escHtml(ent.country)}) — AUM 13F: <strong>$${fmtNum(ent.aum_b, 2)}B</strong> (${ent.n_positions} ตัว) • งวด ${ent.prev_report_date} → ${ent.report_date} (ยื่น ${ent.filing_date}) • ซื้อเพิ่ม <strong>${ent.n_buys}</strong> ตัว / ขายลด <strong>${ent.n_sells}</strong> ตัว`;
  }
  if ($("wf-entity-chart-title")) $("wf-entity-chart-title").textContent = `📈 ${ent.short_name} — Top Buys / Sells QoQ ($M)`;

  const rowHtml = (r, isBuy) => `
    <tr>
      <td><strong>${_escHtml(r.issuer)}</strong><div style="font-size:9.5px;color:var(--text-muted);">คงเหลือ $${Number(r.val_m).toLocaleString()}M</div></td>
      <td class="num ${isBuy ? "text-emerald" : "text-rose"}" style="font-family:var(--font-mono);"><strong>${_wfFmtFlowM(r.flow_m)}</strong></td>
      <td class="num">${_wfFmtPct(r.pct_chg, r.action)}</td>
    </tr>
  `;
  if ($("wf-entity-buys-table")) {
    $("wf-entity-buys-table").innerHTML = `<thead><tr><th>สินทรัพย์</th><th class="num">มูลค่าซื้อเพิ่ม</th><th class="num">%Δ เทียบของเดิม</th></tr></thead><tbody>${(ent.top_buys || []).map((r) => rowHtml(r, true)).join("") || `<tr><td colspan="3" style="text-align:center;color:var(--text-dim);">ไม่มีรายการซื้อเพิ่มหลัก</td></tr>`}</tbody>`;
  }
  if ($("wf-entity-sells-table")) {
    $("wf-entity-sells-table").innerHTML = `<thead><tr><th>สินทรัพย์</th><th class="num">มูลค่าขายออก</th><th class="num">%Δ เทียบของเดิม</th></tr></thead><tbody>${(ent.top_sells || []).map((r) => rowHtml(r, false)).join("") || `<tr><td colspan="3" style="text-align:center;color:var(--text-dim);">ไม่มีรายการขายออกหลัก</td></tr>`}</tbody>`;
  }
  const ch = getOrCreateChart("chart-wf-entity");
  if (ch) {
    const pts = [
      ...(ent.top_buys || []).slice(0, 6).map((x) => ({ name: x.issuer.slice(0, 16), val: x.flow_m })),
      ...(ent.top_sells || []).slice(0, 6).reverse().map((x) => ({ name: x.issuer.slice(0, 16), val: x.flow_m })),
    ];
    ch.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 10.5 } },
      grid: { left: 48, right: 14, top: 18, bottom: 48 },
      xAxis: { type: "category", data: pts.map((x) => x.name), axisLabel: { color: "#cbd5e1", fontSize: 9, rotate: 28 } },
      yAxis: { type: "value", axisLabel: { color: "#94a3b8", fontSize: 9, formatter: (v) => `$${v}M` }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [{ type: "bar", barMaxWidth: 26, data: pts.map((x) => ({ value: x.val, itemStyle: { color: x.val >= 0 ? "#10b981" : "#f43f5e", borderRadius: x.val >= 0 ? [4, 4, 0, 0] : [0, 0, 4, 4] } })) }],
    }, true);
  }
}

function renderWfSearch(q) {
  const box = $("wf-search-results");
  if (!box) return;
  const term = String(q || "").trim().toUpperCase();
  if (term.length < 2) {
    box.innerHTML = "";
    return;
  }
  const idx = (STATE.cockpitWhaleFlows?.search_index) || [];
  const hits = idx.filter((x) => x.issuer.toUpperCase().includes(term) || x.cusip.includes(term)).slice(0, 6);
  if (!hits.length) {
    box.innerHTML = `<div style="font-size:11px;color:var(--text-dim);">ไม่พบ "${_escHtml(term)}" ใน Top 220 หลักทรัพย์ของทั้ง 10 สถาบัน</div>`;
    return;
  }
  box.innerHTML = hits.map((h) => `
    <div style="padding:7px 10px;border-radius:8px;border:1px solid rgba(56,189,248,0.25);background:rgba(15,23,42,0.65);margin-bottom:6px;font-size:11px;">
      <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:6px;">
        <strong>${_escHtml(h.issuer)}</strong>
        <span style="font-family:var(--font-mono);">รวมถือ $${Number(h.total_val_m).toLocaleString()}M • Net Flow <strong class="${h.net_flow_m >= 0 ? "text-emerald" : "text-rose"}">${_wfFmtFlowM(h.net_flow_m)}</strong> (${h.n_holders} สถาบัน)</span>
      </div>
      <div style="display:flex;flex-wrap:wrap;gap:8px;margin-top:4px;font-size:10.5px;color:#cbd5e1;">
        ${(h.holders || []).map((hl) => `<span>• <strong>${_escHtml(hl.entity)}</strong>: $${Number(hl.val_m).toLocaleString()}M (${_wfFmtFlowM(hl.flow_m)}, ${(hl.action === "NEW_BUY" || hl.pct_chg === null) ? "NEW" : `${hl.pct_chg >= 0 ? "+" : ""}${hl.pct_chg}%`})</span>`).join("")}
      </div>
    </div>
  `).join("");
}

function renderWfBonds(rep) {
  const tic = rep.tic_bonds || {};
  const soma = rep.fed_soma || {};
  const hz = STATE.wfTicHorizon || "12m";
  $("btn-wf-tic-1m")?.classList.toggle("btn-primary", hz === "1m");
  $("btn-wf-tic-1m")?.classList.toggle("btn-outline", hz !== "1m");
  $("btn-wf-tic-12m")?.classList.toggle("btn-primary", hz === "12m");
  $("btn-wf-tic-12m")?.classList.toggle("btn-outline", hz !== "12m");

  if ($("wf-tic-date")) $("wf-tic-date").textContent = `ณ ${tic.as_of_month || "-"} • รวมต่างชาติถือ $${tic.grand_total ? Number(tic.grand_total.cur_b).toLocaleString() : "-"}B`;
  if ($("wf-soma-date")) $("wf-soma-date").textContent = `ณ ${soma.as_of_date || "-"}`;

  const holders = tic.holders || [];
  const kB = hz === "1m" ? "chg_1m_b" : "chg_12m_b";
  const kP = hz === "1m" ? "chg_1m_pct" : "chg_12m_pct";
  const topBuy = [...holders].sort((a, b) => b[kB] - a[kB]).slice(0, 6);
  const topSell = [...holders].sort((a, b) => a[kB] - b[kB]).slice(0, 6).reverse();
  const chTic = getOrCreateChart("chart-wf-tic");
  if (chTic && holders.length) {
    const pts = [...topBuy, ...topSell];
    chTic.setOption({
      backgroundColor: "transparent",
      tooltip: {
        trigger: "axis",
        axisPointer: { type: "shadow" },
        backgroundColor: "#0f172a",
        borderColor: "#334155",
        textStyle: { color: "#e2e8f0", fontSize: 10.5 },
        formatter: (params) => {
          const p = Array.isArray(params) ? params[0] : params;
          if (!p || !p.data) return "";
          const v = Number(p.data.value ?? 0);
          const pct = p.data.pct;
          const pctTxt = pct !== null && pct !== undefined && Number.isFinite(Number(pct))
            ? `${Number(pct) >= 0 ? "+" : ""}${Number(pct).toFixed(1)}%`
            : "-";
          const hzLbl = hz === "1m" ? "1M Δ" : "12M YoY Δ";
          return `<strong>${_escHtml(p.name)}</strong><br/>${hzLbl}: <strong>${v >= 0 ? "+" : ""}$${v.toFixed(1)}B (${pctTxt})</strong>`;
        },
      },
      grid: { left: 108, right: 20, top: 18, bottom: 26 },
      xAxis: { type: "value", axisLabel: { color: "#94a3b8", fontSize: 9, formatter: (v) => `$${v}B` }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      yAxis: { type: "category", data: pts.map((x) => x.country).reverse(), axisLabel: { color: "#cbd5e1", fontSize: 9.5 } },
      series: [{
        type: "bar",
        barMaxWidth: 20,
        data: [...pts].reverse().map((x) => ({
          value: x[kB],
          pct: x[kP],
          itemStyle: { color: x[kB] >= 0 ? "#10b981" : "#f43f5e", borderRadius: x[kB] >= 0 ? [0, 4, 4, 0] : [4, 0, 0, 4] },
        })),
      }],
    }, true);
  }

  if ($("wf-soma-table")) {
    $("wf-soma-table").innerHTML = `
      <thead><tr><th>ประเภทพันธบัตร (Fed SOMA)</th><th class="num">คงเหลือ ($B)</th><th class="num">30d Δ</th><th class="num">1Y Δ</th><th>สถานะ</th></tr></thead>
      <tbody>${(soma.rows || []).map((r) => `
        <tr style="${r.key === "total" ? "background:rgba(56,189,248,0.08);font-weight:700;" : ""}">
          <td>${_escHtml(r.label)}</td>
          <td class="num" style="font-family:var(--font-mono);">$${Number(r.cur_b).toLocaleString()}B</td>
          <td class="num ${r.chg_30d_b >= 0 ? "text-emerald" : "text-rose"}">${r.chg_30d_b >= 0 ? "+" : ""}${r.chg_30d_b}B (${fmtSigned(r.chg_30d_pct, 1, "%")})</td>
          <td class="num ${r.chg_1y_b >= 0 ? "text-emerald" : "text-rose"}">${r.chg_1y_b >= 0 ? "+" : ""}${r.chg_1y_b}B (${fmtSigned(r.chg_1y_pct, 1, "%")})</td>
          <td><span class="badge ${r.action === "QE_BUYING" ? "badge-pass" : (r.action === "QT_REDUCING" ? "badge-fail" : "badge-branch")}" style="font-size:9px;">${_escHtml(r.action)}</span></td>
        </tr>
      `).join("")}</tbody>
    `;
  }

  if ($("wf-tic-table")) {
    $("wf-tic-table").innerHTML = `
      <thead><tr><th>ประเทศ / รัฐบาล</th><th class="num">ถือครอง ($B)</th><th class="num">1M Δ ($B / %)</th><th class="num">3M Δ ($B / %)</th><th class="num">12M YoY ($B / %)</th><th>แนวโน้ม</th></tr></thead>
      <tbody>${holders.map((h) => `
        <tr>
          <td><strong>${_escHtml(h.country)}</strong></td>
          <td class="num" style="font-family:var(--font-mono);">$${Number(h.cur_b).toLocaleString()}B</td>
          <td class="num ${h.chg_1m_b >= 0 ? "text-emerald" : "text-rose"}">${h.chg_1m_b >= 0 ? "+" : ""}${h.chg_1m_b}B (${fmtSigned(h.chg_1m_pct, 1, "%")})</td>
          <td class="num ${h.chg_3m_b >= 0 ? "text-emerald" : "text-rose"}">${h.chg_3m_b >= 0 ? "+" : ""}${h.chg_3m_b}B (${fmtSigned(h.chg_3m_pct, 1, "%")})</td>
          <td class="num ${h.chg_12m_b >= 0 ? "text-emerald" : "text-rose"}"><strong>${h.chg_12m_b >= 0 ? "+" : ""}${h.chg_12m_b}B (${fmtSigned(h.chg_12m_pct, 1, "%")})</strong></td>
          <td><span class="badge ${h.action === "ACCUMULATING" ? "badge-pass" : (h.action === "DISTRIBUTING" ? "badge-fail" : "badge-branch")}" style="font-size:9px;">${_escHtml(h.action)}</span></td>
        </tr>
      `).join("")}</tbody>
    `;
  }
}

function renderWfCommodities(rep) {
  const dis = rep.cftc_disagg || {};
  const gld = rep.us_gold || {};
  const cs = dis.commodities || [];
  if ($("wf-comm-date")) $("wf-comm-date").textContent = `CFTC ณ ${dis.report_date || "-"}`;
  if ($("wf-gold-date")) $("wf-gold-date").textContent = `ณ ${gld.record_date || "-"} • รวม ${gld.total_tonnes ? Number(gld.total_tonnes).toLocaleString() : "-"} ตัน`;

  const ch = getOrCreateChart("chart-wf-comm");
  if (ch && cs.length) {
    ch.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 10.5 } },
      legend: { data: ["Hedge Funds (4W Δ%)", "Bullion/Swap Banks (4W Δ%)"], textStyle: { color: "#cbd5e1", fontSize: 9.5 }, top: 0 },
      grid: { left: 48, right: 16, top: 30, bottom: 32 },
      xAxis: { type: "category", data: cs.map((c) => c.label), axisLabel: { color: "#cbd5e1", fontSize: 9, rotate: 18 } },
      yAxis: { type: "value", axisLabel: { color: "#94a3b8", fontSize: 9, formatter: (v) => `${v}%` }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [
        { name: "Hedge Funds (4W Δ%)", type: "bar", itemStyle: { color: "#10b981", borderRadius: [3, 3, 0, 0] }, data: cs.map((c) => Math.max(-250, Math.min(250, c.managed_money.chg_4w_pct))) },
        { name: "Bullion/Swap Banks (4W Δ%)", type: "bar", itemStyle: { color: "#f59e0b", borderRadius: [3, 3, 0, 0] }, data: cs.map((c) => Math.max(-250, Math.min(250, c.swap_dealers.chg_4w_pct))) },
      ],
    }, true);
  }
  if ($("wf-comm-table")) {
    const fmtG = (g) => `<span class="${g.chg_4w >= 0 ? "text-emerald" : "text-rose"}" style="font-family:var(--font-mono);font-size:10.5px;">${g.net_now >= 0 ? "+" : ""}${Number(g.net_now).toLocaleString()}</span><div style="font-size:9.5px;color:var(--text-muted);">1W: ${g.chg_1w >= 0 ? "+" : ""}${Number(g.chg_1w).toLocaleString()} | 4W: ${fmtSigned(g.chg_4w_pct, 1, "%")}</div>`;
    $("wf-comm-table").innerHTML = `
      <thead><tr><th>สินค้าโภคภัณฑ์</th><th>Hedge Funds (Managed Money)</th><th>Bullion/Investment Banks (Swap Dealers)</th><th>Producers / Merchants</th><th class="num">Open Interest</th></tr></thead>
      <tbody>${cs.map((c) => `
        <tr>
          <td><strong>${_escHtml(c.label)}</strong><div style="font-size:9.5px;color:var(--text-muted);">${_escHtml(c.category)}</div></td>
          <td>${fmtG(c.managed_money)}</td>
          <td>${fmtG(c.swap_dealers)}</td>
          <td>${fmtG(c.producers)}</td>
          <td class="num" style="font-family:var(--font-mono);">${Number(c.open_interest).toLocaleString()}</td>
        </tr>
      `).join("")}</tbody>
    `;
  }
  if ($("wf-gold-vault-table")) {
    $("wf-gold-vault-table").innerHTML = `
      <thead><tr><th>สถานที่เก็บทองรัฐบาลสหรัฐฯ</th><th class="num">น้ำหนัก (ตัน)</th><th class="num">Fine Oz</th><th class="num">Book ($B)</th></tr></thead>
      <tbody>${(gld.vaults || []).map((v) => `
        <tr>
          <td><strong>${_escHtml(v.location)}</strong><div style="font-size:9.5px;color:var(--text-muted);">${_escHtml(v.facility)}</div></td>
          <td class="num text-amber"><strong>${Number(v.tonnes).toLocaleString()} t</strong></td>
          <td class="num" style="font-family:var(--font-mono);font-size:10px;">${Number(v.fine_oz).toLocaleString()}</td>
          <td class="num">$${fmtNum(v.book_b, 2)}B</td>
        </tr>
      `).join("")}</tbody>
    `;
  }
  if ($("wf-comm-13f-table")) {
    const rows = rep.commodity_13f_moves || [];
    $("wf-comm-13f-table").innerHTML = rows.length ? `
      <thead><tr><th>สถาบัน/รัฐบาล</th><th>หุ้น/ETF ทอง &amp; พลังงาน</th><th class="num">ถือครอง ($M)</th><th class="num">ซื้อ/ขาย QoQ</th><th class="num">%Δ</th></tr></thead>
      <tbody>${rows.map((r) => `
        <tr>
          <td><strong>${_escHtml(r.entity)}</strong><div style="font-size:9.5px;color:var(--text-muted);">${_escHtml(r.entity_type)}</div></td>
          <td>${_escHtml(r.issuer)}</td>
          <td class="num">$${Number(r.val_m).toLocaleString()}M</td>
          <td class="num ${r.flow_m >= 0 ? "text-emerald" : "text-rose"}" style="font-family:var(--font-mono);"><strong>${_wfFmtFlowM(r.flow_m)}</strong></td>
          <td class="num">${_wfFmtPct(r.pct_chg, r.action)}</td>
        </tr>
      `).join("")}</tbody>
    ` : `<tbody><tr><td style="text-align:center;color:var(--text-dim);padding:12px;">ไม่พบรายการถือหุ้น/ETF โภคภัณฑ์ใน 13F รอบนี้</td></tr></tbody>`;
  }
}

function renderWfCrypto(rep) {
  const rows13 = rep.crypto_13f_moves || [];
  if ($("wf-cr-13f-cnt")) $("wf-cr-13f-cnt").textContent = `${rows13.length} รายการ (งวด ${rep.latest_13f_period || "-"})`;
  if ($("wf-crypto-13f-table")) {
    $("wf-crypto-13f-table").innerHTML = rows13.length ? `
      <thead><tr><th>สถาบัน / รัฐบาล</th><th>ประเภท</th><th>Crypto ETF / Proxy</th><th class="num">ถือครอง ($M)</th><th class="num">ซื้อ/ขาย QoQ</th><th class="num">%Δ เทียบของเดิม</th></tr></thead>
      <tbody>${rows13.map((r) => `
        <tr>
          <td><strong>${_escHtml(r.entity)}</strong></td>
          <td style="font-size:10px;color:var(--text-muted);">${_escHtml(r.entity_type)}</td>
          <td><strong>${_escHtml(r.issuer)}</strong></td>
          <td class="num" style="font-family:var(--font-mono);">$${Number(r.val_m).toLocaleString()}M</td>
          <td class="num ${r.flow_m >= 0 ? "text-emerald" : "text-rose"}" style="font-family:var(--font-mono);"><strong>${_wfFmtFlowM(r.flow_m)}</strong></td>
          <td class="num">${_wfFmtPct(r.pct_chg, r.action)}</td>
        </tr>
      `).join("")}</tbody>
    ` : `<tbody><tr><td style="text-align:center;color:var(--text-dim);padding:12px;">ไม่พบรายการ Crypto ใน 13F รอบนี้</td></tr></tbody>`;
  }

  const coin = STATE.wfCryptoCoin || "bitcoin";
  $("btn-wf-cr-btc")?.classList.toggle("btn-primary", coin === "bitcoin");
  $("btn-wf-cr-btc")?.classList.toggle("btn-outline", coin !== "bitcoin");
  $("btn-wf-cr-eth")?.classList.toggle("btn-primary", coin === "ethereum");
  $("btn-wf-cr-eth")?.classList.toggle("btn-outline", coin !== "ethereum");

  const ct = (rep.crypto_treasuries || {})[coin] || {};
  const unit = coin === "bitcoin" ? "BTC" : "ETH";
  if ($("wf-cr-tbl-title")) $("wf-cr-tbl-title").textContent = `📋 รายชื่อบริษัทมหาชนถือครอง ${coin === "bitcoin" ? "Bitcoin" : "Ethereum"} (Top 15)`;
  if ($("wf-cr-tot-chip")) $("wf-cr-tot-chip").textContent = `${ct.n_companies ?? 0} บริษัท • ${ct.total_holdings ? Number(ct.total_holdings).toLocaleString(undefined, { maximumFractionDigits: 0 }) : "-"} ${unit} ($${fmtNum(ct.total_value_b, 2)}B)`;

  const cos = ct.companies || [];
  const ch = getOrCreateChart("chart-wf-crypto");
  if (ch && cos.length) {
    const top8 = cos.slice(0, 8).reverse();
    ch.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 10.5 } },
      grid: { left: 118, right: 20, top: 18, bottom: 26 },
      xAxis: { type: "value", axisLabel: { color: "#94a3b8", fontSize: 9 }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      yAxis: { type: "category", data: top8.map((c) => c.name.slice(0, 18)), axisLabel: { color: "#cbd5e1", fontSize: 9.5 } },
      series: [{ type: "bar", barMaxWidth: 20, itemStyle: { color: coin === "bitcoin" ? "#f59e0b" : "#38bdf8", borderRadius: [0, 4, 4, 0] }, data: top8.map((c) => c.holdings) }],
    }, true);
  }
  if ($("wf-crypto-treasury-table")) {
    $("wf-crypto-treasury-table").innerHTML = `
      <thead><tr><th>บริษัทมหาชน</th><th class="num">จำนวน (${unit})</th><th class="num">มูลค่า ($M)</th><th class="num">PnL %</th><th class="num">% Supply</th></tr></thead>
      <tbody>${cos.map((c) => `
        <tr>
          <td><strong>${_escHtml(c.name)}</strong><div style="font-size:9.5px;color:var(--text-muted);">${_escHtml(c.symbol)} • ${_escHtml(c.country)}</div></td>
          <td class="num" style="font-family:var(--font-mono);">${Number(c.holdings).toLocaleString(undefined, { maximumFractionDigits: 0 })}</td>
          <td class="num">${c.current_m != null ? `$${Number(c.current_m).toLocaleString()}M` : "-"}</td>
          <td class="num ${(c.pnl_pct ?? 0) >= 0 ? "text-emerald" : "text-rose"}">${c.pnl_pct != null ? fmtSigned(c.pnl_pct, 1, "%") : "-"}</td>
          <td class="num">${fmtNum(c.pct_of_supply, 2, "%")}</td>
        </tr>
      `).join("")}</tbody>
    `;
  }
}

$("wf-subtabs")?.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-wftab]");
  if (!btn) return;
  STATE.wfSubTab = btn.dataset.wftab;
  _syncWhaleFlowsSubTabs();
  requestAnimationFrame(() => resizeVisibleCharts());
});
$("wf-stock-search")?.addEventListener("input", (e) => renderWfSearch(e.target.value));
$("btn-wf-tic-1m")?.addEventListener("click", () => { STATE.wfTicHorizon = "1m"; renderWfBonds(STATE.cockpitWhaleFlows || {}); });
$("btn-wf-tic-12m")?.addEventListener("click", () => { STATE.wfTicHorizon = "12m"; renderWfBonds(STATE.cockpitWhaleFlows || {}); });
$("btn-wf-cr-btc")?.addEventListener("click", () => { STATE.wfCryptoCoin = "bitcoin"; renderWfCrypto(STATE.cockpitWhaleFlows || {}); });
$("btn-wf-cr-eth")?.addEventListener("click", () => { STATE.wfCryptoCoin = "ethereum"; renderWfCrypto(STATE.cockpitWhaleFlows || {}); });
$("btn-wf-refresh")?.addEventListener("click", async () => {
  const btn = $("btn-wf-refresh");
  if (btn) { btn.disabled = true; btn.classList.add("is-loading"); btn.setAttribute("aria-busy", "true"); btn.textContent = "กำลังอัปเดต Flows สด..."; }
  const res = await loadCockpitWhaleFlows(true);
  if (btn) { btn.disabled = false; btn.classList.remove("is-loading"); btn.removeAttribute("aria-busy"); btn.textContent = "🔄 รีเฟรช Flows สด"; }
  if (!res) return;
  const offlineFeeds = ["tic_bonds", "fed_soma", "cftc_disagg", "us_gold", "crypto_treasuries"]
    .filter((k) => {
      const s = String(res[k]?.status || "").toUpperCase();
      return s === "OFFLINE" || s === "ERROR";
    });
  if (res.fallback || offlineFeeds.length >= 3) {
    showToast(`⚠ Whale Flows ดึงสดไม่สำเร็จ (${offlineFeeds.length}/5 OFFLINE) — แสดงข้อมูล Snapshot/Cache ล่าสุด`, 4200);
  } else if (offlineFeeds.length > 0) {
    showToast(`⚠ อัปเดต Whale Flows บางส่วน — OFFLINE: ${offlineFeeds.join(", ")}`, 4000);
  } else {
    showToast("อัปเดตข้อมูล Bonds (TIC/SOMA), Commodities (CFTC/Gold) & Crypto Treasuries สดเรียบร้อย");
  }
});

// ===========================================================================
// Unified 6-Pillar Cross-System Command Consensus (Matches cockpit_pure.py)
// ===========================================================================
const FQ_CONSENSUS_WEIGHTS = {
  macro_vix: 0.15,
  ai_desk: 0.20,
  medsoopa: 0.15,
  global_intel: 0.15,
  whale_flows: 0.15,
  frontier_quant: 0.20,
};

function _fqClamp(v, lo, hi, fallback = 0) {
  const n = Number(v);
  if (!Number.isFinite(n)) return fallback;
  return Math.max(lo, Math.min(hi, n));
}

function _fqSafeNum(v, fallback = null) {
  if (v === null || v === undefined || v === "") return fallback;
  const n = Number(v);
  return Number.isFinite(n) ? n : fallback;
}

function _fqShortAsOf(ts) {
  if (!ts) return "-";
  const s = String(ts);
  if (s.length >= 16 && s.includes("T")) return `${s.slice(0, 10)} ${s.slice(11, 16)}Z`;
  return s.slice(0, 10);
}

function _fqSafeUrl(url) {
  const s = String(url || "").trim();
  return /^https?:\/\//i.test(s) ? s : "#";
}

function _fqFreshnessTag(hasErr, asOf, isLive = false, fromCache = false) {
  if (hasErr) return { cls: "fq-badge-offline", label: "OFFLINE" };
  if (fromCache) return { cls: "fq-badge-cached", label: "CACHED" };
  if (isLive) return { cls: "fq-badge-live", label: "LIVE" };
  if (!asOf) return { cls: "fq-badge-offline", label: "OFFLINE" };
  const dt = Date.parse(String(asOf));
  if (Number.isFinite(dt)) {
    const ageHours = (Date.now() - dt) / 3600000;
    if (ageHours <= 36) return { cls: "fq-badge-live", label: "LIVE" };
  }
  return { cls: "fq-badge-cached", label: "CACHED" };
}

function computeCrossSystemConsensusJS() {
  const errs = STATE.fqErrors || {};
  const pillars = [];
  const sigOf = (sc) => (sc >= 60 ? "BULLISH" : (sc <= 40 ? "BEARISH" : "NEUTRAL"));

  // Pillar 0: Macro / VIX Term
  const ev = STATE.cockpitEventRisk;
  const ov = STATE.cockpitOverview;
  const vt = ev?.vix_term || null;
  if (vt && Object.keys(vt).length) {
    const regId = String(vt.regime_id || "").toUpperCase();
    const vixSpot = _fqSafeNum(vt.vix_spot);
    let sc = 50;
    if (regId === "CONTANGO_CALM") sc = 78;
    else if (regId === "FLAT_CAUTION") sc = 48;
    else if (regId === "BACKWARDATION_STRESS") sc = 22;
    else if (regId === "CRISIS_PANIC") sc = 10;
    else if (vixSpot !== null) sc = vixSpot <= 15 ? 78 : (vixSpot <= 22 ? 62 : (vixSpot <= 30 ? 38 : 18));
    const hb = _fqSafeNum(vt.tail_hedge_budget_pct, 0);
    sc = _fqClamp(sc - _fqClamp(hb * 3, 0, 20, 0), 0, 100, 50);
    const asOf = ev?.as_of_date || ov?.as_of_date || null;
    pillars.push({
      id: "macro_vix", label: "Macro/VIX", system: "Sys 1–3", weight: FQ_CONSENSUS_WEIGHTS.macro_vix,
      available: true, score: Number(sc.toFixed(1)), risk_score: Number((100 - sc).toFixed(1)),
      signal: sigOf(sc), summary: `${regId || "UNKNOWN"} · VIX ${vixSpot !== null ? vixSpot : "—"} · Hedge ${hb.toFixed(1)}%`,
      as_of: asOf, fresh: _fqFreshnessTag(Boolean(errs.macro_vix), asOf, false, false),
    });
  } else {
    pillars.push({
      id: "macro_vix", label: "Macro/VIX", system: "Sys 1–3", weight: FQ_CONSENSUS_WEIGHTS.macro_vix,
      available: false, score: null, risk_score: null, signal: "MISSING",
      summary: errs.macro_vix ? `Error: ${errs.macro_vix}` : "Awaiting snapshot",
      as_of: null, fresh: _fqFreshnessTag(Boolean(errs.macro_vix), null),
    });
  }

  // Pillar 1: Sys 12 AI Trading Desk
  const ad = STATE.cockpitAiDesk;
  const adAssets = ad?.assets || null;
  if (adAssets && Object.keys(adAssets).length) {
    let num = 0, den = 0, nLong = 0, nShort = 0;
    Object.values(adAssets).forEach((a) => {
      const fv = a?.committee?.final_verdict || {};
      const act = String(fv.action || "").toUpperCase();
      const w = _fqClamp(fv.setup_score, 0, 100, 50);
      if (act === "LONG") { num += w; nLong += 1; }
      else if (act === "SHORT") { num -= w; nShort += 1; }
      den += w;
    });
    const sc = _fqClamp(50 + 50 * (num / Math.max(den, 1)), 0, 100, 50);
    const asOf = ad?.generated_at || ad?.as_of_date || null;
    pillars.push({
      id: "ai_desk", label: "Sys 12 AI Desk", system: "Sys 12", weight: FQ_CONSENSUS_WEIGHTS.ai_desk,
      available: true, score: Number(sc.toFixed(1)), risk_score: Number((100 - sc).toFixed(1)),
      signal: sigOf(sc), summary: `${nLong} LONG vs ${nShort} SHORT (score-wt)`,
      as_of: asOf, fresh: _fqFreshnessTag(Boolean(errs.ai_desk), asOf, false, Boolean(ad?.fallback)),
    });
  } else {
    pillars.push({
      id: "ai_desk", label: "Sys 12 AI Desk", system: "Sys 12", weight: FQ_CONSENSUS_WEIGHTS.ai_desk,
      available: false, score: null, risk_score: null, signal: "MISSING",
      summary: errs.ai_desk ? `Error: ${errs.ai_desk}` : "Awaiting snapshot",
      as_of: null, fresh: _fqFreshnessTag(Boolean(errs.ai_desk), null),
    });
  }

  // Pillar 2: Sys 13 MedSoopa
  const ms = STATE.cockpitMedsoopa;
  const msHk = ms?.headline_kpis || null;
  if (msHk && Object.keys(msHk).length) {
    let sc = 75;
    const cont = String(msHk.spy_contagion || "").toUpperCase();
    if (cont === "CONTAGION_ALERT") sc -= 35;
    else if (cont.includes("ELEV") || cont.includes("WARN")) sc -= 15;
    const br = _fqSafeNum(msHk.spy_hawkes_br, 0.35);
    const ha = _fqSafeNum(msHk.spy_hill_alpha, 3.2);
    sc -= _fqClamp((br - 0.35) * 40, 0, 25, 0);
    sc -= _fqClamp((3.2 - ha) * 10, 0, 15, 0);
    sc = _fqClamp(sc, 0, 100, 50);
    const asOf = ms?.generated_at || ms?.as_of_date || null;
    pillars.push({
      id: "medsoopa", label: "Sys 13 MedSoopa", system: "Sys 13", weight: FQ_CONSENSUS_WEIGHTS.medsoopa,
      available: true, score: Number(sc.toFixed(1)), risk_score: Number((100 - sc).toFixed(1)),
      signal: sigOf(sc), summary: `${cont || "NORMAL"} · BR ${br.toFixed(2)} · α ${ha.toFixed(2)}`,
      as_of: asOf, fresh: _fqFreshnessTag(Boolean(errs.medsoopa), asOf, false, false),
    });
  } else {
    pillars.push({
      id: "medsoopa", label: "Sys 13 MedSoopa", system: "Sys 13", weight: FQ_CONSENSUS_WEIGHTS.medsoopa,
      available: false, score: null, risk_score: null, signal: "MISSING",
      summary: errs.medsoopa ? `Error: ${errs.medsoopa}` : "Awaiting snapshot",
      as_of: null, fresh: _fqFreshnessTag(Boolean(errs.medsoopa), null),
    });
  }

  // Pillar 3: Sys 14 Global Free Intel
  const gi = STATE.cockpitGlobalIntel;
  const giComp = _fqSafeNum(gi?.composite_score, null);
  if (giComp !== null) {
    let sc = giComp;
    const liqReg = String(gi?.usd_liquidity?.regime || "").toUpperCase();
    if (liqReg === "EXPANDING") sc += 8;
    else if (liqReg === "CONTRACTING") sc -= 10;
    const rib = String(gi?.mempool?.ribbon_status || "").toUpperCase();
    if (rib === "MINER_CAPITULATION") sc -= 6;
    else if (rib === "EXPANSION" || rib === "HEALTHY") sc += 4;
    sc = _fqClamp(sc, 0, 100, 50);
    const fng = gi?.sentiment?.fng_value;
    const asOf = gi?.generated_at || null;
    const isGiLive = Number(gi?.live_count ?? 0) > 0 && !gi?.fallback;
    pillars.push({
      id: "global_intel", label: "Sys 14 Global Intel", system: "Sys 14", weight: FQ_CONSENSUS_WEIGHTS.global_intel,
      available: true, score: Number(sc.toFixed(1)), risk_score: Number((100 - sc).toFixed(1)),
      signal: sigOf(sc), summary: `Score ${giComp.toFixed(0)} · Liq ${liqReg || "—"} · F&G ${fng ?? "—"}`,
      as_of: asOf, fresh: _fqFreshnessTag(Boolean(errs.global_intel), asOf, isGiLive, Boolean(gi?.fallback)),
    });
  } else {
    pillars.push({
      id: "global_intel", label: "Sys 14 Global Intel", system: "Sys 14", weight: FQ_CONSENSUS_WEIGHTS.global_intel,
      available: false, score: null, risk_score: null, signal: "MISSING",
      summary: errs.global_intel ? `Error: ${errs.global_intel}` : "Awaiting snapshot",
      as_of: null, fresh: _fqFreshnessTag(Boolean(errs.global_intel), null),
    });
  }

  // Pillar 4: Sys 15 Whale & Gov Flows
  const wf = STATE.cockpitWhaleFlows;
  const ticGt = wf?.tic_bonds?.grand_total || null;
  const somaRows = wf?.fed_soma?.rows || [];
  if ((ticGt && Object.keys(ticGt).length) || somaRows.length) {
    let sc = 50;
    const tic12m = _fqSafeNum(ticGt?.chg_12m_pct, 0);
    sc += _fqClamp(tic12m * 4, -15, 15, 0);
    const totSoma = somaRows.find((r) => String(r?.key || "").toLowerCase() === "total") || {};
    const somaAct = String(totSoma.action || "FLAT").toUpperCase();
    if (somaAct === "QE_BUYING") sc += 12;
    else if (somaAct.includes("QT")) sc -= 12;
    const buyM = _fqSafeNum(wf?.consensus_buys?.[0]?.net_flow_m, 0);
    const sellM = _fqSafeNum(wf?.consensus_sells?.[0]?.net_flow_m, 0);
    if (Math.abs(buyM) + Math.abs(sellM) > 0) {
      sc += _fqClamp((buyM + sellM) / (Math.abs(buyM) + Math.abs(sellM)) * 15, -15, 15, 0);
    }
    sc = _fqClamp(sc, 0, 100, 50);
    const asOf = wf?.fast_updated_at || wf?.generated_at || null;
    pillars.push({
      id: "whale_flows", label: "Sys 15 Whale Flows", system: "Sys 15", weight: FQ_CONSENSUS_WEIGHTS.whale_flows,
      available: true, score: Number(sc.toFixed(1)), risk_score: Number((100 - sc).toFixed(1)),
      signal: sigOf(sc), summary: `TIC ${tic12m >= 0 ? "+" : ""}${tic12m.toFixed(2)}% YoY · SOMA ${somaAct}`,
      as_of: asOf, fresh: _fqFreshnessTag(Boolean(errs.whale_flows), asOf, false, Boolean(wf?.fallback)),
    });
  } else {
    pillars.push({
      id: "whale_flows", label: "Sys 15 Whale Flows", system: "Sys 15", weight: FQ_CONSENSUS_WEIGHTS.whale_flows,
      available: false, score: null, risk_score: null, signal: "MISSING",
      summary: errs.whale_flows ? `Error: ${errs.whale_flows}` : "Awaiting snapshot",
      as_of: null, fresh: _fqFreshnessTag(Boolean(errs.whale_flows), null),
    });
  }

  // Pillar 5: Sys 16 Frontier Quant Lab
  const fq = STATE.cockpitFrontierQuant;
  const fqHk = fq?.headline_kpis || null;
  if (fqHk && Object.keys(fqHk).length) {
    let sc = 80;
    const ft5Pct = _fqSafeNum(fqHk.ft5_pct, 50);
    const cs5Val = _fqSafeNum(fqHk.cs5_val, 1);
    if (ft5Pct > 90) sc -= 30;
    else if (ft5Pct > 80) sc -= 18;
    else if (ft5Pct > 65) sc -= 8;
    if (ft5Pct > 80 && cs5Val <= 1) sc -= 15;
    const psyCnt = Math.trunc(_fqClamp(fqHk.psy_bubble_count, 0, 20, 0));
    sc -= Math.min(20, psyCnt * 4);
    const liqAssets = fqHk.liquidity_stress_assets || [];
    const liqCnt = Array.isArray(liqAssets) ? liqAssets.length : Math.trunc(_fqClamp(liqAssets, 0, 10, 0));
    sc -= Math.min(15, liqCnt * 3);

    const lmf = fq?.live_macro_feeds || {};
    const ofrFsiV = _fqSafeNum(lmf?.ofr_stress_repo?.fsi?.fsi, null);
    if (ofrFsiV !== null) {
      if (ofrFsiV > 0) sc -= 10;
      else if (ofrFsiV < -1) sc += 5;
    }
    const skewV = _fqSafeNum(lmf?.cboe_vol_suite?.indices?.SKEW?.value, null);
    if (skewV !== null && skewV > 145) sc -= 5;
    const vRatio = _fqSafeNum(lmf?.cboe_vol_suite?.ratios?.vix_vix3m, null);
    if (vRatio !== null && vRatio > 1) sc -= 10;
    sc = _fqClamp(sc, 0, 100, 50);

    const asOf = fq?.last_refresh_at || fq?.live_macro_feeds?.updated_at || fq?.generated_at || null;
    const liveCnt = Number(lmf.live_count ?? 0);
    const totGrp = Number(lmf.total_groups ?? 5);
    pillars.push({
      id: "frontier_quant", label: "Sys 16 Frontier", system: "Sys 16", weight: FQ_CONSENSUS_WEIGHTS.frontier_quant,
      available: true, score: Number(sc.toFixed(1)), risk_score: Number((100 - sc).toFixed(1)),
      signal: sigOf(sc), summary: `FT5 ${ft5Pct.toFixed(0)}%ile · CS5 ${cs5Val.toFixed(2)} · PSY ${psyCnt} · Stress ${liqCnt}`,
      as_of: asOf, fresh: _fqFreshnessTag(Boolean(errs.frontier_quant) || liveCnt === 0, asOf, liveCnt === totGrp && totGrp > 0, liveCnt > 0 && liveCnt < totGrp),
    });
  } else {
    pillars.push({
      id: "frontier_quant", label: "Sys 16 Frontier", system: "Sys 16", weight: FQ_CONSENSUS_WEIGHTS.frontier_quant,
      available: false, score: null, risk_score: null, signal: "MISSING",
      summary: errs.frontier_quant ? `Error: ${errs.frontier_quant}` : "Awaiting snapshot",
      as_of: null, fresh: _fqFreshnessTag(Boolean(errs.frontier_quant), null),
    });
  }

  const avail = pillars.filter((p) => p.available && p.score !== null);
  let consensusScore = 50, spread = 0, bullN = 0, bearN = 0, neutN = 0;
  if (avail.length) {
    const wSum = avail.reduce((s, p) => s + p.weight, 0);
    consensusScore = avail.reduce((s, p) => s + p.weight * p.score, 0) / wSum;
    const scores = avail.map((p) => p.score);
    spread = Math.max(...scores) - Math.min(...scores);
    bullN = scores.filter((s) => s >= 60).length;
    bearN = scores.filter((s) => s <= 40).length;
    neutN = scores.length - bullN - bearN;
  }
  const systemicRisk = 100 - consensusScore;
  let regime = "DEFENSIVE_RISK_OFF", budget = "15–35%";
  if (consensusScore >= 65) { regime = "RISK_ON"; budget = "85–100%"; }
  else if (consensusScore >= 50) { regime = "SELECTIVE_CONSTRUCTIVE"; budget = "65–80%"; }
  else if (consensusScore >= 35) { regime = "MIXED_CAUTIOUS"; budget = "40–60%"; }

  const conflictFlag = spread >= 35 || (bullN >= 1 && bearN >= 1);
  const conflictLevel = (spread >= 45 || (bullN >= 2 && bearN >= 2)) ? "HIGH" : (conflictFlag ? "MODERATE" : "LOW");

  return {
    source_mode: "LIVE_CLIENT",
    consensus_score: Number(consensusScore.toFixed(1)),
    systemic_risk_score: Number(systemicRisk.toFixed(1)),
    regime,
    risk_budget_pct: budget,
    conflict_flag: conflictFlag,
    conflict_level: conflictLevel,
    spread: Number(spread.toFixed(1)),
    bullish_count: bullN,
    bearish_count: bearN,
    neutral_count: neutN,
    available_count: avail.length,
    total_pillars: pillars.length,
    pillars,
  };
}

function renderCockpitConsensus() {
  const banner = $("cockpit-consensus-banner");
  if (!banner) return;

  const preview = STATE.cockpitFrontierQuant?.consensus_preview || null;
  let data;
  if (!_cockpitConsensusSettled && preview && (preview.pillars || []).length) {
    data = {
      ...preview,
      source_mode: "SEEDED_PREVIEW",
      pillars: (preview.pillars || []).map((p) => ({
        ...p,
        fresh: p.available ? _fqFreshnessTag(false, p.as_of, false, true) : _fqFreshnessTag(true, null),
      })),
    };
  } else {
    data = computeCrossSystemConsensusJS();
  }

  const sc = Number(data.consensus_score ?? 50);
  const reg = String(data.regime || "MIXED_CAUTIOUS");
  banner.classList.remove("is-risk-on", "is-constructive", "is-cautious", "is-risk-off");
  banner.classList.add(
    reg === "RISK_ON" ? "is-risk-on" :
    (reg === "SELECTIVE_CONSTRUCTIVE" ? "is-constructive" :
    (reg === "MIXED_CAUTIOUS" ? "is-cautious" : "is-risk-off"))
  );

  const scCls = sc >= 65 ? "text-emerald" : (sc >= 50 ? "text-cyan" : (sc >= 35 ? "text-amber" : "text-rose"));
  if ($("cc-score-val")) {
    $("cc-score-val").className = `consensus-score-num ${scCls}`;
    $("cc-score-val").textContent = sc.toFixed(1);
  }
  if ($("cc-score-marker")) $("cc-score-marker").style.left = `${_fqClamp(sc, 2, 98, 50)}%`;
  if ($("cc-regime-badge")) {
    $("cc-regime-badge").textContent = reg;
    $("cc-regime-badge").className = `badge ${sc >= 50 ? "badge-pass" : (sc >= 35 ? "badge-rescue" : "badge-fail")}`;
  }
  if ($("cc-budget-val")) $("cc-budget-val").textContent = data.risk_budget_pct || "—";
  if ($("cc-sysrisk-val")) {
    const sr = Number(data.systemic_risk_score ?? (100 - sc));
    $("cc-sysrisk-val").className = `consensus-stat-val ${sr >= 60 ? "text-rose" : (sr >= 45 ? "text-amber" : "text-emerald")}`;
    $("cc-sysrisk-val").textContent = `${sr.toFixed(1)} / 100`;
  }
  if ($("cc-conflict-val")) {
    const lvl = String(data.conflict_level || "LOW").toUpperCase();
    const cLabel = lvl === "HIGH" ? "HIGH" : (lvl === "MODERATE" ? "MODERATE" : "ALIGNED");
    const cCls = lvl === "HIGH" ? "fq-badge-fail" : (lvl === "MODERATE" ? "fq-badge-warn" : "fq-badge-pass");
    $("cc-conflict-val").innerHTML = `<span class="${cCls}" style="font-size:10px;">${cLabel}</span> <span style="font-family:var(--font-mono);font-size:12px;">Δ ${Number(data.spread ?? 0).toFixed(1)}</span>`;
  }
  if ($("cc-votes-val")) {
    $("cc-votes-val").innerHTML = `<span class="text-emerald">${data.bullish_count ?? 0}B</span> / <span class="text-rose">${data.bearish_count ?? 0}S</span> / <span class="text-amber">${data.neutral_count ?? 0}N</span>`;
  }
  if ($("cc-mode-badge")) {
    $("cc-mode-badge").textContent = data.source_mode === "SEEDED_PREVIEW" ? "CONSENSUS (PREVIEW)" : "COMMAND CONSENSUS";
  }
  if ($("cc-fresh-summary")) {
    $("cc-fresh-summary").textContent = `${data.available_count ?? 0}/${data.total_pillars ?? 6} Pillars Active`;
  }

  const labelShort = {
    macro_vix: "Macro/VIX",
    ai_desk: "Sys 12 AI Desk",
    medsoopa: "Sys 13 MedSoopa",
    global_intel: "Sys 14 Global Intel",
    whale_flows: "Sys 15 Whale Flows",
    frontier_quant: "Sys 16 Frontier",
  };
  if ($("cc-pillars-grid")) {
    $("cc-pillars-grid").innerHTML = (data.pillars || []).map((p) => {
      const sig = String(p.signal || "MISSING").toUpperCase();
      const sCls = sig === "BULLISH" ? "fq-badge-pass" : (sig === "BEARISH" ? "fq-badge-fail" : (sig === "NEUTRAL" ? "fq-badge-warn" : "fq-badge-offline"));
      const fresh = p.fresh || _fqFreshnessTag(!p.available, p.as_of);
      const wtPct = `${Math.round(Number(p.weight || 0) * 100)}%`;
      return `
        <div class="consensus-pillar-card sig-${_escHtml(sig)}" title="${_escHtml(p.summary || "")}">
          <div class="consensus-pillar-head">
            <span>${_escHtml(labelShort[p.id] || p.label)}</span>
            <span style="font-family:var(--font-mono);color:var(--text-muted);">${wtPct}</span>
          </div>
          <div class="consensus-pillar-score">
            <strong class="${p.score == null ? "" : (p.score >= 60 ? "text-emerald" : (p.score <= 40 ? "text-rose" : "text-amber"))}">${p.score != null ? Number(p.score).toFixed(1) : "—"}</strong>
            <span class="${sCls}">${_escHtml(sig)}</span>
          </div>
          <div class="consensus-pillar-sum">${_escHtml(p.summary || "-")}</div>
          <div class="consensus-pillar-foot">
            <span class="${fresh.cls}">${_escHtml(fresh.label)}</span>
            <span style="font-family:var(--font-mono);">${_escHtml(_fqShortAsOf(p.as_of))}</span>
          </div>
        </div>
      `;
    }).join("");
  }
}

// ===========================================================================
// System 16: Frontier Quant Lab (Lazy Sub-Tab ECharts + Interactive Calcs)
// ===========================================================================
async function loadCockpitFrontierQuant(force = false) {
  try {
    const rep = await apiFetch(force ? "/api/cockpit/frontier-quant?refresh=1" : "/api/cockpit/frontier-quant");
    STATE.cockpitFrontierQuant = rep;
    if (STATE.fqErrors) delete STATE.fqErrors.frontier_quant;
    renderCockpitFrontierQuant(rep);
    renderCockpitConsensus();
    return rep;
  } catch (err) {
    const msg = err?.message || "Network error";
    if (STATE.fqErrors) STATE.fqErrors.frontier_quant = msg;
    if ($("fq-status-badge")) {
      $("fq-status-badge").textContent = "OFFLINE / ERROR";
      $("fq-status-badge").className = "badge badge-fail";
    }
    if (_cockpitConsensusSettled) renderCockpitConsensus();
    showToast(`โหลด Frontier Quant Lab ไม่สำเร็จ: ${msg}`, 4200);
    return null;
  }
}

function _fqStatusBadgeHtml(feedObj) {
  if (!feedObj) return `<span class="fq-badge-offline">OFFLINE</span>`;
  const st = String(feedObj.status || "").toUpperCase();
  if (feedObj.from_cache) return `<span class="fq-badge-cached">CACHED</span>`;
  if (st === "LIVE") return `<span class="fq-badge-live">LIVE</span>`;
  if (st === "CACHED" || st === "STALE") return `<span class="fq-badge-cached">${_escHtml(st)}</span>`;
  return `<span class="fq-badge-offline">${_escHtml(st || "OFFLINE")}</span>`;
}

function _fqInitSelectOptions(rep) {
  const cp = rep.calc_presets || {};
  const fill = (id, arr, defVal) => {
    const el = $(id);
    if (!el || !arr?.length) return;
    const prev = el.value;
    el.innerHTML = arr.map((a) => `<option value="${_escHtml(a)}">${_escHtml(a)}</option>`).join("");
    el.value = arr.includes(prev) ? prev : (arr.includes(defVal) ? defVal : arr[0]);
  };
  fill("fq-calc-aci-asset", cp.aci_assets || [], "SPY");
  fill("fq-calc-psy-asset", cp.bsadf_assets || [], "SPY");
  fill("fq-calc-ac-inst", cp.ac_instruments || [], "US500");
  fill("fq-calc-ffd-asset", cp.ffd_assets || [], "SPY");
}

function _renderFqActiveTabOnly(tab) {
  const rep = STATE.cockpitFrontierQuant;
  if (!rep) return;
  if (!STATE.fqRenderedTabs) STATE.fqRenderedTabs = {};
  if (tab === "aci") renderFqAci(rep);
  else if (tab === "psy") renderFqPsy(rep);
  else if (tab === "turb") renderFqTurb(rep);
  else if (tab === "micro") renderFqMicro(rep);
  else if (tab === "ffd") renderFqFfd(rep);
  else if (tab === "sources") renderFqSources(rep);
  STATE.fqRenderedTabs[tab] = true;
}

function _syncFqSubTabs() {
  const tab = STATE.fqSubTab || "aci";
  document.querySelectorAll("#fq-subtabs button").forEach((b) => {
    b.classList.toggle("active", b.dataset.fqtab === tab);
  });
  ["aci", "psy", "turb", "micro", "ffd", "sources"].forEach((k) => {
    $(`fq-pane-${k}`)?.classList.toggle("hidden", k !== tab);
  });
  if (STATE.cockpitFrontierQuant && !STATE.fqRenderedTabs?.[tab]) {
    _renderFqActiveTabOnly(tab);
  }
  requestAnimationFrame(() => resizeVisibleCharts());
}

function renderCockpitFrontierQuant(rep) {
  if (!rep) return;
  const lmf = rep.live_macro_feeds || {};
  const liveCnt = Number(lmf.live_count ?? 0);
  const totGrp = Number(lmf.total_groups ?? 5);
  if ($("fq-status-badge")) {
    $("fq-status-badge").textContent = `${liveCnt}/${totGrp} LIVE`;
    $("fq-status-badge").className = `badge ${liveCnt === totGrp ? "badge-pass" : (liveCnt > 0 ? "badge-rescue" : "badge-fail")}`;
  }
  if ($("fq-date-badge")) $("fq-date-badge").textContent = `ณ ${rep.as_of_date || "-"}`;

  _fqInitSelectOptions(rep);
  renderFqMacroStrip(rep);
  renderFqTopKpis(rep);

  // Lazy ECharts rendering: reset cache and render ONLY the currently visible sub-tab
  STATE.fqRenderedTabs = {};
  const activeTab = STATE.fqSubTab || "aci";
  ["aci", "psy", "turb", "micro", "ffd", "sources"].forEach((k) => {
    $(`fq-pane-${k}`)?.classList.toggle("hidden", k !== activeTab);
  });
  document.querySelectorAll("#fq-subtabs button").forEach((b) => {
    b.classList.toggle("active", b.dataset.fqtab === activeTab);
  });
  _renderFqActiveTabOnly(activeTab);
  requestAnimationFrame(() => resizeVisibleCharts());
}

function renderFqMacroStrip(rep) {
  const box = $("fq-macro-strip");
  if (!box) return;
  const lmf = rep.live_macro_feeds || {};
  const cboe = lmf.cboe_vol_suite || {};
  const idx = cboe.indices || {};
  const tr = lmf.treasury_curves || {};
  const ofr = lmf.ofr_stress_repo || {};
  const cr = lmf.crypto_basis_fx || {};
  const ny = lmf.nyfed_dealers || {};
  const v = (obj, k, d = 2) => (obj?.[k]?.value != null ? fmtNum(obj[k].value, d) : "-");

  box.innerHTML = `
    <div class="fq-macro-card">
      <div class="fq-macro-head"><span>CBOE Vol Suite (${cboe.count ?? 0}/${cboe.expected ?? 13})</span>${_fqStatusBadgeHtml(cboe)}</div>
      <div class="fq-macro-main">VIX ${v(idx, "VIX")} · 9D ${v(idx, "VIX9D")} · 3M ${v(idx, "VIX3M")}</div>
      <div class="fq-macro-sub">VVIX ${v(idx, "VVIX", 1)} • SKEW ${v(idx, "SKEW", 1)} • COR1M ${v(idx, "COR1M", 2)}<br/>OVX ${v(idx, "OVX", 1)} • GVZ ${v(idx, "GVZ", 1)}</div>
    </div>
    <div class="fq-macro-card">
      <div class="fq-macro-head"><span>US Treasury Curves</span>${_fqStatusBadgeHtml(tr)}</div>
      <div class="fq-macro-main">10Y-2Y ${fmtSigned(tr.spread_10y_2y, 2, "%")} · 10Y-3M ${fmtSigned(tr.spread_10y_3m, 2, "%")}</div>
      <div class="fq-macro-sub">10Y Real TIPS ${fmtNum(tr.real_tips?.["10Y"], 2, "%")} • 10Y BEI ${fmtNum(tr.breakeven?.["10Y"], 2, "%")}<br/>Par 10Y ${fmtNum(tr.par?.["10Y"], 2, "%")} • 30Y ${fmtNum(tr.par?.["30Y"], 2, "%")}</div>
    </div>
    <div class="fq-macro-card">
      <div class="fq-macro-head"><span>OFR Stress &amp; Repo</span>${_fqStatusBadgeHtml(ofr)}</div>
      <div class="fq-macro-main">FSI ${fmtSigned(ofr.fsi?.fsi, 3)} <span style="font-size:10px;color:#94a3b8;">(5d ${fmtSigned(ofr.fsi?.chg_5d, 2)})</span></div>
      <div class="fq-macro-sub">DVP−TriParty ${fmtSigned(ofr.repo?.dvp_tri_spread_bps, 1, " bps")}<br/>TriP ${fmtNum(ofr.repo?.tri_party_rate, 2, "%")} ($${fmtNum(ofr.repo?.tri_party_vol_t, 2)}T) • DVP ${fmtNum(ofr.repo?.dvp_rate, 2, "%")}</div>
    </div>
    <div class="fq-macro-card">
      <div class="fq-macro-head"><span>Crypto Basis &amp; FX</span>${_fqStatusBadgeHtml(cr)}</div>
      <div class="fq-macro-main">Kimchi ${fmtSigned(cr.kimchi_premium_pct, 2, "%")} · THB ${fmtNum(cr.fx?.usd_thb, 2)}</div>
      <div class="fq-macro-sub">HL−CEX Fund ${fmtSigned(cr.hl_cex_funding_diff_bps, 2, " bps")} (HL ${fmtNum(cr.hl_funding_8h_bps, 2)})<br/>Bybit OI $${fmtNum(cr.bybit_oi_b, 2)}B • OKX $${fmtNum(cr.okx_oi_b, 2)}B • HL $${fmtNum(cr.hl_oi_b, 2)}B</div>
    </div>
    <div class="fq-macro-card">
      <div class="fq-macro-head"><span>NY Fed Dealers</span>${_fqStatusBadgeHtml(ny)}</div>
      <div class="fq-macro-main">UST Inv $${fmtNum(ny.ust_inventory?.value_b, 1)}B</div>
      <div class="fq-macro-sub">4W Δ ${fmtSigned(ny.ust_inventory?.chg_4w_b, 1, "B")} (${fmtNum(ny.ust_inventory?.pct_52w, 0, "%ile")})<br/>FTD $${fmtNum(ny.ust_fails_to_deliver?.value_b, 2)}B (${fmtSigned(ny.ust_fails_to_deliver?.chg_4w_b, 2, "B")})</div>
    </div>
  `;
}

function renderFqTopKpis(rep) {
  const box = $("fq-top-kpis");
  if (!box) return;
  const hk = rep.headline_kpis || {};
  const liqArr = hk.liquidity_stress_assets || [];
  const turbCls = Number(hk.ft5_pct ?? 50) > 80 ? "text-rose" : (Number(hk.ft5_pct ?? 50) > 65 ? "text-amber" : "text-emerald");
  const riskCls = Number(hk.frontier_risk_score ?? 50) >= 60 ? "text-rose" : (Number(hk.frontier_risk_score ?? 50) >= 40 ? "text-amber" : "text-emerald");
  box.innerHTML = `
    <div class="kpi-card"><div class="kpi-label">ACI 95% Kupiec (SPY)</div><div class="kpi-value text-emerald" style="font-size:16px;">${fmtNum(hk.aci_spy_cov_95, 2, "%")} <span style="font-size:11px;color:#94a3b8;">(${hk.aci_pass_count ?? 0}/8 PASS)</span></div><div class="kpi-sub">Next-day Band ±${fmtNum(hk.aci_spy_width_pct, 2, "%")}</div></div>
    <div class="kpi-card"><div class="kpi-label">PSY Bubble Alerts</div><div class="kpi-value ${(hk.psy_bubble_count ?? 0) > 0 ? "text-rose" : "text-emerald"}" style="font-size:16px;">${hk.psy_bubble_count ?? 0} Active</div><div class="kpi-sub">Top: ${_escHtml(hk.psy_top_alert || "-")}</div></div>
    <div class="kpi-card"><div class="kpi-label">Turbulence FT5 / CS5</div><div class="kpi-value ${turbCls}" style="font-size:15px;">${fmtNum(hk.ft5_pct, 0, "%ile")} · CS ${fmtNum(hk.cs5_val, 2)}</div><div class="kpi-sub">${_escHtml(hk.turb_regime || "-")} • COR1M ${fmtNum(hk.live_cor1m, 2)}</div></div>
    <div class="kpi-card"><div class="kpi-label">Frontier Risk / FFD d*</div><div class="kpi-value ${riskCls}" style="font-size:15.5px;">Risk ${fmtNum(hk.frontier_risk_score, 1)} <span style="font-size:11px;color:#38bdf8;">• d* ${fmtNum(hk.ffd_median_dstar, 2)}</span></div><div class="kpi-sub">Stress: ${_escHtml(liqArr.length ? liqArr.join(", ") : "None")} • OFR ${fmtSigned(hk.live_ofr_fsi, 2)}</div></div>
  `;
}

// --- Sub-Tab 1: ACI Conformal Tail ---
function renderFqAci(rep) {
  const aci = rep.aci_conformal || {};
  const rows = aci.kupiec_95 || [];
  if ($("fq-aci-pass-chip")) {
    $("fq-aci-pass-chip").textContent = `ACI ${aci.aci_pass_count ?? 0}/${aci.total_assets ?? rows.length} PASS vs Gauss ${aci.gauss_pass_count ?? 0}/${aci.total_assets ?? rows.length}`;
  }
  if ($("fq-aci-kupiec-table")) {
    $("fq-aci-kupiec-table").innerHTML = `
      <thead><tr><th>Asset</th><th class="num">ACI Cov%</th><th class="num">p-val</th><th>ACI</th><th class="num">Gauss%</th><th>Gauss</th><th class="num">COVID A/G</th><th class="num">Next Band</th></tr></thead>
      <tbody>${rows.map((r) => `
        <tr>
          <td><strong>${_escHtml(r.asset)}</strong><div style="font-size:9px;color:var(--text-muted);">${r.oos_days}d</div></td>
          <td class="num text-emerald"><strong>${fmtNum(r.aci_cov_pct, 2, "%")}</strong></td>
          <td class="num" style="font-family:var(--font-mono);font-size:10px;">${fmtNum(r.aci_p, 3)}</td>
          <td><span class="${r.aci_pass ? "fq-badge-pass" : "fq-badge-fail"}">${r.aci_pass ? "PASS" : "FAIL"}</span></td>
          <td class="num">${fmtNum(r.gauss_cov_pct, 2, "%")}</td>
          <td><span class="${r.gauss_pass ? "fq-badge-pass" : "fq-badge-fail"}">${r.gauss_pass ? "PASS" : "FAIL"}</span></td>
          <td class="num" style="font-size:10px;">${fmtNum(r.covid_aci_pct, 1)} / ${fmtNum(r.covid_gauss_pct, 1)}</td>
          <td class="num text-cyan" style="font-family:var(--font-mono);">±${fmtNum(r.next_band_pct, 2, "%")}</td>
        </tr>
      `).join("")}</tbody>
    `;
  }
  const bc = aci.spy_band_chart || {};
  const chBand = getOrCreateChart("chart-fq-aci-band");
  if (chBand && (bc.dates || []).length) {
    chBand.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 10.5 } },
      legend: { data: ["ACI Band %", "Gaussian Band %", "|Daily Ret| %"], textStyle: { color: "#cbd5e1", fontSize: 9.5 }, top: 0 },
      grid: { left: 42, right: 14, top: 28, bottom: 26 },
      xAxis: { type: "category", data: bc.dates, axisLabel: { color: "#94a3b8", fontSize: 9 } },
      yAxis: { type: "value", axisLabel: { color: "#94a3b8", fontSize: 9, formatter: (v) => `${v}%` }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [
        { name: "|Daily Ret| %", type: "bar", itemStyle: { color: "rgba(148,163,184,0.32)" }, data: bc.abs_ret_pct },
        { name: "ACI Band %", type: "line", showSymbol: false, lineStyle: { color: "#a855f7", width: 2.2 }, data: bc.aci_band_pct },
        { name: "Gaussian Band %", type: "line", showSymbol: false, lineStyle: { color: "#f59e0b", width: 1.6, type: "dashed" }, data: bc.gauss_band_pct },
      ],
    }, true);
  }
  renderFqAciEq(rep);
  if (STATE.fqLastAciCalc) renderFqAciCalc(STATE.fqLastAciCalc);
  else if ($("fq-calc-aci-result")) {
    $("fq-calc-aci-result").innerHTML = `<div class="fq-res-item" style="grid-column:1/-1;color:var(--text-muted);">ปรับพารามิเตอร์แล้วกด <strong>▶ คำนวณ ACI สด</strong> เพื่อคำนวณ Next-day Conformal VaR band &amp; Kupiec POF</div>`;
  }
}

function renderFqAciEq(rep) {
  const tsMap = rep?.aci_conformal?.tail_sizing || {};
  const asset = STATE.fqAciEqAsset || "SPY";
  const mode = STATE.fqAciEqMode || "weekly";
  const ts = tsMap[asset] || tsMap.SPY || {};
  if ($("fq-aci-eq-asset")) $("fq-aci-eq-asset").value = asset;
  $("btn-fq-aci-daily")?.classList.toggle("btn-primary", mode === "daily");
  $("btn-fq-aci-daily")?.classList.toggle("btn-outline", mode !== "daily");
  $("btn-fq-aci-weekly")?.classList.toggle("btn-primary", mode === "weekly");
  $("btn-fq-aci-weekly")?.classList.toggle("btn-outline", mode !== "weekly");

  const stats = mode === "daily" ? (ts.daily_90_gross || {}) : (ts.weekly_95_net10bps || {});
  const fmtCard = (lbl, o, cls) => `<div class="fq-res-item"><span>${lbl} (${asset})</span><strong class="${cls}">Sh ${fmtNum(o?.sharpe, 2)} · MDD ${fmtNum(o?.mdd_pct, 1, "%")}</strong><span style="margin-top:2px;">CAGR ${fmtNum(o?.cagr_pct, 1, "%")} · Cal ${fmtNum(o?.calmar, 2)}</span></div>`;
  if ($("fq-aci-eq-kpis")) {
    $("fq-aci-eq-kpis").innerHTML =
      fmtCard("ACI Tail-Sized", stats.aci, "text-emerald") +
      fmtCard("Gaussian Vol-Target", stats.gauss_vt, "text-amber") +
      fmtCard("Buy &amp; Hold", stats.buy_hold, "text-cyan");
  }
  const ch = getOrCreateChart("chart-fq-aci-eq");
  const c = ts.chart || {};
  if (ch && (c.dates || []).length) {
    ch.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 10.5 } },
      legend: { data: ["ACI Tail-Sized", "Gaussian VT", "Buy & Hold"], textStyle: { color: "#cbd5e1", fontSize: 9.5 }, top: 0 },
      grid: { left: 48, right: 14, top: 28, bottom: 26 },
      xAxis: { type: "category", data: c.dates, axisLabel: { color: "#94a3b8", fontSize: 9 } },
      yAxis: { type: "value", scale: true, axisLabel: { color: "#94a3b8", fontSize: 9 }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [
        { name: "ACI Tail-Sized", type: "line", showSymbol: false, lineStyle: { color: "#10b981", width: 2.3 }, data: c.aci_eq },
        { name: "Gaussian VT", type: "line", showSymbol: false, lineStyle: { color: "#f59e0b", width: 1.7, type: "dashed" }, data: c.gauss_eq },
        { name: "Buy & Hold", type: "line", showSymbol: false, lineStyle: { color: "#38bdf8", width: 1.4 }, data: c.bh_eq },
      ],
    }, true);
  }
}

function renderFqAciCalc(res) {
  if (!res) return;
  if ($("fq-calc-aci-result")) {
    $("fq-calc-aci-result").innerHTML = `
      <div class="fq-res-item"><span>Next-day ACI Band</span><strong class="text-cyan">±${fmtNum(res.next_day_band_pct, 2, "%")}</strong></div>
      <div class="fq-res-item"><span>vs Gaussian Band</span><strong class="text-amber">±${fmtNum(res.next_day_gauss_band_pct, 2, "%")} (${fmtNum(res.next_day_width_ratio, 2)}×)</strong></div>
      <div class="fq-res-item"><span>OOS Coverage / Nom</span><strong class="${res.aci_pass ? "text-emerald" : "text-rose"}">${fmtNum(res.aci_coverage_pct, 2, "%")} / ${fmtNum(res.nominal_coverage_pct, 0, "%")}</strong></div>
      <div class="fq-res-item"><span>Kupiec p-value</span><strong>${fmtNum(res.aci_kupiec_p, 4)} <span class="${res.aci_pass ? "fq-badge-pass" : "fq-badge-fail"}">${res.aci_pass ? "PASS" : "FAIL"}</span></strong></div>
      <div class="fq-res-item"><span>Gauss Coverage</span><strong class="${res.gauss_pass ? "text-emerald" : "text-rose"}">${fmtNum(res.gauss_coverage_pct, 2, "%")} (${res.gauss_pass ? "PASS" : "FAIL"})</strong></div>
      <div class="fq-res-item"><span>Next α<sub>t</sub></span><strong>${fmtNum(res.next_day_alpha_t, 4)}</strong></div>
    `;
  }
  const ch = getOrCreateChart("chart-fq-aci-calc");
  const s = res.series || {};
  if (ch && (s.dates || []).length) {
    ch.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 10.5 } },
      legend: { data: ["ACI Band %", "Gauss Band %", "|Ret| %"], textStyle: { color: "#cbd5e1", fontSize: 9.5 }, top: 0 },
      grid: { left: 42, right: 14, top: 28, bottom: 26 },
      xAxis: { type: "category", data: s.dates, axisLabel: { color: "#94a3b8", fontSize: 9 } },
      yAxis: { type: "value", axisLabel: { color: "#94a3b8", fontSize: 9, formatter: (v) => `${v}%` }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [
        { name: "|Ret| %", type: "bar", itemStyle: { color: "rgba(148,163,184,0.3)" }, data: s.abs_ret_pct },
        { name: "ACI Band %", type: "line", showSymbol: false, lineStyle: { color: "#a855f7", width: 2.1 }, data: s.aci_band_pct },
        { name: "Gauss Band %", type: "line", showSymbol: false, lineStyle: { color: "#f59e0b", width: 1.5, type: "dashed" }, data: s.gauss_band_pct },
      ],
    }, true);
  }
}

// --- Sub-Tab 2: PSY Bubble Radar ---
function _fqRegimeBadge(reg) {
  const r = String(reg || "NORMAL").toUpperCase();
  if (r.includes("BUBBLE") && !r.includes("EXHAUST")) return `<span class="fq-badge-fail">${_escHtml(r)}</span>`;
  if (r.includes("CRASH")) return `<span class="fq-badge-fail">${_escHtml(r)}</span>`;
  if (r.includes("EXHAUST")) return `<span class="fq-badge-warn">${_escHtml(r)}</span>`;
  return `<span class="fq-badge-pass">${_escHtml(r)}</span>`;
}

function renderFqPsy(rep) {
  const psy = rep.psy_bsadf || {};
  if ($("fq-psy-cv-chip")) $("fq-psy-cv-chip").textContent = `CV 90/95/99: ${fmtNum(psy.cv_90, 2)} / ${fmtNum(psy.cv_95, 2)} / ${fmtNum(psy.cv_99, 2)} • ${psy.active_alert_count ?? 0} Active`;
  if ($("fq-psy-radar-table")) {
    $("fq-psy-radar-table").innerHTML = `
      <thead><tr><th>Asset</th><th class="num">GSADF</th><th class="num">BSADF Now</th><th class="num">Episodes</th><th>Peak Date</th><th>Regime</th></tr></thead>
      <tbody>${(psy.radar || []).map((r) => `
        <tr>
          <td><strong>${_escHtml(r.asset)}</strong></td>
          <td class="num text-amber"><strong>${fmtNum(r.gsadf, 2)}</strong></td>
          <td class="num ${r.exceeds_99 ? "text-rose" : (r.exceeds_95 ? "text-amber" : "text-cyan")}" style="font-family:var(--font-mono);"><strong>${fmtSigned(r.latest_bsadf, 2)}</strong></td>
          <td class="num">${r.episodes ?? 0}</td>
          <td style="font-size:10px;font-family:var(--font-mono);">${_escHtml(r.peak_date || "-")}</td>
          <td>${_fqRegimeBadge(r.regime)}</td>
        </tr>
      `).join("")}</tbody>
    `;
  }
  const tlKeys = Object.keys(psy.timelines || {});
  if (!tlKeys.includes(STATE.fqPsyAsset) && tlKeys.length) STATE.fqPsyAsset = tlKeys[0];
  if ($("fq-psy-asset-btns")) {
    $("fq-psy-asset-btns").innerHTML = tlKeys.map((k) =>
      `<button type="button" class="btn ${k === STATE.fqPsyAsset ? "btn-primary" : "btn-outline"} btn-xs fq-psy-tl-btn" data-psytl="${_escHtml(k)}">${_escHtml(k)}</button>`
    ).join("");
  }
  renderFqPsyTimeline(rep);

  if ($("fq-psy-compare-table")) {
    $("fq-psy-compare-table").innerHTML = `
      <thead><tr><th>Asset</th><th class="num">B&amp;H Sh / MDD</th><th class="num">ImmCut Sh / MDD</th><th class="num">ExhCut Sh / MDD</th><th>Winner</th><th class="num">Fwd 12w Bub vs Norm</th></tr></thead>
      <tbody>${(psy.compare_table || []).map((r) => `
        <tr>
          <td><strong>${_escHtml(r.asset)}</strong></td>
          <td class="num">${fmtNum(r.bh_sharpe, 2)} / ${fmtNum(r.bh_mdd_pct, 1, "%")}</td>
          <td class="num">${fmtNum(r.imm_sharpe, 2)} / ${fmtNum(r.imm_mdd_pct, 1, "%")}</td>
          <td class="num">${fmtNum(r.exh_sharpe, 2)} / ${fmtNum(r.exh_mdd_pct, 1, "%")}</td>
          <td><span class="${r.winner === "B&H" ? "fq-badge-warn" : "fq-badge-pass"}">${_escHtml(r.winner)}</span></td>
          <td class="num" style="font-size:10px;"><span class="${(r.fwd12_bubble_pct ?? 0) < 0 ? "text-rose" : "text-emerald"}">${fmtSigned(r.fwd12_bubble_pct, 1, "%")}</span> vs ${fmtSigned(r.fwd12_normal_pct, 1, "%")}</td>
        </tr>
      `).join("")}</tbody>
    `;
  }
  if (STATE.fqLastPsyCalc) renderFqPsyCalc(STATE.fqLastPsyCalc);
  else if ($("fq-calc-psy-result")) {
    $("fq-calc-psy-result").innerHTML = `<div class="fq-res-item" style="grid-column:1/-1;color:var(--text-muted);">เลือกสินทรัพย์และหน้าต่าง min/max แล้วกด <strong>▶ คำนวณ BSADF สด</strong></div>`;
  }
}

function renderFqPsyTimeline(rep) {
  const psy = rep?.psy_bsadf || {};
  const asset = STATE.fqPsyAsset || "SPY";
  const tl = psy.timelines?.[asset] || {};
  document.querySelectorAll(".fq-psy-tl-btn").forEach((b) => {
    b.classList.toggle("btn-primary", b.dataset.psytl === asset);
    b.classList.toggle("btn-outline", b.dataset.psytl !== asset);
  });
  const ch = getOrCreateChart("chart-fq-psy-timeline");
  if (ch && (tl.dates || []).length) {
    ch.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 10.5 } },
      legend: { data: [`${asset} BSADF`, "Price"], textStyle: { color: "#cbd5e1", fontSize: 9.5 }, top: 0 },
      grid: { left: 42, right: 48, top: 28, bottom: 26 },
      xAxis: { type: "category", data: tl.dates, axisLabel: { color: "#94a3b8", fontSize: 9 } },
      yAxis: [
        { type: "value", scale: true, axisLabel: { color: "#a855f7", fontSize: 9 }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
        { type: "value", scale: true, axisLabel: { color: "#38bdf8", fontSize: 9 }, splitLine: { show: false } },
      ],
      series: [
        {
          name: `${asset} BSADF`, type: "line", showSymbol: false, lineStyle: { color: "#a855f7", width: 2.1 }, data: tl.bsadf,
          markLine: {
            symbol: "none", silent: true,
            data: [
              { yAxis: psy.cv_95 ?? 0.584, lineStyle: { color: "#f59e0b", type: "dashed" }, label: { formatter: "95% CV", color: "#fcd34d", fontSize: 9 } },
              { yAxis: psy.cv_99 ?? 1.207, lineStyle: { color: "#f43f5e", type: "dashed" }, label: { formatter: "99% CV", color: "#fb7185", fontSize: 9 } },
            ],
          },
        },
        { name: "Price", type: "line", yAxisIndex: 1, showSymbol: false, lineStyle: { color: "rgba(56,189,248,0.55)", width: 1.4 }, data: tl.prices },
      ],
    }, true);
  }
}

function renderFqPsyCalc(res) {
  if (!res) return;
  if ($("fq-calc-psy-result")) {
    $("fq-calc-psy-result").innerHTML = `
      <div class="fq-res-item"><span>GSADF Peak</span><strong class="text-amber">${fmtNum(res.gsadf, 3)}</strong></div>
      <div class="fq-res-item"><span>Latest BSADF</span><strong class="${res.exceeds_95 ? "text-rose" : "text-cyan"}">${fmtSigned(res.latest_bsadf, 3)}</strong></div>
      <div class="fq-res-item"><span>Regime</span><div>${_fqRegimeBadge(res.regime)}</div></div>
      <div class="fq-res-item"><span>Episodes (&gt;95%)</span><strong>${res.bubble_episodes_count ?? 0}</strong></div>
      <div class="fq-res-item"><span>Peak Date</span><strong style="font-size:11.5px;">${_escHtml(res.peak_date || "-")}</strong></div>
      <div class="fq-res-item"><span>Latest Price</span><strong>${fmtNum(res.latest_price, 2)}</strong></div>
    `;
  }
  const ch = getOrCreateChart("chart-fq-psy-calc");
  const s = res.series || {};
  if (ch && (s.dates || []).length) {
    ch.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 10.5 } },
      legend: { data: ["BSADF", "Price"], textStyle: { color: "#cbd5e1", fontSize: 9.5 }, top: 0 },
      grid: { left: 42, right: 48, top: 28, bottom: 26 },
      xAxis: { type: "category", data: s.dates, axisLabel: { color: "#94a3b8", fontSize: 9 } },
      yAxis: [
        { type: "value", scale: true, axisLabel: { color: "#a855f7", fontSize: 9 }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
        { type: "value", scale: true, axisLabel: { color: "#38bdf8", fontSize: 9 }, splitLine: { show: false } },
      ],
      series: [
        {
          name: "BSADF", type: "line", showSymbol: false, lineStyle: { color: "#a855f7", width: 2.1 }, data: s.bsadf,
          markLine: { symbol: "none", silent: true, data: [{ yAxis: res.cv ?? 0.584, lineStyle: { color: "#f43f5e", type: "dashed" }, label: { formatter: `CV ${fmtNum(res.cv, 2)}`, color: "#fb7185", fontSize: 9 } }] },
        },
        { name: "Price", type: "line", yAxisIndex: 1, showSymbol: false, lineStyle: { color: "rgba(56,189,248,0.55)", width: 1.4 }, data: s.prices },
      ],
    }, true);
  }
}

// --- Sub-Tab 3: Turbulence & Correlation Surprise ---
function renderFqTurb(rep) {
  const tb = rep.turbulence_cs || {};
  const s = tb.series || {};
  const lmf = rep.live_macro_feeds || {};
  if ($("fq-turb-regime-chip")) {
    $("fq-turb-regime-chip").textContent = `${tb.regime || "-"} • FT5 ${fmtNum(tb.latest_ft5, 2)} (${fmtNum(tb.ft5_pct, 0, "%ile")}) • CS5 ${fmtNum(tb.latest_cs5, 2)}`;
  }
  const ch = getOrCreateChart("chart-fq-turb-series");
  if (ch && (s.dates || []).length) {
    ch.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 10.5 } },
      legend: { data: ["FT5 Turbulence", "CS5 Corr Surprise"], textStyle: { color: "#cbd5e1", fontSize: 9.5 }, top: 0 },
      grid: { left: 42, right: 42, top: 28, bottom: 26 },
      xAxis: { type: "category", data: s.dates, axisLabel: { color: "#94a3b8", fontSize: 9 } },
      yAxis: [
        { type: "value", scale: true, axisLabel: { color: "#f43f5e", fontSize: 9 }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
        { type: "value", scale: true, axisLabel: { color: "#38bdf8", fontSize: 9 }, splitLine: { show: false } },
      ],
      series: [
        { name: "FT5 Turbulence", type: "line", showSymbol: false, lineStyle: { color: "#f43f5e", width: 2.0 }, areaStyle: { color: "rgba(244,63,94,0.1)" }, data: s.ft5 },
        {
          name: "CS5 Corr Surprise", type: "line", yAxisIndex: 1, showSymbol: false, lineStyle: { color: "#38bdf8", width: 1.7 }, data: s.cs5,
          markLine: { symbol: "none", silent: true, data: [{ yAxis: 1.0, lineStyle: { color: "#f59e0b", type: "dashed" }, label: { formatter: "CS=1.0", color: "#fcd34d", fontSize: 9 } }] },
        },
      ],
    }, true);
  }
  if ($("fq-turb-quads")) {
    const qCls = (q) => (q.includes("Panic") ? "is-panic" : (q.includes("Idio") ? "is-idio" : (q.includes("Decoupled") ? "is-calm" : "is-normal")));
    $("fq-turb-quads").innerHTML = (tb.quadrants || []).map((q) => `
      <div class="fq-quad-card ${qCls(String(q.quadrant || ""))}">
        <div style="font-size:11.5px;font-weight:700;color:#f1f5f9;">${_escHtml(q.quadrant)}</div>
        <div style="font-size:10px;color:var(--text-muted);margin:2px 0 6px;">${q.days} วัน (${fmtNum(q.pct_time, 1, "%")})</div>
        <div style="font-family:var(--font-mono);font-size:11px;">Vol 1d: <strong>${fmtNum(q.next_1d_vol_pct, 1, "%")}</strong> • Sh: <strong class="${(q.next_1d_sharpe ?? 0) >= 0.8 ? "text-emerald" : "text-rose"}">${fmtNum(q.next_1d_sharpe, 2)}</strong></div>
        <div style="font-size:10px;color:#cbd5e1;">Ann Ret: ${fmtSigned(q.ann_ret_pct, 1, "%")}</div>
      </div>
    `).join("");
  }
  if ($("fq-turb-crosscheck")) {
    const cor1m = lmf?.cboe_vol_suite?.indices?.COR1M?.value;
    const skew = lmf?.cboe_vol_suite?.indices?.SKEW?.value;
    const fsi = lmf?.ofr_stress_repo?.fsi?.fsi;
    const fsi5d = lmf?.ofr_stress_repo?.fsi?.chg_5d;
    const dvp = lmf?.ofr_stress_repo?.repo?.dvp_tri_spread_bps;
    const corCls = cor1m > 30 ? "text-rose" : (cor1m > 20 ? "text-amber" : "text-emerald");
    const fsiCls = fsi > 0 ? "text-rose" : (fsi < -1 ? "text-emerald" : "text-amber");
    $("fq-turb-crosscheck").innerHTML = `
      <div class="fq-inline-result" style="grid-template-columns:repeat(2,minmax(0,1fr));margin-bottom:8px;">
        <div class="fq-res-item"><span>CBOE COR1M (Implied Corr)</span><strong class="${corCls}">${fmtNum(cor1m, 2)}</strong></div>
        <div class="fq-res-item"><span>OFR Financial Stress Index</span><strong class="${fsiCls}">${fmtSigned(fsi, 3)} (5d ${fmtSigned(fsi5d, 2)})</strong></div>
        <div class="fq-res-item"><span>CBOE SKEW</span><strong class="${skew > 145 ? "text-amber" : "text-cyan"}">${fmtNum(skew, 2)}</strong></div>
        <div class="fq-res-item"><span>DVP − TriParty Repo</span><strong>${fmtSigned(dvp, 1, " bps")}</strong></div>
      </div>
      <div style="font-size:11px;color:#cbd5e1;line-height:1.45;">
        • Historical Peak: <strong>${fmtNum(tb.peak_ft, 2)}</strong> (${_escHtml(tb.peak_date || "-")}) • Lag-1 Autocorr: <strong>${fmtNum(tb.lag1_autocorr, 3)}</strong><br/>
        • Basket (${(tb.basket || []).length}): ${_escHtml((tb.basket || []).join(", "))}<br/>
        • ถ้า COR1M พุ่งควบคู่ OFR FSI &gt; 0 และ FT5 &gt; 80%ile = Synchronous Systemic Panic (ลด leverage ทันที)
      </div>
    `;
  }
  if ($("fq-turb-proof-table")) {
    $("fq-turb-proof-table").innerHTML = `
      <thead><tr><th>Strategy</th><th>Verdict</th><th class="num">CAGR</th><th class="num">Sharpe</th><th class="num">MaxDD</th><th class="num">Vol</th><th class="num">Calmar</th></tr></thead>
      <tbody>${(tb.proof_table || []).map((r) => {
        const v = String(r.verdict || "");
        const bCls = v.includes("PASS") ? "fq-badge-pass" : (v.includes("FAIL") ? "fq-badge-fail" : "fq-badge-warn");
        return `
          <tr>
            <td><strong>${_escHtml(r.strategy)}</strong></td>
            <td><span class="${bCls}">${_escHtml(v)}</span></td>
            <td class="num">${fmtNum(r.cagr_pct, 2, "%")}</td>
            <td class="num"><strong>${fmtNum(r.sharpe, 3)}</strong></td>
            <td class="num text-rose">${fmtNum(r.mdd_pct, 2, "%")}</td>
            <td class="num">${fmtNum(r.vol_pct, 2, "%")}</td>
            <td class="num">${fmtNum(r.calmar, 3)}</td>
          </tr>
        `;
      }).join("")}</tbody>
    `;
  }
}

// --- Sub-Tab 4: OHLC Microstructure & Almgren-Chriss ---
function renderFqMicro(rep) {
  const mc = rep.microstructure_ac || {};
  if ($("fq-micro-fx-warn")) {
    $("fq-micro-fx-warn").innerHTML = `⚠️ <strong>FX Data-Quality Disclaimer:</strong> ${_escHtml(mc.fx_warning || "Yahoo FX daily OHLC contains artificial open-vs-prevClose gaps; Close-to-Close fallback is auto-selected for FX presets.")}`;
  }
  if ($("fq-micro-audit-table")) {
    $("fq-micro-audit-table").innerHTML = `
      <thead><tr><th>Asset</th><th>Venue / Status</th><th class="num">YZ R²</th><th class="num">PK R²</th><th class="num">CC R²</th><th class="num">YZ/CC QLIKE</th><th class="num">CHL bps</th><th class="num">AR_Z</th><th class="num">O==C%</th><th class="num">Stress Vol</th></tr></thead>
      <tbody>${(mc.audit_table || []).map((r) => {
        const isFx = String(r.status || "").includes("FX");
        const stressZ = Number(r.ar_z ?? 0) > 1.5;
        return `
          <tr style="${isFx ? "background:rgba(245,158,11,0.06);" : ""}">
            <td><strong>${_escHtml(r.asset)}</strong></td>
            <td><span class="${isFx ? "fq-badge-warn" : "fq-badge-pass"}">${_escHtml(r.status)}</span></td>
            <td class="num">${fmtNum(r.yz_r2, 3)}</td>
            <td class="num">${fmtNum(r.pk_r2, 3)}</td>
            <td class="num">${fmtNum(r.cc_r2, 3)}</td>
            <td class="num" style="font-size:10px;">${fmtNum(r.yz_qlike, 3)} / ${fmtNum(r.cc_qlike, 3)}</td>
            <td class="num">${fmtNum(r.ar_spread_bps, 1)}</td>
            <td class="num ${stressZ ? "text-rose" : ""}"><strong>${fmtSigned(r.ar_z, 2)}</strong>${stressZ ? ` <span class="fq-badge-fail" style="margin-left:3px;">STRESS</span>` : ""}</td>
            <td class="num ${Number(r.o_eq_c_pct ?? 0) >= 15 ? "text-amber" : ""}">${fmtNum(r.o_eq_c_pct, 1, "%")}</td>
            <td class="num" style="font-size:10px;">${fmtNum(r.stress_fwd_vol_pct, 1)}% vs ${fmtNum(r.normal_fwd_vol_pct, 1)}%</td>
          </tr>
        `;
      }).join("")}</tbody>
    `;
  }
  const inst = $("fq-calc-ac-inst")?.value || "US500";
  _fqSyncAcPresetFields(inst, false);
  renderFqAcCalc(STATE.fqLastAcCalc || mc.default_almgren_chriss);
}

function _fqSyncAcPresetFields(inst, overwriteInputs = true) {
  const p = STATE.cockpitFrontierQuant?.microstructure_ac?.presets?.[inst];
  if (!p) return;
  if (overwriteInputs) {
    if ($("fq-calc-ac-order")) $("fq-calc-ac-order").value = p.default_order_usd ?? 100000000;
    if ($("fq-calc-ac-adv")) $("fq-calc-ac-adv").value = p.adv_usd ?? 32000000000;
  }
  if ($("fq-ac-spread-chip")) {
    $("fq-ac-spread-chip").textContent = `${inst} Spread ${fmtNum(p.spread_bps, 2)} bps (Base ${fmtNum(p.base_spread_bps, 2)} • CHL Proxy ${fmtNum(p.ar_chl_proxy_bps, 1)})${p.use_cc_fallback ? " • CC Vol Fallback" : ""}`;
  }
}

function renderFqAcCalc(res) {
  if (!res) return;
  if ($("fq-calc-ac-result")) {
    const safeTag = res.overflow_safe_branch ? ` <span class="fq-badge-warn">SAFE-EXP</span>` : "";
    $("fq-calc-ac-result").innerHTML = `
      <div class="fq-res-item"><span>Total IS Cost${safeTag}</span><strong class="text-amber">${fmtNum(res.total_is_bps, 3, " bps")} ($${Number(res.total_is_usd || 0).toLocaleString(undefined, { maximumFractionDigits: 0 })})</strong></div>
      <div class="fq-res-item"><span>Timing Risk (1σ)</span><strong class="text-rose">${fmtNum(res.timing_risk_bps, 2, " bps")} ($${Number(res.timing_risk_usd || 0).toLocaleString(undefined, { maximumFractionDigits: 0 })})</strong></div>
      <div class="fq-res-item"><span>Cost Breakdown (bps)</span><strong style="font-size:11px;">HS ${fmtNum(res.half_spread_bps, 3)} · Perm ${fmtNum(res.perm_impact_bps, 3)} · Temp ${fmtNum(res.temp_impact_bps, 3)}</strong></div>
      <div class="fq-res-item"><span>vs TWAP (IS / Risk)</span><strong class="text-cyan" style="font-size:11px;">${fmtSigned(res.vs_twap_is_diff_bps, 3)} / ${fmtSigned(res.vs_twap_risk_diff_bps, 2)} bps</strong></div>
      <div class="fq-res-item"><span>Participation</span><strong>${fmtNum(res.participation_pct, 3, "% ADV")}</strong></div>
      <div class="fq-res-item"><span>Spread / Daily Vol</span><strong>${fmtNum(res.spread_bps, 2)} bps / ${fmtNum(res.daily_vol_pct, 2, "%")}</strong></div>
    `;
  }
  const sched = res.schedule || [];
  const chS = getOrCreateChart("chart-fq-ac-sched");
  if (chS && sched.length) {
    chS.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 10.5 } },
      legend: { data: ["Trade %", "Remaining %"], textStyle: { color: "#cbd5e1", fontSize: 9.5 }, top: 0 },
      grid: { left: 42, right: 42, top: 28, bottom: 26 },
      xAxis: { type: "category", data: sched.map((s) => `S${s.slice}`), axisLabel: { color: "#94a3b8", fontSize: 9 } },
      yAxis: [
        { type: "value", axisLabel: { color: "#a855f7", fontSize: 9, formatter: (v) => `${v}%` }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
        { type: "value", min: 0, max: 100, axisLabel: { color: "#38bdf8", fontSize: 9, formatter: (v) => `${v}%` }, splitLine: { show: false } },
      ],
      series: [
        { name: "Trade %", type: "bar", itemStyle: { color: "#a855f7", borderRadius: [3, 3, 0, 0] }, data: sched.map((s) => s.trade_pct) },
        { name: "Remaining %", type: "line", yAxisIndex: 1, smooth: true, lineStyle: { color: "#38bdf8", width: 2.1 }, data: sched.map((s) => s.remaining_pct) },
      ],
    }, true);
  }
  const fr = res.frontier || [];
  const chF = getOrCreateChart("chart-fq-ac-frontier");
  if (chF && fr.length) {
    chF.setOption({
      backgroundColor: "transparent",
      tooltip: {
        trigger: "item",
        backgroundColor: "#0f172a",
        borderColor: "#334155",
        textStyle: { color: "#e2e8f0", fontSize: 10.5 },
        formatter: (p) => {
          const d = p.data?.meta;
          if (!d) return `${p.seriesName}: Risk ${p.value[0]} bps, IS ${p.value[1]} bps`;
          return `κT = <strong>${d.kappa_t}</strong><br/>IS Cost: <strong>${fmtNum(d.is_bps, 3)} bps</strong><br/>Timing Risk: <strong>${fmtNum(d.risk_bps, 2)} bps</strong>`;
        },
      },
      legend: { data: ["Frontier", "Selected κT", "TWAP"], textStyle: { color: "#cbd5e1", fontSize: 9.5 }, top: 0 },
      grid: { left: 48, right: 16, top: 28, bottom: 32 },
      xAxis: { type: "value", name: "Risk (bps)", nameLocation: "middle", nameGap: 20, nameTextStyle: { color: "#94a3b8", fontSize: 9.5 }, axisLabel: { color: "#94a3b8", fontSize: 9 }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      yAxis: { type: "value", name: "IS (bps)", scale: true, nameTextStyle: { color: "#94a3b8", fontSize: 9.5 }, axisLabel: { color: "#94a3b8", fontSize: 9 }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [
        { name: "Frontier", type: "line", smooth: true, lineStyle: { color: "#10b981", width: 2 }, itemStyle: { color: "#10b981" }, symbolSize: 6, data: fr.map((f) => ({ value: [f.risk_bps, f.is_bps], meta: f })) },
        { name: "Selected κT", type: "scatter", symbolSize: 12, itemStyle: { color: "#a855f7", borderColor: "#f8fafc", borderWidth: 1.5 }, data: [[res.timing_risk_bps, res.total_is_bps]] },
        { name: "TWAP", type: "scatter", symbol: "diamond", symbolSize: 11, itemStyle: { color: "#f59e0b" }, data: [[res.twap_risk_bps, res.twap_is_bps]] },
      ],
    }, true);
  }
}

// --- Sub-Tab 5: FFD (d*) Memory Lab ---
function renderFqFfd(rep) {
  const ffd = rep.ffd_memory || {};
  const sm = ffd.summary || {};
  if ($("fq-ffd-summary")) {
    $("fq-ffd-summary").innerHTML = `
      <div class="fq-res-item"><span>Median d*</span><strong class="text-cyan">${fmtNum(sm.median_d_star, 2)}</strong></div>
      <div class="fq-res-item"><span>Mean Memory Corr (d*)</span><strong class="text-emerald">${fmtNum(sm.mean_memory_corr_pct, 2, "%")}</strong></div>
      <div class="fq-res-item"><span>vs d=1 Returns Corr</span><strong class="text-rose">${fmtNum(sm.mean_d1_corr_pct, 2, "%")}</strong></div>
      <div class="fq-res-item"><span>Assets Audited</span><strong>${sm.n_assets ?? 0}</strong></div>
    `;
  }
  if ($("fq-ffd-assets-table")) {
    $("fq-ffd-assets-table").innerHTML = `
      <thead><tr><th>Asset</th><th class="num">d*</th><th class="num">ADF t</th><th>Stat?</th><th class="num">Mem Corr</th><th class="num">d=1 Corr</th><th class="num">Weights</th></tr></thead>
      <tbody>${(ffd.assets_table || []).map((r) => `
        <tr>
          <td><strong>${_escHtml(r.asset)}</strong></td>
          <td class="num text-cyan"><strong>${fmtNum(r.d_star, 2)}</strong></td>
          <td class="num" style="font-family:var(--font-mono);">${fmtNum(r.adf_t, 2)}</td>
          <td><span class="${r.is_stationary ? "fq-badge-pass" : "fq-badge-fail"}">${r.is_stationary ? "YES" : "NO"}</span></td>
          <td class="num text-emerald"><strong>${fmtNum(r.memory_corr_pct, 1, "%")}</strong></td>
          <td class="num text-rose">${fmtNum(r.d1_corr_pct, 1, "%")}</td>
          <td class="num">${r.weight_count ?? "-"}</td>
        </tr>
      `).join("")}</tbody>
    `;
  }
  if ($("fq-ffd-ridge-table")) {
    $("fq-ffd-ridge-table").innerHTML = `
      <thead><tr><th>Asset</th><th class="num">FFD Ridge OOS r</th><th class="num">d=1 Ridge r</th><th class="num">20d Naive IC</th><th>Verdict</th></tr></thead>
      <tbody>${(ffd.ridge_proof || []).map((r) => `
        <tr>
          <td><strong>${_escHtml(r.asset)}</strong></td>
          <td class="num ${(r.ffd_ridge_oos_r ?? 0) > 0 ? "text-emerald" : "text-rose"}"><strong>${fmtSigned(r.ffd_ridge_oos_r, 3)}</strong></td>
          <td class="num">${fmtSigned(r.d1_ridge_oos_r, 3)}</td>
          <td class="num">${fmtSigned(r.ffd_20d_ic, 3)}</td>
          <td><span class="${r.verdict === "PASSED" ? "fq-badge-pass" : "fq-badge-warn"}">${_escHtml(r.verdict)}</span></td>
        </tr>
      `).join("")}</tbody>
    `;
  }
  if ($("fq-ffd-xs-note")) {
    const xs = ffd.xs_factor_check || {};
    $("fq-ffd-xs-note").innerHTML = `<strong>Standalone XS Factor Check (${xs.n_stocks ?? 0} stocks):</strong> FFD IC <code>${fmtSigned(xs.ffd_mean_ic, 4)}</code> (t=${fmtSigned(xs.ffd_ic_t, 2)}, L-S Sh=${fmtNum(xs.ffd_ls_sharpe, 2)}) vs Mom IC <code>${fmtSigned(xs.mom_mean_ic, 4)}</code> (t=${fmtSigned(xs.mom_ic_t, 2)}).<br/>${_escHtml(xs.note || "")}`;
  }
  if (STATE.fqLastFfdCalc) {
    renderFqFfdCalc(STATE.fqLastFfdCalc);
  } else {
    if ($("fq-calc-ffd-result")) {
      $("fq-calc-ffd-result").innerHTML = `<div class="fq-res-item" style="grid-column:1/-1;color:var(--text-muted);">กำลังแสดงค่า SPY default weights &amp; scan curve — เลือกสินทรัพย์/เลื่อน <strong>d</strong> แล้วกด <strong>▶ คำนวณ FFD สด</strong> เพื่อดู Transformed Series</div>`;
    }
    const chW = getOrCreateChart("chart-fq-ffd-weights");
    const dw = ffd.default_spy_weights || [];
    if (chW && dw.length) {
      chW.setOption({
        backgroundColor: "transparent",
        tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 10.5 } },
        grid: { left: 46, right: 14, top: 20, bottom: 26 },
        xAxis: { type: "category", data: dw.map((x) => `L${x.lag}`), axisLabel: { color: "#94a3b8", fontSize: 9 } },
        yAxis: { type: "value", axisLabel: { color: "#94a3b8", fontSize: 9 }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
        series: [{ name: "Weight w_k", type: "bar", itemStyle: { color: "#a855f7" }, data: dw.map((x) => x.w) }],
      }, true);
    }
    if ($("fq-ffd-series-title")) $("fq-ffd-series-title").textContent = "ADF t-stat & Memory Correlation vs d (SPY Scan Curve)";
    const chSc = getOrCreateChart("chart-fq-ffd-series");
    const sc = ffd.default_spy_scan || [];
    if (chSc && sc.length) {
      chSc.setOption({
        backgroundColor: "transparent",
        tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 10.5 } },
        legend: { data: ["ADF t-stat", "Memory Corr %"], textStyle: { color: "#cbd5e1", fontSize: 9.5 }, top: 0 },
        grid: { left: 42, right: 42, top: 28, bottom: 26 },
        xAxis: { type: "category", data: sc.map((x) => Number(x.d).toFixed(2)), axisLabel: { color: "#94a3b8", fontSize: 9 } },
        yAxis: [
          { type: "value", axisLabel: { color: "#f43f5e", fontSize: 9 }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
          { type: "value", min: 0, max: 100, axisLabel: { color: "#10b981", fontSize: 9, formatter: (v) => `${v}%` }, splitLine: { show: false } },
        ],
        series: [
          {
            name: "ADF t-stat", type: "line", lineStyle: { color: "#f43f5e", width: 2 }, data: sc.map((x) => x.adf_t),
            markLine: { symbol: "none", silent: true, data: [{ yAxis: -2.86, lineStyle: { color: "#f59e0b", type: "dashed" }, label: { formatter: "5% CV -2.86", color: "#fcd34d", fontSize: 9 } }] },
          },
          { name: "Memory Corr %", type: "line", yAxisIndex: 1, lineStyle: { color: "#10b981", width: 2 }, data: sc.map((x) => Number(((x.corr ?? 0) * 100).toFixed(1))) },
        ],
      }, true);
    }
  }
}

function renderFqFfdCalc(res) {
  if (!res) return;
  if ($("fq-calc-ffd-result")) {
    $("fq-calc-ffd-result").innerHTML = `
      <div class="fq-res-item"><span>${_escHtml(res.asset)} d / d*</span><strong class="text-cyan">${fmtNum(res.selected_d, 2)} / ${fmtNum(res.d_star, 2)}</strong></div>
      <div class="fq-res-item"><span>ADF t-stat (CV ${fmtNum(res.adf_cv_5pct, 2)})</span><strong class="${res.is_stationary ? "text-emerald" : "text-rose"}">${fmtNum(res.adf_t, 3)} <span class="${res.is_stationary ? "fq-badge-pass" : "fq-badge-fail"}">${res.is_stationary ? "STATIONARY" : "NON-STAT"}</span></strong></div>
      <div class="fq-res-item"><span>Memory Corr %</span><strong class="text-emerald">${fmtNum(res.memory_corr_pct, 2, "%")}</strong></div>
      <div class="fq-res-item"><span>d=1 Corr %</span><strong class="text-rose">${fmtNum(res.d1_corr_pct, 2, "%")}</strong></div>
      <div class="fq-res-item"><span>Weight Window</span><strong>${res.weight_count ?? 0} lags</strong></div>
    `;
  }
  const chW = getOrCreateChart("chart-fq-ffd-weights");
  const wc = res.weights_curve || [];
  if (chW && wc.length) {
    chW.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 10.5 } },
      grid: { left: 46, right: 14, top: 20, bottom: 26 },
      xAxis: { type: "category", data: wc.map((x) => `L${x.lag}`), axisLabel: { color: "#94a3b8", fontSize: 9 } },
      yAxis: { type: "value", axisLabel: { color: "#94a3b8", fontSize: 9 }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [{ name: "Weight w_k", type: "bar", itemStyle: { color: "#a855f7" }, data: wc.map((x) => x.w) }],
    }, true);
  }
  if ($("fq-ffd-series-title")) $("fq-ffd-series-title").textContent = `${res.asset} Transformed FFD(d=${fmtNum(res.selected_d, 2)}) vs Log Price`;
  const chS = getOrCreateChart("chart-fq-ffd-series");
  const s = res.series || {};
  if (chS && (s.dates || []).length) {
    chS.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 10.5 } },
      legend: { data: ["FFD Z-Score", "Log Price"], textStyle: { color: "#cbd5e1", fontSize: 9.5 }, top: 0 },
      grid: { left: 42, right: 42, top: 28, bottom: 26 },
      xAxis: { type: "category", data: s.dates, axisLabel: { color: "#94a3b8", fontSize: 9 } },
      yAxis: [
        { type: "value", scale: true, axisLabel: { color: "#10b981", fontSize: 9 }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
        { type: "value", scale: true, axisLabel: { color: "#38bdf8", fontSize: 9 }, splitLine: { show: false } },
      ],
      series: [
        { name: "FFD Z-Score", type: "line", showSymbol: false, lineStyle: { color: "#10b981", width: 2 }, data: s.zscore },
        { name: "Log Price", type: "line", yAxisIndex: 1, showSymbol: false, lineStyle: { color: "rgba(56,189,248,0.55)", width: 1.5 }, data: s.log_price },
      ],
    }, true);
  }
}

// --- Sub-Tab 6: Free Sources & Methodology ---
function renderFqSources(rep) {
  const lmf = rep.live_macro_feeds || {};
  const lats = lmf.latencies_ms || {};
  if ($("fq-feeds-updated-chip")) $("fq-feeds-updated-chip").textContent = `${lmf.live_count ?? 0}/${lmf.total_groups ?? 5} LIVE • ${_fqShortAsOf(lmf.updated_at)}`;

  const groups = [
    ["cboe_vol_suite", "CBOE Global Indices Vol Suite"],
    ["treasury_curves", "US Treasury Par/TIPS/BEI"],
    ["ofr_stress_repo", "OFR FSI & Repo Spreads"],
    ["crypto_basis_fx", "Crypto Basis / DEX / Kimchi / FX"],
    ["nyfed_dealers", "NY Fed Primary Dealers (FR 2004)"],
  ];
  if ($("fq-feed-scorecard")) {
    $("fq-feed-scorecard").innerHTML = groups.map(([k, title]) => {
      const g = lmf[k] || {};
      const ms = lats[k];
      return `
        <div class="fq-feed-card">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;margin-bottom:4px;">
            <strong>${_escHtml(title)}</strong>
            ${_fqStatusBadgeHtml(g)}
          </div>
          <div style="font-size:10px;color:var(--text-muted);">${_escHtml(g.source || "-")}</div>
          <div style="display:flex;justify-content:space-between;font-family:var(--font-mono);font-size:10px;color:#cbd5e1;margin-top:6px;">
            <span>as of ${_escHtml(g.as_of_date || _fqShortAsOf(g.updated_at))}</span>
            <span class="text-cyan">${ms != null ? `${ms} ms` : "-"}</span>
          </div>
        </div>
      `;
    }).join("");
  }
  if ($("fq-citations-grid")) {
    $("fq-citations-grid").innerHTML = (rep.source_citations || []).map((c) => {
      const isEx = String(c.status || "").toUpperCase().includes("EXCLUDED");
      return `
        <div class="fq-cite-card" style="${isEx ? "border-color:rgba(244,63,94,0.38);" : ""}">
          <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:6px;">
            <strong style="font-size:12px;">${_escHtml(c.method)}</strong>
            <span class="${isEx ? "fq-badge-fail" : "fq-badge-pass"}">${isEx ? "EXCLUDED" : "PASSED"}</span>
          </div>
          <div style="font-size:10.5px;color:var(--text-muted);">${_escHtml(c.authors)}</div>
          <div style="font-size:11px;color:#e2e8f0;line-height:1.38;">${_escHtml(c.title)}</div>
          <div style="font-size:10px;color:#cbd5e1;margin-top:2px;">${_escHtml(c.status)}</div>
          <a href="${_escHtml(_fqSafeUrl(c.url))}" target="_blank" rel="noopener">↗ Read Primary Paper</a>
        </div>
      `;
    }).join("");
  }
  if ($("fq-excluded-box")) {
    const ex = rep.excluded_methods || [];
    $("fq-excluded-box").innerHTML = ex.length
      ? `<strong>Excluded from AlphaVault Production (Failed Empirical Screening):</strong><ul style="margin:6px 0 0 18px;padding:0;">${ex.map((x) => `<li>${_escHtml(x)}</li>`).join("")}</ul>`
      : `ไม่มีวิธีการที่ถูกตัดออก`;
  }
}

// --- Interactive Frontier Calc Calls (POST /api/cockpit/frontier-calc) ---
async function runFqCalc(calcType, payload, btnId, idleTxt, onSuccess) {
  const btn = $(btnId);
  if (btn) { btn.disabled = true; btn.textContent = "⏳ คำนวณ..."; }
  try {
    const res = await apiFetch("/api/cockpit/frontier-calc", {
      method: "POST",
      body: JSON.stringify({ calc_type: calcType, ...payload }),
    });
    if (res?.error) throw new Error(res.error);
    onSuccess(res);
  } catch (err) {
    showToast(`คำนวณ ${calcType.toUpperCase()} ไม่สำเร็จ: ${err?.message || "API error"}`, 4200);
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = idleTxt; }
  }
}

// --- System 16 Event Listeners ---
$("fq-subtabs")?.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-fqtab]");
  if (!btn) return;
  STATE.fqSubTab = btn.dataset.fqtab;
  _syncFqSubTabs();
});

$("btn-fq-refresh")?.addEventListener("click", async () => {
  const btn = $("btn-fq-refresh");
  if (btn) { btn.disabled = true; btn.classList.add("is-loading"); btn.setAttribute("aria-busy", "true"); btn.textContent = "กำลังดึง 5 Live Feeds..."; }
  const res = await loadCockpitFrontierQuant(true);
  if (btn) { btn.disabled = false; btn.classList.remove("is-loading"); btn.removeAttribute("aria-busy"); btn.textContent = "🔄 รีเฟรช 5 Live Feeds"; }
  if (!res) return;
  const lmf = res.live_macro_feeds || {};
  const lc = Number(lmf.live_count ?? 0);
  const tg = Number(lmf.total_groups ?? 5);
  const offline = ["cboe_vol_suite", "treasury_curves", "ofr_stress_repo", "crypto_basis_fx", "nyfed_dealers"]
    .filter((k) => String(lmf[k]?.status || "").toUpperCase() === "OFFLINE" || lmf[k]?.from_cache);
  if (lc === 0) showToast(`⚠ Frontier Feeds ออฟไลน์ทั้งหมด (0/${tg}) — ใช้ข้อมูลแคชล่าสุด`, 4400);
  else if (lc < tg || offline.length) showToast(`⚠ อัปเดต Frontier Quant บางส่วน (${lc}/${tg} LIVE) • Fallback: ${offline.join(", ")}`, 4200);
  else showToast(`อัปเดต Frontier Quant & 5 Free Live Feeds สำเร็จ (${lc}/${tg} LIVE)`);
});

$("fq-aci-eq-asset")?.addEventListener("change", (e) => {
  STATE.fqAciEqAsset = e.target.value;
  renderFqAciEq(STATE.cockpitFrontierQuant);
});
$("btn-fq-aci-daily")?.addEventListener("click", () => {
  STATE.fqAciEqMode = "daily";
  renderFqAciEq(STATE.cockpitFrontierQuant);
});
$("btn-fq-aci-weekly")?.addEventListener("click", () => {
  STATE.fqAciEqMode = "weekly";
  renderFqAciEq(STATE.cockpitFrontierQuant);
});

$("fq-psy-asset-btns")?.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-psytl]");
  if (!btn) return;
  STATE.fqPsyAsset = btn.dataset.psytl;
  renderFqPsyTimeline(STATE.cockpitFrontierQuant);
});

$("fq-calc-ac-inst")?.addEventListener("change", (e) => {
  _fqSyncAcPresetFields(e.target.value, true);
});
$("fq-calc-ac-kappa")?.addEventListener("input", (e) => {
  if ($("fq-calc-ac-kappa-val")) $("fq-calc-ac-kappa-val").textContent = Number(e.target.value).toFixed(2);
});
$("fq-calc-ffd-d")?.addEventListener("input", (e) => {
  if ($("fq-calc-ffd-d-val")) $("fq-calc-ffd-d-val").textContent = Number(e.target.value).toFixed(2);
});

$("btn-fq-calc-aci-run")?.addEventListener("click", () => {
  runFqCalc("aci", {
    asset: $("fq-calc-aci-asset")?.value || "SPY",
    coverage_pct: Number($("fq-calc-aci-cov")?.value || 95),
    gamma: Number($("fq-calc-aci-gamma")?.value || 0.01),
    window: Number($("fq-calc-aci-window")?.value || 250),
  }, "btn-fq-calc-aci-run", "▶ คำนวณ ACI สด", (res) => {
    STATE.fqLastAciCalc = res;
    renderFqAciCalc(res);
  });
});

$("btn-fq-calc-psy-run")?.addEventListener("click", () => {
  runFqCalc("bsadf", {
    asset: $("fq-calc-psy-asset")?.value || "SPY",
    min_w: Number($("fq-calc-psy-minw")?.value || 26),
    max_w: Number($("fq-calc-psy-maxw")?.value || 78),
    step: Number($("fq-calc-psy-step")?.value || 4),
    cv: Number($("fq-calc-psy-cv")?.value || 0.584),
  }, "btn-fq-calc-psy-run", "▶ คำนวณ BSADF สด", (res) => {
    STATE.fqLastPsyCalc = res;
    renderFqPsyCalc(res);
  });
});

$("btn-fq-calc-ac-run")?.addEventListener("click", () => {
  runFqCalc("almgren_chriss", {
    instrument: $("fq-calc-ac-inst")?.value || "US500",
    order_usd: Number($("fq-calc-ac-order")?.value || 100000000),
    adv_usd: Number($("fq-calc-ac-adv")?.value || 32000000000),
    horizon_days: Number($("fq-calc-ac-days")?.value || 1),
    n_slices: Number($("fq-calc-ac-slices")?.value || 10),
    kappa_t: Number($("fq-calc-ac-kappa")?.value || 2.5),
  }, "btn-fq-calc-ac-run", "▶ คำนวณ AC สด", (res) => {
    STATE.fqLastAcCalc = res;
    renderFqAcCalc(res);
  });
});

$("btn-fq-calc-ffd-dstar")?.addEventListener("click", () => {
  const asset = $("fq-calc-ffd-asset")?.value || "SPY";
  const row = (STATE.cockpitFrontierQuant?.ffd_memory?.assets_table || []).find((r) => r.asset === asset);
  const dStar = row?.d_star ?? 0.25;
  if ($("fq-calc-ffd-d")) $("fq-calc-ffd-d").value = dStar;
  if ($("fq-calc-ffd-d-val")) $("fq-calc-ffd-d-val").textContent = Number(dStar).toFixed(2);
  $("btn-fq-calc-ffd-run")?.click();
});

$("btn-fq-calc-ffd-run")?.addEventListener("click", () => {
  runFqCalc("ffd", {
    asset: $("fq-calc-ffd-asset")?.value || "SPY",
    d: Number($("fq-calc-ffd-d")?.value ?? 0.25),
    thresh: Number($("fq-calc-ffd-thresh")?.value || 0.0001),
  }, "btn-fq-calc-ffd-run", "▶ คำนวณ FFD สด", (res) => {
    STATE.fqLastFfdCalc = res;
    renderFqFfdCalc(res);
  });
});

// ===========================================================================
// Quantpedia-Style Screener Controls & Empirical Anomaly Lab
// ===========================================================================
async function loadQuantpediaScreener() {
  try {
    const rep = await apiFetch("/api/quantpedia/screener");
    STATE.qpScreener = rep;
    const mkSel = $("qp-market-filter");
    if (mkSel && (rep.available_markets || []).length) {
      const prev = mkSel.value || "all";
      mkSel.innerHTML = `<option value="all">ตลาด: ทั้งหมด (All Markets)</option>` +
        rep.available_markets.map((m) => `<option value="${_escHtml(m)}">${_escHtml(m)}</option>`).join("");
      mkSel.value = prev;
    }
    const kwSel = $("qp-keyword-filter");
    if (kwSel && (rep.available_keywords || []).length) {
      const prev = kwSel.value || "all";
      kwSel.innerHTML = `<option value="all">Anomaly / Tag: ทั้งหมด</option>` +
        rep.available_keywords.map((k) => `<option value="${_escHtml(k)}">${_escHtml(k)}</option>`).join("");
      kwSel.value = prev;
    }
    if (STATE.overview) renderLabTable(STATE.overview.strategies);
    renderQuantpediaAuditPanel(rep);
  } catch (_) {}
}

function renderQuantpediaAuditPanel(rep) {
  if (!rep) return;

  // Block A: 10-Strategy Gauntlet
  const gBody = $("qp-gauntlet-body");
  if (gBody) {
    const stBadge = (st) => {
      if (st === "PROMOTED") return `<span class="ext-status-promoted">✓ PROMOTED</span>`;
      if (st === "BORDERLINE") return `<span class="ext-status-watch">⚠ BORDERLINE</span>`;
      return `<span class="ext-status-rejected">✕ REJECTED</span>`;
    };
    gBody.innerHTML = (rep.qp_benchmark_gauntlet || []).map((r) => `
      <tr>
        <td><a href="${_escHtml(r.url)}" target="_blank" rel="noopener" style="color:#7dd3fc;font-weight:700;text-decoration:none;">${_escHtml(r.qp_id)}</a></td>
        <td>
          <strong>${_escHtml(r.title)}</strong>
          ${r.strategy_id ? ` <button type="button" class="btn btn-outline btn-xs" style="margin-left:4px;padding:1px 6px;font-size:9.5px;" onclick="openStrategyModal('${_escHtml(r.strategy_id)}')">เปิด Modal</button>` : ""}
        </td>
        <td class="num">${fmtNum(r.paper_cagr_pct, 2, "%")} / ${r.paper_sharpe !== null && r.paper_sharpe !== undefined ? fmtNum(r.paper_sharpe, 2) : "-"}</td>
        <td class="num ${r.passed ? "text-emerald" : ""}"><strong>${fmtNum(r.cagr_pct, 2, "%")}</strong> / ${fmtNum(r.oos_cagr_pct, 2, "%")}</td>
        <td class="num ${r.sharpe >= 0.7 ? "text-cyan" : "text-rose"}"><strong>${fmtNum(r.sharpe, 2)}</strong> / ${fmtNum(r.oos_sharpe, 2)}</td>
        <td class="num">${fmtNum(r.mdd_pct, 1, "%")} / <span class="${Number(r.ret_2022_pct) >= -5 ? "text-emerald" : "text-rose"}">${fmtSigned(r.ret_2022_pct, 1, "%")}</span></td>
        <td class="num">${fmtNum(r.turnover_pct, 0, "%")}</td>
        <td>${stBadge(r.status)}</td>
        <td style="font-size:10.5px;color:var(--text-muted);">${_escHtml(r.verdict_th || "")}</td>
      </tr>
    `).join("");
  }

  // Block B Left: #0701 Crypto Rebalancing Premium Simulator
  const sh = rep.shannon_crypto_audit || {};
  if (sh.available && $("qp-shannon-meta")) {
    $("qp-shannon-meta").textContent = `Binance ${(sh.coins || []).join(" / ")} (${sh.start_date} → ${sh.end_date}) • ทดลองรอบรีบาลานซ์สดบน Cloud Pure-Python`;
  }
  if (sh.default_sim) renderShannonSimResult(sh.default_sim);

  // Block B Right: #0661 Overnight vs Intraday Radar
  const ov = rep.overnight_intraday_audit || {};
  if (ov.source_note_th && $("qp-overnight-note")) $("qp-overnight-note").textContent = ov.source_note_th;
  if ($("qp-overnight-body")) {
    const domBadge = (d) => {
      if (d === "OVERNIGHT") return `<span class="ext-status-promoted">🌙 OVERNIGHT</span>`;
      if (d === "INTRADAY") return `<span class="ext-status-watch">☀️ INTRADAY</span>`;
      return `<span class="badge badge-branch">NEUTRAL</span>`;
    };
    $("qp-overnight-body").innerHTML = (ov.rows || []).map((r) => `
      <tr>
        <td><strong>${_escHtml(r.symbol)}</strong><div style="font-size:9.5px;color:var(--text-muted);">${_escHtml(r.label_th)}</div></td>
        <td class="num"><span class="${r.overnight_cagr_pct > 0 ? "text-emerald" : "text-rose"}"><strong>${fmtSigned(r.overnight_cagr_pct, 2, "%")}</strong></span> / ${fmtSigned(r.overnight_sharpe, 2)}</td>
        <td class="num"><span class="${r.intraday_cagr_pct > 0 ? "text-emerald" : "text-rose"}"><strong>${fmtSigned(r.intraday_cagr_pct, 2, "%")}</strong></span> / ${fmtSigned(r.intraday_sharpe, 2)}</td>
        <td>${domBadge(r.dominant_session)}</td>
      </tr>
    `).join("");
  }
  const xc = ov.xau_chart || {};
  const chXau = getOrCreateChart("chart-qp-xau-ov");
  if (chXau && (xc.dates || []).length) {
    chXau.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11 } },
      legend: { data: ["XAUUSD Overnight", "XAUUSD Intraday"], textStyle: { color: "#cbd5e1", fontSize: 10 }, top: 0 },
      grid: { left: 46, right: 14, top: 28, bottom: 24 },
      xAxis: { type: "category", data: xc.dates, axisLabel: { color: "#94a3b8", fontSize: 9.5 } },
      yAxis: { type: "value", axisLabel: { color: "#94a3b8", fontSize: 9.5 }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [
        { name: "XAUUSD Overnight", type: "line", showSymbol: false, lineStyle: { color: "#eab308", width: 2.2 }, data: xc.overnight_eq },
        { name: "XAUUSD Intraday", type: "line", showSymbol: false, lineStyle: { color: "#94a3b8", width: 1.5, type: "dashed" }, data: xc.intraday_eq },
      ],
    }, true);
    requestAnimationFrame(() => chXau.resize());
  }
}

function renderShannonSimResult(res) {
  if (!res) return;
  if ($("qp-shannon-kpis")) {
    const premCls = Number(res.premium_pct) >= 0 ? "text-emerald" : "text-rose";
    $("qp-shannon-kpis").innerHTML = `
      <div class="kpi-card" style="padding:7px 9px;"><div class="kpi-label">Rebal CAGR</div><div class="kpi-value text-cyan" style="font-size:15px;">${fmtSigned(res.rebal_cagr_pct, 2, "%")}</div><div class="kpi-sub">SR ${fmtNum(res.rebal_sharpe, 2)} • MDD ${fmtNum(res.rebal_mdd_pct, 1, "%")}</div></div>
      <div class="kpi-card" style="padding:7px 9px;"><div class="kpi-label">Buy &amp; Hold CAGR</div><div class="kpi-value" style="font-size:15px;color:#cbd5e1;">${fmtSigned(res.bh_cagr_pct, 2, "%")}</div><div class="kpi-sub">SR ${fmtNum(res.bh_sharpe, 2)} • MDD ${fmtNum(res.bh_mdd_pct, 1, "%")}</div></div>
      <div class="kpi-card" style="padding:7px 9px;"><div class="kpi-label">Rebal Premium</div><div class="kpi-value ${premCls}" style="font-size:15px;">${fmtSigned(res.premium_pct, 2, "%")}</div><div class="kpi-sub">TO ${fmtNum(res.ann_turnover_pct, 0, "%")}/ปี</div></div>
    `;
  }
  if ($("qp-shannon-note")) $("qp-shannon-note").textContent = res.summary_th || "";
  const cv = res.chart || {};
  const ch = getOrCreateChart("chart-qp-shannon");
  if (ch && (cv.dates || []).length) {
    ch.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11 } },
      legend: { data: ["Periodic Rebalance (Shannon)", "Buy & Hold (No Rebal)"], textStyle: { color: "#cbd5e1", fontSize: 10 }, top: 0 },
      grid: { left: 46, right: 14, top: 28, bottom: 24 },
      xAxis: { type: "category", data: cv.dates, axisLabel: { color: "#94a3b8", fontSize: 9.5 } },
      yAxis: { type: "value", axisLabel: { color: "#94a3b8", fontSize: 9.5 }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [
        { name: "Periodic Rebalance (Shannon)", type: "line", showSymbol: false, lineStyle: { color: "#10b981", width: 2.3 }, data: cv.rebal_eq },
        { name: "Buy & Hold (No Rebal)", type: "line", showSymbol: false, lineStyle: { color: "#94a3b8", width: 1.5, type: "dashed" }, data: cv.bh_eq },
      ],
    }, true);
    requestAnimationFrame(() => ch.resize());
  }
}

async function runShannonSimLive() {
  try {
    const res = await apiFetch("/api/quantpedia/shannon-sim", {
      method: "POST",
      body: JSON.stringify({
        rebal_weeks: Number($("qp-shannon-freq")?.value || 1),
        cash_pct: Number($("qp-shannon-cash")?.value || 0),
        fee_bps: Number($("qp-shannon-fee")?.value || 10),
      }),
    });
    renderShannonSimResult(res);
  } catch (err) {
    showToast(`จำลอง Shannon Rebalancing ไม่สำเร็จ: ${err.message}`);
  }
}

$("btn-qp-shannon-sim")?.addEventListener("click", runShannonSimLive);
["qp-shannon-freq", "qp-shannon-cash", "qp-shannon-fee"].forEach((id) => {
  $(id)?.addEventListener("change", runShannonSimLive);
});

["qp-search-input", "qp-min-sharpe", "qp-min-oos", "qp-max-dd", "qp-min-rob"].forEach((id) => {
  $(id)?.addEventListener("input", () => STATE.overview && renderLabTable(STATE.overview.strategies));
});
["qp-market-filter", "qp-rebal-filter", "qp-dir-filter", "qp-keyword-filter"].forEach((id) => {
  $(id)?.addEventListener("change", () => STATE.overview && renderLabTable(STATE.overview.strategies));
});

document.querySelectorAll(".qp-toggle-chip").forEach((btn) => {
  btn.addEventListener("click", () => {
    const k = btn.dataset.qpToggle;
    if (!k) return;
    STATE.qpToggles[k] = !STATE.qpToggles[k];
    btn.classList.toggle("btn-primary", STATE.qpToggles[k]);
    btn.classList.toggle("btn-outline", !STATE.qpToggles[k]);
    if (STATE.overview) renderLabTable(STATE.overview.strategies);
  });
});

document.querySelectorAll(".qp-view-tab").forEach((btn) => {
  btn.addEventListener("click", () => {
    STATE.qpViewMode = btn.dataset.qpView || "overview";
    document.querySelectorAll(".qp-view-tab").forEach((b) => {
      const act = b === btn;
      b.classList.toggle("active", act);
      b.classList.toggle("btn-primary", act);
      b.classList.toggle("btn-outline", !act);
    });
    if (STATE.overview) renderLabTable(STATE.overview.strategies);
  });
});

$("btn-qp-reset")?.addEventListener("click", () => {
  ["qp-search-input", "qp-min-sharpe", "qp-min-oos", "qp-max-dd", "qp-min-rob"].forEach((id) => {
    if ($(id)) $(id).value = "";
  });
  ["lab-branch-filter", "lab-tier-filter", "lab-status-filter", "qp-market-filter", "qp-rebal-filter", "qp-dir-filter", "qp-keyword-filter"].forEach((id) => {
    if ($(id)) $(id).value = "all";
  });
  STATE.qpToggles = { passOnly: false, crisis2022: false, eliteRob: false, highOos: false };
  document.querySelectorAll(".qp-toggle-chip").forEach((b) => {
    b.classList.remove("btn-primary");
    b.classList.add("btn-outline");
  });
  STATE.qpSort = { key: "sharpe", dir: "desc" };
  if (STATE.overview) renderLabTable(STATE.overview.strategies);
});

$("btn-qp-send-hrp")?.addEventListener("click", () => {
  if (!STATE.overview) return;
  const matched = _getFilteredLabStrategies(STATE.overview.strategies).filter((s) => !s.is_custom && s.passed);
  if (matched.length < 2) {
    showToast("ต้องมีกลยุทธ์ PASS อย่างน้อย 2 ตัวในผลกรองเพื่อส่งเข้า HRP Factory");
    return;
  }
  setFactorySelection(matched.map((s) => s.id));
  document.querySelector('.nav-tab[data-view="factory"]')?.click();
  setTimeout(() => $("hrp-builder-panel")?.scrollIntoView({ behavior: "smooth", block: "start" }), 120);
  showToast(`ส่ง ${matched.length} กลยุทธ์ที่ผ่านเกณฑ์เข้า HRP Factory แล้ว`);
});

// ===========================================================================
// Quant Academy & Visual Infographics Hub + Modal 24-Metric Tear-Sheet
// ===========================================================================
async function loadQuantAcademy() {
  try {
    const rep = await apiFetch("/api/quant-academy");
    STATE.quantAcademy = rep;
    const xSel = $("ac-xray-strategy");
    if (xSel && rep.strategy_xray) {
      const ids = Object.keys(rep.strategy_xray).sort((a, b) => {
        const pa = rep.strategy_xray[a], pb = rep.strategy_xray[b];
        return (pb.passed - pa.passed) || ((pb.rob_score || 0) - (pa.rob_score || 0));
      });
      xSel.innerHTML = ids.map((sid) => {
        const d = rep.strategy_xray[sid];
        return `<option value="${_escHtml(sid)}">${d.passed ? "✓" : "✕"} ${_escHtml(d.name_en.split("(")[0].trim())} (${d.grade})</option>`;
      }).join("");
      if (!rep.strategy_xray[STATE.acXrayId] && ids.length) STATE.acXrayId = ids[0];
      xSel.value = STATE.acXrayId;
    }
    if (document.querySelector('#view-academy.active')) {
      renderQuantAcademy(rep);
    }
    if (STATE.currentDetail) {
      renderModalQuantpediaTearsheet(STATE.currentDetail.backtest, STATE.currentDetail.meta);
    }
  } catch (_) {}
}

function _acMetricScorePct(sp, val) {
  if (val === null || val === undefined || !Number.isFinite(Number(val))) return null;
  const v = Number(val), lo = Number(sp.poor), hi = Number(sp.elite);
  if (sp.hib) return Math.max(0, Math.min(100, ((v - lo) / Math.max(hi - lo, 1e-6)) * 100));
  return Math.max(0, Math.min(100, ((lo - v) / Math.max(lo - hi, 1e-6)) * 100));
}

function _acScoreColor(pct) {
  if (pct === null) return "#64748b";
  if (pct >= 72) return "#10b981";
  if (pct >= 42) return "#f59e0b";
  return "#f43f5e";
}

function _acCrisisBadgeHtml(rating) {
  if (rating === "Yes") return `<span class="ext-status-promoted">🛡️ Crisis Hedge: YES</span>`;
  if (rating === "Partially") return `<span class="ext-status-watch">⚖️ Crisis Hedge: PARTIAL</span>`;
  return `<span class="ext-status-rejected">⚠️ Crisis Hedge: NO</span>`;
}

function renderQuantAcademy(rep) {
  if (!rep) return;
  renderAcademyMetrics();
  renderAcademyQuilt(rep.asset_quilt);
  renderAcademyDrawdown(rep.drawdown_asymmetry);
  renderAcademyRiskParity(rep.risk_parity_infographic);
  renderAcademyGraphical(rep.graphical_screener);
  renderAcademyPhases(rep.market_phases_infographic);
  renderAcademyEF(rep.efficient_frontier);
  renderAcademyMarkov(rep.markov_matrix);
  renderAcademyGarch(rep.garch_vol_clustering);
  renderAcademyPca(rep.pca_hidden_drivers);
  renderAcademyVrp(rep.vrp_options_lab);
  renderAcademyDca(rep.lump_sum_vs_dca);
}

function _acXrayVals(xr) {
  if (!xr) return {};
  if (Array.isArray(xr.vals)) {
    const keys = STATE.quantAcademy?.xray_keys || [];
    const out = {};
    keys.forEach((k, i) => { out[k] = xr.vals[i]; });
    return out;
  }
  return xr.values || {};
}

function renderAcademyMetrics() {
  const rep = STATE.quantAcademy;
  const grid = $("ac-metrics-grid");
  if (!rep || !grid) return;

  const xr = (rep.strategy_xray || {})[STATE.acXrayId] || null;
  const xrVals = _acXrayVals(xr);
  if ($("ac-xray-summary") && xr) {
    const r22 = xr.ret_2022_pct !== null && xr.ret_2022_pct !== undefined ? fmtSigned(xr.ret_2022_pct, 1, "%") : "-";
    $("ac-xray-summary").innerHTML = `
      <div style="display:flex;flex-wrap:wrap;gap:10px;align-items:center;justify-content:space-between;">
        <div><strong>X-Ray: ${_escHtml(xr.name_en)}</strong> &nbsp;
          <span class="badge ${xr.passed ? "badge-pass" : "badge-fail"}">${xr.passed ? `PASS ${xr.grade}` : `FAIL`}</span>
          ${xr.rob_score !== null ? `<span class="badge badge-grade">Rob ${xr.rob_grade} (${xr.rob_score})</span>` : ""}
          ${_acCrisisBadgeHtml(xr.crisis_hedge_rating)}
          <span style="margin-left:6px;color:var(--text-muted);">ปี 2022: <strong class="${Number(xr.ret_2022_pct ?? -99) >= -5 ? "text-emerald" : "text-rose"}">${r22}</strong></span>
        </div>
        <button type="button" class="btn btn-outline btn-xs" onclick="openStrategyModal('${_escHtml(xr.id)}','perf')">เปิด Tear-Sheet เต็ม →</button>
      </div>`;
  }

  const q = ($("ac-metric-search")?.value || "").trim().toLowerCase();
  const list = (rep.metrics_encyclopedia || []).filter((sp) => {
    if (STATE.acPillar !== "all" && sp.pillar !== STATE.acPillar) return false;
    if (q) {
      const hay = `${sp.name_en} ${sp.name_th} ${sp.key} ${sp.meaning_th} ${sp.formula}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  if (!list.length) {
    grid.innerHTML = `<div class="empty-state" style="grid-column:1/-1;">ไม่พบค่าวัดผลที่ตรงกับคำค้นหา</div>`;
    return;
  }

  grid.innerHTML = list.map((sp) => {
    const val = xr ? xrVals[sp.key] : null;
    const pct = _acMetricScorePct(sp, val);
    const col = _acScoreColor(pct);
    const valStr = val !== null && val !== undefined ? `${fmtNum(val, sp.decimals)}${sp.unit}` : "-";
    const medStr = sp.passed_median !== null && sp.passed_median !== undefined ? `${fmtNum(sp.passed_median, sp.decimals)}${sp.unit}` : "-";
    const topHtml = (sp.top3 || []).map((t) =>
      `<button type="button" class="btn btn-ghost btn-xs" style="padding:1px 5px;font-size:9.5px;border:1px solid rgba(148,163,184,0.22);" onclick="openStrategyModal('${_escHtml(t.id)}','perf')">${_escHtml(t.name)} (${fmtNum(t.value, sp.decimals)}${sp.unit})</button>`
    ).join(" ");

    return `
      <div style="background:rgba(15,23,42,0.58);border:1px solid rgba(148,163,184,0.18);border-radius:11px;padding:11px;display:flex;flex-direction:column;gap:6px;">
        <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:6px;">
          <div>
            <div style="font-size:12.5px;font-weight:700;color:#f1f5f9;">${_escHtml(sp.name_en)}</div>
            <div style="font-size:10.5px;color:#7dd3fc;">${_escHtml(sp.name_th)}</div>
          </div>
          <div style="text-align:right;white-space:nowrap;">
            <div style="font-family:var(--font-mono);font-size:15px;font-weight:700;color:${col};">${valStr}</div>
            <div style="font-size:9px;color:var(--text-dim);">PASS Med: ${medStr}</div>
          </div>
        </div>
        <div style="height:6px;background:rgba(30,41,59,0.9);border-radius:99px;overflow:hidden;position:relative;">
          <div style="height:100%;width:${pct !== null ? pct.toFixed(0) : 0}%;background:${col};border-radius:99px;transition:width 0.25s;"></div>
        </div>
        <div style="font-family:var(--font-mono);font-size:10px;color:#cbd5e1;background:rgba(2,6,23,0.45);padding:3px 6px;border-radius:6px;">${_escHtml(sp.formula)}</div>
        <div style="font-size:10.5px;color:#cbd5e1;line-height:1.4;">${_escHtml(sp.meaning_th)}</div>
        <div style="font-size:9.8px;color:var(--text-muted);">✅ ${_escHtml(sp.good_th)} &nbsp;|&nbsp; ⚠️ ${_escHtml(sp.bad_th)}</div>
        <div style="display:flex;flex-wrap:wrap;gap:4px;margin-top:auto;padding-top:4px;border-top:1px solid rgba(148,163,184,0.1);">
          <span style="font-size:9.5px;color:var(--text-dim);align-self:center;">Top-3:</span>${topHtml}
        </div>
      </div>`;
  }).join("");
}

function renderAcademyQuilt(quilt) {
  if (!quilt || !$("ac-quilt-table")) return;
  const cols = quilt.columns || [];
  const maxRows = Math.max(0, ...cols.map((c) => (c.ranked || []).length));
  const headHtml = `<thead><tr>${cols.map((c) => `<th style="text-align:center;min-width:68px;padding:4px;">${c.year}</th>`).join("")}</tr></thead>`;
  const bodyRows = [];
  for (let r = 0; r < maxRows; r++) {
    const tds = cols.map((c) => {
      const it = (c.ranked || [])[r];
      if (!it) return `<td style="background:rgba(15,23,42,0.35);"></td>`;
      return `<td style="background:${it.color}22;border:1px solid ${it.color}66;border-radius:6px;text-align:center;padding:4px 3px;">
        <div style="font-weight:700;color:${it.color};font-size:10px;">${_escHtml(it.ticker)}</div>
        <div style="font-family:var(--font-mono);font-size:9.5px;color:${it.ret_pct >= 0 ? "#e2e8f0" : "#fda4af"};">${fmtSigned(it.ret_pct, 1, "%")}</div>
      </td>`;
    }).join("");
    bodyRows.push(`<tr>${tds}</tr>`);
  }
  $("ac-quilt-table").innerHTML = `${headHtml}<tbody>${bodyRows.join("")}</tbody>`;

  if ($("ac-quilt-summary")) {
    $("ac-quilt-summary").innerHTML = `
      <thead><tr><th>สินทรัพย์</th><th class="num">CAGR%</th><th class="num">Vol%</th><th class="num">ปีบวก / ทั้งหมด</th><th class="num">อันดับ #1 (ครั้ง)</th><th class="num">อันดับสุดท้าย (ครั้ง)</th></tr></thead>
      <tbody>
        ${(quilt.asset_summary || []).map((a) => `
          <tr>
            <td><span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:${a.color};margin-right:6px;"></span><strong>${_escHtml(a.ticker)}</strong> <span style="color:var(--text-muted);font-size:10px;">${_escHtml(a.label)}</span></td>
            <td class="num ${a.cagr_pct >= 0 ? "text-emerald" : "text-rose"}"><strong>${fmtSigned(a.cagr_pct, 2, "%")}</strong></td>
            <td class="num">${fmtNum(a.ann_vol_pct, 1, "%")}</td>
            <td class="num">${a.win_years} / ${a.total_years}</td>
            <td class="num text-amber">${a.top1_count}</td>
            <td class="num text-rose">${a.bottom1_count}</td>
          </tr>`).join("")}
      </tbody>`;
  }
}

function renderAcademyDrawdown(ddObj) {
  if (!ddObj) return;
  if (ddObj.default_calc) renderDrawdownCalcOut(ddObj.default_calc);
  const ch = getOrCreateChart("chart-ac-dd");
  if (!ch || !(ddObj.curve || []).length) return;
  const linePts = ddObj.curve.map((c) => [Math.abs(c.dd_pct), c.gain_needed_pct]);
  const scatterPts = (ddObj.markers || []).map((m) => ({
    name: m.label,
    value: [Math.abs(m.dd_pct), m.gain_needed_pct],
    itemStyle: { color: m.color },
    label: { show: true, position: "top", formatter: `${m.label} (${m.dd_pct}%)`, color: m.color, fontSize: 9.5 },
  }));
  ch.setOption({
    backgroundColor: "transparent",
    tooltip: {
      trigger: "item", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11 },
      formatter: (p) => `${p.seriesName === "สินทรัพย์/กลยุทธ์จริง" ? `<strong>${p.data.name}</strong><br/>` : ""}Drawdown: <b>-${p.value[0]}%</b><br/>กำไรที่ต้องทำคืน: <b>+${p.value[1]}%</b>`,
    },
    grid: { left: 48, right: 20, top: 24, bottom: 38 },
    xAxis: { type: "value", name: "Max Drawdown (%)", nameLocation: "middle", nameGap: 24, min: 0, max: 85, axisLabel: { color: "#94a3b8", formatter: (v) => `-${v}%` }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
    yAxis: { type: "value", name: "Gain Needed (%)", min: 0, max: 420, axisLabel: { color: "#94a3b8", formatter: (v) => `+${v}%` }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
    series: [
      { name: "Recovery Math", type: "line", smooth: true, showSymbol: false, lineStyle: { color: "#f43f5e", width: 2.3 }, data: linePts },
      { name: "สินทรัพย์/กลยุทธ์จริง", type: "scatter", symbolSize: 11, data: scatterPts },
    ],
  }, true);
  requestAnimationFrame(() => ch.resize());
}

function renderDrawdownCalcOut(res) {
  if (!res || !$("ac-dd-kpis")) return;
  $("ac-dd-kpis").innerHTML = `
    <div class="kpi-card" style="padding:7px 9px;"><div class="kpi-label">กำไรที่ต้องทำคืน</div><div class="kpi-value text-rose" style="font-size:16px;">+${fmtNum(res.gain_needed_pct, 1, "%")}</div><div class="kpi-sub">${_escHtml(res.severity_th)}</div></div>
    <div class="kpi-card" style="padding:7px 9px;"><div class="kpi-label">เวลาฟื้นตัว (ไม่ DCA / มี DCA)</div><div class="kpi-value text-cyan" style="font-size:15px;">${fmtNum(res.years_no_dca, 2)} ปี / ${fmtNum(res.years_with_dca, 2)} ปี</div><div class="kpi-sub">ประหยัด ${res.months_saved} เดือน</div></div>
  `;
  if ($("ac-dd-note")) $("ac-dd-note").textContent = res.summary_th || "";
}

function renderAcademyRiskParity(rp) {
  if (!rp || !rp.available) return;
  if ($("ac-rp-table")) {
    $("ac-rp-table").innerHTML = `
      <thead><tr><th>พอร์ตเปรียบเทียบ (2012–2026)</th><th class="num">CAR p.a.</th><th class="num">Vol p.a.</th><th class="num">Sharpe</th><th class="num">Max DD</th><th class="num">95% DD</th><th class="num">CAR/95%DD</th><th class="num">Div Ratio</th><th class="num">สัดส่วนความเสี่ยงหุ้น</th></tr></thead>
      <tbody>
        ${(rp.portfolios || []).map((p) => `
          <tr>
            <td><strong>${_escHtml(p.name_th)}</strong></td>
            <td class="num text-emerald"><strong>${fmtNum(p.cagr_pct, 2, "%")}</strong></td>
            <td class="num">${fmtNum(p.vol_pct, 2, "%")}</td>
            <td class="num text-cyan"><strong>${fmtNum(p.sharpe, 2)}</strong></td>
            <td class="num text-rose">${fmtNum(p.max_dd_pct, 2, "%")}</td>
            <td class="num">${fmtNum(p.dd_95_pct, 2, "%")}</td>
            <td class="num">${fmtNum(p.car_to_dd95, 2)}</td>
            <td class="num text-amber"><strong>${fmtNum(p.diversification_ratio, 2)}x</strong></td>
            <td class="num ${p.equity_risk_share_pct >= 80 ? "text-rose" : "text-emerald"}"><strong>${fmtNum(p.equity_risk_share_pct, 1, "%")}</strong></td>
          </tr>`).join("")}
      </tbody>`;
  }
  if (rp.default_custom) renderAcademyRiskParityCustom(rp.default_custom);
}

function renderAcademyRiskParityCustom(res) {
  if (!res) return;
  if ($("ac-rp-live-out")) {
    $("ac-rp-live-out").innerHTML = `
      <div style="margin-bottom:6px;">${_escHtml(res.warning_th)}</div>
      <div style="display:flex;flex-wrap:wrap;gap:8px;font-size:10.5px;color:#cbd5e1;">
        <span>Port Vol: <strong>${fmtNum(res.port_vol_pct, 2, "%")}</strong></span>
        <span>Est. Return: <strong>${fmtNum(res.port_ret_pct, 2, "%")}</strong></span>
        <span>Est. Sharpe: <strong>${fmtNum(res.est_sharpe, 2)}</strong></span>
        <span>DR: <strong class="text-amber">${fmtNum(res.diversification_ratio, 2)}x</strong></span>
      </div>`;
  }
  const ch = getOrCreateChart("chart-ac-rp");
  if (!ch || !(res.assets || []).length) return;
  ch.setOption({
    backgroundColor: "transparent",
    tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11 } },
    legend: { data: ["Capital Weight (%)", "Risk Contribution (%)"], textStyle: { color: "#cbd5e1", fontSize: 10 }, top: 0 },
    grid: { left: 42, right: 14, top: 30, bottom: 26 },
    xAxis: { type: "category", data: res.assets, axisLabel: { color: "#e2e8f0", fontSize: 11 } },
    yAxis: { type: "value", axisLabel: { color: "#94a3b8", formatter: (v) => `${v}%` }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
    series: [
      { name: "Capital Weight (%)", type: "bar", itemStyle: { color: "#38bdf8", borderRadius: [4, 4, 0, 0] }, data: res.weights_pct },
      { name: "Risk Contribution (%)", type: "bar", itemStyle: { color: "#f43f5e", borderRadius: [4, 4, 0, 0] }, data: res.risk_contrib_pct },
    ],
  }, true);
  requestAnimationFrame(() => ch.resize());
}

function renderAcademyGraphical(gs) {
  if (!gs) return;
  const brs = gs.branches || [];
  const chStrip = getOrCreateChart("chart-ac-branch-strip");
  if (chStrip && brs.length) {
    const passPts = [], failPts = [];
    (gs.points || []).forEach((p) => {
      const jitter = ((p.id.charCodeAt(0) + p.id.charCodeAt(p.id.length - 1)) % 7 - 3) * 0.06;
      const item = { name: p.name, sid: p.id, value: [p.sharpe, p.branch_idx + jitter, p.cagr, p.mdd] };
      if (p.passed) passPts.push(item); else failPts.push(item);
    });
    chStrip.setOption({
      backgroundColor: "transparent",
      tooltip: {
        trigger: "item", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11 },
        formatter: (p) => `<strong>${p.data.name}</strong><br/>Sharpe: <b>${p.value[0]}</b> | CAGR: <b>${p.value[2]}%</b><br/>MaxDD: <b>${p.value[3]}%</b> (คลิกเปิด Modal)`,
      },
      legend: { data: ["PASS 5/5", "FAIL"], textStyle: { color: "#cbd5e1", fontSize: 10 }, top: 0 },
      grid: { left: 82, right: 16, top: 28, bottom: 26 },
      xAxis: { type: "value", name: "Sharpe", axisLabel: { color: "#94a3b8", fontSize: 10 }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      yAxis: { type: "value", min: -0.5, max: brs.length - 0.5, interval: 1, axisLabel: { color: "#e2e8f0", fontSize: 10, formatter: (v) => brs[Math.round(v)]?.short || "" }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [
        { name: "PASS 5/5", type: "scatter", symbolSize: 9, itemStyle: { color: "#10b981" }, data: passPts },
        { name: "FAIL", type: "scatter", symbolSize: 7, itemStyle: { color: "#f43f5e", opacity: 0.72 }, data: failPts },
      ],
    }, true);
    chStrip.off("click");
    chStrip.on("click", (params) => { if (params.data?.sid) openStrategyModal(params.data.sid, "perf"); });
    requestAnimationFrame(() => chStrip.resize());
  }

  const chBar = getOrCreateChart("chart-ac-branch-bar");
  if (chBar && brs.length) {
    chBar.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11 } },
      legend: { data: ["Pass Rate (%)", "Avg CAGR (%)"], textStyle: { color: "#cbd5e1", fontSize: 10 }, top: 0 },
      grid: { left: 42, right: 14, top: 28, bottom: 42 },
      xAxis: { type: "category", data: brs.map((b) => b.short), axisLabel: { color: "#cbd5e1", fontSize: 9.5, rotate: 20 } },
      yAxis: { type: "value", axisLabel: { color: "#94a3b8", fontSize: 10, formatter: (v) => `${v}%` }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [
        { name: "Pass Rate (%)", type: "bar", itemStyle: { color: "#38bdf8", borderRadius: [4, 4, 0, 0] }, data: brs.map((b) => b.pass_rate_pct) },
        { name: "Avg CAGR (%)", type: "bar", itemStyle: { color: "#10b981", borderRadius: [4, 4, 0, 0] }, data: brs.map((b) => b.avg_cagr) },
      ],
    }, true);
    requestAnimationFrame(() => chBar.resize());
  }
}

function renderAcademyPhases(mp) {
  if (!mp) return;
  if ($("ac-current-phase-badge")) $("ac-current-phase-badge").textContent = `Current Phase (${mp.as_of_date}): ${mp.current_phase}`;
  if (!$("ac-phases-table")) return;
  const assets = mp.assets || ["SPY", "QQQ", "GLD", "TLT", "SHY"];
  $("ac-phases-table").innerHTML = `
    <thead><tr><th>สภาวะตลาด (SPY 2012–2026)</th><th class="num">% เวลา</th>${assets.map((a) => `<th class="num">${a} Ann%</th>`).join("")}<th>แนวกลยุทธ์ที่เหมาะ</th></tr></thead>
    <tbody>
      ${(mp.phases || []).map((p) => `
        <tr>
          <td><strong style="color:${p.color};">${_escHtml(p.label_th)}</strong></td>
          <td class="num">${fmtNum(p.pct_of_time, 1, "%")}</td>
          ${assets.map((a) => {
            const v = p.asset_ann_ret_pct?.[a];
            return `<td class="num ${Number(v) >= 0 ? "text-emerald" : "text-rose"}"><strong>${fmtSigned(v, 1, "%")}</strong></td>`;
          }).join("")}
          <td style="font-size:10.5px;color:#cbd5e1;">${_escHtml(p.best_archetype_th)}</td>
        </tr>`).join("")}
    </tbody>`;
}

function renderModalQuantpediaTearsheet(backtest, meta) {
  const grid = $("perf-qp-tearsheet-grid");
  const capBox = $("perf-capture-bar");
  const crBadge = $("perf-crisis-badge");
  if (!grid || !backtest) return;

  const sid = meta?.id || backtest.strategy_id;
  const rob = backtest.metrics?.robustness || {};
  const qm = rob.quant_metrics || {};
  const et = rob.edge_test || {};
  const dsr = backtest.metrics?.firewall?.dsr?.dsr;
  const xr = STATE.quantAcademy?.strategy_xray?.[sid] || null;
  const vals = xr ? _acXrayVals(xr) : {
    sharpe: qm.sharpe ?? backtest.metrics?.full?.sharpe,
    sortino: qm.sortino ?? backtest.metrics?.full?.sortino,
    calmar: qm.calmar ?? backtest.metrics?.full?.calmar,
    omega_ratio: qm.omega_ratio,
    gain_to_pain: qm.gain_to_pain,
    ulcer_index: qm.ulcer_index,
    martin_ratio: qm.martin_ratio,
    recovery_factor: qm.recovery_factor,
    max_underwater_days: qm.max_underwater_days,
    cvar_95_daily_pct: qm.cvar_95_daily_pct,
    var_99_daily_pct: qm.var_99_daily_pct,
    skewness: qm.skewness,
    excess_kurtosis: qm.excess_kurtosis,
    tail_ratio: qm.tail_ratio,
    up_capture_pct: qm.up_capture_pct,
    down_capture_pct: qm.down_capture_pct,
    capture_ratio: qm.capture_ratio,
    ann_alpha_pct: qm.ann_alpha_pct ?? backtest.metrics?.full?.alpha_pct,
    correlation_spy: qm.correlation_spy,
    half_kelly_x: qm.half_kelly_x,
    profit_factor_monthly: qm.profit_factor_monthly,
    expectancy_bps_day: qm.expectancy_bps_day,
    psr_0_pct: et.psr_0_pct,
    dsr: dsr,
  };

  if (crBadge) {
    const rating = xr?.crisis_hedge_rating || ((Number(vals.down_capture_pct ?? 99) < 40 && Number(vals.correlation_spy ?? 1) < 0.45) ? "Yes" : (Number(vals.down_capture_pct ?? 99) < 65 ? "Partially" : "No"));
    crBadge.outerHTML = `<span id="perf-crisis-badge">${_acCrisisBadgeHtml(rating)}</span>`;
  }

  const up = Number(vals.up_capture_pct ?? 0);
  const dn = Number(vals.down_capture_pct ?? 0);
  if (capBox) {
    capBox.innerHTML = `
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;font-size:10.5px;">
        <div>
          <div style="display:flex;justify-content:space-between;margin-bottom:2px;"><span style="color:#6ee7b7;">▲ Upside Capture (vs SPY)</span><strong>${fmtNum(up, 1, "%")}</strong></div>
          <div style="height:7px;background:#1e293b;border-radius:99px;overflow:hidden;"><div style="height:100%;width:${Math.max(0, Math.min(100, up)).toFixed(0)}%;background:#10b981;"></div></div>
        </div>
        <div>
          <div style="display:flex;justify-content:space-between;margin-bottom:2px;"><span style="color:#fda4af;">▼ Downside Capture (ยิ่งต่ำยิ่งดี)</span><strong>${fmtNum(dn, 1, "%")}</strong></div>
          <div style="height:7px;background:#1e293b;border-radius:99px;overflow:hidden;"><div style="height:100%;width:${Math.max(0, Math.min(100, dn)).toFixed(0)}%;background:#f43f5e;"></div></div>
        </div>
      </div>`;
  }

  const specs = STATE.quantAcademy?.metrics_encyclopedia || [];
  const items = specs.length ? specs : [
    { key: "omega_ratio", name_en: "Omega Ratio", unit: "", decimals: 2, meaning_th: "สัดส่วนกำไรรวมต่อขาดทุนรวม", hib: true, poor: 1.05, elite: 1.25 },
    { key: "gain_to_pain", name_en: "Gain-to-Pain", unit: "", decimals: 2, meaning_th: "กำไรสุทธิต่อผลรวมขาดทุน", hib: true, poor: 0.08, elite: 0.25 },
    { key: "ulcer_index", name_en: "Ulcer Index", unit: "", decimals: 2, meaning_th: "ดัชนีความเครียดจากการติดดอย", hib: false, poor: 12, elite: 4.5 },
    { key: "martin_ratio", name_en: "Martin Ratio", unit: "", decimals: 2, meaning_th: "CAGR ส่วนเกินต่อ Ulcer Index", hib: true, poor: 0.7, elite: 2.5 },
    { key: "cvar_95_daily_pct", name_en: "CVaR 95%", unit: "%", decimals: 2, meaning_th: "ขาดทุนเฉลี่ยใน 5% วันแย่สุด", hib: true, poor: -3, elite: -1.3 },
    { key: "skewness", name_en: "Skewness", unit: "", decimals: 2, meaning_th: "ความเบ้ของผลตอบแทน", hib: true, poor: -0.7, elite: 0.25 },
    { key: "half_kelly_x", name_en: "Half-Kelly", unit: "x", decimals: 2, meaning_th: "Leverage ปลอดภัยสถาบัน", hib: true, poor: 0.5, elite: 2.2 },
    { key: "psr_0_pct", name_en: "PSR (SR>0)", unit: "%", decimals: 1, meaning_th: "ความมั่นใจว่า SR > 0", hib: true, poor: 85, elite: 99 },
  ];

  grid.innerHTML = items.map((sp) => {
    const v = vals[sp.key];
    const col = _acScoreColor(_acMetricScorePct(sp, v));
    const str = v !== null && v !== undefined ? `${fmtNum(v, sp.decimals)}${sp.unit}` : "-";
    return `
      <div title="${_escHtml(sp.meaning_th || "")}" style="background:rgba(15,23,42,0.55);border:1px solid rgba(148,163,184,0.16);border-radius:8px;padding:7px 9px;cursor:help;">
        <div style="font-size:10px;color:var(--text-muted);display:flex;justify-content:space-between;gap:4px;"><span>${_escHtml(sp.name_en)}</span><span style="color:#64748b;">?</span></div>
        <div style="font-family:var(--font-mono);font-size:14px;font-weight:700;color:${col};margin-top:2px;">${str}</div>
      </div>`;
  }).join("");

  const jumpBtn = $("btn-modal-jump-academy");
  if (jumpBtn && sid) {
    jumpBtn.onclick = () => {
      STATE.acXrayId = sid;
      $("strategy-modal")?.classList.add("hidden");
      document.querySelector('.nav-tab[data-view="academy"]')?.click();
      setTimeout(() => {
        if ($("ac-xray-strategy")) $("ac-xray-strategy").value = sid;
        renderAcademyMetrics();
        $("ac-metrics-panel")?.scrollIntoView({ behavior: "smooth", block: "start" });
      }, 100);
    };
  }
}

document.querySelectorAll(".academy-jump-pill").forEach((pill) => {
  pill.addEventListener("click", () => {
    const sel = pill.dataset.acJump;
    const tgt = sel ? document.querySelector(sel) : null;
    if (!tgt) return;
    document.querySelectorAll(".academy-jump-pill").forEach((p) => {
      const act = p === pill;
      p.classList.toggle("btn-primary", act);
      p.classList.toggle("btn-outline", !act);
    });
    tgt.scrollIntoView({ behavior: "smooth", block: "start" });
  });
});

document.querySelectorAll(".ac-pillar-pill").forEach((pill) => {
  pill.addEventListener("click", () => {
    STATE.acPillar = pill.dataset.acPillar || "all";
    document.querySelectorAll(".ac-pillar-pill").forEach((p) => {
      const act = p === pill;
      p.classList.toggle("active", act);
      p.classList.toggle("btn-primary", act);
      p.classList.toggle("btn-outline", !act);
    });
    renderAcademyMetrics();
  });
});

$("ac-metric-search")?.addEventListener("input", renderAcademyMetrics);
$("ac-xray-strategy")?.addEventListener("change", () => {
  STATE.acXrayId = $("ac-xray-strategy").value;
  renderAcademyMetrics();
});

$("btn-ac-dd-calc")?.addEventListener("click", async () => {
  try {
    const res = await apiFetch("/api/quant-academy/calc", {
      method: "POST",
      body: JSON.stringify({
        mode: "drawdown",
        drawdown_pct: Number($("ac-dd-input")?.value || -25),
        expected_cagr_pct: Number($("ac-dd-cagr")?.value || 12),
        monthly_dca_usd: Number($("ac-dd-dca")?.value || 0),
        capital_usd: 10000,
      }),
    });
    renderDrawdownCalcOut(res);
  } catch (err) {
    showToast(`คำนวณ Drawdown ไม่สำเร็จ: ${err.message}`);
  }
});

[["ac-rp-w-spy", "lbl-ac-rp-spy"], ["ac-rp-w-efa", "lbl-ac-rp-efa"], ["ac-rp-w-gld", "lbl-ac-rp-gld"], ["ac-rp-w-ief", "lbl-ac-rp-ief"]].forEach(([sid, lid]) => {
  $(sid)?.addEventListener("input", () => { if ($(lid)) $(lid).textContent = $(sid).value; });
});

$("btn-ac-rp-calc")?.addEventListener("click", async () => {
  try {
    const res = await apiFetch("/api/quant-academy/calc", {
      method: "POST",
      body: JSON.stringify({
        mode: "custom_rp",
        weights_pct: {
          SPY: Number($("ac-rp-w-spy")?.value || 0),
          EFA: Number($("ac-rp-w-efa")?.value || 0),
          GLD: Number($("ac-rp-w-gld")?.value || 0),
          IEF: Number($("ac-rp-w-ief")?.value || 0),
        },
      }),
    });
    renderAcademyRiskParityCustom(res);
  } catch (err) {
    showToast(`คำนวณ Risk Contribution ไม่สำเร็จ: ${err.message}`);
  }
});

// --- Phase 2 @quantfinancetogo Infographics (Panels 7–12) ---
function renderAcademyEF(ef) {
  if (!ef || !ef.available) return;
  if ($("ac-ef-kpis")) {
    const ms = ef.max_sharpe || {}, mv = ef.min_var || {}, eq = ef.equal_weight || {};
    $("ac-ef-kpis").innerHTML = `
      <div class="kpi-card" style="padding:7px 10px;"><div class="kpi-label">Max-Sharpe Tangency</div><div class="kpi-value text-emerald" style="font-size:15px;">SR ${fmtNum(ms.sharpe, 2)}</div><div class="kpi-sub">Ret ${fmtNum(ms.ret_pct, 1, "%")} • Vol ${fmtNum(ms.vol_pct, 1, "%")}</div></div>
      <div class="kpi-card" style="padding:7px 10px;"><div class="kpi-label">Min-Variance Portfolio</div><div class="kpi-value text-cyan" style="font-size:15px;">Vol ${fmtNum(mv.vol_pct, 1, "%")}</div><div class="kpi-sub">Ret ${fmtNum(mv.ret_pct, 1, "%")} • SR ${fmtNum(mv.sharpe, 2)}</div></div>
      <div class="kpi-card" style="padding:7px 10px;"><div class="kpi-label">Equal-Weight (1/6)</div><div class="kpi-value text-amber" style="font-size:15px;">SR ${fmtNum(eq.sharpe, 2)}</div><div class="kpi-sub">Ret ${fmtNum(eq.ret_pct, 1, "%")} • Vol ${fmtNum(eq.vol_pct, 1, "%")}</div></div>
      <div class="kpi-card" style="padding:7px 10px;"><div class="kpi-label">ช่วงข้อมูล / Rf (SHY)</div><div class="kpi-value" style="font-size:14px;">${fmtNum(ef.rf_pct, 2, "%")}</div><div class="kpi-sub">${_escHtml(ef.window || "")}</div></div>
    `;
  }
  if ($("ac-ef-weights")) {
    $("ac-ef-weights").innerHTML = `
      <thead><tr><th>สินทรัพย์</th><th class="num">สัดส่วน%</th></tr></thead>
      <tbody>${(ef.max_sharpe?.weights || []).map((w) => `<tr><td><strong>${_escHtml(w.ticker)}</strong></td><td class="num text-emerald"><strong>${fmtNum(w.pct, 1, "%")}</strong></td></tr>`).join("")}</tbody>`;
  }
  const ch = getOrCreateChart("chart-ac-ef");
  if (!ch) return;
  ch.setOption({
    backgroundColor: "transparent",
    tooltip: {
      trigger: "item", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11 },
      formatter: (p) => `${p.data?.name ? `<strong>${p.data.name}</strong><br/>` : ""}Vol: <b>${p.value[0]}%</b> | Return: <b>${p.value[1]}%</b>${p.value[2] !== undefined ? `<br/>Sharpe: <b>${p.value[2]}</b>` : ""}`,
    },
    legend: { data: ["Random Portfolios", "Efficient Frontier", "CAL", "Assets", "Max Sharpe ★"], textStyle: { color: "#cbd5e1", fontSize: 9.5 }, top: 0 },
    grid: { left: 46, right: 16, top: 30, bottom: 34 },
    xAxis: { type: "value", name: "Volatility (%)", nameLocation: "middle", nameGap: 22, axisLabel: { color: "#94a3b8", formatter: (v) => `${v}%` }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
    yAxis: { type: "value", name: "Return (%)", axisLabel: { color: "#94a3b8", formatter: (v) => `${v}%` }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
    series: [
      { name: "Random Portfolios", type: "scatter", symbolSize: 6, itemStyle: { color: "rgba(56,189,248,0.45)" }, data: ef.cloud || [] },
      { name: "Efficient Frontier", type: "line", smooth: true, showSymbol: false, lineStyle: { color: "#10b981", width: 2.5 }, data: ef.frontier || [] },
      { name: "CAL", type: "line", showSymbol: false, lineStyle: { color: "#f59e0b", width: 1.8, type: "dashed" }, data: ef.cal || [] },
      {
        name: "Assets", type: "scatter", symbolSize: 9, itemStyle: { color: "#a855f7" },
        label: { show: true, position: "top", formatter: (p) => p.data.name, color: "#d8b4fe", fontSize: 9.5 },
        data: (ef.assets || []).map((a) => ({ name: a.ticker, value: [a.vol_pct, a.ret_pct] })),
      },
      {
        name: "Max Sharpe ★", type: "scatter", symbol: "diamond", symbolSize: 16, itemStyle: { color: "#facc15" },
        data: [{ name: "Max Sharpe ★", value: [ef.max_sharpe.vol_pct, ef.max_sharpe.ret_pct, ef.max_sharpe.sharpe] }],
      },
    ],
  }, true);
  requestAnimationFrame(() => ch.resize());
}

function renderAcademyMarkov(mk) {
  if (!mk || !mk.available) return;
  const st = mk.states || [];
  if ($("ac-markov-forecast")) {
    const nxt = (mk.next_month_probs_pct || []).map((v, i) => `<strong>${st[i]}</strong>: ${fmtNum(v, 1, "%")}`).join(" &nbsp;|&nbsp; ");
    $("ac-markov-forecast").innerHTML = `📍 สภาวะปัจจุบัน: <strong class="text-cyan">${_escHtml(mk.current_state)}</strong> (${mk.n_months} เดือนข้อมูล) → โอกาสสภาวะเดือนถัดไป: ${nxt}`;
  }
  if ($("ac-markov-table")) {
    const bg = (pct) => `rgba(168,85,247,${Math.min(0.85, Math.max(0.06, pct / 100)).toFixed(2)})`;
    $("ac-markov-table").innerHTML = `
      <thead><tr><th>จาก ↓ / ไป →</th>${st.map((s) => `<th style="text-align:center;">${s}</th>`).join("")}</tr></thead>
      <tbody>
        ${(mk.matrix_pct || []).map((row, ri) => `
          <tr>
            <td style="text-align:left;"><strong>${st[ri]}</strong></td>
            ${row.map((v) => `<td style="background:${bg(v)};color:#f8fafc;font-family:var(--font-mono);font-weight:${v >= 40 ? 700 : 400};">${fmtNum(v, 1, "%")}</td>`).join("")}
          </tr>`).join("")}
      </tbody>`;
  }
  if ($("ac-markov-eq")) {
    $("ac-markov-eq").innerHTML = `
      <thead><tr><th>สภาวะ</th><th class="num">อยู่เฉลี่ย (เดือน)</th><th class="num">สมดุลระยะยาว π*</th></tr></thead>
      <tbody>
        ${st.map((s, i) => `
          <tr>
            <td><strong>${s}</strong></td>
            <td class="num text-cyan">${fmtNum(mk.expected_duration_months?.[i], 1)} ด.</td>
            <td class="num text-emerald"><strong>${fmtNum(mk.stationary_pct?.[i], 1, "%")}</strong></td>
          </tr>`).join("")}
      </tbody>`;
  }
}

function renderAcademyGarch(g) {
  if (!g || !g.available) return;
  if ($("ac-garch-note")) {
    $("ac-garch-note").textContent = `SPY GARCH(1,1): α=${g.alpha}, β=${g.beta} (Persistence=${g.persistence}, Half-Life=${g.half_life_days} วัน) | ล่าสุด GARCH=${g.latest_garch_vol_pct}% vs RV20=${g.latest_rv20_pct}%`;
  }
  if ($("ac-garch-table")) {
    $("ac-garch-table").innerHTML = `
      <thead><tr><th>Asset</th><th class="num">Vol หลังลง -1σ</th><th class="num">Vol หลังขึ้น +1σ</th><th class="num">Asym</th><th class="num">ρ₁ (AC1)</th><th class="num">VR(5)</th><th>Regime</th></tr></thead>
      <tbody>
        ${(g.assets || []).map((a) => `
          <tr>
            <td><strong>${_escHtml(a.symbol)}</strong></td>
            <td class="num text-rose">${fmtNum(a.vol_after_down_pct, 1, "%")}</td>
            <td class="num text-cyan">${fmtNum(a.vol_after_up_pct, 1, "%")}</td>
            <td class="num text-amber"><strong>${fmtSigned(a.leverage_asym_pct, 1, "%")}</strong></td>
            <td class="num">${fmtSigned(a.ac1, 3)}</td>
            <td class="num">${fmtNum(a.vr5, 3)}</td>
            <td><span class="badge badge-branch" style="font-size:9.5px;">${_escHtml(a.vr_regime)}</span></td>
          </tr>`).join("")}
      </tbody>`;
  }
  const ch = getOrCreateChart("chart-ac-garch");
  const cv = g.chart || {};
  if (ch && (cv.dates || []).length) {
    ch.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11 } },
      legend: { data: ["GARCH(1,1) Vol", "20d Realized Vol"], textStyle: { color: "#cbd5e1", fontSize: 10 }, top: 0 },
      grid: { left: 42, right: 14, top: 28, bottom: 24 },
      xAxis: { type: "category", data: cv.dates, axisLabel: { color: "#94a3b8", fontSize: 9.5 } },
      yAxis: { type: "value", axisLabel: { color: "#94a3b8", formatter: (v) => `${v}%` }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [
        { name: "GARCH(1,1) Vol", type: "line", showSymbol: false, lineStyle: { color: "#f97316", width: 2.2 }, data: cv.garch_vol },
        { name: "20d Realized Vol", type: "line", showSymbol: false, lineStyle: { color: "#38bdf8", width: 1.5, type: "dashed" }, data: cv.rv20_vol },
      ],
    }, true);
    requestAnimationFrame(() => ch.resize());
  }
}

function renderAcademyPca(pca) {
  if (!pca || !pca.available) return;
  if ($("ac-pca-kpis")) {
    $("ac-pca-kpis").innerHTML = `
      <div class="kpi-card" style="padding:7px 10px;"><div class="kpi-label">PC1 (ปัจจัยเสี่ยงหลัก)</div><div class="kpi-value text-rose" style="font-size:16px;">${fmtNum(pca.explained_var_pct?.[0], 1, "%")}</div><div class="kpi-sub">ความแปรปรวนรวมจากปัจจัยเดียว</div></div>
      <div class="kpi-card" style="padding:7px 10px;"><div class="kpi-label">Absorption Ratio (Top 2)</div><div class="kpi-value text-amber" style="font-size:16px;">${fmtNum(pca.absorption_ratio_top2_pct, 1, "%")}</div><div class="kpi-sub">PC1 + PC2 ครอบคลุม 10 ETF</div></div>
      <div class="kpi-card" style="padding:7px 10px;"><div class="kpi-label">Effective Number of Bets</div><div class="kpi-value text-cyan" style="font-size:16px;">${fmtNum(pca.effective_num_bets_enb, 2)} / ${pca.n_assets}</div><div class="kpi-sub">จำนวนขาเสี่ยงอิสระจริงในพอร์ต</div></div>
    `;
  }
  if ($("ac-pca-table")) {
    $("ac-pca-table").innerHTML = `
      <thead><tr><th>ETF</th><th class="num">PC1 (Risk-On)</th><th class="num">PC2 (Rates/Safe)</th></tr></thead>
      <tbody>${(pca.loadings || []).map((l) => `<tr><td><strong>${_escHtml(l.ticker)}</strong></td><td class="num text-cyan">${fmtSigned(l.pc1, 3)}</td><td class="num text-amber">${fmtSigned(l.pc2, 3)}</td></tr>`).join("")}</tbody>`;
  }
  const ch = getOrCreateChart("chart-ac-pca");
  if (ch && (pca.pc_labels || []).length) {
    ch.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11 } },
      legend: { data: ["Explained %", "Cumulative %"], textStyle: { color: "#cbd5e1", fontSize: 10 }, top: 0 },
      grid: { left: 42, right: 36, top: 28, bottom: 24 },
      xAxis: { type: "category", data: pca.pc_labels, axisLabel: { color: "#cbd5e1", fontSize: 10 } },
      yAxis: { type: "value", max: 100, axisLabel: { color: "#94a3b8", formatter: (v) => `${v}%` }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [
        { name: "Explained %", type: "bar", itemStyle: { color: "#38bdf8", borderRadius: [4, 4, 0, 0] }, data: pca.explained_var_pct },
        { name: "Cumulative %", type: "line", lineStyle: { color: "#10b981", width: 2.2 }, data: pca.cumulative_var_pct },
      ],
    }, true);
    requestAnimationFrame(() => ch.resize());
  }
}

function renderAcademyVrp(v) {
  if (!v) return;
  if ($("ac-vrp-kpis") && v.available) {
    $("ac-vrp-kpis").innerHTML = `
      <div class="kpi-card" style="padding:7px 9px;"><div class="kpi-label">VIX (Implied)</div><div class="kpi-value text-amber" style="font-size:15px;">${fmtNum(v.latest_vix, 2)}</div><div class="kpi-sub">ความกลัวคาดหวัง</div></div>
      <div class="kpi-card" style="padding:7px 9px;"><div class="kpi-label">SPY RV 20d</div><div class="kpi-value text-cyan" style="font-size:15px;">${fmtNum(v.latest_rv20, 2, "%")}</div><div class="kpi-sub">ความผันผวนจริง</div></div>
      <div class="kpi-card" style="padding:7px 9px;"><div class="kpi-label">VRP (IV − RV)</div><div class="kpi-value ${Number(v.latest_vrp) >= 0 ? "text-emerald" : "text-rose"}" style="font-size:15px;">${fmtSigned(v.latest_vrp, 2, "%")}</div><div class="kpi-sub">เฉลี่ย ${fmtSigned(v.mean_vrp, 2, "%")} (${fmtNum(v.pct_positive_vrp, 0, "%")}+)</div></div>
    `;
  }
  if ($("ac-vrp-note") && v.regime_th) $("ac-vrp-note").textContent = v.regime_th;
  const ch = getOrCreateChart("chart-ac-vrp");
  const cv = v.chart || {};
  if (ch && (cv.dates || []).length) {
    ch.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11 } },
      legend: { data: ["VIX (Implied)", "SPY RV20 (Realized)"], textStyle: { color: "#cbd5e1", fontSize: 10 }, top: 0 },
      grid: { left: 40, right: 14, top: 28, bottom: 24 },
      xAxis: { type: "category", data: cv.dates, axisLabel: { color: "#94a3b8", fontSize: 9.5 } },
      yAxis: { type: "value", axisLabel: { color: "#94a3b8" }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [
        { name: "VIX (Implied)", type: "line", showSymbol: false, lineStyle: { color: "#eab308", width: 2.0 }, data: cv.vix },
        { name: "SPY RV20 (Realized)", type: "line", showSymbol: false, lineStyle: { color: "#38bdf8", width: 1.6 }, data: cv.rv20 },
      ],
    }, true);
    requestAnimationFrame(() => ch.resize());
  }
  if (v.default_bs) renderAcademyBlackScholes(v.default_bs);
}

function renderAcademyBlackScholes(bs) {
  if (!bs) return;
  if ($("ac-bs-greeks")) {
    $("ac-bs-greeks").innerHTML = `
      <div class="kpi-card" style="padding:5px 7px;"><div class="kpi-label">${bs.option_type.toUpperCase()} Price</div><div class="kpi-value text-emerald" style="font-size:14px;">$${fmtNum(bs.selected_price, 2)}</div></div>
      <div class="kpi-card" style="padding:5px 7px;"><div class="kpi-label">Delta (Δ)</div><div class="kpi-value text-cyan" style="font-size:14px;">${fmtSigned(bs.delta, 3)}</div></div>
      <div class="kpi-card" style="padding:5px 7px;"><div class="kpi-label">Gamma (Γ)</div><div class="kpi-value" style="font-size:14px;">${fmtNum(bs.gamma, 4)}</div></div>
      <div class="kpi-card" style="padding:5px 7px;"><div class="kpi-label">Theta/day (Θ)</div><div class="kpi-value text-rose" style="font-size:14px;">${fmtSigned(bs.theta_day, 3)}</div></div>
      <div class="kpi-card" style="padding:5px 7px;"><div class="kpi-label">Vega/1% (ν)</div><div class="kpi-value text-amber" style="font-size:14px;">${fmtNum(bs.vega_1pct, 3)}</div></div>
      <div class="kpi-card" style="padding:5px 7px;"><div class="kpi-label">Parity C−P</div><div class="kpi-value" style="font-size:13px;">${fmtSigned(bs.parity_lhs, 2)}</div></div>
    `;
  }
  if ($("ac-bs-note")) $("ac-bs-note").textContent = bs.summary_th || "";
  const ch = getOrCreateChart("chart-ac-bs");
  const cv = bs.curve || {};
  if (ch && (cv.spots || []).length) {
    ch.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11 } },
      legend: { data: ["P&L Today (BS)", "P&L Expiry"], textStyle: { color: "#cbd5e1", fontSize: 10 }, top: 0 },
      grid: { left: 42, right: 14, top: 26, bottom: 22 },
      xAxis: { type: "category", data: cv.spots, axisLabel: { color: "#94a3b8", fontSize: 9 } },
      yAxis: { type: "value", axisLabel: { color: "#94a3b8", formatter: (v) => `$${v}` }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [
        { name: "P&L Today (BS)", type: "line", smooth: true, showSymbol: false, lineStyle: { color: "#38bdf8", width: 2.2 }, data: cv.pnl_now },
        { name: "P&L Expiry", type: "line", showSymbol: false, lineStyle: { color: "#f59e0b", width: 1.8, type: "dashed" }, data: cv.pnl_exp },
      ],
    }, true);
    requestAnimationFrame(() => ch.resize());
  }
}

function renderAcademyDca(dca) {
  if (!dca || !dca.available) return;
  if ($("ac-dca-table")) {
    $("ac-dca-table").innerHTML = `
      <thead><tr><th>Asset</th><th class="num">Win Rate (LS)</th><th class="num">Median LS / DCA</th><th class="num">P5 LS / DCA</th><th class="num">ลด Crash P5</th></tr></thead>
      <tbody>
        ${(dca.rows || []).map((r) => `
          <tr>
            <td><strong>${_escHtml(r.symbol)}</strong><div style="font-size:9.5px;color:var(--text-muted);">${r.windows} หน้าต่าง 12 ด.</div></td>
            <td class="num text-emerald"><strong>${fmtNum(r.ls_win_rate_pct, 1, "%")}</strong></td>
            <td class="num">${fmtSigned(r.ls_median_pct, 1, "%")} / ${fmtSigned(r.dca_median_pct, 1, "%")}</td>
            <td class="num text-rose">${fmtSigned(r.ls_p5_pct, 1, "%")} / <span class="text-amber">${fmtSigned(r.dca_p5_pct, 1, "%")}</span></td>
            <td class="num text-cyan"><strong>+${fmtNum(r.p5_crash_reduction_pct, 1, "%")}</strong></td>
          </tr>`).join("")}
      </tbody>`;
  }
  const ch = getOrCreateChart("chart-ac-dca");
  const sd = dca.spy_dist || {};
  if (ch && (sd.labels || []).length) {
    ch.setOption({
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, backgroundColor: "#0f172a", borderColor: "#334155", textStyle: { color: "#e2e8f0", fontSize: 11 } },
      legend: { data: ["Lump Sum (ก้อนเดียว)", "12M DCA (ทยอย)"], textStyle: { color: "#cbd5e1", fontSize: 10 }, top: 0 },
      grid: { left: 42, right: 14, top: 28, bottom: 26 },
      xAxis: { type: "category", data: sd.labels, axisLabel: { color: "#cbd5e1", fontSize: 9.5 } },
      yAxis: { type: "value", axisLabel: { color: "#94a3b8", formatter: (v) => `${v}%` }, splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } } },
      series: [
        { name: "Lump Sum (ก้อนเดียว)", type: "bar", itemStyle: { color: "#10b981", borderRadius: [4, 4, 0, 0] }, data: sd.ls },
        { name: "12M DCA (ทยอย)", type: "bar", itemStyle: { color: "#38bdf8", borderRadius: [4, 4, 0, 0] }, data: sd.dca },
      ],
    }, true);
    requestAnimationFrame(() => ch.resize());
  }
}

async function runBlackScholesLive() {
  try {
    const res = await apiFetch("/api/quant-academy/calc", {
      method: "POST",
      body: JSON.stringify({
        mode: "black_scholes",
        option_type: $("ac-bs-type")?.value || "call",
        spot: Number($("ac-bs-spot")?.value || 100),
        strike: Number($("ac-bs-strike")?.value || 100),
        days_to_exp: Number($("ac-bs-days")?.value || 45),
        vol_pct: Number($("ac-bs-vol")?.value || 20),
        rate_pct: 4.5,
      }),
    });
    renderAcademyBlackScholes(res);
  } catch (err) {
    showToast(`คำนวณ Black-Scholes ไม่สำเร็จ: ${err.message}`);
  }
}

$("btn-ac-bs-calc")?.addEventListener("click", runBlackScholesLive);
$("ac-bs-type")?.addEventListener("change", runBlackScholesLive);

// ===========================================================================
// Anti-Slop UX Craft Upgrade: Cockpit Desk Filter, Focus Mode, Scroll-Spy
// & Global Command Palette (Ctrl+K)
// ===========================================================================
(function initAntiSlopUxUpgrades() {
  const COCKPIT_SYSTEMS = [
    { sel: "#cockpit-trade-panel", desk: "exec", label: "1. Trade Diff & Morning Brief", meta: "Execution" },
    { sel: "#cockpit-events-panel", desk: "exec", label: "2. Earnings & Macro Event Risk Guard", meta: "Risk" },
    { sel: "#cockpit-forward-panel", desk: "exec", label: "3. Shadow Forward-Test (±2σ Drift)", meta: "Risk" },
    { sel: "#cockpit-crisis-panel", desk: "exec", label: "4. Crisis Replay & Shock Lab", meta: "Stress" },
    { sel: "#cockpit-dsl-panel", desk: "exec", label: "5. Safe Rule-to-Backtest DSL Builder", meta: "Builder" },
    { sel: "#cockpit-thai-panel", desk: "exec", label: "6. Thai Tax / UCITS / FX Reality", meta: "Tax/FX" },
    { sel: "#cockpit-qf-panel", desk: "quant", label: "7. QuantFinanceToGo Lab", meta: "Quant Lab" },
    { sel: "#cockpit-tb-panel", desk: "quant", label: "8. Textbook Quant Models Lab", meta: "Quant Lab" },
    { sel: "#cockpit-factor-panel", desk: "quant", label: "9. Cross-Sectional Factor Lab (Alphalens)", meta: "Quant Lab" },
    { sel: "#cockpit-intraday-panel", desk: "quant", label: "10. Intraday 1H & Binance Funding Carry", meta: "Quant Lab" },
    { sel: "#cockpit-digest-panel", desk: "quant", label: "11. Survivorship Stress & Weekly Digest", meta: "Quant Lab" },
    { sel: "#cockpit-aidesk-panel", desk: "intel", label: "12. AI Trading Desk & Deribit Options 3D", meta: "Live Intel" },
    { sel: "#cockpit-medsoopa-panel", desk: "intel", label: "13. MedSoopa Quant Research Lab", meta: "Live Intel" },
    { sel: "#cockpit-globalintel-panel", desk: "intel", label: "14. Global Free-Data Intel (6/6 Sources)", meta: "Live Intel" },
    { sel: "#cockpit-whaleflow-panel", desk: "intel", label: "15. Whale & Government Flow Tracker", meta: "Live Intel" },
    { sel: "#cockpit-frontier-panel", desk: "intel", label: "16. Frontier Quant Lab (ACI / PSY / AC / FFD)", meta: "Live Intel" },
  ];

  const PRIMARY_VIEWS = [
    { view: "stock", label: "Strategy Stock (คลังกลยุทธ์ที่ผ่านเกณฑ์)", meta: "View" },
    { view: "lab", label: "Validation Lab (ห้องแล็บทดสอบ Python)", meta: "View" },
    { view: "tiers", label: "Risk Tiers (แยกตามความเสี่ยง & DD)", meta: "View" },
    { view: "research", label: "Research Papers (คลังงานวิจัยฟรี)", meta: "View" },
    { view: "sources", label: "Data Hub (แหล่งข้อมูล & Auto-Sync)", meta: "View" },
    { view: "factory", label: "Quant Factory (โรงงานพอร์ต & เฝ้าระวัง)", meta: "View" },
    { view: "portfolio", label: "My Portfolio (พอร์ตของฉัน)", meta: "View" },
    { view: "pulse", label: "Market Pulse (ตลาดสด & จับคู่กลยุทธ์)", meta: "View" },
    { view: "cockpit", label: "Live Cockpit (ห้องควบคุมเทรดจริง 16 ระบบ)", meta: "View" },
    { view: "academy", label: "Quant Academy (คู่มือ 30 Metrics & Infographics)", meta: "View" },
  ];

  const prefersReduced = () => {
    try { return window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches; }
    catch (_) { return false; }
  };

  let activeDesk = "all";
  let focusMode = false;
  let focusedSel = "#cockpit-trade-panel";

  function applyCockpitVisibility() {
    const allowed = COCKPIT_SYSTEMS.filter((s) => activeDesk === "all" || s.desk === activeDesk);
    if (allowed.length && !allowed.some((s) => s.sel === focusedSel)) {
      focusedSel = allowed[0].sel;
    }
    COCKPIT_SYSTEMS.forEach((s) => {
      const el = document.querySelector(s.sel);
      if (el) {
        const show = (activeDesk === "all" || s.desk === activeDesk) && (!focusMode || s.sel === focusedSel);
        el.classList.toggle("cockpit-desk-hidden", !show);
      }
      const pill = document.querySelector(`.cockpit-jump-pill[data-cjump="${s.sel}"]`);
      if (pill) {
        const showPill = activeDesk === "all" || s.desk === activeDesk;
        pill.classList.toggle("cockpit-desk-hidden", !showPill);
        pill.classList.toggle("active", s.sel === focusedSel);
      }
    });
    document.querySelectorAll("#cockpit-desk-tabs .cockpit-desk-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.cdesk === activeDesk);
    });
    const focusBtn = $("btn-cockpit-focus");
    if (focusBtn) {
      focusBtn.classList.toggle("active", focusMode);
      focusBtn.setAttribute("aria-pressed", focusMode ? "true" : "false");
      focusBtn.textContent = focusMode ? "โหมดโฟกัสทีละระบบ: เปิด" : "โหมดโฟกัสทีละระบบ: ปิด";
    }
    requestAnimationFrame(() => resizeVisibleCharts());
    setTimeout(() => resizeVisibleCharts(), 90);
  }

  function jumpToCockpitPanel(sel, ensureCockpitView = false) {
    const meta = COCKPIT_SYSTEMS.find((s) => s.sel === sel);
    if (!meta) return;
    if (ensureCockpitView) {
      const tab = document.querySelector('.nav-tab[data-view="cockpit"]');
      if (tab && !tab.classList.contains("active")) tab.click();
    }
    if (activeDesk !== "all" && meta.desk !== activeDesk) {
      activeDesk = "all";
    }
    focusedSel = sel;
    applyCockpitVisibility();
    const target = document.querySelector(sel);
    if (!target) return;
    const dock = $("cockpit-desk-dock");
    if (focusMode && dock) {
      dock.scrollIntoView({ behavior: prefersReduced() ? "auto" : "smooth", block: "start" });
    } else {
      target.scrollIntoView({ behavior: prefersReduced() ? "auto" : "smooth", block: "start" });
    }
    const pill = document.querySelector(`.cockpit-jump-pill[data-cjump="${sel}"]`);
    if (pill && pill.scrollIntoView) {
      pill.scrollIntoView({ behavior: "auto", inline: "nearest", block: "nearest" });
    }
  }

  window._avJumpToCockpitPanel = (sel) => jumpToCockpitPanel(sel, false);

  document.querySelectorAll("#cockpit-desk-tabs .cockpit-desk-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      activeDesk = btn.dataset.cdesk || "all";
      applyCockpitVisibility();
    });
  });

  $("btn-cockpit-focus")?.addEventListener("click", () => {
    focusMode = !focusMode;
    applyCockpitVisibility();
    const activeMeta = COCKPIT_SYSTEMS.find((s) => s.sel === focusedSel);
    showToast(focusMode ? `เปิดโหมดโฟกัส: ${activeMeta ? activeMeta.label : "1 ระบบ"}` : "ปิดโหมดโฟกัส — แสดงครบทุกระบบในกลุ่ม", 2200);
  });

  // Scroll-spy for Cockpit jump pills (active only when Focus Mode is OFF)
  if ("IntersectionObserver" in window) {
    const obs = new IntersectionObserver(
      (entries) => {
        if (focusMode) return;
        const cockpitView = $("view-cockpit");
        if (!cockpitView || !cockpitView.classList.contains("active")) return;
        let best = null;
        for (const e of entries) {
          if (e.isIntersecting && (!best || e.intersectionRatio > best.intersectionRatio)) {
            best = e;
          }
        }
        if (best && best.target && best.target.id) {
          const sel = `#${best.target.id}`;
          focusedSel = sel;
          document.querySelectorAll(".cockpit-jump-pill").forEach((p) => {
            p.classList.toggle("active", p.dataset.cjump === sel);
          });
        }
      },
      { rootMargin: "-20% 0px -65% 0px", threshold: [0.05, 0.2, 0.5] }
    );
    COCKPIT_SYSTEMS.forEach((s) => {
      const el = document.querySelector(s.sel);
      if (el) obs.observe(el);
    });
  }

  // Global Command Palette (Ctrl+K / Cmd+K)
  const backdrop = $("cmd-palette-backdrop");
  const input = $("cmd-palette-input");
  const list = $("cmd-palette-list");
  const countEl = $("cmd-palette-count");
  if (!backdrop || !input || !list) return;

  let lastTriggerEl = null;
  let activeIdx = 0;
  let currentItems = [];

  function buildItems() {
    const items = [];
    PRIMARY_VIEWS.forEach((v) => {
      items.push({
        group: "Views",
        label: v.label,
        meta: v.meta,
        search: `${v.view} ${v.label}`.toLowerCase(),
        run: () => document.querySelector(`.nav-tab[data-view="${v.view}"]`)?.click(),
      });
    });
    COCKPIT_SYSTEMS.forEach((s) => {
      items.push({
        group: "Live Cockpit Systems (1–16)",
        label: s.label,
        meta: s.meta,
        search: `${s.sel} ${s.desk} ${s.label} ${s.meta}`.toLowerCase(),
        run: () => jumpToCockpitPanel(s.sel, true),
      });
    });
    items.push(
      {
        group: "Quick Actions",
        label: "Refresh Frontier Quant & 5 Free Live Feeds (Sys 16)",
        meta: "Action",
        search: "refresh frontier quant live feeds sys 16 รีเฟรช",
        run: () => { jumpToCockpitPanel("#cockpit-frontier-panel", true); setTimeout(() => $("btn-fq-refresh")?.click(), 180); },
      },
      {
        group: "Quick Actions",
        label: "Refresh Global Free-Data Intel (Sys 14)",
        meta: "Action",
        search: "refresh global intel sys 14 รีเฟรช",
        run: () => { jumpToCockpitPanel("#cockpit-globalintel-panel", true); setTimeout(() => $("btn-gi-refresh")?.click(), 180); },
      },
      {
        group: "Quick Actions",
        label: "Refresh Whale & Government Flows (Sys 15)",
        meta: "Action",
        search: "refresh whale flows 13f tic soma sys 15 รีเฟรช",
        run: () => { jumpToCockpitPanel("#cockpit-whaleflow-panel", true); setTimeout(() => $("btn-wf-refresh")?.click(), 180); },
      },
      {
        group: "Quick Actions",
        label: "Toggle Cockpit Focus Mode (แสดงทีละ 1 ระบบ)",
        meta: "Action",
        search: "toggle focus mode โฟกัสทีละระบบ",
        run: () => {
          const tab = document.querySelector('.nav-tab[data-view="cockpit"]');
          if (tab && !tab.classList.contains("active")) tab.click();
          $("btn-cockpit-focus")?.click();
        },
      },
      {
        group: "Quick Actions",
        label: "Re-run All Python Backtests",
        meta: "Action",
        search: "rerun python backtest รันทดสอบ",
        run: () => $("btn-rerun-all")?.click(),
      }
    );
    const strategies = (STATE.overview && Array.isArray(STATE.overview.strategies)) ? STATE.overview.strategies : [];
    strategies.forEach((st) => {
      const name = st.name_en || st.id || "";
      const nameTh = st.name_th || "";
      items.push({
        group: "Strategies",
        label: `${name}${nameTh ? ` — ${nameTh}` : ""}`,
        meta: st.passed ? "PASS" : "LAB",
        search: `${st.id || ""} ${name} ${nameTh} ${st.branch || ""}`.toLowerCase(),
        run: () => {
          if (typeof openStrategyModal === "function" && st.id) openStrategyModal(st.id);
          else document.querySelector('.nav-tab[data-view="stock"]')?.click();
        },
      });
    });
    return items;
  }

  function renderResults() {
    const q = (input.value || "").trim().toLowerCase();
    const all = buildItems();
    currentItems = q ? all.filter((it) => it.search.includes(q)) : all.slice(0, 32);
    if (activeIdx >= currentItems.length) activeIdx = Math.max(0, currentItems.length - 1);
    if (countEl) countEl.textContent = `${currentItems.length} รายการ`;
    if (!currentItems.length) {
      list.innerHTML = `<div class="cmd-palette-empty">ไม่พบรายการที่ตรงกับ "${_escHtml(input.value)}"</div>`;
      return;
    }
    let lastGroup = "";
    let html = "";
    currentItems.forEach((it, idx) => {
      if (it.group !== lastGroup) {
        lastGroup = it.group;
        html += `<div class="cmd-palette-group">${_escHtml(it.group)}</div>`;
      }
      html += `<button type="button" class="cmd-palette-item${idx === activeIdx ? " is-active" : ""}" role="option" aria-selected="${idx === activeIdx ? "true" : "false"}" data-cmd-idx="${idx}"><span>${_escHtml(it.label)}</span><span class="cmd-palette-item-meta">${_escHtml(it.meta)}</span></button>`;
    });
    list.innerHTML = html;
    list.querySelector(".cmd-palette-item.is-active")?.scrollIntoView({ block: "nearest" });
  }

  function openPalette() {
    lastTriggerEl = document.activeElement;
    input.value = "";
    activeIdx = 0;
    backdrop.classList.remove("hidden");
    renderResults();
    requestAnimationFrame(() => input.focus());
  }

  function closePalette() {
    backdrop.classList.add("hidden");
    if (lastTriggerEl && typeof lastTriggerEl.focus === "function") {
      try { lastTriggerEl.focus(); } catch (_) {}
    }
  }

  function executeActive() {
    const item = currentItems[activeIdx];
    if (!item) return;
    closePalette();
    item.run();
  }

  $("btn-cmd-palette")?.addEventListener("click", openPalette);
  backdrop.addEventListener("click", (e) => { if (e.target === backdrop) closePalette(); });
  input.addEventListener("input", () => { activeIdx = 0; renderResults(); });
  input.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      if (currentItems.length) { activeIdx = (activeIdx + 1) % currentItems.length; renderResults(); }
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      if (currentItems.length) { activeIdx = (activeIdx - 1 + currentItems.length) % currentItems.length; renderResults(); }
    } else if (e.key === "Enter") {
      e.preventDefault();
      executeActive();
    } else if (e.key === "Escape") {
      e.preventDefault();
      closePalette();
    }
  });
  list.addEventListener("click", (e) => {
    const btn = e.target.closest(".cmd-palette-item");
    if (!btn) return;
    activeIdx = Number(btn.dataset.cmdIdx || 0);
    executeActive();
  });
  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      if (backdrop.classList.contains("hidden")) openPalette();
      else closePalette();
    } else if (e.key === "Escape" && !backdrop.classList.contains("hidden")) {
      closePalette();
    }
  });

  // Expose helper safely for QA inspection if needed
  window._avOpenCommandPalette = openPalette;
})();
