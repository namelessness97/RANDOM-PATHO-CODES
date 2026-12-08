# Synthetic demonstration inputs

These images were generated from rectangles and ellipses by `make_synthetic_example.py`. They contain **no tissue photographs, patient pixels or clinical labels**. The palette matches the software input contract solely to exercise the pipeline. The generated BCC/SCC scores are mathematical demonstrations and are not accuracy observations.

- `synthetic_mask.png`: three separated geometric tumour regions with surrounding drawn inflammatory regions.
- `synthetic_mask_connected.png`: a second geometry with bridges and another component.
- `synthetic_features.json`: raw features extracted from the first drawing.
- `synthetic_features.csv`: two rows, one per drawing.
- `synthetic_expected_report.json`: the frozen expected first-mask report used for release regression testing.

After installation, reproduce all five assets with:

```bash
python examples/make_synthetic_example.py
```

The real source study images and masks are not redistributed in this repository. Use the [original dataset](https://doi.org/10.14264/8be4bd0) according to its own terms when conducting research.
