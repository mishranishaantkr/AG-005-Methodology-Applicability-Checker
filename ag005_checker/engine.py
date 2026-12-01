"""Orchestrates checks -> verdict -> estimate."""


from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from . import RULESET, __version__, calculator, rules
from .models import EligibilityResult, FarmInput, Finding, Severity, Verdict
from .parameters import EmissionFactorTable


def assess(farm: FarmInput, table: Optional[EmissionFactorTable] = None,
           price_jpy_per_t: Optional[float] = None, now: Optional[datetime] = None) -> EligibilityResult:
    table = table or EmissionFactorTable.load()
    findings, baseline, planned, region = rules.run_checks(farm)

    if any(f.severity == Severity.HARD_FAIL for f in findings):
        verdict = Verdict.INELIGIBLE
    elif any(f.severity == Severity.ACTION_REQUIRED for f in findings):
        verdict = Verdict.CONDITIONALLY_ELIGIBLE
    else:
        verdict = Verdict.ELIGIBLE

    est = None
    if verdict != Verdict.INELIGIBLE and region is not None:
        pct = farm.straw_incorporation_pct
        if pct is None and farm.prefectural_avg_yield_kg_per_10a is not None \
                and farm.straw_removed_kg_per_10a is not None:
            pct = calculator.straw_incorporation_pct(farm.prefectural_avg_yield_kg_per_10a,
                                                     farm.straw_removed_kg_per_10a)
        assumed_no_straw = pct is None
        pct = pct or 0.0
        use_meas = (farm.measured_water_requirement_mm_per_day is not None
                    and farm.measurement_rain_free_evidence)
        if farm.measured_water_requirement_mm_per_day is not None and not use_meas:
            findings.append(Finding("MEASUREMENT_IGNORED", Severity.INFO, "AG-005 Note 3",
                                    "Water-requirement measurement ignored: no evidence of a rain-free "
                                    "24 h period (e.g. AMeDAS data). Default drainage condition used."))
        est = calculator.estimate(farm.area_ha, region, table, straw_pct=pct,
                                  compost_t_10a=farm.compost_t_per_10a,
                                  measured_mm_per_day=farm.measured_water_requirement_mm_per_day,
                                  use_measurement=use_meas, price_jpy_per_t=price_jpy_per_t)
        est["status"] = "FINAL" if verdict == Verdict.ELIGIBLE else "PROVISIONAL (valid only once required actions are fixed)"
        if assumed_no_straw:
            est["warnings"].append("Straw incorporation not supplied: assumed 0% ('no application' factor).")

    now = now or datetime.now(timezone.utc)
    return EligibilityResult(
        record_id=str(uuid.uuid4()), checked_at_utc=now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        input_sha256=farm.sha256(), ruleset=RULESET, checker_version=__version__, farm=farm,
        verdict=verdict, findings=findings, baseline=baseline, planned=planned, region=region, estimate=est)
