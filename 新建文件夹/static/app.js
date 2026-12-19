const $ = (id) => document.getElementById(id);

function resolveCurrentUserId() {
  const value = Number(new URLSearchParams(window.location.search).get("user_id"));
  return Number.isInteger(value) && value > 0 ? value : 1;
}

const CURRENT_USER_ID = resolveCurrentUserId();

const state = {
  meta: null,
  module: "financials",
  paywallKind: "financials",
  fin: {
    metrics: new Set(), companies: new Set(), companyList: [],
    unlockKey: null, unlockedScope: null,
    isAdmin: false, locked: false, totalRows: 0, balance: 0,
    unlockPrice: 50, lastData: null,
  },
  price: {
    metrics: new Set(), companies: new Set(), companyList: [], page: 1, pageSize: 50,
    chartMode: "both", chartMeta: null, unlockKey: null,
    unlockedScope: null, isAdmin: false, locked: false,
    totalRows: 0, balance: 0, unlockPrice: 50, lastData: null,
  },
};

const DEFAULT_FIN = ["revenue", "operating_profit", "profit_before_tax", "net_income",
  "total_assets", "total_equity", "roe", "roa"];
const DEFAULT_WEEKLY = ["close", "volume", "weekly_return"];

function escapeHtml(s) {
  return String(s ?? "").replace(/[&<>"']/g, (m) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[m]));
}

async function init() {
  const res = await fetch("/api/meta");
  state.meta = await res.json();

  fillIndexOptions("indexSelect", false);
  fillIndexOptions("priceIndexSelect", true);
  fillPriceCompanyOptions();
  renderSourceLinks();
  applyIndex(false);
  fillYears("priceYearFrom", "priceYearTo", state.meta.weekly_years);

  state.fin.metrics = new Set(state.meta.fin_default || DEFAULT_FIN);
  state.price.metrics = new Set(state.meta.weekly_default || DEFAULT_WEEKLY);

  renderMetricGroups("metricGroups", state.meta.fin_metrics, state.fin.metrics);
  renderMetricGroups("priceMetricGroups", state.meta.weekly_metrics, state.price.metrics);
  attachMetricEvents("metricGroups", state.fin.metrics);
  attachMetricEvents("priceMetricGroups", state.price.metrics);

  document.querySelectorAll(".nav-subitem[data-module]").forEach((btn) => {
    btn.addEventListener("click", () => switchModule(btn.dataset.module));
  });
  document.querySelectorAll(".nav-group-head").forEach((btn) => {
    btn.addEventListener("click", () => {
      const group = btn.closest(".nav-group");
      const open = group.classList.toggle("open");
      btn.setAttribute("aria-expanded", String(open));
    });
  });
  document.querySelectorAll("[data-placeholder]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const label = btn.dataset.placeholder || "该领域";
      if (typeof showToast === "function") showToast(`${label} 暂未接入数据`);
    });
  });

  $("runBtn").addEventListener("click", () => runFinancialQuery());
  $("indexSelect").addEventListener("change", () => applyIndex(true));
  $("companyTrigger").addEventListener("click", (event) => {
    event.stopPropagation();
    const menu = $("companyMenu");
    const hidden = menu.classList.toggle("hidden");
    $("companyTrigger").setAttribute("aria-expanded", String(!hidden));
  });
  $("companyAll").addEventListener("change", (event) => {
    if (event.target.checked) {
      state.fin.companies.clear();
      renderCompanyOptions();
      updateCompanyLabel();
    } else if (!state.fin.companies.size) {
      event.target.checked = true;
    }
  });
  $("companyOptions").addEventListener("change", (event) => {
    const checkbox = event.target.closest('input[type="checkbox"]');
    if (!checkbox) return;
    const id = Number(checkbox.value);
    if (checkbox.checked) state.fin.companies.add(id); else state.fin.companies.delete(id);
    $("companyAll").checked = state.fin.companies.size === 0;
    updateCompanyLabel();
  });
  $("companySearch").addEventListener("input", renderCompanyOptions);
  $("companyClear").addEventListener("click", () => {
    state.fin.companies.clear();
    renderCompanyOptions();
    updateCompanyLabel();
  });
  $("companyDone").addEventListener("click", () => {
    $("companyMenu").classList.add("hidden");
    $("companyTrigger").setAttribute("aria-expanded", "false");
    runFinancialQuery();
  });
  document.addEventListener("click", (event) => {
    if (!$("companyMulti").contains(event.target)) {
      $("companyMenu").classList.add("hidden");
      $("companyTrigger").setAttribute("aria-expanded", "false");
    }
    if (!$("priceCompanyMulti").contains(event.target)) {
      $("priceCompanyMenu").classList.add("hidden");
      $("priceCompanyTrigger").setAttribute("aria-expanded", "false");
    }
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      $("companyMenu").classList.add("hidden");
      $("companyTrigger").setAttribute("aria-expanded", "false");
      $("priceCompanyMenu").classList.add("hidden");
      $("priceCompanyTrigger").setAttribute("aria-expanded", "false");
    }
  });
  $("resetBtn").addEventListener("click", resetFinancial);
  $("exportBtn").addEventListener("click", () => exportCsv("financials"));
  $("selectAll").addEventListener("click", () => {
    selectAll(state.fin.metrics, state.meta.fin_metrics, "metricGroups");
  });
  $("clearAll").addEventListener("click", () => {
    clearAll(state.fin.metrics, "metricGroups");
  });

  $("priceCompanyTrigger").addEventListener("click", (event) => {
    event.stopPropagation();
    const menu = $("priceCompanyMenu");
    const hidden = menu.classList.toggle("hidden");
    $("priceCompanyTrigger").setAttribute("aria-expanded", String(!hidden));
  });
  $("priceCompanyOptions").addEventListener("change", (event) => {
    const checkbox = event.target.closest('input[type="checkbox"]');
    if (!checkbox) return;
    const id = Number(checkbox.value);
    if (checkbox.checked) {
      if (state.price.companies.size >= 3) {
        checkbox.checked = false;
        if (typeof showToast === "function") showToast("股价行情最多选择 3 家公司");
        return;
      }
      state.price.companies.add(id);
    } else if (state.price.companies.size <= 1) {
      checkbox.checked = true;
      if (typeof showToast === "function") showToast("股价行情至少选择 1 家公司");
      return;
    } else {
      state.price.companies.delete(id);
    }
    updatePriceCompanyLabel();
  });
  $("priceCompanySearch").addEventListener("input", renderPriceCompanyOptions);
  $("priceCompanyClear").addEventListener("click", () => {
    const preferred = state.price.companyList.find((c) => Number(c.id) === 1) || state.price.companyList[0];
    state.price.companies = new Set(preferred ? [Number(preferred.id)] : []);
    renderPriceCompanyOptions();
    updatePriceCompanyLabel();
  });
  $("priceCompanyDone").addEventListener("click", () => {
    $("priceCompanyMenu").classList.add("hidden");
    $("priceCompanyTrigger").setAttribute("aria-expanded", "false");
    state.price.page = 1;
    runPriceQuery();
  });

  $("priceIndexSelect").addEventListener("change", () => {
    fillPriceCompanyOptions();
    state.price.page = 1;
    runPriceQuery();
  });
  $("priceRunBtn").addEventListener("click", () => { state.price.page = 1; runPriceQuery(); });
  $("priceResetBtn").addEventListener("click", resetPrice);
  $("priceExportBtn").addEventListener("click", () => exportCsv("prices"));
  $("priceSelectAll").addEventListener("click", () => {
    selectAll(state.price.metrics, state.meta.weekly_metrics, "priceMetricGroups");
  });
  $("priceClearAll").addEventListener("click", () => {
    clearAll(state.price.metrics, "priceMetricGroups");
  });
  $("pricePageSize").addEventListener("change", (e) => {
    state.price.pageSize = Number(e.target.value) || 50;
    state.price.page = 1;
    runPriceQuery();
  });
  $("priceChartLegend").addEventListener("click", (event) => {
    const btn = event.target.closest("[data-chart-series]");
    if (btn) setPriceChartMode(btn.dataset.chartSeries);
  });
  $("priceChartDownloadPng").addEventListener("click", downloadPriceChartPng);
  $("priceChartDownloadSvg").addEventListener("click", downloadPriceChartSvg);

  $("paywallClose").addEventListener("click", closePaywall);
  $("paywallCancel").addEventListener("click", closePaywall);
  $("paywallPay").addEventListener("click", paywallPay);
  $("paywallModal").addEventListener("click", (e) => {
    if (e.target.id === "paywallModal") closePaywall();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closePaywall();
  });

  await Promise.all([runFinancialQuery(), runPriceQuery()]);
  switchModule("financials");
}

function fillIndexOptions(indexId, includeAll = true) {
  const all = includeAll ? `<option value="all">全部指数</option>` : "";
  $(indexId).innerHTML = all +
    state.meta.indexes.map((x) => `<option value="${escapeHtml(x)}">${escapeHtml(x)}</option>`).join("");
  if (!includeAll) $(indexId).value = "FTSE 250";
}

function renderSourceLinks() {
  const links = (state.meta.sources || []).map((s) =>
    `<a href="${escapeHtml(s.url)}" target="_blank" rel="noreferrer" title="${escapeHtml(s.note || "")}">${escapeHtml(s.label)}</a>`
  ).join(`<span class="source-dot">·</span>`);
  $("sourceLinks").innerHTML = links || "—";
}

function fillFinancialCompanies(key) {
  const list = key === "all" ? state.meta.companies : (state.meta.companies_by_index[key] || []);
  state.fin.companyList = list;
  state.fin.companies = new Set();
  $("companyAll").checked = true;
  $("companySearch").value = "";
  renderCompanyOptions();
  updateCompanyLabel();
  $("companyMenu").classList.add("hidden");
  $("companyTrigger").setAttribute("aria-expanded", "false");
}

function renderCompanyOptions() {
  const query = ($("companySearch").value || "").trim().toLowerCase();
  const list = state.fin.companyList.filter((c) => !query || String(c.name || "").toLowerCase().includes(query));
  $("companyOptions").innerHTML = list.map((c) => `
    <label class="multi-option">
      <input type="checkbox" value="${c.id}" ${state.fin.companies.has(Number(c.id)) ? "checked" : ""}>
      <span>${escapeHtml(c.name)}${c.ticker ? ` (${escapeHtml(c.ticker)})` : ""}</span>
    </label>`).join("");
  $("companyAll").checked = state.fin.companies.size === 0;
}

function updateCompanyLabel() {
  const count = state.fin.companies.size;
  if (!count) {
    $("companyLabel").textContent = "全部公司 (All Companies)";
  } else if (count === 1) {
    const id = [...state.fin.companies][0];
    const company = state.fin.companyList.find((c) => Number(c.id) === id);
    $("companyLabel").textContent = company ? company.name : "1 家公司";
  } else {
    $("companyLabel").textContent = `${count} 家公司（已选）`;
  }
}

function fillPriceCompanyOptions() {
  const index = $("priceIndexSelect").value;
  const indexKey = index.replace(/\s+/g, "");
  const list = (state.meta.price_companies || []).filter(
    (c) => index === "all" || c.index_group === indexKey
  );
  state.price.companyList = list;
  state.price.companies = new Set();
  const preferred = list.find((c) => Number(c.id) === 1) || list[0];
  if (preferred) state.price.companies.add(Number(preferred.id));
  $("priceCompanySearch").value = "";
  renderPriceCompanyOptions();
  updatePriceCompanyLabel();
  $("priceCompanyMenu").classList.add("hidden");
}

function renderPriceCompanyOptions() {
  const query = ($("priceCompanySearch").value || "").trim().toLowerCase();
  const list = state.price.companyList.filter((c) => !query || String(c.name || "").toLowerCase().includes(query));
  $("priceCompanyOptions").innerHTML = list.map((c) => `
    <label class="multi-option">
      <input type="checkbox" value="${c.id}" ${state.price.companies.has(Number(c.id)) ? "checked" : ""}>
      <span>${escapeHtml(c.name)}${c.ticker ? ` (${escapeHtml(c.ticker)})` : ""}</span>
    </label>`).join("");
}

function updatePriceCompanyLabel() {
  const count = state.price.companies.size;
  if (!count) {
    $("priceCompanyLabel").textContent = "请选择公司";
  } else if (count === 1) {
    const id = [...state.price.companies][0];
    const company = state.price.companyList.find((c) => Number(c.id) === id);
    $("priceCompanyLabel").textContent = company ? company.name : "1 家公司";
  } else {
    $("priceCompanyLabel").textContent = `${count} 家公司（已选）`;
  }
}

function fillYears(fromId, toId, range) {
  const [min, max] = range;
  const opts = [];
  for (let y = min; y <= max; y++) opts.push(`<option value="${y}">${y}</option>`);
  $(fromId).innerHTML = opts.join("");
  $(toId).innerHTML = opts.join("");
  $(fromId).value = String(min);
  $(toId).value = String(max);
}

function applyIndex(run = true) {
  const idx = $("indexSelect").value;
  const key = idx.replace(/\s+/g, "");
  const years = key === "FTSE100"
    ? (state.meta.index_years.FTSE100 || [2021, 2025])
    : (key === "FTSE250" ? (state.meta.index_years.FTSE250 || state.meta.fin_years) : state.meta.fin_years);
  fillFinancialCompanies(key);
  fillYears("yearFrom", "yearTo", years);

  const is100 = key === "FTSE100";
  $("datasetBadge").textContent = is100 ? "5 年" : "10 年";
  $("datasetSubtitle").textContent = is100
    ? "FTSE100 · 2021–2025 · 数据补齐1215"
    : (key === "FTSE250" ? "FTSE250 · 2016–2025 · 年度面板" : "FTSE250 + FTSE100 · 2016–2025");

  const warn = $("datasetWarning");
  if (is100) {
    warn.textContent = "FTSE100 数据集已升级为 v7 数据补齐1215（已核验）：空值已补齐，但源文件无净利润字段，净利润显示 n/a。";
    warn.classList.remove("hidden");
  } else {
    warn.textContent = "";
    warn.classList.add("hidden");
  }
  if (run) runFinancialQuery();
}

function renderMetricGroups(containerId, metrics, selected) {
  const groups = {};
  for (const m of metrics) {
    if (!groups[m.group]) groups[m.group] = [];
    groups[m.group].push(m);
  }
  $(containerId).innerHTML = Object.entries(groups).map(([group, items]) => `
    <div class="metric-group">
      <div class="metric-group-title">${escapeHtml(group)}</div>
      <div class="metric-items">
        ${items.map((m) => `
          <label class="metric-chip ${selected.has(m.key) ? "checked" : ""}">
            <input type="checkbox" value="${m.key}" ${selected.has(m.key) ? "checked" : ""}>
            <span>${escapeHtml(m.label)}</span>
            ${m.unit ? `<small>${escapeHtml(m.unit)}</small>` : ""}
          </label>
        `).join("")}
      </div>
    </div>
  `).join("");
}

function attachMetricEvents(containerId, set) {
  $(containerId).addEventListener("change", (e) => {
    if (e.target.type !== "checkbox") return;
    if (e.target.checked) set.add(e.target.value); else set.delete(e.target.value);
    e.target.closest(".metric-chip").classList.toggle("checked", e.target.checked);
  });
}

function selectAll(set, metrics, containerId) {
  set.clear();
  metrics.forEach((m) => set.add(m.key));
  renderMetricGroups(containerId, metrics, set);
}

function clearAll(set, containerId) {
  set.clear();
  const metrics = containerId === "metricGroups" ? state.meta.fin_metrics : state.meta.weekly_metrics;
  renderMetricGroups(containerId, metrics, set);
}

function readFinancialFilters() {
  return {
    index: $("indexSelect").value,
    company: state.fin.companies.size
      ? [...state.fin.companies].sort((a, b) => a - b).join(",")
      : "all",
    yearFrom: Number($("yearFrom").value),
    yearTo: Number($("yearTo").value),
  };
}

function readPriceFilters() {
  return {
    index: $("priceIndexSelect").value,
    company: state.price.companies.size
      ? [...state.price.companies].sort((a, b) => a - b).join(",")
      : "all",
    yearFrom: Number($("priceYearFrom").value),
    yearTo: Number($("priceYearTo").value),
  };
}

function scopeKey(obj) {
  const { metrics, ...range } = obj;
  return JSON.stringify(range);
}

function financialScope() {
  const f = readFinancialFilters();
  return {
    dataset: "financials",
    index: f.index,
    company: String(f.company),
    year_from: f.yearFrom,
    year_to: f.yearTo,
    metrics: [...state.fin.metrics].join(","),
  };
}

function priceScope() {
  const f = readPriceFilters();
  return {
    dataset: "weekly",
    index: f.index,
    company: String(f.company),
    year_from: f.yearFrom,
    year_to: f.yearTo,
    metrics: [...state.price.metrics].join(","),
  };
}

function openPaywall(kind, data) {
  const target = kind === "financials" ? state.fin : state.price;
  const d = data || target.lastData;
  if (!d) return;
  state.paywallKind = kind;
  const total = d.total_rows ?? d.total ?? d.count ?? 0;
  const companyText = d.company_all ? "全部公司" : (d.company_name || "—");
  $("paywallText").textContent = `当前筛选共有 ${total} 行数据，仅显示第 1 行；付费后可查看完整数据并下载 CSV。`;
  $("paywallDetail").textContent = `${d.index_label || "全部指数"} · ${companyText} · ${d.year_from}–${d.year_to}`;
  $("paywallPrice").textContent = `¥${Number(d.unlock_price ?? target.unlockPrice ?? 50).toFixed(2)}`;
  $("paywallBalance").textContent = `账户余额：¥${Number(d.balance ?? target.balance ?? 0).toFixed(2)}`;
  $("paywallError").textContent = "";
  $("paywallModal").classList.remove("hidden");
}

function closePaywall() {
  $("paywallModal").classList.add("hidden");
}

async function paywallPay() {
  const kind = state.paywallKind;
  const target = kind === "financials" ? state.fin : state.price;
  const scope = kind === "financials" ? financialScope() : priceScope();
  const button = $("paywallPay");
  $("paywallError").textContent = "";
  button.disabled = true;
  try {
    const res = await fetch("/api/unlock", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ user_id: CURRENT_USER_ID, ...scope }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "解锁失败");
    target.unlockKey = data.unlock_key || null;
    target.unlockedScope = scopeKey(scope);
    target.balance = data.balance;
    closePaywall();
    if (typeof showToast === "function") showToast(`已解锁，余额 ¥${Number(data.balance).toFixed(2)}`);
    if (kind === "financials") runFinancialQuery(); else runPriceQuery();
  } catch (err) {
    $("paywallError").textContent = err.message || "解锁失败，请稍后再试。";
  } finally {
    button.disabled = false;
  }
}

async function runFinancialQuery() {
  if (!state.fin.metrics.size) { alert("请至少选择一个财务指标。"); return; }
  const f = readFinancialFilters();
  const scope = financialScope();
  const scopeStr = scopeKey(scope);
  const useUnlock = state.fin.unlockKey && state.fin.unlockedScope === scopeStr;
  const params = new URLSearchParams({
    index: f.index,
    company: String(f.company),
    year_from: String(f.yearFrom),
    year_to: String(f.yearTo),
    metrics: [...state.fin.metrics].join(","),
    user_id: String(CURRENT_USER_ID),
  });
  if (useUnlock) params.set("unlock_key", state.fin.unlockKey);
  try {
    const res = await fetch(`/api/financials?${params.toString()}`);
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "查询失败");
    state.fin.lastData = data;
    state.fin.isAdmin = !!data.is_admin;
    state.fin.locked = !!data.locked;
    state.fin.balance = Number(data.balance ?? state.fin.balance);
    state.fin.unlockPrice = Number(data.unlock_price ?? state.fin.unlockPrice);
    state.fin.totalRows = data.total_rows ?? data.count ?? data.rows.length;
    if (data.locked) {
      state.fin.unlockKey = null;
      state.fin.unlockedScope = null;
    } else if (data.unlocked) {
      state.fin.unlockedScope = scopeStr;
    } else {
      state.fin.unlockedScope = null;
    }
    renderFinancials(data);
  } catch (err) {
    $("resultSummary").textContent = `查询失败：${err.message}`;
    $("dataTable").querySelector("tbody").innerHTML = `<tr><td class="empty">查询失败，请调整筛选条件。</td></tr>`;
  }
}

async function runPriceQuery() {
  if (!state.price.metrics.size) { alert("请至少选择一个行情指标。"); return; }
  if (!state.price.companies.size) { alert("请至少选择 1 家公司。"); return; }
  const f = readPriceFilters();
  const scope = priceScope();
  const scopeStr = scopeKey(scope);
  const useUnlock = state.price.unlockKey && state.price.unlockedScope === scopeStr;
  const params = new URLSearchParams({
    index: f.index,
    company: String(f.company),
    year_from: String(f.yearFrom),
    year_to: String(f.yearTo),
    metrics: [...state.price.metrics].join(","),
    page: String(state.price.page),
    page_size: String(state.price.pageSize),
    user_id: String(CURRENT_USER_ID),
  });
  if (useUnlock) params.set("unlock_key", state.price.unlockKey);
  try {
    const res = await fetch(`/api/weekly?${params.toString()}`);
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "查询失败");
    state.price.lastData = data;
    state.price.isAdmin = !!data.is_admin;
    state.price.locked = !!data.locked;
    state.price.balance = Number(data.balance ?? state.price.balance);
    state.price.unlockPrice = Number(data.unlock_price ?? state.price.unlockPrice);
    state.price.totalRows = data.total_rows ?? data.total ?? data.rows.length;
    if (data.locked) {
      state.price.unlockKey = null;
      state.price.unlockedScope = null;
    } else if (data.unlocked) {
      state.price.unlockedScope = scopeStr;
    } else {
      state.price.unlockedScope = null;
    }
    renderPrices(data);
  } catch (err) {
    $("priceResultSummary").textContent = `查询失败：${err.message}`;
    $("priceTable").querySelector("tbody").innerHTML = `<tr><td class="empty">查询失败，请调整筛选条件。</td></tr>`;
  }
}

function formatValue(v, m) {
  if (v === null || v === undefined || v === "") return '<span class="muted">n/a</span>';
  const n = Number(v);
  if (Number.isNaN(n)) return escapeHtml(v);
  switch (m.format) {
    case "money1": return n.toLocaleString("en-GB", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
    case "money2": return n.toLocaleString("en-GB", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    case "price": return n.toLocaleString("en-GB", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    case "int": return n.toLocaleString("en-GB");
    case "pct": return n.toFixed(2) + "%";
    case "pct100": return (n * 100).toFixed(2) + "%";
    case "x": return n.toFixed(2) + "x";
    case "age": return n.toFixed(0) + " 年";
    case "num5": return n.toFixed(5);
    default: return String(v);
  }
}

function renderChips(containerId, data) {
  const total = data.dataset === "weekly"
    ? (data.total ?? data.total_rows ?? data.rows.length)
    : (data.total_rows ?? data.count ?? data.rows.length);
  const items = [
    `指数：${data.index_label}`,
    data.company_all ? `公司：全部公司（${data.company_count} 家）` : `公司：${data.company_name}`,
    `年份：${data.year_from}–${data.year_to}`,
    `指标：${data.columns.length} 个`,
    data.locked ? `已显示：1 / ${total} 行` : (data.dataset === "weekly" ? `本页：${data.rows.length} / ${total} 行` : `行数：${total}`),
  ];
  $(containerId).innerHTML = items.map((x) => `<span class="chip">${escapeHtml(x)}</span>`).join("") +
    `<span class="chip neutral">${data.dataset === "weekly" ? "周线 OHLCV" : "财务面板"}</span>`;
}

function renderFinancials(data) {
  $("resultTitle").textContent = "财务数据";
  const totalRows = data.total_rows ?? data.count ?? data.rows.length;
  const companySummary = data.company_all ? `${data.company_name}（${data.company_count} 家）` : data.company_name;
  $("resultSummary").textContent =
    `${companySummary} · ${data.index_label} · ${data.year_from}–${data.year_to} · ${data.locked ? `已显示 1 / ${totalRows}` : `共 ${totalRows}`} 行 / ${data.columns.length} 个指标`;
  renderChips("chips", data);
  $("exportBtn").textContent = data.locked ? "付费解锁下载" : "导出 CSV";

  const showCompany = data.company_all || Number(data.company_count || 0) > 1;
  const table = $("dataTable");
  const thead = table.querySelector("thead");
  const tbody = table.querySelector("tbody");
  thead.innerHTML = `
    <tr>
      ${showCompany ? "<th>公司</th>" : ""}
      <th>年份</th>
      ${data.columns.map((c) => `<th class="num">${escapeHtml(c.label)}<span class="th-unit">${escapeHtml(c.unit || "")}</span></th>`).join("")}
      <th>来源</th>
    </tr>`;

  const overlay = $("finLockOverlay");
  overlay.classList.toggle("hidden", !data.locked);
  if (data.locked) $("finLockBtn").onclick = () => openPaywall("financials", data);

  if (!data.rows.length) {
    tbody.innerHTML = `<tr><td colspan="${data.columns.length + 2 + (showCompany ? 1 : 0)}" class="empty">没有匹配的数据。请调整指数、年份或指标。</td></tr>`;
  } else {
    const rowsHtml = data.rows.map((row) => `
      <tr>
        ${showCompany ? `<td>${escapeHtml(row.company_name)}</td>` : ""}
        <td class="year">${row.year}</td>
        ${data.columns.map((c) => `<td class="num">${formatValue(row.values[c.key], c)}</td>`).join("")}
        <td><span class="source-tag">${escapeHtml(row.source_label || "—")}</span></td>
      </tr>`).join("");
    const maskCount = data.locked ? Math.min(8, Math.max(0, totalRows - 1)) : 0;
    const maskedHtml = Array.from({ length: maskCount }, () => `
      <tr class="masked-row">
        ${showCompany ? "<td>••••••</td>" : ""}
        <td class="year">••••</td>
        ${data.columns.map(() => "<td>••••••</td>").join("")}
        <td>••••</td>
      </tr>`).join("");
    tbody.innerHTML = rowsHtml + maskedHtml;
  }

  $("pager").innerHTML = "";
  $("sqlPreview").textContent = `${data.sql}\n\n-- params: ${JSON.stringify(data.params)}`;
}

const PRICE_CHART_COLORS = ["#1f4e79", "#2a9d8f", "#d97706", "#7c3aed", "#be185d"];

function priceLineChartSvg(labels, lines) {
  const width = 760, height = 250;
  const margin = { left: 54, right: 16, top: 14, bottom: 30 };
  const innerW = width - margin.left - margin.right;
  const innerH = height - margin.top - margin.bottom;
  const values = lines.flatMap((line) => labels.map((label) => line.values[label])).filter(Number.isFinite);
  if (!values.length || labels.length < 2) return "";
  let min = Math.min(...values), max = Math.max(...values);
  if (min === max) { min -= 1; max += 1; }
  const pad = (max - min) * 0.08;
  min -= pad; max += pad;
  const x = (i) => margin.left + (i / Math.max(1, labels.length - 1)) * innerW;
  const y = (v) => margin.top + ((max - v) / (max - min)) * innerH;

  const pathFor = (line) => {
    const points = [];
    labels.forEach((label, i) => {
      const value = line.values[label];
      if (Number.isFinite(value)) {
        points.push(`${points.length === 0 ? "M" : "L"}${x(i).toFixed(2)},${y(value).toFixed(2)}`);
      }
    });
    return points.join(" ");
  };

  const ticks = 4;
  const grid = Array.from({ length: ticks + 1 }, (_, i) => {
    const value = min + ((max - min) * i) / ticks;
    const yy = y(value);
    return `<line class="grid-line" x1="${margin.left}" y1="${yy.toFixed(2)}" x2="${width - margin.right}" y2="${yy.toFixed(2)}"></line>
      <text class="axis-label" x="${margin.left - 8}" y="${(yy + 3).toFixed(2)}" text-anchor="end">${escapeHtml(value.toLocaleString("en-US", { maximumFractionDigits: 2 }))}</text>`;
  }).join("");

  const labelCount = Math.min(6, labels.length);
  const xLabels = Array.from({ length: labelCount }, (_, i) => {
    const idx = Math.round((i * (labels.length - 1)) / Math.max(1, labelCount - 1));
    const label = labels[idx].slice(0, 7);
    const anchor = i === 0 ? "start" : (i === labelCount - 1 ? "end" : "middle");
    return `<text class="axis-label" x="${x(idx).toFixed(2)}" y="${height - 9}" text-anchor="${anchor}">${escapeHtml(label)}</text>`;
  }).join("");

  const paths = lines.map((line) => `
    <path class="${line.className || "chart-line"}${line.hidden ? " series-hidden" : ""}" style="stroke:${line.color}" d="${pathFor(line)}"></path>`).join("");

  return `
    <svg viewBox="0 0 ${width} ${height}" role="img" aria-label="股价趋势">
      ${grid}
      <line class="grid-line" x1="${margin.left}" y1="${height - margin.bottom}" x2="${width - margin.right}" y2="${height - margin.bottom}"></line>
      ${xLabels}
      ${paths}
    </svg>`;
}

function renderPriceChart(seriesList) {
  const wrap = $("priceChartWrap");
  const series = (seriesList || [])
    .map((s) => ({
      companyName: s.company_name || "",
      points: (Array.isArray(s?.points) ? s.points : (Array.isArray(s) ? s : []))
        .map((r) => ({ label: String(r.week_start || ""), open: Number(r.open), close: Number(r.close) }))
        .filter((r) => Number.isFinite(r.open) && Number.isFinite(r.close)),
    }))
    .filter((s) => s.points.length >= 2)
    .slice(0, 3);
  if (!series.length) {
    wrap.classList.add("hidden");
    $("priceChart").innerHTML = "";
    state.price.chartMeta = null;
    return;
  }
  wrap.classList.remove("hidden");

  if (series.length === 1) {
    const one = series[0];
    const labels = one.points.map((p) => p.label);
    const mode = state.price.chartMode || "both";
    $("priceChartTitle").textContent = `${one.companyName} · 开盘价 / 收盘价趋势`;
    state.price.chartMeta = {
      title: $("priceChartTitle").textContent,
      legend: [
        { label: "开盘价", color: "#2a9d8f", active: mode === "both" || mode === "open" },
        { label: "收盘价", color: "#1f4e79", active: mode === "both" || mode === "close" },
      ].filter((item) => item.active),
    };
    $("priceChartLegend").innerHTML = `
      <button type="button" class="chart-legend-btn${mode === "both" || mode === "open" ? " active" : ""}" data-chart-series="open" aria-pressed="${mode === "both" || mode === "open"}"><i class="legend-dot open"></i>开盘价</button>
      <button type="button" class="chart-legend-btn${mode === "both" || mode === "close" ? " active" : ""}" data-chart-series="close" aria-pressed="${mode === "both" || mode === "close"}"><i class="legend-dot close"></i>收盘价</button>`;
    $("priceChart").innerHTML = priceLineChartSvg(labels, [
      {
        color: "#2a9d8f",
        className: "open-line",
        hidden: mode === "close",
        values: Object.fromEntries(one.points.map((p) => [p.label, p.open])),
      },
      {
        color: "#1f4e79",
        className: "close-line",
        hidden: mode === "open",
        values: Object.fromEntries(one.points.map((p) => [p.label, p.close])),
      },
    ]);
    return;
  }

  const labels = [...new Set(series.flatMap((s) => s.points.map((p) => p.label)))].sort();
  state.price.chartMode = "both";
  const lines = series.map((s, i) => ({
    color: PRICE_CHART_COLORS[i % PRICE_CHART_COLORS.length],
    className: "chart-line",
    values: Object.fromEntries(s.points.map((p) => [p.label, p.close])),
  }));
  $("priceChartTitle").textContent = "收盘价趋势";
  state.price.chartMeta = {
    title: "收盘价趋势",
    legend: series.map((s, i) => ({
      label: s.companyName,
      color: PRICE_CHART_COLORS[i % PRICE_CHART_COLORS.length],
      active: true,
    })),
  };
  $("priceChartLegend").innerHTML = series.map((s, i) => `
    <span class="chart-legend-item"><i class="legend-dot" style="background:${PRICE_CHART_COLORS[i % PRICE_CHART_COLORS.length]}"></i>${escapeHtml(s.companyName)}</span>`).join("");
  $("priceChart").innerHTML = priceLineChartSvg(labels, lines);
}

function setPriceChartMode(series) {
  state.price.chartMode = state.price.chartMode === series ? "both" : series;
  if (state.price.lastData) {
    renderPriceChart(state.price.lastData.chart_series || [{ company_name: state.price.lastData.company_name, points: state.price.lastData.chart || [] }]);
  }
}

const PRICE_CHART_EXPORT_STYLE = `
  .axis-label { fill: #7b8794; font-size: 10px; font-family: Arial, "Microsoft YaHei", sans-serif; }
  .grid-line { stroke: #e7efed; stroke-width: 1; }
  .open-line { fill: none; stroke: #2a9d8f; stroke-width: 1.6; stroke-linejoin: round; stroke-linecap: round; }
  .close-line { fill: none; stroke: #1f4e79; stroke-width: 1.6; stroke-linejoin: round; stroke-linecap: round; }
  .chart-line { fill: none; stroke-width: 1.8; stroke-linejoin: round; stroke-linecap: round; }
  .series-hidden { display: none; }
  .export-title { fill: #1f4e79; font-size: 13px; font-weight: 700; font-family: Arial, "Microsoft YaHei", sans-serif; }
  .export-legend { fill: #344054; font-size: 10.5px; font-family: Arial, "Microsoft YaHei", sans-serif; }
`;

function serializePriceChartSvg() {
  const svg = document.querySelector("#priceChart svg");
  if (!svg) return null;
  const width = 760;
  const plotHeight = 250;
  const headerHeight = 48;
  const content = svg.cloneNode(true);
  const wrapper = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  wrapper.setAttribute("xmlns", "http://www.w3.org/2000/svg");
  wrapper.setAttribute("width", String(width));
  wrapper.setAttribute("height", String(plotHeight + headerHeight));
  wrapper.setAttribute("viewBox", `0 0 ${width} ${plotHeight + headerHeight}`);

  const style = document.createElementNS("http://www.w3.org/2000/svg", "style");
  style.textContent = PRICE_CHART_EXPORT_STYLE;
  const background = document.createElementNS("http://www.w3.org/2000/svg", "rect");
  background.setAttribute("width", "100%");
  background.setAttribute("height", "100%");
  background.setAttribute("fill", "#ffffff");
  wrapper.appendChild(style);
  wrapper.appendChild(background);

  const meta = state.price.chartMeta || {};
  const title = document.createElementNS("http://www.w3.org/2000/svg", "text");
  title.setAttribute("class", "export-title");
  title.setAttribute("x", "16");
  title.setAttribute("y", "20");
  title.textContent = meta.title || $("priceChartTitle").textContent || "股价趋势";
  wrapper.appendChild(title);

  let legendX = 16;
  (meta.legend || []).forEach((item) => {
    const line = document.createElementNS("http://www.w3.org/2000/svg", "line");
    line.setAttribute("x1", String(legendX));
    line.setAttribute("y1", "36");
    line.setAttribute("x2", String(legendX + 16));
    line.setAttribute("y2", "36");
    line.setAttribute("stroke", item.color || "#1f4e79");
    line.setAttribute("stroke-width", "2");
    wrapper.appendChild(line);
    const label = document.createElementNS("http://www.w3.org/2000/svg", "text");
    label.setAttribute("class", "export-legend");
    label.setAttribute("x", String(legendX + 21));
    label.setAttribute("y", "39.5");
    label.textContent = item.label || "";
    wrapper.appendChild(label);
    legendX += 21 + Math.max(32, String(item.label || "").length * 6.2) + 18;
  });

  const group = document.createElementNS("http://www.w3.org/2000/svg", "g");
  group.setAttribute("transform", `translate(0, ${headerHeight})`);
  while (content.firstChild) group.appendChild(content.firstChild);
  wrapper.appendChild(group);
  return {
    text: new XMLSerializer().serializeToString(wrapper),
    width,
    height: plotHeight + headerHeight,
  };
}

function priceChartFileName(ext) {
  const title = ($("priceChartTitle").textContent || "price-trend").trim();
  const safe = title.replace(/[\\/:*?"<>|]+/g, "-").replace(/\s+/g, " ").slice(0, 80);
  return `${safe || "price-trend"}.${ext}`;
}

function triggerChartDownload(blob, filename) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function downloadPriceChartSvg() {
  const chart = serializePriceChartSvg();
  if (!chart) {
    if (typeof showToast === "function") showToast("暂无可下载的折线图");
    return;
  }
  triggerChartDownload(
    new Blob([chart.text], { type: "image/svg+xml;charset=utf-8" }),
    priceChartFileName("svg"),
  );
}

function downloadPriceChartPng() {
  const chart = serializePriceChartSvg();
  if (!chart) {
    if (typeof showToast === "function") showToast("暂无可下载的折线图");
    return;
  }
  const svgBlob = new Blob([chart.text], { type: "image/svg+xml;charset=utf-8" });
  const url = URL.createObjectURL(svgBlob);
  const image = new Image();
  image.onload = () => {
    const scale = 2;
    const width = chart.width;
    const height = chart.height;
    const canvas = document.createElement("canvas");
    canvas.width = width * scale;
    canvas.height = height * scale;
    const ctx = canvas.getContext("2d");
    ctx.setTransform(scale, 0, 0, scale, 0, 0);
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(0, 0, width, height);
    ctx.drawImage(image, 0, 0, width, height);
    URL.revokeObjectURL(url);
    canvas.toBlob((blob) => {
      if (blob) {
        triggerChartDownload(blob, priceChartFileName("png"));
      } else if (typeof showToast === "function") {
        showToast("图表导出失败");
      }
    }, "image/png");
  };
  image.onerror = () => {
    URL.revokeObjectURL(url);
    if (typeof showToast === "function") showToast("图表导出失败");
  };
  image.src = url;
}

function renderPrices(data) {
  $("priceResultTitle").textContent = "股价行情";
  const totalRows = data.total_rows ?? data.total ?? data.rows.length;
  $("priceResultSummary").textContent =
    `${data.company_name} · ${data.index_label} · ${data.year_from}–${data.year_to} · ${data.locked ? `已显示 1 / ${totalRows}` : `共 ${totalRows}`} 周 / ${data.columns.length} 个指标`;
  renderChips("priceChips", data);
  renderPriceChart(data.chart_series || []);
  $("priceExportBtn").textContent = data.locked ? "付费解锁下载" : "导出 CSV";

  const showCompany = data.company_all || Number(data.company_count || 0) > 1;
  const table = $("priceTable");
  const thead = table.querySelector("thead");
  const tbody = table.querySelector("tbody");
  thead.innerHTML = `
    <tr>
      ${showCompany ? "<th>公司</th>" : ""}
      <th>周起始</th>
      <th>周结束</th>
      <th>未完成周</th>
      ${data.columns.map((c) => `<th class="num">${escapeHtml(c.label)}<span class="th-unit">${escapeHtml(c.unit || "")}</span></th>`).join("")}
      <th>来源</th>
    </tr>`;

  const overlay = $("priceLockOverlay");
  overlay.classList.toggle("hidden", !data.locked);
  if (data.locked) $("priceLockBtn").onclick = () => openPaywall("weekly", data);

  if (!data.rows.length) {
    tbody.innerHTML = `<tr><td colspan="${data.columns.length + 4 + (showCompany ? 1 : 0)}" class="empty">没有匹配的周线数据。请调整指数或年份。</td></tr>`;
  } else {
    const rowsHtml = data.rows.map((row) => `
      <tr>
        ${showCompany ? `<td>${escapeHtml(row.company_name || "—")}</td>` : ""}
        <td class="year">${escapeHtml(row.week_start)}</td>
        <td>${escapeHtml(row.week_end)}</td>
        <td>${row.partial_week ? "是" : ""}</td>
        ${data.columns.map((c) => `<td class="num">${formatValue(row.values[c.key], c)}</td>`).join("")}
        <td><span class="source-tag">${escapeHtml(row.source_label || "CNBC")}</span></td>
      </tr>`).join("");
    const maskCount = data.locked ? Math.min(8, Math.max(0, totalRows - 1)) : 0;
    const maskedHtml = Array.from({ length: maskCount }, () => `
      <tr class="masked-row">
        ${showCompany ? "<td>••••••</td>" : ""}
        <td class="year">••••</td>
        <td>••••</td>
        <td>••••</td>
        ${data.columns.map(() => "<td>••••••</td>").join("")}
        <td>••••</td>
      </tr>`).join("");
    tbody.innerHTML = rowsHtml + maskedHtml;
  }

  $("pricePager").innerHTML = data.locked ? "" : `
    <button id="pricePrevPage" type="button" ${data.page <= 1 ? "disabled" : ""}>上一页</button>
    <span>第 ${data.page} / ${data.pages} 页 · 共 ${data.total} 行</span>
    <button id="priceNextPage" type="button" ${data.page >= data.pages ? "disabled" : ""}>下一页</button>`;
  $("pricePrevPage")?.addEventListener("click", () => { state.price.page = Math.max(1, data.page - 1); runPriceQuery(); });
  $("priceNextPage")?.addEventListener("click", () => { state.price.page = Math.min(data.pages, data.page + 1); runPriceQuery(); });

  $("priceSqlPreview").textContent = `${data.sql}\n\n-- params: ${JSON.stringify(data.params)}`;
}

function exportCsv(kind) {
  if (kind === "financials") {
    if (!state.fin.metrics.size) { alert("请至少选择一个财务指标。"); return; }
    const scopeStr = scopeKey(financialScope());
    const allowed = state.fin.isAdmin || state.fin.unlockedScope === scopeStr;
    if (!allowed) {
      openPaywall("financials", state.fin.lastData);
      return;
    }
    const f = readFinancialFilters();
    const params = new URLSearchParams({
      dataset: "financials",
      index: f.index,
      company: String(f.company),
      year_from: String(f.yearFrom),
      year_to: String(f.yearTo),
      metrics: [...state.fin.metrics].join(","),
      user_id: String(CURRENT_USER_ID),
    });
    if (state.fin.unlockKey) params.set("unlock_key", state.fin.unlockKey);
    window.location.href = `/api/export?${params.toString()}`;
  } else {
    if (!state.price.metrics.size) { alert("请至少选择一个行情指标。"); return; }
    if (!state.price.companies.size) { alert("请至少选择 1 家公司。"); return; }
    const scopeStr = scopeKey(priceScope());
    const allowed = state.price.isAdmin || state.price.unlockedScope === scopeStr;
    if (!allowed) {
      openPaywall("weekly", state.price.lastData);
      return;
    }
    const f = readPriceFilters();
    const params = new URLSearchParams({
      dataset: "weekly",
      index: f.index,
      company: String(f.company),
      year_from: String(f.yearFrom),
      year_to: String(f.yearTo),
      metrics: [...state.price.metrics].join(","),
      user_id: String(CURRENT_USER_ID),
    });
    if (state.price.unlockKey) params.set("unlock_key", state.price.unlockKey);
    window.location.href = `/api/export?${params.toString()}`;
  }
}

function resetFinancial() {
  $("indexSelect").value = "FTSE 250";
  state.fin.companies.clear();
  applyIndex(false);
  state.fin.metrics.clear();
  (state.meta.fin_default || DEFAULT_FIN).forEach((k) => state.fin.metrics.add(k));
  renderMetricGroups("metricGroups", state.meta.fin_metrics, state.fin.metrics);
  runFinancialQuery();
}

function resetPrice() {
  $("priceIndexSelect").value = "all";
  fillPriceCompanyOptions();
  fillYears("priceYearFrom", "priceYearTo", state.meta.weekly_years);
  state.price.metrics.clear();
  (state.meta.weekly_default || DEFAULT_WEEKLY).forEach((k) => state.price.metrics.add(k));
  state.price.page = 1;
  state.price.pageSize = 50;
  state.price.chartMode = "both";
  $("pricePageSize").value = "50";
  renderMetricGroups("priceMetricGroups", state.meta.weekly_metrics, state.price.metrics);
  runPriceQuery();
}

function switchModule(name) {
  state.module = name;
  document.querySelectorAll(".nav-subitem[data-module]").forEach((b) => {
    b.classList.toggle("active", b.dataset.module === name);
  });
  $("module-financials").classList.toggle("hidden", name !== "financials");
  $("module-prices").classList.toggle("hidden", name !== "prices");
}

init().catch((err) => {
  document.body.insertAdjacentHTML("beforeend", `<p style="padding:20px;color:#c00">初始化失败：${escapeHtml(err.message)}</p>`);
});
