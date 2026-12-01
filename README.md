# AG-005 Methodology Applicability Checker

A pre-screening tool for the **Japan J-Credit Scheme, Methodology AG-005 (Ver. 2.0): Prolongation of Mid-Season Drainage in Paddy Rice Cultivation**.

It checks whether a paddy field can join an AG-005 project, tells the farmer exactly what to fix if it cannot yet, estimates the annual credits, and exports a timestamped enrollment packet that can serve as audit evidence.

- Pure Python (3.9 or newer), **no third-party dependencies**
- Command-line tool with a one-click `main.py` entry point
- 27 automated tests

---

## Table of contents

1. [Why this tool exists](#why-this-tool-exists)
2. [Features](#features)
3. [Project structure](#project-structure)
4. [Getting started](#getting-started)
5. [Usage](#usage)
6. [Input format](#input-format)
7. [Eligibility rules](#eligibility-rules)
8. [Credit estimator](#credit-estimator)
9. [Output files](#output-files)
10. [Emission-factor table (important)](#emission-factor-table-important)
11. [Testing](#testing)
12. [Assumptions and limitations](#assumptions-and-limitations)
13. [Reference](#reference)

---

## Why this tool exists

In the farmer onboarding stage, farmers express interest in joining a J-Credit project through an aggregator, a JA cooperative, or a digital platform. This checker runs the initial validation at that point.

- **Reduces validation rejection risk.** Farms that cannot qualify (for example, activity started more than 2 years before entry, or no baseline records) are filtered out up front.
- **Provides an audit trail.** Auditors check that every enrolled member met the methodology conditions at entry. Each result carries a UTC timestamp, a unique record ID and a SHA-256 hash of the input.

---

## Features

**1. Three-tier eligibility verdict**

| Verdict | Label | Meaning |
|---|---|---|
| `ELIGIBLE` | PASS | All checked conditions are met. |
| `CONDITIONALLY_ELIGIBLE` | FIX NEEDED | Fixable gaps, each with an instruction (for example, a planned extension of only +5 days instead of +7). |
| `INELIGIBLE` | FAIL | A disqualifying condition (field outside Japan, overlapping carbon scheme, drainage after heading, and so on). |

**2. Credit and revenue estimator.** Annual credits are calculated from the baseline emission factor and the 0.30 methane reduction factor. Revenue is shown when you supply a price.

**3. Exportable enrollment packet.** JSON, CSV and a plain-text summary of each farm's baseline parameters, ready to load into an aggregator's PDD or MRV database.

---

## Project structure

```
AG-005-Methodology-Applicability-Checker/
├── ag005_checker/
│   ├── __init__.py          package metadata and public API
│   ├── __main__.py          enables `python -m ag005_checker`
│   ├── calculator.py        Equations 1-8, organic-matter weighting, drainage classification
│   ├── cli.py               command-line interface
│   ├── engine.py            runs checks, decides the verdict, builds the estimate
│   ├── export.py            JSON, CSV and text export
│   ├── models.py            input models and validation
│   ├── parameters.py        constants and emission-factor table loader
│   ├── prefectures.py       prefecture to region mapping (AG-005 Note 2)
│   ├── rules.py             eligibility rules
│   └── data/
│       └── emission_factors.json    emission factors (placeholders, see below)
├── examples/
│   └── farms_demo.json      four demo farms
├── supporting-docs
│   ├── sisin1-2-5-3.pdf     : it contains all the calculation and methodology information inside
│   ├── Methodology AG-005 Prolongation of Mid-Season Drainage in Paddy Rice Cultivation.pdf                     : English translated : JAPAN J-CREDIT SCHEME • OFFICIAL METHODOLOGY SPECIFICATION
│   └── AG-005 Applicability Checker in the J-Credit Lifecycle.pdf                                               : Role of the Applicability Checker in the End-to-End J-Credit Journey
│
├── tests/
│   └── test_checker.py      27 tests
├── main.py                  run the project directly
├── run_tests.py             run all tests directly
└── README.md
```

The `out/` folder is created automatically when you run the checker.

---

## Getting started

**Requirements:** Python 3.9 or newer. Check with `python --version` (on Windows, try `py --version`).

**1. Get the code**

```bash
git clone https://github.com/<your-username>/AG-005-Methodology-Applicability-Checker.git
cd AG-005-Methodology-Applicability-Checker
```

You can also download the ZIP and unzip it. Open the folder that contains `main.py` and `README.md`.

**2. (Optional) Create a virtual environment**

```bash
python -m venv .venv
source .venv/bin/activate        # macOS / Linux
.venv\Scripts\activate           # Windows
```

**3. Verify the installation**

```bash
python run_tests.py
```

You should see `Ran 27 tests ... OK`.

No `pip install` step is needed.

---

## Usage

Run all commands from the project root (the folder that contains `main.py`).

**Run the demo farms**

```bash
python main.py
```

With no arguments this runs the demo command with `--out out --price 10000`. In VS Code you can also open `main.py` and press the Run button.

**Check your own farms**

```bash
python main.py check examples/my_farms.json --out out --price 10000
```

**Command-line options**

| Option | Description | Default |
|---|---|---|
| `check <file>` | Check farms from a JSON file | n/a |
| `demo` | Check the bundled demo farms | n/a |
| `--out <dir>` | Output directory | `ag005_output` (the no-argument `main.py` run uses `out`) |
| `--price <number>` | Credit price in JPY per tCO2e (enables revenue) | none |
| `--ef-table <file>` | Emission-factor JSON file | bundled placeholder table |

**Exit codes:** `0` when every farm was processed, `2` when at least one farm had invalid input (valid farms are still processed).

**Alternative:** `python -m ag005_checker check examples/my_farms.json --out out` does the same thing.

---

## Input format

A file can contain one farm object, a list of farms, or `{"farms": [ ... ]}`.

```json
{"farms": [
  {"farm_id": "NIIGATA-001", "farmer_name": "Sato Farm", "prefecture": "Niigata", "area_ha": 2.5,
   "enrollment_date": "2026-11-30", "legal_compliance_confirmed": true,
   "straw_incorporation_pct": 95, "compost_t_per_10a": 0,
   "baseline_records": [
     {"year": 2025, "start_date": "2025-07-01", "end_date": "2025-07-10"},
     {"year": 2026, "start_date": "2026-07-02", "end_date": "2026-07-11"}],
   "planned_drainage": {"start_date": "2027-06-25", "end_date": "2027-07-12", "heading_date": "2027-08-05"}}
]}
```

**Required fields**

| Field | Type | Description |
|---|---|---|
| `farm_id` | text | Unique farm identifier |
| `prefecture` | text | One of Japan's 47 prefectures (for example `Niigata`, `Tokyo-to`, `Oita`) |
| `area_ha` | number > 0 | Planted area in hectares |
| `enrollment_date` | date `YYYY-MM-DD` | Date of entry into the project |
| `planned_drainage` | object | `start_date`, `end_date`, `heading_date` (all `YYYY-MM-DD`); optional `heading_date_end` |

**Optional fields**

| Field | Default | Description |
|---|---|---|
| `country` | `Japan` | Anything other than Japan is a hard fail |
| `farmer_name` | none | Display name |
| `crop` | `paddy rice` | Accepted: `paddy rice`, `paddy`, `rice`, and similar |
| `activity_start_date` | planned start date | When prolonged drainage was first carried out |
| `baseline_records` | empty | List of past drainage records (see below) |
| `other_carbon_schemes` | empty | Names of other carbon schemes the field is enrolled in |
| `legal_compliance_confirmed` | `false` | Criterion 2 confirmation |
| `uses_water_management_system` | `false` | Field has a water management system |
| `wms_records_equivalent_confirmed` | none | System logs equal to intake/outlet operation |
| `straw_incorporation_pct` | none (0% assumed) | Share of rice straw plowed in, 0 to 100 |
| `prefectural_avg_yield_kg_per_10a` | none | Used with the next field to derive straw incorporation |
| `straw_removed_kg_per_10a` | none | Straw removed from the field |
| `compost_t_per_10a` | `0` | Compost applied, tonnes per 10 a |
| `measured_water_requirement_mm_per_day` | none | Measured daily water requirement depth |
| `measurement_rain_free_evidence` | `false` | Evidence of a rain-free 24 h measurement period |

**Baseline record fields.** Each record needs `year` and either `start_date` plus `end_date`, or `days`. Optional: `cycle` (default `1`) and `evidence_available` (default `true`). If both dates and `days` are given, they must agree.

Misspelled field names, invalid dates and out-of-range values are reported with the farm ID and the exact problem.

---

## Eligibility rules

| # | Check | If not met |
|---|---|---|
| 1 | Field is in Japan | Hard fail (an unrecognised prefecture name is a fix) |
| 2 | Crop is paddy rice | Hard fail |
| 3 | No overlapping carbon scheme | Hard fail |
| 4 | Drainage takes place before heading | Starts on or after heading: hard fail. Starts before but ends on or after heading: fix |
| 5 | Activity started at most 2 years (730 days) before enrollment | Hard fail |
| 6 | At least 2 prior years of documented drainage records | Fix |
| 7 | Planned continuous drainage is at least the baseline average + 7 days | Fix (states the minimum days needed) |
| 8 | Legal compliance confirmed (Criterion 2) | Fix |
| 9 | Water-management-system logs confirmed, if a system is used | Fix |

Any hard fail makes the verdict `INELIGIBLE`. Otherwise any fix makes it `CONDITIONALLY_ELIGIBLE`. Otherwise it is `ELIGIBLE`.

**Baseline average (Criterion 1).** All documented cycles from years before the project year are summed and divided by the number of cycles. Records without evidence and records from the project year or later are excluded.

---

## Credit estimator

Implemented from the AG-005 equations:

```
EF_PJ = EF_BL x (1 - 0.30)                                  Eq. 8
EM_BL = A x EF_BL x (16/12) x GWP_CH4 x 10^-3               Eq. 4
EM_PJ = A x EF_PJ x (16/12) x GWP_CH4 x 10^-3               Eq. 2
ER    = EM_BL - EM_PJ                                       Eq. 1
```

Units: area `A` in ha, emission factors in kg-CH4-C/ha/year, results in tCO2e/year.

- **Region** comes from the prefecture (Hokkaido, Tohoku, Hokuriku, Kanto, Tokai/Kinki, Chugoku/Shikoku, Kyushu/Okinawa).
- **Water management** is always the "intermittent irrigation" condition.
- **Organic matter** uses the weighted factors of Note 4 (Equations 5 to 7).
- **Drainage condition** is the one with the lowest emission factor by default. If a measured value with rain-free evidence is supplied, it is multiplied by 1.22 and classified: below 7.5 mm/day is poorly drained, 7.5 to below 12.5 is daily drainage, 12.5 or more is 4-hour drainage.
- **Status:** `FINAL` for a pass, `PROVISIONAL` for fix needed (valid only once the actions are completed), and no estimate for a fail.

---

## Output files

Written to the `--out` directory:

| File | Contents |
|---|---|
| `enrollment_packets.json` | Full record per farm: audit block, inputs, baseline summary, findings, credit estimate |
| `enrollment_packets.csv` | One row per farm, ready for spreadsheets or database import |
| `summary.txt` | Human-readable report |

**Audit block** (in the JSON): `record_id` (UUID), `checked_at_utc`, `input_sha256`, `ruleset` and `checker_version`.

**CSV columns:** record_id, checked_at_utc, ruleset, input_sha256, farm_id, farmer_name, verdict, prefecture, region, area_ha, project_year, baseline_documented_years, baseline_cycles, baseline_avg_days, planned_start, planned_end, planned_days, extension_days, heading_date, drainage_condition, straw_incorporation_pct, compost_t_per_10a, ef_baseline_kgCH4C_ha_yr, ef_project_kgCH4C_ha_yr, reduction_factor, gwp_ch4, er_tco2e_yr, estimate_status, price_jpy_per_tco2e, revenue_jpy_yr, ef_table_status, hard_fails, actions_required.

**Sample console output**

```
AG-005 APPLICABILITY CHECK - NIIGATA-001 (Sato Farm)
Verdict : PASS [ELIGIBLE]
Field   : Niigata (Hokuriku), 2.5 ha, project year 2027
Drainage: baseline avg 10.0 d -> planned 18 d (extension 8.0 d, need +7)
```

---

## Emission-factor table (important)

`ag005_checker/data/emission_factors.json` currently holds **placeholder values, not the official ones**. Every estimate carries a warning until you replace them, so credit figures are **illustrative only**.

To use real values:

1. Take the baseline factors (intermittent irrigation, without prolonged mid-season drainage) from Table 5-45, "CH4 Emission Factors from Rice Cultivation by Category (kg-CH4-C/ha/year)", in the latest National Greenhouse Gas Inventory Report of Japan.
2. Enter them in the JSON file, or create your own file and pass it with `--ef-table`.
3. Set `meta.status` to a value starting with `VERIFIED` (for example `VERIFIED_NIR_2025`). The placeholder warnings then disappear.
4. Confirm `meta.gwp_ch4` (28 is assumed) against the GWP default in force at verification.

**Structure**

```json
{
  "meta": {"status": "VERIFIED_<edition>", "gwp_ch4": 28},
  "factors": {
    "<region>": {
      "<drainage_condition>": {
        "no_application": 0.0,
        "rice_straw": 0.0,
        "compost": 0.0
      }
    }
  }
}
```

- Regions: `Hokkaido`, `Tohoku`, `Hokuriku`, `Kanto`, `Tokai/Kinki`, `Chugoku/Shikoku`, `Kyushu/Okinawa`
- Drainage conditions: `poorly_drained`, `daily_drainage`, `drainage_4h`
- All 63 values (7 regions x 3 conditions x 3 organic-matter types) are required. The loader reports any missing or negative value.

---

## Testing

```bash
python run_tests.py
```

or

```bash
python -m unittest discover -s tests -v
```

The tests cover the three verdicts, each rule, the calculation equations, validation errors and the exports. They use built-in sample data and do not read your input files. Run them after changing any code or the emission-factor table.

---

## Assumptions and limitations

- **Emission factors are placeholders** until replaced (see above).
- **Day counting is inclusive:** both the start and end date count as drainage days. AG-005 does not state this explicitly, so confirm it with your validation body.
- **The 2-year activity rule and the no-overlapping-scheme rule** come from general J-Credit scheme rules and the project brief, not from the AG-005 text itself.
- **Missing straw data** is treated as 0% incorporation (the "no application" factor).
- **Scope:** this is a pre-screening aid. It does not replace validation by the J-Credit Scheme or a review of the full methodology and implementation rules.

---

## Reference

*Japan J-Credit Scheme, Methodology AG-005 (Ver. 2.0): Prolongation of Mid-Season Drainage in Paddy Rice Cultivation* (English translation).