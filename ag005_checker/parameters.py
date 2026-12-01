"""Default emission-factor table + fixed AG-005 constants."""


from __future__ import annotations

import json
from pathlib import Path

from .prefectures import REGIONS

REDUCTION_FACTOR = 0.30          # Eq. 8: EF_m1 = EF_m0 x (1 - 0.3)
CH4_C_TO_CH4 = 16.0 / 12.0       # kg-CH4-C -> kg-CH4
KG_TO_T = 1e-3
MIN_EXTENSION_DAYS = 7           # Criterion 1
MIN_BASELINE_YEARS = 2           # Criterion 1
MAX_ACTIVITY_AGE_DAYS = 730      # general J-Credit rule: activity started <= 2 years before entry
STRAW_FULL_PCT = 90.0            # Note 4
COMPOST_FULL_T_PER_10A = 1.0     # Note 4
WATER_DEPTH_MULTIPLIER = 1.22    # Note 3
POORLY_DRAINED_MAX = 7.5         # mm/day, Note 3
DAILY_DRAINAGE_MAX = 12.5        # mm/day, Note 3

DRAINAGE_CONDITIONS = ("poorly_drained", "daily_drainage", "drainage_4h")
ORGANIC_KINDS = ("no_application", "rice_straw", "compost")

DEFAULT_TABLE_PATH = Path(__file__).parent / "data" / "emission_factors.json"


class EmissionFactorTable:
    """Baseline (m0) CH4 emission factors, kg-CH4-C/ha/year, intermittent irrigation (k)."""

    def __init__(self, data: dict):
        self.meta = data.get("meta", {})
        self.factors = data["factors"]
        self.gwp_ch4 = float(self.meta.get("gwp_ch4", 28))
        self.status = str(self.meta.get("status", "UNKNOWN"))
        self.source = str(self.meta.get("source", ""))
        self._validate()

    @classmethod
    def load(cls, path=None) -> "EmissionFactorTable":
        with open(path or DEFAULT_TABLE_PATH, encoding="utf-8") as fh:
            return cls(json.load(fh))

    def _validate(self):
        for region in REGIONS:
            for d in DRAINAGE_CONDITIONS:
                for o in ORGANIC_KINDS:
                    try:
                        v = float(self.factors[region][d][o])
                    except (KeyError, TypeError, ValueError):
                        raise ValueError(f"Emission-factor table missing/invalid value: {region}/{d}/{o}")
                    if v < 0:
                        raise ValueError(f"Negative emission factor at {region}/{d}/{o}")

    @property
    def is_verified(self) -> bool:
        return self.status.upper().startswith("VERIFIED")

    def get(self, region: str, drainage: str, organic: str) -> float:
        return float(self.factors[region][drainage][organic])
