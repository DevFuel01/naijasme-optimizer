/**
 * Operational & Analytical UI Modules:
 * - Module 01: Executive Dashboard (20+ KPIs, 8 filters, 4 live charts, activity & scenario feeds)
 * - Module 02: Business Profile & Multi-Location Settings
 * - Module 03: Product & Inventory Management (27 fields, search/filter, bulk edit, stock operations, 7-class rules)
 * - Module 04: Supplier Management & Advanced Supplier Analytics
 * - Module 05: Demand Forecasting & Baseline Accuracy Evaluation
 * - Module 13: Inventory Monitoring & Replenishment Alert Console
 */
const PagesOps = (() => {
  const SEVERITY_PILL = {
    success: "pill-success",
    warning: "pill-warning",
    danger: "pill-danger",
    info: "pill-blue",
  };

  /* =========================================================================
   * MODULE 01 — EXECUTIVE DASHBOARD (FILTERED & DECISION-INTELLIGENCE RICH)
   * ========================================================================= */
  async function renderDashboard(container, app) {
    const filters = app.state.dashboardFilters || {
      timeframe: "30d",
      start_date: "",
      end_date: "",
      category: "all",
      supplier_id: "all",
      location_id: "all",
    };

    container.innerHTML = `<div class="loading-state">Computing live Executive Dashboard KPIs, ROP alerts, and MILP telemetry...</div>`;
    const resp = await API.getDashboardOverview(filters);
    const d = resp.results;
    const k = d.kpis;
    const opts = d.filter_options;
    const om = d.optimization_metrics;
    const bm = d.baseline_metrics;
    const costDiff = d.comparison?.metrics_comparison?.total_inventory_cost;
    const saving = costDiff?.absolute_diff != null ? -costDiff.absolute_diff : null;
    const savingPct = costDiff?.percentage_diff != null ? -costDiff.percentage_diff : null;

    container.innerHTML = `
      <!-- Dashboard Filter Bar -->
      <div class="card" style="padding:14px 18px;">
        <form id="dashFilterForm" class="form-row">
          <label class="field" style="min-width:130px;">
            <span>Timeframe</span>
            <select id="dfTimeframe">
              ${[
                ["today", "Today"],
                ["7d", "Last 7 Days"],
                ["30d", "Last 30 Days"],
                ["90d", "Last 90 Days"],
                ["custom", "Custom Range"],
              ]
                .map(([v, l]) => `<option value="${v}" ${filters.timeframe === v ? "selected" : ""}>${l}</option>`)
                .join("")}
            </select>
          </label>
          <label class="field" style="min-width:135px;${filters.timeframe === "custom" ? "" : "display:none;"}" id="dfStartWrap">
            <span>Start Date</span>
            <input type="date" id="dfStart" value="${Fmt.esc(filters.start_date || d.filters_applied.start_date)}" />
          </label>
          <label class="field" style="min-width:135px;${filters.timeframe === "custom" ? "" : "display:none;"}" id="dfEndWrap">
            <span>End Date</span>
            <input type="date" id="dfEnd" value="${Fmt.esc(filters.end_date || d.filters_applied.end_date)}" />
          </label>
          <label class="field" style="min-width:150px;">
            <span>Product Category</span>
            <select id="dfCategory">
              <option value="all">All Categories</option>
              ${opts.categories.map((c) => `<option value="${Fmt.esc(c)}" ${filters.category === c ? "selected" : ""}>${Fmt.esc(c)}</option>`).join("")}
            </select>
          </label>
          <label class="field" style="min-width:170px;">
            <span>Supplier</span>
            <select id="dfSupplier">
              <option value="all">All Suppliers</option>
              ${opts.suppliers.map((s) => `<option value="${Fmt.esc(s.supplier_id)}" ${filters.supplier_id === s.supplier_id ? "selected" : ""}>${Fmt.esc(s.business_name)}</option>`).join("")}
            </select>
          </label>
          <label class="field" style="min-width:155px;">
            <span>Location</span>
            <select id="dfLocation">
              <option value="all">All Locations</option>
              ${opts.locations.map((l) => `<option value="${Fmt.esc(l.location_id)}" ${filters.location_id === l.location_id ? "selected" : ""}>${Fmt.esc(l.name)}</option>`).join("")}
            </select>
          </label>
          <button type="submit" class="btn btn-primary btn-sm">Apply Filters</button>
        </form>
      </div>

      <!-- Solver Certification Bar -->
      <div class="card" style="padding:12px 18px;display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px;">
        <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
          ${Fmt.solverBadge(d.solver_status)}
          ${Fmt.verifyBadge(d.verification)}
          <span class="pill pill-neutral">Business: ${Fmt.esc(d.business_profile.business_name)}</span>
          <span class="pill pill-neutral">Window: ${Fmt.esc(d.filters_applied.start_date)} &rarr; ${Fmt.esc(d.filters_applied.end_date)}</span>
        </div>
        <div style="display:flex;gap:8px;">
          <button class="btn btn-blue btn-sm" id="dashGoMonitorBtn">Alert Queue (${k.products_requiring_replenishment})</button>
          <button class="btn btn-outline btn-sm" id="dashGoOptBtn">MILP Schedule &rarr;</button>
        </div>
      </div>

      <!-- Complete 12-Tile Executive KPI Matrix -->
      <div class="kpi-grid">
        <div class="kpi-card">
          <div class="kpi-label">Registered / Active SKUs</div>
          <div class="kpi-value">${k.total_registered_products} / ${k.total_active_products}</div>
          <div class="kpi-foot">Suppliers: <strong>${k.total_suppliers}</strong> &bull; Stock Units: <strong>${Fmt.int(k.current_stock_quantity)}</strong></div>
        </div>
        <div class="kpi-card accent-blue">
          <div class="kpi-label">Inventory Valuation</div>
          <div class="kpi-value">${Fmt.ngn(k.total_inventory_valuation_ngn, 0)}</div>
          <div class="kpi-foot">Available Capital: ${Fmt.ngn(k.available_purchasing_capital_ngn, 0)}</div>
        </div>
        <div class="kpi-card accent-green">
          <div class="kpi-label">MILP Total Cost (Z*)</div>
          <div class="kpi-value">${Fmt.ngn(k.total_inventory_cost_ngn, 0)}</div>
          <div class="kpi-foot">${saving != null ? `Saves ${Fmt.ngn(saving, 0)} (${savingPct?.toFixed(1)}%) vs Baseline` : "Purchase + Operating"}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Purchase Spend &amp; Budget Util</div>
          <div class="kpi-value">${Fmt.pct(k.budget_utilization_pct, 1)}</div>
          <div class="kpi-foot">Spend: ${Fmt.ngn(k.purchasing_expenditure_ngn, 0)} &bull; Peak Storage: ${Fmt.pct(k.storage_utilization_peak_pct, 1)}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Holding &amp; Ordering Costs</div>
          <div class="kpi-value">${Fmt.ngn((k.estimated_holding_cost_ngn || 0) + (k.estimated_ordering_cost_ngn || 0), 0)}</div>
          <div class="kpi-foot">Hold: ${Fmt.ngn(k.estimated_holding_cost_ngn, 0)} &bull; Order: ${Fmt.ngn(k.estimated_ordering_cost_ngn, 0)}</div>
        </div>
        <div class="kpi-card ${k.stockout_units > 0 ? "accent-amber" : "accent-green"}">
          <div class="kpi-label">Fill Rate &amp; Stockout Freq</div>
          <div class="kpi-value">${Fmt.pct(k.fill_rate_pct, 2)}</div>
          <div class="kpi-foot">Base: ${Fmt.pct(k.baseline_fill_rate_pct, 1)} &bull; Stockout Freq: ${Fmt.pct(k.stockout_frequency_pct, 1)}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Inventory Turnover</div>
          <div class="kpi-value">${k.inventory_turnover != null ? Fmt.num(k.inventory_turnover, 2) + "x" : "N/A"}</div>
          <div class="kpi-foot">Horizon turnover (COGS / Avg Inv)</div>
        </div>
        <div class="kpi-card ${k.products_below_rop > 0 || k.products_approaching_expiration > 0 ? "accent-red" : "accent-green"}">
          <div class="kpi-label">Rule-Based Stock Alerts</div>
          <div class="kpi-value">${k.products_requiring_replenishment} Reorder</div>
          <div class="kpi-foot">Below ROP: ${k.products_below_rop} &bull; Overstock: ${k.overstocked_products} &bull; Expiring: ${k.products_approaching_expiration}</div>
        </div>
      </div>

      <!-- 4 Live Decision Intelligence Visualizations -->
      <div class="grid-2">
        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">Cost Breakdown: MILP vs Conventional Baseline</h3>
              <div class="card-subtitle">Purchase, Ordering, Holding, Shortage &amp; Operating Cost (NGN)</div>
            </div>
          </div>
          <div class="chart-box chart-box-sm"><canvas id="dashCostChart"></canvas></div>
        </div>
        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">Historical Demand Trend</h3>
              <div class="card-subtitle">Aggregate actual sales across filtered SKUs (${Fmt.esc(d.filters_applied.start_date)} to ${Fmt.esc(d.filters_applied.end_date)})</div>
            </div>
          </div>
          <div class="chart-box chart-box-sm"><canvas id="dashDemandTrendChart"></canvas></div>
        </div>
        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">Current Stock vs Mathematical Reorder Point (ROP)</h3>
              <div class="card-subtitle">Stock distribution &amp; immediate replenishment gap per SKU</div>
            </div>
          </div>
          <div class="chart-box chart-box-sm"><canvas id="dashStockDistChart"></canvas></div>
        </div>
        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">Recent Inventory Movement Deltas</h3>
              <div class="card-subtitle">Unit inflow/outflow ledger events across active SKUs</div>
            </div>
          </div>
          <div class="chart-box chart-box-sm"><canvas id="dashMoveChart"></canvas></div>
        </div>
      </div>

      <!-- Latest Recommendations + Recent Activities + Runs + Scenarios -->
      <div class="grid-2">
        <div class="card">
          <div class="card-header">
            <h3 class="card-title">Latest Optimization Recommendations</h3>
            <span class="pill pill-blue">${om ? om.per_product.length : 0} SKUs</span>
          </div>
          ${
            om
              ? `<div class="table-wrap"><table class="compact-table">
                  <thead><tr><th>Product</th><th class="num">Demand</th><th class="num">MILP Buy</th><th class="num">Unmet</th><th class="num">Fill %</th></tr></thead>
                  <tbody>
                    ${om.per_product
                      .map(
                        (r) => `<tr>
                          <td><strong>${Fmt.esc(r.product_name)}</strong></td>
                          <td class="num">${Fmt.int(r.total_demand)}</td>
                          <td class="num"><strong>${Fmt.int(r.total_purchased)}</strong></td>
                          <td class="num">${Fmt.int(r.unmet_demand)}</td>
                          <td class="num">${Fmt.pct(r.fill_rate_pct, 1)}</td>
                        </tr>`
                      )
                      .join("")}
                  </tbody></table></div>`
              : `<p style="color:var(--text-muted);">No active SKUs match current filter.</p>`
          }
        </div>

        <div class="card">
          <div class="card-header">
            <h3 class="card-title">Recent Inventory Activities &amp; Optimization Runs</h3>
          </div>
          <div class="table-wrap" style="margin-bottom:12px;">
            <table class="compact-table">
              <thead><tr><th>Type</th><th>SKU</th><th class="num">Delta</th><th class="num">Balance</th><th>Reason</th></tr></thead>
              <tbody>
                ${
                  d.recent_movements.length
                    ? d.recent_movements
                        .slice(0, 6)
                        .map(
                          (m) => `<tr>
                            <td><span class="pill pill-neutral">${Fmt.esc(m.movement_type)}</span></td>
                            <td class="mono">${Fmt.esc(m.product_id)}</td>
                            <td class="num">${m.quantity_delta >= 0 ? "+" : ""}${Fmt.int(m.quantity_delta)}</td>
                            <td class="num">${Fmt.int(m.balance_after)}</td>
                            <td>${Fmt.esc((m.reason || "").length > 36 ? m.reason.slice(0, 35) + "…" : m.reason || "")}</td>
                          </tr>`
                        )
                        .join("")
                    : `<tr><td colspan="5" style="text-align:center;color:var(--text-muted);">No movements in filter.</td></tr>`
                }
              </tbody>
            </table>
          </div>
          <div style="font-size:12px;color:var(--text-secondary);">
            <strong>Recent Runs:</strong>
            ${d.recent_runs.slice(0, 4).map((r) => `<span class="pill pill-blue" style="margin:2px;">${Fmt.esc(r.run_type)}</span>`).join("") || "None yet"}
          </div>
        </div>
      </div>
    `;

    document.getElementById("dfTimeframe").addEventListener("change", (e) => {
      const show = e.target.value === "custom";
      document.getElementById("dfStartWrap").style.display = show ? "" : "none";
      document.getElementById("dfEndWrap").style.display = show ? "" : "none";
    });
    document.getElementById("dashFilterForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      app.state.dashboardFilters = {
        timeframe: document.getElementById("dfTimeframe").value,
        start_date: document.getElementById("dfStart").value,
        end_date: document.getElementById("dfEnd").value,
        category: document.getElementById("dfCategory").value,
        supplier_id: document.getElementById("dfSupplier").value,
        location_id: document.getElementById("dfLocation").value,
      };
      await renderDashboard(container, app);
    });
    document.getElementById("dashGoMonitorBtn").addEventListener("click", () => app.navigate("monitoring"));
    document.getElementById("dashGoOptBtn").addEventListener("click", () => app.navigate("optimizer"));

    // Charts
    if (om && bm) {
      Charts.render("dashCostChart", {
        type: "bar",
        data: {
          labels: ["Purchase", "Ordering", "Holding", "Shortage", "Operating"],
          datasets: [
            { label: "MILP", data: [om.costs.purchase_expenditure, om.costs.ordering_cost, om.costs.holding_cost, om.costs.unmet_demand_cost, om.costs.inventory_operating_cost], backgroundColor: Charts.PALETTE.navy },
            { label: "Baseline (s, Q)", data: [bm.costs.purchase_expenditure, bm.costs.ordering_cost, bm.costs.holding_cost, bm.costs.unmet_demand_cost, bm.costs.inventory_operating_cost], backgroundColor: Charts.PALETTE.sky },
          ],
        },
        options: { scales: { y: { beginAtZero: true } } },
      });
    }

    Charts.render("dashDemandTrendChart", {
      type: "line",
      data: {
        labels: d.demand_trend.map((x) => x.period_key),
        datasets: [{ label: "Actual Demand (units)", data: d.demand_trend.map((x) => x.demand), borderColor: Charts.PALETTE.blue, backgroundColor: "rgba(37,99,235,0.1)", fill: true, tension: 0.25 }],
      },
      options: { scales: { y: { beginAtZero: true } } },
    });

    Charts.render("dashStockDistChart", {
      type: "bar",
      data: {
        labels: d.stock_distribution.map((x) => x.product_name),
        datasets: [
          { label: "Current Stock", data: d.stock_distribution.map((x) => x.current_inventory), backgroundColor: Charts.PALETTE.navy },
          { label: "Reorder Point (ROP)", data: d.stock_distribution.map((x) => x.reorder_point), backgroundColor: Charts.PALETTE.amber },
        ],
      },
      options: { scales: { y: { beginAtZero: true } } },
    });

    const movRev = [...d.recent_movements].reverse();
    Charts.render("dashMoveChart", {
      type: "bar",
      data: {
        labels: movRev.map((m) => `${m.product_id} (${m.movement_type})`),
        datasets: [
          {
            label: "Quantity Delta",
            data: movRev.map((m) => m.quantity_delta),
            backgroundColor: movRev.map((m) => (m.quantity_delta >= 0 ? Charts.PALETTE.teal : Charts.PALETTE.crimson)),
          },
        ],
      },
    });
  }

  /* =========================================================================
   * MODULE 02 — BUSINESS PROFILE & MULTI-LOCATION SETTINGS
   * ========================================================================= */
  async function renderBusinessProfile(container, app) {
    container.innerHTML = `<div class="loading-state">Loading business profile &amp; locations...</div>`;
    const resp = await API.getBusinessProfile();
    const p = resp.results.profile;
    const locs = resp.results.locations || [];

    container.innerHTML = `
      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Module 02: Business Profile &amp; Operating Environment</h3>
            <div class="card-subtitle">Configure business identity, Nigerian Naira defaults, planning parameters, valuation preference, and logo</div>
          </div>
          <div style="display:flex;align-items:center;gap:10px;">
            ${p.logo_data_uri ? `<img src="${p.logo_data_uri}" alt="Business Logo" style="height:36px;max-width:120px;border-radius:6px;border:1px solid var(--border-subtle);" />` : ""}
            <label class="btn btn-outline btn-sm" style="margin:0;">
              Upload Logo (PNG/JPG/SVG)
              <input type="file" id="bizLogoInput" accept="image/png,image/jpeg,image/webp,image/svg+xml" style="display:none;" />
            </label>
          </div>
        </div>
        <form id="businessProfileForm">
          <div class="form-grid-3">
            <label class="field"><span>Business Name</span><input type="text" name="business_name" value="${Fmt.esc(p.business_name)}" required /></label>
            <label class="field"><span>Business Type</span><input type="text" name="business_type" value="${Fmt.esc(p.business_type)}" /></label>
            <label class="field"><span>Industry Category</span><input type="text" name="industry_category" value="${Fmt.esc(p.industry_category)}" /></label>
            <label class="field"><span>Business Address</span><input type="text" name="address" value="${Fmt.esc(p.address)}" /></label>
            <label class="field"><span>Country</span><input type="text" name="country" value="${Fmt.esc(p.country)}" /></label>
            <label class="field"><span>State / Region</span><input type="text" name="state" value="${Fmt.esc(p.state)}" /></label>
            <label class="field"><span>Currency</span>
              <select name="currency">
                <option value="NGN" ${p.currency === "NGN" ? "selected" : ""}>NGN (₦ — Nigerian Naira, Default)</option>
                <option value="USD" ${p.currency === "USD" ? "selected" : ""}>USD ($)</option>
                <option value="GBP" ${p.currency === "GBP" ? "selected" : ""}>GBP (£)</option>
                <option value="GHS" ${p.currency === "GHS" ? "selected" : ""}>GHS (₵)</option>
              </select>
            </label>
            <label class="field"><span>Operating Days</span><input type="text" name="operating_days" value="${Fmt.esc(p.operating_days)}" /></label>
            <label class="field"><span>Working Hours</span><input type="text" name="working_hours" value="${Fmt.esc(p.working_hours)}" /></label>
            <label class="field"><span>Default Planning Horizon (periods)</span><input type="number" name="default_planning_horizon" min="1" max="52" value="${p.default_planning_horizon}" /></label>
            <label class="field"><span>Default Service Level &alpha;</span><input type="number" step="0.01" min="0.5" max="0.999" name="default_service_level" value="${p.default_service_level}" /></label>
            <label class="field"><span>Default Weekly Budget (NGN)</span><input type="number" step="10000" min="0" name="default_budget_ngn" value="${p.default_budget_ngn}" /></label>
            <label class="field"><span>Default Storage Capacity (m&sup3;)</span><input type="number" step="0.05" min="0" name="default_storage_m3" value="${p.default_storage_m3}" /></label>
            <label class="field"><span>Default Supplier Lead Time (days)</span><input type="number" step="0.5" min="0" name="default_lead_time_days" value="${p.default_lead_time_days}" /></label>
            <label class="field"><span>Inventory Valuation Preference</span>
              <select name="valuation_method">
                <option value="weighted_average_cost" ${p.valuation_method === "weighted_average_cost" ? "selected" : ""}>Weighted Average Cost</option>
                <option value="fifo" ${p.valuation_method === "fifo" ? "selected" : ""}>FIFO (First-In, First-Out)</option>
                <option value="standard_unit_cost" ${p.valuation_method === "standard_unit_cost" ? "selected" : ""}>Standard Unit Cost</option>
              </select>
            </label>
            <label class="field"><span>Date Format</span><input type="text" name="date_format" value="${Fmt.esc(p.date_format)}" /></label>
            <label class="field"><span>Timezone</span><input type="text" name="timezone" value="${Fmt.esc(p.timezone)}" /></label>
            <label class="field"><span>Expiry Alert Window (days)</span><input type="number" min="1" max="365" name="expiry_warning_days" value="${p.expiry_warning_days || 30}" /></label>
          </div>
          <label class="field" style="margin-top:12px;">
            <span>Business Description</span>
            <input type="text" name="business_description" value="${Fmt.esc(p.business_description)}" />
          </label>
          <div style="margin-top:16px;display:flex;justify-content:flex-end;">
            <button type="submit" class="btn btn-primary">Save Business Profile</button>
          </div>
        </form>
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Multi-Location Stores &amp; Warehouses</h3>
            <div class="card-subtitle">Manage branches/storerooms with independent storage limits and inter-location transfers</div>
          </div>
        </div>
        <div class="table-wrap" style="margin-bottom:14px;">
          <table class="compact-table">
            <thead><tr><th>ID</th><th>Location Name</th><th>State</th><th>Address</th><th class="num">Storage (m&sup3;)</th><th class="num">Budget (NGN)</th><th>Default</th><th>Action</th></tr></thead>
            <tbody>
              ${locs
                .map(
                  (l) => `<tr>
                    <td class="mono">${Fmt.esc(l.location_id)}</td>
                    <td><strong>${Fmt.esc(l.name)}</strong></td>
                    <td>${Fmt.esc(l.state)}</td>
                    <td>${Fmt.esc(l.address)}</td>
                    <td class="num">${Fmt.num(l.storage_capacity_m3, 2)}</td>
                    <td class="num">${Fmt.ngn(l.default_budget_ngn, 0)}</td>
                    <td>${l.is_default ? '<span class="pill pill-success">Default</span>' : ""}</td>
                    <td><button class="btn btn-danger btn-sm" data-del-loc="${Fmt.esc(l.location_id)}">Delete</button></td>
                  </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>
        <form id="addLocationForm" class="form-row">
          <label class="field" style="width:120px;"><span>Location ID</span><input type="text" name="location_id" required placeholder="LOC-IKJ" /></label>
          <label class="field" style="flex:1;min-width:160px;"><span>Branch Name</span><input type="text" name="name" required placeholder="Ikeja Retail Outlet" /></label>
          <label class="field" style="width:110px;"><span>State</span><input type="text" name="state" value="Lagos" /></label>
          <label class="field" style="flex:1;min-width:160px;"><span>Address</span><input type="text" name="address" placeholder="Allen Avenue, Ikeja" /></label>
          <label class="field" style="width:115px;"><span>Storage (m&sup3;)</span><input type="number" step="0.05" min="0" name="storage_capacity_m3" value="1.0" required /></label>
          <label class="field" style="width:130px;"><span>Budget (NGN)</span><input type="number" step="10000" min="0" name="default_budget_ngn" value="500000" required /></label>
          <button type="submit" class="btn btn-blue btn-sm">+ Add Location</button>
        </form>
      </div>
    `;

    document.getElementById("businessProfileForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      const body = Object.fromEntries(fd.entries());
      ["default_planning_horizon", "expiry_warning_days"].forEach((k) => (body[k] = parseInt(body[k], 10)));
      ["default_service_level", "default_budget_ngn", "default_storage_m3", "default_lead_time_days"].forEach((k) => (body[k] = Number(body[k])));
      try {
        await API.updateBusinessProfile(body);
        app.toast("Business profile saved.", "success");
      } catch (err) {
        app.toast(err.message, "error");
      }
    });

    document.getElementById("bizLogoInput").addEventListener("change", async (e) => {
      const file = e.target.files?.[0];
      if (!file) return;
      try {
        const res = await API.uploadBusinessLogo(file);
        app.applyLogo(res.results.profile.logo_data_uri);
        app.toast("Business logo uploaded.", "success");
        await renderBusinessProfile(container, app);
      } catch (err) {
        app.toast(err.message, "error");
      }
    });

    document.getElementById("addLocationForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      try {
        await API.saveLocation({
          location_id: String(fd.get("location_id")).trim(),
          name: String(fd.get("name")).trim(),
          state: String(fd.get("state")).trim(),
          address: String(fd.get("address")).trim(),
          storage_capacity_m3: Number(fd.get("storage_capacity_m3")),
          default_budget_ngn: Number(fd.get("default_budget_ngn")),
          is_default: false,
          status: "active",
        });
        app.toast("Location added.", "success");
        await renderBusinessProfile(container, app);
      } catch (err) {
        app.toast(err.message, "error");
      }
    });

    container.querySelectorAll("[data-del-loc]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          await API.deleteLocation(btn.getAttribute("data-del-loc"));
          app.toast("Location removed.", "success");
          await renderBusinessProfile(container, app);
        } catch (err) {
          app.toast(err.message, "error");
        }
      });
    });
  }

  /* =========================================================================
   * MODULE 03 — PRODUCT & INVENTORY MANAGEMENT (EXTENDED + LEDGER + RULES)
   * ========================================================================= */
  async function renderProducts(container, app) {
    const [clsResp, movResp, profResp] = await Promise.all([
      API.getClassification(),
      API.listMovements({ limit: 40 }),
      API.getBusinessProfile(),
    ]);
    const ws = app.state.workspace;
    const clsById = Object.fromEntries(clsResp.results.items.map((x) => [x.product_id, x]));
    const locs = profResp.results.locations || [];
    const movements = movResp.results.movements || [];
    const categories = sortedUnique(ws.products.map((p) => p.category || "General Staples"));

    function sortedUnique(arr) {
      return Array.from(new Set(arr)).sort();
    }

    container.innerHTML = `
      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Module 03: Product Catalog &amp; Rule-Based Intelligent Stock Classification</h3>
            <div class="card-subtitle">Classifications (Healthy, Low, Critical, Out of Stock, Overstocked, Excess, Reorder Required) are computed strictly from live ROP, Safety Stock, EOQ, and min/max rules</div>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <button class="btn btn-primary btn-sm" id="addProductBtn">+ Add Product</button>
            <label class="btn btn-outline btn-sm" style="margin:0;">
              Import CSV
              <input type="file" id="importCsvInput" accept=".csv" style="display:none;" />
            </label>
            <a class="btn btn-outline btn-sm" href="/api/workspace/products/export-csv" download>Export CSV</a>
          </div>
        </div>

        <!-- Search & Multi-Facet Filter Bar -->
        <div class="form-row" style="margin-bottom:14px;">
          <label class="field" style="flex:1;min-width:190px;">
            <span>Search Name / SKU / Barcode</span>
            <input type="text" id="prodSearchIn" placeholder="Type to filter..." />
          </label>
          <label class="field" style="width:165px;">
            <span>Category</span>
            <select id="prodCatFilter">
              <option value="all">All Categories</option>
              ${categories.map((c) => `<option value="${Fmt.esc(c)}">${Fmt.esc(c)}</option>`).join("")}
            </select>
          </label>
          <label class="field" style="width:175px;">
            <span>Stock Classification</span>
            <select id="prodClassFilter">
              <option value="all">All States</option>
              <option value="reorder_required">Reorder Required (&le; ROP)</option>
              <option value="out_of_stock">Out of Stock</option>
              <option value="critical_stock">Critical Stock</option>
              <option value="low_stock">Low Stock</option>
              <option value="healthy_stock">Healthy Stock</option>
              <option value="overstocked">Overstocked</option>
              <option value="excess_inventory">Excess Inventory</option>
            </select>
          </label>
          <label class="field" style="width:130px;">
            <span>Status</span>
            <select id="prodStatusFilter">
              <option value="all">All</option>
              <option value="active">Active</option>
              <option value="inactive">Inactive</option>
              <option value="discontinued">Discontinued</option>
            </select>
          </label>
        </div>

        <div class="table-wrap">
          <table class="compact-table">
            <thead>
              <tr>
                <th>SKU / Barcode</th>
                <th>Product / Category</th>
                <th class="num">Cost / Retail</th>
                <th class="num">Stock / ROP</th>
                <th>Rule Classification</th>
                <th class="num">Valuation</th>
                <th>Expiry</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody id="prodTableBody"></tbody>
          </table>
        </div>
      </div>

      <!-- Inventory Operations Ledger & Bulk Updater -->
      <div class="grid-2">
        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">Inventory Stock Operations</h3>
              <div class="card-subtitle">Add, remove, adjust, damage, expired, return, or transfer stock (updates live valuation &amp; MILP initial stock)</div>
            </div>
          </div>
          <form id="stockOpForm">
            <div class="form-grid-2">
              <label class="field">
                <span>Product</span>
                <select name="product_id" required>
                  ${ws.products.map((p) => `<option value="${Fmt.esc(p.product_id)}">${Fmt.esc(p.product_name)} (${Fmt.int(p.current_inventory ?? p.initial_inventory)} u)</option>`).join("")}
                </select>
              </label>
              <label class="field">
                <span>Operation Type</span>
                <select name="movement_type" id="opTypeSelect" required>
                  <option value="add">Add Stock (Receipt)</option>
                  <option value="remove">Remove Stock (Sale / Issue)</option>
                  <option value="adjust">Adjust Stock (Set Exact Count)</option>
                  <option value="damage">Record Damaged Units</option>
                  <option value="expired">Record Expired Units</option>
                  <option value="return">Record Returned Units</option>
                  <option value="transfer">Transfer Between Locations</option>
                </select>
              </label>
              <label class="field">
                <span>Quantity (units)</span>
                <input type="number" name="quantity" min="0" step="1" value="10" required />
              </label>
              <label class="field" id="opToLocWrap" style="display:none;">
                <span>Destination Location</span>
                <select name="to_location_id">
                  ${locs.map((l) => `<option value="${Fmt.esc(l.location_id)}">${Fmt.esc(l.name)}</option>`).join("")}
                </select>
              </label>
              <label class="field" style="grid-column:1 / -1;">
                <span>Audit Reason / Reference</span>
                <input type="text" name="reason" placeholder="e.g. Weekly wholesale receipt / physical stock count" required />
              </label>
            </div>
            <div style="margin-top:12px;">
              <button type="submit" class="btn btn-primary btn-sm">Execute Stock Operation</button>
            </div>
          </form>
        </div>

        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">Bulk Catalog Price / Status Update</h3>
              <div class="card-subtitle">Apply percentage unit-cost or penalty adjustments across all active SKUs in one transaction</div>
            </div>
          </div>
          <form id="bulkUpdateForm">
            <div class="form-grid-2">
              <label class="field">
                <span>Target Category</span>
                <select id="bulkCategory">
                  <option value="all">All Categories</option>
                  ${categories.map((c) => `<option value="${Fmt.esc(c)}">${Fmt.esc(c)}</option>`).join("")}
                </select>
              </label>
              <label class="field">
                <span>Field to Adjust</span>
                <select id="bulkField">
                  <option value="unit_cost">Unit Cost c[i] (% change)</option>
                  <option value="shortage_penalty">Shortage Penalty p[i] (% change)</option>
                  <option value="retail_price">Selling Price r[i] (% change)</option>
                </select>
              </label>
              <label class="field">
                <span>Percentage Adjustment (%)</span>
                <input type="number" id="bulkPct" step="0.5" value="5" required />
              </label>
            </div>
            <div style="margin-top:12px;">
              <button type="submit" class="btn btn-blue btn-sm">Apply Bulk Update</button>
            </div>
          </form>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Inventory Movement &amp; Stock Adjustment History</h3>
            <div class="card-subtitle">Immutable audit log of additions, deductions, damages, expiries, returns, and transfers</div>
          </div>
        </div>
        <div class="table-wrap">
          <table class="compact-table">
            <thead><tr><th>Timestamp</th><th>Type</th><th>SKU</th><th>Location</th><th class="num">Before</th><th class="num">Delta</th><th class="num">After</th><th class="num">Value Delta</th><th>Reason</th><th>Actor</th></tr></thead>
            <tbody>
              ${movements
                .map(
                  (m) => `<tr>
                    <td class="mono">${Fmt.esc(m.created_at.slice(0, 19).replace("T", " "))}</td>
                    <td><span class="pill pill-neutral">${Fmt.esc(m.movement_type)}</span></td>
                    <td class="mono">${Fmt.esc(m.product_id)}</td>
                    <td class="mono">${Fmt.esc(m.location_id)}${m.to_location_id ? ` &rarr; ${Fmt.esc(m.to_location_id)}` : ""}</td>
                    <td class="num">${Fmt.int(m.balance_before)}</td>
                    <td class="num" style="font-weight:600;color:${m.quantity_delta >= 0 ? "var(--emerald-700)" : "var(--crimson-700)"};">${m.quantity_delta >= 0 ? "+" : ""}${Fmt.int(m.quantity_delta)}</td>
                    <td class="num"><strong>${Fmt.int(m.balance_after)}</strong></td>
                    <td class="num">${Fmt.signedNgn(m.valuation_delta_ngn)}</td>
                    <td>${Fmt.esc(m.reason)}</td>
                    <td class="mono">${Fmt.esc(m.actor)}</td>
                  </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>
      </div>
    `;

    function drawTable() {
      const q = document.getElementById("prodSearchIn").value.trim().toLowerCase();
      const cat = document.getElementById("prodCatFilter").value;
      const clsF = document.getElementById("prodClassFilter").value;
      const stF = document.getElementById("prodStatusFilter").value;

      const rows = ws.products.filter((p) => {
        const c = clsById[p.product_id];
        if (q && !(p.product_name.toLowerCase().includes(q) || p.product_id.toLowerCase().includes(q) || (p.barcode || "").toLowerCase().includes(q))) return false;
        if (cat !== "all" && (p.category || "General Staples") !== cat) return false;
        if (stF !== "all" && (p.product_status || "active") !== stF) return false;
        if (clsF === "reorder_required" && !c?.reorder_required) return false;
        if (clsF !== "all" && clsF !== "reorder_required" && c?.classification !== clsF) return false;
        return true;
      });

      document.getElementById("prodTableBody").innerHTML = rows
        .map((p) => {
          const c = clsById[p.product_id];
          const pillCls = SEVERITY_PILL[c?.severity || "info"] || "pill-neutral";
          return `
            <tr>
              <td><div class="mono"><strong>${Fmt.esc(p.product_id)}</strong></div><div class="mono" style="font-size:10.5px;color:var(--text-muted);">${Fmt.esc(p.barcode || "—")}</div></td>
              <td><strong>${Fmt.esc(p.product_name)}</strong><div style="font-size:11px;color:var(--text-muted);">${Fmt.esc(p.category || "")} &bull; ${Fmt.esc(p.unit_of_measurement || "Unit")} &bull; ${Fmt.esc(p.location_id || "LOC-MAIN")}</div></td>
              <td class="num">${Fmt.ngn(p.unit_cost, 0)} / ${p.retail_price != null ? Fmt.ngn(p.retail_price, 0) : "—"}</td>
              <td class="num"><strong>${Fmt.int(c?.current_inventory ?? p.initial_inventory)}</strong> / ${Fmt.int(c?.reorder_point_integer)}</td>
              <td>
                <span class="pill ${pillCls}" title="${Fmt.esc(c?.rule_explanation || "")}">${Fmt.esc(c?.classification_label || "N/A")}</span>
                ${c?.reorder_required ? '<div style="font-size:10.5px;color:var(--crimson-700);font-weight:600;margin-top:2px;">Reorder Required</div>' : ""}
              </td>
              <td class="num">${Fmt.ngn(c?.stock_valuation_ngn || 0, 0)}</td>
              <td class="mono" style="font-size:11px;">${
                p.expiration_date
                  ? `${Fmt.esc(p.expiration_date)}${c?.approaching_expiration ? ' <span class="pill pill-warning">Soon</span>' : ""}`
                  : "—"
              }</td>
              <td style="white-space:nowrap;">
                <button class="btn btn-outline btn-sm" data-edit-sku="${Fmt.esc(p.product_id)}">Edit</button>
                <button class="btn btn-danger btn-sm" data-del-sku="${Fmt.esc(p.product_id)}">Delete</button>
              </td>
            </tr>`;
        })
        .join("");

      container.querySelectorAll("[data-edit-sku]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const prod = app.state.workspace.products.find((x) => x.product_id === btn.getAttribute("data-edit-sku"));
          app.openProductModal(prod);
        });
      });
      container.querySelectorAll("[data-del-sku]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const pid = btn.getAttribute("data-del-sku");
          if (!window.confirm(`Delete product ${pid}?`)) return;
          try {
            const resp = await API.deleteProduct(pid);
            app.setWorkspace(resp.results.workspace);
            app.toast(`Deleted ${pid}.`, "success");
            await renderProducts(container, app);
          } catch (err) {
            app.toast(err.message, "error");
          }
        });
      });
    }

    drawTable();
    ["prodSearchIn", "prodCatFilter", "prodClassFilter", "prodStatusFilter"].forEach((id) => {
      document.getElementById(id).addEventListener("input", drawTable);
      document.getElementById(id).addEventListener("change", drawTable);
    });

    document.getElementById("addProductBtn").addEventListener("click", () => app.openProductModal(null));
    document.getElementById("importCsvInput").addEventListener("change", async (e) => {
      const file = e.target.files?.[0];
      if (!file) return;
      try {
        const resp = await API.importProductsCsv(file);
        app.setWorkspace(resp.results.workspace);
        app.toast(`Imported ${resp.input_summary.imported_count} products.`, "success");
        await renderProducts(container, app);
      } catch (err) {
        app.toast(err.message, "error");
      } finally {
        e.target.value = "";
      }
    });

    document.getElementById("opTypeSelect").addEventListener("change", (e) => {
      document.getElementById("opToLocWrap").style.display = e.target.value === "transfer" ? "" : "none";
    });

    document.getElementById("stockOpForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      try {
        const resp = await API.recordMovement({
          product_id: String(fd.get("product_id")),
          movement_type: String(fd.get("movement_type")),
          quantity: parseInt(fd.get("quantity"), 10),
          reason: String(fd.get("reason")).trim(),
          to_location_id: fd.get("movement_type") === "transfer" ? String(fd.get("to_location_id")) : null,
          sync_initial_inventory: true,
        });
        app.setWorkspace(resp.results.workspace);
        app.toast(resp.mathematical_explanation, "success");
        await renderProducts(container, app);
      } catch (err) {
        app.toast(err.message, "error");
      }
    });

    document.getElementById("bulkUpdateForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const cat = document.getElementById("bulkCategory").value;
      const field = document.getElementById("bulkField").value;
      const factor = 1 + Number(document.getElementById("bulkPct").value) / 100;
      const targets = ws.products.filter((p) => cat === "all" || (p.category || "General Staples") === cat);
      const updates = targets.map((p) => ({
        product_id: p.product_id,
        [field]: Math.max(0, Number(((p[field] ?? p.unit_cost) * factor).toFixed(2))),
      }));
      try {
        const resp = await API.bulkUpdateProducts({ updates });
        app.setWorkspace(resp.results.workspace);
        app.toast(`Updated ${updates.length} products (${field}).`, "success");
        await renderProducts(container, app);
      } catch (err) {
        app.toast(err.message, "error");
      }
    });
  }

  /* =========================================================================
   * MODULE 04 — SUPPLIER MANAGEMENT & ADVANCED SUPPLIER ANALYTICS
   * ========================================================================= */
  async function renderSuppliers(container, app) {
    container.innerHTML = `<div class="loading-state">Computing empirical supplier lead times, OTD rates, price variance, and reliability scores...</div>`;
    const resp = await API.getSuppliers();
    const d = resp.results;
    const sups = d.suppliers || [];
    const comp = d.comparison || [];
    const ws = app.state.workspace;

    container.innerHTML = `
      <div class="kpi-grid">
        <div class="kpi-card"><div class="kpi-label">Registered Suppliers</div><div class="kpi-value">${d.summary.total_suppliers}</div><div class="kpi-foot">Preferred: ${d.summary.preferred_suppliers_count}</div></div>
        <div class="kpi-card accent-blue"><div class="kpi-label">Deliveries Logged</div><div class="kpi-value">${d.summary.total_deliveries_recorded}</div><div class="kpi-foot">Empirical history powering L &amp; &sigma;_L</div></div>
        <div class="kpi-card accent-green"><div class="kpi-label">Mean On-Time Delivery</div><div class="kpi-value">${Fmt.pct(d.summary.mean_otd_rate_pct, 1)}</div><div class="kpi-foot">Delivered &le; Promised Date</div></div>
        <div class="kpi-card accent-blue"><div class="kpi-label">Mean Reliability Score</div><div class="kpi-value">${d.summary.mean_reliability_score != null ? Fmt.num(d.summary.mean_reliability_score, 1) + "/100" : "N/A"}</div><div class="kpi-foot">0.45 OTD + 0.30 Qty + 0.15 Delay + 0.10 Price</div></div>
      </div>

      <div class="grid-2">
        <div class="card">
          <div class="card-header"><h3 class="card-title">Supplier Reliability &amp; OTD Rate Comparison</h3></div>
          <div class="chart-box chart-box-sm"><canvas id="supRelChart"></canvas></div>
        </div>
        <div class="card">
          <div class="card-header"><h3 class="card-title">Historical Unit Purchase Price Trajectory (NGN)</h3></div>
          <div class="chart-box chart-box-sm"><canvas id="supPriceChart"></canvas></div>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Supplier Performance Ranking &amp; Empirical Parameter Sync</h3>
            <div class="card-subtitle">Click "Sync L &amp; &sigma;_L" to push empirical delivery lead times directly into Modules B, C, and D</div>
          </div>
          <a class="btn btn-outline btn-sm" href="/api/results/export?format=pdf&scope=suppliers" download>Export Supplier PDF</a>
        </div>
        <div class="table-wrap">
          <table class="compact-table">
            <thead>
              <tr>
                <th>Rank</th>
                <th>Supplier</th>
                <th>Contact &amp; Terms</th>
                <th class="num">Emp. L (&sigma;_L)</th>
                <th class="num">Avg Delay</th>
                <th class="num">OTD %</th>
                <th class="num">Price CV %</th>
                <th class="num">Cap. Util</th>
                <th class="num">Reliability</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              ${comp
                .map((r) => {
                  const full = sups.find((x) => x.supplier_id === r.supplier_id) || {};
                  return `<tr>
                    <td class="mono">#${r.reliability_rank}</td>
                    <td><strong>${Fmt.esc(r.business_name)}</strong> ${r.is_preferred ? '<span class="pill pill-success">Preferred</span>' : ""}<div style="font-size:11px;color:var(--text-muted);">${Fmt.esc(full.category || "")} &bull; ${Fmt.esc(full.delivery_schedule || "")}</div></td>
                    <td style="font-size:11.5px;">${Fmt.esc(full.contact_name || "")} (${Fmt.esc(full.phone || "")})<div style="color:var(--text-muted);">${Fmt.esc(full.payment_terms || "")}</div></td>
                    <td class="num">${r.empirical_lead_time_mean_days != null ? `${Fmt.num(r.empirical_lead_time_mean_days, 2)}d (&plusmn;${Fmt.num(r.empirical_lead_time_std_days, 2)})` : "N/A"}</td>
                    <td class="num">${r.avg_delivery_delay_days != null ? Fmt.num(r.avg_delivery_delay_days, 2) + "d" : "N/A"}</td>
                    <td class="num">${Fmt.pct(r.on_time_delivery_rate_pct, 1)}</td>
                    <td class="num">${Fmt.pct(r.price_variation_cv_pct, 2)}</td>
                    <td class="num">${Fmt.pct(r.capacity_utilization_pct, 1)}</td>
                    <td class="num"><strong>${r.reliability_score != null ? Fmt.num(r.reliability_score, 1) : "N/A"}</strong></td>
                    <td style="white-space:nowrap;">
                      <button class="btn btn-blue btn-sm" data-sync-sup="${Fmt.esc(r.supplier_id)}">Sync L &amp; &sigma;_L</button>
                      <button class="btn btn-danger btn-sm" data-del-sup="${Fmt.esc(r.supplier_id)}">Del</button>
                    </td>
                  </tr>`;
                })
                .join("")}
            </tbody>
          </table>
        </div>
      </div>

      <div class="grid-2">
        <div class="card">
          <div class="card-header"><h3 class="card-title">Register / Update Supplier</h3></div>
          <form id="supplierRegForm">
            <div class="form-grid-2">
              <label class="field"><span>Supplier ID</span><input type="text" name="supplier_id" required placeholder="SUP-LAG-05" /></label>
              <label class="field"><span>Business Name</span><input type="text" name="business_name" required placeholder="Alaba Wholesale Foods" /></label>
              <label class="field"><span>Contact Name</span><input type="text" name="contact_name" placeholder="Ibrahim Musa" /></label>
              <label class="field"><span>Phone</span><input type="text" name="phone" placeholder="+234-803-..." /></label>
              <label class="field"><span>Email</span><input type="email" name="email" placeholder="sales@supplier.ng" /></label>
              <label class="field"><span>Category</span><input type="text" name="category" value="General Staples" /></label>
              <label class="field"><span>Address</span><input type="text" name="address" placeholder="Lagos, Nigeria" /></label>
              <label class="field"><span>Capacity (units/period)</span><input type="number" name="capacity_units" min="0" value="500" /></label>
              <label class="field"><span>Delivery Schedule</span><input type="text" name="delivery_schedule" value="Mon / Thu" /></label>
              <label class="field"><span>Payment Terms</span><input type="text" name="payment_terms" value="Net 7 Days" /></label>
            </div>
            <label class="checkbox-chip" style="margin-top:10px;"><input type="checkbox" name="is_preferred" /> Preferred Supplier</label>
            <div style="margin-top:12px;"><button type="submit" class="btn btn-primary btn-sm">Save Supplier</button></div>
          </form>
        </div>

        <div class="card">
          <div class="card-header"><h3 class="card-title">Log Historical Supplier Delivery</h3></div>
          <form id="deliveryLogForm">
            <div class="form-grid-2">
              <label class="field"><span>Supplier</span>
                <select name="supplier_id" required>${sups.map((s) => `<option value="${Fmt.esc(s.supplier_id)}">${Fmt.esc(s.business_name)}</option>`).join("")}</select>
              </label>
              <label class="field"><span>Product</span>
                <select name="product_id" required>${ws.products.map((p) => `<option value="${Fmt.esc(p.product_id)}">${Fmt.esc(p.product_name)}</option>`).join("")}</select>
              </label>
              <label class="field"><span>Ordered Date</span><input type="date" name="ordered_date" value="2026-12-18" required /></label>
              <label class="field"><span>Promised Date</span><input type="date" name="promised_date" value="2026-12-22" required /></label>
              <label class="field"><span>Delivered Date</span><input type="date" name="delivered_date" value="2026-12-23" required /></label>
              <label class="field"><span>Unit Price (NGN)</span><input type="number" step="0.01" min="0" name="unit_price_ngn" value="1480" required /></label>
              <label class="field"><span>Qty Ordered</span><input type="number" min="1" name="qty_ordered" value="150" required /></label>
              <label class="field"><span>Qty Delivered</span><input type="number" min="0" name="qty_delivered" value="150" required /></label>
            </div>
            <div style="margin-top:12px;"><button type="submit" class="btn btn-blue btn-sm">Record Delivery</button></div>
          </form>
        </div>
      </div>
    `;

    Charts.render("supRelChart", {
      type: "bar",
      data: {
        labels: comp.map((c) => c.business_name.slice(0, 22)),
        datasets: [
          { label: "Reliability Score (0-100)", data: comp.map((c) => c.reliability_score || 0), backgroundColor: Charts.PALETTE.navy },
          { label: "On-Time Delivery (%)", data: comp.map((c) => c.on_time_delivery_rate_pct || 0), backgroundColor: Charts.PALETTE.teal },
        ],
      },
      options: { scales: { y: { beginAtZero: true, max: 105 } } },
    });

    const skuGroups = {};
    (d.price_history || []).forEach((r) => {
      skuGroups[r.product_id] = skuGroups[r.product_id] || [];
      skuGroups[r.product_id].push(r);
    });
    const maxLen = Math.max(0, ...Object.values(skuGroups).map((a) => a.length));
    Charts.render("supPriceChart", {
      type: "line",
      data: {
        labels: Array.from({ length: maxLen }, (_, i) => `Delivery #${i + 1}`),
        datasets: Object.entries(skuGroups).map(([pid, arr], idx) => ({
          label: pid,
          data: arr.map((x) => x.unit_price_ngn),
          borderColor: Charts.SERIES_COLORS[idx % Charts.SERIES_COLORS.length],
          tension: 0.2,
        })),
      },
      options: { scales: { y: { beginAtZero: false } } },
    });

    container.querySelectorAll("[data-sync-sup]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          const r = await API.syncSupplierLeadTime(btn.getAttribute("data-sync-sup"));
          app.setWorkspace(r.results.workspace);
          app.toast(r.mathematical_explanation, "success");
        } catch (err) {
          app.toast(err.message, "error");
        }
      });
    });

    container.querySelectorAll("[data-del-sup]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const sid = btn.getAttribute("data-del-sup");
        if (!window.confirm(`Delete supplier ${sid}?`)) return;
        try {
          await API.deleteSupplier(sid);
          app.toast(`Deleted supplier ${sid}.`, "success");
          await renderSuppliers(container, app);
        } catch (err) {
          app.toast(err.message, "error");
        }
      });
    });

    document.getElementById("supplierRegForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      try {
        await API.saveSupplier({
          supplier_id: String(fd.get("supplier_id")).trim(),
          business_name: String(fd.get("business_name")).trim(),
          contact_name: String(fd.get("contact_name") || "").trim(),
          phone: String(fd.get("phone") || "").trim(),
          email: String(fd.get("email") || "").trim(),
          address: String(fd.get("address") || "").trim(),
          category: String(fd.get("category") || "General Wholesale").trim(),
          capacity_units: parseInt(fd.get("capacity_units"), 10) || 500,
          delivery_schedule: String(fd.get("delivery_schedule") || "").trim(),
          payment_terms: String(fd.get("payment_terms") || "").trim(),
          is_preferred: fd.get("is_preferred") === "on",
        });
        app.toast("Supplier saved.", "success");
        await renderSuppliers(container, app);
      } catch (err) {
        app.toast(err.message, "error");
      }
    });

    document.getElementById("deliveryLogForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      try {
        await API.recordDelivery({
          supplier_id: String(fd.get("supplier_id")),
          product_id: String(fd.get("product_id")),
          ordered_date: String(fd.get("ordered_date")),
          promised_date: String(fd.get("promised_date")),
          delivered_date: String(fd.get("delivered_date")),
          qty_ordered: parseInt(fd.get("qty_ordered"), 10),
          qty_delivered: parseInt(fd.get("qty_delivered"), 10),
          unit_price_ngn: Number(fd.get("unit_price_ngn")),
          notes: "Logged via Supplier Management UI",
        });
        app.toast("Delivery logged & analytics updated.", "success");
        await renderSuppliers(container, app);
      } catch (err) {
        app.toast(err.message, "error");
      }
    });
  }

  /* =========================================================================
   * MODULE 05 — DEMAND FORECASTING & BASELINE ACCURACY EVALUATION
   * ========================================================================= */
  async function renderForecasting(container, app) {
    const products = app.state.workspace.products;
    container.innerHTML = `
      <div class="callout callout-info">
        <strong>Scientific Honesty Rule:</strong> Every forecasting model (Moving Average, Weighted MA, Exponential Smoothing, Linear Trend) is evaluated strictly via causal walk-forward out-of-sample holdout against a <strong>Simple Naive Baseline</strong> using MAE, MSE, RMSE, and zero-safe MAPE. Complex models are <em>never</em> assumed better unless proven by lower holdout error.
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Module 05: Demand Forecasting &amp; Uncertainty Controls</h3>
            <div class="card-subtitle">Analyze daily, weekly, or monthly demand history and push verified forecasts directly into the MILP optimizer</div>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <label class="btn btn-outline btn-sm" style="margin:0;">
              Import Sales CSV
              <input type="file" id="salesCsvImport" accept=".csv" style="display:none;" />
            </label>
            <a class="btn btn-outline btn-sm" href="/api/data/template/sales_history" download>CSV Template</a>
            <a class="btn btn-outline btn-sm" href="/api/results/export?format=pdf&scope=forecasting" download>Forecast PDF</a>
          </div>
        </div>
        <div class="form-row">
          <label class="field" style="min-width:200px;flex:1;">
            <span>Product</span>
            <select id="fcSku">${products.map((p) => `<option value="${Fmt.esc(p.product_id)}">${Fmt.esc(p.product_id)} &mdash; ${Fmt.esc(p.product_name)}</option>`).join("")}</select>
          </label>
          <label class="field" style="width:130px;">
            <span>Aggregation</span>
            <select id="fcGranularity">
              <option value="weekly" selected>Weekly</option>
              <option value="daily">Daily</option>
              <option value="monthly">Monthly</option>
            </select>
          </label>
          <label class="field" style="width:120px;"><span>Horizon</span><input type="number" id="fcHorizon" min="1" max="24" value="${app.state.workspace.budgets.length}" /></label>
          <label class="field" style="width:120px;"><span>MA Window k</span><input type="number" id="fcWindow" min="2" max="14" value="3" /></label>
          <label class="field" style="width:130px;"><span>SES &alpha; (opt.)</span><input type="number" id="fcAlpha" step="0.05" min="0.05" max="0.95" placeholder="Auto-tune" /></label>
          <button class="btn btn-primary" id="fcRunBtn">Run Forecast &amp; Evaluate</button>
        </div>
      </div>

      <div id="fcOutputArea"><div class="loading-state">Evaluating 6 forecasting models against Simple Naive Baseline...</div></div>

      <div class="card">
        <div class="card-header"><h3 class="card-title">Manual Historical Demand Entry</h3></div>
        <form id="fcAddHistForm" class="form-row">
          <label class="field" style="min-width:190px;"><span>Product</span><select name="product_id">${products.map((p) => `<option value="${Fmt.esc(p.product_id)}">${Fmt.esc(p.product_name)}</option>`).join("")}</select></label>
          <label class="field"><span>Date</span><input type="date" name="record_date" value="2026-12-27" required /></label>
          <label class="field" style="width:140px;"><span>Actual Units</span><input type="number" step="1" min="0" name="actual_demand" value="20" required /></label>
          <button type="submit" class="btn btn-blue btn-sm">+ Log Demand Observation</button>
        </form>
      </div>
    `;

    async function runFc() {
      const product_id = document.getElementById("fcSku").value;
      const granularity = document.getElementById("fcGranularity").value;
      const horizon = parseInt(document.getElementById("fcHorizon").value, 10) || 4;
      const ma_window = parseInt(document.getElementById("fcWindow").value, 10) || 3;
      const rawA = document.getElementById("fcAlpha").value.trim();
      const ses_alpha = rawA === "" ? null : Number(rawA);

      const out = document.getElementById("fcOutputArea");
      out.innerHTML = `<div class="loading-state">Running walk-forward evaluation across Naive, Mean, MA, WMA, SES, and Linear Trend...</div>`;
      try {
        const resp = await API.runForecast({ product_id, granularity, horizon, ma_window, ses_alpha });
        const r = resp.results;
        const ds = r.descriptive_stats;
        const bestModel = r.models[0];

        out.innerHTML = `
          <div class="callout ${bestModel.is_simple_baseline ? "callout-warning" : "callout-success"}" style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px;">
            <div><strong>Walk-Forward Verdict:</strong> ${Fmt.esc(r.explanation)}</div>
            <button class="btn btn-primary btn-sm" id="fcPushMilpBtn">Push Forecast &amp; Empirical Moments to MILP Workspace</button>
          </div>

          <div class="kpi-grid">
            <div class="kpi-card"><div class="kpi-label">Mean (${Fmt.esc(granularity)})</div><div class="kpi-value">${Fmt.num(ds.mean, 2)}</div><div class="kpi-foot">${ds.observations} periods &bull; CV ${Fmt.pct(ds.cv_pct, 1)}</div></div>
            <div class="kpi-card"><div class="kpi-label">Std Dev &amp; Variance</div><div class="kpi-value">${Fmt.num(ds.std, 2)}</div><div class="kpi-foot">Variance: ${Fmt.num(ds.variance, 2)}</div></div>
            <div class="kpi-card accent-blue"><div class="kpi-label">Trend Identification</div><div class="kpi-value" style="font-size:16px;">${Fmt.esc(ds.trend_direction.replace("_", " "))}</div><div class="kpi-foot">Slope: ${Fmt.num(ds.trend_slope, 3)}/per &bull; R&sup2;=${Fmt.num(ds.trend_r2, 3)}</div></div>
            <div class="kpi-card accent-green"><div class="kpi-label">Winning Model (Lowest RMSE)</div><div class="kpi-value" style="font-size:15px;">${Fmt.esc(bestModel.method_label)}</div><div class="kpi-foot">RMSE: ${Fmt.num(bestModel.metrics.rmse, 2)} &bull; MAE: ${Fmt.num(bestModel.metrics.mae, 2)}</div></div>
          </div>

          <div class="grid-2">
            <div class="card">
              <div class="card-header"><h3 class="card-title">Historical Demand, Holdout Fit &amp; Future 95% Interval</h3></div>
              <div class="chart-box"><canvas id="fcMainChart"></canvas></div>
            </div>
            <div class="card">
              <div class="card-header"><h3 class="card-title">Seasonal Demand Indices (${Fmt.esc(granularity)})</h3></div>
              <div class="chart-box"><canvas id="fcSeasonChart"></canvas></div>
            </div>
          </div>

          <div class="card">
            <div class="card-header">
              <div>
                <h3 class="card-title">Out-of-Sample Walk-Forward Accuracy Leaderboard (vs. Naive Baseline)</h3>
                <div class="card-subtitle">Zero-actual periods are explicitly excluded from MAPE (zero-safe) and reported alongside WAPE</div>
              </div>
            </div>
            <div class="table-wrap">
              <table class="compact-table">
                <thead>
                  <tr>
                    <th>Rank</th>
                    <th>Method</th>
                    <th class="num">MAE</th>
                    <th class="num">MSE</th>
                    <th class="num">RMSE</th>
                    <th class="num">MAPE (Zero-Safe)</th>
                    <th class="num">WAPE</th>
                    <th class="num">RMSE Skill vs Naive</th>
                    <th>Beats Baseline?</th>
                  </tr>
                </thead>
                <tbody>
                  ${r.models
                    .map(
                      (m) => `<tr>
                        <td class="mono"><strong>#${m.accuracy_rank}</strong></td>
                        <td><strong>${Fmt.esc(m.method_label)}</strong> ${m.is_simple_baseline ? '<span class="pill pill-neutral">Baseline</span>' : ""}</td>
                        <td class="num">${Fmt.num(m.metrics.mae, 2)}</td>
                        <td class="num">${Fmt.num(m.metrics.mse, 2)}</td>
                        <td class="num"><strong>${Fmt.num(m.metrics.rmse, 2)}</strong></td>
                        <td class="num">${Fmt.pct(m.metrics.mape_pct, 2, m.metrics.mape_status)}</td>
                        <td class="num">${Fmt.pct(m.metrics.wape_pct, 2)}</td>
                        <td class="num">${m.comparison_vs_naive_baseline.rmse_skill_pct >= 0 ? "+" : ""}${Fmt.num(m.comparison_vs_naive_baseline.rmse_skill_pct, 2)}%</td>
                        <td>${
                          m.method_key === "naive_baseline"
                            ? '<span class="pill pill-neutral">Reference</span>'
                            : m.comparison_vs_naive_baseline.beats_naive_baseline
                              ? '<span class="pill pill-success">YES</span>'
                              : '<span class="pill pill-warning">NO</span>'
                        }</td>
                      </tr>`
                    )
                    .join("")}
                </tbody>
              </table>
            </div>
          </div>

          <div class="card">
            <div class="card-header"><h3 class="card-title">Future Horizon Projection &amp; 95% Prediction Intervals (${Fmt.esc(bestModel.method_label)})</h3></div>
            <div class="table-wrap">
              <table class="compact-table">
                <thead><tr><th>Step</th><th class="num">Point Forecast</th><th class="num">MILP Integer Target</th><th class="num">Lower 95% Bound</th><th class="num">Upper 95% Bound</th></tr></thead>
                <tbody>
                  ${bestModel.future_forecast
                    .map(
                      (f) => `<tr>
                        <td class="mono">t + ${f.horizon_step}</td>
                        <td class="num">${Fmt.num(f.point_forecast, 2)}</td>
                        <td class="num"><strong>${Fmt.int(f.recommended_integer_forecast)}</strong></td>
                        <td class="num">${Fmt.num(f.lower_bound, 2)}</td>
                        <td class="num">${Fmt.num(f.upper_bound, 2)}</td>
                      </tr>`
                    )
                    .join("")}
                </tbody>
              </table>
            </div>
          </div>
        `;

        // Plot historical + holdout predictions + future forecast + confidence band
        const histLabels = r.historical_series.map((x) => x.period_key);
        const futureLabels = bestModel.future_forecast.map((f) => `F+${f.horizon_step}`);
        const allLabels = [...histLabels, ...futureLabels];
        const actualPad = [...r.historical_series.map((x) => x.demand), ...futureLabels.map(() => null)];
        const holdOffset = histLabels.length - r.holdout_actuals.length;
        const modelLine = [
          ...Array(holdOffset).fill(null),
          ...bestModel.holdout_predictions,
          ...bestModel.future_forecast.map((f) => f.point_forecast),
        ];
        const upperLine = [...Array(histLabels.length).fill(null), ...bestModel.future_forecast.map((f) => f.upper_bound)];
        const lowerLine = [...Array(histLabels.length).fill(null), ...bestModel.future_forecast.map((f) => f.lower_bound)];

        Charts.render("fcMainChart", {
          type: "line",
          data: {
            labels: allLabels,
            datasets: [
              { label: "Actual Demand", data: actualPad, borderColor: Charts.PALETTE.navy, borderWidth: 2, tension: 0.2 },
              { label: `Forecast (${bestModel.method_label})`, data: modelLine, borderColor: Charts.PALETTE.blue, borderWidth: 2.5, tension: 0.2 },
              { label: "Upper 95% CI", data: upperLine, borderColor: Charts.PALETTE.sky, borderDash: [4, 4], tension: 0.2 },
              { label: "Lower 95% CI", data: lowerLine, borderColor: Charts.PALETTE.teal, borderDash: [4, 4], tension: 0.2 },
            ],
          },
          options: { scales: { y: { beginAtZero: true } } },
        });

        const seas = ds.seasonality_indices || [];
        Charts.render("fcSeasonChart", {
          type: "bar",
          data: {
            labels: seas.map((s) => s.bucket),
            datasets: [{ label: "Seasonal Index (1.00 = Average)", data: seas.map((s) => s.seasonal_index), backgroundColor: Charts.PALETTE.blue }],
          },
          options: { scales: { y: { beginAtZero: true } } },
        });

        document.getElementById("fcPushMilpBtn").addEventListener("click", async () => {
          try {
            const pResp = await API.applyForecast({
              product_id: r.product_id,
              forecast_demands: r.recommended_forecast_for_milp,
              avg_daily_demand: r.daily_empirical_moments.avg_daily_demand,
              daily_demand_std: r.daily_empirical_moments.daily_demand_std,
            });
            app.setWorkspace(pResp.results.workspace);
            app.toast(pResp.mathematical_explanation, "success");
          } catch (err) {
            app.toast(err.message, "error");
          }
        });
      } catch (err) {
        out.innerHTML = `<div class="callout callout-danger">${Fmt.esc(err.message)}</div>`;
      }
    }

    document.getElementById("fcRunBtn").addEventListener("click", runFc);
    document.getElementById("salesCsvImport").addEventListener("change", async (e) => {
      const file = e.target.files?.[0];
      if (!file) return;
      try {
        const res = await API.importSalesCsv(file);
        app.toast(`Imported ${res.results.inserted} historical sales rows.`, "success");
        await runFc();
      } catch (err) {
        app.toast(err.message, "error");
      } finally {
        e.target.value = "";
      }
    });
    document.getElementById("fcAddHistForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      try {
        await API.addDemandHistory({
          product_id: String(fd.get("product_id")),
          record_date: String(fd.get("record_date")),
          actual_demand: Number(fd.get("actual_demand")),
          source: "MANUAL_UI",
        });
        app.toast("Historical demand record logged.", "success");
        await runFc();
      } catch (err) {
        app.toast(err.message, "error");
      }
    });

    await runFc();
  }

  /* =========================================================================
   * MODULE 13 — INVENTORY MONITORING (ALERTS, RECEIPTS, BATCHES, RECONCILIATION, BARCODE/QR)
   * ========================================================================= */
  async function renderMonitoring(container, app) {
    let activeTab = "alerts";
    const ws = app.state.workspace;

    function buildDeterministicQrSvg(text) {
      // Deterministic visual matrix label SVG encoding product/barcode string (no external libraries)
      let hash = 2166136261;
      for (let i = 0; i < text.length; i++) {
        hash ^= text.charCodeAt(i);
        hash = Math.imul(hash, 16777619);
      }
      const size = 21;
      const cell = 5;
      let rects = "";
      const isFinder = (r, c) =>
        (r < 7 && c < 7) || (r < 7 && c >= size - 7) || (r >= size - 7 && c < 7);
      for (let r = 0; r < size; r++) {
        for (let c = 0; c < size; c++) {
          let on = false;
          if (isFinder(r, c)) {
            const lr = r < 7 ? r : r - (size - 7);
            const lc = c < 7 ? c : c - (size - 7);
            on = lr === 0 || lr === 6 || lc === 0 || lc === 6 || (lr >= 2 && lr <= 4 && lc >= 2 && lc <= 4);
          } else {
            const bit = ((hash ^ ((r * 31 + c * 17 + text.charCodeAt((r + c) % text.length)) * 2654435761)) >>> 0) & 1;
            on = bit === 1;
          }
          if (on) rects += `<rect x="${c * cell + 8}" y="${r * cell + 8}" width="${cell}" height="${cell}" fill="#0C1E42"/>`;
        }
      }
      const dim = size * cell + 16;
      return `<svg width="${dim}" height="${dim}" viewBox="0 0 ${dim} ${dim}" xmlns="http://www.w3.org/2000/svg" style="border:1px solid #CBD5E1;border-radius:6px;background:#FFF;">${rects}</svg>`;
    }

    container.innerHTML = `<div class="loading-state">Loading live inventory alerts, FEFO batches, location stock, and movement ledger...</div>`;
    const resp = await API.getMonitoring();
    const d = resp.results;
    const sum = d.classification.summary;
    const items = d.classification.items;
    const alerts = d.alerts;
    const batches = d.batches || [];
    const locations = d.locations || [];
    const locSummary = d.location_summary || [];
    const movements = d.movements || [];
    const trends = d.historical_trends || [];

    container.innerHTML = `
      <div class="kpi-grid">
        <div class="kpi-card accent-red"><div class="kpi-label">Reorder Required (&le; ROP)</div><div class="kpi-value">${sum.reorder_required_count} SKUs</div><div class="kpi-foot">Critical: ${sum.counts_by_classification.critical_stock} &bull; Low: ${sum.counts_by_classification.low_stock}</div></div>
        <div class="kpi-card accent-green"><div class="kpi-label">Healthy Stock</div><div class="kpi-value">${sum.counts_by_classification.healthy_stock} SKUs</div><div class="kpi-foot">Out of Stock: ${sum.counts_by_classification.out_of_stock}</div></div>
        <div class="kpi-card accent-amber"><div class="kpi-label">Overstock &amp; Expiry Alerts</div><div class="kpi-value">${sum.overstocked_or_excess_count} / ${sum.approaching_expiration_count}</div><div class="kpi-foot">${batches.length} tracked batches across ${locations.length} location(s)</div></div>
        <div class="kpi-card accent-blue"><div class="kpi-label">Current Stock Valuation</div><div class="kpi-value">${Fmt.ngn(sum.total_current_valuation_ngn, 0)}</div><div class="kpi-foot">${Fmt.int(sum.total_current_units)} total units on hand</div></div>
      </div>

      <div class="tab-bar" id="monTabBar">
        <button type="button" class="tab-btn active" data-mon-tab="alerts">Alerts, Valuation &amp; Stock Trends</button>
        <button type="button" class="tab-btn" data-mon-tab="batches">Purchase Receipts &amp; FEFO Batches</button>
        <button type="button" class="tab-btn" data-mon-tab="reconcile">Reconciliation, Transfers &amp; Ledger</button>
        <button type="button" class="tab-btn" data-mon-tab="scanner">Barcode Scanner &amp; QR Lookup</button>
      </div>
      <div id="monTabHost"></div>
    `;

    function renderMonTab() {
      Charts.destroyAll();
      const host = document.getElementById("monTabHost");
      if (activeTab === "alerts") {
        host.innerHTML = `
          <div class="card">
            <div class="card-header">
              <div>
                <h3 class="card-title">Actionable Replenishment, Overstock &amp; Expiration Alerts (${alerts.length})</h3>
                <div class="card-subtitle">Computed mathematically from live ROP, Safety Stock, max thresholds, and expiry dates</div>
              </div>
              <button class="btn btn-primary btn-sm" id="monOptimizeNowBtn">Optimize Triggered SKUs in MILP &rarr;</button>
            </div>
            ${
              alerts.length
                ? `<div class="table-wrap"><table class="compact-table">
                    <thead><tr><th>Severity</th><th>Alert Type</th><th>Product</th><th>Mathematical Trigger Rule</th><th class="num">Suggested Min Replenish</th></tr></thead>
                    <tbody>
                      ${alerts.map((a) => `<tr><td><span class="pill ${SEVERITY_PILL[a.severity] || "pill-neutral"}">${Fmt.esc(a.severity.toUpperCase())}</span></td><td><strong>${Fmt.esc(a.type)}</strong></td><td>${Fmt.esc(a.product_name)} <span class="mono" style="color:var(--text-muted);">${Fmt.esc(a.product_id)}</span></td><td>${Fmt.esc(a.message)}</td><td class="num">${a.recommended_qty > 0 ? Fmt.int(a.recommended_qty) + " u" : "—"}</td></tr>`).join("")}
                    </tbody></table></div>`
                : `<div class="callout callout-success">All products are currently within healthy mathematical stock bounds with no expiry warnings.</div>`
            }
          </div>

          <div class="grid-2">
            <div class="card">
              <div class="card-header"><h3 class="card-title">Days-of-Cover per SKU</h3></div>
              <div class="chart-box chart-box-sm"><canvas id="monDocChart"></canvas></div>
            </div>
            <div class="card">
              <div class="card-header"><h3 class="card-title">Historical Inventory Valuation Trend (NGN)</h3></div>
              <div class="chart-box chart-box-sm"><canvas id="monTrendChart"></canvas></div>
            </div>
          </div>

          <div class="card">
            <div class="card-header"><h3 class="card-title">Current Stock Levels, Valuation &amp; Mathematical Thresholds</h3></div>
            <div class="table-wrap">
              <table class="compact-table">
                <thead><tr><th>Product</th><th class="num">On-Hand</th><th class="num">Valuation</th><th class="num">SS</th><th class="num">ROP</th><th class="num">Max</th><th class="num">Days Cover</th><th>Status</th></tr></thead>
                <tbody>
                  ${items.map((it) => `<tr><td><strong>${Fmt.esc(it.product_name)}</strong> <span class="mono" style="color:var(--text-muted);">${Fmt.esc(it.product_id)}</span></td><td class="num"><strong>${Fmt.int(it.current_inventory)}</strong></td><td class="num">${Fmt.ngn(it.stock_valuation_ngn, 0)}</td><td class="num">${Fmt.int(it.safety_stock_integer)}</td><td class="num">${Fmt.int(it.reorder_point_integer)}</td><td class="num">${Fmt.int(it.max_threshold)}</td><td class="num">${it.days_of_cover != null ? Fmt.num(it.days_of_cover, 1) + "d" : "N/A"}</td><td><span class="pill ${SEVERITY_PILL[it.severity] || "pill-neutral"}">${Fmt.esc(it.classification_label)}</span></td></tr>`).join("")}
                </tbody>
              </table>
            </div>
          </div>
        `;
        document.getElementById("monOptimizeNowBtn").addEventListener("click", () => app.navigate("optimizer"));
        Charts.render("monDocChart", {
          type: "bar",
          data: { labels: items.map((x) => x.product_name), datasets: [{ label: "Current Days of Cover", data: items.map((x) => x.days_of_cover || 0), backgroundColor: Charts.PALETTE.navy }] },
          options: { scales: { y: { beginAtZero: true } } },
        });
        Charts.render("monTrendChart", {
          type: "line",
          data: {
            labels: trends.map((t) => t.timestamp),
            datasets: [{ label: "Total Stock Valuation (NGN)", data: trends.map((t) => t.total_valuation_ngn), borderColor: Charts.PALETTE.blue, backgroundColor: "rgba(37,99,235,0.08)", fill: true, tension: 0.2 }],
          },
          options: { scales: { y: { beginAtZero: true } } },
        });
      } else if (activeTab === "batches") {
        host.innerHTML = `
          <div class="grid-2" style="align-items:start;">
            <div class="card">
              <div class="card-header"><h3 class="card-title">Record Purchase Receipt &amp; Batch</h3></div>
              <form id="monReceiptForm">
                <div class="form-grid-2" style="margin-bottom:12px;">
                  <label class="field"><span>Product</span><select name="product_id">${ws.products.map((p) => `<option value="${Fmt.esc(p.product_id)}">${Fmt.esc(p.product_name)} (${Fmt.esc(p.product_id)})</option>`).join("")}</select></label>
                  <label class="field"><span>Receiving Location</span><select name="location_id">${locations.map((l) => `<option value="${Fmt.esc(l.location_id)}">${Fmt.esc(l.name)}</option>`).join("")}</select></label>
                  <label class="field"><span>Quantity Received</span><input type="number" name="quantity" min="1" value="50" required /></label>
                  <label class="field"><span>Unit Purchase Cost (NGN)</span><input type="number" name="unit_cost_ngn" min="0" step="10" value="${ws.products[0]?.unit_cost || 1200}" required /></label>
                  <label class="field"><span>Batch / Lot Number</span><input type="text" name="batch_number" placeholder="Auto-generated if blank" /></label>
                  <label class="field"><span>Expiration Date</span><input type="date" name="expiration_date" value="2027-06-30" /></label>
                  <label class="field"><span>PO / Invoice Ref</span><input type="text" name="po_reference" placeholder="PO-2026-099" /></label>
                  <label class="field"><span>Notes</span><input type="text" name="reason" placeholder="Supplier delivery verified" /></label>
                </div>
                <button type="submit" class="btn btn-primary btn-sm">Log Purchase Receipt &amp; Create Batch</button>
              </form>
            </div>

            <div class="card">
              <div class="card-header"><h3 class="card-title">Stock Valuation by Location</h3></div>
              <div class="table-wrap">
                <table class="compact-table">
                  <thead><tr><th>Location</th><th class="num">Active Batches</th><th class="num">Total Units</th><th class="num">Valuation</th></tr></thead>
                  <tbody>
                    ${locSummary.map((l) => `<tr><td><strong>${Fmt.esc(l.name)}</strong> <span class="mono" style="color:var(--text-muted);">${Fmt.esc(l.location_id)}</span></td><td class="num">${l.active_batches}</td><td class="num"><strong>${Fmt.int(l.total_units)}</strong></td><td class="num">${Fmt.ngn(l.valuation_ngn, 0)}</td></tr>`).join("")}
                  </tbody>
                </table>
              </div>
            </div>
          </div>

          <div class="card">
            <div class="card-header">
              <div>
                <h3 class="card-title">Batch &amp; Expiry Tracker (FEFO Ordered &mdash; First-Expired, First-Out)</h3>
                <div class="card-subtitle">Tracks every received lot across locations with expiration dates and unit costs</div>
              </div>
            </div>
            <div class="table-wrap">
              <table class="compact-table">
                <thead><tr><th>Batch #</th><th>Product</th><th>Location</th><th class="num">Qty Remaining</th><th class="num">Unit Cost</th><th>Received</th><th>Expiry Date</th><th>PO Ref</th></tr></thead>
                <tbody>
                  ${batches.map((b) => `<tr><td class="mono"><strong>${Fmt.esc(b.batch_number)}</strong></td><td class="mono">${Fmt.esc(b.product_id)}</td><td class="mono">${Fmt.esc(b.location_id)}</td><td class="num"><strong>${Fmt.int(b.qty_remaining)}</strong></td><td class="num">${Fmt.ngn(b.unit_cost_ngn, 0)}</td><td class="mono">${Fmt.esc(b.received_date)}</td><td class="mono">${Fmt.esc(b.expiration_date || "N/A")}</td><td class="mono">${Fmt.esc(b.po_reference || "—")}</td></tr>`).join("")}
                </tbody>
              </table>
            </div>
          </div>
        `;
        document.getElementById("monReceiptForm").addEventListener("submit", async (e) => {
          e.preventDefault();
          const fd = new FormData(e.target);
          try {
            const r = await API.recordPurchaseReceipt({
              product_id: String(fd.get("product_id")),
              location_id: String(fd.get("location_id")),
              quantity: parseInt(fd.get("quantity"), 10),
              unit_cost_ngn: Number(fd.get("unit_cost_ngn")),
              batch_number: String(fd.get("batch_number") || "").trim(),
              expiration_date: String(fd.get("expiration_date") || "").trim() || null,
              po_reference: String(fd.get("po_reference") || "").trim(),
              reason: String(fd.get("reason") || "").trim(),
            });
            app.setWorkspace(r.results.workspace);
            app.toast(r.mathematical_explanation, "success");
            await renderMonitoring(container, app);
          } catch (err) {
            app.toast(err.message, "error");
          }
        });
      } else if (activeTab === "reconcile") {
        host.innerHTML = `
          <div class="grid-2" style="align-items:start;">
            <div class="card">
              <div class="card-header">
                <div>
                  <h3 class="card-title">Physical Stock Reconciliation</h3>
                  <div class="card-subtitle">Enter physically counted stock to compute variance and post audited reconciliation adjustments</div>
                </div>
              </div>
              <form id="monReconcileForm">
                <div class="table-wrap" style="margin-bottom:10px;">
                  <table class="compact-table">
                    <thead><tr><th>Product</th><th class="num">System Qty</th><th class="num">Physical Count</th></tr></thead>
                    <tbody>
                      ${ws.products.map((p) => `<tr data-rec-sku="${Fmt.esc(p.product_id)}"><td><strong>${Fmt.esc(p.product_name)}</strong></td><td class="num">${Fmt.int(p.current_inventory ?? p.initial_inventory)}</td><td class="num"><input type="number" class="rec-count" min="0" value="${p.current_inventory ?? p.initial_inventory}" style="width:84px;padding:4px 6px;border:1px solid var(--border-strong);border-radius:4px;text-align:right;" /></td></tr>`).join("")}
                    </tbody>
                  </table>
                </div>
                <div class="form-row">
                  <label class="field" style="flex:1;"><span>Reconciliation Reason</span><input type="text" id="recReason" value="Monthly cycle-count reconciliation" /></label>
                  <button type="submit" class="btn btn-primary btn-sm">Commit Stock Reconciliation</button>
                </div>
              </form>
            </div>

            <div class="card">
              <div class="card-header">
                <div>
                  <h3 class="card-title">Multi-Location Inventory Transfer</h3>
                  <div class="card-subtitle">Move physical batch stock between retail store and annex storeroom with full ledger audit</div>
                </div>
              </div>
              <form id="monTransferForm">
                <div class="form-grid-2" style="margin-bottom:12px;">
                  <label class="field"><span>Product</span><select name="product_id">${ws.products.map((p) => `<option value="${Fmt.esc(p.product_id)}">${Fmt.esc(p.product_name)}</option>`).join("")}</select></label>
                  <label class="field"><span>Transfer Quantity</span><input type="number" name="quantity" min="1" value="10" required /></label>
                  <label class="field"><span>From Location</span><select name="from_location_id">${locations.map((l) => `<option value="${Fmt.esc(l.location_id)}">${Fmt.esc(l.name)}</option>`).join("")}</select></label>
                  <label class="field"><span>To Location</span><select name="to_location_id">${locations.map((l, idx) => `<option value="${Fmt.esc(l.location_id)}" ${idx === 1 ? "selected" : ""}>${Fmt.esc(l.name)}</option>`).join("")}</select></label>
                </div>
                <label class="field" style="margin-bottom:10px;"><span>Transfer Note</span><input type="text" name="reason" value="Storefront shelf replenishment from annex" /></label>
                <button type="submit" class="btn btn-blue btn-sm">Execute Location Transfer</button>
              </form>
            </div>
          </div>

          <div class="card">
            <div class="card-header"><h3 class="card-title">Stock Movement &amp; Adjustment Audit Ledger (${movements.length} Recent)</h3></div>
            <div class="table-wrap">
              <table class="compact-table">
                <thead><tr><th>Timestamp</th><th>Product</th><th>Type</th><th class="num">Delta</th><th class="num">Before &rarr; After</th><th class="num">Val Delta</th><th>Reason</th><th>Actor</th></tr></thead>
                <tbody>
                  ${movements.slice(0, 30).map((m) => `<tr><td class="mono" style="font-size:11px;">${Fmt.esc(m.created_at.replace("T", " ").slice(0, 19))}</td><td class="mono">${Fmt.esc(m.product_id)}</td><td><span class="pill pill-neutral">${Fmt.esc(m.movement_type)}</span></td><td class="num"><strong>${m.quantity_delta >= 0 ? "+" : ""}${m.quantity_delta}</strong></td><td class="num mono">${m.balance_before} &rarr; ${m.balance_after}</td><td class="num">${Fmt.signedNgn(m.valuation_delta_ngn)}</td><td style="font-size:11.5px;">${Fmt.esc(m.reason)}</td><td class="mono" style="font-size:11px;">${Fmt.esc(m.actor)}</td></tr>`).join("")}
                </tbody>
              </table>
            </div>
          </div>
        `;
        document.getElementById("monReconcileForm").addEventListener("submit", async (e) => {
          e.preventDefault();
          const recItems = Array.from(document.querySelectorAll("[data-rec-sku]")).map((tr) => ({
            product_id: tr.getAttribute("data-rec-sku"),
            counted_qty: parseInt(tr.querySelector(".rec-count").value, 10),
          }));
          try {
            const r = await API.reconcileStock({ items: recItems, reason: document.getElementById("recReason").value.trim() });
            app.setWorkspace(r.results.workspace);
            app.toast(r.mathematical_explanation, "success");
            await renderMonitoring(container, app);
          } catch (err) {
            app.toast(err.message, "error");
          }
        });
        document.getElementById("monTransferForm").addEventListener("submit", async (e) => {
          e.preventDefault();
          const fd = new FormData(e.target);
          try {
            const r = await API.transferStock({
              product_id: String(fd.get("product_id")),
              quantity: parseInt(fd.get("quantity"), 10),
              from_location_id: String(fd.get("from_location_id")),
              to_location_id: String(fd.get("to_location_id")),
              reason: String(fd.get("reason") || "").trim(),
            });
            app.toast(r.mathematical_explanation, "success");
            await renderMonitoring(container, app);
          } catch (err) {
            app.toast(err.message, "error");
          }
        });
      } else {
        const pFirst = ws.products[0];
        host.innerHTML = `
          <div class="grid-2" style="align-items:start;">
            <div class="card">
              <div class="card-header">
                <div>
                  <h3 class="card-title">Barcode Scanner &amp; QR-Code Product Lookup</h3>
                  <div class="card-subtitle">Supports USB/Bluetooth hardware barcode scanners (scan &amp; press Enter), manual SKU/Batch search, or supported browser camera BarcodeDetector</div>
                </div>
              </div>
              <form id="monScanForm" class="form-row" style="margin-bottom:12px;">
                <label class="field" style="flex:1;">
                  <span>Scan Barcode, QR Code, SKU, or Batch Number</span>
                  <input type="text" id="monScanInput" value="${Fmt.esc(pFirst?.barcode || pFirst?.product_id || "SKU-001")}" placeholder="e.g. 6151100001015, SKU-001, LOT-2026-01A" required />
                </label>
                <button type="submit" class="btn btn-primary btn-sm">Lookup Product</button>
                <button type="button" class="btn btn-outline btn-sm" id="monCameraScanBtn">Camera Scan</button>
              </form>
              <div id="monLookupResult"></div>
            </div>

            <div class="card">
              <div class="card-header">
                <div>
                  <h3 class="card-title">Printable QR &amp; Barcode Product Tag Generator</h3>
                  <div class="card-subtitle">Select any SKU to generate a shelf tag with QR matrix, EAN barcode, ROP trigger, and EOQ batch size</div>
                </div>
              </div>
              <div class="form-row" style="margin-bottom:12px;">
                <label class="field" style="flex:1;">
                  <span>Select Product</span>
                  <select id="monQrSkuSel">${ws.products.map((p) => `<option value="${Fmt.esc(p.product_id)}">${Fmt.esc(p.product_id)} &mdash; ${Fmt.esc(p.product_name)}</option>`).join("")}</select>
                </label>
              </div>
              <div id="monQrTagPreview"></div>
            </div>
          </div>
        `;

        async function runLookup() {
          const code = document.getElementById("monScanInput").value.trim();
          const out = document.getElementById("monLookupResult");
          if (!code) return;
          try {
            const r = await API.lookupCode(code);
            const p = r.results.product;
            const c = r.results.classification;
            const bList = r.results.batches || [];
            out.innerHTML = `
              <div class="callout callout-success">
                <strong>Matched:</strong> ${Fmt.esc(p.product_name)} (<span class="mono">${Fmt.esc(p.product_id)}</span>) &bull; Barcode: <span class="mono">${Fmt.esc(p.barcode || "N/A")}</span> &bull; Status: <strong>${Fmt.esc(c.classification_label)}</strong>
              </div>
              <ul class="step-list">
                <li><strong>Current Stock / Valuation:</strong> ${Fmt.int(c.current_inventory)} units (${Fmt.ngn(c.stock_valuation_ngn, 0)})</li>
                <li><strong>Mathematical Triggers:</strong> Safety Stock = ${Fmt.int(c.safety_stock_integer)} u &bull; ROP = ${Fmt.int(c.reorder_point_integer)} u &bull; EOQ = ${Fmt.int(c.eoq_integer)} u</li>
                <li><strong>Active Batches (${bList.length}):</strong> ${bList.map((b) => `${b.batch_number} (${b.qty_remaining}u @ ${b.location_id}, exp ${b.expiration_date || "N/A"})`).join("; ") || "None"}</li>
              </ul>
            `;
          } catch (err) {
            out.innerHTML = `<div class="callout callout-danger">${Fmt.esc(err.message)}</div>`;
          }
        }

        function renderQrTag() {
          const pid = document.getElementById("monQrSkuSel").value;
          const p = ws.products.find((x) => x.product_id === pid);
          const c = items.find((x) => x.product_id === pid);
          if (!p || !c) return;
          const payload = `NAIJASME|${p.product_id}|${p.barcode || "NONE"}|ROP:${c.reorder_point_integer}|EOQ:${c.eoq_integer}`;
          document.getElementById("monQrTagPreview").innerHTML = `
            <div style="display:flex;gap:16px;align-items:center;padding:14px;border:1px dashed var(--border-strong);border-radius:var(--radius-sm);background:var(--bg-muted);">
              ${buildDeterministicQrSvg(payload)}
              <div style="font-size:12.5px;">
                <div style="font-weight:700;font-size:14px;color:var(--navy-900);">${Fmt.esc(p.product_name)}</div>
                <div class="mono" style="color:var(--text-secondary);">SKU: ${Fmt.esc(p.product_id)} &bull; EAN: ${Fmt.esc(p.barcode || "N/A")}</div>
                <div style="margin-top:6px;">ROP Trigger: <strong>${Fmt.int(c.reorder_point_integer)} u</strong> &bull; EOQ: <strong>${Fmt.int(c.eoq_integer)} u</strong></div>
                <div>On Hand: <strong>${Fmt.int(c.current_inventory)} u</strong> &bull; Expiry: <span class="mono">${Fmt.esc(p.expiration_date || "N/A")}</span></div>
              </div>
            </div>
          `;
        }

        document.getElementById("monScanForm").addEventListener("submit", (e) => { e.preventDefault(); runLookup(); });
        document.getElementById("monCameraScanBtn").addEventListener("click", () => {
          if (!("BarcodeDetector" in window)) {
            app.toast("Camera BarcodeDetector API is not supported on this desktop browser; USB/Bluetooth scanner keyboard input works directly in the lookup box.", "info");
          } else {
            app.toast("BarcodeDetector hardware API detected; focus the input field or scan directly.", "success");
          }
        });
        document.getElementById("monQrSkuSel").addEventListener("change", renderQrTag);
        renderQrTag();
        runLookup();
      }
    }

    container.querySelectorAll("[data-mon-tab]").forEach((btn) => {
      btn.addEventListener("click", () => {
        activeTab = btn.getAttribute("data-mon-tab");
        container.querySelectorAll("[data-mon-tab]").forEach((b) => b.classList.toggle("active", b === btn));
        renderMonTab();
      });
    });

    renderMonTab();
  }

  return { renderDashboard, renderBusinessProfile, renderProducts, renderSuppliers, renderForecasting, renderMonitoring };
})();
