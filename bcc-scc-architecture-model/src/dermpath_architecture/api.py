"""Portable feature scoring; numerical image libraries are loaded only for masks."""
from __future__ import annotations
from importlib.resources import files
import json
import math
from .architecture_model import validate_bundle, score_measurements


def load_default_model():
    """Load the bundled, frozen all-200-section M1 refit."""
    asset = files("dermpath_architecture").joinpath("model/architecture_model_M1.json")
    return validate_bundle(json.loads(asset.read_text(encoding="utf-8")))


def score_features(measurements, *, mpp_um, input_domain, model=None):
    """Score raw measurements; transform/impute/standardise with frozen parameters.

    Required geometry: positive envelope_area_mm2 and integer
    retained_component_count. Missing Q/circularity/fragmentation are imputed
    with the frozen transformed-feature medians and explicitly flagged.
    """
    if not isinstance(measurements, dict):
        raise ValueError("Measurements must be a dictionary/object.")
    if "retained_component_count" not in measurements:
        raise ValueError("Provide retained_component_count explicitly.")
    count = measurements["retained_component_count"]
    if isinstance(count, bool):
        raise ValueError("retained_component_count must be a nonnegative integer.")
    try:
        numeric_count = float(count)
    except (TypeError, ValueError) as error:
        raise ValueError("retained_component_count must be a nonnegative integer.") from error
    if not math.isfinite(numeric_count) or numeric_count < 0 or not numeric_count.is_integer():
        raise ValueError("retained_component_count must be a nonnegative integer.")
    data = dict(measurements)
    data["retained_component_count"] = int(numeric_count)
    return score_measurements(model or load_default_model(), data,
                              mpp_um=mpp_um, input_domain=input_domain)


def predict_mask(mask_path, *, mpp_um, input_domain, model=None):
    """Extract the frozen features from an exact-palette PNG manual annotation."""
    from .mask import predict_file
    return predict_file(mask_path, model or load_default_model(),
                        mpp_um=mpp_um, input_domain=input_domain)
