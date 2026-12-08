"""Verify a release against the author's existing study archive without copying data.

Usage (after installing this package):
  python provenance/verify_against_archived_study.py \
    --implementation PATH_TO_IMPLEMENTATION --features PATH_TO_NEUTRAL_FEATURES_CSV

Paths are read locally and not included in the public result. The archive itself
is not bundled. Public synthetic tests can be run without any source dataset.
"""
from __future__ import annotations
import argparse
import ast
import csv
import hashlib
import importlib.metadata
import importlib.util
import json
from pathlib import Path
import platform
from dermpath_architecture import load_default_model, predict_mask, score_features
from dermpath_architecture import source_extractor


def parse_cell(value):
    if value == "":
        return None
    if value in {"True", "False"}:
        return value == "True"
    try:
        return float(value)
    except ValueError:
        return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--implementation", required=True, type=Path)
    parser.add_argument("--features", required=True, type=Path)
    parser.add_argument("--out", default=Path(__file__).with_name("release_verification.json"), type=Path)
    args = parser.parse_args()
    implementation = args.implementation
    module_path = implementation / "code/architecture_model.py"
    spec = importlib.util.spec_from_file_location("archived_scorer", module_path)
    archived = importlib.util.module_from_spec(spec); spec.loader.exec_module(archived)
    original_model = archived.load_bundle(implementation / "model/architecture_model_M1.json")
    new_model = load_default_model()
    if original_model != new_model:
        raise AssertionError("Frozen model bundle changed.")
    with args.features.open(newline="", encoding="utf-8") as handle:
        rows = [{k: parse_cell(v) for k, v in row.items()} for row in csv.DictReader(handle)]
    max_difference = 0.0
    for row in rows:
        original = archived.score_measurements(original_model, row, mpp_um=row["mpp_um"], input_domain="manual_annotation")
        new = score_features(row, mpp_um=row["mpp_um"], input_domain="manual_annotation", model=new_model)
        max_difference = max(max_difference, abs(original["p_SCC_conditional"] - new["p_SCC_conditional"]))
        if original != new:
            raise AssertionError("A source-feature score or review field changed.")
    mask_differences = []
    for index in (1, 2):
        original = json.loads((implementation / f"examples/example_{index:03d}_research_report.json").read_text())
        new = predict_mask(implementation / f"examples/anonymous_mask_{index:03d}.png", mpp_um=3.35, input_domain="manual_annotation")
        if original["pathology_measurements"] != new["pathology_measurements"]:
            raise AssertionError("An archived mask measurement changed.")
        if original["model_result"] != new["model_result"]:
            raise AssertionError("An archived mask score or review field changed.")
        mask_differences.append(abs(original["model_result"]["p_SCC_conditional"] - new["model_result"]["p_SCC_conditional"]))
    source_ast = ast.parse((implementation / "code/source_extractor.py").read_text())
    release_ast = ast.parse(Path(source_extractor.__file__).read_text())
    originals = {node.name: ast.dump(node) for node in source_ast.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}
    retained = {node.name: ast.dump(node) for node in release_ast.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}
    for name, body in retained.items():
        if originals.get(name) != body:
            raise AssertionError("Extractor function changed: " + name)
    report = {
        "release": "1.0.0",
        "verification_date": "2026-12-08",
        "kind": "software parity; not clinical or independent diagnostic validation",
        "source_feature_rows": len(rows),
        "source_feature_scorer_max_absolute_probability_difference": max_difference,
        "source_feature_complete_model_result_equality": True,
        "archived_mask_reports_compared": len(mask_differences),
        "archived_mask_measurement_exact_equality": True,
        "archived_mask_complete_model_result_equality": True,
        "archived_mask_max_absolute_probability_difference": max(mask_differences),
        "frozen_model_json_equal": original_model == new_model,
        "extractor_function_ASTs_equal": sorted(retained),
        "source_feature_csv_sha256": hashlib.sha256(args.features.read_bytes()).hexdigest(),
        "original_images_or_per_section_rows_redistributed": False,
        "tested_runtime": {"python": platform.python_version(), **{name: importlib.metadata.version(name) for name in ("numpy", "scipy", "Pillow")}},
    }
    args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
