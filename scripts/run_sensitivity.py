"""Reproducible Sensitivity Experiment runner -> outputs/sensitivity_expected.json."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from naijasme.config import DEFAULT_SERVICE_LEVEL, OUTPUTS_DIR
from naijasme.engine.data_loader import build_problem_from_dict, load_sample_dataset
from naijasme.engine.sensitivity import run_multi_parameter_sensitivity


def main() -> None:
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    problem = build_problem_from_dict(load_sample_dataset())
    params = ["budget", "demand", "holding_cost", "shortage_penalty", "lead_time", "service_level"]
    res = run_multi_parameter_sensitivity(problem, parameters=params, service_level=DEFAULT_SERVICE_LEVEL)
    out = OUTPUTS_DIR / "sensitivity_expected.json"
    out.write_text(json.dumps(res, indent=2), encoding="utf-8")
    for s in res["summary"]:
        print(f"  {s['parameter_label']:32s} | levels={s['levels_tested']} | "
              f"cost span=NGN {s['cost_span_ngn']:,.0f} | verified thresholds={s['verified_thresholds_count']}")
    print(f"Saved -> {out}")


if __name__ == "__main__":
    main()
