/**
 * Page Renderers Part 2: Pages G (Scenario Laboratory), H (Sensitivity Analysis),
 * I (Monte Carlo Laboratory), J (Validation Center), K (Research & Methodology), and L (Reports).
 */
const PagesPart2 = (() => {
  /* =========================================================================
   * PAGE G (MODULE 09): SCENARIO LABORATORY (12 PREDEFINED + SAVED + COMPARE)
   * ========================================================================= */
  async function renderScenarios(container, app) {
    const defaultAlpha = app.state.workspace.service_level || 0.95;
    container.innerHTML = `<div class="loading-state">Loading 12 predefined scenarios and saved scenario library...</div>`;
    let catalog = [];
    let savedList = [];
    try {
      const catResp = await API.getScenariosCatalog();
      catalog = catResp.results.predefined || [];
      savedList = catResp.results.saved_custom || [];
    } catch (err) {
      container.innerHTML = `<div class="callout callout-danger">Failed to load scenario catalog: ${Fmt.esc(err.message)}</div>`;
      return;
    }

    const core5Keys = new Set([
      "normal_operations",
      "demand_shock",
      "supply_disruption",
      "capital_reduction",
      "holding_cost_increase",
    ]);

    container.innerHTML = `
      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">12 Predefined Operational &amp; Economic Scenarios</h3>
            <div class="card-subtitle">Every scenario runs live through HiGHS MILP, conventional (s, Q) Baseline, and ROP/Safety Stock engines</div>
          </div>
          <div style="display:flex;gap:6px;flex-wrap:wrap;">
            <button type="button" class="btn btn-outline btn-sm" id="scSelectCoreBtn">Core 5</button>
            <button type="button" class="btn btn-outline btn-sm" id="scSelectAllBtn">Select All 12</button>
            <button type="button" class="btn btn-outline btn-sm" id="scClearAllBtn">Clear</button>
          </div>
        </div>
        <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:8px;margin-bottom:14px;" id="scPredefinedGrid">
          ${catalog
            .map(
              (sc) => `
            <label class="checkbox-chip" style="align-items:flex-start;padding:8px 10px;" title="${Fmt.esc(sc.description)}">
              <input type="checkbox" class="sc-key" value="${Fmt.esc(sc.key)}" ${core5Keys.has(sc.key) ? "checked" : ""} style="margin-top:2px;" />
              <span><strong>${sc.number}. ${Fmt.esc(sc.short_name)}</strong><div style="font-size:11px;color:var(--text-muted);line-height:1.3;">${Fmt.esc(sc.description.slice(0, 78))}${sc.description.length > 78 ? "&hellip;" : ""}</div></span>
            </label>`
            )
            .join("")}
        </div>
        <div style="display:flex;gap:10px;flex-wrap:wrap;align-items:center;">
          <button type="button" class="btn btn-primary" id="runDefaultScenariosBtn">Run Selected Scenarios</button>
          <button type="button" class="btn btn-blue" id="compareSelectedScenariosBtn">Compare Checked Predefined + Saved Side-by-Side</button>
          <div style="margin-left:auto;display:flex;gap:6px;flex-wrap:wrap;">
            <a class="btn btn-outline btn-sm" href="/api/results/export?format=pdf&scope=scenarios" download>Export PDF</a>
            <a class="btn btn-outline btn-sm" href="/api/results/export?format=csv&scope=scenarios" download>Export CSV</a>
            <a class="btn btn-outline btn-sm" href="/api/results/export?format=json&scope=scenarios" download>Export JSON</a>
          </div>
        </div>
      </div>

      <div class="grid-2" style="align-items:start;">
        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">Custom Scenario Builder</h3>
              <div class="card-subtitle">Modify any supported parameter, run immediately, save to SQLite library, or restore baseline assumptions</div>
            </div>
            <button type="button" class="btn btn-outline btn-sm" id="csRestoreBtn">Restore Original Assumptions</button>
          </div>
          <form id="customScenarioForm">
            <div class="form-grid-2" style="margin-bottom:10px;">
              <label class="field"><span>Scenario Name</span><input type="text" id="csName" value="Festive Peak &amp; Credit Squeeze" required /></label>
              <label class="field"><span>Description</span><input type="text" id="csDesc" value="Elevated festive demand combined with tight purchasing credit." /></label>
            </div>
            <div class="form-grid-3" style="margin-bottom:12px;">
              <label class="field"><span>Demand (&times;)</span><input type="number" step="0.05" min="0.1" id="csDemand" value="1.25" /></label>
              <label class="field"><span>Budget (&times;)</span><input type="number" step="0.05" min="0" id="csBudget" value="0.85" /></label>
              <label class="field"><span>Lead Time (&times;)</span><input type="number" step="0.05" min="0" id="csLead" value="1.25" /></label>
              <label class="field"><span>Holding Cost (&times;)</span><input type="number" step="0.05" min="0" id="csHold" value="1.15" /></label>
              <label class="field"><span>Unit Cost (&times;)</span><input type="number" step="0.05" min="0" id="csPrice" value="1.05" /></label>
              <label class="field"><span>Ordering Cost (&times;)</span><input type="number" step="0.05" min="0" id="csOrder" value="1.00" /></label>
              <label class="field"><span>Shortage Penalty (&times;)</span><input type="number" step="0.05" min="0" id="csPenalty" value="1.10" /></label>
              <label class="field"><span>Storage Cap (&times;)</span><input type="number" step="0.05" min="0.1" id="csStorage" value="1.00" /></label>
              <label class="field"><span>Supplier Capacity (&times;)</span><input type="number" step="0.05" min="0.1" id="csSupCap" value="1.00" /></label>
              <label class="field"><span>Seasonal Wave (optional)</span><input type="text" id="csSeasonal" placeholder="e.g. 1.05,1.15,1.30,1.45" /></label>
              <label class="field"><span>Service Level &alpha;</span><input type="number" step="0.01" min="0.50" max="0.999" id="csAlpha" value="${defaultAlpha}" /></label>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;">
              <button type="submit" class="btn btn-blue btn-sm">Run Custom Scenario</button>
              <button type="button" class="btn btn-primary btn-sm" id="csSaveBtn">Save Scenario</button>
            </div>
          </form>
        </div>

        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">Saved Custom Scenarios Library</h3>
              <div class="card-subtitle">Check saved scenarios to include them in side-by-side comparisons, or duplicate/load/delete</div>
            </div>
            <span class="pill pill-neutral" id="savedScCount">${savedList.length} Saved</span>
          </div>
          <div id="savedScenariosHost"></div>
        </div>
      </div>

      <div id="scenariosOutputArea"><div class="loading-state">Loading scenario results...</div></div>
    `;

    function readCustomFormParams() {
      const rawSeas = document.getElementById("csSeasonal").value.trim();
      const seasonal_multipliers = rawSeas
        ? rawSeas.split(",").map((x) => Number(x.trim())).filter((x) => Number.isFinite(x) && x >= 0)
        : null;
      return {
        name: document.getElementById("csName").value.trim() || "Custom Scenario",
        description: document.getElementById("csDesc").value.trim() || "User-defined business scenario.",
        demand_multiplier: Number(document.getElementById("csDemand").value),
        budget_multiplier: Number(document.getElementById("csBudget").value),
        lead_time_multiplier: Number(document.getElementById("csLead").value),
        holding_cost_multiplier: Number(document.getElementById("csHold").value),
        unit_cost_multiplier: Number(document.getElementById("csPrice").value),
        ordering_cost_multiplier: Number(document.getElementById("csOrder").value),
        shortage_penalty_multiplier: Number(document.getElementById("csPenalty").value),
        storage_multiplier: Number(document.getElementById("csStorage").value),
        supplier_capacity_multiplier: Number(document.getElementById("csSupCap").value),
        seasonal_multipliers: seasonal_multipliers && seasonal_multipliers.length ? seasonal_multipliers : null,
        service_level: Number(document.getElementById("csAlpha").value) || defaultAlpha,
      };
    }

    function populateCustomForm(sc) {
      const p = sc.params || {};
      document.getElementById("csName").value = sc.name || "Custom Scenario";
      document.getElementById("csDesc").value = sc.description || "";
      document.getElementById("csDemand").value = p.demand_multiplier ?? 1.0;
      document.getElementById("csBudget").value = p.budget_multiplier ?? 1.0;
      document.getElementById("csLead").value = p.lead_time_multiplier ?? 1.0;
      document.getElementById("csHold").value = p.holding_cost_multiplier ?? 1.0;
      document.getElementById("csPrice").value = p.unit_cost_multiplier ?? 1.0;
      document.getElementById("csOrder").value = p.ordering_cost_multiplier ?? 1.0;
      document.getElementById("csPenalty").value = p.shortage_penalty_multiplier ?? 1.0;
      document.getElementById("csStorage").value = p.storage_multiplier ?? 1.0;
      document.getElementById("csSupCap").value = p.supplier_capacity_multiplier ?? 1.0;
      document.getElementById("csSeasonal").value = Array.isArray(p.seasonal_multipliers) ? p.seasonal_multipliers.join(",") : "";
      document.getElementById("csAlpha").value = p.service_level ?? defaultAlpha;
    }

    function renderSavedLibrary() {
      const host = document.getElementById("savedScenariosHost");
      document.getElementById("savedScCount").textContent = `${savedList.length} Saved`;
      if (!savedList.length) {
        host.innerHTML = `<p style="font-size:12.5px;color:var(--text-muted);">No saved custom scenarios yet. Configure parameters on the left and click <strong>Save Scenario</strong>.</p>`;
        return;
      }
      host.innerHTML = `
        <div class="table-wrap">
          <table class="compact-table">
            <thead><tr><th>Cmp</th><th>Name</th><th>Key Multipliers</th><th>Actions</th></tr></thead>
            <tbody>
              ${savedList
                .map((s) => {
                  const p = s.params || {};
                  const tags = [];
                  if (p.demand_multiplier !== 1) tags.push(`D:${p.demand_multiplier}x`);
                  if (p.budget_multiplier !== 1) tags.push(`B:${p.budget_multiplier}x`);
                  if (p.unit_cost_multiplier !== 1) tags.push(`c:${p.unit_cost_multiplier}x`);
                  if (p.lead_time_multiplier !== 1) tags.push(`L:${p.lead_time_multiplier}x`);
                  if (p.storage_multiplier !== 1) tags.push(`W:${p.storage_multiplier}x`);
                  if (p.supplier_capacity_multiplier !== 1) tags.push(`M:${p.supplier_capacity_multiplier}x`);
                  if (p.seasonal_multipliers) tags.push(`Wave`);
                  return `<tr>
                    <td><input type="checkbox" class="sc-saved-chk" value="${Fmt.esc(s.scenario_id)}" /></td>
                    <td><strong>${Fmt.esc(s.name)}</strong><div style="font-size:11px;color:var(--text-muted);">${Fmt.esc(s.description || "")}</div></td>
                    <td class="mono" style="font-size:11px;">${tags.length ? tags.join(", ") : "Baseline 1.0x"}</td>
                    <td>
                      <div style="display:flex;gap:4px;flex-wrap:wrap;">
                        <button type="button" class="btn btn-outline btn-sm" data-sc-load="${Fmt.esc(s.scenario_id)}">Load</button>
                        <button type="button" class="btn btn-outline btn-sm" data-sc-dup="${Fmt.esc(s.scenario_id)}">Duplicate</button>
                        <button type="button" class="btn btn-outline btn-sm" data-sc-del="${Fmt.esc(s.scenario_id)}" style="color:var(--crimson-700);">Del</button>
                      </div>
                    </td>
                  </tr>`;
                })
                .join("")}
            </tbody>
          </table>
        </div>`;

      host.querySelectorAll("[data-sc-load]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const item = savedList.find((x) => x.scenario_id === btn.getAttribute("data-sc-load"));
          if (item) {
            populateCustomForm(item);
            app.toast(`Loaded "${item.name}" into editor.`, "info");
          }
        });
      });
      host.querySelectorAll("[data-sc-dup]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          try {
            const resp = await API.duplicateSavedScenario(btn.getAttribute("data-sc-dup"));
            savedList = resp.results.saved_scenarios || [];
            renderSavedLibrary();
            app.toast("Scenario duplicated.", "success");
          } catch (err) {
            app.toast(err.message, "error");
          }
        });
      });
      host.querySelectorAll("[data-sc-del]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          try {
            const resp = await API.deleteSavedScenario(btn.getAttribute("data-sc-del"));
            savedList = resp.results.saved_scenarios || [];
            renderSavedLibrary();
            app.toast("Saved scenario deleted.", "success");
          } catch (err) {
            app.toast(err.message, "error");
          }
        });
      });
    }

    function renderScenarioResults(data) {
      const out = document.getElementById("scenariosOutputArea");
      const summary = data.summary_table || [];
      const scenarios = data.scenarios || [];
      const sbs = data.side_by_side_comparison;

      out.innerHTML = `
        <div class="grid-2">
          <div class="card">
            <div class="card-header"><h3 class="card-title">Total Inventory Cost Across Scenarios (NGN)</h3></div>
            <div class="chart-box"><canvas id="scCostChart"></canvas></div>
          </div>
          <div class="card">
            <div class="card-header"><h3 class="card-title">Demand Fill Rate Across Scenarios (%)</h3></div>
            <div class="chart-box"><canvas id="scFillChart"></canvas></div>
          </div>
        </div>

        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">Comparative Scenario Summary Table</h3>
              <div class="card-subtitle">All figures computed live by the MILP solver and conventional (s, Q) baseline</div>
            </div>
            <span class="pill pill-blue">${summary.length} Scenario(s) Evaluated</span>
          </div>
          <div class="table-wrap">
            <table class="compact-table">
              <thead>
                <tr>
                  <th>Scenario</th>
                  <th>Status</th>
                  <th class="num">MILP Cost</th>
                  <th class="num">Baseline Cost</th>
                  <th class="num">MILP Savings</th>
                  <th class="num">MILP Fill Rate</th>
                  <th class="num">Unmet</th>
                  <th class="num">Budget Util</th>
                  <th>Binding</th>
                </tr>
              </thead>
              <tbody>
                ${summary
                  .map(
                    (r) => `
                  <tr>
                    <td><strong>${Fmt.esc(r.scenario_name)}</strong></td>
                    <td>${r.is_optimal ? '<span class="pill pill-success">OPT</span>' : `<span class="pill pill-warning">${Fmt.esc(r.solver_status)}</span>`}</td>
                    <td class="num">${Fmt.ngn(r.optimized_total_cost, 0)}</td>
                    <td class="num">${Fmt.ngn(r.baseline_total_cost, 0)}</td>
                    <td class="num" style="color:var(--emerald-700);font-weight:600;">${Fmt.ngn(r.cost_savings_vs_baseline, 0)}</td>
                    <td class="num">${Fmt.pct(r.optimized_fill_rate_pct, 2)}</td>
                    <td class="num">${Fmt.int(r.optimized_unmet_units)}</td>
                    <td class="num">${Fmt.pct(r.optimized_budget_utilization_pct, 1)}</td>
                    <td>${(r.binding_constraints || []).length ? r.binding_constraints.map((b) => `<span class="bind-badge">${Fmt.esc(b)}</span>`).join("") : '<span class="bind-badge bind-badge-none">None</span>'}</td>
                  </tr>`
                  )
                  .join("")}
              </tbody>
            </table>
          </div>
        </div>

        ${
          sbs?.sku_quantity_matrix?.length
            ? `
        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">Side-by-Side Optimal Order Quantity Matrix (SKU &times; Scenario)</h3>
              <div class="card-subtitle">Directly compares total recommended integer purchase quantities across all evaluated scenarios</div>
            </div>
          </div>
          <div class="table-wrap">
            <table class="compact-table">
              <thead>
                <tr>
                  <th>Product</th>
                  ${summary.map((s) => `<th class="num">${Fmt.esc(s.scenario_name.replace(/^Scenario \d+\s*(\([^)]+\))?:\s*/, "").slice(0, 22))}</th>`).join("")}
                </tr>
              </thead>
              <tbody>
                ${sbs.sku_quantity_matrix
                  .map(
                    (row) => `<tr>
                      <td><strong>${Fmt.esc(row.product_name)}</strong> <span class="mono" style="color:var(--text-muted);">${Fmt.esc(row.product_id)}</span></td>
                      ${summary.map((s) => `<td class="num"><strong>${Fmt.int(row.quantities[s.scenario_id] ?? 0)}</strong></td>`).join("")}
                    </tr>`
                  )
                  .join("")}
              </tbody>
            </table>
          </div>
        </div>`
            : ""
        }

        ${scenarios
          .map((sc) => {
            const orig = sc.original_assumptions;
            const mod = sc.modified_assumptions;
            const rop = sc.rop_safety_stock_analysis;
            const prio = sc.purchasing_priority_analysis || [];
            return `
            <div class="card">
              <div class="card-header">
                <div>
                  <h3 class="card-title">${Fmt.esc(sc.scenario_name)}</h3>
                  <div class="card-subtitle">${Fmt.esc(sc.description)}</div>
                </div>
                <div style="display:flex;gap:8px;flex-wrap:wrap;">
                  ${Fmt.solverBadge(sc.optimized.solver)}
                  ${Fmt.verifyBadge(sc.optimized.verification)}
                </div>
              </div>
              <div class="callout callout-info">${Fmt.esc(sc.interpretation)}</div>

              <div class="grid-2" style="margin-bottom:12px;">
                <div style="font-size:12.5px;">
                  <strong>Original vs Modified Assumptions:</strong>
                  <ul style="margin:6px 0 0 18px;">
                    <li>Total Forecast Demand: ${Fmt.int(orig.total_forecast_demand_units)} &rarr; <strong>${Fmt.int(mod.total_forecast_demand_units)} units</strong></li>
                    <li>Total Budget: ${Fmt.ngn(orig.total_budget_ngn, 0)} &rarr; <strong>${Fmt.ngn(mod.total_budget_ngn, 0)}</strong></li>
                    <li>Mean Lead Time: ${Fmt.num(orig.mean_lead_time_days, 2)}d &rarr; <strong>${Fmt.num(mod.mean_lead_time_days, 2)}d</strong></li>
                    <li>Mean Supplier Max Cap: ${Fmt.num(orig.mean_max_supplier_qty, 0)}u &rarr; <strong>${Fmt.num(mod.mean_max_supplier_qty, 0)}u</strong></li>
                  </ul>
                </div>
                <div style="font-size:12.5px;">
                  <strong>Safety Stock &amp; Reorder Point Impact:</strong>
                  <ul style="margin:6px 0 0 18px;">
                    <li>Aggregate Safety Stock Delta: <strong>${rop.total_safety_stock_delta_units >= 0 ? "+" : ""}${Fmt.num(rop.total_safety_stock_delta_units, 2)} units</strong></li>
                    <li>Additional Buffer Capital Needed: <strong>${Fmt.signedNgn(rop.total_safety_stock_capital_delta_ngn)}</strong></li>
                    ${
                      rop.safety_buffered_milp_comparison
                        ? `<li>Supplementary Safety-Buffered MILP: Status <strong>${Fmt.esc(rop.safety_buffered_milp_comparison.solver_status)}</strong>${
                            rop.safety_buffered_milp_comparison.total_inventory_cost != null
                              ? `, Cost ${Fmt.ngn(rop.safety_buffered_milp_comparison.total_inventory_cost, 0)}, Fill Rate ${Fmt.pct(rop.safety_buffered_milp_comparison.fill_rate_pct, 2)}`
                              : ""
                          }</li>`
                        : ""
                    }
                  </ul>
                </div>
              </div>

              ${
                prio.length
                  ? `
              <details>
                <summary style="cursor:pointer;font-weight:600;font-size:13px;color:var(--navy-900);">
                  Inspect SKU Purchasing Priority &amp; Recalculated ROP/Safety Stock Details
                </summary>
                <div class="table-wrap" style="margin-top:10px;">
                  <table class="compact-table">
                    <thead>
                      <tr><th>Priority</th><th>Product</th><th class="num">Scenario Demand</th><th class="num">MILP Purchased</th><th class="num">&Delta; vs Normal</th><th class="num">Unmet</th><th class="num">Fill Rate</th><th class="num">(p-c)/c</th></tr>
                    </thead>
                    <tbody>
                      ${prio
                        .map(
                          (r) => `<tr>
                            <td class="mono">#${r.priority_rank}</td>
                            <td><strong>${Fmt.esc(r.product_name)}</strong></td>
                            <td class="num">${Fmt.int(r.scenario_demand_units)}</td>
                            <td class="num">${Fmt.int(r.scenario_purchased_units)}</td>
                            <td class="num">${r.quantity_change_vs_normal >= 0 ? "+" : ""}${Fmt.int(r.quantity_change_vs_normal)}</td>
                            <td class="num">${Fmt.int(r.unmet_demand_units)}</td>
                            <td class="num">${Fmt.pct(r.fill_rate_pct, 1)}</td>
                            <td class="num">${Fmt.num(r.net_shortage_saving_per_ngn, 3)}</td>
                          </tr>`
                        )
                        .join("")}
                    </tbody>
                  </table>
                </div>
              </details>`
                  : ""
              }
            </div>`;
          })
          .join("")}
      `;

      const shortLabels = summary.map((r) => r.scenario_name.replace(/^Scenario \d+\s*(\([^)]+\))?:\s*/, ""));
      Charts.render("scCostChart", {
        type: "bar",
        data: {
          labels: shortLabels,
          datasets: [
            { label: "Optimized (MILP)", data: summary.map((r) => r.optimized_total_cost), backgroundColor: Charts.PALETTE.navy },
            { label: "Baseline (s, Q)", data: summary.map((r) => r.baseline_total_cost), backgroundColor: Charts.PALETTE.sky },
          ],
        },
        options: { scales: { y: { beginAtZero: true } } },
      });

      Charts.render("scFillChart", {
        type: "bar",
        data: {
          labels: shortLabels,
          datasets: [
            { label: "MILP Fill Rate (%)", data: summary.map((r) => r.optimized_fill_rate_pct), backgroundColor: Charts.PALETTE.teal },
            { label: "Baseline Fill Rate (%)", data: summary.map((r) => r.baseline_fill_rate_pct), backgroundColor: Charts.PALETTE.amber },
          ],
        },
        options: { scales: { y: { beginAtZero: true, max: 105 } } },
      });
    }

    async function runDefaults() {
      const keys = Array.from(document.querySelectorAll(".sc-key:checked")).map((x) => x.value);
      if (!keys.length) {
        app.toast("Select at least one predefined scenario.", "error");
        return;
      }
      document.getElementById("scenariosOutputArea").innerHTML = `<div class="loading-state">Solving ${keys.length} predefined scenario(s) through live HiGHS MILP...</div>`;
      try {
        const resp = await API.runScenarios({
          scenario_keys: keys,
          service_level: defaultAlpha,
        });
        app.state.lastScenarios = resp.results;
        renderScenarioResults(resp.results);
      } catch (err) {
        document.getElementById("scenariosOutputArea").innerHTML = `<div class="callout callout-danger">${Fmt.esc(err.message)}</div>`;
      }
    }

    document.getElementById("scSelectCoreBtn").addEventListener("click", () => {
      document.querySelectorAll(".sc-key").forEach((el) => (el.checked = core5Keys.has(el.value)));
    });
    document.getElementById("scSelectAllBtn").addEventListener("click", () => {
      document.querySelectorAll(".sc-key").forEach((el) => (el.checked = true));
    });
    document.getElementById("scClearAllBtn").addEventListener("click", () => {
      document.querySelectorAll(".sc-key").forEach((el) => (el.checked = false));
    });
    document.getElementById("runDefaultScenariosBtn").addEventListener("click", runDefaults);

    document.getElementById("compareSelectedScenariosBtn").addEventListener("click", async () => {
      const predefined_keys = Array.from(document.querySelectorAll(".sc-key:checked")).map((x) => x.value);
      const saved_scenario_ids = Array.from(document.querySelectorAll(".sc-saved-chk:checked")).map((x) => x.value);
      if (!predefined_keys.length && !saved_scenario_ids.length) {
        app.toast("Check at least one predefined or saved scenario to compare.", "error");
        return;
      }
      document.getElementById("scenariosOutputArea").innerHTML = `<div class="loading-state">Comparing ${predefined_keys.length + saved_scenario_ids.length} selected scenarios side-by-side...</div>`;
      try {
        const resp = await API.compareScenarios({ predefined_keys, saved_scenario_ids, service_level: defaultAlpha });
        app.state.lastScenarios = resp.results;
        renderScenarioResults(resp.results);
      } catch (err) {
        document.getElementById("scenariosOutputArea").innerHTML = `<div class="callout callout-danger">${Fmt.esc(err.message)}</div>`;
      }
    });

    document.getElementById("csRestoreBtn").addEventListener("click", () => {
      populateCustomForm({
        name: "Original Workspace Assumptions",
        description: "Restored unmodified 1.00x baseline parameters.",
        params: {
          demand_multiplier: 1.0,
          budget_multiplier: 1.0,
          lead_time_multiplier: 1.0,
          holding_cost_multiplier: 1.0,
          unit_cost_multiplier: 1.0,
          ordering_cost_multiplier: 1.0,
          shortage_penalty_multiplier: 1.0,
          storage_multiplier: 1.0,
          supplier_capacity_multiplier: 1.0,
          seasonal_multipliers: null,
          service_level: defaultAlpha,
        },
      });
      app.toast("Restored original 1.00x baseline assumptions.", "info");
    });

    document.getElementById("csSaveBtn").addEventListener("click", async () => {
      try {
        const payload = readCustomFormParams();
        const resp = await API.saveCustomScenario(payload);
        savedList = resp.results.saved_scenarios || [];
        renderSavedLibrary();
        app.toast(`Saved custom scenario "${payload.name}".`, "success");
      } catch (err) {
        app.toast(err.message, "error");
      }
    });

    document.getElementById("customScenarioForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const p = readCustomFormParams();
      document.getElementById("scenariosOutputArea").innerHTML = `<div class="loading-state">Solving "${Fmt.esc(p.name)}" vs Normal Operations reference...</div>`;
      try {
        const resp = await API.runScenarios({
          service_level: defaultAlpha,
          custom_scenario: {
            scenario_name: p.name,
            description: p.description,
            demand_multiplier: p.demand_multiplier,
            budget_multiplier: p.budget_multiplier,
            lead_time_multiplier: p.lead_time_multiplier,
            holding_cost_multiplier: p.holding_cost_multiplier,
            unit_cost_multiplier: p.unit_cost_multiplier,
            ordering_cost_multiplier: p.ordering_cost_multiplier,
            shortage_penalty_multiplier: p.shortage_penalty_multiplier,
            storage_multiplier: p.storage_multiplier,
            supplier_capacity_multiplier: p.supplier_capacity_multiplier,
            seasonal_multipliers: p.seasonal_multipliers,
            service_level: p.service_level,
          },
        });
        app.state.lastScenarios = resp.results;
        renderScenarioResults(resp.results);
      } catch (err) {
        document.getElementById("scenariosOutputArea").innerHTML = `<div class="callout callout-danger">${Fmt.esc(err.message)}</div>`;
      }
    });

    renderSavedLibrary();
    if (app.state.lastScenarios) {
      renderScenarioResults(app.state.lastScenarios);
    } else {
      await runDefaults();
    }
  }

  /* =========================================================================
   * PAGE H (MODULE 10): SENSITIVITY ANALYSIS (11 PARAMS, TORNADO & 2-WAY GRID)
   * ========================================================================= */
  async function renderSensitivity(container, app) {
    const paramOpts = [
      ["budget", "Purchasing Budget (B[t])"],
      ["demand", "Customer Demand (d[i,t])"],
      ["purchase_price", "Purchase Prices (c[i])"],
      ["holding_cost", "Holding Costs (h[i], H[i])"],
      ["ordering_cost", "Fixed Ordering Costs (K[i])"],
      ["shortage_penalty", "Shortage Penalties (p[i])"],
      ["storage_capacity", "Storage Capacity (W[t])"],
      ["supplier_capacity", "Supplier Capacity (M[i])"],
      ["lead_time", "Supplier Lead Time (L[i])"],
      ["demand_variability", "Demand Variability (sigma_d)"],
      ["service_level", "Cycle Service-Level Target (alpha)"],
    ];
    let activeTab = "oat";

    container.innerHTML = `
      <div class="tab-bar" id="sensTabBar">
        <button type="button" class="tab-btn active" data-sens-tab="oat">One-Variable-at-a-Time (11 Params)</button>
        <button type="button" class="tab-btn" data-sens-tab="tornado">Tornado Impact Ranking</button>
        <button type="button" class="tab-btn" data-sens-tab="twoway">2-Variable Multi-Parameter Grid</button>
      </div>
      <div id="sensTabHost"></div>
    `;

    function bindSensTabs() {
      container.querySelectorAll("[data-sens-tab]").forEach((btn) => {
        btn.addEventListener("click", () => {
          activeTab = btn.getAttribute("data-sens-tab");
          container.querySelectorAll("[data-sens-tab]").forEach((b) => b.classList.toggle("active", b === btn));
          renderSensTab();
        });
      });
    }

    async function renderOatTab(host) {
      host.innerHTML = `
        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">One-Variable-at-a-Time Sensitivity Controls (All 11 Parameters)</h3>
              <div class="card-subtitle">Sweep any of 11 model parameters via live MILP solves, inspect binding-constraint transitions, and track per-SKU decision shifts</div>
            </div>
          </div>
          <div class="form-row">
            <label class="field" style="min-width:250px;flex:1;">
              <span>Parameter to Sweep</span>
              <select id="sensParamSelect">
                ${paramOpts.map(([k, lbl]) => `<option value="${k}">${lbl}</option>`).join("")}
              </select>
            </label>
            <label class="field" style="min-width:240px;flex:1;">
              <span>Custom Grid Levels (comma-separated, optional)</span>
              <input type="text" id="sensLevelsInput" placeholder="Default grid (e.g. 0.7, 0.85, 1.0, 1.15)" />
            </label>
            <button class="btn btn-primary" id="sensRunBtn">Run OAT Sweep</button>
            <button class="btn btn-outline" id="sensMultiBtn">Multi-Parameter Span</button>
          </div>
        </div>
        <div id="sensOutputArea"><div class="loading-state">Loading sensitivity sweep...</div></div>
      `;

      function renderOatOutput(res) {
        const out = document.getElementById("sensOutputArea");
        const pts = res.points || [];
        const thresholds = res.verified_decision_thresholds || [];
        const skuMap = Object.fromEntries((app.state.workspace?.products || []).map((p) => [p.product_id, p.product_name]));

        out.innerHTML = `
          ${res.model_scope_note ? `<div class="callout callout-warning">${Fmt.esc(res.model_scope_note)}</div>` : ""}

          <div class="grid-2">
            <div class="card">
              <div class="card-header"><h3 class="card-title">Cost-Response Curve vs ${Fmt.esc(res.parameter_label)}</h3></div>
              <div class="chart-box"><canvas id="sensCostChart"></canvas></div>
            </div>
            <div class="card">
              <div class="card-header"><h3 class="card-title">Budget-Response Curve (Spend vs Remaining Capital)</h3></div>
              <div class="chart-box"><canvas id="sensBudgetChart"></canvas></div>
            </div>
          </div>

          <div class="grid-2">
            <div class="card">
              <div class="card-header"><h3 class="card-title">Fill Rate &amp; Resource Utilization (%)</h3></div>
              <div class="chart-box chart-box-sm"><canvas id="sensServiceChart"></canvas></div>
            </div>
            <div class="card">
              <div class="card-header"><h3 class="card-title">Optimal Quantity Response Curves per SKU</h3></div>
              <div class="chart-box chart-box-sm"><canvas id="sensQtyChart"></canvas></div>
            </div>
          </div>

          <div class="card">
            <div class="card-header">
              <div>
                <h3 class="card-title">Verified Decision Thresholds &amp; Recommendation-Change Analysis</h3>
                <div class="card-subtitle">Calculated transitions in order schedules y[i,t], active binding constraints, and per-SKU purchase shifts</div>
              </div>
              <span class="pill pill-blue">${thresholds.length} Verified Transition(s)</span>
            </div>
            ${
              thresholds.length
                ? `<ul class="step-list">${thresholds
                    .map((th) => {
                      const deltaStr = Object.entries(th.per_sku_quantity_deltas || {})
                        .map(([pid, dq]) => `${skuMap[pid] || pid}: ${dq >= 0 ? "+" : ""}${Fmt.int(dq)}u`)
                        .join(" | ");
                      return `
                      <li>
                        <strong>${Fmt.esc(th.from_label)} &rarr; ${Fmt.esc(th.to_label)}:</strong>
                        ${th.verified_changes.map((c) => Fmt.esc(c)).join(" ")}
                        ${deltaStr ? `<div class="mono" style="font-size:11.5px;color:var(--blue-600);margin-top:3px;">SKU Order Shifts: ${Fmt.esc(deltaStr)}</div>` : ""}
                      </li>`;
                    })
                    .join("")}</ul>`
                : `<p style="color:var(--text-secondary);">No material decision-structure transitions occurred across the tested grid range.</p>`
            }
          </div>

          <div class="card">
            <div class="card-header"><h3 class="card-title">Sensitivity Table &amp; Binding Constraints &mdash; ${Fmt.esc(res.parameter_label)}</h3></div>
            <div class="table-wrap">
              <table class="compact-table">
                <thead>
                  <tr>
                    <th>Level</th>
                    <th>Status</th>
                    <th class="num">Total Cost</th>
                    <th class="num">Shortage</th>
                    <th class="num">Purchased</th>
                    <th class="num">Fill Rate</th>
                    <th class="num">Budget %</th>
                    <th class="num">Rem. Cap</th>
                    <th>Binding Constraints</th>
                  </tr>
                </thead>
                <tbody>
                  ${pts
                    .map(
                      (p) => `<tr>
                        <td class="mono"><strong>${Fmt.esc(p.level_label)}</strong></td>
                        <td>${p.is_optimal ? '<span class="pill pill-success">OPT</span>' : `<span class="pill pill-warning">${Fmt.esc(p.solver_status)}</span>`}</td>
                        <td class="num">${Fmt.ngn(p.total_inventory_cost, 0)}</td>
                        <td class="num">${Fmt.ngn(p.shortage_cost, 0)}</td>
                        <td class="num">${Fmt.int(p.total_purchased_units)}</td>
                        <td class="num">${Fmt.pct(p.fill_rate_pct, 2)}</td>
                        <td class="num">${Fmt.pct(p.budget_utilization_pct, 1)}</td>
                        <td class="num">${Fmt.ngn(p.remaining_budget_ngn, 0)}</td>
                        <td>${(p.binding_constraints || []).length ? p.binding_constraints.map((b) => `<span class="bind-badge">${Fmt.esc(b)}</span>`).join("") : '<span class="bind-badge bind-badge-none">None</span>'}</td>
                      </tr>`
                    )
                    .join("")}
                </tbody>
              </table>
            </div>
          </div>
        `;

        const labels = pts.map((p) => p.level_label);
        Charts.render("sensCostChart", {
          type: "line",
          data: {
            labels,
            datasets: [
              { label: "MILP Total Cost (NGN)", data: pts.map((p) => p.total_inventory_cost), borderColor: Charts.PALETTE.navy, borderWidth: 2.5, tension: 0.2 },
              { label: "Baseline Cost (NGN)", data: pts.map((p) => p.baseline_total_cost), borderColor: Charts.PALETTE.sky, borderDash: [5, 4], tension: 0.2 },
              { label: "Shortage Penalty (NGN)", data: pts.map((p) => p.shortage_cost), borderColor: Charts.PALETTE.crimson, tension: 0.2 },
            ],
          },
          options: { scales: { y: { beginAtZero: true } } },
        });

        Charts.render("sensBudgetChart", {
          type: "line",
          data: {
            labels,
            datasets: [
              { label: "Purchase Expenditure (NGN)", data: pts.map((p) => p.purchase_expenditure), borderColor: Charts.PALETTE.navy, backgroundColor: "rgba(12,30,66,0.08)", fill: true, borderWidth: 2.5, tension: 0.2 },
              { label: "Remaining Capital (NGN)", data: pts.map((p) => p.remaining_budget_ngn), borderColor: Charts.PALETTE.teal, borderDash: [5, 4], tension: 0.2 },
            ],
          },
          options: { scales: { y: { beginAtZero: true } } },
        });

        Charts.render("sensServiceChart", {
          type: "line",
          data: {
            labels,
            datasets: [
              { label: "MILP Fill Rate (%)", data: pts.map((p) => p.fill_rate_pct), borderColor: Charts.PALETTE.teal, borderWidth: 2.5, tension: 0.2 },
              { label: "Budget Util (%)", data: pts.map((p) => p.budget_utilization_pct), borderColor: Charts.PALETTE.blue, tension: 0.2 },
              { label: "Peak Storage Util (%)", data: pts.map((p) => p.storage_utilization_pct), borderColor: Charts.PALETTE.amber, borderDash: [4, 4], tension: 0.2 },
            ],
          },
          options: { scales: { y: { beginAtZero: true, max: 105 } } },
        });

        const skuIds = Object.keys(pts[0]?.per_product_purchased_units || {});
        if (skuIds.length) {
          Charts.render("sensQtyChart", {
            type: "line",
            data: {
              labels,
              datasets: skuIds.map((pid, idx) => ({
                label: skuMap[pid] || pid,
                data: pts.map((p) => p.per_product_purchased_units?.[pid] ?? 0),
                borderColor: Charts.SERIES_COLORS[idx % Charts.SERIES_COLORS.length],
                tension: 0.2,
              })),
            },
            options: { scales: { y: { beginAtZero: true } } },
          });
        }
      }

      async function runOat() {
        const parameter = document.getElementById("sensParamSelect").value;
        const rawLevels = document.getElementById("sensLevelsInput").value.trim();
        let levels = null;
        if (rawLevels) {
          levels = rawLevels.split(",").map((x) => Number(x.trim())).filter((x) => Number.isFinite(x));
        }
        document.getElementById("sensOutputArea").innerHTML = `<div class="loading-state">Running live MILP sensitivity sweep for ${Fmt.esc(parameter)}...</div>`;
        try {
          const resp = await API.runSensitivity({
            parameter,
            levels,
            service_level: app.state.workspace.service_level || 0.95,
            include_baseline: true,
          });
          app.state.lastSensitivity = resp.results;
          renderOatOutput(resp.results);
        } catch (err) {
          document.getElementById("sensOutputArea").innerHTML = `<div class="callout callout-danger">${Fmt.esc(err.message)}</div>`;
        }
      }

      document.getElementById("sensRunBtn").addEventListener("click", runOat);
      document.getElementById("sensMultiBtn").addEventListener("click", async () => {
        document.getElementById("sensOutputArea").innerHTML = `<div class="loading-state">Running multi-parameter sensitivity comparison...</div>`;
        try {
          const resp = await API.runSensitivity({
            parameter: "budget",
            multi_parameters: ["demand", "budget", "purchase_price", "holding_cost", "shortage_penalty", "storage_capacity", "supplier_capacity"],
            service_level: app.state.workspace.service_level || 0.95,
          });
          const summary = resp.results.summary || [];
          document.getElementById("sensOutputArea").innerHTML = `
            <div class="card">
              <div class="card-header"><h3 class="card-title">Multi-Parameter Sensitivity Span Comparison</h3></div>
              <div class="chart-box chart-box-sm" style="margin-bottom:14px;"><canvas id="sensMultiChart"></canvas></div>
              <div class="table-wrap">
                <table class="compact-table">
                  <thead><tr><th>Parameter</th><th class="num">Min Cost</th><th class="num">Max Cost</th><th class="num">Total Cost Span</th><th class="num">Fill Rate Range</th><th class="num">Thresholds</th></tr></thead>
                  <tbody>
                    ${summary
                      .map(
                        (s) => `<tr>
                          <td><strong>${Fmt.esc(s.parameter_label)}</strong></td>
                          <td class="num">${Fmt.ngn(s.min_total_cost, 0)}</td>
                          <td class="num">${Fmt.ngn(s.max_total_cost, 0)}</td>
                          <td class="num"><strong>${Fmt.ngn(s.cost_span_ngn, 0)}</strong></td>
                          <td class="num">${Fmt.pct(s.min_fill_rate_pct, 1)} &ndash; ${Fmt.pct(s.max_fill_rate_pct, 1)}</td>
                          <td class="num">${s.verified_thresholds_count}</td>
                        </tr>`
                      )
                      .join("")}
                  </tbody>
                </table>
              </div>
            </div>`;
          Charts.render("sensMultiChart", {
            type: "bar",
            data: {
              labels: summary.map((s) => s.parameter_label),
              datasets: [{ label: "Total Cost Swing (NGN)", data: summary.map((s) => s.cost_span_ngn), backgroundColor: Charts.PALETTE.navy }],
            },
            options: { indexAxis: "y", scales: { x: { beginAtZero: true } } },
          });
        } catch (err) {
          document.getElementById("sensOutputArea").innerHTML = `<div class="callout callout-danger">${Fmt.esc(err.message)}</div>`;
        }
      });

      if (app.state.lastSensitivity && app.state.lastSensitivity.points) {
        renderOatOutput(app.state.lastSensitivity);
      } else {
        await runOat();
      }
    }

    async function renderTornadoTab(host) {
      host.innerHTML = `
        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">Tornado Chart: Highest-Impact Assumption Ranking</h3>
              <div class="card-subtitle">Perturbs every MILP parameter symmetrically by &minus;&delta;% and +&delta;% to rank which assumptions drive the largest cost &amp; service swings</div>
            </div>
          </div>
          <div class="form-row">
            <label class="field" style="width:220px;">
              <span>Symmetric Perturbation (&plusmn;%)</span>
              <select id="torPctSelect">
                <option value="0.10">&plusmn;10%</option>
                <option value="0.15">&plusmn;15%</option>
                <option value="0.20" selected>&plusmn;20% (Recommended)</option>
                <option value="0.25">&plusmn;25%</option>
                <option value="0.30">&plusmn;30%</option>
              </select>
            </label>
            <button type="button" class="btn btn-primary" id="torRunBtn">Run Tornado Impact Analysis</button>
          </div>
        </div>
        <div id="torOutputArea"><div class="loading-state">Computing live Tornado perturbation ranking across all 8 MILP parameters + 3 risk parameters...</div></div>
      `;

      async function runTor() {
        const pct = Number(document.getElementById("torPctSelect").value);
        const out = document.getElementById("torOutputArea");
        out.innerHTML = `<div class="loading-state">Solving &minus;${(pct * 100).toFixed(0)}% and +${(pct * 100).toFixed(0)}% HiGHS MILP pairs across all parameters...</div>`;
        try {
          const resp = await API.runTornado({
            perturbation_pct: pct,
            service_level: app.state.workspace.service_level || 0.95,
          });
          const d = resp.results;
          const bars = d.bars || [];
          const abars = d.analytical_risk_bars || [];

          out.innerHTML = `
            <div class="callout callout-success"><strong>Highest-Impact Driver:</strong> ${Fmt.esc(d.explanation)}</div>

            <div class="card">
              <div class="card-header">
                <div>
                  <h3 class="card-title">Tornado Chart &mdash; Total Cost Change (&Delta; NGN from Baseline ${Fmt.ngn(d.base_total_cost_ngn, 0)})</h3>
                  <div class="card-subtitle">Sorted descending by total cost swing across &minus;${(pct * 100).toFixed(0)}% (Blue) and +${(pct * 100).toFixed(0)}% (Navy/Crimson)</div>
                </div>
              </div>
              <div class="chart-box"><canvas id="tornadoBarChart"></canvas></div>
            </div>

            <div class="card">
              <div class="card-header"><h3 class="card-title">Ranked MILP Assumption Impact Table</h3></div>
              <div class="table-wrap">
                <table class="compact-table">
                  <thead>
                    <tr>
                      <th>Rank</th>
                      <th>Assumption</th>
                      <th class="num">${bars[0]?.low_label || "-20%"} Cost (&Delta;)</th>
                      <th class="num">${bars[0]?.high_label || "+20%"} Cost (&Delta;)</th>
                      <th class="num">Total Cost Swing</th>
                      <th class="num">Fill Rate Swing</th>
                      <th>Binding Shifts</th>
                    </tr>
                  </thead>
                  <tbody>
                    ${bars
                      .map(
                        (b) => `<tr>
                          <td class="mono"><strong>#${b.impact_rank}</strong></td>
                          <td><strong>${Fmt.esc(b.parameter_label)}</strong></td>
                          <td class="num">${Fmt.ngn(b.low_cost_ngn, 0)} <span style="font-size:11px;color:var(--text-muted);">(${Fmt.signedNgn(b.delta_low_ngn)})</span></td>
                          <td class="num">${Fmt.ngn(b.high_cost_ngn, 0)} <span style="font-size:11px;color:var(--text-muted);">(${Fmt.signedNgn(b.delta_high_ngn)})</span></td>
                          <td class="num"><strong>${Fmt.ngn(b.cost_swing_ngn, 0)}</strong></td>
                          <td class="num">${Fmt.num(b.fill_rate_swing_pp, 2)} pp</td>
                          <td style="font-size:11px;">${(b.low_binding || []).join(",") || "None"} &rarr; ${(b.high_binding || []).join(",") || "None"}</td>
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
                  <h3 class="card-title">Analytical Risk &amp; Buffer Drivers (Safety Stock &amp; Baseline Policy Impact)</h3>
                  <div class="card-subtitle">Lead Time, Demand Variability, and Cycle Service Level directly govern Safety Stock buffers and Baseline (s, Q) costs</div>
                </div>
              </div>
              <div class="table-wrap">
                <table class="compact-table">
                  <thead><tr><th>Risk Parameter</th><th>Range</th><th class="num">Low SS (u)</th><th class="num">High SS (u)</th><th class="num">SS Swing (u)</th><th class="num">Base Cost Low</th><th class="num">Base Cost High</th></tr></thead>
                  <tbody>
                    ${abars
                      .map(
                        (a) => `<tr>
                          <td><strong>${Fmt.esc(a.parameter_label)}</strong></td>
                          <td class="mono">${Fmt.esc(a.low_label)} &rarr; ${Fmt.esc(a.high_label)}</td>
                          <td class="num">${Fmt.num(a.low_safety_stock_units, 1)}</td>
                          <td class="num">${Fmt.num(a.high_safety_stock_units, 1)}</td>
                          <td class="num"><strong>${Fmt.num(a.safety_stock_swing_units, 1)} u</strong></td>
                          <td class="num">${Fmt.ngn(a.baseline_low_cost_ngn, 0)}</td>
                          <td class="num">${Fmt.ngn(a.baseline_high_cost_ngn, 0)}</td>
                        </tr>`
                      )
                      .join("")}
                  </tbody>
                </table>
              </div>
            </div>
          `;

          Charts.render("tornadoBarChart", {
            type: "bar",
            data: {
              labels: bars.map((b) => `#${b.impact_rank} ${b.parameter_label}`),
              datasets: [
                { label: `Cost Δ at ${bars[0]?.low_label || "-20%"}`, data: bars.map((b) => b.delta_low_ngn ?? 0), backgroundColor: Charts.PALETTE.blue },
                { label: `Cost Δ at ${bars[0]?.high_label || "+20%"}`, data: bars.map((b) => b.delta_high_ngn ?? 0), backgroundColor: Charts.PALETTE.crimson },
              ],
            },
            options: {
              indexAxis: "y",
              scales: {
                x: { title: { display: true, text: "Δ Total Inventory Cost vs Baseline (NGN)" } },
              },
            },
          });
        } catch (err) {
          out.innerHTML = `<div class="callout callout-danger">${Fmt.esc(err.message)}</div>`;
        }
      }

      document.getElementById("torRunBtn").addEventListener("click", runTor);
      await runTor();
    }

    async function renderTwoWayTab(host) {
      host.innerHTML = `
        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">2-Variable Multi-Parameter Sensitivity Grid (Param X &times; Param Y)</h3>
              <div class="card-subtitle">Evaluates joint stress combinations via live MILP solves to expose compounding operational risks</div>
            </div>
          </div>
          <div class="form-row">
            <label class="field" style="flex:1;min-width:200px;">
              <span>Column Parameter (X Axis)</span>
              <select id="twParamX">
                ${paramOpts.map(([k, lbl]) => `<option value="${k}" ${k === "budget" ? "selected" : ""}>${lbl}</option>`).join("")}
              </select>
            </label>
            <label class="field" style="flex:1;min-width:200px;">
              <span>Row Parameter (Y Axis)</span>
              <select id="twParamY">
                ${paramOpts.map(([k, lbl]) => `<option value="${k}" ${k === "demand" ? "selected" : ""}>${lbl}</option>`).join("")}
              </select>
            </label>
            <label class="field" style="width:180px;">
              <span>Grid Density</span>
              <select id="twGridSize">
                <option value="3" selected>3 &times; 3 (Fast: 9 solves)</option>
                <option value="5">5 &times; 5 (Detailed: 25 solves)</option>
              </select>
            </label>
            <button type="button" class="btn btn-primary" id="twRunBtn">Run 2-Variable Grid</button>
          </div>
        </div>
        <div id="twOutputArea"><div class="loading-state">Computing 2-variable Budget &times; Demand MILP interaction matrix...</div></div>
      `;

      async function runTw() {
        const px = document.getElementById("twParamX").value;
        const py = document.getElementById("twParamY").value;
        const sz = parseInt(document.getElementById("twGridSize").value, 10);
        const out = document.getElementById("twOutputArea");
        if (px === py) {
          out.innerHTML = `<div class="callout callout-warning">Choose two distinct parameters for X and Y axes.</div>`;
          return;
        }
        const gridFor = (p) =>
          p === "service_level"
            ? sz === 3
              ? [0.85, 0.95, 0.99]
              : [0.85, 0.90, 0.95, 0.98, 0.99]
            : sz === 3
            ? [0.80, 1.00, 1.20]
            : [0.80, 0.90, 1.00, 1.10, 1.20];

        out.innerHTML = `<div class="loading-state">Solving ${sz * sz} live MILP combinations for ${Fmt.esc(px)} &times; ${Fmt.esc(py)}...</div>`;
        try {
          const resp = await API.runTwoWaySensitivity({
            param_x: px,
            param_y: py,
            levels_x: gridFor(px),
            levels_y: gridFor(py),
            service_level: app.state.workspace.service_level || 0.95,
          });
          const d = resp.results;
          const allCosts = d.cells.map((c) => c.total_inventory_cost).filter((v) => v != null);
          const minC = Math.min(...allCosts);
          const maxC = Math.max(...allCosts);

          function heatColor(cost) {
            if (cost == null) return "background:#FEE2E2;color:#991B1B;";
            const ratio = maxC > minC ? (cost - minC) / (maxC - minC) : 0;
            if (ratio <= 0.33) return "background:#ECFDF5;color:#065F46;";
            if (ratio <= 0.66) return "background:#FFFBEB;color:#92400E;";
            return "background:#FEF2F2;color:#991B1B;";
          }

          out.innerHTML = `
            <div class="callout callout-info">${Fmt.esc(d.explanation)}</div>
            <div class="card">
              <div class="card-header">
                <div>
                  <h3 class="card-title">2-Variable Interaction Heatmap: ${Fmt.esc(d.param_y_label)} (Rows) &times; ${Fmt.esc(d.param_x_label)} (Columns)</h3>
                  <div class="card-subtitle">Each cell displays Optimal Total Cost (NGN), Fill Rate (%), and active Binding Constraints</div>
                </div>
              </div>
              <div class="table-wrap">
                <table class="compact-table">
                  <thead>
                    <tr>
                      <th>${Fmt.esc(d.param_y_label)} &darr; / ${Fmt.esc(d.param_x_label)} &rarr;</th>
                      ${d.labels_x.map((lx) => `<th class="num">${Fmt.esc(lx)}</th>`).join("")}
                    </tr>
                  </thead>
                  <tbody>
                    ${d.labels_y
                      .map(
                        (ly, rIdx) => `<tr>
                          <td><strong>${Fmt.esc(ly)}</strong></td>
                          ${d.labels_x
                            .map((_, cIdx) => {
                              const cost = d.cost_matrix[rIdx][cIdx];
                              const fr = d.fill_rate_matrix[rIdx][cIdx];
                              const binds = d.binding_matrix[rIdx][cIdx] || [];
                              return `<td class="heatmap-cell" style="${heatColor(cost)}">
                                <div><strong>${cost != null ? Fmt.ngn(cost, 0) : "INFEASIBLE"}</strong></div>
                                <div style="font-size:11px;">FR: ${fr != null ? Fmt.pct(fr, 1) : "—"}</div>
                                <div style="font-size:10px;opacity:0.85;">${binds.length ? binds.join(", ") : "Slack"}</div>
                              </td>`;
                            })
                            .join("")}
                        </tr>`
                      )
                      .join("")}
                  </tbody>
                </table>
              </div>
            </div>
          `;
        } catch (err) {
          out.innerHTML = `<div class="callout callout-danger">${Fmt.esc(err.message)}</div>`;
        }
      }

      document.getElementById("twRunBtn").addEventListener("click", runTw);
      await runTw();
    }

    async function renderSensTab() {
      Charts.destroyAll();
      const host = document.getElementById("sensTabHost");
      if (activeTab === "oat") await renderOatTab(host);
      else if (activeTab === "tornado") await renderTornadoTab(host);
      else await renderTwoWayTab(host);
    }

    bindSensTabs();
    await renderSensTab();
  }

  /* =========================================================================
   * PAGE I (MODULE 11): MONTE CARLO SIMULATION (DEMAND, LEAD-TIME & SCENARIO RISK)
   * ========================================================================= */
  async function renderMonteCarlo(container, app) {
    let histDisplayMode = "counts"; // "counts" | "prob_pct"
    container.innerHTML = `
      <div class="callout callout-info">
        <strong>Simulation vs. Model Uncertainty Disclosure:</strong> The MILP optimizes ONCE on deterministic forecast demand.
        Monte Carlo evaluates BOTH the forecast-planned MILP schedule and the conventional <code>(s, Q)</code> baseline on identical stochastic paths via <strong>Common Random Numbers (CRN)</strong>.
        <em>Simulation (aleatoric) uncertainty</em> shrinks as runs S grow (SE = s/&radic;S), whereas <em>model (epistemic) uncertainty</em> reflects formulation assumptions and is irreducible by adding runs.
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Monte Carlo Uncertainty Controls</h3>
            <div class="card-subtitle">Reproducible PCG64 Common Random Numbers across Demand, Supplier Lead-Time &amp; Macroeconomic Scenario Regimes</div>
          </div>
        </div>
        <div class="form-row" style="margin-bottom:10px;">
          <label class="field" style="width:155px;">
            <span>Simulations (10&ndash;10,000)</span>
            <input type="number" id="mcRuns" min="10" max="10000" step="10" value="1000" />
          </label>
          <label class="field" style="width:125px;">
            <span>Random Seed</span>
            <input type="number" id="mcSeed" min="0" step="1" value="42" />
          </label>
          <label class="field" style="min-width:220px;flex:1;">
            <span>Nonnegative Demand Distribution</span>
            <select id="mcDist">
              <option value="normal_truncated">Clipped Normal (Matches SKU &sigma;_d)</option>
              <option value="poisson">Poisson (Count Variance = Mean)</option>
              <option value="negative_binomial">Negative Binomial (Overdispersed Counts)</option>
            </select>
          </label>
          <label class="field" style="min-width:200px;">
            <span>Scenario Uncertainty Mode</span>
            <select id="mcScenarioMode">
              <option value="none">Fixed Baseline Regime (Demand Only)</option>
              <option value="regime_mix">Stochastic Regime Mix (Normal/Surge/Squeeze/Stress)</option>
            </select>
          </label>
        </div>
        <div style="display:flex;gap:14px;align-items:center;flex-wrap:wrap;">
          <label class="checkbox-chip">
            <input type="checkbox" id="mcLeadTimeUnc" />
            <span>Enable Supplier Lead-Time Delivery Slippage Uncertainty (&sigma;_L)</span>
          </label>
          <button class="btn btn-primary" id="mcRunBtn">Run Monte Carlo Evaluation</button>
        </div>
      </div>

      <div id="mcOutputArea"><div class="loading-state">Running 1,000-replication Common Random Numbers evaluation (seed=42)...</div></div>
    `;

    function renderMcOutput(res) {
      const out = document.getElementById("mcOutputArea");
      if (!res.feasible) {
        out.innerHTML = `<div class="callout callout-danger">${Fmt.esc(res.explanation)}</div>`;
        return;
      }
      const os = res.optimized_summary;
      const bs = res.baseline_summary;
      const pc = res.paired_comparison;
      const wc = res.worst_case_outcomes || { optimized: {}, baseline: {} };
      const ud = res.uncertainty_decomposition || {};

      const statRows = [
        ["Total Inventory Cost (NGN)", "total_inventory_cost", "ngn"],
        ["Purchase Expenditure (NGN)", "purchase_expenditure", "ngn"],
        ["Ordering Cost (NGN)", "ordering_cost", "ngn"],
        ["Holding Cost (NGN)", "holding_cost", "ngn"],
        ["Unmet-Demand Penalty (NGN)", "unmet_demand_cost", "ngn"],
        ["Average Stockout Units", "unmet_demand_units", "num"],
        ["Fill Rate (%)", "fill_rate_pct", "pct"],
        ["Stockout Frequency (% SKU-Periods)", "stockout_frequency_pct", "pct"],
        ["Budget Utilization (%)", "budget_utilization_pct", "pct"],
      ];

      const fmtV = (v, kind) => (v == null ? "N/A" : kind === "ngn" ? Fmt.ngn(v, 0) : kind === "pct" ? Fmt.pct(v, 2) : Fmt.num(v, 1));

      out.innerHTML = `
        <div class="kpi-grid">
          <div class="kpi-card accent-green">
            <div class="kpi-label">MILP Mean Cost (&plusmn;SE)</div>
            <div class="kpi-value">${Fmt.ngn(os.total_inventory_cost.mean, 0)}</div>
            <div class="kpi-foot">SE &plusmn;${Fmt.ngn(os.total_inventory_cost.se_mean, 0)} &bull; P5&ndash;P95: ${Fmt.ngn(os.total_inventory_cost.p5, 0)}&ndash;${Fmt.ngn(os.total_inventory_cost.p95, 0)}</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">Baseline Mean Cost</div>
            <div class="kpi-value">${Fmt.ngn(bs.total_inventory_cost.mean, 0)}</div>
            <div class="kpi-foot">MILP wins in <strong>${Fmt.num(pc.optimized_beats_baseline_cost_pct, 1)}%</strong> of CRN runs (${Fmt.signedNgn(pc.cost_savings_ngn.mean)})</div>
          </div>
          <div class="kpi-card accent-blue">
            <div class="kpi-label">Stockout Probability &amp; Fill Rate</div>
            <div class="kpi-value">${Fmt.pct(wc.optimized.stockout_probability_pct, 1)}</div>
            <div class="kpi-foot">Base Stockout Prob: ${Fmt.pct(wc.baseline.stockout_probability_pct, 1)} &bull; Fill: ${Fmt.pct(os.fill_rate_pct.mean, 2)} vs ${Fmt.pct(bs.fill_rate_pct.mean, 2)}</div>
          </div>
          <div class="kpi-card accent-red">
            <div class="kpi-label">Worst-Case Observed (MILP)</div>
            <div class="kpi-value">${Fmt.ngn(wc.optimized.worst_total_cost_ngn, 0)}</div>
            <div class="kpi-foot">CVaR 95%: ${Fmt.ngn(wc.optimized.cvar95_total_cost_ngn, 0)} &bull; Min Fill: ${Fmt.pct(wc.optimized.lowest_fill_rate_pct, 1)} &bull; Base Max: ${Fmt.ngn(wc.baseline.worst_total_cost_ngn, 0)}</div>
          </div>
        </div>

        <div class="grid-2">
          <div class="card">
            <div class="card-header"><h3 class="card-title">Simulation (Aleatoric) Uncertainty</h3><span class="pill pill-blue">Reducible via S</span></div>
            <p style="font-size:12.5px;color:var(--text-secondary);">${Fmt.esc(ud.simulation_uncertainty_aleatoric?.description || "")}</p>
            <ul class="step-list">
              <li><strong>MILP Mean Cost 95% MC Confidence Interval:</strong> ${Fmt.ngn(ud.simulation_uncertainty_aleatoric?.milp_cost_95_ci_ngn?.[0], 0)} &ndash; ${Fmt.ngn(ud.simulation_uncertainty_aleatoric?.milp_cost_95_ci_ngn?.[1], 0)}</li>
              <li><strong>Active Stochastic Sources:</strong> ${(ud.simulation_uncertainty_aleatoric?.sources_active || []).map((x) => Fmt.esc(x)).join(" &bull; ")}</li>
            </ul>
          </div>
          <div class="card">
            <div class="card-header"><h3 class="card-title">Mathematical Model (Epistemic) Uncertainty</h3><span class="pill pill-warning">Structural Scope</span></div>
            <p style="font-size:12.5px;color:var(--text-secondary);">${Fmt.esc(ud.model_uncertainty_epistemic?.description || "")}</p>
            <ul class="step-list">
              ${(ud.model_uncertainty_epistemic?.structural_assumptions || []).map((a) => `<li>${Fmt.esc(a)}</li>`).join("")}
            </ul>
          </div>
        </div>

        <div class="card" style="padding:12px 18px;display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px;">
          <div style="font-size:12.5px;color:var(--text-secondary);"><strong>Distribution Y-Axis Mode:</strong> Switch histograms between raw replication counts and normalized Probability Distribution (%).</div>
          <div style="display:flex;gap:6px;">
            <button type="button" class="tab-btn ${histDisplayMode === "counts" ? "active" : ""}" id="mcModeCounts">Frequency Histogram (Runs)</button>
            <button type="button" class="tab-btn ${histDisplayMode === "prob_pct" ? "active" : ""}" id="mcModeProb">Probability Distribution (%)</button>
          </div>
        </div>

        <div class="grid-2">
          <div class="card">
            <div class="card-header"><h3 class="card-title">Total Cost Histogram / Probability Distribution</h3></div>
            <div class="chart-box"><canvas id="mcCostHist"></canvas></div>
          </div>
          <div class="card">
            <div class="card-header"><h3 class="card-title">Realized Fill Rate Distribution (%)</h3></div>
            <div class="chart-box"><canvas id="mcFillHist"></canvas></div>
          </div>
        </div>

        <div class="grid-2">
          <div class="card">
            <div class="card-header">
              <div>
                <h3 class="card-title">Cumulative Distribution Curve (ECDF) &mdash; Total Cost</h3>
                <div class="card-subtitle">Read P(Total Cost &le; X) directly across MILP vs Baseline (leftward curve dominates!)</div>
              </div>
            </div>
            <div class="chart-box"><canvas id="mcEcdfChart"></canvas></div>
          </div>
          <div class="card">
            <div class="card-header">
              <div>
                <h3 class="card-title">Box Plot Summary (P5&ndash;P95 Range, IQR Q1&ndash;Q3 &amp; Median)</h3>
                <div class="card-subtitle">Visualizes spread, interquartile range, and tail risk for MILP vs Baseline Total Cost</div>
              </div>
            </div>
            <div class="chart-box"><canvas id="mcBoxChart"></canvas></div>
          </div>
        </div>

        <div class="grid-2">
          <div class="card">
            <div class="card-header"><h3 class="card-title">Budget Utilization Distribution (%)</h3></div>
            <div class="chart-box chart-box-sm"><canvas id="mcBudgetHist"></canvas></div>
          </div>
          <div class="card">
            <div class="card-header">
              <div>
                <h3 class="card-title">Scenario Uncertainty Comparison Chart (CRN Regimes)</h3>
                <div class="card-subtitle">Mean Total Cost across Demand, Surge (+25%), Budget Squeeze (&minus;20%), and Lead-Time Slippage</div>
              </div>
            </div>
            <div class="chart-box chart-box-sm"><canvas id="mcScenarioCompChart"></canvas></div>
          </div>
        </div>

        <div class="card">
          <div class="card-header"><h3 class="card-title">Statistical Distribution Summary (Mean, Std Dev, Median, Q1/Q3, P5, P95, Worst-Case)</h3></div>
          <div class="table-wrap">
            <table class="compact-table">
              <thead>
                <tr>
                  <th>Metric</th>
                  <th>Policy</th>
                  <th class="num">Mean</th>
                  <th class="num">Std Dev</th>
                  <th class="num">P5</th>
                  <th class="num">Q1 (P25)</th>
                  <th class="num">Median</th>
                  <th class="num">Q3 (P75)</th>
                  <th class="num">P95</th>
                  <th class="num">Worst / Max</th>
                </tr>
              </thead>
              <tbody>
                ${statRows
                  .map(([lbl, key, kind]) => {
                    const o = os[key];
                    const b = bs[key];
                    return `
                    <tr>
                      <td rowspan="2"><strong>${lbl}</strong></td>
                      <td><span class="pill pill-blue">MILP</span></td>
                      <td class="num">${fmtV(o.mean, kind)}</td>
                      <td class="num">${fmtV(o.std, kind)}</td>
                      <td class="num">${fmtV(o.p5, kind)}</td>
                      <td class="num">${fmtV(o.q1, kind)}</td>
                      <td class="num">${fmtV(o.median, kind)}</td>
                      <td class="num">${fmtV(o.q3, kind)}</td>
                      <td class="num">${fmtV(o.p95, kind)}</td>
                      <td class="num"><strong>${fmtV(kind === "pct" && key === "fill_rate_pct" ? o.min : o.max, kind)}</strong></td>
                    </tr>
                    <tr>
                      <td><span class="pill pill-neutral">Baseline</span></td>
                      <td class="num">${fmtV(b.mean, kind)}</td>
                      <td class="num">${fmtV(b.std, kind)}</td>
                      <td class="num">${fmtV(b.p5, kind)}</td>
                      <td class="num">${fmtV(b.q1, kind)}</td>
                      <td class="num">${fmtV(b.median, kind)}</td>
                      <td class="num">${fmtV(b.q3, kind)}</td>
                      <td class="num">${fmtV(b.p95, kind)}</td>
                      <td class="num"><strong>${fmtV(kind === "pct" && key === "fill_rate_pct" ? b.min : b.max, kind)}</strong></td>
                    </tr>`;
                  })
                  .join("")}
              </tbody>
            </table>
          </div>
        </div>
      `;

      document.getElementById("mcModeCounts").addEventListener("click", () => {
        histDisplayMode = "counts";
        renderMcOutput(res);
      });
      document.getElementById("mcModeProb").addEventListener("click", () => {
        histDisplayMode = "prob_pct";
        renderMcOutput(res);
      });

      const isProb = histDisplayMode === "prob_pct";
      const yAxisTitle = isProb ? "Probability (%)" : "Frequency (Runs)";

      const ch = res.distributions.total_cost_histogram;
      Charts.render("mcCostHist", {
        type: "bar",
        data: {
          labels: ch.bin_labels.map((l) => l.split(" - ")[0]),
          datasets: [
            { label: "MILP", data: isProb ? ch.optimized_prob_pct : ch.optimized_counts, backgroundColor: "rgba(12, 30, 66, 0.80)" },
            { label: "Baseline (s, Q)", data: isProb ? ch.baseline_prob_pct : ch.baseline_counts, backgroundColor: "rgba(14, 165, 233, 0.60)" },
          ],
        },
        options: { scales: { x: { title: { display: true, text: "Total Cost Bin (NGN)" } }, y: { beginAtZero: true, title: { display: true, text: yAxisTitle } } } },
      });

      const fh = res.distributions.fill_rate_histogram;
      Charts.render("mcFillHist", {
        type: "bar",
        data: {
          labels: fh.bin_labels.map((l) => l.split(" - ")[0] + "%"),
          datasets: [
            { label: "MILP Fill Rate", data: isProb ? fh.optimized_prob_pct : fh.optimized_counts, backgroundColor: "rgba(15, 118, 110, 0.80)" },
            { label: "Baseline Fill Rate", data: isProb ? fh.baseline_prob_pct : fh.baseline_counts, backgroundColor: "rgba(217, 119, 6, 0.60)" },
          ],
        },
        options: { scales: { x: { title: { display: true, text: "Fill Rate Bin (%)" } }, y: { beginAtZero: true, title: { display: true, text: yAxisTitle } } } },
      });

      const ec = res.distributions.ecdf_curves?.total_cost;
      if (ec) {
        Charts.render("mcEcdfChart", {
          type: "line",
          data: {
            datasets: [
              { label: "MILP CDF", data: ec.optimized.x.map((x, i) => ({ x, y: ec.optimized.cdf_pct[i] })), borderColor: Charts.PALETTE.navy, borderWidth: 2.5, tension: 0.15, pointRadius: 2 },
              { label: "Baseline CDF", data: ec.baseline.x.map((x, i) => ({ x, y: ec.baseline.cdf_pct[i] })), borderColor: Charts.PALETTE.crimson, borderDash: [5, 4], borderWidth: 2, tension: 0.15, pointRadius: 2 },
            ],
          },
          options: {
            scales: {
              x: { type: "linear", title: { display: true, text: "Total Inventory Cost (NGN)" } },
              y: { min: 0, max: 100, title: { display: true, text: "Cumulative Probability (%)" } },
            },
          },
        });
      }

      const bx = res.distributions.box_plots?.total_cost;
      if (bx) {
        Charts.render("mcBoxChart", {
          type: "bar",
          data: {
            labels: ["MILP Optimized", "Baseline (s, Q)"],
            datasets: [
              { label: "P5–P95 Tail Band", data: [[bx.optimized.p5, bx.optimized.p95], [bx.baseline.p5, bx.baseline.p95]], backgroundColor: "rgba(37, 99, 235, 0.22)", borderColor: Charts.PALETTE.blue, borderWidth: 1, barThickness: 28 },
              { label: "IQR (Q1–Q3 Box)", data: [[bx.optimized.q1, bx.optimized.q3], [bx.baseline.q1, bx.baseline.q3]], backgroundColor: "rgba(12, 30, 66, 0.78)", borderColor: Charts.PALETTE.navy, borderWidth: 1.5, barThickness: 46 },
              { type: "scatter", label: "Median (P50)", data: [{ x: "MILP Optimized", y: bx.optimized.median }, { x: "Baseline (s, Q)", y: bx.baseline.median }], backgroundColor: "#F59E0B", pointRadius: 7 },
              { type: "scatter", label: "Worst Observed (Max)", data: [{ x: "MILP Optimized", y: bx.optimized.max }, { x: "Baseline (s, Q)", y: bx.baseline.max }], backgroundColor: Charts.PALETTE.crimson, pointStyle: "triangle", pointRadius: 7 },
            ],
          },
          options: { scales: { y: { beginAtZero: false, title: { display: true, text: "Total Cost (NGN)" } } } },
        });
      }

      const bh = res.distributions.budget_utilization_histogram;
      if (bh && bh.bin_labels?.length) {
        Charts.render("mcBudgetHist", {
          type: "bar",
          data: {
            labels: bh.bin_labels.map((l) => l.split(" - ")[0] + "%"),
            datasets: [
              { label: "MILP Budget Util", data: isProb ? bh.optimized_prob_pct : bh.optimized_counts, backgroundColor: Charts.PALETTE.navy },
              { label: "Baseline Budget Util", data: isProb ? bh.baseline_prob_pct : bh.baseline_counts, backgroundColor: Charts.PALETTE.sky },
            ],
          },
          options: { scales: { y: { beginAtZero: true, title: { display: true, text: yAxisTitle } } } },
        });
      }

      const scBars = res.distributions.scenario_comparison || [];
      if (scBars.length) {
        Charts.render("mcScenarioCompChart", {
          type: "bar",
          data: {
            labels: scBars.map((s) => s.regime),
            datasets: [
              { label: "MILP Mean Cost", data: scBars.map((s) => s.opt_mean_cost), backgroundColor: Charts.PALETTE.navy },
              { label: "Baseline Mean Cost", data: scBars.map((s) => s.base_mean_cost), backgroundColor: Charts.PALETTE.sky },
              { label: "MILP P95 Tail Cost", data: scBars.map((s) => s.opt_p95_cost), backgroundColor: Charts.PALETTE.amber },
            ],
          },
          options: { scales: { y: { beginAtZero: true } } },
        });
      }
    }

    async function runMc() {
      const n_simulations = parseInt(document.getElementById("mcRuns").value, 10) || 1000;
      const seed = parseInt(document.getElementById("mcSeed").value, 10) || 42;
      const distribution = document.getElementById("mcDist").value;
      const enable_lead_time_uncertainty = document.getElementById("mcLeadTimeUnc").checked;
      const scenario_uncertainty_mode = document.getElementById("mcScenarioMode").value;
      document.getElementById("mcOutputArea").innerHTML = `<div class="loading-state">Running ${n_simulations.toLocaleString()} Common Random Numbers replications (seed=${seed})...</div>`;
      try {
        const resp = await API.runMonteCarlo({
          n_simulations,
          seed,
          distribution,
          enable_lead_time_uncertainty,
          scenario_uncertainty_mode,
          include_scenario_comparison: true,
          service_level: app.state.workspace.service_level || 0.95,
        });
        app.state.lastMonteCarlo = resp.results;
        renderMcOutput(resp.results);
      } catch (err) {
        document.getElementById("mcOutputArea").innerHTML = `<div class="callout callout-danger">${Fmt.esc(err.message)}</div>`;
      }
    }

    document.getElementById("mcRunBtn").addEventListener("click", runMc);

    if (app.state.lastMonteCarlo && app.state.lastMonteCarlo.uncertainty_decomposition) {
      renderMcOutput(app.state.lastMonteCarlo);
    } else {
      await runMc();
    }
  }

  /* =========================================================================
   * PAGE J (MODULE 15): MATHEMATICAL VALIDATION CENTER (19 AUDITS, 8-FIELD SCHEMA)
   * ========================================================================= */
  async function renderValidation(container, app) {
    container.innerHTML = `
      <div class="card" style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:12px;">
        <div>
          <h3 class="card-title">Module 15: Competition-Grade Mathematical Validation Center</h3>
          <div class="card-subtitle">Live verification of EOQ, ROP, Safety Stock, MILP Constraints, Bounds, Objective Recalculation, Infeasibility, Reproducibility &amp; Golden Regression. Badges are strictly pass-gated.</div>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <button class="btn btn-primary" id="runValSuiteBtn">Execute Live Validation Suite</button>
          <button class="btn btn-outline btn-sm" id="valDlJsonBtn" disabled>Download Audit JSON</button>
          <button class="btn btn-outline btn-sm" id="valDlCsvBtn" disabled>Download Audit CSV</button>
        </div>
      </div>
      <div id="valOutputArea"><div class="loading-state">Executing 19 live mathematical &amp; regression audits...</div></div>
    `;

    let lastValResult = null;

    function downloadBlob(filename, text, mime) {
      const b = new Blob([text], { type: mime });
      const u = URL.createObjectURL(b);
      const a = document.createElement("a");
      a.href = u;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(u), 1000);
    }

    async function executeValidation() {
      const out = document.getElementById("valOutputArea");
      out.innerHTML = `<div class="loading-state">Executing EOQ, Safety Stock, ROP, MILP invariants, bounds, objective recalculation, infeasibility, golden regression, and reproducibility audits...</div>`;
      try {
        const resp = await API.runValidation({
          service_level: app.state.workspace.service_level || 0.95,
          monte_carlo_check_runs: 100,
        });
        const v = resp.results;
        lastValResult = v;
        document.getElementById("valDlJsonBtn").disabled = false;
        document.getElementById("valDlCsvBtn").disabled = false;
        const ver = v.active_workspace_verification;
        const repro = v.reproducibility;

        out.innerHTML = `
          <div class="callout ${v.all_passed ? "callout-success" : "callout-danger"}" style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px;">
            <div>
              <strong>${v.all_passed ? "ALL MATHEMATICAL & REGRESSION VALIDATIONS PASSED" : "VALIDATION FAILURE DETECTED — BADGE WITHHELD"}</strong>
              <div>${Fmt.esc(resp.mathematical_explanation)}</div>
              <div class="mono" style="font-size:11.5px;margin-top:3px;">Model Version: ${Fmt.esc(v.model_version)} &bull; Timestamp (UTC): ${Fmt.esc(v.generated_at_utc)}</div>
            </div>
            <span class="pill ${v.all_passed ? "pill-success" : "pill-danger"}" style="font-size:13px;">
              ${v.passed_count} / ${v.total_checks} Tests Passed
            </span>
          </div>

          <div class="card">
            <div class="card-header">
              <div>
                <h3 class="card-title">Complete Competition Validation Audit Table (${v.total_checks} Live Checks)</h3>
                <div class="card-subtitle">Displays Test Name, Expected Result, Actual Result, Tolerance, Status, Explanation, Timestamp, and Model Version</div>
              </div>
            </div>
            <div class="table-wrap">
              <table class="compact-table">
                <thead>
                  <tr>
                    <th>ID / Test Name</th>
                    <th>Expected Result</th>
                    <th>Actual Result</th>
                    <th>Tolerance</th>
                    <th>Status</th>
                    <th>Explanation</th>
                    <th>Timestamp (UTC)</th>
                    <th>Model Version</th>
                  </tr>
                </thead>
                <tbody>
                  ${v.checks
                    .map(
                      (c) => `
                    <tr>
                      <td><div class="mono" style="font-size:11px;color:var(--blue-600);font-weight:600;">${Fmt.esc(c.test_id)}</div><strong>${Fmt.esc(c.test_name || c.name)}</strong></td>
                      <td class="mono" style="font-size:11.5px;">${Fmt.esc(c.expected_result)}</td>
                      <td class="mono" style="font-size:11.5px;">${Fmt.esc(c.actual_result)}</td>
                      <td class="mono" style="font-size:11px;">${Fmt.esc(c.tolerance)}</td>
                      <td>${c.passed ? '<span class="pill pill-success">PASS</span>' : '<span class="pill pill-danger">FAIL</span>'}</td>
                      <td style="font-size:11.5px;">${Fmt.esc(c.explanation || c.details)}</td>
                      <td class="mono" style="font-size:10.5px;">${Fmt.esc((c.timestamp || "").replace("T", " ").slice(0, 19))}</td>
                      <td class="mono" style="font-size:10.5px;">${Fmt.esc(c.model_version || v.model_version)}</td>
                    </tr>`
                    )
                    .join("")}
                </tbody>
              </table>
            </div>
          </div>

          <div class="grid-2">
            <div class="card">
              <div class="card-header">
                <h3 class="card-title">Active Workspace 8-Point Verifier</h3>
                ${Fmt.verifyBadge(ver)}
              </div>
              <div class="table-wrap">
                <table class="compact-table">
                  <thead><tr><th>Audit Check</th><th>Status</th><th class="num">Max Residual</th><th class="num">Tolerance</th></tr></thead>
                  <tbody>
                    ${ver.checks
                      .map(
                        (c) => `
                      <tr>
                        <td class="mono wrap-code">${Fmt.esc(c.name)}</td>
                        <td>${c.passed ? '<span class="pill pill-success">PASS</span>' : '<span class="pill pill-danger">FAIL</span>'}</td>
                        <td class="num">${c.max_violation.toExponential(2)}</td>
                        <td class="num">${c.tolerance.toExponential(2)}</td>
                      </tr>`
                      )
                      .join("")}
                  </tbody>
                </table>
              </div>
            </div>

            <div class="card">
              <div class="card-header"><h3 class="card-title">Reproducibility &amp; Software Provenance</h3></div>
              <ul class="step-list">
                <li><strong>Model Version:</strong> <code>${Fmt.esc(repro.model_version || v.model_version)}</code></li>
                <li><strong>Default Random Seed:</strong> <code>${repro.default_seed}</code> (NumPy PCG64)</li>
                <li><strong>Python / Scientific Stack:</strong> Python <code>${Fmt.esc(repro.python_version)}</code> &bull; NumPy <code>${Fmt.esc(repro.numpy_version)}</code> &bull; SciPy <code>${Fmt.esc(repro.scipy_version)}</code> &bull; Pandas <code>${Fmt.esc(repro.pandas_version)}</code></li>
                <li><strong>Full Pytest Suite Command:</strong> <code>${Fmt.esc(repro.pytest_command)}</code></li>
                <li><strong>One-Command Validation Script:</strong> <code>${Fmt.esc(repro.validation_script)}</code></li>
                <li><strong>Baseline Comparison Check:</strong> ${Fmt.esc(v.active_workspace_baseline_comparison?.summary || "N/A")}</li>
              </ul>
            </div>
          </div>
        `;
      } catch (err) {
        out.innerHTML = `<div class="callout callout-danger">${Fmt.esc(err.message)}</div>`;
      }
    }

    document.getElementById("valDlJsonBtn").addEventListener("click", () => {
      if (lastValResult) downloadBlob("naijasme_validation_report.json", JSON.stringify(lastValResult, null, 2), "application/json");
    });
    document.getElementById("valDlCsvBtn").addEventListener("click", () => {
      if (!lastValResult) return;
      const header = ["test_id", "test_name", "expected_result", "actual_result", "tolerance", "status", "explanation", "timestamp", "model_version"];
      const rows = [header, ...lastValResult.checks.map((c) => [c.test_id, c.test_name, c.expected_result, c.actual_result, c.tolerance, c.passed ? "PASS" : "FAIL", c.explanation, c.timestamp, c.model_version])];
      const csv = rows.map((r) => r.map((x) => `"${String(x ?? "").replace(/"/g, '""')}"`).join(",")).join("\n");
      downloadBlob("naijasme_validation_report.csv", csv, "text/csv;charset=utf-8;");
    });
    document.getElementById("runValSuiteBtn").addEventListener("click", executeValidation);
    await executeValidation();
  }

  /* =========================================================================
   * MODULE 16 (PAGE K): RESEARCH & METHODOLOGY CENTER
   * ========================================================================= */
  async function renderResearch(container, app) {
    container.innerHTML = `<div class="loading-state">Loading formal research documentation from research/*.md...</div>`;
    let docsData = app.state.researchDocs;
    if (!docsData) {
      const resp = await API.getMethodology();
      docsData = resp.results;
      app.state.researchDocs = docsData;
    }

    const keys = Object.keys(docsData.documents);
    let activeKey = keys[0];

    const quickJumps = [
      { label: "Problem Statement & RQ1–RQ4", doc: "methodology", needle: "Research Problem Statement" },
      { label: "Objectives & Hypotheses", doc: "methodology", needle: "Research Objectives" },
      { label: "MILP Equations & Variables", doc: "mathematical_model", needle: "Objective" },
      { label: "Assumptions & Units", doc: "assumptions", needle: "" },
      { label: "Solver, Baseline & MC Methods", doc: "methodology", needle: "Solver Methodology" },
      { label: "Validation Protocol", doc: "validation", needle: "" },
      { label: "Experimental Results", doc: "results", needle: "" },
      { label: "Limitations", doc: "limitations", needle: "" },
      { label: "References & AI Disclosure", doc: "methodology", needle: "AI Assistance" },
    ];

    container.innerHTML = `
      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">${Fmt.esc(docsData.project_title)}</h3>
            <div class="card-subtitle">Track: ${Fmt.esc(docsData.track)} &bull; Version ${Fmt.esc(docsData.version)} &bull; KaTeX Equations &bull; Loaded directly from <code>research/*.md</code></div>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <a class="btn btn-primary btn-sm" href="/api/results/export?format=pdf&scope=research" download>Research Dossier PDF</a>
            <a class="btn btn-outline btn-sm" href="/api/results/export?format=xlsx&scope=research" download>Research Workbook XLSX</a>
          </div>
        </div>

        <div class="callout callout-info" style="margin-bottom:14px;">
          <strong>Judge Quick-Jump Navigator:</strong>
          <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:8px;">
            ${quickJumps
              .map(
                (q, idx) =>
                  `<button class="btn btn-outline btn-sm" data-rjump="${idx}" style="font-size:11.5px;padding:4px 9px;">${Fmt.esc(q.label)}</button>`
              )
              .join("")}
          </div>
        </div>

        <div class="tab-bar" id="researchTabBar">
          ${keys
            .map(
              (k, i) => `
            <button class="tab-btn ${i === 0 ? "active" : ""}" data-doc-key="${k}">
              ${Fmt.esc(docsData.documents[k].title)}
            </button>`
            )
            .join("")}
        </div>
        <article class="research-prose" id="researchDocBody"></article>
      </div>
    `;

    function showDoc(key, scrollNeedle = "") {
      if (!docsData.documents[key]) return;
      activeKey = key;
      container.querySelectorAll(".tab-btn").forEach((b) => {
        b.classList.toggle("active", b.getAttribute("data-doc-key") === key);
      });
      const doc = docsData.documents[key];
      const bodyEl = document.getElementById("researchDocBody");
      bodyEl.innerHTML = Fmt.renderMarkdown(doc.content);
      if (typeof window.renderMathInElement === "function") {
        window.renderMathInElement(bodyEl, {
          delimiters: [
            { left: "$$", right: "$$", display: true },
            { left: "$", right: "$", display: false },
          ],
          throwOnError: false,
        });
      }
      if (scrollNeedle) {
        const headings = bodyEl.querySelectorAll("h1, h2, h3, h4");
        const target = Array.from(headings).find((h) =>
          h.textContent.toLowerCase().includes(scrollNeedle.toLowerCase())
        );
        if (target) target.scrollIntoView({ behavior: "smooth", block: "start" });
      }
    }

    container.querySelectorAll(".tab-btn").forEach((b) => {
      b.addEventListener("click", () => showDoc(b.getAttribute("data-doc-key")));
    });
    container.querySelectorAll("[data-rjump]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const q = quickJumps[Number(btn.getAttribute("data-rjump"))];
        if (q) showDoc(q.doc, q.needle);
      });
    });
    showDoc(activeKey);
  }

  /* =========================================================================
   * MODULE 17 (PAGE L): REPORTS & EXPORTS (14 REPORT TYPES × 4 FORMATS)
   * ========================================================================= */
  async function renderReports(container, app) {
    const wsResp = await API.getWorkspace();
    const runs = wsResp.results.recent_runs || [];

    const reportCatalog = [
      { scope: "executive", title: "01. Executive Business Report", desc: "KPI dashboard summary, capital utilization, MILP savings vs baseline, and executive recommendations." },
      { scope: "inventory", title: "02. Inventory Position & Classification Report", desc: "Current stock levels, ROP/safety stock rules, FEFO batch exposure, and stockout alerts." },
      { scope: "products", title: "03. Product Catalog & Parameter Report", desc: "Complete 27-field SKU parameter sheet (unit cost, MOQ, max qty, storage volume, penalties)." },
      { scope: "suppliers", title: "04. Supplier Performance & Reliability Report", desc: "Empirical on-time delivery rates, lead-time variance, price CV, and reliability scores." },
      { scope: "eoq", title: "05. Economic Order Quantity (EOQ) Report", desc: "SKU-by-SKU analytical EOQ, convex integer optimum, ordering vs holding cost balance." },
      { scope: "reorder_point", title: "06. Reorder Point (ROP) Report", desc: "Lead-time demand, safety stock buffer, and replenishment trigger thresholds per SKU." },
      { scope: "safety_stock", title: "07. Safety Stock Protection Report", desc: "Fixed-LT vs Variable-LT safety stock equations, z-scores, and service-level buffers." },
      { scope: "optimization", title: "08. MILP Optimization Schedule Report", desc: "Optimal purchasing quantities q[i,t], ending stock I[i,t], shortages u[i,t], and 8-point verifier." },
      { scope: "scenarios", title: "09. Scenario Comparison Report", desc: "Side-by-side results across normal operations, demand shocks, supply disruptions, and budget cuts." },
      { scope: "sensitivity", title: "10. Sensitivity Analysis Report", desc: "Budget/parameter response sweep, cost/fill-rate trajectories, and decision-change thresholds." },
      { scope: "monte_carlo", title: "11. Monte Carlo Risk Simulation Report", desc: "1,000-run (seed=42) CRN cost distributions, P5/median/P95, CVaR 95%, and stockout risk." },
      { scope: "baseline", title: "12. Baseline Policy Comparison Report", desc: "MILP vs Fixed-Quantity (s,Q) & Order-Up-To (s,S) policies under identical constraints." },
      { scope: "validation", title: "13. Mathematical Validation Audit Report", desc: "Independent 8-point post-solve checks, analytical EOQ/ROP verification, and reproducibility proof." },
      { scope: "research", title: "14. Mathematical Research Dossier (Full)", desc: "Complete judge dossier: business params, dataset, equations, charts, validation, limitations, reproduction." },
    ];

    container.innerHTML = `
      <div class="callout callout-info" style="margin-bottom:14px;">
        <strong>14 Institutional Report Types &times; 4 Export Formats (PDF, Excel XLSX, CSV, JSON):</strong>
        Every report dynamically queries the active mathematical engine and includes business parameters, equations, calculations, cost breakdowns, vector charts (PDF), limitations, and reproduction instructions.
      </div>

      <div class="grid-3">
        ${reportCatalog
          .map(
            (r) => `
          <div class="card" style="display:flex;flex-direction:column;justify-content:space-between;">
            <div>
              <div class="card-header" style="margin-bottom:6px;"><h3 class="card-title" style="font-size:14px;">${Fmt.esc(r.title)}</h3></div>
              <p style="font-size:12.5px;color:var(--text-secondary);margin-top:0;">${Fmt.esc(r.desc)}</p>
            </div>
            <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:10px;">
              <a class="btn btn-primary btn-sm" href="/api/results/export?format=pdf&scope=${r.scope}" download>PDF</a>
              <a class="btn btn-blue btn-sm" href="/api/results/export?format=xlsx&scope=${r.scope}" download>XLSX</a>
              <a class="btn btn-outline btn-sm" href="/api/results/export?format=csv&scope=${r.scope}" download>CSV</a>
              <a class="btn btn-outline btn-sm" href="/api/results/export?format=json&scope=${r.scope}" download>JSON</a>
            </div>
          </div>`
          )
          .join("")}
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">Recorded Experiment Run History (SQLite Audit Trail)</h3>
            <div class="card-subtitle">Re-export any persisted optimization, scenario, sensitivity, or Monte Carlo run with its immutable input snapshot</div>
          </div>
        </div>
        ${
          runs.length
            ? `<div class="table-wrap">
                <table>
                  <thead><tr><th>Run ID</th><th>Experiment Type</th><th>Timestamp (UTC)</th><th>Export Formats</th></tr></thead>
                  <tbody>
                    ${runs
                      .map(
                        (r) => `
                      <tr>
                        <td class="mono">${Fmt.esc(r.run_id)}</td>
                        <td><span class="pill pill-blue">${Fmt.esc(r.run_type)}</span></td>
                        <td class="mono">${Fmt.esc(r.created_at)}</td>
                        <td style="white-space:nowrap;">
                          <a class="btn btn-outline btn-sm" href="/api/results/export?format=pdf&run_id=${encodeURIComponent(r.run_id)}" download>PDF</a>
                          <a class="btn btn-outline btn-sm" href="/api/results/export?format=xlsx&run_id=${encodeURIComponent(r.run_id)}" download>XLSX</a>
                          <a class="btn btn-outline btn-sm" href="/api/results/export?format=csv&run_id=${encodeURIComponent(r.run_id)}" download>CSV</a>
                          <a class="btn btn-outline btn-sm" href="/api/results/export?format=json&run_id=${encodeURIComponent(r.run_id)}" download>JSON</a>
                        </td>
                      </tr>`
                      )
                      .join("")}
                  </tbody>
                </table>
              </div>`
            : `<p style="color:var(--text-secondary);">No experiment runs recorded yet. Run an optimization, scenario, or simulation to populate the audit trail.</p>`
        }
      </div>
    `;
  }

  return { renderScenarios, renderSensitivity, renderMonteCarlo, renderValidation, renderResearch, renderReports };
})();
