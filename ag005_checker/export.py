"""Enrollment packet export: JSON, CSV and plain-text summary."""


from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Iterable, List

from .models import EligibilityResult

CSV_COLUMNS = [
    "record_id", "checked_at_utc", "ruleset", "input_sha256", "farm_id", "farmer_name", "verdict",
    "prefecture", "region", "area_ha", "project_year", "baseline_documented_years",
    "baseline_cycles", "baseline_avg_days", "planned_start", "planned_end", "planned_days",
    "extension_days", "heading_date", "drainage_condition", "straw_incorporation_pct",
    "compost_t_per_10a", "ef_baseline_kgCH4C_ha_yr", "ef_project_kgCH4C_ha_yr", "reduction_factor",
    "gwp_ch4", "er_tco2e_yr", "estimate_status", "price_jpy_per_tco2e", "revenue_jpy_yr",
    "ef_table_status", "hard_fails", "actions_required"]


def result_to_row(r: EligibilityResult) -> dict:
    e = r.estimate or {}
    f = r.farm
    return {
        "record_id": r.record_id, "checked_at_utc": r.checked_at_utc, "ruleset": r.ruleset,
        "input_sha256": r.input_sha256, "farm_id": f.farm_id, "farmer_name": f.farmer_name or "",
        "verdict": r.verdict.value, "prefecture": f.prefecture, "region": r.region or "",
        "area_ha": f.area_ha, "project_year": r.baseline["project_year"],
        "baseline_documented_years": ";".join(map(str, r.baseline["documented_years"])),
        "baseline_cycles": r.baseline["documented_cycles"],
        "baseline_avg_days": r.baseline["average_days"] if r.baseline["average_days"] is not None else "",
        "planned_start": r.planned["start_date"], "planned_end": r.planned["end_date"],
        "planned_days": r.planned["planned_days"],
        "extension_days": r.planned["extension_days"] if r.planned["extension_days"] is not None else "",
        "heading_date": f.planned_drainage.heading_date.isoformat(),
        "drainage_condition": e.get("drainage_condition", ""),
        "straw_incorporation_pct": e.get("straw_incorporation_pct", ""),
        "compost_t_per_10a": f.compost_t_per_10a,
        "ef_baseline_kgCH4C_ha_yr": e.get("ef_baseline_kgCH4C_ha_yr", ""),
        "ef_project_kgCH4C_ha_yr": e.get("ef_project_kgCH4C_ha_yr", ""),
        "reduction_factor": e.get("reduction_factor", ""), "gwp_ch4": e.get("gwp_ch4", ""),
        "er_tco2e_yr": e.get("er_tco2e_yr", ""), "estimate_status": e.get("status", ""),
        "price_jpy_per_tco2e": e.get("price_jpy_per_tco2e") if e.get("price_jpy_per_tco2e") is not None else "",
        "revenue_jpy_yr": e.get("revenue_jpy_yr") if e.get("revenue_jpy_yr") is not None else "",
        "ef_table_status": e.get("ef_table_status", ""),
        "hard_fails": ";".join(x.code for x in r.hard_fails),
        "actions_required": ";".join(x.code for x in r.actions),
    }


def to_json(results: Iterable[EligibilityResult]) -> str:
    return json.dumps({"packets": [r.to_dict() for r in results]}, indent=2, ensure_ascii=False)


def to_csv(results: Iterable[EligibilityResult]) -> str:
    import io
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=CSV_COLUMNS, lineterminator="\n")
    w.writeheader()
    for r in results:
        w.writerow(result_to_row(r))
    return buf.getvalue()


def summary_text(r: EligibilityResult) -> str:
    f = r.farm
    L = [f"AG-005 APPLICABILITY CHECK - {f.farm_id}" + (f" ({f.farmer_name})" if f.farmer_name else ""),
         f"Verdict : {r.verdict.label} [{r.verdict.value}]",
         f"Checked : {r.checked_at_utc}   Record: {r.record_id}",
         f"Ruleset : {r.ruleset}   Checker v{r.checker_version}   Input SHA-256: {r.input_sha256[:16]}...",
         f"Field   : {f.prefecture} ({r.region or 'region n/a'}), {f.area_ha} ha, project year {r.baseline['project_year']}"]
    avg = r.baseline["average_days"]
    L.append(f"Drainage: baseline avg {avg if avg is not None else 'n/a'} d -> planned {r.planned['planned_days']} d "
             f"(extension {r.planned['extension_days'] if r.planned['extension_days'] is not None else 'n/a'} d, need +7)")
    L.append("")
    sym = {"PASS": "[ok]  ", "HARD_FAIL": "[FAIL]", "ACTION_REQUIRED": "[FIX] ", "INFO": "[info]"}
    for x in r.findings:
        L.append(f"{sym[x.severity.value]} {x.message}")
        if x.action:
            L.append(f"        -> {x.action}")
    e = r.estimate
    if e:
        L += ["", f"CREDIT ESTIMATE ({e['status']})",
              f"  EF baseline {e['ef_baseline_kgCH4C_ha_yr']} -> project {e['ef_project_kgCH4C_ha_yr']} kg-CH4-C/ha/yr "
              f"(x{1 - e['reduction_factor']:.2f}); drainage condition: {e['drainage_condition']}",
              f"  EM_BL {e['em_baseline_tco2e_yr']} - EM_PJ {e['em_project_tco2e_yr']} = ER {e['er_tco2e_yr']} tCO2e/yr",
              ]
        if e["revenue_jpy_yr"] is not None:
            L.append(f"  Revenue at JPY {e['price_jpy_per_tco2e']:,.0f}/t: JPY {e['revenue_jpy_yr']:,.0f}/yr")
        L += [f"  WARNING: {w}" for w in e["warnings"]]
    return "\n".join(L) + "\n"


def export_all(results: List[EligibilityResult], outdir) -> List[Path]:
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    p = out / "enrollment_packets.json"; p.write_text(to_json(results), encoding="utf-8"); paths.append(p)
    p = out / "enrollment_packets.csv"; p.write_text(to_csv(results), encoding="utf-8", newline=""); paths.append(p)
    p = out / "summary.txt"
    p.write_text("\n" + ("=" * 78 + "\n").join(summary_text(r) for r in results), encoding="utf-8")
    paths.append(p)
    return paths
