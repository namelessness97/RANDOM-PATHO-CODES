"use strict";
const assert = require("node:assert/strict");
const test = require("node:test");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const crypto = require("node:crypto");
const {spawnSync} = require("node:child_process");

const html = fs.readFileSync(path.join(__dirname, "index.html"), "utf8");
const scriptMatch = html.match(/<script id="model-engine">([\s\S]*?)<\/script>/);
assert.ok(scriptMatch, "The self-contained HTML must contain its scoring engine.");
const context = {module: {exports: {}}};
vm.createContext(context);
vm.runInContext(scriptMatch[1], context);
const engine = context.module.exports;
const fixture = JSON.parse(fs.readFileSync(path.join(__dirname, "arithmetic_test_vectors.json"), "utf8"));
const privateFixture = process.env.ARCHITECTURE_PARITY_VECTORS ? JSON.parse(fs.readFileSync(process.env.ARCHITECTURE_PARITY_VECTORS, "utf8")) : null;
const originalVectors = privateFixture ? privateFixture.original : [];
const modelPath = path.resolve(__dirname, "../src/dermpath_architecture/model/architecture_model_M1.json");
const frozen = JSON.parse(fs.readFileSync(modelPath, "utf8"));
const vectors = fixture.synthetic.concat(originalVectors);
const example = {...engine.EXAMPLES.compact.features};

function near(actual, expected, message, tolerance = 1e-12) {
  assert.ok(Number.isFinite(actual), message + " must be finite");
  assert.ok(Math.abs(actual - expected) <= tolerance * Math.max(1, Math.abs(expected)), message + ": " + actual + " vs " + expected);
}
function score(vector) {
  return engine.scoreFeatures({...vector.features, retained_component_count: vector.retained_component_count});
}

test("HTML is self-contained and has no external executable dependencies", () => {
  assert.ok(!/<script[^>]+src=/i.test(html));
  assert.ok(!/<link[^>]+(?:stylesheet|preload)/i.test(html));
  assert.ok(!/\bfetch\s*\(|XMLHttpRequest|sendBeacon|localStorage|sessionStorage/.test(scriptMatch[1]));
  assert.ok(html.includes('id="calculator-ui"'));
});

test("Embedded constants and source hash exactly match the released frozen model", () => {
  ["model_id", "training_input_domain", "training_mpp_um", "intercept"].forEach(key => assert.equal(engine.MODEL[key], frozen[key], key));
  ["feature_names", "raw_feature_names", "feature_means", "feature_scales", "coefficients"].forEach(key => assert.equal(JSON.stringify(engine.MODEL[key]), JSON.stringify(frozen[key]), key));
  const sha256 = crypto.createHash("sha256").update(fs.readFileSync(modelPath)).digest("hex");
  assert.equal(engine.MODEL.source_model_sha256, sha256);
  assert.equal(fixture.source_model_sha256, sha256);
});

test("Synthetic examples match independently generated Python reference outputs", () => {
  assert.equal(fixture.synthetic.length, 3);
  fixture.synthetic.forEach(vector => {
    const actual = score(vector);
    const direct = engine.scoreFeatures(engine.EXAMPLES[vector.vector].features);
    near(actual.p_SCC_conditional, vector.expected.p_SCC_conditional, vector.vector + " probability");
    near(direct.p_SCC_conditional, actual.p_SCC_conditional, vector.vector + " example button vector");
    near(actual.linear_predictor_log_odds, vector.expected.linear_predictor_log_odds, vector.vector + " logit");
    actual.feature_contributions.forEach((term, i) => {
      near(term.contribution_to_SCC_log_odds, vector.expected.contributions[i], vector.vector + " contribution " + i);
      near(term.transformed_value, vector.expected.transformed[i], vector.vector + " transform " + i);
      near(term.standardised_value, vector.expected.standardised[i], vector.vector + " standardised " + i);
    });
  });
});

test("All 200 original feature rows match the canonical Python arithmetic when supplied locally", t => {
  if (!privateFixture) { t.skip("Source-derived vectors are not redistributed; set ARCHITECTURE_PARITY_VECTORS for local parity verification."); return; }
  assert.equal(originalVectors.length, 200);
  let maxProbabilityDifference = 0;
  let maxContributionDifference = 0;
  originalVectors.forEach(vector => {
    const actual = score(vector);
    near(actual.p_SCC_conditional, vector.expected.p_SCC_conditional, vector.vector + " probability");
    near(actual.linear_predictor_log_odds, vector.expected.linear_predictor_log_odds, vector.vector + " logit");
    maxProbabilityDifference = Math.max(maxProbabilityDifference, Math.abs(actual.p_SCC_conditional - vector.expected.p_SCC_conditional));
    actual.feature_contributions.forEach((term, i) => {
      near(term.contribution_to_SCC_log_odds, vector.expected.contributions[i], vector.vector + " contribution " + i);
      near(term.transformed_value, vector.expected.transformed[i], vector.vector + " transform " + i);
      near(term.standardised_value, vector.expected.standardised[i], vector.vector + " standardised " + i);
      maxContributionDifference = Math.max(maxContributionDifference, Math.abs(term.contribution_to_SCC_log_odds - vector.expected.contributions[i]));
    });
  });
  const aggregate = {status: "passed", purpose: "Arithmetic parity only, not clinical validation.", original_vectors: 200, synthetic_vectors: 3, max_probability_absolute_difference: maxProbabilityDifference, max_contribution_absolute_difference: maxContributionDifference, source_model_sha256: privateFixture.source_model_sha256, source_feature_csv_sha256: privateFixture.source_feature_csv_sha256, original_vectors_redistributed: false};
  if (process.env.ARCHITECTURE_PARITY_REPORT) fs.writeFileSync(process.env.ARCHITECTURE_PARITY_REPORT, JSON.stringify(aggregate, null, 2) + "\n");
  console.log(JSON.stringify(aggregate));
});

test("Live Python scorer parity for every available vector (when Python is available)", t => {
  const python = process.env.MODEL_PYTHON || "python3";
  const pythonCode = [
    "import importlib.util, json, sys",
    "from pathlib import Path",
    "root = Path(sys.argv[1])",
    "spec = importlib.util.spec_from_file_location('reference_model', root / 'src/dermpath_architecture/architecture_model.py')",
    "m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)",
    "model = m.load_bundle(root / 'src/dermpath_architecture/model/architecture_model_M1.json')",
    "rows = json.load(sys.stdin)",
    "result = []",
    "for row in rows:",
    "    data = dict(row['features'], retained_component_count=row['retained_component_count'])",
    "    out = m.score_measurements(model, data, mpp_um=3.35, input_domain='manual_annotation')",
    "    result.append({'p': out['p_SCC_conditional'], 'eta': out['linear_predictor_log_odds'], 'terms': [x['contribution_to_SCC_log_odds'] for x in out['feature_contributions']]})",
    "print(json.dumps(result))"
  ].join("\n");
  const proc = spawnSync(python, ["-c", pythonCode, path.resolve(__dirname, "..")], {input: JSON.stringify(vectors), encoding: "utf8", maxBuffer: 4 * 1024 * 1024});
  if (proc.error && proc.error.code === "ENOENT") { t.skip("Python not available; checked-in canonical Python fixture parity still runs."); return; }
  assert.equal(proc.status, 0, proc.stderr || String(proc.error));
  const expected = JSON.parse(proc.stdout);
  assert.equal(expected.length, vectors.length);
  expected.forEach((reference, index) => {
    const actual = score(vectors[index]);
    near(actual.p_SCC_conditional, reference.p, "live probability " + index);
    near(actual.linear_predictor_log_odds, reference.eta, "live logit " + index);
    actual.feature_contributions.forEach((term, i) => near(term.contribution_to_SCC_log_odds, reference.terms[i], "live contribution " + index + "/" + i));
  });
});

test("Stable sigmoid handles extreme finite logits", () => {
  assert.equal(engine.sigmoid(0), 0.5);
  assert.equal(engine.sigmoid(1000), 1);
  assert.equal(engine.sigmoid(-1000), 0);
  near(engine.sigmoid(20), 1 - engine.sigmoid(-20), "sigmoid symmetry");
  assert.throws(() => engine.sigmoid(Infinity), /finite/);
});

test("Invalid numbers, missing features and no-tumour inputs are rejected", () => {
  [null, undefined, "", " ", NaN, Infinity, -Infinity, true, false, {}, []].forEach(value => {
    assert.throws(() => engine.scoreFeatures({...example, envelope_area_mm2: value}), /number/);
  });
  [0, -0.2].forEach(value => {
    ["envelope_area_mm2", "global_circularity", "qshape"].forEach(name => assert.throws(() => engine.scoreFeatures({...example, [name]: value}), /greater than zero/));
  });
  [-0.01, 1.01].forEach(value => assert.throws(() => engine.scoreFeatures({...example, fragmentation: value}), /between zero and one/));
  [0, -1, 1.5].forEach(value => assert.throws(() => engine.scoreFeatures({...example, retained_component_count: value}), /envelope/));
  assert.throws(() => engine.scoreFeatures(null), /four raw/);
  assert.throws(() => engine.scoreFeatures({}), /number/);
});

test("Manual-annotation and resolution restrictions cannot be bypassed through options", () => {
  ["ai_prediction", "whole_slide_image", "", null].forEach(domain => assert.throws(() => engine.scoreFeatures(example, {input_domain: domain}), /manual_annotation/));
  [1, 0, -3.35, 3.3501].forEach(mpp => assert.throws(() => engine.scoreFeatures(example, {mpp_um: mpp}), /3.35/));
  assert.throws(() => engine.scoreFeatures(example, {mpp_um: NaN}), /finite/);
  near(engine.scoreFeatures(example, {mpp_um: 3.35, input_domain: "manual_annotation"}).p_SCC_conditional, engine.scoreFeatures(example).p_SCC_conditional, "matching domain");
});

test("Terms sum to the logit and result accurately discloses its scope", () => {
  const out = engine.scoreFeatures(example);
  const sum = out.feature_contributions.reduce((total, term) => total + term.contribution_to_SCC_log_odds, out.intercept_log_odds);
  near(out.linear_predictor_log_odds, sum, "sum of terms");
  near(out.p_BCC_conditional + out.p_SCC_conditional, 1, "complement");
  assert.equal(out.model_output_is_not_a_clinical_diagnosis, true);
  assert.equal(out.model_probabilities_are_not_validated_clinical_risk_estimates, true);
  assert.equal(out.source_mask_quality_assessed, false);
  assert.equal(out.all_data_refit_not_out_of_fold_prediction, true);
  assert.equal(out.feature_contributions.length, 4);
  assert.ok(out.feature_contributions.every(term => term.imputed === false));
});

