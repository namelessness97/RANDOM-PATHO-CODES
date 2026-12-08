"""Frozen measurement functions extracted from the completed study.

Function bodies preserve the archived extractor. Cohort loading and diagnostic
filename metadata have been removed from the public inference module.
"""
from __future__ import annotations
import hashlib
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

PALETTE = {'BKG': (0, 0, 0), 'EPI': (73, 0, 106), 'GLD': (108, 0, 115),
           'INF': (145, 1, 122), 'RET': (181, 9, 130), 'FOL': (216, 47, 148),
           'PAP': (236, 85, 157), 'HYP': (254, 246, 242), 'KER': (248, 123, 168),
           'BCC': (127, 255, 255), 'SCC': (127, 255, 142), 'IEC': (255, 127, 127)}
CODES = {name: i for i, name in enumerate(PALETTE)}
STRUCT8 = np.ones((3, 3), bool)


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def crofton4(binary):
    """Four-direction Crofton perimeter in pixels, matching archived morphometry."""
    b = np.pad(np.asarray(binary, dtype=bool), 1)
    axial = np.count_nonzero(b[1:, :] != b[:-1, :]) + np.count_nonzero(b[:, 1:] != b[:, :-1])
    diagonal = np.count_nonzero(b[1:, 1:] != b[:-1, :-1]) + np.count_nonzero(b[1:, :-1] != b[:-1, 1:])
    return float(np.pi / 8 * (axial + diagonal / np.sqrt(2)))


def decode(path):
    with Image.open(path) as image:
        rgb = np.asarray(image.convert('RGB'))
    packed = (rgb[:, :, 0].astype(np.uint32) << 16) | (rgb[:, :, 1].astype(np.uint32) << 8) | rgb[:, :, 2]
    lab = np.full(packed.shape, 255, np.uint8)
    for name, value in PALETTE.items():
        lab[packed == ((value[0] << 16) | (value[1] << 8) | value[2])] = CODES[name]
    return lab, packed != 0


def geometry(tumour, mpp, minimum_area):
    raw_labels, raw_n = ndi.label(tumour, STRUCT8)
    sizes = np.bincount(raw_labels.ravel())
    keep = sizes * mpp * mpp >= minimum_area
    keep[0] = False
    filtered = keep[raw_labels]
    retained_raw_n = int(keep.sum())
    del raw_labels
    envelope = ndi.binary_fill_holes(filtered)
    labels, n = ndi.label(envelope, STRUCT8)
    areas, perimeters = [], []
    frame_contacts = 0
    for i, sl in enumerate(ndi.find_objects(labels), 1):
        if sl is None:
            continue
        local = labels[sl] == i
        areas.append(float(local.sum()) * (mpp / 1000) ** 2)
        perimeters.append(crofton4(local) * mpp / 1000)
        frame_contacts += int(sl[0].start == 0 or sl[1].start == 0 or
                              sl[0].stop == tumour.shape[0] or sl[1].stop == tumour.shape[1])
    area, perimeter = np.asarray(areas), np.asarray(perimeters)
    total_area, total_perimeter = float(area.sum()), float(perimeter.sum())
    if n == 0:
        return {'raw_component_count': raw_n, 'retained_component_count': 0,
                'retained_raw_component_count': retained_raw_n,
                'envelope_area_mm2': 0., 'perimeter_mm': 0.,
                'qshape': np.nan, 'global_circularity': np.nan,
                'fhalf': np.nan, 'fragmentation': np.nan,
                'weighted_component_circularity': np.nan,
                'frame_contact_component_count': 0, 'decomposition_error': np.nan}
    q = total_perimeter / (2 * np.sqrt(np.pi) * np.sqrt(area).sum())
    fhalf = np.sqrt(area).sum() ** 2 / total_area
    cg = 4 * np.pi * total_area / total_perimeter ** 2
    return {'raw_component_count': int(raw_n), 'retained_component_count': int(n),
            'retained_raw_component_count': retained_raw_n,
            'envelope_area_mm2': total_area, 'perimeter_mm': total_perimeter,
            'qshape': float(q), 'global_circularity': float(cg),
            'fhalf': float(fhalf), 'fragmentation': float(1 - area.max() / total_area),
            'weighted_component_circularity': float(np.sum(area * (4 * np.pi * area / perimeter ** 2)) / total_area),
            'frame_contact_component_count': frame_contacts,
            'decomposition_error': float(abs(cg * q * q * fhalf - 1))}


def external_band(envelope, tissue, available, mpp, radius):
    """Euclidean band restricted to the same connected tissue component."""
    labels, n = ndi.label(tissue, STRUCT8)
    objects = ndi.find_objects(labels)
    band = np.zeros(tissue.shape, bool)
    seed_ids = np.unique(labels[envelope & tissue])
    for fid in seed_ids[seed_ids > 0]:
        sl = objects[int(fid) - 1]
        component = labels[sl] == fid
        local_seed = envelope[sl] & component
        distance = ndi.distance_transform_edt(~np.pad(local_seed, 1), sampling=mpp)[1:-1, 1:-1]
        # Component bounding rectangles may overlap even when the tissue pieces
        # do not. Accumulate; assignment would erase a prior component's band.
        band[sl] |= component & available[sl] & ~envelope[sl] & (distance > 0) & (distance <= radius + 1e-5)
    return band, int(n)


def grid_sums(binary, ys, xs):
    integral = np.pad(np.cumsum(np.cumsum(binary, axis=0, dtype=np.int64), axis=1, dtype=np.int64), ((1, 0), (1, 0)))
    return (integral[np.ix_(ys[1:], xs[1:])] + integral[np.ix_(ys[:-1], xs[:-1])]
            - integral[np.ix_(ys[1:], xs[:-1])] - integral[np.ix_(ys[:-1], xs[1:])]).astype(float)


def field_summary(tumour, recognised, band, inflammation, mpp, side=500.):
    h, w = tumour.shape
    nx, ny = int(np.floor(w * mpp / side)), int(np.floor(h * mpp / side))
    missing = {'n_eligible_fields': 0, 'eligible_field_inflammation_fraction': np.nan,
               'inflammation_heterogeneity': np.nan, 'inflammation_band_coverage': 0.,
               'tumour_coverage': 0.}
    if nx < 1 or ny < 1:
        return missing
    xs = np.rint(np.arange(nx + 1) * side / mpp).astype(int)
    ys = np.rint(np.arange(ny + 1) * side / mpp).astype(int)
    tumour_area = grid_sums(tumour, ys, xs) * mpp ** 2
    tissue_area = grid_sums(recognised, ys, xs) * mpp ** 2
    denominator = grid_sums(band, ys, xs) * mpp ** 2
    numerator = grid_sums(band & inflammation, ys, xs) * mpp ** 2
    eligible = ((tumour_area >= .01 * side ** 2) & (tissue_area >= .20 * side ** 2)
                & (denominator >= .01 * side ** 2))
    if not eligible.any():
        return missing
    den, num = denominator[eligible], numerator[eligible]
    fractions = num / den
    pooled = float(num.sum() / den.sum())
    heterogeneity = float(np.sqrt(np.sum(den * (fractions - pooled) ** 2) / den.sum()))
    return {'n_eligible_fields': int(eligible.sum()),
            'eligible_field_inflammation_fraction': pooled,
            'inflammation_heterogeneity': heterogeneity,
            'inflammation_band_coverage': float(den.sum() / (band.sum() * mpp ** 2)) if band.any() else np.nan,
            'tumour_coverage': float(tumour_area[eligible].sum() / (tumour.sum() * mpp ** 2)) if tumour.any() else np.nan}


def extract_maps(lab, tissue, mpp=3.35, minimum_area=1000., radius=100.):
    # Deliberately no diagnosis argument; class identities never select the tumour mask.
    tumour = np.isin(lab, [CODES['BCC'], CODES['SCC']])
    recognised = (lab != 255) & (lab != CODES['BKG'])  # Includes IEC and both tumour classes.
    available = np.isin(lab, [CODES[x] for x in ['INF', 'PAP', 'RET', 'HYP']])
    inflammation = lab == CODES['INF']
    envelope_for_band = ndi.binary_fill_holes(tumour)
    band, tissue_fragments = external_band(envelope_for_band, tissue, available, mpp, radius)
    den = int(band.sum())
    num = int(np.count_nonzero(band & inflammation))
    counts = np.bincount(lab.ravel(), minlength=256)
    result = geometry(tumour, mpp, minimum_area)
    result.update({'raw_union_tumour_area_mm2': float(tumour.sum()) * (mpp / 1000) ** 2,
                   'recognised_tissue_area_mm2': float(recognised.sum()) * (mpp / 1000) ** 2,
                   'available_tissue_area_mm2': float(available.sum()) * (mpp / 1000) ** 2,
                   'band_100_area_mm2': den * (mpp / 1000) ** 2,
                   'band_100_inflammation_area_mm2': num * (mpp / 1000) ** 2,
                   'inflammation_fraction': num / den if den else np.nan,
                   'tissue_fragment_count': tissue_fragments,
                   'unknown_pixels': int(counts[255]),
                   'bcc_coded_pixels': int(counts[CODES['BCC']]),
                   'scc_coded_pixels': int(counts[CODES['SCC']]),
                   'iec_coded_pixels': int(counts[CODES['IEC']]),
                   'mixed_bcc_scc_codes': bool(counts[CODES['BCC']] and counts[CODES['SCC']]),
                   'strict_palette_single_carcinoma': bool(not counts[255] and not (counts[CODES['BCC']] and counts[CODES['SCC']]))})
    result.update(field_summary(tumour, recognised, band, inflammation, mpp))
    return result

