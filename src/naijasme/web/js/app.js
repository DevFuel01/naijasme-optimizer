/**
 * Main 20-Module SPA Router, Workspace State Controller, Role Switcher, and Bootstrapper.
 */
const App = (() => {
  const PAGE_META = {
    landing: ["NaijaSME Optimizer", "Make Every Naira Count. Optimize Every Decision.", PagesPart1.renderLanding],
    dashboard: ["01 — Executive Dashboard", "Filtered real-time business intelligence, ROP alerts, and MILP telemetry", PagesOps.renderDashboard],
    business: ["02 — Business Profile & Settings", "Operating environment, Nigerian Naira defaults, logo, and multi-location manager", PagesOps.renderBusinessProfile],
    products: ["03 — Product & Inventory Management", "Extended catalog, stock operations ledger, bulk updates, and rule-based stock classes", PagesOps.renderProducts],
    suppliers: ["04 — Supplier Management", "Supplier registry, delivery logs, price history, and empirical reliability analytics", PagesOps.renderSuppliers],
    forecasting: ["05 — Demand Forecasting", "Time-series models evaluated strictly via walk-forward holdout vs. Naive Baseline", PagesOps.renderForecasting],
    calculator: ["06 — Mathematical Calculator", "All 13 inventory & financial calculators with KaTeX equations, substituted steps & CSV/JSON export", PagesPart1.renderCalculator],
    optimizer: ["07 — Inventory Optimization Engine", "Single & Multi-Supplier MILP (HiGHS), binding constraints, run history & side-by-side comparison", PagesPart1.renderOptimizer],
    capital: ["08 — Capital Allocation", "MILP-optimal capital allocation, -30% to +30% budget simulator & instant cash allocator", PagesDecision.renderCapitalAllocation],
    scenarios: ["09 — Scenario Laboratory", "12 predefined operational scenarios, persistent custom scenarios & side-by-side comparison", PagesPart2.renderScenarios],
    sensitivity: ["10 — Sensitivity Analysis", "11 parameters, Tornado impact ranking, 2-variable interaction grid & binding transitions", PagesPart2.renderSensitivity],
    montecarlo: ["11 — Monte Carlo Simulation", "1,000-run CRN uncertainty (Demand, Lead-Time & Scenario), ECDF, Box Plots & Worst-Case risk", PagesPart2.renderMonteCarlo],
    baseline: ["12 — Baseline Comparison", "3-way MILP vs Fixed-Quantity (s, Q) vs Reorder-Point (s, S) with honest win/loss audit", PagesDecision.renderBaselineComparison],
    monitoring: ["13 — Inventory Monitoring", "Alerts, purchase receipts, FEFO batches, stock reconciliation, transfers & barcode/QR lookup", PagesOps.renderMonitoring],
    financial: ["14 — Cost & Financial Analysis", "MILP Objective vs Accounting P&L vs Cash Flow, category/supplier costs & carrying analysis", PagesDecision.renderFinancialAnalysis],
    validation: ["15 — Mathematical Validation Center", "19 live audits with Expected/Actual/Tolerance/Timestamp/Version & golden regression checks", PagesPart2.renderValidation],
    research: ["16 — Research & Methodology", "Formal equations, variable dictionary, assumptions, limitations, and results", PagesPart2.renderResearch],
    reports: ["17 — Reports & Exports", "Generate PDF research reports, CSV schedules, and JSON bundles across all scopes", PagesPart2.renderReports],
    data_mgmt: ["18 — Data Management", "Multi-table CSV imports, templates, full JSON workspace backup & seed provenance", PagesDecision.renderDataManagement],
    users: ["19 — User & Access Management", "Role-Based Access Control (RBAC), permission matrix, and local authentication", PagesDecision.renderUsersAccess],
    sysadmin: ["20 — System Administration", "Solver/simulation parameters, SQLite telemetry, and persistent audit logs", PagesDecision.renderSystemAdmin],
    // Keep legacy #budget hash cleanly mapped to Capital Allocation
    budget: ["08 — Capital Allocation & Budgets", "Purchasing capital, storage limits, supplier constraints, and Naira frontier", PagesPart1.renderBudget],
  };

  const state = {
    currentPage: "landing",
    workspace: null,
    dashboardFilters: null,
    lastOptimization: null,
    lastScenarios: null,
    lastSensitivity: null,
    lastMonteCarlo: null,
    researchDocs: null,
    editingProductId: null,
  };

  function toast(message, kind = "info") {
    const container = document.getElementById("toastContainer");
    const el = document.createElement("div");
    el.className = `toast ${kind === "error" ? "toast-error" : kind === "success" ? "toast-success" : ""}`;
    el.textContent = message;
    container.appendChild(el);
    setTimeout(() => el.remove(), 4200);
  }

  function applyLogo(dataUri) {
    const mark = document.getElementById("brandLogoMark");
    if (!mark) return;
    if (dataUri) {
      mark.innerHTML = `<img src="${dataUri}" alt="Logo" style="width:100%;height:100%;object-fit:cover;border-radius:8px;" />`;
      mark.style.background = "#FFFFFF";
    } else {
      mark.textContent = "NS";
      mark.style.background = "";
    }
  }

  function setWorkspace(ws) {
    state.workspace = ws;
    state.lastOptimization = null;
    state.lastScenarios = null;
    state.lastSensitivity = null;
    state.lastMonteCarlo = null;
    updateWorkspacePill();
  }

  function updateWorkspacePill() {
    const pill = document.getElementById("workspaceSummaryPill");
    if (!pill || !state.workspace) return;
    const nSku = state.workspace.products.length;
    const nPer = state.workspace.budgets.length;
    const totB = state.workspace.budgets.reduce((a, b) => a + b, 0);
    pill.textContent = `${nSku} SKUs | ${nPer} Periods | Budget ${Fmt.ngn(totB, 0)}`;
  }

  async function resetWorkspaceToSample(reRender = true) {
    try {
      const resp = await API.resetWorkspace();
      setWorkspace(resp.results.workspace);
      toast("Workspace reset to synthetic Nigerian SME sample dataset (seed=42).", "success");
      if (reRender) await renderCurrentPage();
    } catch (err) {
      toast(err.message, "error");
    }
  }

  async function renderCurrentPage() {
    Charts.destroyAll();
    const meta = PAGE_META[state.currentPage] || PAGE_META.landing;
    const [title, subtitle, renderer] = meta;
    document.getElementById("topbarTitle").textContent = title;
    document.getElementById("topbarSubtitle").textContent = subtitle;

    document.querySelectorAll(".nav-item").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-page") === state.currentPage);
    });

    const container = document.getElementById("mainContent");
    try {
      await renderer(container, publicApi);
    } catch (err) {
      container.innerHTML = `<div class="callout callout-danger"><strong>Error loading module:</strong> ${Fmt.esc(err.message)}</div>`;
    }
  }

  function navigate(pageKey) {
    if (!PAGE_META[pageKey]) pageKey = "landing";
    state.currentPage = pageKey;
    if (window.location.hash !== `#${pageKey}`) {
      window.history.replaceState(null, "", `#${pageKey}`);
    }
    document.getElementById("sidebar").classList.remove("open");
    renderCurrentPage();
  }

  /* Extended 27-Field Product Modal Management */
  function openProductModal(product) {
    const backdrop = document.getElementById("productModalBackdrop");
    const title = document.getElementById("productModalTitle");
    const form = document.getElementById("productForm");
    form.reset();

    state.editingProductId = product ? product.product_id : null;
    title.textContent = product ? `Edit Product — ${product.product_id}` : "Register New Product";

    const idField = form.elements.namedItem("product_id");
    idField.readOnly = Boolean(product);

    if (product) {
      Object.entries(product).forEach(([k, v]) => {
        const el = form.elements.namedItem(k);
        if (el && v !== null && v !== undefined) el.value = v;
      });
    } else {
      const nextIdx = (state.workspace?.products?.length || 0) + 1;
      idField.value = `SKU-${String(nextIdx).padStart(3, "0")}`;
      form.elements.namedItem("moq").value = 20;
      form.elements.namedItem("max_supplier_qty").value = 200;
      form.elements.namedItem("lead_time_days").value = 4;
      form.elements.namedItem("storage_volume").value = 0.0018;
      form.elements.namedItem("initial_inventory").value = 20;
      form.elements.namedItem("current_inventory").value = 20;
      form.elements.namedItem("location_id").value = "LOC-MAIN";
    }

    backdrop.classList.remove("hidden");
  }

  function closeProductModal() {
    document.getElementById("productModalBackdrop").classList.add("hidden");
  }

  function bindGlobalListeners() {
    document.querySelectorAll(".nav-item").forEach((btn) => {
      btn.addEventListener("click", () => navigate(btn.getAttribute("data-page")));
    });

    document.getElementById("menuToggleBtn").addEventListener("click", () => {
      document.getElementById("sidebar").classList.toggle("open");
    });
    document.getElementById("sidebarCloseBtn").addEventListener("click", () => {
      document.getElementById("sidebar").classList.remove("open");
    });

    const roleSel = document.getElementById("demoRoleSwitcher");
    roleSel.value = API.getDemoRole();
    roleSel.addEventListener("change", (e) => {
      API.setDemoRole(e.target.value);
      toast(`Switched active demo RBAC role to '${e.target.value}'.`, "info");
      if (state.currentPage === "users") renderCurrentPage();
    });

    document.getElementById("globalResetSampleBtn").addEventListener("click", () => {
      resetWorkspaceToSample(true);
    });

    document.getElementById("productModalClose").addEventListener("click", closeProductModal);
    document.getElementById("productModalCancel").addEventListener("click", closeProductModal);

    const form = document.getElementById("productForm");
    form.elements.namedItem("annual_holding_cost").addEventListener("input", (e) => {
      const ann = Number(e.target.value);
      const pDays = state.workspace?.period_days || 7;
      if (Number.isFinite(ann) && ann > 0) {
        form.elements.namedItem("holding_cost_per_period").value = (ann * (pDays / 365)).toFixed(4);
      }
    });
    form.elements.namedItem("avg_daily_demand").addEventListener("input", (e) => {
      const d = Number(e.target.value);
      if (Number.isFinite(d) && d >= 0) {
        form.elements.namedItem("annual_demand").value = Math.round(d * 365);
      }
    });

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(form);
      const optFloat = (k) => {
        const raw = String(fd.get(k) || "").trim();
        return raw === "" ? null : Number(raw);
      };
      const optInt = (k) => {
        const raw = String(fd.get(k) || "").trim();
        return raw === "" ? null : parseInt(raw, 10);
      };
      const payload = {
        product_id: String(fd.get("product_id")).trim(),
        product_name: String(fd.get("product_name")).trim(),
        barcode: String(fd.get("barcode") || "").trim(),
        description: String(fd.get("description") || "").trim(),
        category: String(fd.get("category") || "General Staples").trim(),
        brand: String(fd.get("brand") || "House Brand").trim(),
        unit_of_measurement: String(fd.get("unit_of_measurement") || "Unit").trim(),
        image_url: String(fd.get("image_url") || "").trim(),
        product_status: String(fd.get("product_status") || "active"),
        supplier_id: String(fd.get("supplier_id") || "").trim(),
        supplier_name: String(fd.get("supplier_name") || "Regional Wholesale Distributor").trim(),
        unit_cost: Number(fd.get("unit_cost")),
        retail_price: optFloat("retail_price"),
        shortage_penalty: Number(fd.get("shortage_penalty")),
        avg_daily_demand: Number(fd.get("avg_daily_demand")),
        daily_demand_std: Number(fd.get("daily_demand_std")),
        annual_demand: optFloat("annual_demand"),
        initial_inventory: parseInt(fd.get("initial_inventory"), 10),
        current_inventory: optInt("current_inventory"),
        min_inventory: optInt("min_inventory"),
        max_inventory: optInt("max_inventory"),
        fixed_order_cost: Number(fd.get("fixed_order_cost")),
        annual_holding_cost: Number(fd.get("annual_holding_cost")),
        holding_cost_per_period: Number(fd.get("holding_cost_per_period")),
        lead_time_days: Number(fd.get("lead_time_days")),
        lead_time_std: optFloat("lead_time_std"),
        storage_volume: Number(fd.get("storage_volume")),
        moq: parseInt(fd.get("moq"), 10),
        max_supplier_qty: parseInt(fd.get("max_supplier_qty"), 10),
        expiration_date: String(fd.get("expiration_date") || "").trim() || null,
        location_id: String(fd.get("location_id") || "LOC-MAIN").trim(),
      };

      try {
        const resp = state.editingProductId
          ? await API.updateProduct(state.editingProductId, payload)
          : await API.saveProduct(payload);
        setWorkspace(resp.results.workspace);
        closeProductModal();
        toast(`Saved product ${payload.product_id}.`, "success");
        await renderCurrentPage();
      } catch (err) {
        toast(`Error: ${err.message}`, "error");
      }
    });

    window.addEventListener("hashchange", () => {
      const h = window.location.hash.replace("#", "");
      if (PAGE_META[h] && h !== state.currentPage) {
        state.currentPage = h;
        renderCurrentPage();
      }
    });
  }

  async function init() {
    bindGlobalListeners();
    try {
      const [healthResp, wsResp, profResp] = await Promise.all([
        API.health(),
        API.getWorkspace(),
        API.getBusinessProfile(),
      ]);
      const dot = document.getElementById("apiHealthDot");
      const txt = document.getElementById("apiHealthText");
      if (healthResp.success) {
        dot.classList.add("online");
        txt.textContent = `Engine Online (SciPy ${healthResp.results.runtime_versions.scipy})`;
      }
      setWorkspace(wsResp.results.workspace);
      if (profResp?.results?.profile?.logo_data_uri) {
        applyLogo(profResp.results.profile.logo_data_uri);
      }
    } catch (err) {
      document.getElementById("apiHealthDot").classList.add("offline");
      document.getElementById("apiHealthText").textContent = "Backend Unreachable";
      document.getElementById("mainContent").innerHTML = `<div class="callout callout-danger">Could not reach FastAPI backend: ${Fmt.esc(err.message)}</div>`;
      return;
    }

    const initialHash = window.location.hash.replace("#", "");
    state.currentPage = PAGE_META[initialHash] ? initialHash : "landing";
    await renderCurrentPage();
  }

  const publicApi = {
    state,
    toast,
    applyLogo,
    setWorkspace,
    resetWorkspaceToSample,
    navigate,
    renderCurrentPage,
    openProductModal,
  };
  document.addEventListener("DOMContentLoaded", init);
  return publicApi;
})();
