# Evaluation and release verification

## Clinical-study evaluation versus implementation testing

These are two distinct records:

1. **Original internal evaluation:** the study's grouped nested cross-validation produced held-out predictions for each of 200 sections. M0 used ln(area) and ln(global circularity). M1 added ln(Q) and F1. M2 additionally tested inflammation. Models used fold-specific median imputation, scaling and C tuning. Outer folds=5, inner folds=3, seed=20261031; C grid=0.01,0.1,1,10; tuning criterion=log loss; fixed class threshold=0.5.
2. **Public inference bundle:** after that evaluation, M1 was refitted to all 200 sections using C=10 selected with a separate five-fold grouped tuning procedure. The bundled weights reproduce this all-data refit. It is not an untouched independent validation model.

This distinction follows the general need to include tuning inside validation when estimating a tuned model's performance; see [Varma and Simon](https://doi.org/10.1186/1471-2105-7-91). The present experiment remains exploratory and internal.

## Recorded original results

Aggregate records are supplied in:

- [original_performance_metrics.csv](../provenance/original_performance_metrics.csv)
- [original_paired_metric_differences.csv](../provenance/original_paired_metric_differences.csv)
- [original_posthoc_paired_tests.csv](../provenance/original_posthoc_paired_tests.csv)

Accuracy increased from 83.0% to 90.5% (+7.5 percentage points; conditional cluster-bootstrap 95% interval 3.09–12.12). Balanced accuracy increased from 79.29% to 89.40% (+10.12 points; interval 4.53–16.22). SCC sensitivity increased from 70.0% to 86.67%. AUROC increased from 0.920 to 0.943, but the difference interval (−0.00162 to +0.04910) included zero.

Intervals used 5,000 cluster-bootstrap replicates conditional on fixed out-of-fold predictions. Clusters represent available partial patient linkage. The post-hoc exact paired model-label sign-swap test operated at cluster level; 21 clusters contributed nonzero differences. Two endpoints (accuracy and balanced accuracy) formed the Holm adjustment family; adjusted P=0.001541 for both. That significance is conditional on the original predictions and cluster exchangeability, not an unconditional test of the whole model-development algorithm.

Adding inflammation (M2 versus M1) changed accuracy by only 0.5 percentage points and did not establish a stable additional classification benefit. The public release therefore exposes the fitted M1 classifier and reports inflammation separately, consistent with the completed study.

Repeated internal validation and resolution sensitivity analyses in the conference study do not add independent patients. Exact source-hash recognition in the bundle flags known fitting images but cannot identify all re-encodings or related sections. All-data-refit predictions must not substitute for the archived out-of-fold predictions in performance calculations.

## Implementation verification

[release_verification.json](../provenance/release_verification.json) records the public-package parity checks, runtime and test counts. The original [arithmetic export check](../provenance/original_export_arithmetic_verification.json) found maximum absolute difference 2.22×10⁻¹⁶ between the portable JSON scorer and the fitted scikit-learn pipeline on its source rows.

The public release additionally checks:

- Exact hashes for the archived weight bundle and mathematical scorer.
- Retained extractor function bodies against the archived source.
- Public-wrapper scores against all 200 available source-feature rows and two archived source-mask reports, without redistributing those inputs.
- Synthetic label-swap and filename invariance, the Cg·Q²·Fhalf identity, median imputation, no-tumour withholding and physical-scale/domain guards.
- CLI JSON/CSV output and failure on malformed inputs; opaque lossless mask requirements.
- Installation of the distributable wheel and a self-contained HTML report smoke test.

The synthetic fixtures have no diagnostic reference label. Passing these tests establishes implementation consistency, not clinical accuracy. Original source-data rows and histology/mask pixels are intentionally absent from the public package.
