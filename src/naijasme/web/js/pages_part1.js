/**
 * Page Renderers Part 1: Pages A (Landing), B (Dashboard), C (Products),
 * D (Budget), E (Math Calculator), and F (Optimization Center).
 */
const PagesPart1 = (() => {
  /* =========================================================================
   * PAGE A: LANDING PAGE
   * ========================================================================= */
  async function renderLanding(container, app) {
    const ws = app.state.workspace;
    const totalBudget = (ws?.budgets || []).reduce((a, b) => a + b, 0);
    container.innerHTML = `
      <section class="hero-panel">
        <div class="hero-kicker">Global Mathematical Modeling &amp; Innovation Challenge &bull; Optimization &amp; Decision Science</div>
        <h2>NaijaSME Optimizer: Mathematical Decision Intelligence for Small Business Inventory</h2>
        <p>
          <strong>Make Every Naira Count. Optimize Every Decision.</strong>
          Small retail enterprises operate under tight working capital, volatile customer demand, shared storage ceilings,
          and strict supplier minimums. NaijaSME Optimizer formulates and solves an exact Mixed-Integer Linear Programming
          (MILP) inventory decision model—benchmarked transparently against conventional replenishment heuristics and
          audited via Monte Carlo simulation and an independent 8-point mathematical verifier.
        </p>
        <div class="hero-actions">
          <button class="btn btn-hero-light" id="landingTrySampleBtn">Try Sample Dataset &rarr; Dashboard</button>
          <button class="btn btn-hero-ghost" id="landingOpenOptBtn">Launch MILP Optimization Center</button>
          <button class="btn btn-hero-ghost" id="landingOpenResearchBtn">Read Mathematical Model</button>
        </div>
      </section>

      <div class="grid-2">
        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">Core Research Question</h3>
              <div class="card-subtitle">Capital-constrained multi-product decision science</div>
            </div>
            <span class="pill pill-blue">Operations Research</span>
          </div>
          <p>
            <em>"Given limited purchasing capital, uncertain customer demand, storage capacity, and supplier restrictions,
            what integer quantities of different products should a small business purchase to minimize total inventory-related
            costs while maintaining an acceptable level of customer demand fulfillment?"</em>
          </p>
          <div class="equation-box">
            min Z = &Sigma;<sub>i,t</sub> ( c<sub>i</sub>q<sub>i,t</sub> + K<sub>i</sub>y<sub>i,t</sub> + h<sub>i</sub>I<sub>i,t</sub> + p<sub>i</sub>u<sub>i,t</sub> )
            <br/>s.t. I<sub>i,t</sub> = I<sub>i,t-1</sub> + q<sub>i,t</sub> - d<sub>i,t</sub> + u<sub>i,t</sub>, &nbsp; &Sigma;<sub>i</sub> c<sub>i</sub>q<sub>i,t</sub> &le; B<sub>t</sub>, &nbsp; &Sigma;<sub>i</sub> v<sub>i</sub>I<sub>i,t</sub> &le; W<sub>t</sub>, &nbsp; MOQ<sub>i</sub>y<sub>i,t</sub> &le; q<sub>i,t</sub> &le; M<sub>i</sub>y<sub>i,t</sub>
          </div>
          <p style="font-size:12.5px;color:var(--text-secondary);">
            Active synthetic Nigerian SME dataset: <strong>${ws?.products?.length || 5} staple SKUs</strong>
            (Rice 1kg, Vegetable Oil 1L, Sugar 1kg, Milk 400g, Spaghetti) over <strong>${ws?.budgets?.length || 4} weekly periods</strong>
            with <strong>${Fmt.ngn(totalBudget, 0)}</strong> total working capital.
          </p>
        </div>

        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">How the Mathematical Architecture Works</h3>
              <div class="card-subtitle">Four integrated computational modules + independent verification</div>
            </div>
          </div>
          <ul class="step-list">
            <li><strong>1. Analytical Benchmarks (Modules A, B &amp; C):</strong> Computes classical Harris&ndash;Wilson EOQ, Cycle Service Level Safety Stock (both fixed and variable lead-time variance formulations), and Reorder Points.</li>
            <li><strong>2. Multi-Product MILP Engine (Module D):</strong> Uses <code>scipy.optimize.milp</code> (HiGHS branch-and-cut) with tight physical bounds, integer lot sizing, binary setup indicators, and strict optimality certification.</li>
            <li><strong>3. Honest Benchmarking &amp; Stress Labs:</strong> Compares MILP against a textbook single-SKU <code>(s, Q)</code> baseline across 6 scenarios, 9 sensitivity parameters, and 1,000-run Common Random Numbers Monte Carlo trials.</li>
            <li><strong>4. Independent 8-Point Verifier:</strong> Independently audits objective value, inventory conservation, budget limits, storage volume, MOQ/max limits, integrality, and variable domains before issuing any verification badge.</li>
          </ul>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Platform Modules</h3>
            <div class="card-subtitle">Click any laboratory or management module to explore live calculations</div>
          </div>
        </div>
        <div class="grid-4">
          ${[
            ["dashboard", "Executive Dashboard", "Live KPIs, MILP vs Baseline savings, and cost decomposition charts."],
            ["products", "Product Management", "Configure SKU costs, penalties, MOQs, volumes, and CSV import/export."],
            ["calculator", "Math Calculator", "Step-by-step EOQ, ROP, and Safety Stock equations with live cost curves."],
            ["optimizer", "MILP Optimizer", "Run HiGHS branch-and-cut, inspect order matrices, and verify constraints."],
            ["scenarios", "Scenario Lab", "Stress-test Demand Shock, Supply Disruption, Capital Cuts, and Custom runs."],
            ["sensitivity", "Sensitivity Analysis", "Sweep 9 parameters and detect solver-verified decision-change thresholds."],
            ["montecarlo", "Monte Carlo Lab", "Evaluate forecast-planned MILP vs Baseline over 1,000 CRN demand paths."],
            ["validation", "Validation Center", "Execute automated Tests A–M and inspect 8-point residual tolerances."],
          ]
            .map(
              ([pg, title, desc]) => `
            <div class="kpi-card accent-blue" style="cursor:pointer;" data-nav-card="${pg}">
              <div class="kpi-label">${Fmt.esc(title)}</div>
              <div style="font-size:12.5px;color:var(--text-secondary);margin-bottom:8px;">${Fmt.esc(desc)}</div>
              <span style="font-size:12px;font-weight:600;color:var(--blue-600);">Open Module &rarr;</span>
            </div>`
            )
            .join("")}
        </div>
      </div>
    `;

    document.getElementById("landingTrySampleBtn").addEventListener("click", async () => {
      await app.resetWorkspaceToSample(false);
      app.navigate("dashboard");
    });
    document.getElementById("landingOpenOptBtn").addEventListener("click", () => app.navigate("optimizer"));
    document.getElementById("landingOpenResearchBtn").addEventListener("click", () => app.navigate("research"));
    container.querySelectorAll("[data-nav-card]").forEach((el) => {
      el.addEventListener("click", () => app.navigate(el.getAttribute("data-nav-card")));
    });
  }

  /* =========================================================================
   * PAGE B: EXECUTIVE DASHBOARD
   * ========================================================================= */
  async function renderDashboard(container, app) {
    container.innerHTML = `<div class="loading-state">Solving live MILP and conventional baseline on active workspace...</div>`;
    let bundle = app.state.lastOptimization;
    if (!bundle) {
      const resp = await API.runOptimize({
        include_baseline_comparison: true,
        service_level: app.state.workspace.service_level || 0.95,
      });
      bundle = resp.results;
      app.state.lastOptimization = bundle;
    }

    const ws = app.state.workspace;
    const opt = bundle.optimization;
    const base = bundle.baseline;
    const comp = bundle.comparison;
    const om = opt.metrics;
    const bm = base?.metrics;
    const totalBudget = ws.budgets.reduce((a, b) => a + b, 0);
    const initVal = ws.products.reduce((acc, p) => acc + p.unit_cost * p.initial_inventory, 0);
    const costDiff = comp?.metrics_comparison?.total_inventory_cost;
    const saving = costDiff?.absolute_diff != null ? -costDiff.absolute_diff : null;
    const savingPct = costDiff?.percentage_diff != null ? -costDiff.percentage_diff : null;

    container.innerHTML = `
      <div class="card" style="padding:14px 20px;display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:12px;">
        <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">
          ${Fmt.solverBadge(opt.solver)}
          ${Fmt.verifyBadge(opt.verification)}
          <span class="pill pill-neutral">Solve Time: ${Fmt.num(opt.solver.solve_time_ms, 1)} ms</span>
          <span class="pill pill-neutral">Horizon: ${ws.budgets.length} &times; ${ws.period_days}d</span>
        </div>
        <div style="display:flex;gap:8px;">
          <button class="btn btn-blue btn-sm" id="dashRefreshBtn">Re-Run Live Optimization</button>
          <button class="btn btn-outline btn-sm" id="dashGoOptBtn">Open Full Schedule &rarr;</button>
        </div>
      </div>

      ${
        !opt.solver.is_feasible
          ? `<div class="callout callout-danger"><strong>Infeasible Configuration:</strong> ${Fmt.esc(
              (opt.solver.infeasibility_reasons || []).join(" ")
            )}</div>`
          : ""
      }

      <div class="kpi-grid">
        <div class="kpi-card">
          <div class="kpi-label">Active Products</div>
          <div class="kpi-value">${ws.products.length} SKUs</div>
          <div class="kpi-foot">Init. Stock Value: ${Fmt.ngn(initVal, 0)}</div>
        </div>
        <div class="kpi-card accent-blue">
          <div class="kpi-label">Available Capital</div>
          <div class="kpi-value">${Fmt.ngn(totalBudget, 0)}</div>
          <div class="kpi-foot">Utilization: ${om ? Fmt.pct(om.purchasing_and_resources.budget_utilization_pct, 1, om.purchasing_and_resources.budget_utilization_status) : "N/A"}</div>
        </div>
        <div class="kpi-card accent-green">
          <div class="kpi-label">MILP Total Cost (Z*)</div>
          <div class="kpi-value">${om ? Fmt.ngn(om.costs.total_inventory_cost, 0) : "N/A"}</div>
          <div class="kpi-foot">${
            saving != null
              ? `Saves ${Fmt.ngn(saving, 0)} (${savingPct != null ? savingPct.toFixed(2) + "%" : "N/A"}) vs Baseline`
              : "Operating + Purchase Cost"
          }</div>
        </div>
        <div class="kpi-card ${om && om.service_and_demand.stockout_units > 0 ? "accent-amber" : "accent-green"}">
          <div class="kpi-label">Fill Rate (Type-2)</div>
          <div class="kpi-value">${om ? Fmt.pct(om.service_and_demand.fill_rate_pct, 2, om.service_and_demand.fill_rate_status) : "N/A"}</div>
          <div class="kpi-foot">Stockout Units: ${om ? Fmt.int(om.service_and_demand.stockout_units) : "N/A"} &bull; Base: ${bm ? Fmt.pct(bm.service_and_demand.fill_rate_pct, 2) : "N/A"}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Inventory Operating Cost</div>
          <div class="kpi-value">${om ? Fmt.ngn(om.costs.inventory_operating_cost, 0) : "N/A"}</div>
          <div class="kpi-foot">Order + Hold + Shortage (excl. COGS purchase)</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Horizon Inventory Turnover</div>
          <div class="kpi-value">${om ? (om.efficiency.inventory_turnover != null ? Fmt.num(om.efficiency.inventory_turnover, 2) + "x" : "N/A") : "N/A"}</div>
          <div class="kpi-foot">Avg Inv. Value: ${om ? Fmt.ngn(om.efficiency.average_inventory_value, 0) : "N/A"}</div>
        </div>
      </div>

      ${
        om && bm
          ? `
      <div class="grid-2">
        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">Cost Component Comparison: MILP vs Baseline (s, Q)</h3>
              <div class="card-subtitle">Explicit separation of purchase spend vs inventory operating costs (NGN)</div>
            </div>
          </div>
          <div class="chart-box"><canvas id="dashCostChart"></canvas></div>
        </div>
        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">Product-Level Demand, Optimized Purchases &amp; Stockouts</h3>
              <div class="card-subtitle">Total horizon units per SKU</div>
            </div>
          </div>
          <div class="chart-box"><canvas id="dashProductChart"></canvas></div>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Optimization Summary &amp; Stockout Indicators</h3>
            <div class="card-subtitle">${Fmt.esc(comp?.summary || opt.explanation)}</div>
          </div>
        </div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>SKU</th>
                <th>Product</th>
                <th class="num">Total Demand</th>
                <th class="num">MILP Purchased</th>
                <th class="num">Orders</th>
                <th class="num">Unmet Units</th>
                <th class="num">Fill Rate</th>
                <th>Stockout Indicator</th>
                <th class="num">Total Cost (NGN)</th>
              </tr>
            </thead>
            <tbody>
              ${om.per_product
                .map(
                  (r) => `
                <tr>
                  <td class="mono">${Fmt.esc(r.product_id)}</td>
                  <td><strong>${Fmt.esc(r.product_name)}</strong></td>
                  <td class="num">${Fmt.int(r.total_demand)}</td>
                  <td class="num">${Fmt.int(r.total_purchased)}</td>
                  <td class="num">${Fmt.int(r.orders_placed)}</td>
                  <td class="num">${Fmt.int(r.unmet_demand)}</td>
                  <td class="num">${Fmt.pct(r.fill_rate_pct, 2, r.fill_rate_status)}</td>
                  <td>${
                    r.unmet_demand > 0
                      ? `<span class="pill pill-danger">Stockout (${Fmt.int(r.unmet_demand)} u)</span>`
                      : `<span class="pill pill-success">Fully Fulfilled</span>`
                  }</td>
                  <td class="num">${Fmt.ngn(r.total_cost, 2)}</td>
                </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>
      </div>`
          : ""
      }
    `;

    document.getElementById("dashRefreshBtn").addEventListener("click", async () => {
      app.state.lastOptimization = null;
      await app.renderCurrentPage();
      app.toast("Dashboard refreshed with live MILP & baseline results.", "success");
    });
    document.getElementById("dashGoOptBtn").addEventListener("click", () => app.navigate("optimizer"));

    if (om && bm) {
      Charts.render("dashCostChart", {
        type: "bar",
        data: {
          labels: ["Purchase Spend", "Ordering Cost", "Holding Cost", "Shortage Penalty", "Operating Cost"],
          datasets: [
            {
              label: "Optimized (MILP)",
              data: [
                om.costs.purchase_expenditure,
                om.costs.ordering_cost,
                om.costs.holding_cost,
                om.costs.unmet_demand_cost,
                om.costs.inventory_operating_cost,
              ],
              backgroundColor: Charts.PALETTE.navy,
            },
            {
              label: "Conventional Baseline (s, Q)",
              data: [
                bm.costs.purchase_expenditure,
                bm.costs.ordering_cost,
                bm.costs.holding_cost,
                bm.costs.unmet_demand_cost,
                bm.costs.inventory_operating_cost,
              ],
              backgroundColor: Charts.PALETTE.sky,
            },
          ],
        },
        options: { scales: { y: { beginAtZero: true } } },
      });

      Charts.render("dashProductChart", {
        type: "bar",
        data: {
          labels: om.per_product.map((r) => r.product_name),
          datasets: [
            {
              label: "Forecast Demand",
              data: om.per_product.map((r) => r.total_demand),
              backgroundColor: Charts.PALETTE.slate,
            },
            {
              label: "MILP Purchased",
              data: om.per_product.map((r) => r.total_purchased),
              backgroundColor: Charts.PALETTE.blue,
            },
            {
              label: "Unmet Demand",
              data: om.per_product.map((r) => r.unmet_demand),
              backgroundColor: Charts.PALETTE.crimson,
            },
          ],
        },
        options: { scales: { y: { beginAtZero: true } } },
      });
    }
  }

  /* =========================================================================
   * PAGE C: PRODUCT MANAGEMENT
   * ========================================================================= */
  async function renderProducts(container, app) {
    const ws = app.state.workspace;
    container.innerHTML = `
      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">SKU Mathematical Parameter Catalog</h3>
            <div class="card-subtitle">Configure costs, demand moments, lead times, MOQ, max supplier bounds, and storage volumes (persisted in SQLite)</div>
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

        <div class="table-wrap">
          <table class="compact-table">
            <thead>
              <tr>
                <th>ID</th>
                <th>Product</th>
                <th class="num">Cost c</th>
                <th class="num">Penalty p</th>
                <th class="num">Daily d (&sigma;_d)</th>
                <th class="num">Init</th>
                <th class="num">Order K</th>
                <th class="num">Hold h / H</th>
                <th class="num">LT (&sigma;_L)</th>
                <th class="num">MOQ / Max</th>
                <th class="num">Vol</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              ${ws.products
                .map(
                  (p) => `
                <tr>
                  <td class="mono">${Fmt.esc(p.product_id)}</td>
                  <td>
                    <strong>${Fmt.esc(p.product_name)}</strong>
                    <div style="font-size:11px;color:var(--text-muted);">${Fmt.esc(p.supplier_name || "")}</div>
                  </td>
                  <td class="num">${Fmt.ngn(p.unit_cost, 0)}</td>
                  <td class="num">${Fmt.ngn(p.shortage_penalty, 0)}${
                    p.shortage_penalty <= p.unit_cost ? ' <span class="pill pill-warning" title="p <= c">p&le;c</span>' : ""
                  }</td>
                  <td class="num">${Fmt.num(p.avg_daily_demand, 1)} (${Fmt.num(p.daily_demand_std, 1)})</td>
                  <td class="num">${Fmt.int(p.initial_inventory)}</td>
                  <td class="num">${Fmt.ngn(p.fixed_order_cost, 0)}</td>
                  <td class="num">${Fmt.num(p.holding_cost_per_period, 2)} / ${Fmt.num(p.annual_holding_cost, 0)}</td>
                  <td class="num">${Fmt.num(p.lead_time_days, 1)}d${p.lead_time_std != null ? ` (&plusmn;${Fmt.num(p.lead_time_std, 1)})` : ""}</td>
                  <td class="num">${Fmt.int(p.moq)} / ${Fmt.int(p.max_supplier_qty)}</td>
                  <td class="num">${Fmt.num(p.storage_volume, 4)}</td>
                  <td style="white-space:nowrap;">
                    <button class="btn btn-outline btn-sm" data-edit-sku="${Fmt.esc(p.product_id)}">Edit</button>
                    <button class="btn btn-danger btn-sm" data-del-sku="${Fmt.esc(p.product_id)}">Delete</button>
                  </td>
                </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>
      </div>

      <div class="callout callout-info">
        <strong>Economic Modeling Note:</strong> In cost-minimization form, unmet-demand penalty <code>p[i]</code> represents retail selling price plus customer goodwill loss (<code>p[i] = r[i] + g[i] &gt; c[i]</code>). If <code>p[i] &le; c[i]</code>, the MILP will warn you and decline ordering because stockout is cheaper than purchasing.
      </div>
    `;

    document.getElementById("addProductBtn").addEventListener("click", () => app.openProductModal(null));
    container.querySelectorAll("[data-edit-sku]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const pid = btn.getAttribute("data-edit-sku");
        const prod = app.state.workspace.products.find((x) => x.product_id === pid);
        app.openProductModal(prod);
      });
    });
    container.querySelectorAll("[data-del-sku]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const pid = btn.getAttribute("data-del-sku");
        if (!window.confirm(`Delete product ${pid} from the active workspace?`)) return;
        try {
          const resp = await API.deleteProduct(pid);
          app.setWorkspace(resp.results.workspace);
          app.toast(`Deleted ${pid}.`, "success");
          await app.renderCurrentPage();
        } catch (err) {
          app.toast(err.message, "error");
        }
      });
    });

    document.getElementById("importCsvInput").addEventListener("change", async (e) => {
      const file = e.target.files?.[0];
      if (!file) return;
      try {
        const resp = await API.importProductsCsv(file);
        app.setWorkspace(resp.results.workspace);
        app.toast(`Imported ${resp.input_summary.imported_count} products from CSV.`, "success");
        await app.renderCurrentPage();
      } catch (err) {
        app.toast(`CSV Import Failed: ${err.message}`, "error");
      } finally {
        e.target.value = "";
      }
    });
  }

  /* =========================================================================
   * PAGE D: BUDGET & RESOURCE CONSTRAINTS MANAGEMENT
   * ========================================================================= */
  async function renderBudget(container, app) {
    const ws = app.state.workspace;
    const nPeriods = ws.budgets.length;
    container.innerHTML = `
      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Purchasing Capital, Storage Capacity &amp; Planning Horizon</h3>
            <div class="card-subtitle">Configure period-by-period budgets B[t], storage caps W[t], planning horizon T, and target Cycle Service Level &alpha;</div>
          </div>
        </div>

        <form id="budgetConfigForm">
          <div class="form-grid-3" style="margin-bottom:16px;">
            <label class="field">
              <span>Planning Horizon (Periods T, 1&ndash;24)</span>
              <input type="number" id="cfgNumPeriods" min="1" max="24" step="1" value="${nPeriods}" required />
            </label>
            <label class="field">
              <span>Period Length (Days / Period)</span>
              <input type="number" id="cfgPeriodDays" min="1" max="365" step="1" value="${ws.period_days || 7}" required />
            </label>
            <label class="field">
              <span>Target Cycle Service Level &alpha; (0.50&ndash;0.999)</span>
              <input type="number" id="cfgServiceLevel" min="0.50" max="0.999" step="0.01" value="${ws.service_level || 0.95}" required />
            </label>
          </div>

          <div class="card" style="background:var(--bg-muted);padding:14px 16px;">
            <div class="form-row">
              <label class="field" style="flex:1;min-width:180px;">
                <span>Quick Fill Uniform Budget B[t] (NGN)</span>
                <input type="number" id="uniformBudgetInput" min="0" step="10000" value="${ws.budgets[0] || 800000}" />
              </label>
              <label class="field" style="flex:1;min-width:180px;">
                <span>Quick Fill Uniform Storage W[t] (m&sup3;)</span>
                <input type="number" id="uniformStorageInput" min="0" step="0.05" value="${ws.storage_capacities[0] || 1.2}" />
              </label>
              <button type="button" class="btn btn-outline" id="applyUniformBtn">Apply to All Periods</button>
            </div>
          </div>

          <div class="table-wrap" style="margin-bottom:16px;">
            <table>
              <thead>
                <tr>
                  <th>Period</th>
                  <th>Purchasing Budget B[t] (NGN)</th>
                  <th>Storage Capacity W[t] (m&sup3;)</th>
                </tr>
              </thead>
              <tbody id="periodGridBody"></tbody>
            </table>
          </div>

          <div style="display:flex;gap:10px;justify-content:flex-end;">
            <button type="submit" class="btn btn-primary">Save Budget &amp; Horizon Configuration</button>
          </div>
        </form>
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Configure Supplier Constraints</h3>
            <div class="card-subtitle">Edit lead times, lead-time variability, MOQ, max supplier delivery quantities, and fixed ordering costs directly</div>
          </div>
          <button class="btn btn-outline btn-sm" id="budgetEditSuppliersBtn">Full Product Catalog &rarr;</button>
        </div>
        <form id="supplierConstraintsForm">
          <div class="table-wrap" style="margin-bottom:14px;">
            <table class="compact-table">
              <thead>
                <tr>
                  <th>Product</th>
                  <th class="num">Lead Time L (d)</th>
                  <th class="num">LT Std &sigma;_L (d)</th>
                  <th class="num">MOQ (u)</th>
                  <th class="num">Max Qty M[i]</th>
                  <th class="num">Fixed Order K[i] (NGN)</th>
                </tr>
              </thead>
              <tbody>
                ${ws.products
                  .map(
                    (p) => `
                  <tr data-sup-row="${Fmt.esc(p.product_id)}">
                    <td>
                      <strong>${Fmt.esc(p.product_name)}</strong>
                      <div class="mono" style="font-size:11px;color:var(--text-muted);">${Fmt.esc(p.product_id)}</div>
                    </td>
                    <td class="num"><input type="number" id="supLt_${Fmt.esc(p.product_id)}" name="sup_lt_${Fmt.esc(p.product_id)}" class="sup-lt" min="0" step="0.1" value="${p.lead_time_days}" required style="width:82px;padding:5px 7px;border:1px solid var(--border-strong);border-radius:5px;text-align:right;" /></td>
                    <td class="num"><input type="number" id="supLtStd_${Fmt.esc(p.product_id)}" name="sup_lt_std_${Fmt.esc(p.product_id)}" class="sup-lt-std" min="0" step="0.1" value="${p.lead_time_std != null ? p.lead_time_std : ""}" placeholder="Fixed" style="width:82px;padding:5px 7px;border:1px solid var(--border-strong);border-radius:5px;text-align:right;" /></td>
                    <td class="num"><input type="number" id="supMoq_${Fmt.esc(p.product_id)}" name="sup_moq_${Fmt.esc(p.product_id)}" class="sup-moq" min="0" step="1" value="${p.moq}" required style="width:82px;padding:5px 7px;border:1px solid var(--border-strong);border-radius:5px;text-align:right;" /></td>
                    <td class="num"><input type="number" id="supMax_${Fmt.esc(p.product_id)}" name="sup_max_${Fmt.esc(p.product_id)}" class="sup-max" min="0" step="1" value="${p.max_supplier_qty}" required style="width:88px;padding:5px 7px;border:1px solid var(--border-strong);border-radius:5px;text-align:right;" /></td>
                    <td class="num"><input type="number" id="supOrder_${Fmt.esc(p.product_id)}" name="sup_order_${Fmt.esc(p.product_id)}" class="sup-order" min="0" step="100" value="${p.fixed_order_cost}" required style="width:104px;padding:5px 7px;border:1px solid var(--border-strong);border-radius:5px;text-align:right;" /></td>
                  </tr>`
                  )
                  .join("")}
              </tbody>
            </table>
          </div>
          <div style="display:flex;justify-content:flex-end;">
            <button type="submit" class="btn btn-blue btn-sm">Save Supplier Constraints</button>
          </div>
        </form>
      </div>
    `;

    function rebuildPeriodRows(count, currentBudgets, currentStorage) {
      const tbody = document.getElementById("periodGridBody");
      const fallbackB = Number(document.getElementById("uniformBudgetInput").value) || 800000;
      const fallbackW = Number(document.getElementById("uniformStorageInput").value) || 1.2;
      let html = "";
      for (let t = 0; t < count; t++) {
        const b = currentBudgets[t] != null ? currentBudgets[t] : fallbackB;
        const w = currentStorage[t] != null ? currentStorage[t] : fallbackW;
        html += `
          <tr>
            <td><strong>Period ${t + 1}</strong></td>
            <td><input type="number" id="budgetPeriod${t + 1}" name="budget_period_${t + 1}" class="period-budget-in" min="0" step="1000" value="${b}" required style="width:100%;max-width:240px;padding:6px 8px;border:1px solid var(--border-strong);border-radius:5px;" /></td>
            <td><input type="number" id="storagePeriod${t + 1}" name="storage_period_${t + 1}" class="period-storage-in" min="0" step="0.01" value="${w}" required style="width:100%;max-width:200px;padding:6px 8px;border:1px solid var(--border-strong);border-radius:5px;" /></td>
          </tr>`;
      }
      tbody.innerHTML = html;
    }

    rebuildPeriodRows(nPeriods, ws.budgets, ws.storage_capacities);

    document.getElementById("cfgNumPeriods").addEventListener("change", (e) => {
      const n = Math.max(1, Math.min(24, parseInt(e.target.value, 10) || 4));
      e.target.value = n;
      const curB = Array.from(document.querySelectorAll(".period-budget-in")).map((x) => Number(x.value));
      const curW = Array.from(document.querySelectorAll(".period-storage-in")).map((x) => Number(x.value));
      rebuildPeriodRows(n, curB, curW);
    });

    document.getElementById("applyUniformBtn").addEventListener("click", () => {
      const ub = Number(document.getElementById("uniformBudgetInput").value);
      const uw = Number(document.getElementById("uniformStorageInput").value);
      document.querySelectorAll(".period-budget-in").forEach((el) => (el.value = ub));
      document.querySelectorAll(".period-storage-in").forEach((el) => (el.value = uw));
    });

    document.getElementById("budgetEditSuppliersBtn").addEventListener("click", () => app.navigate("products"));

    document.getElementById("budgetConfigForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const budgets = Array.from(document.querySelectorAll(".period-budget-in")).map((x) => Number(x.value));
      const storage_capacities = Array.from(document.querySelectorAll(".period-storage-in")).map((x) => Number(x.value));
      const period_days = Number(document.getElementById("cfgPeriodDays").value);
      const service_level = Number(document.getElementById("cfgServiceLevel").value);
      try {
        const resp = await API.updateBudget({ period_days, budgets, storage_capacities, service_level });
        app.setWorkspace(resp.results.workspace);
        app.toast("Budget, storage, and planning horizon saved.", "success");
      } catch (err) {
        app.toast(err.message, "error");
      }
    });

    document.getElementById("supplierConstraintsForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const rows = Array.from(document.querySelectorAll("[data-sup-row]")).map((tr) => {
        const rawStd = tr.querySelector(".sup-lt-std").value.trim();
        return {
          product_id: tr.getAttribute("data-sup-row"),
          lead_time_days: Number(tr.querySelector(".sup-lt").value),
          lead_time_std: rawStd === "" ? null : Number(rawStd),
          moq: parseInt(tr.querySelector(".sup-moq").value, 10),
          max_supplier_qty: parseInt(tr.querySelector(".sup-max").value, 10),
          fixed_order_cost: Number(tr.querySelector(".sup-order").value),
        };
      });
      try {
        const resp = await API.updateSuppliers({ suppliers: rows });
        app.setWorkspace(resp.results.workspace);
        app.toast("Supplier lead times, MOQs, max limits, and ordering costs saved.", "success");
      } catch (err) {
        app.toast(err.message, "error");
      }
    });
  }

  /* =========================================================================
   * PAGE E (MODULE 06): COMPLETE 13-CALCULATOR MATHEMATICAL CALCULATION CENTER
   * ========================================================================= */
  async function renderCalculator(container, app) {
    const ws = app.state.workspace;
    const products = ws.products || [];
    const p0 = products[0] || {
      product_id: "SKU-001",
      product_name: "Rice (1kg)",
      unit_cost: 1200,
      retail_price: 1550,
      avg_daily_demand: 25,
      daily_demand_std: 5,
      initial_inventory: 90,
      current_inventory: 90,
      fixed_order_cost: 8000,
      annual_holding_cost: 240,
      shortage_penalty: 1850,
      lead_time_days: 3,
      lead_time_std: 0.5,
    };
    const alpha0 = ws.service_level || 0.95;
    const budget0 = (ws.budgets || [800000]).reduce((a, b) => a + b, 0);

    const CALC_DEFS = [
      { key: "eoq", title: "1. Economic Order Qty (EOQ)", cat: "Replenishment" },
      { key: "rop", title: "2. Reorder Point (ROP)", cat: "Replenishment" },
      { key: "safety_stock", title: "3. Safety Stock (SS)", cat: "Risk & Buffer" },
      { key: "total_inventory_cost", title: "4. Total Inventory Cost", cat: "Cost" },
      { key: "holding_cost", title: "5. Holding Cost", cat: "Cost" },
      { key: "ordering_cost", title: "6. Ordering Cost", cat: "Cost" },
      { key: "stockout_cost", title: "7. Stockout Cost", cat: "Cost" },
      { key: "inventory_turnover", title: "8. Inventory Turnover", cat: "Efficiency" },
      { key: "fill_rate", title: "9. Fill Rate", cat: "Service" },
      { key: "budget_utilization", title: "10. Budget Utilization", cat: "Capital" },
      { key: "average_inventory", title: "11. Average Inventory", cat: "Stock Level" },
      { key: "abc_classification", title: "12. ABC Classification", cat: "Prioritization" },
      { key: "reorder_frequency", title: "13. Reorder Frequency", cat: "Replenishment" },
    ];

    let activeCalc = "eoq";
    let selectedSku = p0;
    let lastResult = null;

    container.innerHTML = `
      <div class="card" style="padding:14px 18px;">
        <div class="form-row" style="justify-content:space-between;">
          <div style="display:flex;gap:10px;align-items:flex-end;flex-wrap:wrap;flex:1;">
            <label class="field" style="min-width:250px;flex:1;max-width:380px;">
              <span>Auto-Fill Parameters from Active SKU</span>
              <select id="calcSkuPicker">
                ${products.map((p) => `<option value="${Fmt.esc(p.product_id)}">${Fmt.esc(p.product_id)} &mdash; ${Fmt.esc(p.product_name)}</option>`).join("")}
              </select>
            </label>
            <button class="btn btn-outline btn-sm" id="calcFillBtn">Load SKU Parameters</button>
          </div>
          <span class="pill pill-blue">13 Verified Calculators &bull; KaTeX &amp; CSV/JSON Export</span>
        </div>
      </div>

      <div class="calc-grid-nav" id="calcNavGrid">
        ${CALC_DEFS.map(
          (c) => `
          <button type="button" class="calc-pill ${c.key === activeCalc ? "active" : ""}" data-calc-key="${c.key}">
            <span class="calc-cat">${c.cat}</span>
            <span>${c.title}</span>
          </button>`
        ).join("")}
      </div>

      <div class="grid-2" style="align-items:start;">
        <div class="card" id="calcInputCard"></div>
        <div class="card" id="calcResultCard"><div class="loading-state">Calculating...</div></div>
      </div>
      <div id="calcChartHost"></div>
    `;

    function triggerDownload(filename, content, mime) {
      const blob = new Blob([content], { type: mime });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    }

    function downloadCalcCsv(res) {
      const rows = [
        ["Section", "Symbol / Field", "Name / Description", "Value", "Unit"],
        ["Meta", "calculator", res.title, res.formula_plain, ""],
      ];
      (res.variables || []).forEach((v) => rows.push(["Variable", v.symbol, v.name, v.value, v.unit]));
      (res.steps || []).forEach((s, idx) => rows.push(["Step", `Step ${idx + 1}`, s, "", ""]));
      const r = res.result || {};
      rows.push(["Result", "primary", r.primary_label || "Result", r.primary_value ?? "Undefined", r.primary_unit || ""]);
      Object.entries(r).forEach(([k, v]) => {
        if (k === "raw" || k === "classified_items" || k === "class_counts" || k.startsWith("primary_")) return;
        rows.push(["Result", k, k, v ?? "N/A", ""]);
      });
      if (Array.isArray(r.classified_items)) {
        rows.push([]);
        rows.push(["SKU", "Product Name", "Annual Demand", "Unit Cost (NGN)", "Annual Value (NGN)", "Value Share %", "Cumulative %", "ABC Class"]);
        r.classified_items.forEach((it) =>
          rows.push([it.sku, it.name, it.annual_demand, it.unit_cost, it.annual_value_ngn, it.value_share_pct, it.cumulative_share_pct, it.abc_class])
        );
      }
      const csvStr = rows
        .map((rLine) => rLine.map((cell) => `"${String(cell ?? "").replace(/"/g, '""')}"`).join(","))
        .join("\n");
      triggerDownload(`naijasme_calc_${res.calculator_key}.csv`, csvStr, "text/csv;charset=utf-8;");
    }

    function renderInputForm(key, p) {
      const annD = Math.round((p.avg_daily_demand || 20) * 365);
      const estEoq = Math.max(10, Math.round(Math.sqrt((2 * Math.max(1, annD) * Math.max(1, p.fixed_order_cost || 5000)) / Math.max(1, p.annual_holding_cost || 200))));
      const inputCard = document.getElementById("calcInputCard");
      const meta = CALC_DEFS.find((c) => c.key === key);

      let fieldsHtml = "";
      if (key === "eoq") {
        fieldsHtml = `
          <div class="form-grid-2">
            <label class="field"><span>Annual Demand D (units/yr)</span><input type="number" step="0.01" min="0" name="annual_demand" value="${annD}" required /></label>
            <label class="field"><span>Ordering Cost S (NGN/order)</span><input type="number" step="0.01" min="0" name="ordering_cost" value="${p.fixed_order_cost}" required /></label>
            <label class="field"><span>Annual Holding Cost H (NGN/unit/yr)</span><input type="number" step="0.01" min="0.01" name="holding_cost" value="${p.annual_holding_cost}" required /></label>
          </div>`;
      } else if (key === "rop") {
        fieldsHtml = `
          <div class="form-grid-2">
            <label class="field"><span>Avg Daily Demand d (units/day)</span><input type="number" step="0.01" min="0" name="avg_daily_demand" value="${p.avg_daily_demand}" required /></label>
            <label class="field"><span>Daily Demand Std &sigma;_d</span><input type="number" step="0.01" min="0" name="daily_demand_std" value="${p.daily_demand_std}" required /></label>
            <label class="field"><span>Mean Lead Time L (days)</span><input type="number" step="0.1" min="0" name="lead_time_days" value="${p.lead_time_days}" required /></label>
            <label class="field"><span>Lead-Time Std &sigma;_L (blank = Fixed LT)</span><input type="number" step="0.1" min="0" name="lead_time_std" value="${p.lead_time_std != null ? p.lead_time_std : ""}" placeholder="Fixed LT" /></label>
            <label class="field"><span>Cycle Service Level &alpha; (0.50&ndash;0.999)</span><input type="number" step="0.005" min="0.5" max="0.9999" name="service_level" value="${alpha0}" required /></label>
          </div>`;
      } else if (key === "safety_stock") {
        fieldsHtml = `
          <div class="form-grid-2">
            <label class="field"><span>Daily Demand Std &sigma;_d (units/day)</span><input type="number" step="0.01" min="0" name="daily_demand_std" value="${p.daily_demand_std}" required /></label>
            <label class="field"><span>Mean Lead Time L (days)</span><input type="number" step="0.1" min="0" name="lead_time_days" value="${p.lead_time_days}" required /></label>
            <label class="field"><span>Cycle Service Level &alpha;</span><input type="number" step="0.005" min="0.5" max="0.9999" name="service_level" value="${alpha0}" required /></label>
            <label class="field"><span>Lead-Time Std &sigma;_L (blank = Fixed LT)</span><input type="number" step="0.1" min="0" name="lead_time_std" value="${p.lead_time_std != null ? p.lead_time_std : ""}" placeholder="Leave blank for Fixed LT" /></label>
            <label class="field"><span>Avg Daily Demand d (required if &sigma;_L &gt; 0)</span><input type="number" step="0.01" min="0" name="avg_daily_demand" value="${p.avg_daily_demand}" /></label>
          </div>`;
      } else if (key === "total_inventory_cost") {
        fieldsHtml = `
          <div class="form-grid-2">
            <label class="field"><span>Purchase Expenditure C_purchase (NGN)</span><input type="number" step="100" min="0" name="purchase_cost" value="3102000" required /></label>
            <label class="field"><span>Ordering Cost C_ordering (NGN)</span><input type="number" step="100" min="0" name="ordering_cost" value="75500" required /></label>
            <label class="field"><span>Holding Cost C_holding (NGN)</span><input type="number" step="10" min="0" name="holding_cost" value="3327.15" required /></label>
            <label class="field"><span>Stockout Penalty C_stockout (NGN)</span><input type="number" step="100" min="0" name="stockout_cost" value="0" required /></label>
          </div>`;
      } else if (key === "holding_cost") {
        fieldsHtml = `
          <div class="form-grid-2">
            <label class="field"><span>Average Cycle Inventory I_avg (units)</span><input type="number" step="1" min="0" name="average_inventory" value="${Math.round(estEoq / 2)}" required /></label>
            <label class="field"><span>Safety Stock Buffer SS (units)</span><input type="number" step="1" min="0" name="safety_stock" value="20" required /></label>
            <label class="field"><span>Holding Cost per Unit H (NGN/unit)</span><input type="number" step="0.01" min="0" name="holding_cost_per_unit" value="${p.annual_holding_cost}" required /></label>
          </div>`;
      } else if (key === "ordering_cost") {
        fieldsHtml = `
          <div class="form-grid-2">
            <label class="field"><span>Annual / Horizon Demand D (units)</span><input type="number" step="1" min="0" name="annual_demand" value="${annD}" required /></label>
            <label class="field"><span>Order Quantity Q (units/order)</span><input type="number" step="1" min="1" name="order_quantity" value="${estEoq}" required /></label>
            <label class="field"><span>Fixed Cost per Order S (NGN/order)</span><input type="number" step="100" min="0" name="fixed_order_cost" value="${p.fixed_order_cost}" required /></label>
          </div>`;
      } else if (key === "stockout_cost") {
        fieldsHtml = `
          <div class="form-grid-2">
            <label class="field"><span>Unmet / Stockout Units u</span><input type="number" step="1" min="0" name="unmet_units" value="45" required /></label>
            <label class="field"><span>Shortage Penalty p (NGN/unit)</span><input type="number" step="10" min="0" name="shortage_penalty_per_unit" value="${p.shortage_penalty}" required /></label>
            <label class="field"><span>Unit Purchase Cost c (optional, NGN)</span><input type="number" step="10" min="0" name="unit_cost" value="${p.unit_cost}" /></label>
            <label class="field"><span>Retail Selling Price r (optional, NGN)</span><input type="number" step="10" min="0" name="retail_price" value="${p.retail_price != null ? p.retail_price : Math.round(p.unit_cost * 1.25)}" /></label>
          </div>`;
      } else if (key === "inventory_turnover") {
        fieldsHtml = `
          <div class="form-grid-2">
            <label class="field"><span>Cost of Goods Sold COGS (NGN)</span><input type="number" step="1000" min="0" name="cogs" value="${Math.round(annD * p.unit_cost)}" required /></label>
            <label class="field"><span>Average Inventory Value (NGN)</span><input type="number" step="1000" min="0" name="average_inventory_value" value="${Math.round(((estEoq / 2) + 20) * p.unit_cost)}" required /></label>
            <label class="field"><span>Measurement Period (days)</span><input type="number" step="1" min="1" name="period_days" value="365" required /></label>
          </div>`;
      } else if (key === "fill_rate") {
        fieldsHtml = `
          <div class="form-grid-2">
            <label class="field"><span>Total Units Demanded D</span><input type="number" step="1" min="0" name="total_demand_units" value="2520" required /></label>
            <label class="field"><span>Unmet / Stockout Units u</span><input type="number" step="1" min="0" name="unmet_demand_units" value="120" required /></label>
          </div>`;
      } else if (key === "budget_utilization") {
        fieldsHtml = `
          <div class="form-grid-2">
            <label class="field"><span>Purchase Expenditure E (NGN)</span><input type="number" step="1000" min="0" name="purchase_expenditure" value="${Math.round(budget0 * 0.969)}" required /></label>
            <label class="field"><span>Available Purchasing Budget B (NGN)</span><input type="number" step="1000" min="0" name="available_budget" value="${budget0}" required /></label>
          </div>`;
      } else if (key === "average_inventory") {
        fieldsHtml = `
          <div style="margin-bottom:10px;">
            <label class="field">
              <span>Calculation Mode</span>
              <select id="avgInvMode">
                <option value="cycle">Replenishment Cycle Mode: I_avg = Q/2 + SS</option>
                <option value="midpoint">Period Midpoint Mode: I_avg = (I_begin + I_end) / 2</option>
              </select>
            </label>
          </div>
          <div class="form-grid-2" id="avgInvCycleFields">
            <label class="field"><span>Order Quantity Q (units)</span><input type="number" step="1" min="0" name="order_quantity" value="${estEoq}" /></label>
            <label class="field"><span>Safety Stock SS (units)</span><input type="number" step="1" min="0" name="safety_stock" value="20" /></label>
            <label class="field"><span>Unit Purchase Cost c (optional, NGN)</span><input type="number" step="10" min="0" name="unit_cost" value="${p.unit_cost}" /></label>
          </div>
          <div class="form-grid-2" id="avgInvMidFields" style="display:none;">
            <label class="field"><span>Beginning Inventory I_begin (units)</span><input type="number" step="1" min="0" name="beginning_inventory" value="${p.initial_inventory}" /></label>
            <label class="field"><span>Ending Inventory I_end (units)</span><input type="number" step="1" min="0" name="ending_inventory" value="40" /></label>
            <label class="field"><span>Unit Purchase Cost c (optional, NGN)</span><input type="number" step="10" min="0" name="unit_cost_mid" value="${p.unit_cost}" /></label>
          </div>`;
      } else if (key === "abc_classification") {
        fieldsHtml = `
          <div style="font-size:12px;color:var(--text-secondary);margin-bottom:8px;">
            Pre-loaded with your active catalog SKUs. Edit annual demand or unit cost to recompute Pareto A/B/C classes:
          </div>
          <div class="table-wrap" style="margin-bottom:10px;">
            <table class="compact-table">
              <thead><tr><th>SKU</th><th>Product Name</th><th class="num">Annual Demand</th><th class="num">Unit Cost (NGN)</th></tr></thead>
              <tbody id="abcItemsBody">
                ${products
                  .map(
                    (it) => `
                  <tr data-abc-row>
                    <td class="mono">${Fmt.esc(it.product_id)}<input type="hidden" class="abc-sku" value="${Fmt.esc(it.product_id)}" /></td>
                    <td><input type="text" class="abc-name" value="${Fmt.esc(it.product_name)}" style="width:140px;padding:4px 6px;border:1px solid var(--border-strong);border-radius:4px;" /></td>
                    <td class="num"><input type="number" class="abc-d" min="0" step="1" value="${Math.round((it.avg_daily_demand || 10) * 365)}" style="width:92px;padding:4px 6px;border:1px solid var(--border-strong);border-radius:4px;text-align:right;" /></td>
                    <td class="num"><input type="number" class="abc-c" min="0" step="10" value="${it.unit_cost}" style="width:92px;padding:4px 6px;border:1px solid var(--border-strong);border-radius:4px;text-align:right;" /></td>
                  </tr>`
                  )
                  .join("")}
              </tbody>
            </table>
          </div>`;
      } else if (key === "reorder_frequency") {
        fieldsHtml = `
          <div class="form-grid-2">
            <label class="field"><span>Annual Demand D (units/yr)</span><input type="number" step="1" min="0" name="annual_demand" value="${annD}" required /></label>
            <label class="field"><span>Order Quantity Q (units/order)</span><input type="number" step="1" min="1" name="order_quantity" value="${estEoq}" required /></label>
            <label class="field"><span>Operating Days / Year</span><input type="number" step="1" min="1" name="operating_days_per_year" value="365" required /></label>
          </div>`;
      }

      inputCard.innerHTML = `
        <div class="card-header">
          <div>
            <h3 class="card-title">${Fmt.esc(meta.title)}</h3>
            <div class="card-subtitle">Category: ${Fmt.esc(meta.cat)} &bull; Validated via live Python mathematical engine</div>
          </div>
          <span class="pill pill-blue">Module 06</span>
        </div>
        <form id="activeCalcForm">
          ${fieldsHtml}
          <div style="margin-top:14px;display:flex;gap:8px;">
            <button type="submit" class="btn btn-primary btn-sm">Compute Result</button>
          </div>
        </form>
      `;

      const modeSel = document.getElementById("avgInvMode");
      if (modeSel) {
        modeSel.addEventListener("change", () => {
          const isMid = modeSel.value === "midpoint";
          document.getElementById("avgInvCycleFields").style.display = isMid ? "none" : "grid";
          document.getElementById("avgInvMidFields").style.display = isMid ? "grid" : "none";
        });
      }

      document.getElementById("activeCalcForm").addEventListener("submit", (e) => {
        e.preventDefault();
        executeActiveCalc();
      });
    }

    function collectInputs(key) {
      const form = document.getElementById("activeCalcForm");
      if (key === "abc_classification") {
        const items = Array.from(document.querySelectorAll("[data-abc-row]")).map((tr) => ({
          sku: tr.querySelector(".abc-sku").value,
          name: tr.querySelector(".abc-name").value.trim() || "SKU",
          annual_demand: Number(tr.querySelector(".abc-d").value),
          unit_cost: Number(tr.querySelector(".abc-c").value),
        }));
        return { items };
      }
      if (key === "average_inventory") {
        const mode = document.getElementById("avgInvMode").value;
        if (mode === "midpoint") {
          const uc = form.querySelector('[name="unit_cost_mid"]').value.trim();
          return {
            beginning_inventory: Number(form.querySelector('[name="beginning_inventory"]').value),
            ending_inventory: Number(form.querySelector('[name="ending_inventory"]').value),
            unit_cost: uc === "" ? null : Number(uc),
          };
        }
        const uc = form.querySelector('[name="unit_cost"]').value.trim();
        return {
          order_quantity: Number(form.querySelector('[name="order_quantity"]').value),
          safety_stock: Number(form.querySelector('[name="safety_stock"]').value),
          unit_cost: uc === "" ? null : Number(uc),
        };
      }
      const fd = new FormData(form);
      const out = {};
      for (const [k, v] of fd.entries()) {
        const s = String(v).trim();
        out[k] = s === "" ? null : Number(s);
      }
      return out;
    }

    async function executeActiveCalc() {
      const resCard = document.getElementById("calcResultCard");
      const chartHost = document.getElementById("calcChartHost");
      Charts.destroyAll();
      chartHost.innerHTML = "";
      resCard.innerHTML = `<div class="loading-state">Computing exact mathematical derivation...</div>`;

      try {
        const inputs = collectInputs(activeCalc);
        const resp = await API.runCalculator(activeCalc, inputs);
        const res = resp.results;
        lastResult = res;
        const r = res.result || {};
        const primaryStr =
          r.primary_value == null
            ? `Undefined (${r.status || "zero denominator"})`
            : r.primary_unit === "NGN" || r.primary_unit === "NGN/year"
            ? Fmt.ngn(r.primary_value, 2)
            : r.primary_unit === "%"
            ? Fmt.pct(r.primary_value, 2)
            : `${Fmt.num(r.primary_value, 4)} ${r.primary_unit || ""}`;

        resCard.innerHTML = `
          <div class="card-header">
            <div>
              <h3 class="card-title">${Fmt.esc(res.title)} &mdash; Verified Result</h3>
              <div class="card-subtitle">${Fmt.esc(r.primary_label || "Computed Result")}</div>
            </div>
            <div style="display:flex;gap:6px;">
              <button type="button" class="btn btn-outline btn-sm" id="calcDlJsonBtn">JSON</button>
              <button type="button" class="btn btn-outline btn-sm" id="calcDlCsvBtn">CSV</button>
            </div>
          </div>

          <div class="formula-banner" id="calcFormulaRender"><code>${Fmt.esc(res.formula_plain)}</code></div>

          <div class="kpi-grid" style="margin-bottom:12px;">
            <div class="kpi-card accent-blue">
              <div class="kpi-label">${Fmt.esc(r.primary_label || "Final Result")}</div>
              <div class="kpi-value" style="font-size:20px;">${Fmt.esc(primaryStr)}</div>
              ${r.recommended_integer != null ? `<div class="kpi-foot">Recommended Integer: <strong>${Fmt.int(r.recommended_integer)} units</strong></div>` : ""}
              ${r.remaining_budget_ngn != null ? `<div class="kpi-foot">Remaining Capital: <strong>${Fmt.ngn(r.remaining_budget_ngn, 2)}</strong></div>` : ""}
              ${r.days_inventory_outstanding != null ? `<div class="kpi-foot">DIO: <strong>${Fmt.num(r.days_inventory_outstanding, 2)} days</strong></div>` : ""}
              ${r.cycle_length_days != null ? `<div class="kpi-foot">Order Cycle: <strong>${Fmt.num(r.cycle_length_days, 1)} days</strong></div>` : ""}
            </div>
            ${
              r.total_relevant_annual_cost_ngn != null
                ? `<div class="kpi-card accent-green"><div class="kpi-label">Total Relevant Annual Cost</div><div class="kpi-value" style="font-size:18px;">${Fmt.ngn(r.total_relevant_annual_cost_ngn, 2)}</div><div class="kpi-foot">Order ${Fmt.ngn(r.annual_ordering_cost_ngn, 0)} + Hold ${Fmt.ngn(r.annual_holding_cost_ngn, 0)}</div></div>`
                : ""
            }
            ${
              r.inventory_operating_cost_ngn != null
                ? `<div class="kpi-card"><div class="kpi-label">Inventory Operating Cost</div><div class="kpi-value" style="font-size:18px;">${Fmt.ngn(r.inventory_operating_cost_ngn, 2)}</div><div class="kpi-foot">Operating Share: ${r.operating_share_pct != null ? Fmt.pct(r.operating_share_pct, 2) : "N/A"}</div></div>`
                : ""
            }
          </div>

          ${
            res.warnings?.length
              ? `<div class="callout callout-warning">${res.warnings.map((w) => `<div>${Fmt.esc(w)}</div>`).join("")}</div>`
              : ""
          }

          <div style="font-size:12.5px;font-weight:600;color:var(--navy-900);margin:10px 0 6px;">Variable Definitions &amp; Units</div>
          <div class="table-wrap" style="margin-bottom:12px;">
            <table class="compact-table">
              <thead><tr><th>Symbol</th><th>Variable Name</th><th class="num">Value</th><th>Unit</th></tr></thead>
              <tbody>
                ${(res.variables || [])
                  .map(
                    (v) => `<tr>
                      <td class="mono"><strong>${Fmt.esc(v.symbol)}</strong></td>
                      <td>${Fmt.esc(v.name)}</td>
                      <td class="num">${typeof v.value === "number" ? Fmt.num(v.value, 4) : Fmt.esc(v.value)}</td>
                      <td style="color:var(--text-muted);">${Fmt.esc(v.unit)}</td>
                    </tr>`
                  )
                  .join("")}
              </tbody>
            </table>
          </div>

          <div style="font-size:12.5px;font-weight:600;color:var(--navy-900);margin:10px 0 6px;">Substituted Calculation Steps</div>
          <ul class="step-list" style="margin-bottom:12px;">
            ${(res.steps || []).map((st) => `<li class="mono" style="font-size:12px;">${Fmt.esc(st)}</li>`).join("")}
          </ul>

          <div class="callout callout-info" style="font-size:12.5px;">
            <strong>Mathematical Interpretation:</strong> ${Fmt.esc(res.interpretation)}
          </div>

          ${
            res.assumptions?.length
              ? `<details style="font-size:12px;color:var(--text-muted);margin-top:6px;">
                  <summary style="cursor:pointer;font-weight:600;">Documented Assumptions (${res.assumptions.length})</summary>
                  <ul style="margin:6px 0 0 18px;">${res.assumptions.map((a) => `<li>${Fmt.esc(a)}</li>`).join("")}</ul>
                </details>`
              : ""
          }
        `;

        // Render KaTeX formula cleanly
        const fEl = document.getElementById("calcFormulaRender");
        if (fEl && window.katex && res.formula_latex) {
          try {
            window.katex.render(res.formula_latex, fEl, { displayMode: true, throwOnError: false });
          } catch (_) {
            /* fallback to plain text already in element */
          }
        }

        document.getElementById("calcDlJsonBtn").addEventListener("click", () => {
          triggerDownload(`naijasme_calc_${res.calculator_key}.json`, JSON.stringify(res, null, 2), "application/json");
        });
        document.getElementById("calcDlCsvBtn").addEventListener("click", () => downloadCalcCsv(res));

        // Optional rich visualizations for EOQ curve & ABC Pareto
        if (activeCalc === "eoq" && r.primary_value > 0 && inputs.annual_demand > 0 && inputs.ordering_cost > 0) {
          chartHost.innerHTML = `<div class="card"><div class="card-header"><h3 class="card-title">Classical EOQ Cost Trade-Off Curve: TRC(Q) = (D/Q)S + (Q/2)H</h3></div><div class="chart-box chart-box-sm"><canvas id="eoqCurveChart"></canvas></div></div>`;
          const qs = [], ordC = [], holdC = [], totC = [];
          for (let step = 0; step <= 20; step++) {
            const q = Math.max(1, r.primary_value * (0.35 + step * 0.11));
            qs.push(Math.round(q));
            const oc = (inputs.annual_demand / q) * inputs.ordering_cost;
            const hc = (q / 2) * inputs.holding_cost;
            ordC.push(oc);
            holdC.push(hc);
            totC.push(oc + hc);
          }
          Charts.render("eoqCurveChart", {
            type: "line",
            data: {
              labels: qs,
              datasets: [
                { label: "Total Relevant Cost", data: totC, borderColor: Charts.PALETTE.navy, borderWidth: 2.5, tension: 0.25 },
                { label: "Ordering Cost (D/Q·S)", data: ordC, borderColor: Charts.PALETTE.blue, borderDash: [5, 4], tension: 0.25 },
                { label: "Holding Cost (Q/2·H)", data: holdC, borderColor: Charts.PALETTE.teal, borderDash: [5, 4], tension: 0.25 },
              ],
            },
            options: { scales: { x: { title: { display: true, text: "Order Quantity Q (units)" } }, y: { beginAtZero: true, title: { display: true, text: "Annual Cost (NGN)" } } } },
          });
        } else if (activeCalc === "abc_classification" && Array.isArray(r.classified_items)) {
          const items = r.classified_items;
          chartHost.innerHTML = `
            <div class="card">
              <div class="card-header"><h3 class="card-title">ABC Pareto Classification Results &amp; Chart</h3></div>
              <div class="chart-box chart-box-sm" style="margin-bottom:14px;"><canvas id="calcAbcChart"></canvas></div>
              <div class="table-wrap">
                <table class="compact-table">
                  <thead><tr><th>SKU</th><th>Product</th><th class="num">Annual Demand</th><th class="num">Unit Cost</th><th class="num">Annual Value</th><th class="num">Value Share</th><th class="num">Cumulative %</th><th>ABC Class</th></tr></thead>
                  <tbody>
                    ${items
                      .map(
                        (it) => `<tr>
                          <td class="mono">${Fmt.esc(it.sku)}</td>
                          <td><strong>${Fmt.esc(it.name)}</strong></td>
                          <td class="num">${Fmt.int(it.annual_demand)}</td>
                          <td class="num">${Fmt.ngn(it.unit_cost, 0)}</td>
                          <td class="num">${Fmt.ngn(it.annual_value_ngn, 0)}</td>
                          <td class="num">${Fmt.pct(it.value_share_pct, 2)}</td>
                          <td class="num">${Fmt.pct(it.cumulative_share_pct, 2)}</td>
                          <td><span class="pill ${it.abc_class === "A" ? "pill-blue" : it.abc_class === "B" ? "pill-warning" : "pill-neutral"}">Class ${it.abc_class}</span></td>
                        </tr>`
                      )
                      .join("")}
                  </tbody>
                </table>
              </div>
            </div>`;
          Charts.render("calcAbcChart", {
            type: "bar",
            data: {
              labels: items.map((x) => `${x.name} (${x.abc_class})`),
              datasets: [
                { type: "bar", label: "Annual Value (NGN)", data: items.map((x) => x.annual_value_ngn), backgroundColor: Charts.PALETTE.navy, yAxisID: "y" },
                { type: "line", label: "Cumulative Share (%)", data: items.map((x) => x.cumulative_share_pct), borderColor: Charts.PALETTE.amber, borderWidth: 2.5, yAxisID: "y1" },
              ],
            },
            options: { scales: { y: { position: "left", beginAtZero: true }, y1: { position: "right", min: 0, max: 105, grid: { drawOnChartArea: false } } } },
          });
        }
      } catch (err) {
        resCard.innerHTML = `<div class="callout callout-danger"><strong>Validation Error:</strong> ${Fmt.esc(err.message)}</div>`;
      }
    }

    container.querySelectorAll("[data-calc-key]").forEach((btn) => {
      btn.addEventListener("click", () => {
        activeCalc = btn.getAttribute("data-calc-key");
        container.querySelectorAll("[data-calc-key]").forEach((b) => b.classList.toggle("active", b === btn));
        renderInputForm(activeCalc, selectedSku);
        executeActiveCalc();
      });
    });

    document.getElementById("calcFillBtn").addEventListener("click", () => {
      const pid = document.getElementById("calcSkuPicker").value;
      const found = products.find((x) => x.product_id === pid);
      if (found) {
        selectedSku = found;
        renderInputForm(activeCalc, selectedSku);
        executeActiveCalc();
      }
    });

    renderInputForm(activeCalc, selectedSku);
    await executeActiveCalc();
  }

  /* =========================================================================
   * PAGE F (MODULE 07): INVENTORY OPTIMIZATION ENGINE (SINGLE, MULTI-SUPPLIER, COMPARE)
   * ========================================================================= */
  async function renderOptimizer(container, app) {
    const ws = app.state.workspace;
    let activeTab = "single";

    container.innerHTML = `
      <div class="tab-bar" id="optTabBar">
        <button type="button" class="tab-btn active" data-opt-tab="single">Single-Supplier MILP</button>
        <button type="button" class="tab-btn" data-opt-tab="multi">Multi-Supplier Selection MILP</button>
        <button type="button" class="tab-btn" data-opt-tab="history">Saved History &amp; Run Comparison</button>
      </div>
      <div id="optTabHost"></div>
    `;

    function bindTabs() {
      container.querySelectorAll("[data-opt-tab]").forEach((btn) => {
        btn.addEventListener("click", () => {
          activeTab = btn.getAttribute("data-opt-tab");
          container.querySelectorAll("[data-opt-tab]").forEach((b) => b.classList.toggle("active", b === btn));
          renderActiveTab();
        });
      });
    }

    async function renderSingleTab(host) {
      host.innerHTML = `
        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">MILP Solver Configuration (scipy.optimize.milp / HiGHS)</h3>
              <div class="card-subtitle">Select SKUs, planning horizon, experimental overrides, and save named runs for side-by-side comparison.</div>
            </div>
            <button class="btn btn-outline btn-sm" id="optTestInfeasibleBtn" title="Demonstrate honest infeasibility detection when initial inventory exceeds storage capacity">
              Test Infeasible Case
            </button>
          </div>

          <div style="margin-bottom:14px;">
            <div style="font-size:12px;font-weight:600;color:var(--text-secondary);margin-bottom:6px;">Select Products to Optimize (supports Single-Product &amp; Multi-Product):</div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;" id="optSkuChecks">
              ${ws.products
                .map(
                  (p) => `
                <label class="checkbox-chip">
                  <input type="checkbox" value="${Fmt.esc(p.product_id)}" checked />
                  <span><strong>${Fmt.esc(p.product_name)}</strong> (${Fmt.esc(p.product_id)})</span>
                </label>`
                )
                .join("")}
            </div>
          </div>

          <div class="form-grid-3" style="margin-bottom:12px;">
            <label class="field">
              <span>Run Label (Saved to History)</span>
              <input type="text" id="optRunLabel" placeholder="e.g. Base 4-Week Plan" value="Monthly Baseline Plan" />
            </label>
            <label class="field">
              <span>Run Notes (Optional)</span>
              <input type="text" id="optRunNotes" placeholder="e.g. Standard NGN 800k/wk budget" />
            </label>
            <label class="field">
              <span>Periods to Solve (1&ndash;${ws.budgets.length})</span>
              <input type="number" id="optPeriods" min="1" max="${ws.budgets.length}" value="${ws.budgets.length}" />
            </label>
          </div>

          <div class="form-row" style="margin-bottom:12px;">
            <label class="field" style="width:170px;">
              <span>Solver Time Limit (s)</span>
              <input type="number" id="optTimeLimit" min="1" max="120" value="30" />
            </label>
            <label class="field" style="width:185px;">
              <span>Baseline Service Level &alpha;</span>
              <input type="number" id="optAlpha" min="0.5" max="0.999" step="0.01" value="${ws.service_level || 0.95}" />
            </label>
            <button class="btn btn-primary" id="optRunBtn">Run &amp; Save MILP Optimization</button>
          </div>

          <details style="background:var(--bg-muted);padding:10px 14px;border-radius:var(--radius-sm);border:1px solid var(--border-subtle);">
            <summary style="cursor:pointer;font-weight:600;font-size:12.5px;color:var(--navy-900);">
              Experimental Run Overrides (Budget, Storage, Holding, Ordering, Shortage, Supplier Limits &amp; Initial Stock)
            </summary>
            <div style="font-size:11.5px;color:var(--text-muted);margin:6px 0 10px;">
              Applies temporary multipliers for this optimization run only without changing your saved workspace defaults.
            </div>
            <div class="form-grid-3">
              <label class="field"><span>Budget Scale (&times;)</span><input type="number" step="0.05" min="0" id="ovrBudget" value="1.00" /></label>
              <label class="field"><span>Storage Scale (&times;)</span><input type="number" step="0.05" min="0.05" id="ovrStorage" value="1.00" /></label>
              <label class="field"><span>Holding Cost Scale (&times;)</span><input type="number" step="0.05" min="0" id="ovrHold" value="1.00" /></label>
              <label class="field"><span>Ordering Cost Scale (&times;)</span><input type="number" step="0.05" min="0" id="ovrOrder" value="1.00" /></label>
              <label class="field"><span>Shortage Penalty Scale (&times;)</span><input type="number" step="0.05" min="0" id="ovrShort" value="1.00" /></label>
              <label class="field"><span>Supplier Max Qty Scale (&times;)</span><input type="number" step="0.05" min="0" id="ovrMaxQty" value="1.00" /></label>
              <label class="field"><span>MOQ Scale (&times;)</span><input type="number" step="0.05" min="0" id="ovrMoq" value="1.00" /></label>
              <label class="field"><span>Initial Inventory Scale (&times;)</span><input type="number" step="0.1" min="0" id="ovrInitInv" value="1.00" /></label>
            </div>
          </details>
        </div>

        <div id="optOutputArea"><div class="loading-state">Loading optimization solution...</div></div>
      `;

      function renderOptimizationOutput(bundle) {
        const out = document.getElementById("optOutputArea");
        const opt = bundle.optimization;
        const comp = bundle.comparison;
        const solver = opt.solver;
        const ver = opt.verification;
        const om = opt.metrics;
        const bc = opt.binding_constraints || { active_constraint_types: [], explanations: [] };

        if (!solver.is_feasible) {
          out.innerHTML = `
            <div class="card">
              <div class="card-header">
                <h3 class="card-title">Solver Diagnostic Result</h3>
                <div style="display:flex;gap:8px;">${Fmt.solverBadge(solver)} ${Fmt.verifyBadge(ver)}</div>
              </div>
              <div class="callout callout-danger">
                <strong>Infeasible / Unsolved Problem:</strong> ${Fmt.esc(opt.explanation)}
                ${
                  solver.infeasibility_reasons?.length
                    ? `<ul style="margin:8px 0 0 18px;">${solver.infeasibility_reasons.map((x) => `<li>${Fmt.esc(x)}</li>`).join("")}</ul>`
                    : ""
                }
              </div>
              <p style="font-size:12.5px;color:var(--text-secondary);">
                Honesty Guarantee: NaijaSME Optimizer never displays an optimal badge or synthetic fallback quantities when HiGHS reports infeasibility.
              </p>
            </div>`;
          return;
        }

        const periods = opt.decisions.periods;
        const prodIds = opt.decisions.product_ids;
        const prodNames = opt.decisions.product_names;
        const qMat = opt.decisions.purchase_quantities;
        const invMat = opt.decisions.ending_inventory;
        const uMat = opt.decisions.unmet_demand;
        const yMat = opt.decisions.order_placed;
        const totSpend = om.costs.purchase_expenditure || 0;
        const remBud = om.purchasing_and_resources.total_remaining_budget;

        const prioRows = [...(om.per_product || [])].sort(
          (a, b) => b.purchase_expenditure - a.purchase_expenditure
        );

        out.innerHTML = `
          <div class="card">
            <div class="card-header">
              <div>
                <h3 class="card-title">Solver Status &amp; Objective Decomposition</h3>
                <div class="card-subtitle">${Fmt.esc(opt.explanation)}</div>
              </div>
              <div style="display:flex;gap:8px;flex-wrap:wrap;">
                ${Fmt.solverBadge(solver)}
                ${Fmt.verifyBadge(ver)}
                <span class="pill pill-neutral">${solver.num_variables} vars / ${solver.num_constraints} constraints</span>
                <span class="pill pill-neutral">${Fmt.num(solver.solve_time_ms, 1)} ms</span>
              </div>
            </div>

            ${
              opt.warnings.length
                ? `<div class="callout callout-warning"><strong>Warnings:</strong><ul style="margin:4px 0 0 18px;">${opt.warnings.map((w) => `<li>${Fmt.esc(w)}</li>`).join("")}</ul></div>`
                : ""
            }

            <div class="kpi-grid">
              <div class="kpi-card accent-green">
                <div class="kpi-label">Objective Value Z*</div>
                <div class="kpi-value">${Fmt.ngn(om.costs.total_inventory_cost, 2)}</div>
                <div class="kpi-foot">MIP Gap: ${solver.mip_gap_achieved != null ? solver.mip_gap_achieved.toExponential(2) : "0.00"}</div>
              </div>
              <div class="kpi-card">
                <div class="kpi-label">Purchase Expenditure</div>
                <div class="kpi-value">${Fmt.ngn(totSpend, 0)}</div>
                <div class="kpi-foot">Budget Util: ${Fmt.pct(om.purchasing_and_resources.budget_utilization_pct, 2)}</div>
              </div>
              <div class="kpi-card accent-blue">
                <div class="kpi-label">Remaining Budget</div>
                <div class="kpi-value">${Fmt.ngn(remBud, 0)}</div>
                <div class="kpi-foot">Of ${Fmt.ngn(om.purchasing_and_resources.total_available_budget, 0)} available</div>
              </div>
              <div class="kpi-card">
                <div class="kpi-label">Inventory Operating Cost</div>
                <div class="kpi-value">${Fmt.ngn(om.costs.inventory_operating_cost, 2)}</div>
                <div class="kpi-foot">Order ${Fmt.ngn(om.costs.ordering_cost, 0)} + Hold ${Fmt.ngn(om.costs.holding_cost, 0)} + Short ${Fmt.ngn(om.costs.unmet_demand_cost, 0)}</div>
              </div>
              <div class="kpi-card">
                <div class="kpi-label">Fill Rate / Expected Shortages</div>
                <div class="kpi-value">${Fmt.pct(om.service_and_demand.fill_rate_pct, 2)}</div>
                <div class="kpi-foot">Shortages: ${Fmt.int(om.service_and_demand.stockout_units)} u &bull; Peak Stor: ${Fmt.pct(om.purchasing_and_resources.peak_storage_utilization_pct, 1)}</div>
              </div>
            </div>
          </div>

          <div class="card">
            <div class="card-header">
              <div>
                <h3 class="card-title">Explanation of Binding Constraints</h3>
                <div class="card-subtitle">Primal slack diagnostics identifying exactly which limits actively shape the optimal purchasing plan</div>
              </div>
              <div>
                ${
                  bc.active_constraint_types?.length
                    ? bc.active_constraint_types.map((t) => `<span class="bind-badge">${Fmt.esc(t)} Binding</span>`).join("")
                    : '<span class="bind-badge bind-badge-none">No Binding Bottlenecks</span>'
                }
              </div>
            </div>
            <ul class="step-list">
              ${(bc.explanations || []).map((ex) => `<li>${Fmt.esc(ex)}</li>`).join("")}
            </ul>
          </div>

          <div class="card">
            <div class="card-header">
              <div>
                <h3 class="card-title">MILP Product Purchasing Prioritization</h3>
                <div class="card-subtitle">Ordered by MILP-allocated capital expenditure across the planning horizon</div>
              </div>
            </div>
            <div class="table-wrap">
              <table class="compact-table">
                <thead><tr><th>Rank</th><th>Product</th><th class="num">Recommended Qty</th><th class="num">Purchase Spend</th><th class="num">Spend Share</th><th class="num">Ending Stock</th><th class="num">Shortages</th><th class="num">Fill Rate</th></tr></thead>
                <tbody>
                  ${prioRows
                    .map(
                      (r, idx) => `<tr>
                        <td class="mono"><strong>#${idx + 1}</strong></td>
                        <td><strong>${Fmt.esc(r.product_name)}</strong> <span class="mono" style="color:var(--text-muted);">${Fmt.esc(r.product_id)}</span></td>
                        <td class="num"><strong>${Fmt.int(r.total_purchased)}</strong></td>
                        <td class="num">${Fmt.ngn(r.purchase_expenditure, 0)}</td>
                        <td class="num">${totSpend > 0 ? Fmt.pct((r.purchase_expenditure / totSpend) * 100, 1) : "0.0%"}</td>
                        <td class="num">${Fmt.int(r.ending_inventory_final)}</td>
                        <td class="num" style="${r.unmet_demand > 0 ? "color:var(--crimson-700);font-weight:600;" : ""}">${Fmt.int(r.unmet_demand)}</td>
                        <td class="num">${Fmt.pct(r.fill_rate_pct, 2)}</td>
                      </tr>`
                    )
                    .join("")}
                </tbody>
              </table>
            </div>
          </div>

          <div class="card">
            <div class="card-header">
              <div>
                <h3 class="card-title">Recommended Integer Purchasing Quantities q[i, t]</h3>
                <div class="card-subtitle">Each cell shows integer purchase quantity q (and unmet u in parentheses if any).</div>
              </div>
            </div>
            <div class="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Product</th>
                    ${periods.map((t) => `<th class="num">Period ${t}</th>`).join("")}
                    <th class="num">Total Purchased</th>
                    <th class="num">Total Unmet</th>
                  </tr>
                </thead>
                <tbody>
                  ${prodIds
                    .map((pid, i) => {
                      const totQ = qMat[i].reduce((a, b) => a + b, 0);
                      const totU = uMat[i].reduce((a, b) => a + b, 0);
                      return `
                      <tr>
                        <td><strong>${Fmt.esc(prodNames[i])}</strong> <span class="mono" style="color:var(--text-muted);">${Fmt.esc(pid)}</span></td>
                        ${periods
                          .map(
                            (_, t) => `
                          <td class="num">
                            <strong>${Fmt.int(qMat[i][t])}</strong>
                            ${yMat[i][t] ? '<span style="color:var(--blue-600);font-size:11px;"> (order)</span>' : '<span style="color:var(--text-muted);font-size:11px;"> &mdash;</span>'}
                            ${uMat[i][t] > 0 ? `<div style="color:var(--crimson-700);font-size:11px;">unmet: ${Fmt.int(uMat[i][t])}</div>` : ""}
                          </td>`
                          )
                          .join("")}
                        <td class="num"><strong>${Fmt.int(totQ)}</strong></td>
                        <td class="num" style="${totU > 0 ? "color:var(--crimson-700);font-weight:600;" : ""}">${Fmt.int(totU)}</td>
                      </tr>`;
                    })
                    .join("")}
                </tbody>
              </table>
            </div>
          </div>

          <div class="grid-2">
            <div class="card">
              <div class="card-header"><h3 class="card-title">Ending Inventory Projections I[i, t]</h3></div>
              <div class="chart-box"><canvas id="optInvChart"></canvas></div>
            </div>
            <div class="card">
              <div class="card-header"><h3 class="card-title">Constraint Utilization by Period (%)</h3></div>
              <div class="chart-box"><canvas id="optUtilChart"></canvas></div>
            </div>
          </div>

          ${
            comp?.comparable
              ? `
          <div class="card">
            <div class="card-header">
              <div>
                <h3 class="card-title">Optimized (MILP) vs Conventional Baseline (s, Q) Comparison</h3>
                <div class="card-subtitle">${Fmt.esc(comp.summary)}</div>
              </div>
            </div>
            <div class="table-wrap">
              <table class="compact-table">
                <thead>
                  <tr><th>Metric</th><th class="num">Optimized (MILP)</th><th class="num">Baseline (s, Q)</th><th class="num">Diff (Opt &minus; Base)</th><th class="num">% Diff</th></tr>
                </thead>
                <tbody>
                  ${[
                    ["Total Inventory Cost (NGN)", "total_inventory_cost", "ngn"],
                    ["Inventory Operating Cost (NGN)", "inventory_operating_cost", "ngn"],
                    ["Purchase Expenditure (NGN)", "purchase_expenditure", "ngn"],
                    ["Ordering Cost (NGN)", "ordering_cost", "ngn"],
                    ["Holding Cost (NGN)", "holding_cost", "ngn"],
                    ["Unmet-Demand Cost (NGN)", "unmet_demand_cost", "ngn"],
                    ["Fill Rate (%)", "fill_rate_pct", "pct"],
                    ["Stockout Units", "stockout_units", "int"],
                    ["Inventory Turnover", "inventory_turnover", "num"],
                    ["Budget Utilization (%)", "budget_utilization_pct", "pct"],
                  ]
                    .map(([label, key, kind]) => {
                      const row = comp.metrics_comparison[key];
                      const fmtVal = (v) =>
                        kind === "ngn" ? Fmt.ngn(v) : kind === "pct" ? Fmt.pct(v) : kind === "int" ? Fmt.int(v) : Fmt.num(v, 2);
                      const fmtSigned = (v) => (v == null ? "N/A" : (v > 0 ? "+" : "") + fmtVal(v));
                      const pctStr =
                        row.percentage_diff != null ? `${row.percentage_diff >= 0 ? "+" : ""}${row.percentage_diff.toFixed(2)}%` : `N/A (${row.status})`;
                      return `<tr><td><strong>${label}</strong></td><td class="num">${fmtVal(row.optimized)}</td><td class="num">${fmtVal(row.baseline)}</td><td class="num">${fmtSigned(row.absolute_diff)}</td><td class="num">${Fmt.esc(pctStr)}</td></tr>`;
                    })
                    .join("")}
                </tbody>
              </table>
            </div>
          </div>`
              : ""
          }

          <div class="card">
            <div class="card-header">
              <div>
                <h3 class="card-title">Independent 8-Point Solution Verification Audit</h3>
                <div class="card-subtitle">Decoupled pure-NumPy residual check on every constraint and variable bound</div>
              </div>
              ${Fmt.verifyBadge(ver)}
            </div>
            <div class="table-wrap">
              <table class="compact-table">
                <thead><tr><th>Check</th><th>Status</th><th class="num">Max Violation</th><th class="num">Tolerance</th><th>Audit Details</th></tr></thead>
                <tbody>
                  ${ver.checks
                    .map(
                      (c) => `<tr>
                        <td class="mono">${Fmt.esc(c.name)}</td>
                        <td>${c.passed ? '<span class="pill pill-success">PASS</span>' : '<span class="pill pill-danger">FAIL</span>'}</td>
                        <td class="num">${c.max_violation.toExponential(2)}</td>
                        <td class="num">${c.tolerance.toExponential(2)}</td>
                        <td>${Fmt.esc(c.details)}</td>
                      </tr>`
                    )
                    .join("")}
                </tbody>
              </table>
            </div>
          </div>
        `;

        Charts.render("optInvChart", {
          type: "line",
          data: {
            labels: periods.map((t) => `Period ${t}`),
            datasets: prodNames.map((name, i) => ({
              label: name,
              data: invMat[i],
              borderColor: Charts.SERIES_COLORS[i % Charts.SERIES_COLORS.length],
              backgroundColor: Charts.SERIES_COLORS[i % Charts.SERIES_COLORS.length],
              tension: 0.2,
            })),
          },
          options: { scales: { y: { beginAtZero: true, title: { display: true, text: "Ending Inventory (units)" } } } },
        });

        const budPer = om.purchasing_and_resources.budget_utilization_by_period;
        const storPer = om.purchasing_and_resources.storage_utilization_by_period;
        Charts.render("optUtilChart", {
          type: "bar",
          data: {
            labels: periods.map((t) => `Period ${t}`),
            datasets: [
              { label: "Budget Utilization (%)", data: budPer.map((x) => x.utilization_pct || 0), backgroundColor: Charts.PALETTE.navy },
              { label: "Storage Utilization (%)", data: storPer.map((x) => x.utilization_pct || 0), backgroundColor: Charts.PALETTE.blue },
            ],
          },
          options: { scales: { y: { beginAtZero: true, max: 105, title: { display: true, text: "Utilization (%)" } } } },
        });
      }

      async function executeOpt(forceInfeasible = false) {
        const out = document.getElementById("optOutputArea");
        out.innerHTML = `<div class="loading-state">Running HiGHS MILP branch-and-cut solver &amp; independent 8-point verifier...</div>`;

        const selectedIds = Array.from(document.querySelectorAll("#optSkuChecks input:checked")).map((x) => x.value);
        if (!selectedIds.length) {
          out.innerHTML = `<div class="callout callout-warning">Select at least one product to optimize.</div>`;
          return;
        }
        const nPer = Math.max(1, Math.min(ws.budgets.length, parseInt(document.getElementById("optPeriods").value, 10) || ws.budgets.length));
        const time_limit_sec = Number(document.getElementById("optTimeLimit").value) || 30;
        const service_level = Number(document.getElementById("optAlpha").value) || 0.95;
        const run_label = document.getElementById("optRunLabel").value.trim() || null;
        const notes = document.getElementById("optRunNotes").value.trim() || null;

        const mBud = Number(document.getElementById("ovrBudget").value);
        const mStor = Number(document.getElementById("ovrStorage").value);
        const mHold = Number(document.getElementById("ovrHold").value);
        const mOrd = Number(document.getElementById("ovrOrder").value);
        const mShort = Number(document.getElementById("ovrShort").value);
        const mMax = Number(document.getElementById("ovrMaxQty").value);
        const mMoq = Number(document.getElementById("ovrMoq").value);
        const mInit = Number(document.getElementById("ovrInitInv").value);

        const selectedProducts = ws.products
          .filter((p) => selectedIds.includes(p.product_id))
          .map((p) => ({
            ...p,
            holding_cost_per_period: Number((p.holding_cost_per_period * mHold).toFixed(4)),
            annual_holding_cost: p.annual_holding_cost != null ? Number((p.annual_holding_cost * mHold).toFixed(2)) : null,
            fixed_order_cost: Number((p.fixed_order_cost * mOrd).toFixed(2)),
            shortage_penalty: Number((p.shortage_penalty * mShort).toFixed(2)),
            max_supplier_qty: Math.max(0, Math.round(p.max_supplier_qty * mMax)),
            moq: Math.max(0, Math.round(p.moq * mMoq)),
            initial_inventory: forceInfeasible ? Math.max(p.initial_inventory, 500) : Math.max(0, Math.round(p.initial_inventory * mInit)),
          }));

        const dm = {};
        selectedProducts.forEach((p) => {
          dm[p.product_id] = (ws.demand_matrix[p.product_id] || []).slice(0, nPer);
        });

        const payload = {
          products: selectedProducts,
          demand_matrix: dm,
          budgets: ws.budgets.slice(0, nPer).map((b) => Math.max(0, b * mBud)),
          storage_capacities: forceInfeasible
            ? ws.storage_capacities.slice(0, nPer).map(() => 0.001)
            : ws.storage_capacities.slice(0, nPer).map((w) => Math.max(0, w * mStor)),
          period_days: ws.period_days,
          time_limit_sec,
          service_level,
          run_label: forceInfeasible ? "Infeasible Storage Stress Test" : run_label,
          notes,
          include_baseline_comparison: true,
        };

        try {
          const resp = await API.runOptimize(payload);
          const isCleanDefault =
            !forceInfeasible &&
            selectedIds.length === ws.products.length &&
            nPer === ws.budgets.length &&
            mBud === 1 && mStor === 1 && mHold === 1 && mOrd === 1 && mShort === 1 && mMax === 1 && mMoq === 1 && mInit === 1;
          if (isCleanDefault) {
            app.state.lastOptimization = resp.results;
          }
          renderOptimizationOutput(resp.results);
          app.toast(`Saved optimization run (${resp.results.run_id}).`, "success");
        } catch (err) {
          out.innerHTML = `<div class="callout callout-danger">Optimization Error: ${Fmt.esc(err.message)}</div>`;
        }
      }

      document.getElementById("optRunBtn").addEventListener("click", () => executeOpt(false));
      document.getElementById("optTestInfeasibleBtn").addEventListener("click", () => executeOpt(true));

      if (app.state.lastOptimization) {
        renderOptimizationOutput(app.state.lastOptimization);
      } else {
        await executeOpt(false);
      }
    }

    async function renderMultiSupplierTab(host) {
      host.innerHTML = `<div class="loading-state">Loading primary and secondary supplier quotes...</div>`;
      const qResp = await API.getDefaultMultiSupplierQuotes();
      const quotes = qResp.results.quotes || [];
      const defaultAggCap = qResp.results.default_aggregate_capacities?.["SUP-BULK-ALT"] || 1200;

      host.innerHTML = `
        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">Multi-Supplier Selection MILP (Advanced Extension: q[i, s, t], y[i, s, t])</h3>
              <div class="card-subtitle">Simultaneously chooses optimal supplier(s) and integer quantities under vendor-specific prices, delivery fees, MOQs, max caps, and aggregate vendor capacity.</div>
            </div>
            <span class="pill pill-blue">Multi-Vendor MILP</span>
          </div>

          <div class="table-wrap" style="margin-bottom:14px;">
            <table class="compact-table">
              <thead><tr><th>SKU</th><th>Supplier</th><th class="num">Unit Cost c[i,s]</th><th class="num">Fixed Fee K[i,s]</th><th class="num">MOQ</th><th class="num">Max Qty</th></tr></thead>
              <tbody id="msQuotesBody">
                ${quotes
                  .map(
                    (q, idx) => `
                  <tr data-ms-idx="${idx}">
                    <td class="mono">${Fmt.esc(q.product_id)}<input type="hidden" class="ms-pid" value="${Fmt.esc(q.product_id)}" /><input type="hidden" class="ms-sid" value="${Fmt.esc(q.supplier_id)}" /><input type="hidden" class="ms-sname" value="${Fmt.esc(q.supplier_name)}" /></td>
                    <td><strong>${Fmt.esc(q.supplier_name)}</strong> <span class="mono" style="font-size:11px;color:var(--text-muted);">(${Fmt.esc(q.supplier_id)})</span></td>
                    <td class="num"><input type="number" class="ms-cost" min="0" step="10" value="${q.unit_cost}" style="width:92px;padding:4px 6px;border:1px solid var(--border-strong);border-radius:4px;text-align:right;" /></td>
                    <td class="num"><input type="number" class="ms-fee" min="0" step="100" value="${q.fixed_order_cost}" style="width:92px;padding:4px 6px;border:1px solid var(--border-strong);border-radius:4px;text-align:right;" /></td>
                    <td class="num"><input type="number" class="ms-moq" min="0" step="1" value="${q.moq}" style="width:74px;padding:4px 6px;border:1px solid var(--border-strong);border-radius:4px;text-align:right;" /></td>
                    <td class="num"><input type="number" class="ms-max" min="0" step="1" value="${q.max_order_qty}" style="width:82px;padding:4px 6px;border:1px solid var(--border-strong);border-radius:4px;text-align:right;" /></td>
                  </tr>`
                  )
                  .join("")}
              </tbody>
            </table>
          </div>

          <div class="form-row">
            <label class="field" style="width:280px;">
              <span>Aggregate Cap for Secondary Vendor (SUP-BULK-ALT, units/period)</span>
              <input type="number" id="msBulkCap" min="0" step="50" value="${defaultAggCap}" />
            </label>
            <button type="button" class="btn btn-primary" id="msRunBtn">Solve Multi-Supplier MILP</button>
          </div>
        </div>
        <div id="msOutputArea"><div class="loading-state">Click "Solve Multi-Supplier MILP" or running initial comparison...</div></div>
      `;

      async function runMs() {
        const out = document.getElementById("msOutputArea");
        out.innerHTML = `<div class="loading-state">Solving multi-supplier integer selection MILP and 8-point independent verifier...</div>`;
        const editedQuotes = Array.from(document.querySelectorAll("[data-ms-idx]")).map((tr) => ({
          product_id: tr.querySelector(".ms-pid").value,
          supplier_id: tr.querySelector(".ms-sid").value,
          supplier_name: tr.querySelector(".ms-sname").value,
          unit_cost: Number(tr.querySelector(".ms-cost").value),
          fixed_order_cost: Number(tr.querySelector(".ms-fee").value),
          moq: parseInt(tr.querySelector(".ms-moq").value, 10),
          max_order_qty: parseInt(tr.querySelector(".ms-max").value, 10),
        }));
        const bulkCap = parseInt(document.getElementById("msBulkCap").value, 10);
        const aggCaps = Number.isFinite(bulkCap) && bulkCap > 0 ? { "SUP-BULK-ALT": bulkCap } : null;

        try {
          const resp = await API.runMultiSupplierOptimize({
            quotes: editedQuotes,
            supplier_aggregate_capacities: aggCaps,
          });
          const d = resp.results;
          const ms = d.multi_supplier;
          const ver = ms.verification;
          const sav = d.multi_supplier_savings_ngn;

          out.innerHTML = `
            <div class="card">
              <div class="card-header">
                <div>
                  <h3 class="card-title">Multi-Supplier Optimal Result vs Single-Supplier Benchmark</h3>
                  <div class="card-subtitle">${Fmt.esc(ms.explanation)}</div>
                </div>
                <div style="display:flex;gap:8px;flex-wrap:wrap;">
                  ${Fmt.solverBadge(ms.solver)}
                  ${Fmt.verifyBadge(ver)}
                </div>
              </div>
              <div class="kpi-grid">
                <div class="kpi-card accent-green"><div class="kpi-label">Multi-Supplier Optimal Z*</div><div class="kpi-value">${Fmt.ngn(ms.costs.total_inventory_cost, 2)}</div><div class="kpi-foot">${ms.solver.num_supplier_quotes} quotes &bull; ${Fmt.num(ms.solver.solve_time_ms, 1)} ms</div></div>
                <div class="kpi-card"><div class="kpi-label">Single-Supplier Benchmark</div><div class="kpi-value">${Fmt.ngn(d.single_supplier_benchmark_cost_ngn, 2)}</div><div class="kpi-foot">Primary vendor only</div></div>
                <div class="kpi-card accent-blue"><div class="kpi-label">Multi-Sourcing Savings</div><div class="kpi-value">${sav != null ? Fmt.ngn(sav, 2) : "N/A"}</div><div class="kpi-foot">Fill Rate: ${Fmt.pct(ms.kpis.fill_rate_pct, 2)}</div></div>
                <div class="kpi-card"><div class="kpi-label">Remaining Capital</div><div class="kpi-value">${Fmt.ngn(ms.kpis.remaining_budget_ngn, 0)}</div><div class="kpi-foot">Budget Util: ${Fmt.pct(ms.kpis.budget_utilization_pct, 2)}</div></div>
              </div>
            </div>

            <div class="grid-2">
              <div class="card">
                <div class="card-header"><h3 class="card-title">Purchasing Spend Allocation by Supplier</h3></div>
                <div class="chart-box chart-box-sm"><canvas id="msVendorChart"></canvas></div>
              </div>
              <div class="card">
                <div class="card-header"><h3 class="card-title">Supplier Allocation Summary</h3></div>
                <div class="table-wrap">
                  <table class="compact-table">
                    <thead><tr><th>Supplier</th><th class="num">Total Units</th><th class="num">Orders</th><th class="num">Purchase Spend</th></tr></thead>
                    <tbody>
                      ${(ms.supplier_allocation_summary || [])
                        .map(
                          (s) => `<tr>
                            <td><strong>${Fmt.esc(s.supplier_name)}</strong><div class="mono" style="font-size:11px;color:var(--text-muted);">${Fmt.esc(s.supplier_id)}</div></td>
                            <td class="num">${Fmt.int(s.total_units)}</td>
                            <td class="num">${Fmt.int(s.total_orders)}</td>
                            <td class="num"><strong>${Fmt.ngn(s.total_spend_ngn, 0)}</strong></td>
                          </tr>`
                        )
                        .join("")}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>

            <div class="card">
              <div class="card-header"><h3 class="card-title">Optimal Product-to-Supplier Purchasing Schedule q[i, s, t]</h3></div>
              <div class="table-wrap">
                <table class="compact-table">
                  <thead><tr><th>Product</th><th>Selected Supplier</th><th class="num">Unit Price</th><th class="num">By Period</th><th class="num">Total Units</th><th class="num">Purchase Spend</th><th class="num">Order Fees</th></tr></thead>
                  <tbody>
                    ${(ms.supplier_selections || [])
                      .map(
                        (s) => `<tr>
                          <td><strong>${Fmt.esc(s.product_name)}</strong> <span class="mono" style="color:var(--text-muted);">${Fmt.esc(s.product_id)}</span></td>
                          <td>${Fmt.esc(s.supplier_name)}</td>
                          <td class="num">${Fmt.ngn(s.unit_cost_ngn, 0)}</td>
                          <td class="num mono">[${s.quantities_by_period.join(", ")}]</td>
                          <td class="num"><strong>${Fmt.int(s.total_purchased_units)}</strong></td>
                          <td class="num">${Fmt.ngn(s.purchase_spend_ngn, 0)}</td>
                          <td class="num">${Fmt.ngn(s.ordering_cost_ngn, 0)}</td>
                        </tr>`
                      )
                      .join("")}
                  </tbody>
                </table>
              </div>
            </div>

            <div class="card">
              <div class="card-header"><h3 class="card-title">Independent 8-Point Multi-Supplier Verification Audit</h3>${Fmt.verifyBadge(ver)}</div>
              <div class="table-wrap">
                <table class="compact-table">
                  <thead><tr><th>Check</th><th>Status</th><th class="num">Max Violation</th><th>Audit Details</th></tr></thead>
                  <tbody>
                    ${(ver.checks || [])
                      .map(
                        (c) => `<tr>
                          <td class="mono">${Fmt.esc(c.name)}</td>
                          <td>${c.passed ? '<span class="pill pill-success">PASS</span>' : '<span class="pill pill-danger">FAIL</span>'}</td>
                          <td class="num">${c.max_violation.toExponential(2)}</td>
                          <td>${Fmt.esc(c.details)}</td>
                        </tr>`
                      )
                      .join("")}
                  </tbody>
                </table>
              </div>
            </div>
          `;

          Charts.render("msVendorChart", {
            type: "bar",
            data: {
              labels: (ms.supplier_allocation_summary || []).map((s) => s.supplier_name),
              datasets: [{ label: "Allocated Purchase Spend (NGN)", data: (ms.supplier_allocation_summary || []).map((s) => s.total_spend_ngn), backgroundColor: Charts.PALETTE.navy }],
            },
            options: { scales: { y: { beginAtZero: true } } },
          });
        } catch (err) {
          out.innerHTML = `<div class="callout callout-danger">${Fmt.esc(err.message)}</div>`;
        }
      }

      document.getElementById("msRunBtn").addEventListener("click", runMs);
      await runMs();
    }

    async function renderHistoryTab(host) {
      host.innerHTML = `<div class="loading-state">Loading saved optimization run history...</div>`;
      const hResp = await API.getOptimizeHistory(25);
      const runs = hResp.results.runs || [];

      host.innerHTML = `
        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">Compare Two Saved Optimization Runs Side-by-Side</h3>
              <div class="card-subtitle">Select any two historical runs to diff total cost, capital remaining, fill rate, and SKU order quantities</div>
            </div>
            <span class="pill pill-neutral">${runs.length} Saved Run(s)</span>
          </div>
          ${
            runs.length >= 2
              ? `
            <div class="form-row">
              <label class="field" style="flex:1;min-width:220px;">
                <span>Run A (Reference)</span>
                <select id="cmpRunA">${runs.map((r, i) => `<option value="${Fmt.esc(r.run_id)}" ${i === 1 ? "selected" : ""}>${Fmt.esc(r.label)} (${Fmt.ngn(r.total_cost_ngn, 0)})</option>`).join("")}</select>
              </label>
              <label class="field" style="flex:1;min-width:220px;">
                <span>Run B (Comparison)</span>
                <select id="cmpRunB">${runs.map((r, i) => `<option value="${Fmt.esc(r.run_id)}" ${i === 0 ? "selected" : ""}>${Fmt.esc(r.label)} (${Fmt.ngn(r.total_cost_ngn, 0)})</option>`).join("")}</select>
              </label>
              <button type="button" class="btn btn-primary" id="cmpRunsBtn">Compare Side-by-Side</button>
            </div>`
              : `<div class="callout callout-info">Run at least 2 optimizations in the Single-Supplier tab (for instance, with different labels or budget override scales) to compare them side-by-side.</div>`
          }
        </div>
        <div id="optCompareOut"></div>
        <div class="card">
          <div class="card-header"><h3 class="card-title">Saved Optimization History</h3></div>
          <div class="table-wrap">
            <table class="compact-table">
              <thead><tr><th>Label</th><th>Timestamp (UTC)</th><th>Status</th><th class="num">Total Cost</th><th class="num">Remaining Budget</th><th class="num">Fill Rate</th><th>Binding Constraints</th></tr></thead>
              <tbody>
                ${runs
                  .map(
                    (r) => `<tr>
                      <td><strong>${Fmt.esc(r.label)}</strong>${r.notes ? `<div style="font-size:11px;color:var(--text-muted);">${Fmt.esc(r.notes)}</div>` : ""}</td>
                      <td class="mono" style="font-size:11.5px;">${Fmt.esc(r.created_at.replace("T", " ").slice(0, 19))}</td>
                      <td>${r.is_optimal ? '<span class="pill pill-success">OPTIMAL</span>' : `<span class="pill pill-warning">${Fmt.esc(r.solver_status)}</span>`}</td>
                      <td class="num">${Fmt.ngn(r.total_cost_ngn, 0)}</td>
                      <td class="num">${Fmt.ngn(r.remaining_budget_ngn, 0)}</td>
                      <td class="num">${Fmt.pct(r.fill_rate_pct, 2)}</td>
                      <td>${(r.binding_constraints || []).length ? r.binding_constraints.map((b) => `<span class="bind-badge">${Fmt.esc(b)}</span>`).join("") : '<span class="bind-badge bind-badge-none">None</span>'}</td>
                    </tr>`
                  )
                  .join("")}
              </tbody>
            </table>
          </div>
        </div>
      `;

      const cmpBtn = document.getElementById("cmpRunsBtn");
      if (cmpBtn) {
        async function doCompare() {
          const aId = document.getElementById("cmpRunA").value;
          const bId = document.getElementById("cmpRunB").value;
          const cmpOut = document.getElementById("optCompareOut");
          cmpOut.innerHTML = `<div class="loading-state">Comparing runs...</div>`;
          try {
            const resp = await API.compareOptimizeRuns(aId, bId);
            const c = resp.results;
            const ra = c.run_a, rb = c.run_b, d = c.deltas_b_minus_a;
            cmpOut.innerHTML = `
              <div class="card">
                <div class="card-header"><h3 class="card-title">Side-by-Side Run Comparison: ${Fmt.esc(ra.label)} vs ${Fmt.esc(rb.label)}</h3></div>
                <div class="table-wrap" style="margin-bottom:14px;">
                  <table class="compact-table">
                    <thead><tr><th>Metric</th><th class="num">Run A (${Fmt.esc(ra.label)})</th><th class="num">Run B (${Fmt.esc(rb.label)})</th><th class="num">&Delta; (B &minus; A)</th></tr></thead>
                    <tbody>
                      <tr><td><strong>Total Inventory Cost</strong></td><td class="num">${Fmt.ngn(ra.total_cost, 2)}</td><td class="num">${Fmt.ngn(rb.total_cost, 2)}</td><td class="num"><strong>${Fmt.signedNgn(d.total_cost_ngn)}</strong></td></tr>
                      <tr><td>Purchase Expenditure</td><td class="num">${Fmt.ngn(ra.purchase_spend, 0)}</td><td class="num">${Fmt.ngn(rb.purchase_spend, 0)}</td><td class="num">${Fmt.signedNgn(d.purchase_spend_ngn)}</td></tr>
                      <tr><td>Remaining Budget</td><td class="num">${Fmt.ngn(ra.remaining_budget, 0)}</td><td class="num">${Fmt.ngn(rb.remaining_budget, 0)}</td><td class="num">${Fmt.signedNgn(d.remaining_budget_ngn)}</td></tr>
                      <tr><td>Shortage Penalty</td><td class="num">${Fmt.ngn(ra.shortage_cost, 0)}</td><td class="num">${Fmt.ngn(rb.shortage_cost, 0)}</td><td class="num">${Fmt.signedNgn(d.shortage_cost_ngn)}</td></tr>
                      <tr><td>Fill Rate</td><td class="num">${Fmt.pct(ra.fill_rate_pct, 2)}</td><td class="num">${Fmt.pct(rb.fill_rate_pct, 2)}</td><td class="num">${d.fill_rate_pp != null ? (d.fill_rate_pp >= 0 ? "+" : "") + Fmt.num(d.fill_rate_pp, 2) + " pp" : "N/A"}</td></tr>
                      <tr><td>Binding Constraints</td><td class="num">${(ra.binding_constraints || []).join(", ") || "None"}</td><td class="num">${(rb.binding_constraints || []).join(", ") || "None"}</td><td class="num">&mdash;</td></tr>
                    </tbody>
                  </table>
                </div>
                <div class="table-wrap">
                  <table class="compact-table">
                    <thead><tr><th>Product</th><th class="num">Run A Qty</th><th class="num">Run B Qty</th><th class="num">&Delta; Qty</th><th class="num">Run A Spend</th><th class="num">Run B Spend</th><th class="num">&Delta; Spend</th></tr></thead>
                    <tbody>
                      ${(c.sku_comparison || [])
                        .map(
                          (s) => `<tr>
                            <td><strong>${Fmt.esc(s.product_name)}</strong></td>
                            <td class="num">${Fmt.int(s.qty_a)}</td>
                            <td class="num">${Fmt.int(s.qty_b)}</td>
                            <td class="num"><strong>${s.qty_delta >= 0 ? "+" : ""}${Fmt.int(s.qty_delta)}</strong></td>
                            <td class="num">${Fmt.ngn(s.spend_a_ngn, 0)}</td>
                            <td class="num">${Fmt.ngn(s.spend_b_ngn, 0)}</td>
                            <td class="num">${Fmt.signedNgn(s.spend_delta_ngn)}</td>
                          </tr>`
                        )
                        .join("")}
                    </tbody>
                  </table>
                </div>
              </div>
            `;
          } catch (err) {
            cmpOut.innerHTML = `<div class="callout callout-danger">${Fmt.esc(err.message)}</div>`;
          }
        }
        cmpBtn.addEventListener("click", doCompare);
        await doCompare();
      }
    }

    async function renderActiveTab() {
      Charts.destroyAll();
      const host = document.getElementById("optTabHost");
      if (activeTab === "single") await renderSingleTab(host);
      else if (activeTab === "multi") await renderMultiSupplierTab(host);
      else await renderHistoryTab(host);
    }

    bindTabs();
    await renderActiveTab();
  }

  return { renderLanding, renderDashboard, renderProducts, renderBudget, renderCalculator, renderOptimizer };
})();
