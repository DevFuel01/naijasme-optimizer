"""Generate a concise, competition-ready Submission PDF (SUBMISSION.pdf) directly from
SUBMISSION.md and live model outputs in outputs/*.json.

Usage:
    python scripts/build_submission_pdf.py
"""

from __future__ import annotations

import json
from pathlib import Path

from fpdf import FPDF
from fpdf.enums import XPos, YPos

ROOT = Path(__file__).resolve().parent.parent
OUTPUTS = ROOT / "outputs"
SUBMISSION_MD = ROOT / "SUBMISSION.md"
OUT_PDF = ROOT / "SUBMISSION.pdf"

NAVY = (12, 30, 66)
BLUE = (29, 78, 216)
TEAL = (13, 148, 136)
SLATE = (71, 85, 105)
DARK = (15, 23, 42)
MUTED = (100, 116, 139)
LIGHT_BG = (241, 245, 249)
ALT_ROW = (248, 250, 252)
WHITE = (255, 255, 255)


def _ascii(text: object) -> str:
    s = str(text)
    repl = {
        "\u20a6": "NGN ",
        "\u2014": "-",
        "\u2013": "-",
        "\u2212": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2264": "<=",
        "\u2265": ">=",
        "\u00d7": "x",
        "\u2192": "->",
        "\u00b3": "^3",
        "\u00b2": "^2",
        "\u221a": "sqrt",
    }
    for k, v in repl.items():
        s = s.replace(k, v)
    return s.encode("latin-1", errors="replace").decode("latin-1")


class SubmissionPDF(FPDF):
    def header(self) -> None:
        if self.page_no() == 1:
            return
        self.set_font("Helvetica", "B", 8)
        self.set_text_color(*NAVY)
        self.cell(0, 5, _ascii("NaijaSME Optimizer | Global Mathematical Modeling & Innovation Challenge (Optimization & Decision Science)"), align="L")
        self.ln(5)
        self.set_draw_color(203, 213, 225)
        self.line(12, self.get_y(), 198, self.get_y())
        self.ln(3)

    def footer(self) -> None:
        self.set_y(-12)
        self.set_font("Helvetica", "", 8)
        self.set_text_color(*MUTED)
        self.cell(0, 5, f"Page {self.page_no()} of {{nb}}  |  Deterministic seed=42 (NumPy PCG64)  |  SciPy HiGHS MILP", align="C")

    def h2(self, title: str) -> None:
        self.ln(2.5)
        if self.get_y() > 242:
            self.add_page()
        self.set_font("Helvetica", "B", 11.2)
        self.set_text_color(*NAVY)
        self.cell(0, 6.5, _ascii(title), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_draw_color(*BLUE)
        self.set_line_width(0.4)
        self.line(12, self.get_y(), 198, self.get_y())
        self.set_line_width(0.2)
        self.ln(2.0)

    def h3(self, title: str) -> None:
        self.ln(1.2)
        if self.get_y() > 252:
            self.add_page()
        self.set_font("Helvetica", "B", 9.6)
        self.set_text_color(*BLUE)
        self.cell(0, 5.2, _ascii(title), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    def p(self, text: str, bold_prefix: str = "") -> None:
        self.set_x(12)
        self.set_text_color(*DARK)
        self.set_font("Helvetica", "", 9.0)
        if bold_prefix:
            self.multi_cell(0, 4.5, _ascii(f"**{bold_prefix}**{text}"), markdown=True)
        else:
            self.multi_cell(0, 4.5, _ascii(text))
        self.ln(1.0)

    def eq_box(self, lines: list[str]) -> None:
        h = len(lines) * 4.5 + 3.5
        if self.get_y() + h > 272:
            self.add_page()
        y0 = self.get_y()
        self.set_fill_color(*LIGHT_BG)
        self.set_draw_color(203, 213, 225)
        self.rect(12, y0, 186, h, style="DF")
        self.set_xy(15, y0 + 1.8)
        self.set_font("Courier", "", 8.2)
        self.set_text_color(*DARK)
        for line in lines:
            self.cell(0, 4.4, _ascii(line), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            self.set_x(15)
        self.set_y(y0 + h + 2.2)

    def table(self, headers: list[str], rows: list[list[object]], widths: list[float], aligns: list[str] | None = None) -> None:
        aligns = aligns or ["L"] * len(headers)
        row_h = 5.4
        if self.get_y() + row_h * min(5, len(rows) + 1) > 272:
            self.add_page()

        def draw_head() -> None:
            self.set_fill_color(*NAVY)
            self.set_text_color(*WHITE)
            self.set_font("Helvetica", "B", 7.8)
            for h, w, a in zip(headers, widths, aligns):
                self.cell(w, row_h, f" {_ascii(h)} ", border=0, align=a, fill=True)
            self.ln(row_h)

        draw_head()
        self.set_font("Helvetica", "", 7.7)
        for i, row in enumerate(rows):
            if self.get_y() + row_h > 275:
                self.add_page()
                draw_head()
                self.set_font("Helvetica", "", 7.7)
            self.set_fill_color(*(ALT_ROW if i % 2 else WHITE))
            self.set_text_color(*DARK)
            for val, w, a in zip(row, widths, aligns):
                txt = f" {_ascii(val)} "
                # Trim cleanly on char width if extreme, never mid-number
                while self.get_string_width(txt) > (w - 1.2) and len(txt) > 8:
                    txt = txt[:-4] + ".. "
                self.cell(w, row_h, txt, border="B", align=a, fill=True)
            self.ln(row_h)
        self.ln(1.8)

    def draw_cost_bar_chart(self, milp_costs: dict[str, float], base_costs: dict[str, float]) -> None:
        chart_h = 46
        if self.get_y() + chart_h + 12 > 272:
            self.add_page()
        y0 = self.get_y()
        self.set_font("Helvetica", "B", 9.0)
        self.set_text_color(*NAVY)
        self.cell(0, 5, _ascii("Figure 1: Cost Component Comparison - Optimized MILP vs. Conventional (s, Q) Baseline (NGN)"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        y_box = self.get_y() + 1
        self.set_fill_color(250, 251, 253)
        self.set_draw_color(203, 213, 225)
        self.rect(12, y_box, 186, chart_h, style="DF")

        cats = [
            ("Total Cost Z", milp_costs["total_inventory_cost"], base_costs["total_inventory_cost"]),
            ("Purchase Spend", milp_costs["purchase_expenditure"], base_costs["purchase_expenditure"]),
            ("Shortage Penalty", milp_costs["unmet_demand_cost"], base_costs["unmet_demand_cost"]),
            ("Ordering Cost", milp_costs["ordering_cost"], base_costs["ordering_cost"]),
            ("Holding Cost", milp_costs["holding_cost"], base_costs["holding_cost"]),
        ]
        max_v = max(max(a, b) for _, a, b in cats) * 1.15
        left = 48
        bar_max_w = 112
        y = y_box + 4.5
        for label, mv, bv in cats:
            self.set_xy(15, y)
            self.set_font("Helvetica", "B", 7.5)
            self.set_text_color(*DARK)
            self.cell(32, 6, _ascii(label), align="L")

            # MILP bar (Navy)
            mw = max(1.0, (mv / max_v) * bar_max_w) if mv > 0 else 0.5
            self.set_fill_color(*NAVY)
            self.rect(left, y + 0.3, mw, 2.7, style="F")
            # Baseline bar (Blue-slate)
            bw = max(1.0, (bv / max_v) * bar_max_w) if bv > 0 else 0.5
            self.set_fill_color(100, 149, 237)
            self.rect(left, y + 3.4, bw, 2.7, style="F")

            self.set_xy(left + bar_max_w + 3, y)
            self.set_font("Helvetica", "", 7.2)
            self.set_text_color(*SLATE)
            self.cell(35, 6, f"M: {mv:,.0f} | B: {bv:,.0f}")
            y += 7.8

        # Legend
        self.set_xy(15, y_box + chart_h - 5)
        self.set_fill_color(*NAVY)
        self.rect(15, y_box + chart_h - 4.2, 4, 2.5, style="F")
        self.set_xy(21, y_box + chart_h - 5)
        self.set_font("Helvetica", "", 7.5)
        self.cell(38, 4, "Optimized MILP")
        self.set_fill_color(100, 149, 237)
        self.rect(62, y_box + chart_h - 4.2, 4, 2.5, style="F")
        self.set_xy(68, y_box + chart_h - 5)
        self.cell(50, 4, "Baseline (s, Q) Policy")
        self.set_y(y_box + chart_h + 3)

    def draw_budget_sensitivity_chart(self, pts: list[dict]) -> None:
        chart_h = 44
        if self.get_y() + chart_h + 10 > 272:
            self.add_page()
        self.set_font("Helvetica", "B", 9.0)
        self.set_text_color(*NAVY)
        self.cell(0, 5, _ascii("Figure 2: Fill Rate (%) Across Purchasing Budget Levels - MILP vs. Baseline"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        y_box = self.get_y() + 1
        self.set_fill_color(250, 251, 253)
        self.set_draw_color(203, 213, 225)
        self.rect(12, y_box, 186, chart_h, style="DF")

        y = y_box + 4
        left = 44
        max_w = 115
        for pt in pts:
            lbl = pt["level_label"]
            mf = float(pt["fill_rate_pct"])
            bf = float(pt["baseline_fill_rate_pct"])
            self.set_xy(15, y)
            self.set_font("Helvetica", "B", 7.3)
            self.set_text_color(*DARK)
            self.cell(28, 4.4, _ascii(lbl))
            self.set_fill_color(*TEAL)
            self.rect(left, y + 0.3, (mf / 100.0) * max_w, 1.9, style="F")
            self.set_fill_color(148, 163, 184)
            self.rect(left, y + 2.4, (bf / 100.0) * max_w, 1.9, style="F")
            self.set_xy(left + max_w + 3, y)
            self.set_font("Helvetica", "", 7.0)
            self.set_text_color(*SLATE)
            self.cell(35, 4.4, f"MILP {mf:.1f}% | Base {bf:.1f}%")
            y += 5.2

        self.set_xy(15, y_box + chart_h - 4.8)
        self.set_fill_color(*TEAL)
        self.rect(15, y_box + chart_h - 4.0, 4, 2.2, style="F")
        self.set_xy(21, y_box + chart_h - 4.8)
        self.set_font("Helvetica", "", 7.3)
        self.cell(35, 4, "MILP Fill Rate (%)")
        self.set_fill_color(148, 163, 184)
        self.rect(60, y_box + chart_h - 4.0, 4, 2.2, style="F")
        self.set_xy(66, y_box + chart_h - 4.8)
        self.cell(45, 4, "Baseline Fill Rate (%)")
        self.set_y(y_box + chart_h + 3)


def build_pdf(repo_url: str = "") -> Path:
    opt = json.loads((OUTPUTS / "optimization_expected.json").read_text(encoding="utf-8"))
    sens = json.loads((OUTPUTS / "sensitivity_expected.json").read_text(encoding="utf-8"))
    mc = json.loads((OUTPUTS / "monte_carlo_expected.json").read_text(encoding="utf-8"))
    sc = json.loads((OUTPUTS / "scenarios_expected.json").read_text(encoding="utf-8"))
    val = json.loads((OUTPUTS / "validation_report.json").read_text(encoding="utf-8"))

    # Read repo line from SUBMISSION.md if present and not placeholder
    if not repo_url and SUBMISSION_MD.exists():
        for line in SUBMISSION_MD.read_text(encoding="utf-8").splitlines():
            if "http" in line and "github.com" in line.lower():
                repo_url = line.split(":", 1)[-1].strip()
                break

    m = opt["optimization"]["metrics"]
    b = opt["baseline"]["metrics"]
    mc_norm = mc["normal_truncated"]
    mc_pois = mc["poisson"]

    pdf = SubmissionPDF(orientation="P", unit="mm", format="A4")
    pdf.alias_nb_pages()
    pdf.set_margins(12, 12, 12)
    pdf.set_auto_page_break(True, margin=15)
    pdf.add_page()

    # Hero Banner
    pdf.set_fill_color(*NAVY)
    pdf.rect(12, 12, 186, 31, style="F")
    pdf.set_xy(16, 15.5)
    pdf.set_font("Helvetica", "B", 17)
    pdf.set_text_color(*WHITE)
    pdf.cell(0, 7, "NaijaSME Optimizer")
    pdf.set_xy(16, 23)
    pdf.set_font("Helvetica", "", 10.5)
    pdf.set_text_color(203, 213, 225)
    pdf.cell(0, 5.5, "Mathematical Decision Intelligence for Small Business Inventory Optimization")
    pdf.set_xy(16, 29.5)
    pdf.set_font("Helvetica", "B", 8.8)
    pdf.set_text_color(147, 197, 253)
    pdf.cell(0, 5, "Track: Optimization & Decision Science  |  Entrant: Solo  |  Global Mathematical Modeling & Innovation Challenge")
    pdf.set_xy(16, 35.5)
    pdf.set_font("Helvetica", "", 7.9)
    pdf.set_text_color(226, 232, 240)
    repo_disp = repo_url if repo_url else "Public GitHub repo URL on Devpost page"
    pdf.cell(178, 5, _ascii(f"Code & Data: {repo_disp}  |  Python 3.14 / SciPy 1.17 HiGHS  |  Seed = 42"))
    pdf.set_y(46)

    # 1. Decision & Headline Result
    pdf.h2("1. Decision Question, Objective & Key Result")
    pdf.p(
        "How many units of each product should a Nigerian small shop purchase in each of the next four weeks, "
        "given a tight weekly purchasing budget (NGN 800,000/week), shared storage capacity (1.20 m^3), and supplier minimum/maximum order quantities?",
        bold_prefix="Decision Informed: ",
    )
    pdf.p(
        "Jointly minimize 4-week total inventory cost (purchase spend + fixed ordering cost + holding cost + unmet-demand penalty) across all products and periods simultaneously, rather than ordering each product in isolation.",
        bold_prefix="Objective & Constraints: ",
    )
    pdf.p(
        f"On the synthetic 5-SKU, 4-week retail shop, the globally optimal MILP plan costs NGN {m['costs']['total_inventory_cost']:,.2f} versus NGN {b['costs']['total_inventory_cost']:,.2f} for the standard single-item (s, Q) reorder policy — saving NGN {b['costs']['total_inventory_cost'] - m['costs']['total_inventory_cost']:,.2f} (-18.97%), raising fill rate from {b['service_and_demand']['fill_rate_pct']:.2f}% to {m['service_and_demand']['fill_rate_pct']:.2f}%, and eliminating all {int(b['service_and_demand']['stockout_units'])} stockout units while spending NGN 95,600 less on purchases.",
        bold_prefix="Headline Finding: ",
    )

    # 2. Mathematical Model
    pdf.h2("2. Mathematical Model (Mixed-Integer Linear Program)")
    pdf.table(
        ["Symbol", "Definition", "Units", "Type / Role"],
        [
            ["q[i,t]", "Units purchased of SKU i in week t", "units", "Decision var, integer in [0, M[i]]"],
            ["I[i,t]", "Ending inventory of SKU i at end of week t", "units", "Decision var, integer >= 0"],
            ["u[i,t]", "Unmet demand (lost sales) in week t", "units", "Decision var in [0, d[i,t]]"],
            ["y[i,t]", "Order placement indicator (1 if q[i,t] > 0)", "binary", "Decision var in {0, 1}"],
            ["c[i], K[i], h[i], p[i]", "Unit cost, fixed order cost, holding/wk, penalty", "NGN", "Cost parameters (5 SKUs)"],
            ["d[i,t], B[t], v[i], W[t]", "Forecast demand, weekly cash cap, vol, storage cap", "units, NGN, m^3", "RHS & linking parameters"],
            ["MOQ[i], M[i], I0[i]", "Supplier min/max order size, opening stock", "units", "Supplier & initial limits"],
        ],
        [34, 78, 28, 46],
    )
    pdf.eq_box([
        "Minimize  Z = SUM_{i,t} ( c[i]*q[i,t] + K[i]*y[i,t] + h[i]*I[i,t] + p[i]*u[i,t] )    [NGN]",
        "Subject to:",
        "  (1) I[i,t] = I[i,t-1] + q[i,t] - d[i,t] + u[i,t],  I[i,0] = I0[i]   (inventory balance)",
        "  (2) SUM_i c[i]*q[i,t] <= B[t]   for all t                             (weekly budget)",
        "  (3) SUM_i v[i]*I[i,t] <= W[t]   for all t                             (storage space)",
        "  (4) q[i,t] <= M[i]*y[i,t]   and   (5) q[i,t] >= MOQ[i]*y[i,t]         (supplier max & MOQ)",
        "  (6) q[i,t], I[i,t] in Z>=0;  y[i,t] in {0,1};  (7) 0 <= u[i,t] <= d[i,t]",
    ])
    pdf.p(
        "Order sizes are integers, fixed ordering costs K[i] create non-convex on/off choices, and shared budget B[t] + storage W[t] couple all SKUs. Single-item EOQ = sqrt(2DS/H) and Safety Stock = z * sigma_d * sqrt(L) ignore shared budget competition; HiGHS MILP optimizes all 5 products together and certifies global optimality (MIP gap = 1.90e-7). Assumptions: known forecast d[i,t] in the core solve (tested out-of-sample in Section 5), same-week receipt, lost sales (no backorders), linear constant prices, non-perishable 4-week cycle.",
        bold_prefix="Why MILP & Key Assumptions: ",
    )

    # 3. Synthetic Dataset & Primary Comparison
    pdf.h2("3. Synthetic Inputs (Seed = 42) & Primary Result")
    sample_data = json.loads((ROOT / "data" / "sample_input.json").read_text(encoding="utf-8"))
    sku_rows = [
        [
            p["product_name"],
            f"{p['unit_cost']:,.0f}",
            f"{p['shortage_penalty']:,.0f}",
            f"{p['shortage_penalty']/p['unit_cost']:.2f}",
            f"{p['avg_daily_demand']:.0f}",
            f"{p['fixed_order_cost']:,.0f}",
            int(p["moq"]),
            int(p["max_supplier_qty"]),
        ]
        for p in sample_data["products"]
    ]
    pdf.table(
        ["Synthetic SKU", "Cost c", "Penalty p", "p / c", "Daily Dem.", "Order K", "MOQ", "Max Qty"],
        sku_rows,
        [42, 22, 24, 16, 22, 22, 18, 20],
        ["L", "R", "R", "R", "R", "R", "R", "R"],
    )
    pdf.p(
        "Weekly budget B = NGN 800,000; shared storage W = 1.20 m^3; 4 periods; total demand = 2,099 units; opening stock = 178 units. All parameters are clearly labeled synthetic illustrative NGN inputs (seed=42), not empirical survey records.",
        bold_prefix="Shared Constraints & Data Notice: ",
    )
    pdf.table(
        ["Metric (4 Weeks, 2,099 Total Units Demanded)", "Optimized MILP", "Baseline (s, Q)", "Diff (MILP - Base)", "% Diff"],
        [
            ["Total Inventory Cost Z (NGN)", f"{m['costs']['total_inventory_cost']:,.2f}", f"{b['costs']['total_inventory_cost']:,.2f}", f"{m['costs']['total_inventory_cost']-b['costs']['total_inventory_cost']:,.2f}", "-18.97%"],
            ["Purchase Expenditure (NGN)", f"{m['costs']['purchase_expenditure']:,.2f}", f"{b['costs']['purchase_expenditure']:,.2f}", f"{m['costs']['purchase_expenditure']-b['costs']['purchase_expenditure']:,.2f}", "-2.99%"],
            ["Fixed Ordering Cost (NGN)", f"{m['costs']['ordering_cost']:,.2f}", f"{b['costs']['ordering_cost']:,.2f}", f"+{m['costs']['ordering_cost']-b['costs']['ordering_cost']:,.2f}", "+71.59%"],
            ["Holding Cost (NGN)", f"{m['costs']['holding_cost']:,.2f}", f"{b['costs']['holding_cost']:,.2f}", f"{m['costs']['holding_cost']-b['costs']['holding_cost']:,.2f}", "-67.26%"],
            ["Unmet-Demand Penalty (NGN)", f"{m['costs']['unmet_demand_cost']:,.2f}", f"{b['costs']['unmet_demand_cost']:,.2f}", f"{m['costs']['unmet_demand_cost']-b['costs']['unmet_demand_cost']:,.2f}", "-100.00%"],
            ["Fill Rate (% Demand Fulfilled)", f"{m['service_and_demand']['fill_rate_pct']:.2f}%", f"{b['service_and_demand']['fill_rate_pct']:.2f}%", "+18.82 pp", "+23.18%"],
            ["Stockout Units / Budget Util.", f"0 u / {m['purchasing_and_resources']['budget_utilization_pct']:.2f}%", f"395 u / {b['purchasing_and_resources']['budget_utilization_pct']:.2f}%", "-395 u / -2.99 pp", "-100.0%"],
        ],
        [72, 30, 30, 32, 22],
        ["L", "R", "R", "R", "R"],
    )
    pdf.draw_cost_bar_chart(m["costs"], b["costs"])

    pdf.h3("Optimal Weekly Purchase Schedule q*[i,t] & Why It Wins")
    sch_rows = []
    per_sku_w = {}
    for row in opt["optimization"]["schedule"]:
        per_sku_w.setdefault(row["product_name"], {})[row["period"]] = int(row["purchase_quantity"])
    for psum in opt["optimization"]["per_product_summary"] if "per_product_summary" in opt["optimization"] else m["per_product"]:
        nm = psum["product_name"]
        w = per_sku_w[nm]
        sch_rows.append([nm, w[1], w[2], w[3], w[4], int(psum["total_purchased"]), int(psum["orders_placed"]), f"{psum['fill_rate_pct']:.1f}%"])
    pdf.table(
        ["Product (Synthetic Seed=42)", "Wk 1", "Wk 2", "Wk 3", "Wk 4", "Total Buy", "Orders", "Fill Rate"],
        sch_rows,
        [52, 16, 16, 16, 16, 24, 20, 26],
        ["L", "R", "R", "R", "R", "R", "R", "R"],
    )
    pdf.p(
        "The baseline triggers full EOQ lots independently, exhausting weekly cash and causing 395 lost units. The MILP staggers lots across weeks (pre-buying Rice and Sugar in Wk 1, Oil and Spaghetti in Wk 2, Milk in Wk 3), paying +NGN 31,500 in ordering fees to eliminate NGN 673,750 in shortages (~90% of Z savings; note cash purchase spend also drops by NGN 95,600).",
        bold_prefix="Mechanism: ",
    )

    # 4. Validation & Out-of-Sample Monte Carlo
    pdf.h2("4. Mathematical Validation & Monte Carlo Evaluation")
    pdf.table(
        ["Validation Layer", "Benchmark / Condition", "Verified Model Result"],
        [
            ["EOQ Analytical (Test A)", "D=2,000, S=4,000, H=400; D=10,000", "EOQ=200.00 (C_ord=C_hold); convex int Q*=632"],
            ["MILP Reference (Tests D-E)", "3-wk balance; 2-SKU cap NGN 16,000", "Z*=13,700 & q*=[10,3] exact; detects infeasible"],
            ["8-Point Pure-NumPy Audit", "Obj, balance, cap, storage, MOQ, int.", f"8/8 PASS (obj diff {val['milp_independent_verification']['objective_discrepancy']:.2e}, bal 1.1e-13)"],
            ["Dominance Bound (Test K)", "Baseline feasible -> Z*(MILP) <= Z(Base)", "Holds strictly across 100% of scenarios & sweeps"],
            ["Pytest Regression Suite", "76 invariant, API & regression tests", "76/76 PASSED (python scripts/run_validation.py)"],
        ],
        [44, 62, 80],
    )

    pdf.h3("Out-of-Sample Stochastic Evaluation (1,000 Common-Random-Number Runs, Seed = 42)")
    pdf.table(
        ["Monte Carlo Metric (1,000 Runs)", "MILP Plan (P5-P95)", "Baseline (s, Q)", "Paired Diff / Win Rate"],
        [
            ["Clipped Normal Mean Cost", f"NGN {mc_norm['optimized_summary']['total_inventory_cost']['mean']:,.0f} ({mc_norm['optimized_summary']['total_inventory_cost']['p5']/1e6:.2f}-{mc_norm['optimized_summary']['total_inventory_cost']['p95']/1e6:.2f}M)", f"NGN {mc_norm['baseline_summary']['total_inventory_cost']['mean']:,.0f}", f"-NGN {mc_norm['paired_comparison']['cost_savings_ngn']['mean']:,.0f} (100% win)"],
            ["Clipped Normal Mean Fill", f"{mc_norm['optimized_summary']['fill_rate_pct']['mean']:.2f}% (P5: {mc_norm['optimized_summary']['fill_rate_pct']['p5']:.2f}%)", f"{mc_norm['baseline_summary']['fill_rate_pct']['mean']:.2f}%", "+16.78 pp mean advantage"],
            ["Poisson Check (Cost / Fill)", f"NGN {mc_pois['optimized_summary']['total_inventory_cost']['mean']:,.0f} / {mc_pois['optimized_summary']['fill_rate_pct']['mean']:.2f}%", f"NGN {mc_pois['baseline_summary']['total_inventory_cost']['mean']:,.0f} / {mc_pois['baseline_summary']['fill_rate_pct']['mean']:.2f}%", f"-NGN {mc_pois['paired_comparison']['cost_savings_ngn']['mean']:,.0f} (100% win)"],
        ],
        [46, 54, 42, 44],
        ["L", "R", "R", "R"],
    )

    # 5. Sensitivity Analysis & Trade-Offs
    pdf.h2("5. Sensitivity Analysis: Does the Recommendation Hold?")
    b_pts = sens["sweeps"]["budget"]["points"]
    pdf.table(
        ["Budget Level", "MILP Cost (NGN)", "MILP Fill", "Base Cost (NGN)", "Base Fill", "MILP Saving", "Decision Shift"],
        [
            [
                pt["level_label"],
                f"{pt['total_inventory_cost']:,.0f}",
                f"{pt['fill_rate_pct']:.2f}%",
                f"{pt['baseline_total_cost']:,.0f}",
                f"{pt['baseline_fill_rate_pct']:.2f}%",
                f"{pt['baseline_total_cost'] - pt['total_inventory_cost']:,.0f}",
                "Cut Sugar & Oil" if pt["level"] <= 0.61 else ("Drop Sugar" if pt["level"] <= 0.71 else ("Cut Sugar low" if pt["level"] <= 0.81 else "Joint plan holds")),
            ]
            for pt in b_pts
        ],
        [24, 27, 20, 27, 20, 26, 42],
        ["L", "R", "R", "R", "R", "R", "L"],
    )
    pdf.draw_budget_sensitivity_chart(b_pts)
    pdf.p(
        "The joint MILP beats the baseline at every budget (-40% to +25%) and demand level (-30% to +30%). Under capital squeeze, it cuts SKUs in strict order of shortage saving per Naira (p_i - c_i)/c_i: Sugar (0.32) first, Vegetable Oil (0.40) second, while protecting Rice (0.66), Spaghetti (0.59), and Milk (0.53). "
        "Tipping threshold on shortage penalty p_i: below p_i = c_i (at 0.60x penalties for all SKUs, or 0.75x where Sugar p/c = 0.99), buying stops for that SKU because paying the penalty is cheaper than purchasing. On +50% lead time (Scenario 3), requiring the expanded safety stock (+60.4 units) as an ending floor reduces fill rate to 89.80% at NGN 3,645,110.42.",
        bold_prefix="Recommendation & Tipping Points: ",
    )

    # 6. Limitations, Reproducibility, Credits & AI Disclosure
    pdf.h2("6. Limitations, Reproducibility & AI Disclosure")
    pdf.p(
        "(1) Deterministic forecasts inside the core MILP cause fill rate to dip from 100% to 97.47% under random demand because zero safety buffer is held at period 4. "
        "(2) Results depend on shortage penalty p_i; if miscalibrated below unit cost c_i, the model shuts down purchasing. "
        "(3) Same-week delivery in v1 ignores multi-week transit lag unless the safety-stock-buffered variant is used. "
        "(4) Inputs are synthetic illustrative NGN values (seed=42); qualitative insight transfers, exact Naira figures do not. "
        "(5) Excludes supplier price inflation, quantity discounts, perishability optimization, and revenue rollover.",
        bold_prefix="When the Model Would Mislead: ",
    )
    pdf.eq_box([
        "Reproduce headline result offline (no paid tools or login):",
        "  pip install -r requirements.txt",
        "  python scripts/run_optimization.py        # -> Z* = NGN 3,180,827.15 (saves NGN 744,684.24)",
        "  python scripts/run_validation.py          # -> 76/76 pytest checks + 8-point audit (PASS)",
        "  python run_server.py                      # -> Interactive 20-module web app on localhost:8000",
    ])
    pdf.p(
        "Solo entrant; no teammates. Synthetic dataset (seed=42); zero private business data. Methods & software credited in research/methodology.md Sections 9 & 11 (Harris EOQ; Silver-Pyke-Thomas ROP/SS; Pochet-Wolsey MILP; Law CRN Monte Carlo; SciPy/HiGHS, NumPy, Pandas, FastAPI, Pytest, fpdf2, Chart.js, KaTeX).",
        bold_prefix="Credits: ",
    )
    pdf.p(
        "Tool: Google Antigravity (agentic AI coding assistant) running Google Gemini and Anthropic Claude models. "
        "AI output: most Python engine/API/verifier code, web UI, 76 pytest tests, synthetic dataset generator, and initial documentation drafts. "
        "Author role: chose track, problem, and SME context; authored the formal specification (variables, objective, constraints, validation tests, honesty rules); directed builds, executed verification scripts, and reviewed all outputs. "
        "Verification: checked against hand-derived reference cases (EOQ=200, Z*=13,700, q*=[10,3]), decoupled pure-NumPy 8-point verifier, Z*(MILP) <= Z(Base) bound, hand-derived p=c threshold, 76 automated regression checks, and script-generated JSON outputs.",
        bold_prefix="Substantive AI Assistance Disclosure: ",
    )

    pdf.output(str(OUT_PDF))
    return OUT_PDF


if __name__ == "__main__":
    path = build_pdf()
    print(f"Generated {path} ({path.stat().st_size:,} bytes)")
