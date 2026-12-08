"""Rebuild the public geometric fixtures; no patient or slide data are used."""
from pathlib import Path
import csv
import json
from PIL import Image, ImageDraw
from dermpath_architecture import predict_mask
from dermpath_architecture.source_extractor import PALETTE

ROOT = Path(__file__).resolve().parent
RAW = ["envelope_area_mm2", "global_circularity", "qshape", "fragmentation",
       "retained_component_count"]


def make_mask(path, second=False):
    image = Image.new("RGB", (512, 384), PALETTE["BKG"])
    draw = ImageDraw.Draw(image)
    draw.rectangle((12, 12, 499, 371), fill=PALETTE["RET"])
    draw.rectangle((20, 20, 491, 75), fill=PALETTE["PAP"])
    draw.rectangle((130, 55, 200, 285), fill=PALETTE["INF"])
    draw.rectangle((320, 190, 460, 265), fill=PALETTE["INF"])
    draw.ellipse((45, 90, 170, 230), fill=PALETTE["BCC"])
    draw.ellipse((235, 105, 335, 205), fill=PALETTE["BCC"])
    draw.rectangle((365, 110, 435, 190), fill=PALETTE["BCC"])
    if second:
        draw.rectangle((100, 155, 405, 175), fill=PALETTE["BCC"])
        draw.rectangle((190, 230, 270, 315), fill=PALETTE["BCC"])
    image.save(path)


def main():
    rows = []
    for i, name in enumerate(["synthetic_mask.png", "synthetic_mask_connected.png"]):
        path = ROOT / name
        make_mask(path, second=bool(i))
        report = predict_mask(path, mpp_um=3.35, input_domain="manual_annotation")
        features = {key: report["pathology_measurements"][key] for key in RAW}
        rows.append({"case_id": f"synthetic_{i + 1}", **features})
        if i == 0:
            (ROOT / "synthetic_features.json").write_text(json.dumps(features, indent=2) + "\n", encoding="utf-8")
            (ROOT / "synthetic_expected_report.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    with (ROOT / "synthetic_features.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["case_id"] + RAW)
        writer.writeheader(); writer.writerows(rows)


if __name__ == "__main__":
    main()
