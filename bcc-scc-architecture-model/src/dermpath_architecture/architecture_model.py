"""Portable scorer for the fitted, MANUAL-ANNOTATION architecture research model.

This is not an H&E image reader, image classifier, image-fusion model or clinical
decision system. Scoring uses only the four frozen M1 measurements. All pathology
quantities and quality fields outside that allowlist are explanatory outputs.
"""
from __future__ import annotations
import json
import math
from pathlib import Path

FEATURES = ['log_area', 'log_global_circularity', 'log_qshape', 'fragmentation']
RAW_FEATURES = ['envelope_area_mm2', 'global_circularity', 'qshape', 'fragmentation']
MODEL_STATUS = 'fitted_manual_annotation_architecture_research_model'


def _number(value):
    if value is None:
        return None
    if isinstance(value, bool):
        raise ValueError('Boolean values are not valid quantitative measurements.')
    result = float(value)
    return result if math.isfinite(result) else None


def transformed_features(measurements):
    """Fixed pointwise transformations; no fitting or diagnostic metadata access."""
    result = []
    for name in RAW_FEATURES:
        value = _number(measurements.get(name))
        if value is not None:
            if name != 'fragmentation':
                if value <= 0:
                    raise ValueError(name + ' must be positive when provided.')
                value = math.log(value)
            elif not 0 <= value <= 1:
                raise ValueError('fragmentation must be between zero and one.')
        result.append(value)
    return result


def validate_bundle(model):
    if model.get('schema_version') != '1.0' or model.get('status') != MODEL_STATUS:
        raise ValueError('Expected the fitted manual-annotation architecture bundle.')
    if model.get('feature_names') != FEATURES:
        raise ValueError('Unexpected feature allowlist or feature ordering.')
    if model.get('training_input_domain') != 'manual_annotation':
        raise ValueError('This scorer is restricted to its manual-annotation model.')
    if model.get('image_model_trained') is not False or model.get('clinical_validation_established') is not False:
        raise ValueError('Bundle has an unsupported validation or image-model status.')
    for key in ['coefficients', 'feature_means', 'feature_scales', 'imputation_medians']:
        values = model.get(key)
        if not isinstance(values, list) or len(values) != len(FEATURES):
            raise ValueError('Invalid parameter vector: ' + key)
        if any(_number(v) is None for v in values):
            raise ValueError('Non-finite parameter: ' + key)
    if any(v <= 0 for v in model['feature_scales']):
        raise ValueError('All feature scales must be positive.')
    if _number(model.get('intercept')) is None:
        raise ValueError('Invalid model intercept.')
    if _number(model.get('training_mpp_um')) is None or model['training_mpp_um'] <= 0:
        raise ValueError('Missing training physical scale.')
    return model


def load_bundle(path):
    return validate_bundle(json.loads(Path(path).read_text()))


def _sigmoid(value):
    if value >= 0:
        z = math.exp(-value)
        return 1 / (1 + z)
    z = math.exp(value)
    return z / (1 + z)


def score_measurements(model, measurements, *, mpp_um, input_domain):
    """Score a research mask measurement dictionary without inspecting its label/name.

    Undefined geometry or a resolution-domain mismatch withholds the model score.
    A missing optional geometric feature is median-imputed and marked for review.
    Quality flags are reported but never change the four predictive inputs.
    """
    validate_bundle(model)
    if input_domain != 'manual_annotation':
        raise ValueError('This fitted model accepts manual_annotation only. AI-predicted masks require separate validation and fitting.')
    mpp = _number(mpp_um)
    if mpp is None or mpp <= 0:
        raise ValueError('Provide a finite positive physical scale in micrometres per pixel.')
    reasons, blockers = [], []
    area = _number(measurements.get('envelope_area_mm2'))
    if area is None or area <= 0 or measurements.get('retained_component_count', 0) < 1:
        blockers.append('no_evaluable_retained_tumour_envelope')
    if not math.isclose(mpp, model['training_mpp_um'], rel_tol=0, abs_tol=1e-8):
        blockers.append('resolution_outside_fitted_model_domain')
    if measurements.get('unknown_pixels', 0) > 0:
        reasons.append('off_palette_pixels_excluded_from_tissue_denominators')
    if measurements.get('mixed_bcc_scc_codes', False):
        reasons.append('both_carcinoma_annotation_codes_present')
    if measurements.get('iec_coded_pixels', 0) > 0:
        reasons.append('IEC_annotation_present_outside_binary_diagnostic_task')
    if measurements.get('frame_contact_component_count', 0) > 0:
        reasons.append('tumour_envelope_contacts_image_frame')
    if _number(measurements.get('inflammation_fraction')) is None:
        reasons.append('inflammatory_band_fraction_undefined')
    if measurements.get('n_eligible_fields', 0) == 0:
        reasons.append('no_eligible_interface_fields')
    for name in ['tumour_coverage', 'inflammation_band_coverage']:
        coverage = _number(measurements.get(name))
        if coverage is None:
            reasons.append(name + '_undefined')
        elif coverage < 1 - 1e-10:
            reasons.append(name + '_less_than_complete')
    source_hash = measurements.get('source_mask_sha256')
    training_match = model.get('training_mask_hash_to_section_id', {}).get(source_hash)
    if training_match:
        reasons.append('input_is_part_of_the_model_fitting_dataset')
    out = {
        'model_id': model['model_id'],
        'task': 'conditional BCC-versus-SCC section classification from manual annotations',
        'input_domain': input_domain,
        'model_output_is_not_a_clinical_diagnosis': True,
        'model_probabilities_are_not_validated_clinical_risk_estimates': True,
        'raw_image_AI_performance_established': False,
        'input_in_fitting_dataset': bool(training_match),
        'matching_training_section_id': training_match,
        'physical_scale_um_per_pixel': mpp,
        'score_status': 'withheld' if blockers else 'computed_research_score',
        'p_SCC_conditional': None,
        'p_BCC_conditional': None,
        'research_class_at_fixed_0_5': None,
        'research_threshold': 0.5,
        'intercept_log_odds': model['intercept'],
        'feature_contributions': [],
        'review_required': True,
        'review_reasons': blockers + reasons,
        'review_policy_note': 'Research output requires pathology review. Flags have no validated clinical action threshold.',
        'feature_contribution_note': 'Signed additive log-odds terms relative to training centring; correlated descriptors prevent causal interpretation.',
        'domain_note': 'Full external-band inflammation and eligible-field heterogeneity/coverage have different measurement domains.'
    }
    if blockers:
        return out
    values = transformed_features(measurements)
    eta = model['intercept']
    for i, name in enumerate(FEATURES):
        raw = values[i]
        imputed = raw is None
        value = model['imputation_medians'][i] if imputed else raw
        standardised = (value - model['feature_means'][i]) / model['feature_scales'][i]
        contribution = standardised * model['coefficients'][i]
        eta += contribution
        out['feature_contributions'].append({'feature': name, 'transformed_value': raw,
            'value_after_imputation': value, 'training_mean': model['feature_means'][i],
            'training_scale': model['feature_scales'][i], 'standardised_value': standardised,
            'coefficient': model['coefficients'][i], 'contribution_to_SCC_log_odds': contribution,
            'imputed': imputed})
        if imputed:
            out['review_reasons'].append('imputed_feature:' + name)
    prob = _sigmoid(eta)
    out.update({'linear_predictor_log_odds': eta, 'p_SCC_conditional': prob,
                'p_BCC_conditional': 1-prob,
                'research_class_at_fixed_0_5': 'SCC' if prob >= .5 else 'BCC'})
    return out
