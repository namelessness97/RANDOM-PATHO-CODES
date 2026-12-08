# Output schema (1.0)

The CLI writes UTF-8 JSON with non-finite measurements represented as `null`. A mask report contains:

| Field | Meaning |
|---|---|
| `schema_version` | Report schema version, currently `1.0` |
| `input_filename_for_provenance_only` | Basename only; never used to classify |
| `pathology_measurements` | Geometry, inflammatory-band and field/coverage measurements |
| `model_result` | Frozen conditional BCC/SCC score and its decomposition |
| `interpretation` | Measurement-domain definitions |

Feature JSON reports contain `schema_version`, `pathology_measurements` and `model_result`.

## Main model-result fields

| Field | Meaning |
|---|---|
| `model_id` | Exact fitted-bundle identifier |
| `score_status` | `computed_research_score` or `withheld` |
| `p_SCC_conditional` | Logistic model output for SCC within the restricted BCC/SCC task |
| `p_BCC_conditional` | 1 − p(SCC) |
| `research_class_at_fixed_0_5` | SCC for p≥0.5, BCC otherwise; `null` when withheld |
| `linear_predictor_log_odds` | Intercept + four signed standardized-feature terms; absent when withheld |
| `feature_contributions` | Raw transformed value, imputation indicator, centring/scaling, coefficient and additive term for each feature |
| `review_reasons` | Input-domain blockers, quality flags, missing context and imputation reasons |
| `input_in_fitting_dataset` | Exact mask SHA-256 matched a bundled original dataset hash |
| `matching_training_section_id` | Public source section identifier if the hash matched |

`input_in_fitting_dataset=false` only means there was no exact byte-level hash match; it does **not** prove the input is an independent patient or independent image. Re-encoding a training mask can change its file hash.

When there is no retained tumour or the scale is outside 3.35 µm/pixel, probabilities and class are `null` and contributions are empty. A computed score can still carry review flags and is always a research output. Flags do not use validated clinical action thresholds. Probability calibration for clinical deployment has not been established.

## Geometry and inflammatory fields

| Key | Unit / definition |
|---|---|
| `envelope_area_mm2` | Total retained envelope area, mm² |
| `perimeter_mm` | Sum of retained envelope Crofton perimeters, mm |
| `global_circularity` | Global area/perimeter summary, Cg |
| `qshape` | Component-normalized contour measure, Q |
| `fragmentation` | 1 − largest envelope area / total envelope area, F1 |
| `fhalf` | (sum square roots of component areas)² / total area |
| `retained_component_count` | Components after filtering and hole filling |
| `inflammation_fraction` | Full-band annotated inflammatory-region area fraction |
| `inflammation_heterogeneity` | Weighted SD across eligible fields |
| `tumour_coverage` | Fraction of raw tumour area in eligible fields |
| `inflammation_band_coverage` | Fraction of evaluable band area in eligible fields |
| `n_eligible_fields` | Number of eligible nominal 500-µm fields |

Additional diagnostic counts, area denominators, width/height and source-file hash are supplied for audit. Both carcinoma class counts are descriptive and never enter the model.

## Batch CSV

Columns: `case_id`, `score_status`, `p_SCC_conditional`, `p_BCC_conditional`, `research_class_at_fixed_0_5`, `review_reasons`. Review reasons are semicolon-separated; withheld probabilities/classes are empty. All rows are validated before writing so a malformed row cannot silently yield a partial output. Use individual JSON reports when complete feature contributions are needed.
