/**
 * Fetch API wrapper for all 20 modules of NaijaSME Optimizer with RBAC role header support.
 */
const API = (() => {
  let demoRole = window.localStorage.getItem("naijasme_demo_role") || "admin";
  let authToken = window.localStorage.getItem("naijasme_auth_token") || "";

  function setDemoRole(role) {
    demoRole = role;
    window.localStorage.setItem("naijasme_demo_role", role);
  }
  function getDemoRole() {
    return demoRole;
  }
  function setAuthToken(tok) {
    authToken = tok || "";
    if (authToken) window.localStorage.setItem("naijasme_auth_token", authToken);
    else window.localStorage.removeItem("naijasme_auth_token");
  }

  async function request(path, options = {}) {
    const headers = {
      Accept: "application/json",
      "X-Demo-Role": demoRole,
      "X-Demo-Actor": `demo_${demoRole}`,
      ...(options.headers || {}),
    };
    if (authToken) {
      headers.Authorization = `Bearer ${authToken}`;
    }
    const config = { ...options, headers };
    if (config.body && !(config.body instanceof FormData)) {
      config.headers["Content-Type"] = "application/json";
      config.body = JSON.stringify(config.body);
    }
    const resp = await fetch(path, config);
    const contentType = resp.headers.get("content-type") || "";
    const data = contentType.includes("application/json")
      ? await resp.json()
      : await resp.text();
    if (!resp.ok) {
      const msg =
        (data && (data.detail || data.error)) ||
        (typeof data === "string" && data) ||
        `HTTP ${resp.status}`;
      throw new Error(Array.isArray(msg) ? msg.join("; ") : String(msg));
    }
    return data;
  }

  return {
    setDemoRole,
    getDemoRole,
    setAuthToken,
    health: () => request("/api/health"),
    sampleData: () => request("/api/sample-data"),
    getWorkspace: () => request("/api/workspace"),
    saveProduct: (prod) => request("/api/workspace/products", { method: "POST", body: prod }),
    updateProduct: (id, prod) =>
      request(`/api/workspace/products/${encodeURIComponent(id)}`, { method: "PUT", body: prod }),
    bulkUpdateProducts: (payload) =>
      request("/api/workspace/products/bulk", { method: "PUT", body: payload }),
    deleteProduct: (id) =>
      request(`/api/workspace/products/${encodeURIComponent(id)}`, { method: "DELETE" }),
    importProductsCsv: (file) => {
      const fd = new FormData();
      fd.append("file", file);
      return request("/api/workspace/products/import-csv", { method: "POST", body: fd });
    },
    updateBudget: (payload) => request("/api/workspace/budget", { method: "PUT", body: payload }),
    updateSuppliers: (payload) => request("/api/workspace/suppliers", { method: "PUT", body: payload }),
    resetWorkspace: () => request("/api/workspace/reset", { method: "POST" }),

    // Module 01: Filtered Dashboard
    getDashboardOverview: (params = {}) => {
      const q = new URLSearchParams();
      Object.entries(params).forEach(([k, v]) => {
        if (v !== null && v !== undefined && v !== "") q.set(k, v);
      });
      const qs = q.toString();
      return request(`/api/dashboard/overview${qs ? "?" + qs : ""}`);
    },

    // Module 02: Business Profile & Locations
    getBusinessProfile: () => request("/api/business/profile"),
    updateBusinessProfile: (payload) => request("/api/business/profile", { method: "PUT", body: payload }),
    uploadBusinessLogo: (file) => {
      const fd = new FormData();
      fd.append("file", file);
      return request("/api/business/logo", { method: "POST", body: fd });
    },
    saveLocation: (payload) => request("/api/locations", { method: "POST", body: payload }),
    deleteLocation: (id) => request(`/api/locations/${encodeURIComponent(id)}`, { method: "DELETE" }),

    // Module 03 & 13: Inventory Movements, Classification & Monitoring
    recordMovement: (payload) => request("/api/inventory/movements", { method: "POST", body: payload }),
    listMovements: (params = {}) => {
      const q = new URLSearchParams(params).toString();
      return request(`/api/inventory/movements${q ? "?" + q : ""}`);
    },
    getClassification: () => request("/api/inventory/classification"),
    getMonitoring: () => request("/api/monitoring/overview"),
    listBatches: (params = {}) => {
      const q = new URLSearchParams(params).toString();
      return request(`/api/monitoring/batches${q ? "?" + q : ""}`);
    },
    recordPurchaseReceipt: (payload) => request("/api/monitoring/receipts", { method: "POST", body: payload }),
    reconcileStock: (payload) => request("/api/monitoring/reconcile", { method: "POST", body: payload }),
    transferStock: (payload) => request("/api/monitoring/transfer", { method: "POST", body: payload }),
    lookupCode: (code) => request(`/api/monitoring/lookup/${encodeURIComponent(code)}`),

    // Module 04: Supplier Management
    getSuppliers: () => request("/api/suppliers"),
    saveSupplier: (payload) => request("/api/suppliers", { method: "POST", body: payload }),
    deleteSupplier: (id) => request(`/api/suppliers/${encodeURIComponent(id)}`, { method: "DELETE" }),
    recordDelivery: (payload) => request("/api/suppliers/deliveries", { method: "POST", body: payload }),
    syncSupplierLeadTime: (id) =>
      request(`/api/suppliers/${encodeURIComponent(id)}/sync-lead-time`, { method: "POST" }),

    // Module 05: Demand Forecasting
    getForecastHistory: (pid) =>
      request(`/api/forecasting/history${pid ? "?product_id=" + encodeURIComponent(pid) : ""}`),
    addDemandHistory: (payload) => request("/api/forecasting/history", { method: "POST", body: payload }),
    importSalesCsv: (file) => {
      const fd = new FormData();
      fd.append("file", file);
      return request("/api/forecasting/import-csv", { method: "POST", body: fd });
    },
    runForecast: (payload) => request("/api/forecasting/run", { method: "POST", body: payload }),
    applyForecast: (payload) => request("/api/forecasting/apply-to-workspace", { method: "POST", body: payload }),

    // Core Math & Optimization (06-12, 14-16)
    listCalculators: () => request("/api/calculators"),
    runCalculator: (key, inputs) =>
      request(`/api/calculators/${encodeURIComponent(key)}`, { method: "POST", body: { inputs } }),
    calcEOQ: (payload) => request("/api/eoq/calculate", { method: "POST", body: payload }),
    calcSafetyStock: (payload) => request("/api/safety-stock/calculate", { method: "POST", body: payload }),
    calcReorderPoint: (payload) => request("/api/reorder-point/calculate", { method: "POST", body: payload }),
    runOptimize: (payload = {}) => request("/api/optimize/run", { method: "POST", body: payload }),
    getDefaultMultiSupplierQuotes: () => request("/api/optimize/quotes/default"),
    runMultiSupplierOptimize: (payload = {}) =>
      request("/api/optimize/multi-supplier", { method: "POST", body: payload }),
    getOptimizeHistory: (limit = 25) => request(`/api/optimize/history?limit=${limit}`),
    compareOptimizeRuns: (run_id_a, run_id_b) =>
      request("/api/optimize/compare", { method: "POST", body: { run_id_a, run_id_b } }),
    runBaseline: (payload = {}) => request("/api/baseline/run", { method: "POST", body: payload }),
    compareAllBaselines: () => request("/api/baseline/compare-all", { method: "POST" }),
    runCapitalAllocation: (payload = {}) => request("/api/capital-allocation/analyze", { method: "POST", body: payload }),
    runFinancialAnalysis: () => request("/api/financial/analyze", { method: "POST" }),
    getScenariosCatalog: () => request("/api/scenarios/catalog"),
    listSavedScenarios: () => request("/api/scenarios/saved"),
    saveCustomScenario: (payload) => request("/api/scenarios/saved", { method: "POST", body: payload }),
    duplicateSavedScenario: (id) =>
      request(`/api/scenarios/saved/${encodeURIComponent(id)}/duplicate`, { method: "POST" }),
    deleteSavedScenario: (id) =>
      request(`/api/scenarios/saved/${encodeURIComponent(id)}`, { method: "DELETE" }),
    compareScenarios: (payload) => request("/api/scenarios/compare", { method: "POST", body: payload }),
    runScenarios: (payload = {}) => request("/api/scenarios/run", { method: "POST", body: payload }),
    runSensitivity: (payload = {}) => request("/api/sensitivity/run", { method: "POST", body: payload }),
    runTornado: (payload = {}) => request("/api/sensitivity/tornado", { method: "POST", body: payload }),
    runTwoWaySensitivity: (payload) => request("/api/sensitivity/two-way", { method: "POST", body: payload }),
    runMonteCarlo: (payload = {}) => request("/api/monte-carlo/run", { method: "POST", body: payload }),
    runValidation: (payload = {}) => request("/api/validation/run", { method: "POST", body: payload }),
    getMethodology: () => request("/api/research/methodology"),

    // Module 18, 19, 20: Data, RBAC, Admin
    getDataProvenance: () => request("/api/data/provenance"),
    auditDataQuality: () => request("/api/data/audit-quality", { method: "POST" }),
    cleanDataset: () => request("/api/data/clean", { method: "POST" }),
    getDatasetVersions: () => request("/api/data/versions"),
    saveDatasetVersion: (payload) => request("/api/data/versions", { method: "POST", body: payload }),
    restoreDatasetVersion: (versionId) =>
      request(`/api/data/versions/${encodeURIComponent(versionId)}/restore`, { method: "POST" }),
    getExperimentSnapshot: (runId) => request(`/api/data/snapshots/${encodeURIComponent(runId)}`),
    generateSyntheticDataset: (payload) =>
      request("/api/data/generate-synthetic", { method: "POST", body: payload }),
    restoreBackup: (file) => {
      const fd = new FormData();
      fd.append("file", file);
      return request("/api/data/restore-backup", { method: "POST", body: fd });
    },
    getRbacMe: () => request("/api/rbac/me"),
    getUsers: () => request("/api/users"),
    saveUser: (payload) => request("/api/users", { method: "POST", body: payload }),
    deleteUser: (id) => request(`/api/users/${encodeURIComponent(id)}`, { method: "DELETE" }),
    registerUser: (payload) => request("/api/auth/register", { method: "POST", body: payload }),
    login: (payload) => request("/api/auth/login", { method: "POST", body: payload }),
    logout: () => request("/api/auth/logout", { method: "POST" }),
    resetPassword: (payload) => request("/api/auth/reset-password", { method: "POST", body: payload }),
    updateProfile: (payload) => request("/api/auth/profile", { method: "PUT", body: payload }),
    getSessions: () => request("/api/auth/sessions"),
    revokeSession: (prefix) =>
      request(`/api/auth/sessions/${encodeURIComponent(prefix)}`, { method: "DELETE" }),
    getAdminOverview: () => request("/api/admin/overview"),
    updateAdminConfig: (payload) => request("/api/admin/config", { method: "PUT", body: payload }),
  };
})();
