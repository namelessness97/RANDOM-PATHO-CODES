# Interpretable BCC/SCC Architecture Model

**An openly reusable mathematical and machine-learning implementation for computational dermatopathology.** Developed by **Dr Sayandeep K. Das**, Department of Pathology, BLDE (Deemed to be University), Vijayapura, India, for the study:

> Interpretable Architectural Modelling of BCC and SCC with Peritumoral Inflammatory Assessment: A Computational Pathology Study

This release contains the study's **frozen, fitted M1 logistic-regression model**, its preprocessing parameters, exact architecture extractor, and a usable Python command line/API. Anyone can inspect, run, modify and share this implementation under the [MIT licence](LICENSE). The only bundled images are explicitly synthetic demonstrations.

## What it does

1. Measures tumour area, outline complexity and fragmentation from a **manual tissue-annotation mask**.
2. Produces an interpretable, **conditional BCC-versus-SCC research score** using four frozen features.
3. Reports peritumoral inflammatory-region fraction, field heterogeneity, coverage and input-quality flags separately.
4. Explains each score through its four additive log-odds contributions.

The contribution is the dermatopathology-specific integration of architectural decomposition, transparent classification and separate inflammatory sampling assessment. Logistic regression and area/perimeter mathematics are established methods. The release makes **this study's developed model** accessible; it does not assert the first BCC/SCC AI model in the literature. Earlier interpretable skin-cancer AI research is acknowledged in [References](docs/REFERENCES.md).

**Input boundary:** the model requires an exact-palette manual annotation at **3.35 µm/pixel**, or the corresponding measurements. It does not read raw H&E slides, automatically segment cancer, or provide independently validated clinical risk. A whole-slide detector or AI segmentation stage would require separate development and validation. See the [model card](docs/MODEL_CARD.md).

## Quick start

### Try the calculator without installing Python

On this repository page choose **Code → Download ZIP**, extract the download,
then open `bcc-scc-architecture-model/web/index.html` in a browser. The calculator
runs offline and keeps entered measurements on your computer. Try a clearly
labelled synthetic example, or enter the four raw measurements from a compatible
manual annotation. It displays the SCC research score, each feature's signed
contribution, and a downloadable JSON result. It does not take raw slide images.

See [calculator instructions](web/README.md). The calculator is a downloadable
HTML application, not a separately deployed GitHub Pages website.

### Install the Python mask and batch tools

Use Python **3.12** (Python 3.11+ supported by the package). Download this repository or clone it:

```bash
git clone https://github.com/namelessness97/RANDOM-PATHO-CODES.git
cd RANDOM-PATHO-CODES/bcc-scc-architecture-model
python -m venv .venv
```

Activate the environment with `source .venv/bin/activate` on macOS/Linux or `.venv\Scripts\activate` in Windows Command Prompt, then install:

```bash
python -m pip install ".[mask]"
```

Run the complete synthetic example locally:

```bash
dermpath-model predict-mask --input examples/synthetic_mask.png --mpp 3.35 --input-domain manual_annotation --out generated/report.json --html generated/report.html
```

Open `generated/report.html` in a browser. The JSON contains all measurements, score contributions and review flags. No input is uploaded by this command. The supplied demonstration is a geometric drawing, **not a patient image**, and its score has no diagnostic meaning.

`python -m dermpath_architecture` is an equivalent invocation if the command-line shortcut is unavailable.

### Browser calculator

Download and open [web/index.html](web/index.html) locally in a modern browser for a four-feature calculator with no Python installation. Enter measurements obtained using the specified extraction method, or load its clearly labelled synthetic example. It shows the frozen-model arithmetic and permits a local JSON download. The calculator does not extract features from a slide or mask and does not assess input-image quality. It runs locally without uploading measurements.

### Use measured features without image libraries

The feature scorer uses the Python standard library only. Install with `python -m pip install .` to omit NumPy/SciPy/Pillow, then run:

```bash
dermpath-model features --input examples/synthetic_features.json --mpp 3.35 --input-domain manual_annotation --out generated/feature_report.json
dermpath-model features-csv --input examples/synthetic_features.csv --mpp 3.35 --input-domain manual_annotation --out generated/batch_scores.csv
```

Required CSV columns: `envelope_area_mm2`, `global_circularity`, `qshape`, `fragmentation`, `retained_component_count`. An optional `case_id` is returned unchanged. Supply **raw values**, not already logged or standardised values. The JSON mode also accepts a previous report's `pathology_measurements` object. See [Input format](docs/INPUT_FORMAT.md) and [Output schema](docs/OUTPUT_SCHEMA.md).

### Python API

```python
import json
from dermpath_architecture import load_default_model, score_features, predict_mask

features = json.load(open("examples/synthetic_features.json", encoding="utf-8"))
result = score_features(
    features, mpp_um=3.35, input_domain="manual_annotation"
)
print(result["p_SCC_conditional"])
print(result["feature_contributions"])

report = predict_mask(
    "examples/synthetic_mask.png",
    mpp_um=3.35,
    input_domain="manual_annotation",
)
```

## The mathematical model

For retained, hole-filled tumour components with area $A_i$ and Crofton perimeter $P_i$:

$$
A=\sum_i A_i,\qquad C_g=\frac{4\pi\sum_i A_i}{(\sum_i P_i)^2},\qquad
Q=\frac{\sum_i P_i}{2\sqrt{\pi}\sum_i\sqrt{A_i}},\qquad
F_1=1-\frac{\max_i A_i}{\sum_i A_i}.
$$

With $F_{1/2}=(\sum_i\sqrt{A_i})^2/\sum_i A_i$, the exact decomposition is $C_g=1/(Q^2F_{1/2})$. **$F_1$ and $F_{1/2}$ are different quantities.** The fitted model uses $F_1$, not $F_{1/2}$.

$$
x=(\ln A,\ln C_g,\ln Q,F_1),\quad
z_j=(x_j-\mu_j)/s_j,\quad
\eta=\beta_0+\sum_{j=1}^{4}\beta_jz_j,\quad
p_{SCC}=\frac{1}{1+e^{-\eta}}.
$$

Missing optional geometric features use frozen medians in transformed-feature space before standardisation. Undefined retained tumour or a physical scale outside the fitted domain withholds the score. All full-precision parameters are in [the model JSON](src/dermpath_architecture/model/architecture_model_M1.json); no fitting occurs during prediction. The fixed research class threshold is 0.5.

Inflammation is the annotated inflammatory-region area divided by evaluable stromal-band area within an external 100-µm tumour band in the same tissue fragment. It is **not an immune-cell count** and is **not a predictor in M1**. See [measurement details](docs/INPUT_FORMAT.md).

## Study results and how to interpret them

The study compared M0 (log area + log global circularity) with M1 (M0 + log Q + fragmentation) on **200 manually annotated sections: 140 BCC and 60 SCC**, grouped into **178 partial-linkage clusters**. The original evaluation used five outer folds with three inner folds, grouped splitting, fold-specific preprocessing and tuning, and a fixed threshold.

| Original internal out-of-fold result | M0 basic geometry | M1 architecture |
|---|---:|---:|
| Accuracy | 83.0% | **90.5%** |
| Balanced accuracy | 79.29% | **89.40%** |
| SCC sensitivity | 70.0% | **86.67%** |
| BCC sensitivity | 88.57% | **92.14%** |
| AUROC | 0.920 | **0.943** |

Balanced accuracy improved by **10.12 percentage points** (conditional cluster-bootstrap 95% interval **4.53–16.22**). The post-hoc paired cluster sign-swap test gave Holm-adjusted **P=0.00154** for balanced accuracy and accuracy. These tests are conditional on the original fixed out-of-fold predictions and cluster exchangeability; they do not establish independent clinical superiority. The AUROC-difference interval included zero.

**The downloadable model was subsequently refitted on all 200 sections.** Its score on an original section is an in-fitting-data prediction, not that section's held-out research result. The headline table describes the separately evaluated training procedure, not a new independent test of this all-data weight file. Earlier source-data/hypothesis examination and incomplete patient linkage also limit inference. Aggregate source tables and the evaluation boundary are documented in [Validation](docs/VALIDATION.md).

The study's inflammatory extension did not establish a stable additional classification benefit. Keeping inflammation separate preserves its role as contextual morphology and sampling information.

## Annotation and integration

The source annotations were produced in **ImageJ**. A QuPath workflow is a proposed compatible export route; this release does not claim a newly performed QuPath annotation study. QuPath GeoJSON or integer-label exports must be converted to the documented RGB palette and matched physical grid before use. The release accepts PNG, not raw GeoJSON or OME-TIFF. [Input format](docs/INPUT_FORMAT.md) specifies each class colour and the required provenance.

A research pipeline can call `score_features` after computing compatible measurements or `predict_mask` after generating a compatible **manual** mask. Predicted masks from another AI model, arbitrary crops, other resolutions, benign tissue and other diagnostic classes are outside the fitted model's established domain. Altering the feature extractor, scaling, threshold or weights creates a different model requiring a new evaluation.

## Tests and provenance

```bash
python -m unittest discover -s tests -v
```

[Frozen model manifest](provenance/frozen_model_manifest.json) records hashes. The coefficient JSON and portable mathematical scorer are byte-identical to the completed study; retained extraction-function bodies are unchanged. [Release verification](provenance/release_verification.json) records frozen-prediction and original-mask parity checks. Synthetic tests check domain guards, label/filename independence, feature arithmetic and both CLI input modes.

## Reuse and citation

Use [CITATION.cff](CITATION.cff) to cite this release and cite the original dataset authors when using their data. [References](docs/REFERENCES.md) lists the original study, dataset and methodological context. The [MIT licence](LICENSE) applies to this release's code, fitted parameters, documentation and synthetic examples; original dataset images are not bundled or relicensed. See [NOTICE](NOTICE.md).

Hospital validation, independent multi-institutional data, other skin diagnoses and an automated WSI segmentation front end are future study directions.
