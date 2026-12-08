"""Command-line interface for individual masks, feature JSON and feature CSV."""
from __future__ import annotations
import argparse
import csv
from html import escape
import json
from pathlib import Path
import sys
from . import __version__
from .api import load_default_model, score_features, predict_mask
from .architecture_model import load_bundle

RAW = ["envelope_area_mm2", "global_circularity", "qshape", "fragmentation"]


def save_json(path, payload):
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def feature_row(row):
    result = dict(row)
    for key in RAW + ["retained_component_count"]:
        value = row.get(key)
        result[key] = None if value is None or str(value).strip() == "" else float(value)
    return result


def write_html(payload, path):
    """Self-contained report without uploads, scripts or external resources."""
    score = payload.get("model_result", payload)
    q = payload.get("pathology_measurements", {})
    def fmt(value):
        return "Not evaluable" if value is None else f"{value:.6g}" if isinstance(value, float) else str(value)
    def row(label, value):
        return f"<tr><th>{escape(label)}</th><td>{escape(fmt(value))}</td></tr>"
    main_rows = "".join(row(k, score.get(k)) for k in ["score_status", "research_class_at_fixed_0_5", "p_SCC_conditional", "p_BCC_conditional"])
    measurements = "".join(row(k, q.get(k)) for k in RAW + ["retained_component_count", "inflammation_fraction", "inflammation_heterogeneity", "tumour_coverage", "inflammation_band_coverage"]) if q else ""
    contributions = "".join(row(v["feature"], v["contribution_to_SCC_log_odds"]) for v in score["feature_contributions"])
    reasons = "".join(f"<li>{escape(s.replace('_',' '))}</li>" for s in score["review_reasons"])
    content = f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Dermatopathology architecture research report</title><style>body{{font:17px/1.5 Arial,sans-serif;max-width:960px;margin:40px auto;padding:0 24px;color:#282828}}h1,h2{{color:#7a141c}}table{{border-collapse:collapse;width:100%;margin-bottom:24px}}th,td{{padding:9px;border-bottom:1px solid #ddd;text-align:left}}th{{font-weight:400}}.note{{background:#f9efe0;padding:16px}}code{{overflow-wrap:anywhere}}</style><h1>BCC/SCC architecture research report</h1><p class="note">Input: a manual annotation or its measured features. The score is conditional on the BCC-versus-SCC research task and requires pathology review.</p><h2>Model output</h2><table>{main_rows}</table><h2>Measurements</h2><table>{measurements}</table><h2>Feature contributions to SCC log odds</h2><table>{row("Intercept",score["intercept_log_odds"])}{contributions}</table><p>Correlated descriptors make these terms unsuitable for causal interpretation.</p><h2>Review information</h2><ul>{reasons}</ul><p>Model: <code>{escape(score["model_id"])}</code>. Inflammation is reported separately and does not enter M1. This local report contains no network scripts or data uploads.</p></html>'''
    target = Path(path); target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


def parser():
    p = argparse.ArgumentParser(description="Interpretable BCC/SCC research scoring from manual annotations; no raw-H&E detection.")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="command", required=True)
    for command in ["predict-mask", "features", "features-csv"]:
        s = sub.add_parser(command)
        s.add_argument("--input", required=True, type=Path, help="PNG mask, measurement JSON, or feature CSV")
        s.add_argument("--mpp", required=True, type=float, help="Micrometres per pixel; frozen model domain is 3.35")
        s.add_argument("--input-domain", required=True, choices=["manual_annotation"])
        s.add_argument("--model", type=Path, help="Optional compatible JSON bundle; default is the frozen included M1 model")
        s.add_argument("--out", required=True, type=Path, help="Output JSON (mask/features) or CSV (features-csv)")
        if command != "features-csv":
            s.add_argument("--html", type=Path, help="Optional standalone local HTML report")
    return p


def main(argv=None):
    p = parser(); args = p.parse_args(argv)
    try:
        model = load_bundle(args.model) if args.model else load_default_model()
        if args.command == "predict-mask":
            payload = predict_mask(args.input, mpp_um=args.mpp, input_domain=args.input_domain, model=model)
        elif args.command == "features":
            data = json.loads(args.input.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("Feature JSON must contain an object of measurements.")
            data = data.get("pathology_measurements", data)
            payload = {"schema_version":"1.0", "pathology_measurements":data,
                       "model_result":score_features(data,mpp_um=args.mpp,input_domain=args.input_domain,model=model)}
        else:
            outputs = []
            with args.input.open(newline="", encoding="utf-8-sig") as handle:
                reader = csv.DictReader(handle)
                required = set(RAW + ["retained_component_count"])
                if not required.issubset(reader.fieldnames or []):
                    raise ValueError("CSV requires columns: " + ", ".join(sorted(required)))
                for line, row in enumerate(reader, start=2):
                    try:
                        result = score_features(feature_row(row), mpp_um=args.mpp, input_domain=args.input_domain, model=model)
                    except (ValueError, TypeError) as error:
                        raise ValueError(f"CSV row {line}: {error}") from error
                    outputs.append({"case_id":row.get("case_id",str(line-1)),
                                    **{k:result[k] for k in ["score_status","p_SCC_conditional","p_BCC_conditional","research_class_at_fixed_0_5"]},
                                    "review_reasons":";".join(result["review_reasons"])})
            if not outputs:
                raise ValueError("CSV contains no measurement rows.")
            args.out.parent.mkdir(parents=True, exist_ok=True)
            with args.out.open("w", newline="", encoding="utf-8") as handle:
                writer=csv.DictWriter(handle,fieldnames=list(outputs[0]));writer.writeheader();writer.writerows(outputs)
            print(json.dumps({"output":str(args.out),"rows":len(outputs),"model_id":model["model_id"]}))
            return
        save_json(args.out,payload)
        if args.html:
            write_html(payload,args.html)
        print(json.dumps({"output":str(args.out),"score_status":payload["model_result"]["score_status"],"model_id":model["model_id"]}))
    except ImportError as error:
        p.exit(2,"Mask extraction needs the optional dependencies: python -m pip install '.[mask]'\n"+str(error)+"\n")
    except (OSError, ValueError, TypeError, KeyError) as error:
        p.exit(2,str(error)+"\n")


if __name__ == "__main__":
    main()
