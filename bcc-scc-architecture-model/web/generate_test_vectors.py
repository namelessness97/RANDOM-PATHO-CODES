"""Regenerate reference arithmetic fixtures from the original project, not images.

Usage:
  python web/generate_test_vectors.py --source-root /path/to/original/project --output /tmp/architecture_parity_vectors.json

The fixture contains only four derived features per row, a component count, and
the canonical Python scorer's arithmetic outputs. It contains no patient labels,
section identifiers, histology images, or segmentation masks.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import importlib.util
import json
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--source-root", required=True, type=Path)
parser.add_argument("--output", required=True, type=Path, help="Private fixture destination outside the public repository.")
args = parser.parse_args()
root = args.source_root
code = root / "dermpath_conference_final/implementation/code/architecture_model.py"
model_path = root / "dermpath_conference_final/implementation/model/architecture_model_M1.json"
csv_path = root / "ai_dermatopathology_model/data/neutral_manual_features.csv"
spec = importlib.util.spec_from_file_location("reference_architecture", code)
reference = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reference)
model = reference.load_bundle(model_path)
names = ["envelope_area_mm2", "global_circularity", "qshape", "fragmentation"]

def make_vector(data, name):
    out = reference.score_measurements(model, data, mpp_um=3.35, input_domain="manual_annotation")
    if out["score_status"] != "computed_research_score":
        raise ValueError("Reference vector unexpectedly withheld: " + name)
    return {
        "vector": name,
        "features": {key: data[key] for key in names},
        "retained_component_count": data["retained_component_count"],
        "expected": {
            "p_SCC_conditional": out["p_SCC_conditional"],
            "linear_predictor_log_odds": out["linear_predictor_log_odds"],
            "contributions": [x["contribution_to_SCC_log_odds"] for x in out["feature_contributions"]],
            "transformed": [x["transformed_value"] for x in out["feature_contributions"]],
            "standardised": [x["standardised_value"] for x in out["feature_contributions"]],
        },
    }

original = []
with csv_path.open(newline="") as stream:
    for index, row in enumerate(csv.DictReader(stream), 1):
        data = {name: float(row[name]) for name in names}
        data["retained_component_count"] = int(row["retained_component_count"])
        original.append(make_vector(data, "original_arithmetic_vector_" + str(index).zfill(3)))
if len(original) != 200:
    raise ValueError("Expected exactly 200 original rows.")
synthetic_data = [
    ("compact", dict(envelope_area_mm2=.5, global_circularity=1/(1.1*1.1), qshape=1.1, fragmentation=0, retained_component_count=1)),
    ("irregular", dict(envelope_area_mm2=6, global_circularity=1/(2.6*2.6), qshape=2.6, fragmentation=0, retained_component_count=1)),
    ("distributed", dict(envelope_area_mm2=3, global_circularity=1/(3*1.8*1.8), qshape=1.8, fragmentation=2/3, retained_component_count=3)),
]
fixture = {
    "purpose": "Arithmetic parity only; these all-data-refit outputs are not out-of-fold validation predictions.",
    "original_row_count": len(original),
    "source_feature_csv_sha256": hashlib.sha256(csv_path.read_bytes()).hexdigest(),
    "source_model_sha256": hashlib.sha256(model_path.read_bytes()).hexdigest(),
    "source_scorer_sha256": hashlib.sha256(code.read_bytes()).hexdigest(),
    "source_data_reference": "Thomas SM et al. Data in Brief. 2021;39:107587. doi:10.1016/j.dib.2021.107587",
    "synthetic": [make_vector(data, name) for name, data in synthetic_data],
    "original": original,
}
destination = args.output.resolve()
repository = Path(__file__).resolve().parents[1]
if destination.is_relative_to(repository):
    raise ValueError("Source-derived vectors must be written outside the public repository.")
destination.parent.mkdir(parents=True, exist_ok=True)
destination.write_text(json.dumps(fixture, indent=2) + "\n", encoding="utf-8")
print(json.dumps({"written": str(destination), "original_rows": len(original), "synthetic_rows": len(synthetic_data)}))

