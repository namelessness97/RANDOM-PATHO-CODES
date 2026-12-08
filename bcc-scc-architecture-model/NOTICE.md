# Attribution and scope of the licence

The MIT licence covers this implementation, its fitted mathematical-model
parameters, documentation and synthetic examples. Original histology images
and tissue annotation masks are not redistributed in this repository. Obtain
the source dataset from its authors and comply with its own terms.

The model was developed by Sayandeep K. Das using the published dataset:

Thomas SM, Lefevre JG, Baxter G, Hamilton NA. Non-melanoma skin cancer
segmentation for histopathology dataset. *Data in Brief*. 2021;39:107587.
https://doi.org/10.1016/j.dib.2021.107587

Dataset: https://doi.org/10.14264/8be4bd0

The frozen bundle retains public dataset section identifiers and mask hashes
to recognise exact fitting-cohort inputs. These are dataset provenance, not
patient names or clinical records. No source pixels are included.

NumPy, SciPy and Pillow retain their respective licences. Standard logistic
regression and geometric definitions are not claimed as newly invented
statistical methods; this release implements the study's dermatopathology
workflow and fitted model.
