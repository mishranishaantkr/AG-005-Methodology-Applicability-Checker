"""Eligibility rules for AG-005 Ver. 2.0 and the general J-Credit entry conditions."""

from __future__ import annotations

import math
from datetime import date
from typing import Any, Dict, List, Tuple

from . import prefectures
from .models import FarmInput, Finding, Severity
from .parameters import (MAX_ACTIVITY_AGE_DAYS, MIN_BASELINE_YEARS, MIN_EXTENSION_DAYS)

R_SCOPE = "Scope / general J-Credit rule"
R_C1 = "AG-005 Criterion 1"
R_C2 = "AG-005 Criterion 2"

_RICE_NAMES = {"paddy rice", "paddy", "rice", "paddy-rice", "wet rice", "lowland rice"}


def baseline_summary(farm: FarmInput) -> Dict[str, Any]:
    """Average mid-season drainage days over documented prior cycles (Criterion 1).

    Multiple cycles in one year are summed over all cycles and divided by the number of cycles.
    Only records with farm-management evidence, from years before the project year, count.
    """
    py = farm.project_year
    prior = [r for r in farm.baseline_records if r.year < py]
    documented = [r for r in prior if r.evidence_available]
    years = sorted({r.year for r in documented}, reverse=True)
    total = sum(r.duration_days for r in documented)
    avg = (total / len(documented)) if documented else None
    return {"project_year": py, "records_supplied": len(farm.baseline_records),
            "records_ignored_not_prior": len(farm.baseline_records) - len(prior),
            "records_without_evidence": len(prior) - len(documented),
            "documented_cycles": len(documented), "documented_years": years,
            "total_drainage_days": total,
            "average_days": round(avg, 4) if avg is not None else None}


def run_checks(farm: FarmInput) -> Tuple[List[Finding], Dict[str, Any], Dict[str, Any], str]:
    """Return (findings, baseline_summary, planned_summary, region_or_None)."""
    F: List[Finding] = []
    add = lambda *a, **k: F.append(Finding(*a, **k))  # noqa: E731

    # ---- 1. Location in Japan -------------------------------------------------------
    region = None
    country_ok = farm.country.strip().lower() in {"japan", "jp", "jpn", "nippon", "nihon"}
    if not country_ok:
        add("LOCATION_OUTSIDE_JAPAN", Severity.HARD_FAIL, R_SCOPE,
            f"Field is in '{farm.country}'. The J-Credit Scheme only covers projects in Japan.",
            "No fix possible: this field cannot enrol in an AG-005 project.")
    else:
        canon, region = prefectures.lookup(farm.prefecture)
        if region is None:
            add("PREFECTURE_UNRECOGNISED", Severity.ACTION_REQUIRED, R_SCOPE,
                f"Prefecture '{farm.prefecture}' is not one of Japan's 47 prefectures.",
                "Correct the prefecture name (needed to pick the regional emission factor).")
        else:
            add("LOCATION_OK", Severity.PASS, R_SCOPE,
                f"Located in {canon} prefecture ({region} region), Japan.")

    # ---- 2. Paddy rice crop -----------------------------------------------------------
    if farm.crop.strip().lower() not in _RICE_NAMES:
        add("CROP_NOT_PADDY_RICE", Severity.HARD_FAIL, R_SCOPE,
            f"Crop '{farm.crop}' is not paddy rice; AG-005 only covers mid-season drainage in paddy rice.",
            "No fix possible for this crop.")
    else:
        add("CROP_OK", Severity.PASS, R_SCOPE, "Crop is paddy rice.")

    # ---- 3. Overlapping carbon schemes ------------------------------------------------
    schemes = [s for s in farm.other_carbon_schemes if s.strip()]
    if schemes:
        add("OVERLAPPING_CARBON_SCHEME", Severity.HARD_FAIL, R_SCOPE,
            "Field is already enrolled in another carbon scheme: " + ", ".join(schemes) + ".",
            "Double counting is not allowed. Only possible if the field is formally withdrawn from the "
            "other scheme before entry - re-run the check once that is confirmed in writing.")
    else:
        add("NO_OVERLAP", Severity.PASS, R_SCOPE, "No overlapping carbon scheme declared.")

    # ---- 4. Timing vs heading ---------------------------------------------------------
    p = farm.planned_drainage
    if p.start_date >= p.heading_date:
        add("DRAINAGE_AFTER_HEADING", Severity.HARD_FAIL, R_C1,
            f"Planned drainage starts {p.start_date} on/after the expected heading date {p.heading_date}. "
            "Mid-season drainage must take place before the heading stage (shussui).",
            "Drainage after heading does not qualify as mid-season drainage.")
    elif p.end_date >= p.heading_date:
        add("DRAINAGE_OVERRUNS_HEADING", Severity.ACTION_REQUIRED, R_C1,
            f"Planned drainage ends {p.end_date}, which is not before the expected heading date "
            f"{p.heading_date}.",
            "Move the drainage window earlier so that it ends before heading.")
    else:
        add("DRAINAGE_BEFORE_HEADING", Severity.PASS, R_C1,
            f"Planned drainage ({p.start_date} to {p.end_date}) finishes before heading ({p.heading_date}).")
    # ---- 5. Baseline records -----------------------------------------------------------
    base = baseline_summary(farm)
    n_years = len(base["documented_years"])
    if base["records_without_evidence"]:
        add("BASELINE_RECORDS_UNDOCUMENTED", Severity.ACTION_REQUIRED, R_C1,
            f"{base['records_without_evidence']} baseline record(s) have no farm-management evidence and "
            "were excluded.",
            "Provide farm management records (or water-management-system logs) for those cycles.")
    if base["records_ignored_not_prior"]:
        add("BASELINE_RECORDS_NOT_PRIOR", Severity.INFO, R_C1,
            f"{base['records_ignored_not_prior']} record(s) dated in/after the project year {base['project_year']} "
            "were ignored (baseline = years before project implementation).")
    if n_years < MIN_BASELINE_YEARS:
        add("BASELINE_RECORDS_MISSING", Severity.ACTION_REQUIRED, R_C1,
            f"Only {n_years} documented prior year(s) of mid-season drainage records; at least "
            f"{MIN_BASELINE_YEARS} are required.",
            f"Collect farm management records showing the drainage start date, end date and number of days "
            f"for the {MIN_BASELINE_YEARS} most recent years before {base['project_year']}.")
    else:
        add("BASELINE_RECORDS_OK", Severity.PASS, R_C1,
            f"{n_years} documented prior years ({', '.join(map(str, base['documented_years']))}); "
            f"average mid-season drainage = {base['average_days']:.2f} days over "
            f"{base['documented_cycles']} cycle(s).")

    # ---- 6. +7 day extension -----------------------------------------------------------
    planned = {"start_date": p.start_date.isoformat(), "end_date": p.end_date.isoformat(),
               "planned_days": p.duration_days, "required_extension_days": MIN_EXTENSION_DAYS,
               "extension_days": None, "minimum_planned_days_required": None}
    avg = base["average_days"]
    if avg is not None:
        ext = p.duration_days - avg
        planned["extension_days"] = round(ext, 4)
        need = math.ceil(avg + MIN_EXTENSION_DAYS - 1e-9)
        planned["minimum_planned_days_required"] = need
        if ext + 1e-9 >= MIN_EXTENSION_DAYS:
            add("EXTENSION_OK", Severity.PASS, R_C1,
                f"Planned {p.duration_days} consecutive days = baseline average {avg:.2f} + {ext:.2f} days "
                f"(>= +{MIN_EXTENSION_DAYS} required).")
        else:
            add("EXTENSION_TOO_SHORT", Severity.ACTION_REQUIRED, R_C1,
                f"Planned drainage of {p.duration_days} days is only +{ext:.2f} days over the baseline "
                f"average of {avg:.2f}; at least +{MIN_EXTENSION_DAYS} is required.",
                f"Extend the single, continuous drainage period to at least {need} days "
                f"(add {max(need - p.duration_days, 0)} more day(s)) before the season begins.")
    else:
        add("EXTENSION_NOT_ASSESSABLE", Severity.INFO, R_C1,
            "Extension cannot be measured until documented baseline drainage days are available.")

    # ---- 7. Criterion 2: legal compliance ----------------------------------------------
    if farm.legal_compliance_confirmed:
        add("LEGAL_OK", Severity.PASS, R_C2, "Compliance with applicable laws has been confirmed.")
    else:
        add("LEGAL_COMPLIANCE_UNCONFIRMED", Severity.ACTION_REQUIRED, R_C2,
            "Environmental/social-consideration (legal compliance) check has not been confirmed.",
            "Check the laws listed under Criterion 2 (e.g. Agricultural Land Act, Water Pollution Prevention "
            "Act, Environmental Impact Assessment Act) and confirm compliance, assessments and permits.")

    # ---- 8. Water-management-system records ----------------------------------------------
    if farm.uses_water_management_system:
        if farm.wms_records_equivalent_confirmed is True:
            add("WMS_RECORDS_OK", Severity.PASS, R_C1,
                "Water-management-system logs confirmed as equivalent to opening/closing intake and outlet.")
        else:
            add("WMS_RECORDS_UNCONFIRMED", Severity.ACTION_REQUIRED, R_C1,
                "Field uses a water management system, but records showing the system was configured "
                "equivalently to closing the intake / opening the outlet are not confirmed.",
                "Export the system's configuration/level-setting logs for the baseline and project periods.")

    # ---- 9. Activity start vs entry -------------------------------------------------------
    eff_start = farm.activity_start_date or p.start_date
    age = (farm.enrollment_date - eff_start).days
    if age > MAX_ACTIVITY_AGE_DAYS:
        add("ACTIVITY_STARTED_TOO_EARLY", Severity.HARD_FAIL, R_SCOPE,
            f"Prolonged drainage started {eff_start}, {age} days before enrolment "
            f"({farm.enrollment_date}); the limit is 2 years (730 days).",
            "Activities that began more than 2 years before entry cannot be registered.")
    else:
        add("ACTIVITY_START_OK", Severity.PASS, R_SCOPE,
            "Activity start is within 2 years of enrolment (or has not started yet).")

    # ---- 10. Certification period start (informational) -----------------------------------
    y = farm.enrollment_date.year
    add("CERT_PERIOD_START", Severity.INFO, "AG-005 Section 7",
        f"Calendar-year basis: certification period may start on {date(y, 1, 1)} or {date(y + 1, 1, 1)} "
        "(first day of the year of, or following, the registration application).")
    return F, base, planned, region
