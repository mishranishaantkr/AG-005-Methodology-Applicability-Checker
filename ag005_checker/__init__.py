"""AG-005 Methodology Applicability Checker (Japan J-Credit Scheme).

Pre-screens paddy farms against Methodology AG-005 Ver. 2.0
(Prolongation of Mid-Season Drainage in Paddy Rice Cultivation).
"""
__version__ = "1.0.0"
RULESET = "J-Credit AG-005 Ver. 2.0"

from .models import FarmInput, Verdict, Severity, Finding, EligibilityResult, InputValidationError  # noqa: E402
from .parameters import EmissionFactorTable  # noqa: E402
from .engine import assess  # noqa: E402

__all__ = ["FarmInput", "Verdict", "Severity", "Finding", "EligibilityResult",
           "InputValidationError", "EmissionFactorTable", "assess"]
