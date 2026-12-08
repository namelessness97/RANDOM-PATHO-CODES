"""Manual annotation-mask extraction using the archived measurement functions."""
from __future__ import annotations
from pathlib import Path
import hashlib
import math
import numpy as np
from PIL import Image
from .architecture_model import score_measurements
from .source_extractor import decode, extract_maps


def clean(value):
    if isinstance(value, dict):
        return {str(k): clean(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [clean(v) for v in value]
    if isinstance(value, (np.floating, float)):
        return float(value) if math.isfinite(value) else None
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.bool_):
        return bool(value)
    return value


def predict_file(mask_path, model, *, mpp_um, input_domain):
    if isinstance(mpp_um, bool):
        raise ValueError("Supply a finite positive micrometres-per-pixel value.")
    try:
        scale = float(mpp_um)
    except (TypeError, ValueError) as error:
        raise ValueError("Supply a finite positive micrometres-per-pixel value.") from error
    if not math.isfinite(scale) or scale <= 0:
        raise ValueError("Supply a finite positive micrometres-per-pixel value.")
    if input_domain != "manual_annotation":
        raise ValueError("The released model accepts manual_annotation inputs.")
    path = Path(mask_path)
    with Image.open(path) as image:
        if image.format != "PNG":
            raise ValueError("Supply a lossless exact-palette PNG annotation mask.")
        if image.mode not in {"RGB", "RGBA", "P"}:
            raise ValueError("Supply an RGB/palette PNG using the documented tissue colours.")
        if "transparency" in image.info or image.mode == "RGBA":
            alpha = np.asarray(image.convert("RGBA"))[:, :, 3]
            if np.any(alpha != 255):
                raise ValueError("Transparent mask pixels are ambiguous; export an opaque RGB PNG.")
    labels, tissue = decode(path)
    quantities = extract_maps(labels, tissue, scale, minimum_area=1000., radius=100.)
    quantities.update({"source_mask_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                       "width_px": int(labels.shape[1]), "height_px": int(labels.shape[0])})
    result = score_measurements(model, quantities, mpp_um=scale, input_domain=input_domain)
    return clean({
        "schema_version": "1.0",
        "input_filename_for_provenance_only": path.name,
        "input_file_type": "exact-palette manual annotation mask",
        "pathology_measurements": quantities,
        "model_result": result,
        "interpretation": {
            "architecture_domain": "retained tumour envelopes across the supplied mask",
            "inflammation_domain": "full external 100-µm band",
            "heterogeneity_domain": "eligible nonoverlapping nominal 500-µm fields",
            "inflammation_is": "annotated region-area fraction, not immune-cell count",
            "component_interpretation": "connected segmentation regions, not proven nests or tumour budding",
            "clinical_status": "annotation-assisted research; no autonomous H&E/WSI diagnostic claim"
        }
    })
