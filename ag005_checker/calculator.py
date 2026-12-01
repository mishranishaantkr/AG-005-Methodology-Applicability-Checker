"""Emission-reduction calculation, AG-005 Equations 1-8. Mentioned in Methodology AG-005 Transaletd document"""

from __future__ import annotations

from typing import Any, Dict, Optional

from .parameters import (CH4_C_TO_CH4, COMPOST_FULL_T_PER_10A, DAILY_DRAINAGE_MAX,
                         DRAINAGE_CONDITIONS, EmissionFactorTable, KG_TO_T, POORLY_DRAINED_MAX,
                         REDUCTION_FACTOR, STRAW_FULL_PCT, WATER_DEPTH_MULTIPLIER)


def straw_incorporation_pct(yield_kg_per_10a: float, removed_kg_per_10a: float) -> float:
    """Note 4: straw generated = prefectural yield (kg/10a) x 1.2; ratio incorporated = 1 - removed/generated."""
    generated = yield_kg_per_10a * 1.2
    return max(0.0, min(100.0, (1.0 - removed_kg_per_10a / generated) * 100.0))


def classify_water_requirement(measured_mm_per_day: float) -> str:
    """Note 3: x1.22, then <7.5 poorly drained; 7.5-<12.5 daily drainage; >=12.5 4-hour drainage."""
    v = measured_mm_per_day * WATER_DEPTH_MULTIPLIER
    if v < POORLY_DRAINED_MAX:
        return "poorly_drained"
    if v < DAILY_DRAINAGE_MAX:
        return "daily_drainage"
    return "drainage_4h"


def weighted_ef(no_app: float, straw: float, compost: float,
                straw_pct: float, compost_t_10a: float) -> float:
    """Note 4, Equations 5-7 (organic-matter weighted emission factor)."""
    straw_full = straw_pct >= STRAW_FULL_PCT
    compost_full = compost_t_10a >= COMPOST_FULL_T_PER_10A
    if straw_pct <= 0 and compost_t_10a <= 0:
        return no_app
    if straw_full and compost_full:
        return max(straw, compost)                                    # both conditions met
    y = min(straw_pct, STRAW_FULL_PCT)                                # cap y at 90
    z = min(compost_t_10a, COMPOST_FULL_T_PER_10A)                    # cap z at 1
    ef = no_app + (straw - no_app) * (y / 90.0) + (compost - no_app) * z   # Eq. 5 / 6 / 7
    if straw_pct > 0 and compost_t_10a > 0:
        ef = min(ef, max(straw, compost))                             # Eq. 7 cap
    return ef


def estimate(area_ha: float, region: str, table: EmissionFactorTable, *,
             straw_pct: float, compost_t_10a: float,
             measured_mm_per_day: Optional[float] = None, use_measurement: bool = False,
             price_jpy_per_t: Optional[float] = None) -> Dict[str, Any]:
    ef_by_drain = {}
    for d in DRAINAGE_CONDITIONS:
        ef_by_drain[d] = weighted_ef(table.get(region, d, "no_application"),
                                     table.get(region, d, "rice_straw"),
                                     table.get(region, d, "compost"), straw_pct, compost_t_10a)
    if measured_mm_per_day is not None and use_measurement:
        drainage = classify_water_requirement(measured_mm_per_day)
        basis = (f"measured water requirement {measured_mm_per_day} mm/day x {WATER_DEPTH_MULTIPLIER} "
                 f"= {measured_mm_per_day * WATER_DEPTH_MULTIPLIER:.2f} mm/day")
    else:
        drainage = min(ef_by_drain, key=lambda k: ef_by_drain[k])
        basis = "default: condition with the lowest emission factor (AG-005 parameter j)"
    ef_bl = ef_by_drain[drainage]
    ef_pj = ef_bl * (1.0 - REDUCTION_FACTOR)                                  # Eq. 8
    gwp = table.gwp_ch4
    em_bl = area_ha * ef_bl * CH4_C_TO_CH4 * gwp * KG_TO_T                   # Eq. 4
    em_pj = area_ha * ef_pj * CH4_C_TO_CH4 * gwp * KG_TO_T                   # Eq. 2
    er = em_bl - em_pj                                                        # Eq. 1
    out = {
        "area_ha": area_ha, "region": region, "drainage_condition": drainage,
        "drainage_condition_basis": basis, "water_management": "intermittent_irrigation",
        "straw_incorporation_pct": round(straw_pct, 4), "compost_t_per_10a": compost_t_10a,
        "ef_baseline_kgCH4C_ha_yr": round(ef_bl, 4), "ef_project_kgCH4C_ha_yr": round(ef_pj, 4),
        "reduction_factor": REDUCTION_FACTOR, "gwp_ch4": gwp,
        "em_baseline_tco2e_yr": round(em_bl, 4), "em_project_tco2e_yr": round(em_pj, 4),
        "er_tco2e_yr": round(er, 4),
        "price_jpy_per_tco2e": price_jpy_per_t,
        "revenue_jpy_yr": round(er * price_jpy_per_t, 0) if price_jpy_per_t is not None else None,
        "ef_table_status": table.status, "ef_table_verified": table.is_verified,
        "warnings": [],
    }
    if not table.is_verified:
        out["warnings"].append("Emission factors are PLACEHOLDERS, not NIR Table 5-45 values: the result is "
                               "illustrative only. Load the real table with --ef-table.")
    return out
