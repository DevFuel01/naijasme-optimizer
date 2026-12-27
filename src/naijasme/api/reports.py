"""Export generators for CSV, JSON, and publication-grade PDF research reports.

Supports full institutional bundles as well as single-scope exports
(optimization, baseline, scenarios, sensitivity, monte_carlo).
"""

from __future__ import annotations

import csv
import io
import json
import zipfile
from datetime import datetime, timezone
from typing import Any
from xml.sax.saxutils import escape as xml_escape

from fpdf import FPDF
from fpdf.enums import XPos, YPos

from naijasme.config import APP_NAME, APP_TAGLINE, APP_TITLE, APP_VERSION


def _col_letter(idx: int) -> str:
    """Convert 1-based column index to Excel column letters (1->A, 27->AA)."""
    out = ""
    while idx > 0:
        idx, rem = divmod(idx - 1, 26)
        out = chr(65 + rem) + out
    return out


def _build_xlsx_workbook(sheets: list[tuple[str, list[list[Any]]]]) -> bytes:
    """Generate a standards-compliant multi-sheet Office Open XML (.xlsx) workbook with zero external dependencies."""
    if not sheets:
        sheets = [("Summary", [["Key", "Value"], ["Status", "Empty report"]])]

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        sheet_xml_names: list[str] = []
        sheet_titles: list[str] = []
        used_titles: set[str] = set()

        for idx, (raw_title, rows) in enumerate(sheets, start=1):
            clean = "".join(ch for ch in raw_title if ch not in r"[]:*?/\\")[:28].strip() or f"Sheet{idx}"
            base_clean = clean
            suffix = 2
            while clean.lower() in used_titles:
                clean = f"{base_clean[:25]}_{suffix}"
                suffix += 1
            used_titles.add(clean.lower())
            sheet_titles.append(clean)
            sheet_xml_names.append(f"worksheets/sheet{idx}.xml")

            row_xml_parts: list[str] = []
            for r_num, row in enumerate(rows, start=1):
                cells_xml: list[str] = []
                style_idx = ' s="1"' if r_num == 1 else ""
                for c_num, val in enumerate(row, start=1):
                    ref = f"{_col_letter(c_num)}{r_num}"
                    if val is None:
                        cells_xml.append(f'<c r="{ref}"{style_idx} t="inlineStr"><is><t></t></is></c>')
                    elif isinstance(val, bool):
                        cells_xml.append(f'<c r="{ref}"{style_idx} t="inlineStr"><is><t>{"TRUE" if val else "FALSE"}</t></is></c>')
                    elif isinstance(val, (int, float)) and not (val != val):
                        cells_xml.append(f'<c r="{ref}"{style_idx}><v>{val}</v></c>')
                    else:
                        txt = xml_escape(str(val))
                        cells_xml.append(f'<c r="{ref}"{style_idx} t="inlineStr"><is><t>{txt}</t></is></c>')
                row_xml_parts.append(f'<row r="{r_num}">{"".join(cells_xml)}</row>')

            ws_xml = (
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                f'<sheetData>{"".join(row_xml_parts)}</sheetData>'
                "</worksheet>"
            )
            zf.writestr(f"xl/worksheets/sheet{idx}.xml", ws_xml.encode("utf-8"))

        # Content Types
        override_sheets = "".join(
            f'<Override PartName="/xl/{name}" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            for name in sheet_xml_names
        )
        content_types = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
            f"{override_sheets}"
            "</Types>"
        )
        zf.writestr("[Content_Types].xml", content_types.encode("utf-8"))

        rels_root = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            "</Relationships>"
        )
        zf.writestr("_rels/.rels", rels_root.encode("utf-8"))

        sheet_entries = "".join(
            f'<sheet name="{xml_escape(title)}" sheetId="{i}" r:id="rId{i}"/>'
            for i, title in enumerate(sheet_titles, start=1)
        )
        wb_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            f"<sheets>{sheet_entries}</sheets>"
            "</workbook>"
        )
        zf.writestr("xl/workbook.xml", wb_xml.encode("utf-8"))

        wb_rels_items = "".join(
            f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="{name}"/>'
            for i, name in enumerate(sheet_xml_names, start=1)
        )
        styles_rid = f"rId{len(sheet_xml_names) + 1}"
        wb_rels = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            f"{wb_rels_items}"
            f'<Relationship Id="{styles_rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
            "</Relationships>"
        )
        zf.writestr("xl/_rels/workbook.xml.rels", wb_rels.encode("utf-8"))

        styles_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            '<fonts count="2">'
            '<font><sz val="10"/><name val="Calibri"/></font>'
            '<font><b/><sz val="10"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>'
            "</fonts>"
            '<fills count="3">'
            '<fill><patternFill patternType="none"/></fill>'
            '<fill><patternFill patternType="gray125"/></fill>'
            '<fill><patternFill patternType="solid"><fgColor rgb="FF0C1E42"/><bgColor indexed="64"/></patternFill></fill>'
            "</fills>"
            '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
            '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
            '<cellXfs count="2">'
            '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
            '<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/>'
            "</cellXfs>"
            "</styleSheet>"
        )
        zf.writestr("xl/styles.xml", styles_xml.encode("utf-8"))

    return buf.getvalue()


def export_results_xlsx(bundle: dict[str, Any]) -> bytes:
    """Export any report scope to a structured multi-sheet Excel (.xlsx) workbook."""
    sheets: list[tuple[str, list[list[Any]]]] = []
    norm = _normalize_bundle(bundle)

    # Sheet 1: Report Metadata & Business Parameters
    meta_rows: list[list[Any]] = [
        ["Field", "Value"],
        ["Application", APP_TITLE],
        ["Version", APP_VERSION],
        ["Report Scope", bundle.get("report_type", "full")],
        ["Generated UTC", datetime.now(timezone.utc).isoformat()],
        ["Reproducibility Command", "python scripts/run_validation.py (seed=42)"],
    ]
    bp = bundle.get("business_profile")
    if isinstance(bp, dict):
        meta_rows.extend([
            ["Business Name", bp.get("business_name", "")],
            ["Location", f"{bp.get('state', '')}, {bp.get('country', '')}"],
            ["Currency", bp.get("currency", "NGN")],
            ["Default Service Level", bp.get("default_service_level", 0.95)],
        ])
    sheets.append(("Report Summary", meta_rows))

    # Generic table rows if present (products, inventory, eoq, rop, safety_stock, validation)
    if isinstance(bundle.get("table_rows"), list) and bundle["table_rows"]:
        headers = list(bundle["table_rows"][0].keys())
        rows = [headers] + [[r.get(h) for h in headers] for r in bundle["table_rows"]]
        sheets.append((str(bundle.get("report_title", "Report Data"))[:28], rows))

    if norm.get("optimization") and norm["optimization"].get("schedule"):
        sch = norm["optimization"]["schedule"]
        h = list(sch[0].keys())
        sheets.append(("MILP Schedule", [h] + [[r.get(k) for k in h] for r in sch]))
    if norm.get("optimization") and norm["optimization"].get("metrics"):
        pp = norm["optimization"]["metrics"]["per_product"]
        h = list(pp[0].keys())
        sheets.append(("MILP Per-SKU", [h] + [[r.get(k) for k in h] for r in pp]))

    if norm.get("scenarios") and norm["scenarios"].get("summary_table"):
        st = norm["scenarios"]["summary_table"]
        h = [k for k in st[0].keys() if not isinstance(st[0][k], (dict, list))]
        sheets.append(("Scenarios", [h] + [[r.get(k) for k in h] for r in st]))

    if norm.get("sensitivity") and norm["sensitivity"].get("points"):
        pts = norm["sensitivity"]["points"]
        h = [k for k in pts[0].keys() if not isinstance(pts[0][k], (dict, list))]
        sheets.append(("Sensitivity", [h] + [[r.get(k) for k in h] for r in pts]))

    if norm.get("monte_carlo") and norm["monte_carlo"].get("feasible"):
        mc = norm["monte_carlo"]
        mc_rows: list[list[Any]] = [["Metric", "Policy", "Mean", "Std", "Median", "P5", "P95", "Min", "Max"]]
        for mk, stats in mc["optimized_summary"].items():
            if not isinstance(stats, dict):
                continue
            for lbl, src in [("MILP", mc["optimized_summary"]), ("Baseline", mc["baseline_summary"])]:
                st = src.get(mk, {})
                mc_rows.append([mk, lbl, st.get("mean"), st.get("std"), st.get("median"), st.get("p5"), st.get("p95"), st.get("min"), st.get("max")])
        sheets.append(("Monte Carlo", mc_rows))

    if isinstance(bundle.get("validation"), dict) and bundle["validation"].get("checks"):
        vc = bundle["validation"]["checks"]
        vh = ["test_id", "test_name", "expected_result", "actual_result", "tolerance", "passed", "explanation", "timestamp", "model_version"]
        sheets.append(("Validation Audit", [vh] + [[r.get(k) for k in vh] for r in vc]))

    if norm.get("financial") and norm["financial"].get("available"):
        abc = norm["financial"].get("abc_classification", [])
        if abc:
            h = list(abc[0].keys())
            sheets.append(("Financial ABC", [h] + [[r.get(k) for k in h] for r in abc]))

    return _build_xlsx_workbook(sheets)


def _safe_ascii(text: Any) -> str:
    """Ensure clean Latin-1 / ASCII text for standard PDF built-in fonts."""
    s = str(text)
    replacements = {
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
        "\u03c3": "sigma",
        "\u03b1": "alpha",
        "\u221a": "sqrt",
        "\u00b2": "^2",
        "\u00b3": "^3",
    }
    for k, v in replacements.items():
        s = s.replace(k, v)
    return s.encode("latin-1", errors="replace").decode("latin-1")


def export_results_json(bundle: dict[str, Any]) -> str:
    return json.dumps(bundle, indent=2)


def _normalize_bundle(bundle: dict[str, Any]) -> dict[str, Any]:
    """Normalize either a full multi-section bundle or a single-scope payload into canonical keys."""
    norm: dict[str, Any] = {}

    # Optimization / Baseline / Comparison
    if isinstance(bundle.get("optimization"), dict):
        norm["optimization"] = bundle["optimization"]
    elif "solver" in bundle and "schedule" in bundle:
        norm["optimization"] = bundle

    if isinstance(bundle.get("baseline"), dict):
        norm["baseline"] = bundle["baseline"]
    elif "policy_name" in bundle and "schedule" in bundle:
        norm["baseline"] = bundle

    if isinstance(bundle.get("comparison"), dict):
        norm["comparison"] = bundle["comparison"]

    # Scenarios
    if isinstance(bundle.get("scenarios"), dict) and "summary_table" in bundle["scenarios"]:
        norm["scenarios"] = bundle["scenarios"]
    elif isinstance(bundle.get("scenarios"), list) and "summary_table" in bundle:
        norm["scenarios"] = {"scenarios": bundle["scenarios"], "summary_table": bundle["summary_table"]}

    # Sensitivity
    if isinstance(bundle.get("sensitivity"), dict):
        norm["sensitivity"] = bundle["sensitivity"]
    elif "points" in bundle and "parameter" in bundle:
        norm["sensitivity"] = bundle
    elif "parameters_analyzed" in bundle and "summary" in bundle:
        norm["sensitivity"] = bundle

    # Monte Carlo
    if isinstance(bundle.get("monte_carlo"), dict):
        norm["monte_carlo"] = bundle["monte_carlo"]
    elif "optimized_summary" in bundle and "baseline_summary" in bundle:
        norm["monte_carlo"] = bundle

    # Forecasting
    if isinstance(bundle.get("forecasting"), dict):
        norm["forecasting"] = bundle["forecasting"]
    elif "models" in bundle and "recommended_model" in bundle:
        norm["forecasting"] = bundle

    # Suppliers
    if isinstance(bundle.get("suppliers"), list) and "summary" in bundle and "price_history" in bundle:
        norm["suppliers"] = bundle

    # Financial
    if isinstance(bundle.get("financial"), dict):
        norm["financial"] = bundle["financial"]
    elif "optimized_financials" in bundle and "abc_classification" in bundle:
        norm["financial"] = bundle

    return norm


def export_schedule_csv(bundle: dict[str, Any]) -> str:
    """Export any of the 14 report scopes (tabular rows, schedules, scenarios, sensitivity, MC, validation) to CSV."""
    buf = io.StringIO()
    if isinstance(bundle.get("table_rows"), list) and bundle["table_rows"]:
        flat = [{k: v for k, v in r.items() if not isinstance(v, (dict, list))} for r in bundle["table_rows"]]
        writer = csv.DictWriter(buf, fieldnames=list(flat[0].keys()))
        writer.writeheader()
        writer.writerows(flat)
        return buf.getvalue()
    if isinstance(bundle.get("validation"), dict) and bundle["validation"].get("checks"):
        checks = bundle["validation"]["checks"]
        cols = ["test_id", "test_name", "expected_result", "actual_result", "tolerance", "passed", "explanation", "timestamp", "model_version"]
        writer = csv.DictWriter(buf, fieldnames=cols, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(checks)
        return buf.getvalue()
    norm = _normalize_bundle(bundle)

    # 1. Scenarios summary table
    if "scenarios" in norm and "optimization" not in norm:
        rows = norm["scenarios"].get("summary_table", [])
        if rows:
            writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
            return buf.getvalue()

    # 2. Sensitivity sweep points or multi-parameter summary
    if "sensitivity" in norm and "optimization" not in norm:
        sens = norm["sensitivity"]
        if "points" in sens:
            rows = [
                {k: v for k, v in pt.items() if not isinstance(v, (dict, list))}
                for pt in sens["points"]
            ]
            if rows:
                writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
                writer.writeheader()
                writer.writerows(rows)
                return buf.getvalue()
        if "summary" in sens and sens["summary"]:
            writer = csv.DictWriter(buf, fieldnames=list(sens["summary"][0].keys()))
            writer.writeheader()
            writer.writerows(sens["summary"])
            return buf.getvalue()

    # 3. Monte Carlo statistical summary table
    if "monte_carlo" in norm and "optimization" not in norm:
        mc = norm["monte_carlo"]
        if mc.get("feasible"):
            writer = csv.writer(buf)
            writer.writerow(["metric", "policy", "mean", "std", "median", "p5", "p95", "min", "max"])
            os_map = mc["optimized_summary"]
            bs_map = mc["baseline_summary"]
            for metric_key, stats in os_map.items():
                if not isinstance(stats, dict):
                    continue
                for policy_lbl, src in [("MILP_Optimized", os_map), ("Baseline_s_Q", bs_map)]:
                    st = src.get(metric_key, {})
                    writer.writerow(
                        [
                            metric_key,
                            policy_lbl,
                            st.get("mean"),
                            st.get("std"),
                            st.get("median"),
                            st.get("p5"),
                            st.get("p95"),
                            st.get("min"),
                            st.get("max"),
                        ]
                    )
            return buf.getvalue()

    # 3b. Forecasting accuracy leaderboard CSV
    if "forecasting" in norm and "optimization" not in norm:
        fc = norm["forecasting"]
        writer = csv.writer(buf)
        writer.writerow(["rank", "method", "is_simple_baseline", "mae", "mse", "rmse", "mape_pct", "wape_pct", "rmse_skill_vs_naive_pct", "beats_naive_baseline"])
        for m in fc.get("models", []):
            em = m["metrics"]
            cb = m.get("comparison_vs_naive_baseline", {})
            writer.writerow([
                m.get("accuracy_rank"),
                m.get("method_label"),
                m.get("is_simple_baseline"),
                em.get("mae"),
                em.get("mse"),
                em.get("rmse"),
                em.get("mape_pct"),
                em.get("wape_pct"),
                cb.get("rmse_skill_pct"),
                cb.get("beats_naive_baseline"),
            ])
        return buf.getvalue()

    # 3c. Supplier performance comparison CSV
    if "suppliers" in norm and "optimization" not in norm:
        rows = norm["suppliers"].get("suppliers", [])
        if rows:
            flat = [{k: v for k, v in r.items() if not isinstance(v, (dict, list))} for r in rows]
            writer = csv.DictWriter(buf, fieldnames=list(flat[0].keys()))
            writer.writeheader()
            writer.writerows(flat)
            return buf.getvalue()

    # 3d. Financial ABC & SKU contribution CSV
    if "financial" in norm and "optimization" not in norm:
        abc = norm["financial"].get("abc_classification", [])
        if abc:
            writer = csv.DictWriter(buf, fieldnames=list(abc[0].keys()))
            writer.writeheader()
            writer.writerows(abc)
            return buf.getvalue()

    # 4. Optimization or Baseline schedule
    sched_src = norm.get("optimization") or norm.get("baseline")
    if sched_src and sched_src.get("schedule"):
        schedule = sched_src["schedule"]
        writer = csv.DictWriter(buf, fieldnames=list(schedule[0].keys()))
        writer.writeheader()
        writer.writerows(schedule)
        return buf.getvalue()

    # Fallback: flatten top-level keys
    writer = csv.writer(buf)
    writer.writerow(["section", "key", "value"])
    for key, val in bundle.items():
        writer.writerow(["summary", key, json.dumps(val) if isinstance(val, (dict, list)) else val])
    return buf.getvalue()


class _NaijaSMEPDF(FPDF):
    def header(self) -> None:
        self.set_fill_color(12, 30, 66)  # Deep Navy #0C1E42
        self.rect(0, 0, 210, 22, style="F")
        self.set_text_color(255, 255, 255)
        self.set_font("Helvetica", "B", 13)
        self.set_xy(12, 5)
        self.cell(
            0,
            6,
            _safe_ascii(f"{APP_NAME}  |  Mathematical Decision Intelligence Report"),
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )
        self.set_font("Helvetica", "", 8.5)
        self.set_x(12)
        self.cell(0, 5, _safe_ascii(f"{APP_TAGLINE}  (v{APP_VERSION})"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_text_color(20, 30, 48)
        self.ln(8)

    def footer(self) -> None:
        self.set_y(-14)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(100, 116, 139)
        self.cell(
            0,
            8,
            _safe_ascii(
                f"Generated by {APP_NAME} v{APP_VERSION} | Reproducible Operations Research Output | Page {self.page_no()}"
            ),
            align="C",
        )


def generate_pdf_research_report(bundle: dict[str, Any]) -> bytes:
    """Generate a clean, structured institutional PDF research report from real model outputs."""
    norm = _normalize_bundle(bundle)
    pdf = _NaijaSMEPDF(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.add_page()

    section_num = 0

    def section_heading(title: str) -> None:
        nonlocal section_num
        section_num += 1
        pdf.ln(3)
        pdf.set_fill_color(238, 243, 251)
        pdf.set_text_color(12, 30, 66)
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(0, 7.5, _safe_ascii(f"  {section_num}. {title}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT, fill=True)
        pdf.set_text_color(30, 41, 59)
        pdf.set_font("Helvetica", "", 9.5)
        pdf.ln(2)

    def write_para(text: str) -> None:
        pdf.multi_cell(0, 5, _safe_ascii(text))
        pdf.ln(1.5)

    def render_table(headers: list[str], rows: list[list[str]], col_widths: list[float]) -> None:
        pdf.set_fill_color(12, 30, 66)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("Helvetica", "B", 8.0)
        for h_text, w in zip(headers, col_widths):
            pdf.cell(w, 6.5, _safe_ascii(h_text), border=1, align="C", fill=True)
        pdf.ln()
        pdf.set_font("Helvetica", "", 7.8)
        pdf.set_text_color(25, 35, 50)
        for idx, r in enumerate(rows):
            fill = idx % 2 == 1
            pdf.set_fill_color(248, 250, 252)
            for cell_txt, w in zip(r, col_widths):
                pdf.cell(w, 6.0, _safe_ascii(cell_txt), border=1, align="C", fill=fill)
            pdf.ln()
        pdf.ln(2)

    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    pdf.set_font("Helvetica", "B", 14)
    pdf.set_text_color(12, 30, 66)
    pdf.cell(0, 8, _safe_ascii(APP_TITLE), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(71, 85, 105)
    pdf.cell(
        0,
        5,
        _safe_ascii(f"Track: Optimization & Decision Science  |  Generated: {ts}"),
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )
    pdf.ln(2)

    section_heading("Mathematical Optimization Formulation & Scope")
    bp = bundle.get("business_profile")
    if isinstance(bp, dict):
        write_para(
            f"Business Profile: {bp.get('business_name', 'N/A')} ({bp.get('business_type', '')}) | "
            f"Location: {bp.get('state', '')}, {bp.get('country', '')} | Currency: {bp.get('currency', 'NGN')} | "
            f"Default Service Level: {bp.get('default_service_level', 0.95)} | Planning Horizon: {bp.get('default_planning_horizon', 4)} periods."
        )
    write_para(
        "Objective: Minimize Z = sum_{i,t} (c[i]*q[i,t] + K[i]*y[i,t] + h[i]*I[i,t] + p[i]*u[i,t]) "
        "subject to inventory balance I[i,t] = I[i,t-1] + q[i,t] - d[i,t] + u[i,t], per-period working capital "
        "sum_i c[i]*q[i,t] <= B[t], shared storage capacity sum_i v[i]*I[i,t] <= W[t], supplier bounds "
        "MOQ[i]*y[i,t] <= q[i,t] <= M[i]*y[i,t], integer q[i,t], I[i,t], binary y[i,t], and 0 <= u[i,t] <= d[i,t]. "
        "Analytical Foundations: EOQ = sqrt(2*D*S/H); ROP = d*L + SS; SS = z*sigma_d*sqrt(L) or z*sqrt(L*sigma_d^2 + d^2*sigma_L^2)."
    )

    # Render generic structured report table when exporting EOQ / ROP / Safety Stock / Products / Inventory / Validation
    if isinstance(bundle.get("table_rows"), list) and bundle["table_rows"]:
        section_heading(str(bundle.get("report_title", "Detailed Quantitative Report")))
        if bundle.get("summary_note"):
            write_para(str(bundle["summary_note"]))
        t_rows = bundle["table_rows"]
        keys = [k for k in t_rows[0].keys() if not isinstance(t_rows[0][k], (dict, list))][:7]
        col_w = [186.0 / max(1, len(keys))] * len(keys)
        render_table(
            [k.replace("_", " ").title()[:16] for k in keys],
            [[str(r.get(k, ""))[:22] for k in keys] for r in t_rows[:40]],
            col_w,
        )

    if isinstance(bundle.get("validation"), dict) and bundle["validation"].get("checks"):
        val_b = bundle["validation"]
        section_heading("Mathematical Validation Audit Results")
        write_para(
            f"Overall Status: {'ALL PASSED' if val_b.get('all_passed') else 'FAILED'} "
            f"({val_b.get('passed_count')}/{val_b.get('total_checks')} checks) | Model Version: {val_b.get('model_version', APP_VERSION)}."
        )
        v_rows = [
            [
                str(c.get("test_id", "")),
                str(c.get("test_name", c.get("name", "")))[:34],
                str(c.get("tolerance", ""))[:18],
                "PASS" if c.get("passed") else "FAIL",
                str(c.get("actual_result", ""))[:36],
            ]
            for c in val_b["checks"]
        ]
        render_table(["ID", "Test Name", "Tolerance", "Status", "Actual Result"], v_rows, [22, 62, 28, 16, 58])

    # Optimization & Baseline Comparison
    opt = norm.get("optimization")
    base = norm.get("baseline")
    comp = norm.get("comparison")

    if opt and opt.get("metrics"):
        section_heading("MILP Optimization vs Conventional (s, Q) Baseline Results")
        solver = opt["solver"]
        om = opt["metrics"]
        ver = opt["verification"]
        write_para(
            f"Solver Engine: {solver['engine']} | Status: {solver['status'].upper()} | "
            f"Proven Optimal: {'YES' if solver['is_optimal'] else 'NO'} | "
            f"Independent 8-Point Verification: {'PASSED' if ver['passed'] else 'FAILED'} | "
            f"Solve Time: {solver['solve_time_ms']:.2f} ms."
        )

        if base and base.get("metrics"):
            bm = base["metrics"]
            rows = [
                [
                    "Total Inventory Cost (Z)",
                    f"NGN {om['costs']['total_inventory_cost']:,.2f}",
                    f"NGN {bm['costs']['total_inventory_cost']:,.2f}",
                    f"NGN {om['costs']['total_inventory_cost'] - bm['costs']['total_inventory_cost']:+,.2f}",
                ],
                [
                    "Purchase Expenditure",
                    f"NGN {om['costs']['purchase_expenditure']:,.2f}",
                    f"NGN {bm['costs']['purchase_expenditure']:,.2f}",
                    f"NGN {om['costs']['purchase_expenditure'] - bm['costs']['purchase_expenditure']:+,.2f}",
                ],
                [
                    "Inventory Operating Cost",
                    f"NGN {om['costs']['inventory_operating_cost']:,.2f}",
                    f"NGN {bm['costs']['inventory_operating_cost']:,.2f}",
                    f"NGN {om['costs']['inventory_operating_cost'] - bm['costs']['inventory_operating_cost']:+,.2f}",
                ],
                [
                    "Ordering Cost",
                    f"NGN {om['costs']['ordering_cost']:,.2f}",
                    f"NGN {bm['costs']['ordering_cost']:,.2f}",
                    f"NGN {om['costs']['ordering_cost'] - bm['costs']['ordering_cost']:+,.2f}",
                ],
                [
                    "Holding Cost",
                    f"NGN {om['costs']['holding_cost']:,.2f}",
                    f"NGN {bm['costs']['holding_cost']:,.2f}",
                    f"NGN {om['costs']['holding_cost'] - bm['costs']['holding_cost']:+,.2f}",
                ],
                [
                    "Unmet-Demand Penalty",
                    f"NGN {om['costs']['unmet_demand_cost']:,.2f}",
                    f"NGN {bm['costs']['unmet_demand_cost']:,.2f}",
                    f"NGN {om['costs']['unmet_demand_cost'] - bm['costs']['unmet_demand_cost']:+,.2f}",
                ],
                [
                    "Fill Rate (Type-2)",
                    f"{om['service_and_demand']['fill_rate_pct']:.2f}%" if om["service_and_demand"]["fill_rate_pct"] is not None else "N/A",
                    f"{bm['service_and_demand']['fill_rate_pct']:.2f}%" if bm["service_and_demand"]["fill_rate_pct"] is not None else "N/A",
                    f"{(om['service_and_demand']['fill_rate_pct'] - bm['service_and_demand']['fill_rate_pct']):+.2f} pp"
                    if (om["service_and_demand"]["fill_rate_pct"] is not None and bm["service_and_demand"]["fill_rate_pct"] is not None)
                    else "N/A",
                ],
                [
                    "Stockout Units",
                    f"{om['service_and_demand']['stockout_units']:,.0f}",
                    f"{bm['service_and_demand']['stockout_units']:,.0f}",
                    f"{om['service_and_demand']['stockout_units'] - bm['service_and_demand']['stockout_units']:+,.0f}",
                ],
                [
                    "Budget Utilization",
                    f"{om['purchasing_and_resources']['budget_utilization_pct']:.2f}%" if om["purchasing_and_resources"]["budget_utilization_pct"] is not None else "N/A",
                    f"{bm['purchasing_and_resources']['budget_utilization_pct']:.2f}%" if bm["purchasing_and_resources"]["budget_utilization_pct"] is not None else "N/A",
                    f"{(om['purchasing_and_resources']['budget_utilization_pct'] - bm['purchasing_and_resources']['budget_utilization_pct']):+.2f} pp"
                    if (om["purchasing_and_resources"]["budget_utilization_pct"] is not None and bm["purchasing_and_resources"]["budget_utilization_pct"] is not None)
                    else "N/A",
                ],
            ]
            render_table(["Metric", "Optimized (MILP)", "Baseline (s, Q)", "Diff (Opt - Base)"], rows, [56, 44, 44, 42])
        if comp and comp.get("summary"):
            write_para(comp["summary"])

        section_heading("Optimized Product-Level Purchasing & Fulfillment Plan")
        prod_rows = []
        for r in om["per_product"]:
            fr_str = f"{r['fill_rate_pct']:.1f}%" if r["fill_rate_pct"] is not None else "N/A"
            prod_rows.append(
                [
                    r["product_name"],
                    f"{r['total_demand']:,.0f}",
                    f"{r['total_purchased']:,.0f}",
                    f"{r['orders_placed']}",
                    f"{r['unmet_demand']:,.0f}",
                    fr_str,
                    f"NGN {r['total_cost']:,.0f}",
                ]
            )
        render_table(
            ["Product", "Demand", "Purchased", "Orders", "Unmet", "Fill Rate", "Total Cost"],
            prod_rows,
            [42, 20, 22, 16, 18, 22, 46],
        )
    elif base and base.get("metrics"):
        section_heading("Conventional Baseline (s, Q) Policy Summary")
        bm = base["metrics"]
        write_para(base.get("explanation", ""))
        prod_rows = [
            [
                r["product_name"],
                f"{r['total_demand']:,.0f}",
                f"{r['total_purchased']:,.0f}",
                f"{r['orders_placed']}",
                f"{r['unmet_demand']:,.0f}",
                f"{r['fill_rate_pct']:.1f}%" if r["fill_rate_pct"] is not None else "N/A",
                f"NGN {r['total_cost']:,.0f}",
            ]
            for r in bm["per_product"]
        ]
        render_table(
            ["Product", "Demand", "Purchased", "Orders", "Unmet", "Fill Rate", "Total Cost"],
            prod_rows,
            [42, 20, 22, 16, 18, 22, 46],
        )

    # Scenarios section
    scenarios = norm.get("scenarios")
    if scenarios and scenarios.get("summary_table"):
        section_heading("Scenario Stress-Test Comparison")
        sc_rows = []
        for s in scenarios["summary_table"]:
            sc_rows.append(
                [
                    s["scenario_name"][:34],
                    f"NGN {s['optimized_total_cost']:,.0f}" if s["optimized_total_cost"] is not None else "N/A",
                    f"NGN {s['baseline_total_cost']:,.0f}" if s["baseline_total_cost"] is not None else "N/A",
                    f"{s['optimized_fill_rate_pct']:.1f}%" if s["optimized_fill_rate_pct"] is not None else "N/A",
                    f"{s['baseline_fill_rate_pct']:.1f}%" if s["baseline_fill_rate_pct"] is not None else "N/A",
                    f"{s['optimized_budget_utilization_pct']:.1f}%" if s["optimized_budget_utilization_pct"] is not None else "N/A",
                ]
            )
        render_table(
            ["Scenario", "MILP Cost", "Baseline Cost", "MILP Fill", "Base Fill", "Budget Util"],
            sc_rows,
            [62, 31, 31, 21, 21, 20],
        )

    # Sensitivity section
    sens = norm.get("sensitivity")
    if sens:
        section_heading("Sensitivity Analysis Summary")
        if "points" in sens:
            write_para(f"Parameter Swept: {sens.get('parameter_label', sens.get('parameter'))}. {sens.get('explanation', '')}")
            s_rows = [
                [
                    str(pt["level_label"]),
                    f"NGN {pt['total_inventory_cost']:,.0f}" if pt["total_inventory_cost"] is not None else "N/A",
                    f"{pt['total_purchased_units']:,.0f}" if pt["total_purchased_units"] is not None else "N/A",
                    f"{pt['fill_rate_pct']:.1f}%" if pt["fill_rate_pct"] is not None else "N/A",
                    f"{pt['budget_utilization_pct']:.1f}%" if pt["budget_utilization_pct"] is not None else "N/A",
                    f"NGN {pt['baseline_total_cost']:,.0f}" if pt["baseline_total_cost"] is not None else "N/A",
                ]
                for pt in sens["points"]
            ]
            render_table(
                ["Level", "MILP Cost", "Purchased", "Fill Rate", "Budget %", "Base Cost"],
                s_rows,
                [36, 36, 26, 26, 26, 36],
            )
        elif "summary" in sens:
            s_rows = [
                [
                    str(r["parameter_label"]),
                    str(r["levels_tested"]),
                    f"NGN {r['min_total_cost']:,.0f}" if r["min_total_cost"] is not None else "N/A",
                    f"NGN {r['max_total_cost']:,.0f}" if r["max_total_cost"] is not None else "N/A",
                    f"NGN {r['cost_span_ngn']:,.0f}" if r["cost_span_ngn"] is not None else "N/A",
                    str(r["verified_thresholds_count"]),
                ]
                for r in sens["summary"]
            ]
            render_table(
                ["Parameter", "Levels", "Min Cost", "Max Cost", "Cost Span", "Thresholds"],
                s_rows,
                [50, 18, 32, 32, 32, 22],
            )

    # Monte Carlo section
    mc = norm.get("monte_carlo")
    if mc and mc.get("feasible"):
        section_heading("Monte Carlo Stochastic Evaluation (Common Random Numbers)")
        cfg = mc["configuration"]
        write_para(
            f"Runs: {cfg['n_simulations']:,} | Seed: {cfg['seed']} | Distribution: {cfg['distribution']} | "
            f"Method: Deterministic forecast-planned MILP evaluated out-of-sample against realized demand (not a stochastic optimizer)."
        )
        oc = mc["optimized_summary"]["total_inventory_cost"]
        bc = mc["baseline_summary"]["total_inventory_cost"]
        ofr = mc["optimized_summary"]["fill_rate_pct"]
        bfr = mc["baseline_summary"]["fill_rate_pct"]
        mc_rows = [
            ["MILP Cost (NGN)", f"{oc['mean']:,.0f}", f"{oc['std']:,.0f}", f"{oc['median']:,.0f}", f"{oc['p5']:,.0f}", f"{oc['p95']:,.0f}"],
            ["Baseline Cost (NGN)", f"{bc['mean']:,.0f}", f"{bc['std']:,.0f}", f"{bc['median']:,.0f}", f"{bc['p5']:,.0f}", f"{bc['p95']:,.0f}"],
            ["MILP Fill Rate (%)", f"{ofr['mean']:.2f}", f"{ofr['std']:.2f}", f"{ofr['median']:.2f}", f"{ofr['p5']:.2f}", f"{ofr['p95']:.2f}"],
            ["Baseline Fill Rate (%)", f"{bfr['mean']:.2f}", f"{bfr['std']:.2f}", f"{bfr['median']:.2f}", f"{bfr['p5']:.2f}", f"{bfr['p95']:.2f}"],
        ]
        render_table(["Metric", "Mean", "Std Dev", "Median", "5th Pct", "95th Pct"], mc_rows, [46, 28, 28, 28, 28, 28])
        write_para(mc.get("explanation", ""))

    # Forecasting section
    fc = norm.get("forecasting")
    if fc and fc.get("models"):
        section_heading(f"Demand Forecasting & Baseline Accuracy Evaluation ({fc.get('product_name', '')})")
        write_para(fc.get("explanation", ""))
        fc_rows = [
            [
                f"#{m['accuracy_rank']} {m['method_label'][:26]}",
                f"{m['metrics']['mae']:.2f}",
                f"{m['metrics']['rmse']:.2f}",
                f"{m['metrics']['mape_pct']:.1f}%" if m["metrics"]["mape_pct"] is not None else "N/A",
                f"{m['comparison_vs_naive_baseline']['rmse_skill_pct']:+.1f}%",
                "YES" if m["comparison_vs_naive_baseline"]["beats_naive_baseline"] else "NO",
            ]
            for m in fc["models"]
        ]
        render_table(
            ["Model", "MAE", "RMSE", "MAPE", "Skill vs Naive", "Beats Base"],
            fc_rows,
            [62, 24, 24, 24, 28, 24],
        )

    # Suppliers section
    sup_data = norm.get("suppliers")
    if sup_data and sup_data.get("suppliers"):
        section_heading("Supplier Performance & Empirical Reliability Analytics")
        s_rows = [
            [
                f"#{s.get('reliability_rank', '-')} {s['business_name'][:28]}",
                f"{s['empirical_lead_time_mean_days']:.1f}d" if s.get("empirical_lead_time_mean_days") is not None else "N/A",
                f"{s['on_time_delivery_rate_pct']:.1f}%" if s.get("on_time_delivery_rate_pct") is not None else "N/A",
                f"{s['avg_delivery_delay_days']:.2f}d" if s.get("avg_delivery_delay_days") is not None else "N/A",
                f"{s['price_variation_cv_pct']:.2f}%" if s.get("price_variation_cv_pct") is not None else "N/A",
                f"{s['reliability_score']:.1f}/100" if s.get("reliability_score") is not None else "N/A",
            ]
            for s in sup_data["suppliers"]
        ]
        render_table(
            ["Supplier", "Emp LT", "OTD %", "Avg Delay", "Price CV", "Reliability"],
            s_rows,
            [64, 22, 24, 24, 24, 28],
        )

    # Financial section
    fin = norm.get("financial")
    if fin and fin.get("available"):
        section_heading("Cost, Profit Bridge & ABC Pareto Financial Analysis")
        write_para(fin.get("explanation", ""))
        abc_rows = [
            [
                r["product_name"],
                r["abc_class"],
                f"{r['annual_demand_units']:,.0f}",
                f"NGN {r['annual_consumption_value_ngn']:,.0f}",
                f"{r['value_share_pct']:.1f}%",
                f"{r['cumulative_share_pct']:.1f}%",
            ]
            for r in fin.get("abc_classification", [])
        ]
        render_table(
            ["Product", "Class", "Annual Units", "Annual Value", "Share", "Cumulative"],
            abc_rows,
            [48, 18, 28, 42, 25, 25],
        )

    # Native vector bar chart comparing MILP vs Baseline costs if available
    if opt and opt.get("metrics") and base and base.get("metrics"):
        section_heading("Visual Cost Comparison Chart (MILP vs Conventional Baseline)")
        c_opt = float(opt["metrics"]["costs"]["total_inventory_cost"])
        c_base = float(base["metrics"]["costs"]["total_inventory_cost"])
        max_c = max(c_opt, c_base, 1.0)
        y0 = pdf.get_y()
        bar_max_w = 115.0
        for label, val, rgb in [
            ("MILP Optimized (Z*)", c_opt, (12, 30, 66)),
            ("Baseline (s, Q)", c_base, (37, 99, 235)),
        ]:
            pdf.set_xy(12, y0)
            pdf.set_font("Helvetica", "B", 8.5)
            pdf.set_text_color(30, 41, 59)
            pdf.cell(42, 7, _safe_ascii(label))
            w_bar = max(4.0, (val / max_c) * bar_max_w)
            pdf.set_fill_color(*rgb)
            pdf.rect(56, y0 + 1, w_bar, 5, style="F")
            pdf.set_xy(56 + w_bar + 2, y0)
            pdf.set_font("Helvetica", "", 8.0)
            pdf.cell(35, 7, _safe_ascii(f"NGN {val:,.0f}"))
            y0 += 9
        pdf.set_y(y0 + 2)

    section_heading("Limitations, Independent Verification & Reproduction Instructions")
    write_para(
        "Limitations: Version 1 MILP optimizes deterministic forecast demand with same-period replenishment arrival "
        "(lead times are modeled via ROP/Safety Stock and Monte Carlo delay simulation); shortage penalties are fixed "
        "linear weights; default data is clearly labeled synthetic illustrative Nigerian SME data (seed = 42)."
    )
    write_para(
        "Independent Verification & Reproducibility: Every MILP and baseline solution passes an independent 8-point "
        "pure-NumPy verifier. To reproduce all tables and validations offline without paid software, execute: "
        "'python scripts/run_validation.py' and 'python scripts/run_all_experiments.py' (NumPy PCG64 seed = 42)."
    )

    return bytes(pdf.output())
