/**
 * Decision Intelligence, Financial & Governance UI Modules:
 * - Module 08: Capital Allocation (Frontier, Marginal Naira Return, Instant Cash Allocator, Budget Config)
 * - Module 12: Baseline Comparison (Standalone (s, Q) Rule Inspector & Side-by-Side Schedule Diff)
 * - Module 14: Cost & Financial Analysis (Profit Bridge, ABC Pareto, DIO, Cash Schedule)
 * - Module 18: Data Management (Templates, Imports, Full JSON Backup/Restore, Provenance)
 * - Module 19: User & Access Management (RBAC Users, Permission Matrix, Local Auth)
 * - Module 20: System Administration (Runtime Config, DB Telemetry, Audit Logs)
 */
const PagesDecision = (() => {
  /* =========================================================================
   * MODULE 08 — MILP-DRIVEN CAPITAL ALLOCATION & BUDGET SIMULATOR
   * ========================================================================= */
  async function renderCapitalAllocation(container, app) {
    const ws = app.state.workspace;
    const defaultCash = Math.round((ws.budgets[0] || 800000) * 0.7);
    container.innerHTML = `
      <div class="callout callout-info">
        <strong>MILP-Determined Capital Allocation:</strong> Product-level capital shares, demand coverage, and shortage exposure are solved jointly by the Mixed-Integer Linear Program under budget, storage, MOQ, and supplier limits&mdash;never by arbitrary product rankings.
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Module 08: Capital Allocation, Budget Reduction/Increase Simulator &amp; Instant Cash Allocator</h3>
            <div class="card-subtitle">Distribute limited Naira capital optimally across products, simulate &minus;30% to +30% capital shifts, and visualize budget ceilings</div>
          </div>
          <button class="btn btn-outline btn-sm" id="capOpenBudgetCfgBtn">Configure Multi-Period Budgets B[t] &amp; Storage W[t]</button>
        </div>
        <div class="form-row">
          <label class="field" style="width:240px;">
            <span>Instant Single-Period Cash Today (NGN)</span>
            <input type="number" id="capInstantCash" min="0" step="10000" value="${defaultCash}" />
          </label>
          <button class="btn btn-primary" id="capRunBtn">Run MILP Capital Allocation &amp; Simulator</button>
        </div>
      </div>

      <div id="capOutputArea"><div class="loading-state">Solving MILP capital allocation and &minus;30% to +30% budget simulator...</div></div>
      <div id="capBudgetEditorHost" style="display:none;"></div>
    `;

    async function runCap() {
      const cash = Number(document.getElementById("capInstantCash").value);
      const out = document.getElementById("capOutputArea");
      out.innerHTML = `<div class="loading-state">Solving MILP multi-period allocation, &minus;30% to +30% budget tiers, and instant cash plan...</div>`;
      try {
        const resp = await API.runCapitalAllocation({
          instant_cash_ngn: cash,
          service_level: ws.service_level || 0.95,
        });
        const r = resp.results;
        const ms = r.milp_allocation_summary || {};
        const mAlloc = r.milp_product_allocation || [];
        const fr = r.efficiency_frontier || [];
        const inst = r.instant_cash_allocation;
        const binds = (ms.binding_constraints || {}).active_constraint_types || [];

        out.innerHTML = `
          ${
            ms.available
              ? `
          <div class="kpi-grid">
            <div class="kpi-card"><div class="kpi-label">Available Horizon Budget</div><div class="kpi-value">${Fmt.ngn(ms.total_available_budget_ngn, 0)}</div><div class="kpi-foot">${ws.budgets.length} planning periods</div></div>
            <div class="kpi-card accent-blue"><div class="kpi-label">MILP Allocated Capital</div><div class="kpi-value">${Fmt.ngn(ms.total_allocated_capital_ngn, 0)}</div><div class="kpi-foot">Utilization: ${Fmt.pct(ms.budget_utilization_pct, 2)}</div></div>
            <div class="kpi-card accent-green"><div class="kpi-label">Remaining Unspent Capital</div><div class="kpi-value">${Fmt.ngn(ms.remaining_capital_ngn, 0)}</div><div class="kpi-foot">${binds.length ? `Binding: ${binds.join(", ")}` : "Slack across periods"}</div></div>
            <div class="kpi-card"><div class="kpi-label">Expected Demand Coverage</div><div class="kpi-value">${Fmt.pct(ms.overall_demand_coverage_pct, 2)}</div><div class="kpi-foot">Shortage Exposure: ${Fmt.ngn(ms.total_shortage_exposure_ngn, 0)} (${Fmt.int(ms.total_shortage_units)} u)</div></div>
          </div>

          <div class="card">
            <div class="card-header">
              <div>
                <h3 class="card-title">MILP-Optimal Multi-Period Product Capital Allocation</h3>
                <div class="card-subtitle">${Fmt.esc(ms.methodology_note || "")}</div>
              </div>
              <span class="pill ${ms.is_optimal ? "pill-success" : "pill-warning"}">${ms.is_optimal ? "PROVEN OPTIMAL MILP" : Fmt.esc(ms.solver_status)}</span>
            </div>
            <div class="table-wrap">
              <table class="compact-table">
                <thead>
                  <tr>
                    <th>Priority</th>
                    <th>Product</th>
                    <th class="num">Rec. Qty</th>
                    <th class="num">Allocated NGN</th>
                    <th class="num">% of Spend</th>
                    <th class="num">% of Budget</th>
                    <th class="num">Demand Coverage</th>
                    <th class="num">Shortage Exposure</th>
                  </tr>
                </thead>
                <tbody>
                  ${mAlloc
                    .map(
                      (a) => `<tr>
                        <td class="mono"><strong>#${a.milp_priority_rank}</strong></td>
                        <td><strong>${Fmt.esc(a.product_name)}</strong> <span class="mono" style="color:var(--text-muted);">${Fmt.esc(a.product_id)}</span></td>
                        <td class="num"><strong>${Fmt.int(a.recommended_qty)}</strong></td>
                        <td class="num"><strong>${Fmt.ngn(a.allocated_capital_ngn, 0)}</strong></td>
                        <td class="num">${Fmt.pct(a.allocation_share_of_spend_pct, 2)}</td>
                        <td class="num">${Fmt.pct(a.allocation_share_of_budget_pct, 2)}</td>
                        <td class="num">${Fmt.pct(a.expected_demand_coverage_pct, 2)}</td>
                        <td class="num" style="${a.expected_shortage_units > 0 ? "color:var(--crimson-700);font-weight:600;" : ""}">${Fmt.int(a.expected_shortage_units)} u (${Fmt.ngn(a.expected_shortage_exposure_ngn, 0)})</td>
                      </tr>`
                    )
                    .join("")}
                </tbody>
              </table>
            </div>
          </div>`
              : ""
          }

          <div class="grid-2">
            <div class="card">
              <div class="card-header">
                <div>
                  <h3 class="card-title">Budget Constraint Visualization (Ceiling vs Spend vs Remaining)</h3>
                  <div class="card-subtitle">Period-by-period purchasing capital limit B[t] compared against MILP spend</div>
                </div>
              </div>
              <div class="chart-box"><canvas id="capBudgetCeilingChart"></canvas></div>
            </div>
            <div class="card">
              <div class="card-header">
                <div>
                  <h3 class="card-title">Stacked SKU Capital Allocation (&minus;30% to +30% Budget)</h3>
                  <div class="card-subtitle">Shows how the MILP reallocates Naira across products under capital cuts &amp; expansions</div>
                </div>
              </div>
              <div class="chart-box"><canvas id="capStackedSkuChart"></canvas></div>
            </div>
          </div>

          <div class="card">
            <div class="card-header">
              <div>
                <h3 class="card-title">Capital Reduction &amp; Increase Frontier (Fill Rate &amp; Shortage Exposure)</h3>
                <div class="card-subtitle">Unified simulation across &minus;30%, &minus;20%, &minus;10%, Baseline, +10%, +20%, and +30% purchasing budgets</div>
              </div>
            </div>
            <div class="chart-box chart-box-sm" style="margin-bottom:14px;"><canvas id="capFrontierChart"></canvas></div>
            <div class="table-wrap">
              <table class="compact-table">
                <thead>
                  <tr>
                    <th>Scenario Tier</th>
                    <th class="num">Total Budget</th>
                    <th class="num">Allocated Spend</th>
                    <th class="num">Remaining Cap</th>
                    <th class="num">MILP Cost</th>
                    <th class="num">&Delta; Cost vs Base</th>
                    <th class="num">Fill Rate</th>
                    <th class="num">Units / ₦10k</th>
                    <th class="num">Saved / +₦1k</th>
                    <th>Binding</th>
                  </tr>
                </thead>
                <tbody>
                  ${fr
                    .map(
                      (f) => `<tr style="${f.direction === "baseline" ? "background:var(--blue-50);font-weight:600;" : ""}">
                        <td class="mono"><strong>${Fmt.esc(f.label)}</strong></td>
                        <td class="num">${Fmt.ngn(f.total_budget_ngn, 0)}</td>
                        <td class="num">${Fmt.ngn(f.purchase_expenditure, 0)}</td>
                        <td class="num">${Fmt.ngn(f.remaining_budget_ngn, 0)}</td>
                        <td class="num">${Fmt.ngn(f.total_inventory_cost, 0)}</td>
                        <td class="num">${f.cost_delta_vs_baseline_ngn != null ? Fmt.signedNgn(f.cost_delta_vs_baseline_ngn) : "—"}</td>
                        <td class="num">${Fmt.pct(f.fill_rate_pct, 2)}</td>
                        <td class="num">${f.demand_fulfilled_per_10k_ngn != null ? Fmt.num(f.demand_fulfilled_per_10k_ngn, 2) : "—"}</td>
                        <td class="num">${f.marginal_cost_saved_per_1000_ngn != null ? Fmt.ngn(f.marginal_cost_saved_per_1000_ngn, 0) : "—"}</td>
                        <td>${(f.binding_constraints || []).length ? f.binding_constraints.map((b) => `<span class="bind-badge">${Fmt.esc(b)}</span>`).join("") : '<span class="bind-badge bind-badge-none">None</span>'}</td>
                      </tr>`
                    )
                    .join("")}
                </tbody>
              </table>
            </div>
          </div>

          ${
            inst
              ? `
          <div class="card">
            <div class="card-header">
              <div>
                <h3 class="card-title">Instant Single-Period Cash Allocation Plan for ${Fmt.ngn(inst.available_cash_ngn, 0)}</h3>
                <div class="card-subtitle">Allocated ${Fmt.ngn(inst.total_allocated_ngn, 0)} &bull; Remaining Cash ${Fmt.ngn(inst.unspent_cash_ngn, 0)} &bull; Period-1 Coverage ${Fmt.pct(inst.fill_rate_pct, 2)}</div>
              </div>
              <span class="pill ${inst.is_optimal ? "pill-success" : "pill-warning"}">${inst.is_optimal ? "PROVEN OPTIMAL" : Fmt.esc(inst.solver_status)}</span>
            </div>
            <div class="table-wrap">
              <table class="compact-table">
                <thead><tr><th>Product</th><th class="num">P1 Demand</th><th class="num">Rec. Qty</th><th class="num">Cash Allocated</th><th class="num">Share of Cash</th><th class="num">Coverage %</th><th class="num">Shortage Exposure</th></tr></thead>
                <tbody>
                  ${inst.allocations
                    .map(
                      (a) => `<tr>
                        <td><strong>${Fmt.esc(a.product_name)}</strong> <span class="mono" style="color:var(--text-muted);">${Fmt.esc(a.product_id)}</span></td>
                        <td class="num">${Fmt.int(a.period_1_demand)}</td>
                        <td class="num"><strong>${Fmt.int(a.recommended_qty)}</strong></td>
                        <td class="num">${Fmt.ngn(a.allocated_cash_ngn, 0)}</td>
                        <td class="num">${Fmt.pct(a.cash_share_pct, 1)}</td>
                        <td class="num">${Fmt.pct(a.expected_coverage_pct, 1)}</td>
                        <td class="num" style="${a.projected_unmet > 0 ? "color:var(--crimson-700);font-weight:600;" : ""}">${Fmt.int(a.projected_unmet)} u (${Fmt.ngn(a.shortage_exposure_ngn, 0)})</td>
                      </tr>`
                    )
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
                <h3 class="card-title">Analytical Economic Context: Marginal Shortage Saving per Naira ((p &minus; c) / c)</h3>
                <div class="card-subtitle">Explains the underlying economic drivers behind the MILP's prioritization under capital scarcity</div>
              </div>
            </div>
            <div class="table-wrap">
              <table class="compact-table">
                <thead><tr><th>Analytical Rank</th><th>Product</th><th class="num">Cost c</th><th class="num">Penalty p</th><th class="num">(p-c)/c</th><th class="num">Gross Margin</th><th class="num">Full-Cover Cash</th></tr></thead>
                <tbody>
                  ${r.sku_capital_priority
                    .map(
                      (s) => `<tr>
                        <td class="mono"><strong>#${s.capital_priority_rank}</strong></td>
                        <td><strong>${Fmt.esc(s.product_name)}</strong></td>
                        <td class="num">${Fmt.ngn(s.unit_cost_ngn, 0)}</td>
                        <td class="num">${Fmt.ngn(s.shortage_penalty_ngn, 0)}</td>
                        <td class="num"><strong>${Fmt.num(s.marginal_saving_per_ngn, 3)}</strong></td>
                        <td class="num">${Fmt.pct(s.gross_margin_pct, 1)}</td>
                        <td class="num">${Fmt.ngn(s.net_capital_to_cover_demand_ngn, 0)}</td>
                      </tr>`
                    )
                    .join("")}
                </tbody>
              </table>
            </div>
          </div>
        `;

        // Chart 1: Budget Constraint Ceiling vs Spend vs Remaining
        const pBud = ms.per_period_budget_allocation || [];
        if (pBud.length) {
          Charts.render("capBudgetCeilingChart", {
            type: "bar",
            data: {
              labels: pBud.map((x) => `Period ${x.period}`),
              datasets: [
                { type: "line", label: "Budget Ceiling B[t]", data: pBud.map((x) => x.budget_ngn), borderColor: Charts.PALETTE.crimson, borderWidth: 2.5, borderDash: [6, 4], fill: false },
                { type: "bar", label: "MILP Spend", data: pBud.map((x) => x.spend_ngn), backgroundColor: Charts.PALETTE.navy, stack: "s1" },
                { type: "bar", label: "Remaining Capital", data: pBud.map((x) => x.remaining_ngn), backgroundColor: Charts.PALETTE.sky, stack: "s1" },
              ],
            },
            options: { scales: { x: { stacked: true }, y: { stacked: true, beginAtZero: true } } },
          });
        }

        // Chart 2: Stacked SKU Capital Allocation Across -30% to +30% Tiers
        const prodList = ws.products || [];
        Charts.render("capStackedSkuChart", {
          type: "bar",
          data: {
            labels: fr.map((f) => f.label),
            datasets: prodList.map((p, idx) => ({
              label: p.product_name,
              data: fr.map((f) => (f.per_sku_allocated_ngn || {})[p.product_id] || 0),
              backgroundColor: Charts.SERIES_COLORS[idx % Charts.SERIES_COLORS.length],
              stack: "skuStack",
            })),
          },
          options: { scales: { x: { stacked: true }, y: { stacked: true, beginAtZero: true, title: { display: true, text: "Allocated Spend (NGN)" } } } },
        });

        // Chart 3: Efficiency Frontier
        Charts.render("capFrontierChart", {
          type: "line",
          data: {
            labels: fr.map((f) => `${f.label} (${Fmt.ngn(f.total_budget_ngn, 0)})`),
            datasets: [
              { label: "Fill Rate (%)", data: fr.map((f) => f.fill_rate_pct), borderColor: Charts.PALETTE.teal, yAxisID: "y1", borderWidth: 2.5, tension: 0.2 },
              { label: "Shortage Penalty (NGN)", data: fr.map((f) => f.shortage_cost), borderColor: Charts.PALETTE.crimson, yAxisID: "y", borderDash: [5, 4], tension: 0.2 },
            ],
          },
          options: {
            scales: {
              y: { type: "linear", position: "left", beginAtZero: true, title: { display: true, text: "Shortage Penalty (NGN)" } },
              y1: { type: "linear", position: "right", min: 0, max: 105, grid: { drawOnChartArea: false }, title: { display: true, text: "Fill Rate (%)" } },
            },
          },
        });
      } catch (err) {
        out.innerHTML = `<div class="callout callout-danger">${Fmt.esc(err.message)}</div>`;
      }
    }

    document.getElementById("capRunBtn").addEventListener("click", runCap);
    document.getElementById("capOpenBudgetCfgBtn").addEventListener("click", async () => {
      const host = document.getElementById("capBudgetEditorHost");
      if (host.style.display === "none") {
        host.style.display = "block";
        await PagesPart1.renderBudget(host, app);
        host.scrollIntoView({ behavior: "smooth" });
      } else {
        host.style.display = "none";
      }
    });

    await runCap();
  }

  /* =========================================================================
   * MODULE 12 — BASELINE COMPARISON (MILP vs FIXED-QTY (s,Q) vs ROP (s,S))
   * ========================================================================= */
  async function renderBaselineComparison(container, app) {
    container.innerHTML = `<div class="loading-state">Evaluating MILP, Fixed-Quantity (s, Q), and Reorder-Point (s, S) policies on identical demand paths &amp; constraints...</div>`;
    const resp = await API.compareAllBaselines();
    const d = resp.results;
    const opt = d.optimization;
    const sq = d.fixed_quantity_baseline;
    const ss = d.rop_order_up_to_baseline;
    const cmp = d.comparison;
    const inv = cmp.inventory_level_comparison;
    const honest = cmp.honest_assessment;
    const periods = opt.decisions?.periods || [];

    const fmtM = (v, kind) =>
      v == null ? "N/A" : kind === "ngn" ? Fmt.ngn(v, 0) : kind === "pct" ? Fmt.pct(v, 2) : kind === "int" ? Fmt.int(v) : Fmt.num(v, 2);
    const fmtPctDiff = (row) =>
      row?.percentage_diff != null ? `${row.percentage_diff >= 0 ? "+" : ""}${row.percentage_diff.toFixed(2)}%` : "N/A";

    const metricSpecs = [
      ["Total Inventory Cost (NGN)", "total_inventory_cost", "ngn"],
      ["Inventory Operating Cost (NGN)", "inventory_operating_cost", "ngn"],
      ["Purchase Expenditure (NGN)", "purchase_expenditure", "ngn"],
      ["Ordering Cost (NGN)", "ordering_cost", "ngn"],
      ["Holding Cost (NGN)", "holding_cost", "ngn"],
      ["Unmet-Demand Penalty (NGN)", "unmet_demand_cost", "ngn"],
      ["Fill Rate (%)", "fill_rate_pct", "pct"],
      ["Stockout Units", "stockout_units", "int"],
      ["Inventory Turnover", "inventory_turnover", "num"],
      ["Budget Utilization (%)", "budget_utilization_pct", "pct"],
    ];

    container.innerHTML = `
      <div class="callout callout-info">
        <strong>Scientific Honesty &amp; Identical Constraints:</strong> All three policies&mdash;<strong>MILP</strong>, <strong>Fixed-Quantity (s, Q)</strong>, and <strong>Reorder-Point (s, S) Order-Up-To</strong>&mdash;are simulated on the <em>exact same</em> demand paths, initial stock, budgets, storage limits, supplier bounds, and 8-point verifier. Every metric or SKU where a baseline outperforms MILP is reported openly below.
      </div>

      <div class="kpi-grid">
        <div class="kpi-card accent-green"><div class="kpi-label">MILP Optimal Cost (Z*)</div><div class="kpi-value">${Fmt.ngn(opt.metrics.costs.total_inventory_cost, 0)}</div><div class="kpi-foot">${Fmt.solverBadge(opt.solver)} &bull; Fill ${Fmt.pct(opt.metrics.service_and_demand.fill_rate_pct, 1)}</div></div>
        <div class="kpi-card"><div class="kpi-label">Fixed-Qty (s, Q) Cost</div><div class="kpi-value">${Fmt.ngn(sq.metrics.costs.total_inventory_cost, 0)}</div><div class="kpi-foot">MILP &Delta;: ${fmtPctDiff(cmp.vs_fixed_quantity_sq.total_inventory_cost)} &bull; Fill ${Fmt.pct(sq.metrics.service_and_demand.fill_rate_pct, 1)}</div></div>
        <div class="kpi-card"><div class="kpi-label">Reorder-Point (s, S) Cost</div><div class="kpi-value">${Fmt.ngn(ss.metrics.costs.total_inventory_cost, 0)}</div><div class="kpi-foot">MILP &Delta;: ${fmtPctDiff(cmp.vs_rop_order_up_to_ss.total_inventory_cost)} &bull; Fill ${Fmt.pct(ss.metrics.service_and_demand.fill_rate_pct, 1)}</div></div>
        <div class="kpi-card accent-blue"><div class="kpi-label">Avg Ending Inventory (Units)</div><div class="kpi-value">${Fmt.num(inv.average_ending_units.optimized, 1)} u</div><div class="kpi-foot">(s, Q): ${Fmt.num(inv.average_ending_units.fixed_quantity_sq, 1)} u &bull; (s, S): ${Fmt.num(inv.average_ending_units.rop_order_up_to_ss, 1)} u</div></div>
      </div>

      <div class="grid-2">
        <div class="card">
          <div class="card-header"><h3 class="card-title">Where Optimized MILP Performs Better</h3><span class="pill pill-success">${honest.where_optimized_performs_better.length} Advantage(s)</span></div>
          <ul class="step-list">
            ${honest.where_optimized_performs_better.slice(0, 10).map((w) => `<li><strong>${Fmt.esc(w.metric)}</strong> vs ${Fmt.esc(w.baseline_policy)}: ${Fmt.esc(w.note)}</li>`).join("")}
          </ul>
        </div>
        <div class="card">
          <div class="card-header"><h3 class="card-title">Where Baseline Performs Better or Ties (Full Disclosure)</h3><span class="pill pill-warning">${honest.where_baseline_performs_better.length} Trade-off(s)</span></div>
          ${
            honest.where_baseline_performs_better.length
              ? `<ul class="step-list">${honest.where_baseline_performs_better.map((w) => `<li><strong>${Fmt.esc(w.metric)}</strong> (${Fmt.esc(w.baseline_policy)}): ${Fmt.esc(w.note)}</li>`).join("")}</ul>`
              : `<p style="font-size:12.5px;color:var(--text-secondary);">MILP matched or outperformed both baselines on every single aggregate cost and service metric for this problem instance.</p>`
          }
          <div style="font-size:11.5px;color:var(--text-muted);margin-top:8px;">${Fmt.esc(honest.disclosure)}</div>
        </div>
      </div>

      <div class="grid-2">
        <div class="card">
          <div class="card-header"><h3 class="card-title">3-Policy Cost Component Comparison (NGN)</h3></div>
          <div class="chart-box"><canvas id="baseCostCompChart"></canvas></div>
        </div>
        <div class="card">
          <div class="card-header"><h3 class="card-title">Inventory-Level Trajectory Comparison (Total Stock Units)</h3></div>
          <div class="chart-box"><canvas id="baseInvCompChart"></canvas></div>
        </div>
      </div>

      <div class="card">
        <div class="card-header"><h3 class="card-title">Side-by-Side 3-Policy Performance Table (Absolute &amp; % Differences)</h3></div>
        <div class="table-wrap">
          <table class="compact-table">
            <thead>
              <tr>
                <th>Performance Metric</th>
                <th class="num">MILP Optimized</th>
                <th class="num">Fixed-Qty (s, Q)</th>
                <th class="num">MILP vs (s, Q)</th>
                <th class="num">ROP (s, S)</th>
                <th class="num">MILP vs (s, S)</th>
              </tr>
            </thead>
            <tbody>
              ${metricSpecs
                .map(([lbl, key, kind]) => {
                  const rq = cmp.vs_fixed_quantity_sq[key];
                  const rs = cmp.vs_rop_order_up_to_ss[key];
                  return `<tr>
                    <td><strong>${lbl}</strong></td>
                    <td class="num"><strong>${fmtM(rq.optimized, kind)}</strong></td>
                    <td class="num">${fmtM(rq.baseline, kind)}</td>
                    <td class="num">${fmtPctDiff(rq)}</td>
                    <td class="num">${fmtM(rs.baseline, kind)}</td>
                    <td class="num">${fmtPctDiff(rs)}</td>
                  </tr>`;
                })
                .join("")}
            </tbody>
          </table>
        </div>
      </div>

      <div class="card">
        <div class="card-header"><h3 class="card-title">SKU-Level Comparison Across All 3 Policies (Cost, Fill Rate &amp; Final Ending Stock)</h3></div>
        <div class="table-wrap">
          <table class="compact-table">
            <thead>
              <tr>
                <th>Product</th>
                <th class="num">MILP Cost</th>
                <th class="num">(s, Q) Cost</th>
                <th class="num">(s, S) Cost</th>
                <th class="num">MILP Fill</th>
                <th class="num">(s, Q) Fill</th>
                <th class="num">(s, S) Fill</th>
                <th class="num">End Stock (MILP / s,Q / s,S)</th>
              </tr>
            </thead>
            <tbody>
              ${cmp.sku_level_comparison
                .map(
                  (r) => `<tr>
                    <td><strong>${Fmt.esc(r.product_name)}</strong></td>
                    <td class="num"><strong>${Fmt.ngn(r.opt_cost, 0)}</strong></td>
                    <td class="num">${Fmt.ngn(r.sq_cost, 0)}</td>
                    <td class="num">${Fmt.ngn(r.ss_cost, 0)}</td>
                    <td class="num">${Fmt.pct(r.opt_fill_rate, 1)}</td>
                    <td class="num">${Fmt.pct(r.sq_fill_rate, 1)}</td>
                    <td class="num">${Fmt.pct(r.ss_fill_rate, 1)}</td>
                    <td class="num mono">${Fmt.int(r.opt_end_inv)} / ${Fmt.int(r.sq_end_inv)} / ${Fmt.int(r.ss_end_inv)}</td>
                  </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>
      </div>

      <div class="card">
        <div class="card-header"><h3 class="card-title">Transparent Baseline Policy Parameters ((s, Q) &amp; (s, S))</h3></div>
        <div class="table-wrap">
          <table class="compact-table">
            <thead><tr><th>Product</th><th class="num">Classical EOQ</th><th class="num">Fixed Q</th><th class="num">Safety Stock</th><th class="num">ROP</th><th class="num">(s, Q) Trigger s</th><th class="num">(s, S) Order-Up-To S</th></tr></thead>
            <tbody>
              ${ss.policy_parameters
                .map(
                  (p) => `<tr>
                    <td><strong>${Fmt.esc(p.product_name)}</strong></td>
                    <td class="num">${Fmt.num(p.eoq_exact, 1)}</td>
                    <td class="num">${Fmt.int(p.fixed_order_quantity_Q)}</td>
                    <td class="num">${Fmt.num(p.safety_stock_exact, 1)}</td>
                    <td class="num">${Fmt.int(p.reorder_point_rop)}</td>
                    <td class="num">${Fmt.int(p.reorder_trigger_s)}</td>
                    <td class="num"><strong>${Fmt.int(p.order_up_to_S)}</strong></td>
                  </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>
      </div>
    `;

    Charts.render("baseCostCompChart", {
      type: "bar",
      data: {
        labels: ["MILP Optimized", "Fixed-Qty (s, Q)", "Reorder-Point (s, S)"],
        datasets: [
          { label: "Purchase Spend", data: [opt.metrics.costs.purchase_expenditure, sq.metrics.costs.purchase_expenditure, ss.metrics.costs.purchase_expenditure], backgroundColor: Charts.PALETTE.navy, stack: "c" },
          { label: "Ordering Cost", data: [opt.metrics.costs.ordering_cost, sq.metrics.costs.ordering_cost, ss.metrics.costs.ordering_cost], backgroundColor: Charts.PALETTE.blue, stack: "c" },
          { label: "Holding Cost", data: [opt.metrics.costs.holding_cost, sq.metrics.costs.holding_cost, ss.metrics.costs.holding_cost], backgroundColor: Charts.PALETTE.teal, stack: "c" },
          { label: "Shortage Penalty", data: [opt.metrics.costs.unmet_demand_cost, sq.metrics.costs.unmet_demand_cost, ss.metrics.costs.unmet_demand_cost], backgroundColor: Charts.PALETTE.crimson, stack: "c" },
        ],
      },
      options: { scales: { x: { stacked: true }, y: { stacked: true, beginAtZero: true } } },
    });

    Charts.render("baseInvCompChart", {
      type: "line",
      data: {
        labels: inv.period_labels,
        datasets: [
          { label: "MILP Ending Stock (u)", data: inv.optimized_units, borderColor: Charts.PALETTE.navy, borderWidth: 2.5, tension: 0.2 },
          { label: "Fixed-Qty (s, Q) Stock (u)", data: inv.fixed_q_units, borderColor: Charts.PALETTE.blue, borderDash: [5, 4], tension: 0.2 },
          { label: "ROP (s, S) Stock (u)", data: inv.rop_s_units, borderColor: Charts.PALETTE.amber, borderDash: [3, 3], tension: 0.2 },
        ],
      },
      options: { scales: { y: { beginAtZero: true, title: { display: true, text: "Total Units Across All SKUs" } } } },
    });
  }

  /* =========================================================================
   * MODULE 14 — COST & FINANCIAL ANALYSIS (OBJECTIVE vs ACCOUNTING vs CASH FLOW)
   * ========================================================================= */
  async function renderFinancialAnalysis(container, app) {
    container.innerHTML = `<div class="loading-state">Computing MILP Objective vs Accounting P&amp;L vs Cash-Flow reconciliation, category/supplier costs, carrying rates, price variation &amp; scenario costs...</div>`;
    const resp = await API.runFinancialAnalysis();
    const f = resp.results;
    if (!f.available) {
      container.innerHTML = `<div class="callout callout-danger">${Fmt.esc(f.reason)}</div>`;
      return;
    }
    const of = f.optimized_financials;
    const rec = f.objective_vs_accounting_reconciliation || {};
    const milpObj = rec.milp_inventory_objective || {};
    const acct = rec.accounting_pnl_estimate || {};
    const cf = rec.working_capital_cash_flow || {};
    const invCar = f.inventory_valuation_and_carrying || {};
    const mp = f.monthly_expenditure_projection || {};
    const cats = f.cost_by_category || [];
    const sups = f.cost_by_supplier || [];
    const pvar = f.purchase_price_variation || [];
    const scComp = f.scenario_cost_comparison || [];

    container.innerHTML = `
      <div class="callout callout-info" style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px;">
        <div><strong>Objective vs. Accounting Distinction:</strong> NaijaSME strictly separates the MILP's economic inventory objective (<code>Z*</code>, which includes non-cash shortage goodwill penalties) from Accounting P&amp;L profit and Working-Capital cash outflows.</div>
        <div style="display:flex;gap:8px;">
          <a class="btn btn-primary btn-sm" href="/api/results/export?format=pdf&scope=financial" download>Financial PDF</a>
          <a class="btn btn-outline btn-sm" href="/api/results/export?format=csv&scope=financial" download>ABC Pareto CSV</a>
        </div>
      </div>

      <div class="grid-3">
        <div class="card">
          <div class="card-header"><h3 class="card-title">A. MILP Inventory Objective (Z*)</h3><span class="pill pill-blue">Economic Model</span></div>
          <div style="font-size:22px;font-weight:700;color:var(--navy-900);margin-bottom:8px;">${Fmt.ngn(milpObj.total_objective_z_ngn, 2)}</div>
          <ul class="step-list">
            <li>Purchase Spend: <strong>${Fmt.ngn(milpObj.purchase_cost_ngn, 0)}</strong></li>
            <li>Fixed Ordering Fees: <strong>${Fmt.ngn(milpObj.ordering_cost_ngn, 0)}</strong></li>
            <li>Carrying / Holding Cost: <strong>${Fmt.ngn(milpObj.holding_cost_ngn, 2)}</strong></li>
            <li>Economic Shortage Penalty: <strong>${Fmt.ngn(milpObj.economic_shortage_penalty_ngn, 0)}</strong></li>
          </ul>
          <p style="font-size:11.5px;color:var(--text-muted);margin-top:8px;">${Fmt.esc(milpObj.definition || "")}</p>
        </div>

        <div class="card">
          <div class="card-header"><h3 class="card-title">B. Accounting P&amp;L Estimate</h3><span class="pill pill-success">Excludes Goodwill</span></div>
          <div style="font-size:22px;font-weight:700;color:var(--emerald-700);margin-bottom:8px;">${Fmt.ngn(acct.accounting_operating_profit_ngn, 0)}</div>
          <ul class="step-list">
            <li>Estimated Retail Revenue: <strong>${Fmt.ngn(acct.estimated_revenue_ngn, 0)}</strong></li>
            <li>Cost of Goods Sold (COGS): <strong>${Fmt.ngn(acct.cogs_ngn, 0)}</strong></li>
            <li>Gross Profit (${Fmt.pct(acct.gross_margin_pct, 1)}): <strong>${Fmt.ngn(acct.gross_profit_ngn, 0)}</strong></li>
            <li>Direct Expenses (Order+Hold): <strong>${Fmt.ngn(acct.direct_inventory_expenses_ngn, 0)}</strong></li>
          </ul>
          <p style="font-size:11.5px;color:var(--text-muted);margin-top:8px;">${Fmt.esc(acct.definition || "")}</p>
        </div>

        <div class="card">
          <div class="card-header"><h3 class="card-title">C. Cash Flow &amp; Capital Efficiency</h3><span class="pill pill-neutral">Working Capital</span></div>
          <div style="font-size:22px;font-weight:700;color:var(--blue-600);margin-bottom:8px;">${Fmt.ngn(cf.total_cash_outflow_ngn, 0)}</div>
          <ul class="step-list">
            <li>Budget Variance (Remaining): <strong>${Fmt.ngn(cf.budget_variance_remaining_ngn, 0)}</strong> (${Fmt.pct(cf.budget_utilization_pct, 1)} used)</li>
            <li>Gross Profit / ₦100 Spend: <strong>${Fmt.ngn(cf.gross_profit_per_100_ngn_spend, 2)}</strong></li>
            <li>GMROI (Horizon): <strong>${Fmt.pct(cf.gmroi_horizon_pct, 1)}</strong> &bull; DIO: <strong>${of.days_inventory_outstanding != null ? Fmt.num(of.days_inventory_outstanding, 1) + " d" : "N/A"}</strong></li>
            <li>Projected 30-Day Monthly Spend: <strong>${Fmt.ngn(mp.projected_monthly_purchase_spend_ngn, 0)}</strong></li>
          </ul>
          <p style="font-size:11.5px;color:var(--text-muted);margin-top:8px;">${Fmt.esc(cf.definition || "")}</p>
        </div>
      </div>

      <div class="grid-2">
        <div class="card">
          <div class="card-header"><h3 class="card-title">Inventory Cost Breakdown (Objective Components)</h3></div>
          <div class="chart-box chart-box-sm"><canvas id="finBreakdownChart"></canvas></div>
        </div>
        <div class="card">
          <div class="card-header"><h3 class="card-title">Cost Trend &amp; Cumulative Expenditure Across Periods</h3></div>
          <div class="chart-box chart-box-sm"><canvas id="finTrendChart"></canvas></div>
        </div>
      </div>

      <div class="grid-2">
        <div class="card">
          <div class="card-header"><h3 class="card-title">Cost per Product (Stacked Purchase, Order, Hold &amp; Shortage)</h3></div>
          <div class="chart-box chart-box-sm"><canvas id="finProductChart"></canvas></div>
        </div>
        <div class="card">
          <div class="card-header"><h3 class="card-title">Cost per Supplier &amp; Category Rollup</h3></div>
          <div class="chart-box chart-box-sm"><canvas id="finSupplierChart"></canvas></div>
        </div>
      </div>

      <div class="grid-2">
        <div class="card">
          <div class="card-header"><h3 class="card-title">Budget Performance &amp; Period Cash Outflow</h3></div>
          <div class="chart-box chart-box-sm"><canvas id="finCashChart"></canvas></div>
        </div>
        <div class="card">
          <div class="card-header"><h3 class="card-title">Cost Comparison Between Scenarios (NGN)</h3></div>
          <div class="chart-box chart-box-sm"><canvas id="finScenarioChart"></canvas></div>
        </div>
      </div>

      <div class="grid-2">
        <div class="card">
          <div class="card-header"><h3 class="card-title">Cost per Category Table</h3></div>
          <div class="table-wrap">
            <table class="compact-table">
              <thead><tr><th>Category</th><th class="num">SKUs</th><th class="num">Purchase</th><th class="num">Ordering</th><th class="num">Holding</th><th class="num">Total Cost</th></tr></thead>
              <tbody>
                ${cats.map((c) => `<tr><td><strong>${Fmt.esc(c.category)}</strong></td><td class="num">${c.sku_count}</td><td class="num">${Fmt.ngn(c.purchase_cost_ngn, 0)}</td><td class="num">${Fmt.ngn(c.ordering_cost_ngn, 0)}</td><td class="num">${Fmt.ngn(c.holding_cost_ngn, 2)}</td><td class="num"><strong>${Fmt.ngn(c.total_cost_ngn, 0)}</strong></td></tr>`).join("")}
              </tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <div class="card-header"><h3 class="card-title">Cost per Supplier Table</h3></div>
          <div class="table-wrap">
            <table class="compact-table">
              <thead><tr><th>Supplier</th><th class="num">SKUs</th><th class="num">Purchase</th><th class="num">Ordering</th><th class="num">Holding</th><th class="num">Total Cost</th></tr></thead>
              <tbody>
                ${sups.map((s) => `<tr><td><strong>${Fmt.esc(s.supplier_name)}</strong></td><td class="num">${s.sku_count}</td><td class="num">${Fmt.ngn(s.purchase_cost_ngn, 0)}</td><td class="num">${Fmt.ngn(s.ordering_cost_ngn, 0)}</td><td class="num">${Fmt.ngn(s.holding_cost_ngn, 2)}</td><td class="num"><strong>${Fmt.ngn(s.total_cost_ngn, 0)}</strong></td></tr>`).join("")}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Inventory Valuation Bridge &amp; Carrying-Cost Analysis</h3>
            <div class="card-subtitle">Opening ${Fmt.ngn(invCar.opening_valuation_ngn, 0)} &rarr; Avg ${Fmt.ngn(invCar.average_inventory_valuation_ngn, 0)} &rarr; Ending ${Fmt.ngn(invCar.ending_valuation_ngn, 0)} &bull; Carrying Cost per ₦1,000 Inventory: ${invCar.holding_cost_per_1000_ngn_inventory != null ? Fmt.ngn(invCar.holding_cost_per_1000_ngn_inventory, 2) : "N/A"}</div>
          </div>
        </div>
        <div class="table-wrap">
          <table class="compact-table">
            <thead><tr><th>Product</th><th class="num">Unit Cost</th><th class="num">Annual H</th><th class="num">Carrying Rate (H/c)</th><th class="num">Horizon Holding</th><th class="num">Opening Val</th><th class="num">Ending Val</th></tr></thead>
            <tbody>
              ${(invCar.per_sku_carrying || []).map((r) => `<tr><td><strong>${Fmt.esc(r.product_name)}</strong></td><td class="num">${Fmt.ngn(r.unit_cost_ngn, 0)}</td><td class="num">${Fmt.ngn(r.annual_holding_ngn, 0)}</td><td class="num"><strong>${Fmt.pct(r.annual_carrying_rate_pct, 1)}</strong></td><td class="num">${Fmt.ngn(r.horizon_holding_cost_ngn, 2)}</td><td class="num">${Fmt.ngn(r.opening_valuation_ngn, 0)}</td><td class="num">${Fmt.ngn(r.ending_valuation_ngn, 0)}</td></tr>`).join("")}
            </tbody>
          </table>
        </div>
      </div>

      ${
        pvar.length
          ? `
      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Purchase-Price Variation Analysis (Empirical Supplier Deliveries)</h3>
            <div class="card-subtitle">Measures historical wholesale price volatility and peak-price exposure on the current MILP purchasing volume</div>
          </div>
        </div>
        <div class="table-wrap">
          <table class="compact-table">
            <thead><tr><th>Product</th><th class="num">Obs</th><th class="num">Min Price</th><th class="num">Mean Price</th><th class="num">Max Price</th><th class="num">Spread %</th><th class="num">Price CV %</th><th class="num">Peak Price Exposure</th></tr></thead>
            <tbody>
              ${pvar.map((p) => `<tr><td><strong>${Fmt.esc(p.product_name)}</strong></td><td class="num">${p.observations}</td><td class="num">${Fmt.ngn(p.min_price_ngn, 0)}</td><td class="num">${Fmt.ngn(p.mean_price_ngn, 0)}</td><td class="num">${Fmt.ngn(p.max_price_ngn, 0)}</td><td class="num">${Fmt.pct(p.price_spread_pct, 1)}</td><td class="num">${Fmt.pct(p.price_cv_pct, 2)}</td><td class="num">${Fmt.signedNgn(p.peak_price_budget_exposure_ngn)}</td></tr>`).join("")}
            </tbody>
          </table>
        </div>
      </div>`
          : ""
      }

      <div class="card">
        <div class="card-header"><h3 class="card-title">Per-SKU Revenue, Margin, Accounting Profit &amp; ABC Pareto</h3></div>
        <div class="table-wrap">
          <table class="compact-table">
            <thead><tr><th>Product</th><th class="num">Sold Units</th><th class="num">Revenue</th><th class="num">COGS</th><th class="num">Gross Profit</th><th class="num">Cash OpEx</th><th class="num">Accounting Profit</th><th class="num">MILP Total Cost</th></tr></thead>
            <tbody>
              ${of.per_sku
                .map(
                  (r) => `<tr>
                    <td><strong>${Fmt.esc(r.product_name)}</strong></td>
                    <td class="num">${Fmt.int(r.fulfilled_units)}</td>
                    <td class="num">${Fmt.ngn(r.revenue_ngn, 0)}</td>
                    <td class="num">${Fmt.ngn(r.cogs_ngn, 0)}</td>
                    <td class="num">${Fmt.ngn(r.gross_profit_ngn, 0)}</td>
                    <td class="num">${Fmt.ngn(r.ordering_cost_ngn + r.holding_cost_ngn, 0)}</td>
                    <td class="num" style="font-weight:600;color:${r.accounting_operating_profit_ngn >= 0 ? "var(--emerald-700)" : "var(--crimson-700)"};">${Fmt.ngn(r.accounting_operating_profit_ngn, 0)}</td>
                    <td class="num">${Fmt.ngn(r.total_milp_cost_ngn, 0)}</td>
                  </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>
      </div>
    `;

    Charts.render("finBreakdownChart", {
      type: "doughnut",
      data: {
        labels: ["Purchase Expenditure", "Ordering Cost", "Holding Cost", "Shortage Penalty"],
        datasets: [{ data: [milpObj.purchase_cost_ngn, milpObj.ordering_cost_ngn, milpObj.holding_cost_ngn, milpObj.economic_shortage_penalty_ngn], backgroundColor: [Charts.PALETTE.navy, Charts.PALETTE.blue, Charts.PALETTE.teal, Charts.PALETTE.crimson] }],
      },
    });

    Charts.render("finTrendChart", {
      type: "line",
      data: {
        labels: f.cash_flow_schedule.map((c) => `Period ${c.period}`),
        datasets: [
          { label: "Period Total Cost (NGN)", data: f.cash_flow_schedule.map((c) => c.period_total_cost_ngn), borderColor: Charts.PALETTE.blue, borderWidth: 2, tension: 0.2 },
          { label: "Cumulative Cost Trend (NGN)", data: f.cash_flow_schedule.map((c) => c.cumulative_total_cost_ngn), borderColor: Charts.PALETTE.navy, borderWidth: 2.5, tension: 0.2 },
        ],
      },
      options: { scales: { y: { beginAtZero: true } } },
    });

    Charts.render("finProductChart", {
      type: "bar",
      data: {
        labels: of.per_sku.map((r) => r.product_name),
        datasets: [
          { label: "Purchase", data: of.per_sku.map((r) => r.purchase_expenditure_ngn), backgroundColor: Charts.PALETTE.navy, stack: "p" },
          { label: "Ordering", data: of.per_sku.map((r) => r.ordering_cost_ngn), backgroundColor: Charts.PALETTE.blue, stack: "p" },
          { label: "Holding", data: of.per_sku.map((r) => r.holding_cost_ngn), backgroundColor: Charts.PALETTE.teal, stack: "p" },
          { label: "Shortage", data: of.per_sku.map((r) => r.shortage_penalty_ngn), backgroundColor: Charts.PALETTE.crimson, stack: "p" },
        ],
      },
      options: { scales: { x: { stacked: true }, y: { stacked: true, beginAtZero: true } } },
    });

    Charts.render("finSupplierChart", {
      type: "bar",
      data: {
        labels: sups.map((s) => s.supplier_name.slice(0, 22)),
        datasets: [{ label: "Supplier Total Cost (NGN)", data: sups.map((s) => s.total_cost_ngn), backgroundColor: Charts.PALETTE.blue }],
      },
      options: { scales: { y: { beginAtZero: true } } },
    });

    Charts.render("finCashChart", {
      type: "bar",
      data: {
        labels: f.cash_flow_schedule.map((c) => `Period ${c.period}`),
        datasets: [
          { label: "Budget Ceiling", data: f.cash_flow_schedule.map((c) => c.budget_ngn), backgroundColor: Charts.PALETTE.slate },
          { label: "Purchase Cash", data: f.cash_flow_schedule.map((c) => c.purchase_spend_ngn), backgroundColor: Charts.PALETTE.navy },
          { label: "Ordering Cash", data: f.cash_flow_schedule.map((c) => c.ordering_cash_ngn), backgroundColor: Charts.PALETTE.blue },
        ],
      },
      options: { scales: { y: { beginAtZero: true } } },
    });

    if (scComp.length) {
      Charts.render("finScenarioChart", {
        type: "bar",
        data: {
          labels: scComp.map((s) => s.scenario_name.replace(/^Scenario \d+\s*(\([^)]+\))?:\s*/, "").slice(0, 20)),
          datasets: [
            { label: "MILP Total Cost (NGN)", data: scComp.map((s) => s.optimized_total_cost), backgroundColor: Charts.PALETTE.navy },
            { label: "Baseline Cost (NGN)", data: scComp.map((s) => s.baseline_total_cost), backgroundColor: Charts.PALETTE.sky },
          ],
        },
        options: { scales: { y: { beginAtZero: true } } },
      });
    }
  }

  /* =========================================================================
   * MODULE 18 — DATA MANAGEMENT (IMPORT/EXPORT, QUALITY AUDIT, CLEANING,
   *             VERSIONING, EXPERIMENT INPUT SNAPSHOTS & SYNTHETIC GENERATOR)
   * ========================================================================= */
  async function renderDataManagement(container, app) {
    const [provResp, verResp] = await Promise.all([
      API.getDataProvenance(),
      API.getDatasetVersions(),
    ]);
    const d = provResp.results;
    const versions = verResp.results.versions || [];
    const snapshots = verResp.results.experiment_snapshots || [];

    container.innerHTML = `
      <div class="grid-3">
        <div class="card">
          <div class="card-header"><h3 class="card-title">CSV &amp; JSON Dataset I/O</h3></div>
          <p style="font-size:12.5px;color:var(--text-secondary);">Import validated UTF-8 CSVs (max 2 MB) or export active CSV/JSON workspace bundles.</p>
          <div style="display:flex;flex-direction:column;gap:8px;">
            <label class="btn btn-primary btn-sm" style="margin:0;">Import Products CSV<input type="file" id="dmProdCsv" accept=".csv" style="display:none;" /></label>
            <label class="btn btn-blue btn-sm" style="margin:0;">Import Sales History CSV<input type="file" id="dmSalesCsv" accept=".csv" style="display:none;" /></label>
            <a class="btn btn-outline btn-sm" href="/api/workspace/products/export-csv" download>Export Active Products CSV</a>
            <a class="btn btn-outline btn-sm" href="/api/data/export-backup" download>Export Full JSON Workspace</a>
            <label class="btn btn-outline btn-sm" style="margin:0;">Import / Restore JSON Backup<input type="file" id="dmRestoreJson" accept=".json" style="display:none;" /></label>
          </div>
        </div>

        <div class="card">
          <div class="card-header"><h3 class="card-title">Dataset Quality Audit &amp; Auto-Cleaning</h3></div>
          <p style="font-size:12.5px;color:var(--text-secondary);">Detect duplicate SKUs/barcodes, missing fields, MOQ/penalty anomalies, and horizon mismatches.</p>
          <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px;">
            <button class="btn btn-primary btn-sm" id="dmRunAuditBtn">Run Dataset Quality Audit</button>
            <button class="btn btn-blue btn-sm" id="dmAutoCleanBtn">Auto-Clean Dataset</button>
          </div>
          <div id="dmAuditOutput" style="font-size:12.5px;color:var(--text-secondary);">Click <strong>Run Dataset Quality Audit</strong> to inspect data integrity.</div>
        </div>

        <div class="card">
          <div class="card-header"><h3 class="card-title">CSV Templates &amp; Sample Restoration</h3></div>
          <p style="font-size:12.5px;color:var(--text-secondary);">Download official schema templates or restore the deterministic seed=42 reference dataset.</p>
          <div style="display:flex;flex-direction:column;gap:8px;">
            <a class="btn btn-outline btn-sm" href="/api/data/template/products" download>Products CSV Template</a>
            <a class="btn btn-outline btn-sm" href="/api/data/template/sales_history" download>Sales History CSV Template</a>
            <a class="btn btn-outline btn-sm" href="/api/data/template/supplier_deliveries" download>Supplier Deliveries Template</a>
            <button class="btn btn-danger btn-sm" id="dmResetSeedBtn">Restore Seed=42 Sample Dataset</button>
          </div>
        </div>
      </div>

      <div class="grid-2">
        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">Dataset Versioning (${versions.length} Saved)</h3>
              <div class="card-subtitle">Save named workspace snapshots and restore historical dataset states at any time</div>
            </div>
          </div>
          <form id="dmSaveVersionForm" style="margin-bottom:12px;">
            <div class="form-grid-3">
              <label class="field"><span>Version Label</span><input type="text" name="label" required placeholder="e.g. Q2 Baseline v1" /></label>
              <label class="field"><span>Random Seed</span><input type="number" name="seed" value="${d.primary_seed}" min="0" max="999999" /></label>
              <label class="field"><span>Notes</span><input type="text" name="notes" placeholder="Pre-shock inputs" /></label>
            </div>
            <div style="margin-top:8px;"><button type="submit" class="btn btn-primary btn-sm">+ Save Dataset Version</button></div>
          </form>
          <div class="table-wrap">
            <table class="compact-table">
              <thead><tr><th>Version ID</th><th>Label</th><th class="num">Seed</th><th>Created (UTC)</th><th>Action</th></tr></thead>
              <tbody>
                ${
                  versions.length
                    ? versions
                        .map(
                          (v) => `<tr>
                            <td class="mono">${Fmt.esc(v.version_id)}</td>
                            <td><strong>${Fmt.esc(v.label)}</strong><div style="font-size:11px;color:var(--text-muted);">${Fmt.esc(v.notes || "")}</div></td>
                            <td class="num mono">${v.seed}</td>
                            <td class="mono">${Fmt.esc((v.created_at || "").slice(0, 19).replace("T", " "))}</td>
                            <td><button class="btn btn-outline btn-sm" data-restore-ver="${Fmt.esc(v.version_id)}">Restore</button></td>
                          </tr>`
                        )
                        .join("")
                    : `<tr><td colspan="5" style="text-align:center;color:var(--text-muted);">No named versions saved yet. Create one above.</td></tr>`
                }
              </tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">Reproducible Synthetic Dataset Generator</h3>
              <div class="card-subtitle">Generate deterministic Nigerian SME demand horizons with explicit PCG64 random seed control</div>
            </div>
          </div>
          <form id="dmSynthGenForm">
            <div class="form-grid-2">
              <label class="field"><span>PCG64 Random Seed</span><input type="number" name="seed" value="108" min="0" max="999999" required /></label>
              <label class="field"><span>Planning Periods (T)</span><input type="number" name="num_periods" value="4" min="1" max="12" required /></label>
              <label class="field"><span>Demand Scale Multiplier</span><input type="number" step="0.05" name="demand_scale" value="1.00" min="0.2" max="5.0" required /></label>
              <label class="field"><span>Budget / Period (NGN)</span><input type="number" step="10000" name="budget_per_period_ngn" value="450000" min="10000" required /></label>
            </div>
            <label class="checkbox-chip" style="margin-top:10px;">
              <input type="checkbox" name="apply_to_workspace" checked />
              <span>Apply to active workspace (auto-backs up current dataset version first)</span>
            </label>
            <div style="margin-top:12px;"><button type="submit" class="btn btn-blue btn-sm">Generate Synthetic Dataset</button></div>
          </form>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Competition Reproducibility: Experiment Input Snapshots (${snapshots.length})</h3>
            <div class="card-subtitle">Every optimization, scenario, sensitivity &amp; Monte Carlo run stores an immutable snapshot of its exact input parameters and model version</div>
          </div>
        </div>
        <div class="table-wrap">
          <table class="compact-table">
            <thead><tr><th>Run ID</th><th>Experiment Type</th><th>Model Version</th><th>Snapshot Timestamp (UTC)</th><th>Inspect / Export</th></tr></thead>
            <tbody>
              ${
                snapshots.length
                  ? snapshots
                      .map(
                        (s) => `<tr>
                          <td class="mono">${Fmt.esc(s.run_id)}</td>
                          <td><span class="pill pill-blue">${Fmt.esc(s.run_type)}</span></td>
                          <td class="mono">${Fmt.esc(s.model_version || "1.0.0")}</td>
                          <td class="mono">${Fmt.esc((s.created_at || "").slice(0, 19).replace("T", " "))}</td>
                          <td style="white-space:nowrap;">
                            <button class="btn btn-outline btn-sm" data-view-snap="${Fmt.esc(s.run_id)}">Inspect Snapshot</button>
                            <a class="btn btn-outline btn-sm" href="/api/results/export?format=json&run_id=${encodeURIComponent(s.run_id)}" download>Download JSON</a>
                          </td>
                        </tr>`
                      )
                      .join("")
                  : `<tr><td colspan="5" style="text-align:center;color:var(--text-muted);">No experiment runs recorded yet. Execute any optimization or simulation to capture an input snapshot.</td></tr>`
              }
            </tbody>
          </table>
        </div>
        <pre id="dmSnapshotPreview" class="hidden" style="margin-top:12px;max-height:260px;overflow:auto;background:#0f172a;color:#e2e8f0;padding:12px;border-radius:8px;font-size:11.5px;"></pre>
      </div>

      <div class="grid-2">
        <div class="card">
          <div class="card-header"><h3 class="card-title">Reproducible Synthetic Dataset Files</h3></div>
          <div class="table-wrap">
            <table class="compact-table">
              <thead><tr><th>Dataset File</th><th class="num">Rows</th><th class="num">Size (bytes)</th></tr></thead>
              <tbody>
                ${d.dataset_files.map((f) => `<tr><td class="mono">${Fmt.esc(f.filename)}</td><td class="num">${Fmt.int(f.rows)}</td><td class="num">${Fmt.int(f.size_bytes)}</td></tr>`).join("")}
              </tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <div class="card-header"><h3 class="card-title">Data Provenance &amp; SQLite Row Telemetry</h3></div>
          <ul class="step-list">
            <li><strong>Primary Demand Seed:</strong> <code>${d.primary_seed}</code> (PCG64) &bull; Sales Seed: <code>${d.sales_history_seed}</code> &bull; Deliveries Seed: <code>${d.deliveries_seed}</code></li>
            <li><strong>Synthetic Disclosure:</strong> ${Fmt.esc(d.synthetic_notice)}</li>
            <li><strong>Database File:</strong> <code>${Fmt.esc(d.database_telemetry.db_path)}</code> (${Fmt.num(d.database_telemetry.db_size_kb, 1)} KB)</li>
            ${Object.entries(d.database_telemetry.table_row_counts).map(([k, v]) => `<li><strong>${Fmt.esc(k)}:</strong> ${Fmt.int(v)} records</li>`).join("")}
          </ul>
        </div>
      </div>
    `;

    document.getElementById("dmRunAuditBtn").addEventListener("click", async () => {
      try {
        const res = await API.auditDataQuality();
        const a = res.results;
        const badge = a.is_clean ? '<span class="pill pill-success">CLEAN</span>' : '<span class="pill pill-danger">ISSUES FOUND</span>';
        document.getElementById("dmAuditOutput").innerHTML = `
          <div>Quality Score: <strong>${a.quality_score}/100</strong> ${badge} &bull; Checked ${a.total_products_checked} SKUs</div>
          <div style="margin-top:6px;">Duplicates: <strong>${a.duplicates.length}</strong> &bull; Anomalies: <strong>${a.anomalies.length}</strong> &bull; Missing Optional/Req Fields: <strong>${a.missing_fields.length}</strong></div>
          ${a.anomalies.length ? `<ul style="margin:6px 0 0 16px;color:var(--danger);">${a.anomalies.map((x) => `<li>${Fmt.esc(x.product_id)}: ${Fmt.esc(x.issue)}</li>`).join("")}</ul>` : ""}
        `;
      } catch (err) {
        app.toast(err.message, "error");
      }
    });

    document.getElementById("dmAutoCleanBtn").addEventListener("click", async () => {
      try {
        const res = await API.cleanDataset();
        app.setWorkspace(res.results.workspace);
        const acts = res.results.actions_taken || [];
        app.toast(acts.length ? `Auto-cleaned dataset (${acts.length} actions).` : "Dataset is already clean.", "success");
        await renderDataManagement(container, app);
      } catch (err) {
        app.toast(err.message, "error");
      }
    });

    document.getElementById("dmSaveVersionForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      try {
        await API.saveDatasetVersion({
          label: String(fd.get("label")),
          seed: parseInt(fd.get("seed"), 10),
          notes: String(fd.get("notes") || ""),
        });
        app.toast("Dataset version saved.", "success");
        await renderDataManagement(container, app);
      } catch (err) {
        app.toast(err.message, "error");
      }
    });

    container.querySelectorAll("[data-restore-ver]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          const r = await API.restoreDatasetVersion(btn.getAttribute("data-restore-ver"));
          app.setWorkspace(r.results.workspace);
          app.toast("Restored dataset version.", "success");
          await renderDataManagement(container, app);
        } catch (err) {
          app.toast(err.message, "error");
        }
      });
    });

    document.getElementById("dmSynthGenForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      try {
        const r = await API.generateSyntheticDataset({
          seed: parseInt(fd.get("seed"), 10),
          num_periods: parseInt(fd.get("num_periods"), 10),
          demand_scale: Number(fd.get("demand_scale")),
          budget_per_period_ngn: Number(fd.get("budget_per_period_ngn")),
          apply_to_workspace: fd.get("apply_to_workspace") === "on",
        });
        if (r.results.applied) app.setWorkspace(r.results.workspace);
        app.toast(r.mathematical_explanation, "success");
        await renderDataManagement(container, app);
      } catch (err) {
        app.toast(err.message, "error");
      }
    });

    container.querySelectorAll("[data-view-snap]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          const r = await API.getExperimentSnapshot(btn.getAttribute("data-view-snap"));
          const pre = document.getElementById("dmSnapshotPreview");
          pre.textContent = JSON.stringify(r.results, null, 2);
          pre.classList.remove("hidden");
        } catch (err) {
          app.toast(err.message, "error");
        }
      });
    });

    document.getElementById("dmProdCsv").addEventListener("change", async (e) => {
      const f = e.target.files?.[0];
      if (!f) return;
      try {
        const r = await API.importProductsCsv(f);
        app.setWorkspace(r.results.workspace);
        app.toast(`Imported ${r.input_summary.imported_count} products.`, "success");
      } catch (err) {
        app.toast(err.message, "error");
      }
    });
    document.getElementById("dmSalesCsv").addEventListener("change", async (e) => {
      const f = e.target.files?.[0];
      if (!f) return;
      try {
        const r = await API.importSalesCsv(f);
        app.toast(`Imported ${r.results.inserted} historical sales records.`, "success");
        await renderDataManagement(container, app);
      } catch (err) {
        app.toast(err.message, "error");
      }
    });
    document.getElementById("dmRestoreJson").addEventListener("change", async (e) => {
      const f = e.target.files?.[0];
      if (!f) return;
      try {
        const r = await API.restoreBackup(f);
        app.setWorkspace(r.results.workspace);
        app.toast("Full workspace backup restored.", "success");
        await renderDataManagement(container, app);
      } catch (err) {
        app.toast(err.message, "error");
      }
    });
    document.getElementById("dmResetSeedBtn").addEventListener("click", () => app.resetWorkspaceToSample(true));
  }

  /* =========================================================================
   * MODULE 19 — USER & ACCESS MANAGEMENT (COMMERCIAL AUTH, SESSIONS & RBAC)
   * ========================================================================= */
  async function renderUsersAccess(container, app) {
    const [usersResp, meResp, sessResp] = await Promise.all([
      API.getUsers(),
      API.getRbacMe(),
      API.getSessions(),
    ]);
    const users = usersResp.results.users || [];
    const roles = usersResp.results.roles || [];
    const me = meResp.results;
    const sessions = sessResp.results.active_sessions || [];
    const permKeys = roles[0] ? Object.keys(roles[0].permissions) : [];

    container.innerHTML = `
      <div class="callout callout-info" style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;">
        <div>
          <strong>Active User Dashboard:</strong> <code>${Fmt.esc(me.actor)}</code> &bull; Role: <strong>${Fmt.esc(me.role_label)}</strong> &bull;
          Auth Mode: <strong>${me.demo_mode_rbac ? "Competition Guest / Demo Access (Zero Registration Required)" : "Authenticated Session"}</strong> &bull;
          Active Bearer Sessions: <strong>${sessions.length}</strong>
        </div>
        <button class="btn btn-outline btn-sm" id="usrLogoutBtn">Log Out &amp; Clear Token</button>
      </div>

      <div class="grid-3">
        <div class="card">
          <div class="card-header"><h3 class="card-title">Self-Registration</h3></div>
          <form id="selfRegisterForm">
            <div class="form-grid-2">
              <label class="field"><span>Username</span><input type="text" name="username" autocomplete="username" required placeholder="ada_buyer" /></label>
              <label class="field"><span>Full Name</span><input type="text" name="full_name" required placeholder="Adaeze Obi" /></label>
              <label class="field" style="grid-column:1 / -1;"><span>Email</span><input type="email" name="email" autocomplete="email" required placeholder="ada@naijasme.ng" /></label>
              <label class="field"><span>Role</span>
                <select name="role">
                  <option value="analyst">Analyst</option>
                  <option value="inventory_manager">Inventory Manager</option>
                  <option value="purchasing_manager">Purchasing Manager</option>
                  <option value="viewer">Read-Only Viewer</option>
                </select>
              </label>
              <label class="field"><span>Password (8+ chars)</span><input type="password" name="password" autocomplete="new-password" minlength="8" required placeholder="SecurePass2026!" /></label>
            </div>
            <div style="margin-top:10px;"><button type="submit" class="btn btn-primary btn-sm">Register Account</button></div>
          </form>
        </div>

        <div class="card">
          <div class="card-header"><h3 class="card-title">Sign In (PBKDF2-SHA256)</h3></div>
          <form id="testLoginForm">
            <label class="field"><span>Username</span><input type="text" name="username" autocomplete="username" value="admin" required /></label>
            <label class="field" style="margin-top:8px;"><span>Password</span><input type="password" name="password" autocomplete="current-password" value="DemoPassword2026!" required /></label>
            <div style="margin-top:10px;"><button type="submit" class="btn btn-blue btn-sm">Sign In (Issue Bearer Token)</button></div>
          </form>
          <p style="font-size:11.5px;color:var(--text-muted);margin-top:8px;">Competition judges do not need an account—guest access is enabled by default via the topbar Role switcher.</p>
        </div>

        <div class="card">
          <div class="card-header"><h3 class="card-title">Profile &amp; Password Reset</h3></div>
          <form id="updateProfileForm" style="margin-bottom:10px;">
            <div class="form-grid-2">
              <label class="field"><span>Username</span><input type="text" name="username" value="${Fmt.esc(users[0]?.username || "admin")}" required /></label>
              <label class="field"><span>Full Name</span><input type="text" name="full_name" value="${Fmt.esc(users[0]?.full_name || "Admin User")}" required /></label>
              <label class="field" style="grid-column:1 / -1;"><span>Email</span><input type="email" name="email" value="${Fmt.esc(users[0]?.email || "admin@naijasme.ng")}" required /></label>
            </div>
            <div style="margin-top:8px;"><button type="submit" class="btn btn-outline btn-sm">Update Profile</button></div>
          </form>
          <hr style="border:none;border-top:1px solid var(--border-subtle);margin:10px 0;" />
          <form id="resetPasswordForm">
            <div class="form-grid-2">
              <label class="field"><span>Target User</span><input type="text" name="username" value="admin" required /></label>
              <label class="field"><span>New Password (8+)</span><input type="password" name="new_password" autocomplete="new-password" minlength="8" required placeholder="NewSecure2026!" /></label>
            </div>
            <div style="margin-top:8px;"><button type="submit" class="btn btn-outline btn-sm">Reset Password</button></div>
          </form>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Commercial Role &amp; Permission Matrix (${roles.length} Roles)</h3>
            <div class="card-subtitle">Business Owner, Administrator, Inventory Manager, Purchasing Manager, Analyst &amp; Read-Only Viewer</div>
          </div>
        </div>
        <div class="table-wrap">
          <table class="compact-table">
            <thead>
              <tr>
                <th>Role</th>
                ${permKeys.map((p) => `<th style="text-align:center;">${Fmt.esc(p.replace(/_/g, " "))}</th>`).join("")}
              </tr>
            </thead>
            <tbody>
              ${roles
                .map(
                  (r) => `<tr>
                    <td><strong>${Fmt.esc(r.label)}</strong><div class="mono" style="font-size:10.5px;color:var(--text-muted);">${Fmt.esc(r.role)}</div></td>
                    ${permKeys
                      .map(
                        (p) => `<td style="text-align:center;">${r.permissions[p] ? '<span class="pill pill-success">Yes</span>' : '<span style="color:var(--text-muted);">&mdash;</span>'}</td>`
                      )
                      .join("")}
                  </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>
      </div>

      <div class="grid-2">
        <div class="card">
          <div class="card-header"><h3 class="card-title">Registered Platform Users (${users.length})</h3></div>
          <div class="table-wrap">
            <table class="compact-table">
              <thead><tr><th>User</th><th>Role</th><th>Action</th></tr></thead>
              <tbody>
                ${users
                  .map(
                    (u) => `<tr>
                      <td>
                        <div><strong>${Fmt.esc(u.full_name)}</strong> <span class="mono" style="color:var(--text-muted);">(${Fmt.esc(u.username)})</span></div>
                        <div style="font-size:11px;color:var(--text-muted);">${Fmt.esc(u.email)}</div>
                      </td>
                      <td>
                        <span class="pill pill-blue">${Fmt.esc(u.role)}</span>
                        <span class="pill pill-success" style="margin-left:4px;">${Fmt.esc(u.status)}</span>
                      </td>
                      <td style="white-space:nowrap;"><button class="btn btn-danger btn-sm" data-del-usr="${Fmt.esc(u.user_id)}">Remove</button></td>
                    </tr>`
                  )
                  .join("")}
              </tbody>
            </table>
          </div>
          <hr style="border:none;border-top:1px solid var(--border-subtle);margin:12px 0;" />
          <form id="createUserForm">
            <div class="form-grid-3">
              <label class="field"><span>Username</span><input type="text" name="username" required placeholder="owner_ng" /></label>
              <label class="field"><span>Full Name</span><input type="text" name="full_name" required placeholder="Tunde Balogun" /></label>
              <label class="field"><span>Email</span><input type="email" name="email" required placeholder="tunde@sme.ng" /></label>
              <label class="field"><span>Role</span>
                <select name="role">
                  <option value="business_owner">Business Owner</option>
                  <option value="admin">Administrator</option>
                  <option value="inventory_manager">Inventory Manager</option>
                  <option value="purchasing_manager">Purchasing Manager</option>
                  <option value="analyst">Analyst</option>
                  <option value="viewer">Read-Only Viewer</option>
                </select>
              </label>
              <label class="field" style="grid-column:span 2;"><span>Password (PBKDF2-SHA256)</span><input type="password" name="password" minlength="8" placeholder="SecurePass2026!" /></label>
            </div>
            <div style="margin-top:8px;"><button type="submit" class="btn btn-primary btn-sm">+ Admin Add User</button></div>
          </form>
        </div>

        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">Active Session Management &amp; Security (${sessions.length})</h3>
              <div class="card-subtitle">Monitor and revoke live Bearer tokens</div>
            </div>
          </div>
          <div class="table-wrap">
            <table class="compact-table">
              <thead><tr><th>Token Prefix</th><th>Username</th><th>Role</th><th>Action</th></tr></thead>
              <tbody>
                ${
                  sessions.length
                    ? sessions
                        .map(
                          (s) => `<tr>
                            <td class="mono">${Fmt.esc(s.token_prefix)}&hellip;</td>
                            <td class="mono">${Fmt.esc(s.username)}</td>
                            <td><span class="pill pill-blue">${Fmt.esc(s.role)}</span></td>
                            <td><button class="btn btn-danger btn-sm" data-revoke-sess="${Fmt.esc(s.token_prefix)}">Revoke</button></td>
                          </tr>`
                        )
                        .join("")
                    : `<tr><td colspan="4" style="text-align:center;color:var(--text-muted);">No active Bearer sessions. Sign in above to issue a token.</td></tr>`
                }
              </tbody>
            </table>
          </div>
        </div>
      </div>
    `;

    document.getElementById("usrLogoutBtn").addEventListener("click", async () => {
      try {
        await API.logout();
        API.setAuthToken("");
        app.toast("Logged out and cleared session token.", "success");
        await renderUsersAccess(container, app);
      } catch (err) {
        app.toast(err.message, "error");
      }
    });

    document.getElementById("selfRegisterForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      try {
        await API.registerUser({
          username: String(fd.get("username")),
          full_name: String(fd.get("full_name")),
          email: String(fd.get("email")),
          role: String(fd.get("role")),
          password: String(fd.get("password")),
        });
        app.toast("Account registered successfully.", "success");
        await renderUsersAccess(container, app);
      } catch (err) {
        app.toast(err.message, "error");
      }
    });

    document.getElementById("updateProfileForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      try {
        await API.updateProfile({
          username: String(fd.get("username")),
          full_name: String(fd.get("full_name")),
          email: String(fd.get("email")),
        });
        app.toast("User profile updated.", "success");
        await renderUsersAccess(container, app);
      } catch (err) {
        app.toast(err.message, "error");
      }
    });

    document.getElementById("resetPasswordForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      try {
        await API.resetPassword({
          username: String(fd.get("username")),
          new_password: String(fd.get("new_password")),
        });
        app.toast("Password updated securely (PBKDF2-SHA256).", "success");
        e.target.reset();
      } catch (err) {
        app.toast(err.message, "error");
      }
    });

    document.getElementById("createUserForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      try {
        await API.saveUser({
          username: String(fd.get("username")),
          full_name: String(fd.get("full_name")),
          email: String(fd.get("email")),
          role: String(fd.get("role")),
          password: String(fd.get("password") || "") || null,
          status: "active",
        });
        app.toast("User created.", "success");
        await renderUsersAccess(container, app);
      } catch (err) {
        app.toast(err.message, "error");
      }
    });

    container.querySelectorAll("[data-del-usr]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          await API.deleteUser(btn.getAttribute("data-del-usr"));
          app.toast("User removed.", "success");
          await renderUsersAccess(container, app);
        } catch (err) {
          app.toast(err.message, "error");
        }
      });
    });

    container.querySelectorAll("[data-revoke-sess]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          await API.revokeSession(btn.getAttribute("data-revoke-sess"));
          app.toast("Session revoked.", "success");
          await renderUsersAccess(container, app);
        } catch (err) {
          app.toast(err.message, "error");
        }
      });
    });

    document.getElementById("testLoginForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      try {
        const res = await API.login({ username: String(fd.get("username")), password: String(fd.get("password")) });
        API.setAuthToken(res.results.token);
        app.toast(`Authenticated as ${res.results.username} (${res.results.role}).`, "success");
        await renderUsersAccess(container, app);
      } catch (err) {
        app.toast(err.message, "error");
      }
    });
  }

  /* =========================================================================
   * MODULE 20 — SYSTEM ADMINISTRATION (DASHBOARD, SOLVER TELEMETRY,
   *             ENGINE VERSIONS, MAINTENANCE, SECURITY & ERROR LOGS)
   * ========================================================================= */
  async function renderSystemAdmin(container, app) {
    const resp = await API.getAdminOverview();
    const d = resp.results;
    const cfg = d.config;
    const tel = d.telemetry;
    const rt = d.runtime_versions;
    const sm = d.solver_monitoring || { total_milp_solves: 0, optimal_solves: 0, optimality_rate_pct: null, mean_solve_time_ms: null, max_solve_time_ms: null, recent_solves: [] };
    const logs = d.audit_logs || [];
    const secLogs = d.security_events || [];
    const errLogs = d.error_logs || [];

    container.innerHTML = `
      <div class="kpi-grid">
        <div class="kpi-card">
          <div class="kpi-label">API &amp; Engine Health</div>
          <div class="kpi-value" style="color:var(--success);">Healthy</div>
          <div class="kpi-sub">Engine v${Fmt.esc(rt.app_version)} &bull; SciPy ${Fmt.esc(rt.scipy)}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">MILP Optimality Rate</div>
          <div class="kpi-value">${sm.optimality_rate_pct !== null && sm.optimality_rate_pct !== undefined ? Fmt.pct(sm.optimality_rate_pct, 1) : "N/A"}</div>
          <div class="kpi-sub">${sm.optimal_solves} / ${sm.total_milp_solves} recorded solves</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Mean Solver Latency</div>
          <div class="kpi-value">${sm.mean_solve_time_ms !== null && sm.mean_solve_time_ms !== undefined ? `${Fmt.num(sm.mean_solve_time_ms, 1)} ms` : "N/A"}</div>
          <div class="kpi-sub">Max: ${sm.max_solve_time_ms !== null && sm.max_solve_time_ms !== undefined ? `${Fmt.num(sm.max_solve_time_ms, 1)} ms` : "N/A"}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Usage &amp; Sessions</div>
          <div class="kpi-value">${Fmt.int(d.active_sessions_count || 0)} Active</div>
          <div class="kpi-sub">SQLite ${Fmt.num(tel.db_size_kb, 1)} KB &bull; ${Fmt.int(tel.table_row_counts.experiment_runs || 0)} runs</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-label">Maintenance Mode</div>
          <div class="kpi-value">${cfg.maintenance_mode ? '<span style="color:var(--warning);">ENABLED</span>' : "Normal"}</div>
          <div class="kpi-sub">${secLogs.length} security events &bull; ${errLogs.length} errors</div>
        </div>
      </div>

      <div class="callout callout-info" style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;">
        <strong>Admin Quick Controls:</strong>
        <button class="btn btn-outline btn-sm" data-adm-nav="business">Business Management (02)</button>
        <button class="btn btn-outline btn-sm" data-adm-nav="users">User &amp; Role Management (19)</button>
        <button class="btn btn-outline btn-sm" data-adm-nav="data_mgmt">Dataset &amp; Backup Management (18)</button>
        <a class="btn btn-primary btn-sm" href="/api/data/export-backup" download>One-Click System Backup JSON</a>
      </div>

      <div class="grid-2">
        <div class="card">
          <div class="card-header"><h3 class="card-title">Application Configuration &amp; Maintenance Settings</h3></div>
          <form id="adminConfigForm">
            <div class="form-grid-2">
              <label class="field"><span>MILP Solver Time Limit (s)</span><input type="number" step="1" min="1" max="120" name="solver_time_limit_sec" value="${cfg.solver_time_limit_sec}" /></label>
              <label class="field"><span>Target MIP Relative Gap</span><input type="number" step="any" min="0.00000001" max="0.05" name="mip_rel_gap" value="${cfg.mip_rel_gap}" /></label>
              <label class="field"><span>Default Monte Carlo Runs</span><input type="number" step="10" min="10" max="10000" name="default_monte_carlo_runs" value="${cfg.default_monte_carlo_runs}" /></label>
              <label class="field"><span>Expiry Alert Window (days)</span><input type="number" step="1" min="1" max="365" name="expiry_warning_days" value="${cfg.expiry_warning_days}" /></label>
              <label class="field" style="grid-column:1 / -1;"><span>Maintenance Banner Message</span><input type="text" name="maintenance_banner" value="${Fmt.esc(cfg.maintenance_banner || "")}" placeholder="Optional maintenance notice..." /></label>
            </div>
            <div style="display:flex;gap:14px;flex-wrap:wrap;margin-top:12px;">
              <label class="checkbox-chip">
                <input type="checkbox" name="demo_mode_rbac" ${cfg.demo_mode_rbac ? "checked" : ""} />
                <span>Competition Guest / Demo Mode</span>
              </label>
              <label class="checkbox-chip">
                <input type="checkbox" name="maintenance_mode" ${cfg.maintenance_mode ? "checked" : ""} />
                <span>Enable Maintenance Mode</span>
              </label>
            </div>
            <div style="margin-top:14px;"><button type="submit" class="btn btn-primary btn-sm">Save System Configuration</button></div>
          </form>
        </div>

        <div class="card">
          <div class="card-header"><h3 class="card-title">Mathematical Engine Version Management &amp; Usage Stats</h3></div>
          <ul class="step-list">
            <li><strong>Mathematical Engine Version:</strong> <code>${Fmt.esc(rt.app_version)}</code> (HiGHS MILP + 8-Point Verifier)</li>
            <li><strong>Python / Platform:</strong> <code>${Fmt.esc(rt.python)}</code> &bull; ${Fmt.esc(rt.platform)}</li>
            <li><strong>Scientific Libraries:</strong> NumPy <code>${Fmt.esc(rt.numpy)}</code> &bull; SciPy <code>${Fmt.esc(rt.scipy)}</code> &bull; Pandas <code>${Fmt.esc(rt.pandas)}</code></li>
            <li><strong>API Stack:</strong> FastAPI <code>${Fmt.esc(rt.fastapi)}</code> &bull; Pydantic <code>${Fmt.esc(rt.pydantic)}</code></li>
            <li><strong>Usage Statistics:</strong> ${Fmt.int(tel.table_row_counts.users || 0)} Users &bull; ${Fmt.int(tel.table_row_counts.suppliers || 0)} Suppliers &bull; ${Fmt.int(tel.table_row_counts.demand_history || 0)} Sales Rows &bull; ${Fmt.int(tel.table_row_counts.inventory_movements || 0)} Stock Movements</li>
          </ul>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Solver Execution Monitoring (Recent HiGHS MILP Runs)</h3>
            <div class="card-subtitle">Tracks solver status, runtime latency (ms), and optimality confirmation across experiment executions</div>
          </div>
        </div>
        <div class="table-wrap">
          <table class="compact-table">
            <thead><tr><th>Run ID</th><th>Type</th><th>Solver Status</th><th class="num">Solve Time (ms)</th><th>Timestamp (UTC)</th></tr></thead>
            <tbody>
              ${
                (sm.recent_solves || []).length
                  ? sm.recent_solves
                      .map(
                        (s) => `<tr>
                          <td class="mono">${Fmt.esc(s.run_id)}</td>
                          <td><span class="pill pill-blue">${Fmt.esc(s.run_type)}</span></td>
                          <td><span class="pill ${s.status === "optimal" ? "pill-success" : "pill-warning"}">${Fmt.esc(s.status)}</span></td>
                          <td class="num mono">${s.solve_time_ms !== null && s.solve_time_ms !== undefined ? Fmt.num(s.solve_time_ms, 2) : "&mdash;"}</td>
                          <td class="mono">${Fmt.esc((s.created_at || "").slice(0, 19).replace("T", " "))}</td>
                        </tr>`
                      )
                      .join("")
                  : `<tr><td colspan="5" style="text-align:center;color:var(--text-muted);">No MILP solves recorded yet. Run Optimization Engine to populate solver telemetry.</td></tr>`
              }
            </tbody>
          </table>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Audit Logs, Security Event Records &amp; Error Logs</h3>
            <div class="card-subtitle">Filter persistent SQLite operational, authentication/security, and error events</div>
          </div>
        </div>
        <div class="tab-bar" id="adminLogTabs">
          <button class="tab-btn active" data-log-tab="audit">All Audit Logs (${logs.length})</button>
          <button class="tab-btn" data-log-tab="security">Security Events (${secLogs.length})</button>
          <button class="tab-btn" data-log-tab="errors">Error Logs (${errLogs.length})</button>
        </div>
        <div id="adminLogTableWrap" class="table-wrap"></div>
      </div>
    `;

    function renderLogTable(rows, emptyMsg) {
      const el = document.getElementById("adminLogTableWrap");
      el.innerHTML = `
        <table class="compact-table">
          <thead><tr><th>Timestamp (UTC)</th><th>Actor</th><th>Role</th><th>Module</th><th>Action</th><th>Status</th><th>Details</th></tr></thead>
          <tbody>
            ${
              rows.length
                ? rows
                    .map(
                      (l) => `<tr>
                        <td class="mono">${Fmt.esc((l.timestamp || "").slice(0, 19).replace("T", " "))}</td>
                        <td class="mono">${Fmt.esc(l.actor)}</td>
                        <td><span class="pill pill-blue">${Fmt.esc(l.role)}</span></td>
                        <td class="mono">${Fmt.esc(l.module)}</td>
                        <td><strong>${Fmt.esc(l.action)}</strong></td>
                        <td><span class="pill ${l.status === "error" ? "pill-danger" : "pill-success"}">${Fmt.esc(l.status || "ok")}</span></td>
                        <td class="mono wrap-code" style="font-size:11px;">${Fmt.esc(JSON.stringify(l.details || {}))}</td>
                      </tr>`
                    )
                    .join("")
                : `<tr><td colspan="7" style="text-align:center;color:var(--text-muted);">${Fmt.esc(emptyMsg)}</td></tr>`
            }
          </tbody>
        </table>
      `;
    }

    renderLogTable(logs, "No audit log entries recorded yet.");
    container.querySelectorAll("[data-log-tab]").forEach((btn) => {
      btn.addEventListener("click", () => {
        container.querySelectorAll("[data-log-tab]").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        const tab = btn.getAttribute("data-log-tab");
        if (tab === "security") renderLogTable(secLogs, "No security events recorded yet.");
        else if (tab === "errors") renderLogTable(errLogs, "No error logs recorded.");
        else renderLogTable(logs, "No audit log entries recorded yet.");
      });
    });

    container.querySelectorAll("[data-adm-nav]").forEach((btn) => {
      btn.addEventListener("click", () => app.navigate(btn.getAttribute("data-adm-nav")));
    });

    document.getElementById("adminConfigForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      try {
        await API.updateAdminConfig({
          solver_time_limit_sec: Number(fd.get("solver_time_limit_sec")),
          mip_rel_gap: Number(fd.get("mip_rel_gap")),
          default_monte_carlo_runs: parseInt(fd.get("default_monte_carlo_runs"), 10),
          expiry_warning_days: parseInt(fd.get("expiry_warning_days"), 10),
          demo_mode_rbac: fd.get("demo_mode_rbac") === "on",
          maintenance_mode: fd.get("maintenance_mode") === "on",
          maintenance_banner: String(fd.get("maintenance_banner") || ""),
        });
        app.toast("System configuration saved.", "success");
        await renderSystemAdmin(container, app);
      } catch (err) {
        app.toast(err.message, "error");
      }
    });
  }

  return {
    renderCapitalAllocation,
    renderBaselineComparison,
    renderFinancialAnalysis,
    renderDataManagement,
    renderUsersAccess,
    renderSystemAdmin,
  };
})();
