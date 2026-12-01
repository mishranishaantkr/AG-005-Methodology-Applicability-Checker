
## Project Name : AG-005 Methodology Applicability Checker


'''
JAPAN J-CREDIT SCHEME • OFFICIAL METHODOLOGY SPECIFICATION 

-> Methodology AG-005 (Ver. 2.0): 
Prolongation of MidSeason Drainage in Paddy Rice Cultivation

-> Role of the AG-005 Applicability Checker: 
Runs initial validation. Evaluates inputs (location in Japan, paddy rice crop, 2+ years of baseline drainage logs, planned +7 consecutive days before heading, no overlapping carbon schemes) and outputs a Pass / Fail / Fix Needed verdict.

-> Journey and steps : PreScreening & Farmer Onboarding
Farmers express interest in joining a J-Credit project via an aggregator, JA cooperative, or digital platform.

-> Benifits : 
    1.  Reduces validation rejection risk. 
        Filtering out non-eligible farms upfront (such as activities started over 2 years before entry or fields lacking baseline records) ensures validation passes cleanly.

    2.  Provides an Audit Trail/ Evidence : 
        Auditors verify whether every enrolled member met methodology applicability conditions at entry; the checker's timestamped record serves as audit evidence.



-> Core Product Capabilities to Maximize Pipeline Value :


To serve as a foundational module in the J-Credit pipeline rather than a simple binary quiz, the applicability checker should deliver three structured outputs: 

1. Three-Tier Eligibility Output: 

-> Eligible (Pass): 
Meets all general J-Credit scheme rules and AG-005 methodology criteria. Conditionally 

-> Eligible (Action Required): 
Flags fixable gaps—such as missing 2-year baseline documentation or a planned drainage extension of only +5 days instead of +7 days—and instructs the farmer on what to adjust before the season begins. 

-> Ineligible (Hard Fail): 
Identifies disqualifying conditions, including fields outside Japan, enrollment in another overlapping carbon scheme, or drainage occurring after the rice heading stage. 




2. Instant Credit & Revenue Estimator: 
Upon passing, immediately calculate estimated annual credits using the AG-005 baseline emission factor multiplied by the standardized 0.30 methane reduction factor so farmers and aggregators see projected returns upfront. 

3. Exportable Enrollment Packet: 
Generate a standardized CSV, JSON, and summary of each farm's baseline parameters for direct ingestion into an aggregator's J-Credit PDD or MRV database.

'''


import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ag005_checker.cli import main  # noqa: E402

if __name__ == "__main__":
    args = sys.argv[1:] or ["demo", "--out", "out", "--price", "10000"]
    sys.exit(main(args))



