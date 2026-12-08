"""Frozen model, extraction parity, input-domain and practical CLI tests."""
from __future__ import annotations
import copy
import csv
import hashlib
import json
import math
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import unittest
from PIL import Image
import numpy as np
from dermpath_architecture import load_default_model, score_features, predict_mask
from dermpath_architecture.source_extractor import PALETTE

ROOT = Path(__file__).resolve().parents[1]


class PublicReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = load_default_model()
        cls.features = json.loads((ROOT / "examples/synthetic_features.json").read_text())
        cls.expected = json.loads((ROOT / "examples/synthetic_expected_report.json").read_text())

    def score(self, features=None, mpp=3.35, domain="manual_annotation"):
        return score_features(self.features if features is None else features,
                              mpp_um=mpp, input_domain=domain, model=self.model)

    def cli(self, *args):
        env = dict(os.environ)
        env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")
        return subprocess.run([sys.executable, "-m", "dermpath_architecture", *map(str, args)],
                              capture_output=True, text=True, env=env, check=False)

    def test_frozen_assets_match_original_manifest(self):
        manifest = json.loads((ROOT / "provenance/frozen_model_manifest.json").read_text())
        for name, record in manifest["files"].items():
            with self.subTest(file=name):
                self.assertEqual(hashlib.sha256((ROOT / name).read_bytes()).hexdigest(), record["sha256"])

    def test_independent_logistic_arithmetic(self):
        x = [math.log(self.features[k]) for k in ["envelope_area_mm2", "global_circularity", "qshape"]]
        x.append(self.features["fragmentation"])
        m = self.model
        eta = m["intercept"] + math.fsum((a - b) / c * d for a, b, c, d in
                                          zip(x, m["feature_means"], m["feature_scales"], m["coefficients"]))
        expected = 1 / (1 + math.exp(-eta))
        result = self.score()
        self.assertAlmostEqual(result["p_SCC_conditional"], expected, places=14)
        self.assertAlmostEqual(result["p_SCC_conditional"] + result["p_BCC_conditional"], 1, places=15)
        contributions = sum(r["contribution_to_SCC_log_odds"] for r in result["feature_contributions"])
        self.assertAlmostEqual(result["linear_predictor_log_odds"], m["intercept"] + contributions, places=14)

    def test_synthetic_mask_matches_frozen_expected_report(self):
        report = predict_mask(ROOT / "examples/synthetic_mask.png", mpp_um=3.35, input_domain="manual_annotation")
        self.assertEqual(report, self.expected)

    def test_geometry_decomposition_uses_fhalf_not_fragmentation(self):
        q = self.expected["pathology_measurements"]
        self.assertAlmostEqual(q["global_circularity"] * q["qshape"] ** 2 * q["fhalf"], 1, places=13)
        self.assertNotEqual(q["fhalf"], q["fragmentation"])

    def test_diagnostic_colour_swap_and_filename_invariance(self):
        rgb = np.array(Image.open(ROOT / "examples/synthetic_mask.png"))
        tumour = np.all(rgb == PALETTE["BCC"], axis=-1)
        rgb[tumour] = PALETTE["SCC"]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "SCC_label_is_not_a_feature.png"
            Image.fromarray(rgb).save(path)
            report = predict_mask(path, mpp_um=3.35, input_domain="manual_annotation")
        self.assertEqual(report["model_result"]["p_SCC_conditional"], self.expected["model_result"]["p_SCC_conditional"])
        self.assertEqual(report["model_result"]["feature_contributions"], self.expected["model_result"]["feature_contributions"])
        for key in self.features:
            self.assertEqual(report["pathology_measurements"][key], self.expected["pathology_measurements"][key])

    def test_optional_features_use_frozen_transformed_medians(self):
        values = dict(self.features); values["qshape"] = None
        result = self.score(values)
        term = result["feature_contributions"][2]
        self.assertTrue(term["imputed"])
        self.assertEqual(term["value_after_imputation"], self.model["imputation_medians"][2])
        self.assertIn("imputed_feature:log_qshape", result["review_reasons"])

    def test_context_does_not_change_predictive_inputs(self):
        a = dict(self.features, inflammation_fraction=0, tumour_coverage=1)
        b = dict(self.features, inflammation_fraction=1, tumour_coverage=0.1, diagnosis="SCC", filename="SCC.png")
        self.assertEqual(self.score(a)["p_SCC_conditional"], self.score(b)["p_SCC_conditional"])

    def test_no_tumour_withholds_score(self):
        values = dict(self.features, envelope_area_mm2=0, retained_component_count=0)
        result = self.score(values)
        self.assertEqual(result["score_status"], "withheld")
        self.assertIsNone(result["p_SCC_conditional"])
        self.assertEqual(result["feature_contributions"], [])

    def test_wrong_scale_withholds_and_invalid_scale_errors(self):
        result = self.score(mpp=1.675)
        self.assertEqual(result["score_status"], "withheld")
        self.assertIn("resolution_outside_fitted_model_domain", result["review_reasons"])
        for bad in [0, -1, float("nan"), float("inf"), True]:
            with self.subTest(scale=bad), self.assertRaises((ValueError, TypeError)):
                self.score(mpp=bad)

    def test_ai_input_domain_is_not_silently_accepted(self):
        for domain in ["ai_prediction", "raw_he", "unknown"]:
            with self.subTest(domain=domain), self.assertRaises(ValueError):
                self.score(domain=domain)

    def test_component_count_must_be_explicit_integer(self):
        for bad in [None, True, -1, 1.5, float("nan"), "not a count"]:
            values = dict(self.features, retained_component_count=bad)
            with self.subTest(count=bad), self.assertRaises(ValueError):
                self.score(values)
        values = dict(self.features); del values["retained_component_count"]
        with self.assertRaises(ValueError):
            self.score(values)

    def test_invalid_predictor_ranges_error(self):
        for key, bad in [("qshape", 0), ("global_circularity", -0.1), ("fragmentation", 1.1), ("fragmentation", -0.1), ("qshape", True)]:
            with self.subTest(key=key, value=bad), self.assertRaises(ValueError):
                self.score(dict(self.features, **{key: bad}))

    def test_nonfinite_optional_predictor_is_imputed(self):
        result = self.score(dict(self.features, qshape=float("nan")))
        self.assertTrue(result["feature_contributions"][2]["imputed"])

    def test_jpeg_grayscale_and_transparency_are_rejected(self):
        source = Image.open(ROOT / "examples/synthetic_mask.png")
        with tempfile.TemporaryDirectory() as directory:
            for mode, filename in [("RGB", "mask.jpg"), ("L", "mask.png"), ("RGBA", "transparent.png")]:
                image = source.convert(mode)
                if mode == "RGBA":
                    image.putalpha(128)
                path = Path(directory) / filename
                image.save(path)
                with self.subTest(mode=mode), self.assertRaises(ValueError):
                    predict_mask(path, mpp_um=3.35, input_domain="manual_annotation")

    def test_raw_colour_image_has_no_evaluable_tumour(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "unannotated_colours.png"
            Image.new("RGB", (40, 40), (144, 104, 77)).save(path)
            result = predict_mask(path, mpp_um=3.35, input_domain="manual_annotation")
        self.assertEqual(result["model_result"]["score_status"], "withheld")
        self.assertEqual(result["pathology_measurements"]["unknown_pixels"], 1600)

    def test_feature_json_and_html_cli(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "score.json"; html = Path(directory) / "score.html"
            call = self.cli("features", "--input", ROOT / "examples/synthetic_features.json", "--mpp", 3.35,
                            "--input-domain", "manual_annotation", "--out", path, "--html", html)
            self.assertEqual(call.returncode, 0, call.stderr)
            report = json.loads(path.read_text())
            self.assertEqual(report["model_result"]["p_SCC_conditional"], self.score()["p_SCC_conditional"])
            self.assertIn("Feature contributions", html.read_text())
            self.assertNotIn("<script", html.read_text())

    def test_csv_cli_matches_api(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "scores.csv"
            call = self.cli("features-csv", "--input", ROOT / "examples/synthetic_features.csv", "--mpp", 3.35,
                            "--input-domain", "manual_annotation", "--out", path)
            self.assertEqual(call.returncode, 0, call.stderr)
            with path.open() as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(len(rows), 2)
            self.assertEqual(float(rows[0]["p_SCC_conditional"]), self.score()["p_SCC_conditional"])

    def test_bad_csv_does_not_write_partial_output(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "bad.csv"; output = Path(directory) / "out.csv"
            source.write_text((ROOT / "examples/synthetic_features.csv").read_text() + "broken,1,0.1,-2,0.1,3\n")
            output.write_text("existing content")
            call = self.cli("features-csv", "--input", source, "--mpp", 3.35,
                            "--input-domain", "manual_annotation", "--out", output)
            self.assertNotEqual(call.returncode, 0)
            self.assertIn("row", call.stderr)
            self.assertEqual(output.read_text(), "existing content")

    def test_json_list_fails_cleanly(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "bad.json"; source.write_text("[]")
            call = self.cli("features", "--input", source, "--mpp", 3.35,
                            "--input-domain", "manual_annotation", "--out", Path(directory) / "out.json")
            self.assertEqual(call.returncode, 2)
            self.assertIn("object", call.stderr)
            self.assertNotIn("Traceback", call.stderr)

    def test_feature_api_has_no_numerical_image_import_dependency(self):
        env = dict(os.environ); env["PYTHONPATH"] = str(ROOT / "src")
        code = "import dermpath_architecture,sys; assert not any(n in sys.modules for n in ['numpy','scipy','PIL'])"
        call = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env)
        self.assertEqual(call.returncode, 0, call.stderr)


if __name__ == "__main__":
    unittest.main()
