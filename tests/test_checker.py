import copy, csv, io, json, unittest
from ag005_checker import FarmInput, InputValidationError, Verdict, assess, EmissionFactorTable
from ag005_checker import calculator, export, prefectures

BASE = {
    "farm_id": "T1", "prefecture": "Niigata", "area_ha": 2.0, "enrollment_date": "2026-11-30",
    "legal_compliance_confirmed": True,
    "baseline_records": [{"year": 2025, "days": 10}, {"year": 2026, "days": 10}],
    "planned_drainage": {"start_date": "2027-06-25", "end_date": "2027-07-11", "heading_date": "2027-08-05"},
}
TABLE = EmissionFactorTable.load()


def run(**over):
    d = copy.deepcopy(BASE); d.update(over)
    return assess(FarmInput.from_dict(d), TABLE)


def codes(r, sev):
    return {f.code for f in r.findings if f.severity.value == sev}


class Tiers(unittest.TestCase):
    def test_pass_exactly_plus_7(self):          # 17 days vs avg 10 -> +7
        r = run(); self.assertEqual(r.verdict, Verdict.ELIGIBLE); self.assertIsNotNone(r.estimate)

    def test_plus_5_is_fix_needed(self):
        d = copy.deepcopy(BASE["planned_drainage"]); d["end_date"] = "2027-07-09"   # 15 days
        r = run(planned_drainage=d)
        self.assertEqual(r.verdict, Verdict.CONDITIONALLY_ELIGIBLE)
        self.assertIn("EXTENSION_TOO_SHORT", codes(r, "ACTION_REQUIRED"))
        self.assertEqual(r.planned["minimum_planned_days_required"], 17)

    def test_missing_second_year(self):
        r = run(baseline_records=[{"year": 2026, "days": 10}])
        self.assertEqual(r.verdict, Verdict.CONDITIONALLY_ELIGIBLE)
        self.assertIn("BASELINE_RECORDS_MISSING", codes(r, "ACTION_REQUIRED"))

    def test_no_baseline_at_all(self):
        r = run(baseline_records=[])
        self.assertEqual(r.verdict, Verdict.CONDITIONALLY_ELIGIBLE)

    def test_undocumented_record_excluded(self):
        r = run(baseline_records=[{"year": 2025, "days": 10}, {"year": 2026, "days": 10, "evidence_available": False}])
        self.assertIn("BASELINE_RECORDS_MISSING", codes(r, "ACTION_REQUIRED"))

    def test_outside_japan(self):
        r = run(country="India", prefecture="Punjab")
        self.assertEqual(r.verdict, Verdict.INELIGIBLE); self.assertIsNone(r.estimate)
        self.assertIn("LOCATION_OUTSIDE_JAPAN", codes(r, "HARD_FAIL"))

    def test_overlapping_scheme(self):
        r = run(other_carbon_schemes=["Verra VM0042"])
        self.assertEqual(r.verdict, Verdict.INELIGIBLE)

    def test_not_rice(self):
        self.assertEqual(run(crop="wheat").verdict, Verdict.INELIGIBLE)

    def test_drainage_after_heading(self):
        r = run(planned_drainage={"start_date": "2027-08-06", "end_date": "2027-08-25", "heading_date": "2027-08-05"})
        self.assertIn("DRAINAGE_AFTER_HEADING", codes(r, "HARD_FAIL"))

    def test_drainage_overruns_heading_is_fixable(self):
        r = run(planned_drainage={"start_date": "2027-07-25", "end_date": "2027-08-10", "heading_date": "2027-08-05"})
        self.assertEqual(r.verdict, Verdict.CONDITIONALLY_ELIGIBLE)

    def test_started_over_two_years_before_entry(self):
        self.assertIn("ACTIVITY_STARTED_TOO_EARLY", codes(run(activity_start_date="2024-06-01"), "HARD_FAIL"))

    def test_legal_unconfirmed(self):
        self.assertEqual(run(legal_compliance_confirmed=False).verdict, Verdict.CONDITIONALLY_ELIGIBLE)

    def test_hard_fail_beats_fix(self):
        r = run(other_carbon_schemes=["X"], legal_compliance_confirmed=False)
        self.assertEqual(r.verdict, Verdict.INELIGIBLE)

    def test_multi_cycle_average(self):
        r = run(baseline_records=[{"year": 2025, "cycle": 1, "days": 8}, {"year": 2025, "cycle": 2, "days": 6},
                                  {"year": 2026, "cycle": 1, "days": 9}, {"year": 2026, "cycle": 2, "days": 5}])
        self.assertAlmostEqual(r.baseline["average_days"], 7.0)

    def test_dates_inclusive(self):
        r = run(baseline_records=[{"year": 2025, "start_date": "2025-07-01", "end_date": "2025-07-10"},
                                  {"year": 2026, "start_date": "2026-07-01", "end_date": "2026-07-10"}])
        self.assertEqual(r.baseline["average_days"], 10.0)


class Calc(unittest.TestCase):
    def test_er_is_30_percent_of_baseline(self):
        e = run().estimate
        self.assertAlmostEqual(e["er_tco2e_yr"], e["em_baseline_tco2e_yr"] * 0.30, places=3)
        ef = e["ef_baseline_kgCH4C_ha_yr"]
        self.assertAlmostEqual(e["em_baseline_tco2e_yr"], 2.0 * ef * 16 / 12 * e["gwp_ch4"] / 1000, places=3)

    def test_weighted_ef_equations(self):
        n, s, c = 100.0, 200.0, 150.0
        self.assertEqual(calculator.weighted_ef(n, s, c, 0, 0), n)
        self.assertEqual(calculator.weighted_ef(n, s, c, 90, 0), s)
        self.assertEqual(calculator.weighted_ef(n, s, c, 45, 0), 150.0)            # Eq 5
        self.assertEqual(calculator.weighted_ef(n, s, c, 0, 0.5), 125.0)           # Eq 6
        self.assertEqual(calculator.weighted_ef(n, s, c, 90, 1), 200.0)            # both -> higher
        self.assertEqual(calculator.weighted_ef(n, s, c, 45, 0.5), 175.0)          # Eq 7
        self.assertEqual(calculator.weighted_ef(n, s, c, 100, 3), 200.0)           # caps

    def test_classification(self):
        self.assertEqual(calculator.classify_water_requirement(6.0), "poorly_drained")      # 7.32
        self.assertEqual(calculator.classify_water_requirement(6.2), "daily_drainage")      # 7.56
        self.assertEqual(calculator.classify_water_requirement(10.2), "daily_drainage")     # 12.44
        self.assertEqual(calculator.classify_water_requirement(10.3), "drainage_4h")        # 12.57

    def test_straw_ratio(self):
        self.assertAlmostEqual(calculator.straw_incorporation_pct(500, 60), 90.0)

    def test_revenue(self):
        r = assess(FarmInput.from_dict(BASE), TABLE, price_jpy_per_t=5000)
        self.assertAlmostEqual(r.estimate["revenue_jpy_yr"], round(r.estimate["er_tco2e_yr"] * 5000, 0), delta=1)

    def test_measurement_needs_evidence(self):
        r = run(measured_water_requirement_mm_per_day=5.0)
        self.assertIn("MEASUREMENT_IGNORED", {f.code for f in r.findings})
        r2 = run(measured_water_requirement_mm_per_day=5.0, measurement_rain_free_evidence=True)
        self.assertEqual(r2.estimate["drainage_condition"], "poorly_drained")


class Misc(unittest.TestCase):
    def test_prefectures(self):
        self.assertEqual(prefectures.lookup("Tokyo-to"), ("Tokyo", "Kanto"))
        self.assertEqual(prefectures.lookup("Ōita"), ("Oita", "Kyushu/Okinawa"))
        self.assertEqual(prefectures.lookup("Nagano")[1], "Kanto")
        self.assertEqual(prefectures.lookup("Gifu")[1], "Tokai/Kinki")
        self.assertEqual(prefectures.lookup("Atlantis"), (None, None))

    def test_47_prefectures(self):
        self.assertEqual(len(prefectures._PREF_TO_REGION), 47)

    def test_validation_errors(self):
        bad = copy.deepcopy(BASE); bad["area_ha"] = -1; bad["enrollment_date"] = "nope"; bad["typo_field"] = 1
        with self.assertRaises(InputValidationError) as cm:
            FarmInput.from_dict(bad)
        self.assertEqual(len(cm.exception.errors), 3)

    def test_end_before_start_rejected(self):
        bad = copy.deepcopy(BASE); bad["planned_drainage"]["end_date"] = "2027-06-01"
        with self.assertRaises(InputValidationError):
            FarmInput.from_dict(bad)

    def test_exports(self):
        r = run()
        rows = list(csv.DictReader(io.StringIO(export.to_csv([r]))))
        self.assertEqual(rows[0]["verdict"], "ELIGIBLE"); self.assertEqual(rows[0]["farm_id"], "T1")
        j = json.loads(export.to_json([r]))
        self.assertEqual(j["packets"][0]["audit"]["input_sha256"], r.input_sha256)
        self.assertIn("PASS", export.summary_text(r))

    def test_hash_stable(self):
        self.assertEqual(FarmInput.from_dict(BASE).sha256(), FarmInput.from_dict(BASE).sha256())


if __name__ == "__main__":
    unittest.main()
