"""Unit tests for SciFig Studio deterministic Python engines (zero external dependencies)."""

from __future__ import annotations

import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills" / "quick-data-chart" / "scripts"))
sys.path.insert(0, str(ROOT / "skills" / "panel-composer" / "scripts"))

import data_auditor as da
import figure_linter as fl
import stats_gatekeeper as sg


class TestStatsGatekeeper(unittest.TestCase):
    def test_normal_equal_variance_routes_to_student_t(self):
        report = sg.analyze_groups({
            "Control": [1.2, 1.4, 1.1, 1.5, 1.3, 1.2],
            "Treatment": [2.8, 3.1, 2.6, 3.4, 2.9, 3.0],
        })
        self.assertEqual(report["status"], "OK")
        self.assertEqual(report["design"], "two_group_independent")
        self.assertEqual(report["recommended_method"], "Student's t-test")
        self.assertEqual(report["recommended_summary_metric"], "mean_sd")
        self.assertIn("Shapiro-Francia", report["methods_draft"])

    def test_skewed_data_routes_to_nonparametric_mann_whitney(self):
        report = sg.analyze_groups({
            "Ctrl": [1.0, 1.1, 1.0, 1.2, 1.1, 9.8, 15.2],
            "Treat": [2.0, 2.1, 2.2, 2.0, 2.3, 18.5, 25.0],
        })
        self.assertEqual(report["status"], "OK")
        self.assertEqual(report["recommended_method"], "Mann-Whitney U test")
        self.assertEqual(report["recommended_summary_metric"], "median_iqr")

    def test_three_group_analysis_runs_omnibus_and_pairwise(self):
        report = sg.analyze_groups({
            "Control": [1.0, 1.1, 1.2, 0.9, 1.05, 1.15],
            "LowDose": [2.1, 2.3, 2.0, 2.2, 2.15, 2.25],
            "HighDose": [4.0, 4.2, 3.9, 4.1, 4.05, 4.15],
        })
        self.assertEqual(report["status"], "OK")
        self.assertIn("omnibus_test", report)
        self.assertTrue(len(report["pairwise_tests"]) >= 3)


class TestDataAuditor(unittest.TestCase):
    def test_flags_lod_units_and_outliers(self):
        csv_path = ROOT / "examples" / "sample_biomed_assay.csv"
        audit = da.audit_csv_file(str(csv_path))
        self.assertEqual(audit["status"], "FLAGGED")
        self.assertIn("lod_values", audit["issue_codes"])
        self.assertIn("outliers", audit["issue_codes"])


class TestFigureLinter(unittest.TestCase):
    def test_compliant_nature_double_column_passes(self):
        lint = fl.lint_figure({
            "journal_key": "nature_double",
            "width_mm": 183,
            "dpi": 300,
            "min_font_pt": 7,
            "colors": ["#0072B2", "#D55E00"],
            "chart_type": "bar_with_points",
            "min_group_n": 6,
        })
        self.assertEqual(lint["overall"], "PASS")
        self.assertEqual(lint["score"], 100)
        self.assertEqual(lint["errors"], 0)

    def test_noncompliant_figure_catches_errors(self):
        lint = fl.lint_figure({
            "journal_key": "nature_single",
            "width_mm": 210,
            "dpi": 72,
            "min_font_pt": 4,
            "colors": ["#FF0000", "#00AA00"],
            "chart_type": "bar_only",
            "min_group_n": 5,
        })
        self.assertNotEqual(lint["overall"], "PASS")
        self.assertGreater(lint["errors"], 0)
        self.assertLess(lint["score"], 100)


if __name__ == "__main__":
    unittest.main()
