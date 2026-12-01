"""Data models + input validation (stdlib only; no third-party dependencies)."""


from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import date
from enum import Enum
from typing import Any, Dict, List, Optional


class InputValidationError(ValueError):
    def __init__(self, errors: List[str]):
        self.errors = list(errors)
        super().__init__("; ".join(self.errors))


class Verdict(str, Enum):
    ELIGIBLE = "ELIGIBLE"
    CONDITIONALLY_ELIGIBLE = "CONDITIONALLY_ELIGIBLE"
    INELIGIBLE = "INELIGIBLE"

    @property
    def label(self) -> str:
        return {"ELIGIBLE": "PASS", "CONDITIONALLY_ELIGIBLE": "FIX NEEDED",
                "INELIGIBLE": "FAIL"}[self.value]


class Severity(str, Enum):
    HARD_FAIL = "HARD_FAIL"
    ACTION_REQUIRED = "ACTION_REQUIRED"
    INFO = "INFO"
    PASS = "PASS"


@dataclass
class Finding:
    code: str
    severity: Severity
    rule: str
    message: str
    action: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {"code": self.code, "severity": self.severity.value, "rule": self.rule,
                "message": self.message, "action": self.action}


# ---------------------------------------------------------------- parsing helpers
def _parse_date(v: Any, name: str, errs: List[str], required: bool = True) -> Optional[date]:
    if v is None or v == "":
        if required:
            errs.append(f"{name}: required (YYYY-MM-DD)")
        return None
    if isinstance(v, date):
        return v
    try:
        return date.fromisoformat(str(v))
    except ValueError:
        errs.append(f"{name}: '{v}' is not a valid ISO date (YYYY-MM-DD)")
        return None


def _parse_num(v: Any, name: str, errs: List[str], *, required=False, minimum=None,
               maximum=None, strictly_positive=False) -> Optional[float]:
    if v is None:
        if required:
            errs.append(f"{name}: required")
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        errs.append(f"{name}: must be a number, got {v!r}")
        return None
    if strictly_positive and v <= 0:
        errs.append(f"{name}: must be > 0")
        return None
    if minimum is not None and v < minimum:
        errs.append(f"{name}: must be >= {minimum}")
        return None
    if maximum is not None and v > maximum:
        errs.append(f"{name}: must be <= {maximum}")
        return None
    return float(v)


def _parse_bool(v: Any, name: str, errs: List[str], default: Optional[bool]) -> Optional[bool]:
    if v is None:
        return default
    if isinstance(v, bool):
        return v
    errs.append(f"{name}: must be true or false, got {v!r}")
    return default


def _parse_str(v: Any, name: str, errs: List[str], required=True, default: Optional[str] = None):
    if v is None or (isinstance(v, str) and not v.strip()):
        if required and default is None:
            errs.append(f"{name}: required")
        return default
    if not isinstance(v, str):
        errs.append(f"{name}: must be text, got {v!r}")
        return default
    return v.strip()


def _unknown_keys(d: dict, allowed: set, prefix: str, errs: List[str]):
    for k in d:
        if k not in allowed:
            errs.append(f"{prefix}{k}: unknown field (typo?)")


# ---------------------------------------------------------------- input models
@dataclass
class DrainageRecord:
    """One documented mid-season drainage in a past cultivation cycle."""
    year: int
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    days: Optional[int] = None
    cycle: int = 1
    evidence_available: bool = True

    _KEYS = {"year", "start_date", "end_date", "days", "cycle", "evidence_available"}

    @property
    def duration_days(self) -> int:
        """Drainage days. With dates: inclusive count of start..end (documented assumption)."""
        if self.start_date and self.end_date:
            return (self.end_date - self.start_date).days + 1
        return int(self.days or 0)

    @classmethod
    def from_dict(cls, d: dict, prefix: str, errs: List[str]) -> "DrainageRecord":
        if not isinstance(d, dict):
            errs.append(f"{prefix}: must be an object")
            return cls(year=0)
        _unknown_keys(d, cls._KEYS, prefix + ".", errs)
        y = d.get("year")
        if isinstance(y, bool) or not isinstance(y, int) or not (1900 <= y <= 2100):
            errs.append(f"{prefix}.year: must be an integer year")
            y = 0
        sd = _parse_date(d.get("start_date"), f"{prefix}.start_date", errs, required=False)
        ed = _parse_date(d.get("end_date"), f"{prefix}.end_date", errs, required=False)
        days = d.get("days")
        if days is not None and (isinstance(days, bool) or not isinstance(days, int) or days < 0):
            errs.append(f"{prefix}.days: must be a non-negative integer")
            days = None
        if (sd is None) != (ed is None):
            errs.append(f"{prefix}: give both start_date and end_date (or only 'days')")
        elif sd and ed:
            if ed < sd:
                errs.append(f"{prefix}: end_date is before start_date")
            elif days is not None and days != (ed - sd).days + 1:
                errs.append(f"{prefix}: 'days' ({days}) disagrees with dates "
                            f"({(ed - sd).days + 1} days inclusive)")
        elif days is None:
            errs.append(f"{prefix}: need start_date+end_date or 'days'")
        cyc = d.get("cycle", 1)
        if isinstance(cyc, bool) or not isinstance(cyc, int) or cyc < 1:
            errs.append(f"{prefix}.cycle: must be an integer >= 1")
            cyc = 1
        ev = _parse_bool(d.get("evidence_available"), f"{prefix}.evidence_available", errs, True)
        return cls(year=y, start_date=sd, end_date=ed, days=days, cycle=cyc, evidence_available=bool(ev))

    def to_dict(self) -> dict:
        return {"year": self.year, "cycle": self.cycle,
                "start_date": self.start_date.isoformat() if self.start_date else None,
                "end_date": self.end_date.isoformat() if self.end_date else None,
                "days": self.duration_days, "evidence_available": self.evidence_available}


@dataclass
class PlannedDrainage:
    start_date: date
    end_date: date
    heading_date: date                    # earliest expected heading (shussui) date
    heading_date_end: Optional[date] = None

    _KEYS = {"start_date", "end_date", "heading_date", "heading_date_end"}

    @property
    def duration_days(self) -> int:
        return (self.end_date - self.start_date).days + 1

    @classmethod
    def from_dict(cls, d: Any, errs: List[str]) -> Optional["PlannedDrainage"]:
        p = "planned_drainage"
        if not isinstance(d, dict):
            errs.append(f"{p}: required object with start_date, end_date, heading_date")
            return None
        _unknown_keys(d, cls._KEYS, p + ".", errs)
        s = _parse_date(d.get("start_date"), f"{p}.start_date", errs)
        e = _parse_date(d.get("end_date"), f"{p}.end_date", errs)
        h = _parse_date(d.get("heading_date"), f"{p}.heading_date", errs)
        he = _parse_date(d.get("heading_date_end"), f"{p}.heading_date_end", errs, required=False)
        if s and e and e < s:
            errs.append(f"{p}: end_date is before start_date")
        if h and he and he < h:
            errs.append(f"{p}: heading_date_end is before heading_date")
        if not (s and e and h) or (s and e and e < s):
            return None
        return cls(s, e, h, he)

    def to_dict(self) -> dict:
        return {"start_date": self.start_date.isoformat(), "end_date": self.end_date.isoformat(),
                "heading_date": self.heading_date.isoformat(),
                "heading_date_end": self.heading_date_end.isoformat() if self.heading_date_end else None,
                "days": self.duration_days}


@dataclass
class FarmInput:
    farm_id: str
    prefecture: str
    area_ha: float
    enrollment_date: date
    planned_drainage: PlannedDrainage
    country: str = "Japan"
    farmer_name: Optional[str] = None
    crop: str = "paddy rice"
    activity_start_date: Optional[date] = None
    baseline_records: List[DrainageRecord] = field(default_factory=list)
    other_carbon_schemes: List[str] = field(default_factory=list)
    legal_compliance_confirmed: bool = False
    uses_water_management_system: bool = False
    wms_records_equivalent_confirmed: Optional[bool] = None
    straw_incorporation_pct: Optional[float] = None
    prefectural_avg_yield_kg_per_10a: Optional[float] = None
    straw_removed_kg_per_10a: Optional[float] = None
    compost_t_per_10a: float = 0.0
    measured_water_requirement_mm_per_day: Optional[float] = None
    measurement_rain_free_evidence: bool = False

    _KEYS = {"farm_id", "prefecture", "area_ha", "enrollment_date", "planned_drainage", "country",
             "farmer_name", "crop", "activity_start_date", "baseline_records", "other_carbon_schemes",
             "legal_compliance_confirmed", "uses_water_management_system",
             "wms_records_equivalent_confirmed", "straw_incorporation_pct",
             "prefectural_avg_yield_kg_per_10a", "straw_removed_kg_per_10a", "compost_t_per_10a",
             "measured_water_requirement_mm_per_day", "measurement_rain_free_evidence"}

    @property
    def project_year(self) -> int:
        return self.planned_drainage.start_date.year

    @classmethod
    def from_dict(cls, d: Any) -> "FarmInput":
        errs: List[str] = []
        if not isinstance(d, dict):
            raise InputValidationError(["farm record must be a JSON object"])
        _unknown_keys(d, cls._KEYS, "", errs)
        farm_id = _parse_str(d.get("farm_id"), "farm_id", errs)
        pref = _parse_str(d.get("prefecture"), "prefecture", errs)
        area = _parse_num(d.get("area_ha"), "area_ha", errs, required=True, strictly_positive=True)
        enrol = _parse_date(d.get("enrollment_date"), "enrollment_date", errs)
        planned = PlannedDrainage.from_dict(d.get("planned_drainage"), errs)
        country = _parse_str(d.get("country"), "country", errs, required=False, default="Japan")
        name = _parse_str(d.get("farmer_name"), "farmer_name", errs, required=False, default=None)
        crop = _parse_str(d.get("crop"), "crop", errs, required=False, default="paddy rice")
        act = _parse_date(d.get("activity_start_date"), "activity_start_date", errs, required=False)

        recs: List[DrainageRecord] = []
        raw = d.get("baseline_records", [])
        if not isinstance(raw, list):
            errs.append("baseline_records: must be a list")
        else:
            for i, r in enumerate(raw):
                recs.append(DrainageRecord.from_dict(r, f"baseline_records[{i}]", errs))

        schemes = d.get("other_carbon_schemes", [])
        if not isinstance(schemes, list) or not all(isinstance(s, str) for s in schemes):
            errs.append("other_carbon_schemes: must be a list of scheme names")
            schemes = []

        legal = _parse_bool(d.get("legal_compliance_confirmed"), "legal_compliance_confirmed", errs, False)
        wms = _parse_bool(d.get("uses_water_management_system"), "uses_water_management_system", errs, False)
        wms_eq = _parse_bool(d.get("wms_records_equivalent_confirmed"),
                             "wms_records_equivalent_confirmed", errs, None)
        straw = _parse_num(d.get("straw_incorporation_pct"), "straw_incorporation_pct", errs,
                           minimum=0, maximum=100)
        yld = _parse_num(d.get("prefectural_avg_yield_kg_per_10a"), "prefectural_avg_yield_kg_per_10a",
                         errs, strictly_positive=True)
        removed = _parse_num(d.get("straw_removed_kg_per_10a"), "straw_removed_kg_per_10a", errs, minimum=0)
        compost = _parse_num(d.get("compost_t_per_10a"), "compost_t_per_10a", errs, minimum=0)
        meas = _parse_num(d.get("measured_water_requirement_mm_per_day"),
                          "measured_water_requirement_mm_per_day", errs, minimum=0)
        ev = _parse_bool(d.get("measurement_rain_free_evidence"), "measurement_rain_free_evidence", errs, False)

        if errs:
            raise InputValidationError(errs)
        return cls(farm_id=farm_id, prefecture=pref, area_ha=area, enrollment_date=enrol,
                   planned_drainage=planned, country=country, farmer_name=name, crop=crop,
                   activity_start_date=act, baseline_records=recs, other_carbon_schemes=schemes,
                   legal_compliance_confirmed=bool(legal), uses_water_management_system=bool(wms),
                   wms_records_equivalent_confirmed=wms_eq, straw_incorporation_pct=straw,
                   prefectural_avg_yield_kg_per_10a=yld, straw_removed_kg_per_10a=removed,
                   compost_t_per_10a=compost or 0.0, measured_water_requirement_mm_per_day=meas,
                   measurement_rain_free_evidence=bool(ev))

    def to_dict(self) -> dict:
        return {
            "farm_id": self.farm_id, "farmer_name": self.farmer_name, "country": self.country,
            "prefecture": self.prefecture, "area_ha": self.area_ha, "crop": self.crop,
            "enrollment_date": self.enrollment_date.isoformat(),
            "activity_start_date": self.activity_start_date.isoformat() if self.activity_start_date else None,
            "baseline_records": [r.to_dict() for r in self.baseline_records],
            "planned_drainage": self.planned_drainage.to_dict(),
            "other_carbon_schemes": list(self.other_carbon_schemes),
            "legal_compliance_confirmed": self.legal_compliance_confirmed,
            "uses_water_management_system": self.uses_water_management_system,
            "wms_records_equivalent_confirmed": self.wms_records_equivalent_confirmed,
            "straw_incorporation_pct": self.straw_incorporation_pct,
            "prefectural_avg_yield_kg_per_10a": self.prefectural_avg_yield_kg_per_10a,
            "straw_removed_kg_per_10a": self.straw_removed_kg_per_10a,
            "compost_t_per_10a": self.compost_t_per_10a,
            "measured_water_requirement_mm_per_day": self.measured_water_requirement_mm_per_day,
            "measurement_rain_free_evidence": self.measurement_rain_free_evidence,
        }

    def sha256(self) -> str:
        blob = json.dumps(self.to_dict(), sort_keys=True, ensure_ascii=False, default=str)
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()


@dataclass
class EligibilityResult:
    record_id: str
    checked_at_utc: str
    input_sha256: str
    ruleset: str
    checker_version: str
    farm: FarmInput
    verdict: Verdict
    findings: List[Finding]
    baseline: Dict[str, Any]
    planned: Dict[str, Any]
    region: Optional[str]
    estimate: Optional[Dict[str, Any]]

    @property
    def hard_fails(self) -> List[Finding]:
        return [f for f in self.findings if f.severity == Severity.HARD_FAIL]

    @property
    def actions(self) -> List[Finding]:
        return [f for f in self.findings if f.severity == Severity.ACTION_REQUIRED]

    def to_dict(self) -> dict:
        return {
            "audit": {"record_id": self.record_id, "checked_at_utc": self.checked_at_utc,
                      "input_sha256": self.input_sha256, "ruleset": self.ruleset,
                      "checker_version": self.checker_version},
            "verdict": self.verdict.value, "verdict_label": self.verdict.label,
            "farm": self.farm.to_dict(), "region": self.region,
            "baseline": self.baseline, "planned": self.planned,
            "findings": [f.to_dict() for f in self.findings],
            "credit_estimate": self.estimate,
        }
