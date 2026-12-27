/**
 * Formatting helpers, badges, zero-denominator safe displays, and Markdown renderer.
 */
const Fmt = (() => {
  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function ngn(val, decimals = 2) {
    if (val === null || val === undefined || Number.isNaN(Number(val))) return "N/A";
    const n = Number(val);
    const sign = n < 0 ? "-" : "";
    return (
      sign +
      "\u20A6" +
      Math.abs(n).toLocaleString("en-NG", {
        minimumFractionDigits: decimals,
        maximumFractionDigits: decimals,
      })
    );
  }

  function num(val, decimals = 2) {
    if (val === null || val === undefined || Number.isNaN(Number(val))) return "N/A";
    return Number(val).toLocaleString("en-US", {
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals,
    });
  }

  function int(val) {
    if (val === null || val === undefined || Number.isNaN(Number(val))) return "N/A";
    return Math.round(Number(val)).toLocaleString("en-US");
  }

  function pct(val, decimals = 2, zeroStatus = null) {
    if (val === null || val === undefined || Number.isNaN(Number(val))) {
      return zeroStatus ? `N/A (${zeroStatus})` : "N/A";
    }
    return `${Number(val).toFixed(decimals)}%`;
  }

  function signedNgn(val) {
    if (val === null || val === undefined || Number.isNaN(Number(val))) return "N/A";
    const sign = val > 0 ? "+" : val < 0 ? "-" : "";
    return `${sign}${ngn(Math.abs(val), 2)}`;
  }

  function solverBadge(solver) {
    if (!solver) return `<span class="pill pill-neutral">Not Run</span>`;
    if (solver.is_optimal) {
      return `<span class="pill pill-success">PROVEN OPTIMAL</span>`;
    }
    if (solver.status === "feasible_suboptimal") {
      return `<span class="pill pill-warning">FEASIBLE (NOT PROVEN OPTIMAL)</span>`;
    }
    if (solver.status === "infeasible") {
      return `<span class="pill pill-danger">INFEASIBLE MODEL</span>`;
    }
    return `<span class="pill pill-danger">${esc(String(solver.status || "ERROR").toUpperCase())}</span>`;
  }

  function verifyBadge(verification) {
    if (!verification) return `<span class="pill pill-neutral">Unverified</span>`;
    if (verification.passed) {
      return `<span class="pill pill-success">8/8 CHECKS VERIFIED</span>`;
    }
    const passed = (verification.checks || []).filter((c) => c.passed).length;
    const total = (verification.checks || []).length;
    return `<span class="pill pill-danger">VERIFICATION FAILED (${passed}/${total})</span>`;
  }

  /** Lightweight, safe Markdown-to-HTML renderer for formal research documents. */
  function renderMarkdown(md) {
    const lines = String(md || "").replace(/\r\n/g, "\n").split("\n");
    let html = "";
    let inList = false;
    let inCode = false;
    let tableRows = [];

    function flushList() {
      if (inList) {
        html += "</ul>";
        inList = false;
      }
    }

    function inlineFormat(text) {
      // Preserve inline/display math tokens cleanly so KaTeX auto-render can typeset them
      const mathTokens = [];
      let protectedText = String(text ?? "").replace(/\$\$(.+?)\$\$|\$([^$\n]+)\$/g, (match) => {
        const idx = mathTokens.length;
        mathTokens.push(match);
        return `@@MATH_${idx}@@`;
      });

      let s = esc(protectedText);
      s = s.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
      s = s.replace(/(?<!\*)\*([^*]+?)\*(?!\*)/g, "<em>$1</em>");
      s = s.replace(/`([^`]+)`/g, "<code>$1</code>");
      s = s.replace(/@@MATH_(\d+)@@/g, (_, idx) => {
        const raw = mathTokens[Number(idx)];
        if (raw.startsWith("$$")) {
          return `<div class="equation-box">${esc(raw)}</div>`;
        }
        return `<span class="math-inline">${esc(raw)}</span>`;
      });
      return s;
    }

    function flushTable() {
      if (!tableRows.length) return;
      const clean = tableRows.filter((r) => !/^\|[\s\-:|]+\|$/.test(r.trim()));
      if (!clean.length) {
        tableRows = [];
        return;
      }
      const parseRow = (r) =>
        r
          .trim()
          .replace(/^\|/, "")
          .replace(/\|$/, "")
          .split("|")
          .map((c) => c.trim());
      const head = parseRow(clean[0]);
      const body = clean.slice(1).map(parseRow);
      html += `<div class="table-wrap" style="margin:12px 0;"><table><thead><tr>${head
        .map((h) => `<th>${inlineFormat(h)}</th>`)
        .join("")}</tr></thead><tbody>${body
        .map((r) => `<tr>${r.map((c) => `<td>${inlineFormat(c)}</td>`).join("")}</tr>`)
        .join("")}</tbody></table></div>`;
      tableRows = [];
    }

    for (let idx = 0; idx < lines.length; idx++) {
      const line = lines[idx];
      if (line.trim().startsWith("```")) {
        flushList();
        flushTable();
        if (!inCode) {
          html += "<pre>";
          inCode = true;
        } else {
          html += "</pre>";
          inCode = false;
        }
        continue;
      }
      if (inCode) {
        html += esc(line) + "\n";
        continue;
      }
      if (line.trim().startsWith("|") && line.trim().endsWith("|")) {
        flushList();
        tableRows.push(line);
        continue;
      } else {
        flushTable();
      }
      const t = line.trim();
      if (!t) {
        flushList();
        continue;
      }
      if (t.startsWith("$$") && t.endsWith("$$") && t.length > 4) {
        flushList();
        html += `<div class="equation-box">${esc(t)}</div>`;
        continue;
      }
      if (t.startsWith("### ")) {
        flushList();
        html += `<h3>${inlineFormat(t.slice(4))}</h3>`;
      } else if (t.startsWith("## ")) {
        flushList();
        html += `<h2>${inlineFormat(t.slice(3))}</h2>`;
      } else if (t.startsWith("# ")) {
        flushList();
        html += `<h1>${inlineFormat(t.slice(2))}</h1>`;
      } else if (t.startsWith("> ")) {
        flushList();
        html += `<blockquote>${inlineFormat(t.slice(2))}</blockquote>`;
      } else if (t.startsWith("- ") || t.startsWith("* ") || /^\d+\.\s/.test(t)) {
        if (!inList) {
          html += "<ul>";
          inList = true;
        }
        const itemText = t.replace(/^([-*]|\d+\.)\s+/, "");
        html += `<li>${inlineFormat(itemText)}</li>`;
      } else if (t === "---") {
        flushList();
        html += `<hr style="border:none;border-top:1px solid var(--border-subtle);margin:16px 0;" />`;
      } else {
        flushList();
        html += `<p>${inlineFormat(t)}</p>`;
      }
    }
    flushList();
    flushTable();
    if (inCode) html += "</pre>";
    return html;
  }

  return { esc, ngn, num, int, pct, signedNgn, solverBadge, verifyBadge, renderMarkdown };
})();
