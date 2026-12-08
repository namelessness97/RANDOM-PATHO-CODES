# References and source attribution

## Original data and prior interpretable skin-cancer AI

1. Thomas SM, Lefevre JG, Baxter G, Hamilton NA. **Non-melanoma skin cancer segmentation for histopathology dataset.** *Data in Brief*. 2021;39:107587. [DOI](https://doi.org/10.1016/j.dib.2021.107587) · [PubMed](https://pubmed.ncbi.nlm.nih.gov/34877372/). Original dataset: [University of Queensland, DOI 10.14264/8be4bd0](https://doi.org/10.14264/8be4bd0). Cite this source when using the original images/annotations.
2. Thomas SM, Lefevre JG, Baxter G, Hamilton NA. **Interpretable deep learning systems for multi-class segmentation and classification of non-melanoma skin cancer.** *Medical Image Analysis*. 2021;68:101915. [DOI](https://doi.org/10.1016/j.media.2020.101915) · [PubMed](https://pubmed.ncbi.nlm.nih.gov/33260112/). This earlier work already used interpretable segmentation/classification of skin cancers; our contribution is the specific architectural decomposition and reproducible annotation-assisted model developed in this study.

## Methodological context

3. Varma S, Simon R. **Bias in error estimation when using cross-validation for model selection.** *BMC Bioinformatics*. 2006;7:91. [DOI/full text](https://doi.org/10.1186/1471-2105-7-91). Supports the distinction between model tuning and an outer validation loop.

## Morphometry and tumour microenvironment

4. Lesack K, Naugler C. **Morphometric characteristics of basal cell carcinoma peritumoral stroma varies among basal cell carcinoma subtypes.** *BMC Dermatology*. 2012;12:1. [DOI/full text](https://doi.org/10.1186/1471-5945-12-1). Earlier work measured tumour nests and stroma in 98 BCC slides, including circularity and inflammatory reaction.
5. Lan X, Guo G, Wang X, et al. **Differentiation and risk stratification of basal cell carcinoma with deep learning on histopathologic images and measuring nuclei and tumor microenvironment features.** *Skin Research and Technology*. 2024;30:e13571. [DOI/full text](https://doi.org/10.1111/srt.13571). Earlier quantitative morphology and microenvironment models addressed BCC versus trichoepithelioma and BCC risk strata, a different target from this BCC–SCC architecture classifier.

This specific integration and incremental comparison are the contribution of the present study. A targeted search did not establish worldwide priority, and the release does not claim the first skin-cancer AI, first morphology model or first openly available BCC/SCC code.

## Software documentation

- [Python](https://docs.python.org/3/)
- [NumPy](https://numpy.org/doc/stable/)
- [SciPy ndimage](https://docs.scipy.org/doc/scipy/reference/ndimage.html)
- [Pillow](https://pillow.readthedocs.io/en/stable/)
- [Scikit-learn LogisticRegression](https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.LogisticRegression.html), used in the archived fitting workflow; not required for frozen inference.
- [QuPath annotation export](https://qupath.readthedocs.io/en/stable/docs/advanced/exporting_annotations.html), a proposed compatible annotation/export route; not the original source annotation software.

The conference study's own results are traced to the aggregate study outputs in [Validation](VALIDATION.md), not attributed to an external publication. Do not compare this manual-mask conditional classifier's numbers directly with raw-image AI studies as though their inputs, splits and tasks were the same.
