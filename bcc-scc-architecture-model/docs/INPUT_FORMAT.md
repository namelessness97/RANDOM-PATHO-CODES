# Input and measurement specification

## Supported inputs

- Opaque, lossless **PNG** with exact RGB tissue-class colours and square pixels at **3.35 µm/pixel**.
- A JSON object or CSV row containing compatible **raw** feature measurements, also measured at 3.35 µm/pixel.
- Whole-section geometry is required. An arbitrary tile or crop changes fragmentation and is not equivalent to the study measurement domain.

RGB, opaque RGBA and opaque palette PNG files are accepted. Transparent pixels, JPEG, grayscale integer masks and raw slide formats are rejected. No colour matching or stain normalization is performed. Do not antialias categorical masks. When categorical resampling is required in a separately validated workflow, use nearest-neighbour interpolation and preserve the scale metadata; merely changing the command's `--mpp` value does not convert an image.

The `--mpp` argument is mandatory because PNG resolution tags do not reliably encode histology calibration. A value different from the fitted scale withholds the score, even if descriptive measurements can be calculated.

## Exact palette

| Code | Class | RGB |
|---|---|---|
| BKG | Background | (0, 0, 0) |
| EPI | Epidermis | (73, 0, 106) |
| GLD | Gland | (108, 0, 115) |
| INF | Inflammatory region | (145, 1, 122) |
| RET | Reticular dermis | (181, 9, 130) |
| FOL | Follicle | (216, 47, 148) |
| PAP | Papillary dermis | (236, 85, 157) |
| HYP | Hypodermis | (254, 246, 242) |
| KER | Keratin | (248, 123, 168) |
| BCC | BCC annotation | (127, 255, 255) |
| SCC | SCC annotation | (127, 255, 142) |
| IEC | Intraepidermal carcinoma | (255, 127, 127) |

Both BCC and SCC colours are combined into **one diagnosis-neutral tumour union before feature extraction**. Swapping these two colours cannot change the score. Filenames and diagnosis columns are not predictive inputs. A manual tumour annotation is still required: this union avoids directly passing the annotation class name as a feature, but does not make the process autonomous cancer detection.

Off-palette pixels receive an unknown label and a review flag. They are excluded from recognized-tissue and evaluable-band denominators. The frozen implementation defines tissue connectivity by nonblack pixels, so off-palette nonblack pixels can still affect fragment connectivity. This inherited behaviour is preserved, documented and not silently changed in the release. Export exact colours.

## Geometry

1. Combine BCC and SCC pixels; identify 8-connected raw components.
2. Retain components with raw area at least **1,000 µm²**.
3. Fill holes in the retained union and relabel 8-connected envelopes.
4. Calculate envelope area and four-direction Crofton perimeter for each retained envelope.
5. Aggregate `envelope_area_mm2`, `global_circularity`, `qshape` and `fragmentation` as in the README equations.

The filter is applied before hole filling. Connected segmentation regions are not automatically proven biological nests or tumour budding. Component count can change after hole filling. `retained_component_count` is the count after that final relabelling. Pixelation affects perimeter estimates, which is one reason to preserve the fitted resolution.

## Inflammation and sampling

The inflammatory band uses the hole-filled **full raw tumour union**, before the small-component geometry filter. It includes eligible pixels within an external Euclidean **100-µm** band and within the same 8-connected nonblack tissue fragment. Only INF, PAP, RET and HYP pixels are evaluable band tissue.

`inflammation_fraction = inflammatory band area / evaluable band area`.

The grid uses non-overlapping nominal **500-µm square fields** with boundaries rounded to pixels. A field must contain at least 1% tumour, 20% recognized tissue and 1% evaluable band, expressed relative to nominal field area. Field heterogeneity is the band-area-weighted population standard deviation of field inflammation fractions. Tumour coverage and band coverage are reported separately. Full-band inflammation and eligible-field inflammation have different denominators; incomplete coverage is explicitly flagged.

## Feature-only format

```json
{
  "envelope_area_mm2": 0.42,
  "global_circularity": 0.18,
  "qshape": 1.25,
  "fragmentation": 0.50,
  "retained_component_count": 3
}
```

These numbers demonstrate syntax only; use the bundled synthetic examples for internally consistent geometry. The first three predictors must be positive when provided. Fragmentation must be between 0 and 1. Count must be an explicit nonnegative integer. Missing area/count or no retained tumour does not permit a score. Missing Q, circularity or fragmentation uses the frozen transformed-feature median and is flagged. JSON `null`/empty CSV cells represent missing values; non-finite numeric predictor values are also treated as missing by the frozen scorer.

Feature-only inputs cannot establish whether supplied numbers were measured correctly or belong to one geometric object. The caller is responsible for units, resolution and extraction equivalence. Do not use ratios from an unrelated analysis package without checking its segmentation, filtering, perimeter and filling conventions. Missing inflammation/coverage inputs are reported as undefined review fields and do not alter M1's four predictive features.

## QuPath compatibility

The original dataset's annotation software was ImageJ; its exact version was not reported in the source record. QuPath may be used for a future compatible annotation/export workflow. Preserve classified objects as GeoJSON and export a lossless integer-label mask plus a sidecar containing class map, source dimensions, pixel calibration, downsample, coordinate origin, overlap policy and software versions. Explicitly convert integer labels into this exact RGB palette. QuPath GeoJSON, OME-TIFF and integer masks are not accepted directly by this PNG decoder. No new QuPath annotation or export-equivalence experiment is claimed in this release. Consult the [official QuPath export documentation](https://qupath.readthedocs.io/en/stable/docs/advanced/exporting_annotations.html).
