/* AlphaVault Quant Lab - MT5 Internet Strategy Research & Multi-Tier Compounding Lab UI */
/* Flat Graphite aesthetic aligned with heydamir/unslop (zero emojis, gradients, em-dashes, prose exclamation marks). */
(function () {
  "use strict";

  const STATE = {
    report: null,
    loading: false,
    tierId: "balanced",
    stratId: "hull_hma_btc",
    styleFilter: "all",
    tfFilter: "all",
    windowMode: "full",
    eqLog: true,
    codeKind: "mq5",
    codeText: "",
    codeFile: "",
    charts: {},
  };

  function getActiveMetrics(spec, tierId) {
    const tObj = (spec && spec.tiers && spec.tiers[tierId]) || {};
    const base = tObj.metrics || {};
    if (STATE.windowMode === "parity2018" && tObj.parity_2018 && tObj.parity_2018.metrics) {
      return Object.assign({}, base, tObj.parity_2018.metrics);
    }
    return base;
  }

  function renderWindowToggle() {
    const wrap = $("mil-window-filters");
    if (wrap) {
      wrap.querySelectorAll("[data-mil-win]").forEach((btn) => {
        btn.classList.toggle("active", btn.dataset.milWin === STATE.windowMode);
      });
    }
    const note = $("mil-parity-note");
    if (!note) return;
    const cutoff = (STATE.report && STATE.report.exness_parity_cutoff) || "2018-02-14";
    if (STATE.windowMode === "parity2018") {
      note.textContent =
        `กำลังแสดงช่วงเทียบ Exness MT5 (เริ่ม ${cutoff} สำหรับข้อมูล D1/W1 ที่มีประวัติก่อนปี 2018; กลยุทธ์ Intraday แสดงช่วงข้อมูลเต็มจริง) โดยใช้ Open→Open, Hard SL, InpMaxTradeRiskPct (8%/16%), Inertia 25% และ PartialClose เพื่อเทียบผลแบบตรงช่วงเวลา`;
    } else {
      note.textContent =
        `กำลังแสดงช่วงข้อมูลเต็ม (2008/2014-2026) ด้วยฟิสิกส์ MT5 Parity (Open→Open, Hard SL, InpMaxTradeRiskPct 8%/16%, Inertia 25%, PartialClose) หมายเหตุ: ข้อมูล BTCUSD บน Exness MT5 เริ่ม ${cutoff} กดปุ่มเทียบ Exness MT5 2018+ เพื่อเทียบผลตรงช่วงเวลา`;
    }
  }

  const $ = (id) => document.getElementById(id);

  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function fmt(v, d = 2, suf = "") {
    const n = Number(v);
    if (!Number.isFinite(n)) return "-";
    return `${n.toFixed(d)}${suf}`;
  }

  function fmtUsd(v) {
    const n = Number(v);
    if (!Number.isFinite(n)) return "-";
    if (n >= 1e9) return `$${(n / 1e9).toFixed(2)}B`;
    if (n >= 1e6) return `$${(n / 1e6).toFixed(2)}M`;
    if (n >= 1e3) return `$${Math.round(n).toLocaleString("en-US")}`;
    return `$${n.toFixed(0)}`;
  }

  function getCapital() {
    const el = $("mil-capital");
    const v = Number(el ? el.value : 1000);
    return Number.isFinite(v) && v >= 50 ? v : 1000;
  }

  function getAcctParams() {
    return {
      capital: getCapital(),
      account_type: $("mil-account-type")?.value || "standard",
      leverage: $("mil-leverage")?.value || "200",
      swap_free: $("mil-swap-mode")?.value || "1",
      magic: $("mil-magic")?.value || "202700",
    };
  }

  function getChart(id) {
    if (typeof window.getOrCreateChart === "function") {
      return window.getOrCreateChart(id);
    }
    const el = $(id);
    if (!el || typeof window.echarts === "undefined") return null;
    if (!STATE.charts[id]) {
      STATE.charts[id] = window.echarts.init(el);
    }
    return STATE.charts[id];
  }

  function gradeCls(g) {
    if (g === "A+" || g === "A") return "badge-pass";
    if (g === "B+" || g === "B") return "badge-grade";
    return "badge-warn";
  }

  function statusBadge(ok, warn) {
    if (ok) return '<span class="mil-st mil-st-pass">PASS</span>';
    if (warn) return '<span class="mil-st mil-st-warn">WARN</span>';
    return '<span class="mil-st mil-st-info">INFO</span>';
  }

  function activeStrategy() {
    const list = (STATE.report && STATE.report.strategies) || [];
    return list.find((s) => s.id === STATE.stratId) || list[0] || null;
  }

  function activeTier() {
    const list = (STATE.report && STATE.report.tiers) || [];
    return list.find((t) => t.id === STATE.tierId) || list[1] || list[0] || null;
  }

  async function loadReport(force = false) {
    if (STATE.loading) return;
    if (STATE.report && !force) {
      renderAll();
      return;
    }
    STATE.loading = true;
    const badge = $("mil-status-badge");
    if (badge) badge.textContent = "กำลังโหลดผลวิจัย...";
    try {
      const url = force ? "/api/mt5-internet-lab/report?force=1" : "/api/mt5-internet-lab/report";
      const r = await fetch(url, { cache: "no-store" });
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      STATE.report = await r.json();
      if (STATE.report.strategies && STATE.report.strategies.length) {
        if (!STATE.report.strategies.some((s) => s.id === STATE.stratId)) {
          STATE.stratId = STATE.report.strategies[0].id;
        }
      }
      renderAll();
      await fetchActiveCode();
    } catch (err) {
      if (badge) badge.textContent = "โหลดข้อมูลไม่สำเร็จ";
      const tb = $("mil-strat-table");
      if (tb) tb.innerHTML = `<tbody><tr><td style="padding:14px;color:#e5484d;">ไม่สามารถโหลดข้อมูล MT5 Internet Lab: ${esc(err.message)}</td></tr></tbody>`;
    } finally {
      STATE.loading = false;
    }
  }

  function renderTierCards() {
    const grid = $("mil-tier-grid");
    if (!grid || !STATE.report) return;
    grid.innerHTML = STATE.report.tiers
      .map((t) => {
        const active = t.id === STATE.tierId ? " active" : "";
        const [d1, d2, d3] = t.dd_tiers.map((x) => `${Math.abs(x * 100).toFixed(0)}%`);
        const isHighOctane = Boolean(t.use_fast_vol);
        const safetyLbl = isHighOctane
          ? `Blow-Up ${fmt(t.max_dyn_blowup_pct, 2, "%")}`
          : `Ruin ${fmt(t.max_ruin_prob_pct, 2, "%")}`;
        const avgCagr = STATE.windowMode === "parity2018" && t.avg_cagr_2018_pct != null ? t.avg_cagr_2018_pct : t.avg_cagr_pct;
        const avgDd = STATE.windowMode === "parity2018" && t.avg_max_dd_2018_pct != null ? t.avg_max_dd_2018_pct : t.avg_max_dd_pct;
        return (
          `<button type="button" class="mil-tier-card${active}" data-mil-tier="${esc(t.id)}">` +
          `<div class="mil-tier-head">` +
          `<span class="mil-tier-title">${esc(t.label)}</span>` +
          `<span class="mil-tier-ruin">${safetyLbl}</span>` +
          `</div>` +
          `<div class="mil-tier-sub">${esc(t.label_th)}</div>` +
          `<div class="mil-tier-stats">` +
          `<span>Avg CAGR <strong>${fmt(avgCagr, 1, "%")}</strong></span>` +
          `<span>Avg DD <strong>${fmt(avgDd, 1, "%")}</strong></span>` +
          `<span>Vol <strong>${(t.target_vol * 100).toFixed(0)}%</strong></span>` +
          `</div>` +
          `<div class="mil-tier-meta">Brake: -${d1} / -${d2} / -${d3} · Cap ${t.margin_cap_pct.toFixed(0)}% · MaxLev ${t.max_lev.toFixed(1)}x</div>` +
          `</button>`
        );
      })
      .join("");
  }

  function isV2Discrete(s) {
    return Boolean(s && s.origin === "v2_discrete_apex");
  }

  function isApexDna(s) {
    return Boolean(s && s.origin === "apex_swapfree_dna");
  }

  function isOmniHyb(s) {
    return Boolean(s && s.origin === "omni_swapfree_hyb");
  }

  function isNonStockMacro(s) {
    return Boolean(s && s.origin === "nonstock_macro_4p");
  }

  function isAuditDna(s) {
    return Boolean(s && s.origin === "audit_dna_portfolio");
  }

  function isPyramid(s) {
    return Boolean(s && s.origin === "pyramid_turbo");
  }

  function isSwarm(s) {
    return Boolean(s && s.origin === "all_regime_swarm");
  }

  function isOriginal(s) {
    return Boolean(s && s.origin === "alphavault_original");
  }

  function isInternet(s) {
    return Boolean(s && s.origin === "internet_research");
  }

  function originBadgeHtml(origin, fullLabel) {
    if (origin === "v2_discrete_apex") {
      return '<span class="mil-origin-v2disc">v2.00 Discrete Apex</span>';
    }
    if (origin === "apex_swapfree_dna") {
      return '<span class="mil-origin-apexdna">Apex-DNA Swap-Free</span>';
    }
    if (origin === "omni_swapfree_hyb") {
      return '<span class="mil-origin-omni">Omni Multi-Engine</span>';
    }
    if (origin === "nonstock_macro_4p") {
      return '<span class="mil-origin-macro">FX+Energy Macro</span>';
    }
    if (origin === "audit_dna_portfolio") {
      return '<span class="mil-origin-dna">Multi-Asset DNA</span>';
    }
    if (origin === "pyramid_turbo") {
      return '<span class="mil-origin-pyr">Pyramid Turbo</span>';
    }
    if (origin === "all_regime_swarm") {
      return '<span class="mil-origin-swarm">All-Regime Suite</span>';
    }
    if (origin === "alphavault_original") {
      return fullLabel
        ? '<span class="mil-origin-orig">AlphaVault Original L/S</span>'
        : '<span class="mil-origin-orig">AlphaVault L/S</span>';
    }
    return fullLabel
      ? '<span class="mil-origin-net">Internet Research</span>'
      : '<span class="mil-origin-net">Research</span>';
  }

  function renderStyleFilters() {
    const wrap = $("mil-style-filters");
    if (!wrap || !STATE.report) return;
    const all = STATE.report.strategies || [];
    const nV2 = all.filter(isV2Discrete).length;
    const nApexDna = all.filter(isApexDna).length;
    const nOmni = all.filter(isOmniHyb).length;
    const nMacro = all.filter(isNonStockMacro).length;
    const nDna = all.filter(isAuditDna).length;
    const nOrig = all.filter(isOriginal).length;
    const nNet = all.filter(isInternet).length;
    const nSwarm = all.filter(isSwarm).length;
    const nPyr = all.filter(isPyramid).length;
    const bySym = (sym) => all.filter((s) => s.symbol === sym).length;
    const opts = [
      ["all", `ทั้งหมด (${all.length})`],
      ["v2_discrete", `v2.00 Discrete Apex (${nV2})`],
      ["apex_dna", `Apex-DNA Swap-Free (${nApexDna})`],
      ["omni_hyb", `Omni Multi-Engine (${nOmni})`],
      ["nonstock_macro", `FX+Energy ไร้หุ้น (${nMacro})`],
      ["audit_dna", `Multi-Asset DNA (${nDna})`],
      ["pyramid", `Pyramid เร่งกำไร (${nPyr})`],
      ["all_regime", `All-Regime ใหม่ (${nSwarm})`],
      ["original", `คิดค้นเอง L/S (${nOrig})`],
      ["internet", `งานวิจัยเน็ต (${nNet})`],
    ];
    ["MULTI", "BTCUSD", "ETHUSD", "USTEC", "XAUUSD", "NVDA", "USDJPY", "US500"].forEach((sym) => {
      const cnt = bySym(sym);
      if (cnt > 0) opts.push([sym, `${sym} (${cnt})`]);
    });
    wrap.innerHTML = opts
      .map(
        ([k, lbl]) =>
          `<button type="button" class="topic-chip${STATE.styleFilter === k ? " active" : ""}" data-mil-filter="${esc(k)}">${esc(lbl)}</button>`
      )
      .join("");
  }

  function tfChipHtml(tf) {
    const t = String(tf || "D1");
    const cls = t === "W1" ? "mil-tf-weekly" : (t === "D1" ? "mil-tf-daily" : "mil-tf-intraday");
    return `<span class="mil-tf-chip ${cls}">${esc(t)}</span>`;
  }

  function renderTfFilters() {
    const wrap = $("mil-tf-filters");
    if (!wrap || !STATE.report) return;
    const all = STATE.report.strategies || [];
    const byTf = (tf) => all.filter((s) => s.timeframe === tf).length;
    const tfs = ["M30", "H1", "H2", "H4", "D1", "W1"];
    const opts = [["all", `ทุก TF (${all.length})`]];
    tfs.forEach((tf) => {
      const cnt = byTf(tf);
      if (cnt > 0) opts.push([tf, `${tf} (${cnt})`]);
    });
    wrap.innerHTML = opts
      .map(
        ([k, lbl]) =>
          `<button type="button" class="topic-chip${STATE.tfFilter === k ? " active" : ""}" data-mil-tf="${esc(k)}">${esc(lbl)}</button>`
      )
      .join("");
  }

  function renderStrategyTable() {
    const tb = $("mil-strat-table");
    if (!tb || !STATE.report) return;
    const cap = getCapital();
    const tier = activeTier();
    const isHighOctane = Boolean(tier && tier.use_fast_vol);
    const list = STATE.report.strategies.filter((s) => {
      const okStyle =
        STATE.styleFilter === "all" ||
        (STATE.styleFilter === "v2_discrete" && s.origin === "v2_discrete_apex") ||
        (STATE.styleFilter === "apex_dna" && s.origin === "apex_swapfree_dna") ||
        (STATE.styleFilter === "omni_hyb" && s.origin === "omni_swapfree_hyb") ||
        (STATE.styleFilter === "nonstock_macro" && s.origin === "nonstock_macro_4p") ||
        (STATE.styleFilter === "audit_dna" && s.origin === "audit_dna_portfolio") ||
        (STATE.styleFilter === "pyramid" && s.origin === "pyramid_turbo") ||
        (STATE.styleFilter === "all_regime" && s.origin === "all_regime_swarm") ||
        (STATE.styleFilter === "original" && s.origin === "alphavault_original") ||
        (STATE.styleFilter === "internet" && s.origin === "internet_research") ||
        s.symbol === STATE.styleFilter;
      const okTf = STATE.tfFilter === "all" || s.timeframe === STATE.tfFilter;
      return okStyle && okTf;
    });
    const rows = list.length
      ? list
          .map((s) => {
            const m = getActiveMetrics(s, STATE.tierId);
            const finalUsd = cap * (m.final_mult || 1);
            const sel = s.id === STATE.stratId ? ' class="mil-row-active"' : "";
            const origTag = originBadgeHtml(s.origin, false);
            const v2Chip = s.is_v2_discrete
              ? '<span class="mil-v2-chip">v2.00 Ticket</span>'
              : "";
            const lsChip = s.allow_short
              ? '<span class="mil-ls-chip">L/S</span>'
              : '<span class="mil-ls-chip">Long</span>';
            const winTag = STATE.windowMode === "parity2018" && s.has_parity_2018 ? ` · ${s.exness_parity_start}+` : "";
            const riskVal = isHighOctane ? Number(m.mc_dyn_blowup_pct || 0) : Number(m.mc_ruin_prob_pct || 0);
            return (
              `<tr data-mil-strat="${esc(s.id)}"${sel}>` +
              `<td><strong>${esc(s.name)}</strong>${origTag}${v2Chip}${lsChip}<div class="mil-cell-sub">${esc(s.style)} · ${esc(s.name_th)}${esc(winTag)}</div></td>` +
              `<td><span class="badge badge-branch">${esc(s.symbol)}</span></td>` +
              `<td>${tfChipHtml(s.timeframe)}</td>` +
              `<td class="num text-emerald">${fmt(m.cagr_pct, 1, "%")}</td>` +
              `<td class="num">${fmtUsd(finalUsd)}<div class="mil-cell-sub">${fmt(m.final_mult, 1, "x")}</div></td>` +
              `<td class="num">${fmt(m.sharpe, 2)}</td>` +
              `<td class="num ${Number(m.oos_sharpe) >= 0.7 ? "text-emerald" : ""}">${fmt(m.oos_sharpe, 2)}</td>` +
              `<td class="num text-rose">${fmt(m.max_dd_pct, 1, "%")}</td>` +
              `<td class="num">${fmt(m.calmar, 2)}</td>` +
              `<td class="num">${fmt(m.profit_factor, 2)}</td>` +
              `<td class="num">${fmt(m.dsr_pct, 0, "%")}</td>` +
              `<td class="num">${fmt(isHighOctane ? m.mc_dyn_p95_dd_pct : m.mc_p95_dd_pct, 1, "%")}</td>` +
              `<td class="num ${riskVal === 0 ? "text-emerald" : "text-rose"}">${fmt(riskVal, 2, "%")}</td>` +
              `<td><span class="badge ${gradeCls(m.grade)}">${esc(m.grade)}</span></td>` +
              `</tr>`
            );
          })
          .join("")
      : '<tr><td colspan="14" style="padding:14px;color:#9ea3ae;text-align:center;">ไม่พบกลยุทธ์ที่ตรงทั้งคู่เทรดและ Timeframe นี้</td></tr>';
    const riskHead = isHighOctane ? "Blow-Up%" : "Ruin%";
    const p95Head = isHighOctane ? "Dyn P95 DD" : "MC P95 DD";
    tb.innerHTML =
      `<thead><tr>` +
      `<th>กลยุทธ์ที่ผ่านเกณฑ์ (คลิกเลือกดู Infographic &amp; โค้ด)</th>` +
      `<th>คู่เทรด</th><th>TF</th><th class="num">CAGR%</th><th class="num">ทุนปลายทาง</th>` +
      `<th class="num">SR</th><th class="num">OOS SR</th><th class="num">MaxDD%</th>` +
      `<th class="num">Calmar</th><th class="num">PF</th><th class="num">DSR%</th>` +
      `<th class="num">${p95Head}</th><th class="num">${riskHead}</th><th>Grade</th>` +
      `</tr></thead><tbody>${rows}</tbody>`;
  }

  function renderInfographicSvg(spec, tier) {
    const wrap = $("mil-infographic-wrap");
    if (!wrap || !spec || !tier) return;
    const steps = spec.infographic_steps || [];
    const m = getActiveMetrics(spec, tier.id);
    const [d1, d2, d3] = tier.dd_tiers.map((x) => `${(x * 100).toFixed(0)}%`);
    const [m1, m2, m3] = tier.dd_mults.map((x) => `${x.toFixed(2)}x`);
    const colors = ["#58b4eb", "#8c96e8", "#4cc38a", "#e5a93c"];
    const lsTag = `L ${fmt(m.long_exposure_pct, 0)}% / S ${fmt(m.short_exposure_pct, 0)}%`;
    const p18Obj = spec.tiers[tier.id] && spec.tiers[tier.id].parity_2018;
    const p18Meta = p18Obj && p18Obj.metrics
      ? ` · Exness MT5 2018+: CAGR ${fmt(p18Obj.metrics.cagr_pct, 1, "%")} · ${fmt(p18Obj.metrics.final_mult, 1, "x")} (${fmtUsd(getCapital() * p18Obj.metrics.final_mult)}) · MaxDD ${fmt(p18Obj.metrics.max_dd_pct, 1, "%")}`
      : "";

    const nodes = steps
      .map((st, idx) => {
        const x = 18 + idx * 238;
        const c = colors[idx % colors.length];
        const arrow =
          idx < steps.length - 1
            ? `<text x="${x + 224}" y="58" fill="#7b7d85" font-size="16" font-weight="500" text-anchor="middle">→</text>`
            : "";
        return (
          `<rect x="${x}" y="18" width="210" height="72" rx="8" fill="#17181c" stroke="${c}" stroke-opacity="0.55" stroke-width="1"/>` +
          `<text x="${x + 12}" y="38" fill="${c}" font-size="10.5" font-weight="600">${esc(st.stage)}</text>` +
          `<text x="${x + 12}" y="58" fill="#ededed" font-size="12.5" font-weight="600">${esc(st.title)}</text>` +
          `<text x="${x + 12}" y="76" fill="#9ea3ae" font-size="10.5">${esc(st.sub)}</text>` +
          arrow
        );
      })
      .join("");

    const ladder =
      `<rect x="18" y="106" width="924" height="58" rx="8" fill="#111215" stroke="#262932" stroke-width="1"/>` +
      `<text x="32" y="125" fill="#9ea3ae" font-size="10.5" font-weight="600">เกราะกันพอร์ตแตก 3 ระดับ (${esc(tier.label)} · ${esc(spec.symbol)} ${esc(spec.timeframe)} · ${lsTag} · MaxDD ${fmt(m.max_dd_pct, 1, "%")} · SL Hits ${m.sl_hits || 0} · Dyn Blow-Up ${fmt(m.mc_dyn_blowup_pct, 2, "%")} · MinEq ${fmt(m.min_equity_mult, 2, "x")})</text>` +
      `<rect x="32" y="135" width="210" height="20" rx="4" fill="#1a1b20" stroke="#4cc38a" stroke-opacity="0.5"/><text x="137" y="149" fill="#4cc38a" font-size="10" text-anchor="middle" font-weight="600">ปกติ 1.00x (Vol ${(tier.target_vol * 100).toFixed(0)}%)</text>` +
      `<rect x="254" y="135" width="210" height="20" rx="4" fill="#1a1b20" stroke="#e5a93c" stroke-opacity="0.5"/><text x="359" y="149" fill="#e5a93c" font-size="10" text-anchor="middle" font-weight="600">ขั้น 1: DD ${d1} → Lot ${m1}</text>` +
      `<rect x="476" y="135" width="210" height="20" rx="4" fill="#1a1b20" stroke="#f28b50" stroke-opacity="0.55"/><text x="581" y="149" fill="#f28b50" font-size="10" text-anchor="middle" font-weight="600">ขั้น 2: DD ${d2} → Lot ${m2}</text>` +
      `<rect x="698" y="135" width="230" height="20" rx="4" fill="#1a1b20" stroke="#e5484d" stroke-opacity="0.65"/><text x="813" y="149" fill="#e5484d" font-size="10" text-anchor="middle" font-weight="600">ขั้น 3: DD ${d3} → ${m3} · Cap ${tier.margin_cap_pct.toFixed(0)}%</text>`;

    const originBadge = originBadgeHtml(spec.origin, true);
    const v2HeadChip = spec.is_v2_discrete
      ? ' <span class="mil-v2-chip">v2.00 Ticket</span>'
      : "";
    const dnaLine = m.diversification_ratio != null
      ? ` · Div Ratio ${fmt(m.diversification_ratio, 2, "x")} · Avg Corr ${Number(m.avg_pairwise_corr || 0) >= 0 ? "+" : ""}${fmt(m.avg_pairwise_corr, 3)} · Equity R² ${fmt(m.equity_r2, 3)} · ปีบวก ${esc(m.positive_years_str || "-")} · Skew ${Number(m.daily_skew || 0) >= 0 ? "+" : ""}${fmt(m.daily_skew, 2)}`
      : "";
    wrap.innerHTML =
      `<div class="mil-detail-head">` +
      `<div>` +
      `<h4>Infographic กลไกกลยุทธ์: ${esc(spec.name)} (${esc(spec.symbol)}) ${tfChipHtml(spec.timeframe)} ${originBadge}${v2HeadChip}</h4>` +
      `<p class="panel-sub">${esc(spec.source_ref)} · ${esc(spec.contract_note)} · Spread ${fmt(spec.spread_bps, 1)} bps · ${esc(spec.data_range)} (${spec.bars} แท่ง)${dnaLine}${esc(p18Meta)}</p>` +
      `</div>` +
      `<span class="badge ${gradeCls(m.grade)}">${esc(m.grade)} · Score ${m.score}/100</span>` +
      `</div>` +
      `<div class="mob-scroll-x mil-svg-scroll">` +
      `<svg viewBox="0 0 960 178" class="mil-svg" role="img" aria-label="Strategy Architecture Infographic">` +
      `<rect x="2" y="2" width="956" height="174" rx="10" fill="#0c0d0f" stroke="#22242a" stroke-width="1"/>` +
      nodes + ladder +
      `</svg>` +
      `</div>` +
      `<div class="mil-rules-grid">` +
      `<div class="mil-rule-box"><div class="mil-rule-lbl">สรุปแนวคิด</div><p>${esc(spec.summary_th)}</p></div>` +
      `<div class="mil-rule-box"><div class="mil-rule-lbl">กติกาเข้า / ออกจริง (Shift 1)</div><p>${esc(spec.rules_th)}</p></div>` +
      `<div class="mil-rule-box"><div class="mil-rule-lbl text-emerald">จุดแข็ง</div><p>${esc(spec.strengths_th)}</p></div>` +
      `<div class="mil-rule-box"><div class="mil-rule-lbl text-rose">สภาวะเสี่ยงที่ต้องระวัง</div><p>${esc(spec.risks_th)}</p></div>` +
      `</div>`;
  }

  function renderCharts(spec) {
    if (!spec || !STATE.report) return;
    const activeTierObj = spec.tiers[STATE.tierId];
    if (!activeTierObj) return;

    // 1. 6-Tier Drawdown vs CAGR Compounding Frontier
    const chF = getChart("chart-mil-frontier");
    if (chF) {
      const tiers = STATE.report.tiers;
      const shortNames = {
        fortress: "Fortress",
        balanced: "Balanced",
        growth: "Growth",
        turbo: "Turbo",
        hyper: "Hyper",
        apex70: "Apex70",
      };
      const names = tiers.map((t) => shortNames[t.id] || t.id);
      const cagrs = tiers.map((t) => getActiveMetrics(spec, t.id).cagr_pct || 0);
      const mdds = tiers.map((t) => Math.abs(getActiveMetrics(spec, t.id).max_dd_pct || 0));
      chF.setOption({
        backgroundColor: "transparent",
        tooltip: { trigger: "axis", confine: true },
        legend: { top: 0, textStyle: { color: "#b7bcc6", fontSize: 11 } },
        grid: { left: 42, right: 42, top: 38, bottom: 28, containLabel: true },
        xAxis: { type: "category", data: names, axisLabel: { color: "#9ea3ae", fontSize: 10.5 } },
        yAxis: [
          { type: "value", name: "CAGR%", nameTextStyle: { color: "#4cc38a", fontSize: 10 }, axisLabel: { color: "#9ea3ae", fontSize: 10 }, splitLine: { lineStyle: { color: "#22242a" } } },
          { type: "value", name: "|MDD%|", nameTextStyle: { color: "#e5484d", fontSize: 10 }, axisLabel: { color: "#9ea3ae", fontSize: 10 }, splitLine: { show: false } },
        ],
        series: [
          { name: "CAGR %", type: "bar", data: cagrs, barMaxWidth: 28, itemStyle: { color: "#4cc38a", borderRadius: [4, 4, 0, 0] } },
          { name: "|MaxDD %|", type: "line", yAxisIndex: 1, data: mdds, smooth: false, symbolSize: 6, lineStyle: { color: "#e5484d", width: 2 }, itemStyle: { color: "#e5484d" } },
        ],
      }, true);
    }

    // 2. Equity Curve vs Buy & Hold (supports full history and Exness MT5 2018+ fresh-start curve)
    const chE = getChart("chart-mil-equity");
    const useP18Curve = STATE.windowMode === "parity2018" && activeTierObj.parity_2018 && activeTierObj.parity_2018.curves && spec.parity_base_curves;
    const eqSrc = useP18Curve ? activeTierObj.parity_2018.curves : activeTierObj.curves;
    if (chE && eqSrc) {
      const dates = useP18Curve ? spec.parity_base_curves.dates : (eqSrc.dates || (spec.base_curves && spec.base_curves.dates) || []);
      const bnhIdx = useP18Curve ? spec.parity_base_curves.bnh_idx : (eqSrc.bnh_idx || (spec.base_curves && spec.base_curves.bnh_idx) || []);
      const cap = getCapital();
      const eqUsd = eqSrc.equity_idx.map((v) => Number(((v / 100) * cap).toFixed(2)));
      const bnhUsd = bnhIdx.map((v) => Number(((v / 100) * cap).toFixed(2)));
      const winSuffix = useP18Curve ? " · 2018+" : "";
      chE.setOption({
        backgroundColor: "transparent",
        tooltip: { trigger: "axis", confine: true },
        legend: { top: 0, textStyle: { color: "#b7bcc6", fontSize: 11 } },
        grid: { left: 52, right: 16, top: 36, bottom: 28, containLabel: true },
        xAxis: { type: "category", data: dates, axisLabel: { color: "#9ea3ae", fontSize: 10 } },
        yAxis: {
          type: STATE.eqLog ? "log" : "value",
          logBase: 10,
          axisLabel: { color: "#9ea3ae", fontSize: 10, formatter: (v) => fmtUsd(v) },
          splitLine: { lineStyle: { color: "#22242a" } },
        },
        series: [
          { name: `${spec.name.split(" ")[0]} (${STATE.tierId}${winSuffix})`, type: "line", data: eqUsd, showSymbol: false, lineStyle: { color: "#58b4eb", width: 2 }, itemStyle: { color: "#58b4eb" } },
          { name: spec.is_multi_asset ? "Equal-Weight Basket B&H" : `Buy & Hold ${spec.symbol}`, type: "line", data: bnhUsd, showSymbol: false, lineStyle: { color: "#7b7d85", width: 1.5, type: "dashed" }, itemStyle: { color: "#7b7d85" } },
        ],
      }, true);
    }

    // 3. Yearly Returns %
    const chY = getChart("chart-mil-yearly");
    if (chY && activeTierObj.yearly) {
      const ys = activeTierObj.yearly;
      chY.setOption({
        backgroundColor: "transparent",
        tooltip: { trigger: "axis", confine: true },
        grid: { left: 42, right: 14, top: 20, bottom: 28, containLabel: true },
        xAxis: { type: "category", data: ys.map((x) => x.year), axisLabel: { color: "#9ea3ae", fontSize: 10 } },
        yAxis: { type: "value", axisLabel: { color: "#9ea3ae", fontSize: 10, formatter: "{value}%" }, splitLine: { lineStyle: { color: "#22242a" } } },
        series: [
          {
            name: "Yearly %",
            type: "bar",
            data: ys.map((x) => ({
              value: x.ret_pct,
              itemStyle: { color: x.ret_pct >= 0 ? "#4cc38a" : "#e5484d", borderRadius: x.ret_pct >= 0 ? [3, 3, 0, 0] : [0, 0, 3, 3] },
            })),
          },
        ],
      }, true);
    }
  }

  function renderScorecard(spec) {
    const wrap = $("mil-scorecard-wrap");
    if (!wrap || !spec) return;
    const m = getActiveMetrics(spec, STATE.tierId);
    const p18Obj = spec.tiers[STATE.tierId] && spec.tiers[STATE.tierId].parity_2018;
    const p18Val = p18Obj && p18Obj.metrics
      ? `${fmtUsd(getCapital() * p18Obj.metrics.final_mult)} (${fmt(p18Obj.metrics.final_mult, 1, "x")}) · CAGR ${fmt(p18Obj.metrics.cagr_pct, 1, "%")} · DD ${fmt(p18Obj.metrics.max_dd_pct, 1, "%")}`
      : "ข้อมูลจริงเริ่มหลัง 2018-02-14";
    const groups = [
      {
        title: "ผลตอบแทน & ความคุ้มค่า",
        items: [
          { lbl: "CAGR", val: fmt(m.cagr_pct, 2, "%"), ok: m.cagr_pct >= 8, warn: m.cagr_pct >= 4, term: "cagr" },
          { lbl: "Final Multiple", val: fmt(m.final_mult, 2, "x"), ok: m.final_mult >= 4, warn: m.final_mult >= 2, term: "cagr" },
          { lbl: "Sharpe Ratio", val: fmt(m.sharpe, 2), ok: m.sharpe >= 0.8, warn: m.sharpe >= 0.6, term: "sharpe" },
          { lbl: "Sortino Ratio", val: fmt(m.sortino, 2), ok: m.sortino >= 1.1, warn: m.sortino >= 0.8, term: "sortino" },
          { lbl: "Calmar Ratio", val: fmt(m.calmar, 2), ok: m.calmar >= 0.6, warn: m.calmar >= 0.35, term: "calmar" },
          { lbl: "Omega / Gain-to-Pain", val: `${fmt(m.omega_ratio, 2)} / ${fmt(m.gain_to_pain, 2)}`, ok: m.omega_ratio >= 1.2, warn: m.omega_ratio >= 1.05, term: "omega_ratio" },
        ],
      },
      {
        title: "Drawdown & Tail Risk",
        items: [
          { lbl: "Max Drawdown", val: fmt(m.max_dd_pct, 2, "%"), ok: Math.abs(m.max_dd_pct) <= 25, warn: Math.abs(m.max_dd_pct) <= 38, term: "max_dd" },
          { lbl: "Ulcer Index", val: fmt(m.ulcer_index_pct, 2, "%"), ok: m.ulcer_index_pct <= 10, warn: m.ulcer_index_pct <= 16, term: "ulcer_index" },
          { lbl: "Martin Ratio", val: fmt(m.martin_ratio, 2), ok: m.martin_ratio >= 1.5, warn: m.martin_ratio >= 0.8, term: "martin_ratio" },
          { lbl: "Recovery Factor", val: fmt(m.recovery_factor, 2), ok: m.recovery_factor >= 4, warn: m.recovery_factor >= 2, term: "recovery_factor" },
          { lbl: "Max Underwater Days", val: `${m.max_underwater_days} วัน`, ok: m.max_underwater_days <= 450, warn: m.max_underwater_days <= 800, term: "underwater_days" },
          { lbl: "VaR 95% / CVaR 95%", val: `${fmt(m.var_95_daily_pct, 2, "%")} / ${fmt(m.cvar_95_daily_pct, 2, "%")}`, ok: Math.abs(m.cvar_95_daily_pct) <= 3.5, warn: Math.abs(m.cvar_95_daily_pct) <= 5.5, term: "cvar_es" },
        ],
      },
      {
        title: "คุณภาพไม้เทรด & ความไว",
        items: [
          { lbl: "Tail Ratio / Skew / Kurt", val: `${fmt(m.tail_ratio, 2)} / ${fmt(m.skewness, 2)} / ${fmt(m.excess_kurtosis, 1)}`, ok: m.tail_ratio >= 1.0, warn: m.tail_ratio >= 0.85, term: "tail_ratio" },
          { lbl: "Total Trades / Exposure", val: `${m.trades} ไม้ (${fmt(m.exposure_pct, 1, "%")})`, ok: m.trades >= 40, warn: m.trades >= 25, term: "ea_tester" },
          { lbl: "Protective SL Hits", val: `${m.sl_hits || 0} ครั้ง`, ok: true, warn: true, term: "ea_tester" },
          { lbl: "Win Rate / Payoff", val: `${fmt(m.win_rate_pct, 1, "%")} / ${fmt(m.payoff_ratio, 2)}`, ok: m.payoff_ratio >= 1.4, warn: m.payoff_ratio >= 1.0, term: "payoff_ratio" },
          { lbl: "Profit Factor", val: fmt(m.profit_factor, 2), ok: m.profit_factor >= 1.5, warn: m.profit_factor >= 1.2, term: "profit_factor" },
          { lbl: "Expectancy / SQN", val: `${fmt(m.expectancy_pct, 2, "%")} / ${fmt(m.sqn, 2)}`, ok: m.sqn >= 2.0, warn: m.sqn >= 1.4, term: "sqn" },
          { lbl: "Half-Kelly Cap", val: fmt(m.half_kelly_pct, 1, "%"), ok: m.half_kelly_pct > 5, warn: m.half_kelly_pct > 0, term: "kelly" },
          { lbl: "Long / Short (Exp · PnL)", val: `L ${fmt(m.long_exposure_pct, 0)}% (${m.long_pnl_pct >= 0 ? "+" : ""}${fmt(m.long_pnl_pct, 0)}%) / S ${fmt(m.short_exposure_pct, 0)}% (${m.short_pnl_pct >= 0 ? "+" : ""}${fmt(m.short_pnl_pct, 0)}%)`, ok: m.long_pnl_pct > 0 && (!spec.allow_short || m.short_pnl_pct >= 0), warn: m.long_pnl_pct > 0, term: "ea_tester" },
        ],
      },
      {
        title: "กัน Overfit & Ruin Audit",
        items: [
          { lbl: `IS → OOS Sharpe (${spec.oos_label || "2020+"})`, val: `${fmt(m.is_sharpe, 2)} → ${fmt(m.oos_sharpe, 2)}`, ok: m.oos_sharpe >= 0.7, warn: m.oos_sharpe >= 0.4, term: "is_oos" },
          { lbl: "WFE (Efficiency)", val: fmt(m.wfe_pct, 1, "%"), ok: m.wfe_pct >= 60, warn: m.wfe_pct >= 40, term: "wfa_wfe" },
          { lbl: `PSR / DSR (N=${(STATE.report && STATE.report.total_tested) || 56})`, val: `${fmt(m.psr_pct, 1, "%")} / ${fmt(m.dsr_pct, 1, "%")}`, ok: m.dsr_pct >= 50, warn: m.psr_pct >= 90, term: "dsr_psr" },
          { lbl: "2x Cost Stress SR / PF", val: `${fmt(m.double_cost_sharpe, 2)} / ${fmt(m.double_cost_pf, 2)}`, ok: m.double_cost_sharpe >= 0.6, warn: m.double_cost_sharpe >= 0.35, term: "cost_drag" },
          { lbl: "MC P50 / P95 / P99 DD", val: `${fmt(m.mc_p50_dd_pct, 1)}% / ${fmt(m.mc_p95_dd_pct, 1)}% / ${fmt(m.mc_p99_dd_pct, 1)}%`, ok: Math.abs(m.mc_p95_dd_pct) <= 45, warn: Math.abs(m.mc_p95_dd_pct) <= 75, term: "monte_carlo" },
          { lbl: "Static Ruin / Min Margin", val: `${fmt(m.mc_ruin_prob_pct, 2, "%")} / ${fmt(m.min_margin_level_pct, 0, "%")}`, ok: m.mc_ruin_prob_pct === 0, warn: m.mc_ruin_prob_pct < 0.5, term: "lev_margin_so" },
          { lbl: "Dyn Blow-Up / MinEq / WDay", val: `${fmt(m.mc_dyn_blowup_pct, 2, "%")} / ${fmt(m.min_equity_mult, 2, "x")} / ${fmt(m.worst_day_pct, 1, "%")}`, ok: m.mc_dyn_blowup_pct === 0 && m.min_equity_mult >= 0.25, warn: m.mc_dyn_blowup_pct < 1.0, term: "monte_carlo" },
          { lbl: "Exness MT5 Parity (2018+)", val: p18Val, ok: p18Obj ? p18Obj.metrics.final_mult >= 2 : true, warn: true, term: "ea_tester" },
        ],
      },
    ];
    if (m.diversification_ratio != null) {
      groups.push({
        title: "Audit-DNA Portfolio Synergy (Multi-Asset)",
        items: [
          { lbl: "Diversification Ratio", val: fmt(m.diversification_ratio, 2, "x"), ok: m.diversification_ratio >= 1.45, warn: m.diversification_ratio >= 1.25, term: "dna_div_ratio" },
          { lbl: "Avg Pairwise Corr", val: `${Number(m.avg_pairwise_corr || 0) >= 0 ? "+" : ""}${fmt(m.avg_pairwise_corr, 3)}`, ok: Math.abs(Number(m.avg_pairwise_corr || 0)) <= 0.15, warn: Math.abs(Number(m.avg_pairwise_corr || 0)) <= 0.30, term: "dna_pairwise_corr" },
          { lbl: "Log-Equity R²", val: fmt(m.equity_r2, 3), ok: m.equity_r2 >= 0.92, warn: m.equity_r2 >= 0.80, term: "dna_equity_r2" },
          { lbl: "Winning Years", val: m.positive_years_str || "-", ok: true, warn: true, term: "dna_shared_equity" },
          { lbl: "Daily Return Skew", val: `${Number(m.daily_skew || 0) >= 0 ? "+" : ""}${fmt(m.daily_skew, 2)}`, ok: Number(m.daily_skew || 0) >= 0.0, warn: Number(m.daily_skew || 0) >= -0.35, term: "tail_ratio" },
          { lbl: `Sleeves (${m.sleeve_count || 0} ขา)`, val: (m.sleeves_list || []).join(" + "), ok: true, warn: true, term: "dna_resolve_symbol" },
        ],
      });
    }

    wrap.innerHTML = groups
      .map(
        (g) =>
          `<div class="mil-sc-group">` +
          `<div class="mil-sc-title">${esc(g.title)}</div>` +
          g.items
            .map(
              (it) =>
                `<div class="mil-sc-row">` +
                `<button type="button" class="mil-sc-link" data-sg-term="${esc(it.term)}">${esc(it.lbl)}</button>` +
                `<span class="mil-sc-val num">${esc(it.val)}</span>` +
                `${statusBadge(it.ok, it.warn)}` +
                `</div>`
            )
            .join("") +
          `</div>`
      )
      .join("");
  }

  function renderRejects() {
    const tb = $("mil-reject-table");
    if (!tb || !STATE.report) return;
    const rows = (STATE.report.rejected || [])
      .map(
        (r) =>
          `<tr>` +
          `<td><strong>${esc(r.name)}</strong><div class="mil-cell-sub">${esc(r.source_ref)}</div></td>` +
          `<td><span class="badge badge-branch">${esc(r.symbol)}</span> ${tfChipHtml(r.timeframe)}</td>` +
          `<td class="num">${fmt(r.cagr_pct, 1, "%")}</td>` +
          `<td class="num">${fmt(r.sharpe, 2)}</td>` +
          `<td class="num text-rose">${fmt(r.oos_sharpe, 2)}</td>` +
          `<td class="num text-rose">${fmt(r.max_dd_pct, 1, "%")}</td>` +
          `<td class="num">${r.trades}</td>` +
          `<td class="mil-reject-reason">${esc(r.reason_th)}</td>` +
          `</tr>`
      )
      .join("");
    tb.innerHTML =
      `<thead><tr><th>กลยุทธ์ที่คัดตก (Anti-Survivorship)</th><th>คู่เทรด</th><th class="num">CAGR%</th><th class="num">SR</th><th class="num">OOS SR</th><th class="num">MDD%</th><th class="num">ไม้</th><th>เหตุผลที่ไม่ผ่านเกณฑ์</th></tr></thead>` +
      `<tbody>${rows}</tbody>`;
  }

  async function fetchActiveCode() {
    const spec = activeStrategy();
    if (!spec) return;
    const p = getAcctParams();
    const qs = new URLSearchParams({
      strategy: spec.id,
      tier: STATE.tierId,
      capital: String(p.capital),
      account_type: p.account_type,
      leverage: String(p.leverage),
      swap_free: String(p.swap_free),
      magic: String(p.magic),
      kind: STATE.codeKind,
    });
    const url = `/api/mt5-internet-lab/download?${qs.toString()}`;
    const fname = `AlphaVault_IL_${spec.id}_${STATE.tierId}.${STATE.codeKind}`;
    STATE.codeFile = fname;
    const fnEl = $("mil-code-filename");
    if (fnEl) fnEl.textContent = fname;
    const out = $("mil-code-output");
    if (out) out.textContent = "// กำลังสร้างโค้ด MQL5 ตามพารามิเตอร์ที่เลือก...";
    try {
      const r = await fetch(url, { cache: "no-store" });
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      STATE.codeText = await r.text();
      if (out) out.textContent = STATE.codeText;
    } catch (e) {
      if (out) out.textContent = `// โหลดโค้ดไม่สำเร็จ: ${e.message}`;
    }
  }

  function downloadFile(kind) {
    const spec = activeStrategy();
    if (!spec) return;
    const p = getAcctParams();
    const qs = new URLSearchParams({
      strategy: spec.id,
      tier: STATE.tierId,
      capital: String(p.capital),
      account_type: p.account_type,
      leverage: String(p.leverage),
      swap_free: String(p.swap_free),
      magic: String(p.magic),
      kind,
    });
    const a = document.createElement("a");
    a.href = `/api/mt5-internet-lab/download?${qs.toString()}`;
    a.download = `AlphaVault_IL_${spec.id}_${STATE.tierId}.${kind}`;
    document.body.appendChild(a);
    a.click();
    a.remove();
  }

  function syncDynamicCounts() {
    if (!STATE.report) return;
    const all = STATE.report.strategies || [];
    const nV2 =
      STATE.report.total_v2_discrete != null
        ? Number(STATE.report.total_v2_discrete)
        : all.filter(isV2Discrete).length;
    const nApexDna =
      STATE.report.total_apex_dna != null
        ? Number(STATE.report.total_apex_dna)
        : all.filter(isApexDna).length;
    const nOmni =
      STATE.report.total_omni_hyb != null
        ? Number(STATE.report.total_omni_hyb)
        : all.filter(isOmniHyb).length;
    const nMacro =
      STATE.report.total_nonstock_macro != null
        ? Number(STATE.report.total_nonstock_macro)
        : all.filter(isNonStockMacro).length;
    const nDna =
      STATE.report.total_audit_dna != null
        ? Number(STATE.report.total_audit_dna)
        : all.filter(isAuditDna).length;
    const nPyr =
      STATE.report.total_pyramid != null
        ? Number(STATE.report.total_pyramid)
        : all.filter(isPyramid).length;
    const nSwarm =
      STATE.report.total_all_regime != null
        ? Number(STATE.report.total_all_regime)
        : all.filter(isSwarm).length;
    const nOrig =
      STATE.report.total_original != null
        ? Number(STATE.report.total_original)
        : all.filter(isOriginal).length;
    const nNet =
      STATE.report.total_internet != null
        ? Number(STATE.report.total_internet)
        : all.filter(isInternet).length;
    const nPassed =
      STATE.report.total_passed != null
        ? Number(STATE.report.total_passed)
        : all.length;
    const nRejected =
      STATE.report.total_rejected != null
        ? Number(STATE.report.total_rejected)
        : ((STATE.report.rejected || []).length);
    const nTiers = (STATE.report.tiers && STATE.report.tiers.length) || 6;

    const badgeParts = [
      nNet > 0 ? `${nNet} เน็ต` : "",
      nOrig > 0 ? `${nOrig} คิดค้นเอง` : "",
      nSwarm > 0 ? `${nSwarm} All-Regime` : "",
      nPyr > 0 ? `${nPyr} Pyramid` : "",
      nDna > 0 ? `${nDna} Multi-Asset DNA` : "",
      nMacro > 0 ? `${nMacro} FX+Energy ไร้หุ้น` : "",
      nOmni > 0 ? `${nOmni} Omni Multi-Engine` : "",
      nApexDna > 0 ? `${nApexDna} Apex-DNA Swap-Free` : "",
      nV2 > 0 ? `${nV2} v2.00 Discrete Apex` : "",
    ].filter(Boolean);
    const subParts = [
      nNet > 0 ? `${nNet} สูตรงานวิจัยสากล` : "",
      nOrig > 0 ? `${nOrig} สูตร AlphaVault L/S` : "",
      nSwarm > 0 ? `${nSwarm} สูตร All-Regime Multi-Engine Suite` : "",
      nPyr > 0 ? `${nPyr} สูตร Pyramid Accelerators` : "",
      nDna > 0 ? `${nDna} สูตร Audit-DNA Multi-Asset & New-Asset` : "",
      nMacro > 0 ? `${nMacro} สูตร Non-Stock 4-Pillar FX+Energy Macro` : "",
      nOmni > 0 ? `${nOmni} สูตร Omni Multi-Engine Swap-Free Hybrids` : "",
      nApexDna > 0 ? `${nApexDna} สูตร Apex-DNA Swap-Free` : "",
      nV2 > 0 ? `${nV2} สูตร v2.00 Discrete Multi-Ticket Apex` : "",
    ].filter(Boolean);

    const badge = $("mil-status-badge");
    if (badge) {
      const breakdown = badgeParts.length ? ` (${badgeParts.join(" + ")})` : "";
      badge.textContent = `${nPassed} ผ่าน${breakdown} / ${nRejected} คัดตก · ข้อมูล ${STATE.report.as_of_date}`;
    }
    const panelTitle = $("mil-panel-title");
    if (panelTitle) {
      const titleSuffix = nV2 > 0 ? "Apex-DNA & v2.00 Discrete Multi-Ticket" : (nApexDna > 0 ? "Omni & Apex-DNA Swap-Free" : (nOmni > 0 ? "FX+Energy Macro & Omni Multi-Engine" : (nMacro > 0 ? "Multi-Asset DNA & FX+Energy Macro" : (nDna > 0 ? "All-Regime, Pyramid & Multi-Asset DNA" : (nPyr > 0 ? "All-Regime & Pyramid Suite" : "All-Regime Suite")))));
      panelTitle.textContent = `โรงงานวิจัยและคิดค้นบอท MT5 หลาย Timeframe, ${titleSuffix} (${nPassed} กลยุทธ์ × ${nTiers} ระดับ Drawdown)`;
    }
    const panelSub = $("mil-panel-sub");
    if (panelSub) {
      panelSub.textContent = `รวม ${subParts.join(" + ")} ครอบคลุม 6 Timeframe (M30, H1, H2, H4, D1, W1) + ${nRejected} สูตรคัดตก จำลองแบบ MT5 Parity (v1.50 Open→Open / v2.00 Discrete Ticket ไร้ PartialClose churn, bps spread guard) พร้อม Infographic SVG และโค้ด MQL5`;
    }
    const tableTitle = $("mil-table-title");
    if (tableTitle) {
      tableTitle.textContent = `ตารางเปรียบเทียบทั้ง ${nPassed} กลยุทธ์ที่ผ่านเกณฑ์ (คลิกแถวเพื่อดู Infographic + กราฟ + โค้ด)`;
    }
    const rejectTitle = $("mil-reject-title");
    if (rejectTitle) {
      rejectTitle.textContent = `กลยุทธ์ดัง Intraday และกับดักข้อมูลที่คัดตก (${nRejected} รายการ: เพื่อความโปร่งใสไม่หลอกด้วย Survivorship Bias)`;
    }
    const jumpPill = document.querySelector('.factory-jump-pill[data-jump="#mt5-internet-lab-panel"]');
    if (jumpPill) {
      jumpPill.textContent = `วิจัยบอท MT5 ใหม่ (${nPassed}×${nTiers} DD)`;
    }
    const jumpBtn = $("btn-jump-mil");
    if (jumpBtn) {
      jumpBtn.textContent = `วิจัยบอท MT5 ใหม่ (${nPassed} สูตร MTF × ${nTiers} DD) →`;
    }
  }

  function renderAll() {
    if (!STATE.report) return;
    syncDynamicCounts();
    renderWindowToggle();
    renderTierCards();
    renderStyleFilters();
    renderTfFilters();
    renderStrategyTable();
    const spec = activeStrategy();
    const tier = activeTier();
    renderInfographicSvg(spec, tier);
    renderScorecard(spec);
    renderRejects();
    requestAnimationFrame(() => renderCharts(spec));
  }

  function bindEvents() {
    const panel = $("mt5-internet-lab-panel");
    if (!panel) return;

    panel.addEventListener("click", (e) => {
      const winBtn = e.target.closest("[data-mil-win]");
      if (winBtn) {
        STATE.windowMode = winBtn.dataset.milWin === "parity2018" ? "parity2018" : "full";
        renderAll();
        return;
      }
      const tierBtn = e.target.closest("[data-mil-tier]");
      if (tierBtn) {
        STATE.tierId = tierBtn.dataset.milTier;
        renderAll();
        fetchActiveCode();
        return;
      }
      const fltBtn = e.target.closest("[data-mil-filter]");
      if (fltBtn) {
        STATE.styleFilter = fltBtn.dataset.milFilter;
        renderStyleFilters();
        renderStrategyTable();
        return;
      }
      const tfBtn = e.target.closest("[data-mil-tf]");
      if (tfBtn) {
        STATE.tfFilter = tfBtn.dataset.milTf;
        renderTfFilters();
        renderStrategyTable();
        return;
      }
      const row = e.target.closest("tr[data-mil-strat]");
      if (row) {
        STATE.stratId = row.dataset.milStrat;
        renderAll();
        fetchActiveCode();
        return;
      }
      const ctab = e.target.closest("[data-mil-ctab]");
      if (ctab) {
        STATE.codeKind = ctab.dataset.milCtab;
        panel.querySelectorAll("[data-mil-ctab]").forEach((b) => b.classList.toggle("active", b === ctab));
        fetchActiveCode();
        return;
      }
      const logBtn = e.target.closest("[data-mil-scale]");
      if (logBtn) {
        STATE.eqLog = logBtn.dataset.milScale === "log";
        panel.querySelectorAll("[data-mil-scale]").forEach((b) => b.classList.toggle("active", b === logBtn));
        renderCharts(activeStrategy());
      }
    });

    ["mil-capital", "mil-account-type", "mil-leverage", "mil-swap-mode", "mil-magic"].forEach((id) => {
      $(id)?.addEventListener("change", () => {
        renderStrategyTable();
        renderCharts(activeStrategy());
        fetchActiveCode();
      });
    });

    $("btn-mil-refresh-code")?.addEventListener("click", () => {
      renderStrategyTable();
      renderCharts(activeStrategy());
      fetchActiveCode();
    });

    $("btn-mil-copy-code")?.addEventListener("click", async () => {
      if (!STATE.codeText) return;
      try {
        await navigator.clipboard.writeText(STATE.codeText);
        if (typeof window.showToast === "function") window.showToast(`คัดลอกโค้ด ${STATE.codeFile} แล้ว`, 2200);
      } catch (_) {}
    });

    $("btn-mil-dl-mq5")?.addEventListener("click", () => downloadFile("mq5"));
    $("btn-mil-dl-set")?.addEventListener("click", () => downloadFile("set"));

    $("btn-jump-mil")?.addEventListener("click", () => {
      $("mt5-internet-lab-panel")?.scrollIntoView({ behavior: "smooth", block: "start" });
      loadReport(false);
    });

    // Lazy load when Quant Factory view opens
    document.querySelector('.nav-tab[data-view="factory"]')?.addEventListener("click", () => {
      setTimeout(() => loadReport(false), 120);
    });
    document.querySelector('.factory-jump-pill[data-jump="#mt5-internet-lab-panel"]')?.addEventListener("click", () => {
      loadReport(false);
    });
    if ($("view-factory")?.classList.contains("active")) {
      loadReport(false);
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bindEvents);
  } else {
    bindEvents();
  }
})();
