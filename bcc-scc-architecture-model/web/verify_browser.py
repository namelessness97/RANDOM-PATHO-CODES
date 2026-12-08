"""Optional offline UI check using Playwright and a locally installed Chromium.

Run from the repository root:
    python web/verify_browser.py

No remote browser service or external website is used. Artifacts are written to
web/verification/ and contain only synthetic demonstration measurements.
"""
from __future__ import annotations
import json
import shutil
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parent
artifacts = root / "verification"
artifacts.mkdir(exist_ok=True)
fixture = json.loads((root / "arithmetic_test_vectors.json").read_text())
expected = {v["vector"]: v for v in fixture["synthetic"]}
checks = []
errors = []
network_requests = []

with sync_playwright() as playwright:
    executable = shutil.which("chromium") or shutil.which("google-chrome")
    browser = playwright.chromium.launch(headless=True, **({"executable_path": executable} if executable else {}))
    context = browser.new_context(viewport={"width": 1365, "height": 1100}, accept_downloads=True, offline=True)
    page = context.new_page()
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("request", lambda request: network_requests.append(request.url) if request.url.startswith(("http://", "https://")) else None)
    page.goto((root / "index.html").as_uri())
    assert page.title() == "BCC–SCC architecture model · Research calculator"
    assert page.locator("#empty-result").is_visible()
    checks.append("Opens through file:// with browser offline and no remote resource requests.")

    page.get_by_role("button", name="Calculate research score").click()
    assert page.locator("#input-error").is_visible()
    assert page.locator("#envelope_area_mm2").get_attribute("aria-invalid") == "true"
    checks.append("Blank fields reject calculation and expose accessible validation feedback.")

    for key in ["compact", "irregular", "distributed"]:
        page.locator('[data-example="' + key + '"]').click()
        shown = page.locator("#scc-percent").inner_text()
        wanted = format(expected[key]["expected"]["p_SCC_conditional"] * 100, ".2f")
        assert shown == wanted, (key, shown, wanted)
        assert page.locator("#contribution-rows tr").count() == 5
        assert page.locator("#result-source").inner_text().startswith("Synthetic:")
    checks.append("All three synthetic buttons produce the Python-reference score and five visible additive terms.")

    page.locator("#envelope_area_mm2").fill("0")
    assert page.locator("#computed-result").is_hidden()
    assert page.locator("#download-button").is_disabled()
    page.get_by_role("button", name="Calculate research score").click()
    assert page.locator("#input-error").is_visible()
    checks.append("Editing inputs invalidates stale results; zero tumour area prevents calculation.")

    page.locator('[data-example="irregular"]').click()
    with page.expect_download() as download_info:
        page.get_by_role("button", name="Download result JSON").click()
    downloaded = download_info.value
    downloaded.save_as(artifacts / "synthetic_example_download.json")
    report = json.loads((artifacts / "synthetic_example_download.json").read_text())
    assert abs(report["p_SCC_conditional"] - expected["irregular"]["expected"]["p_SCC_conditional"]) < 1e-12
    assert report["source_mask_quality_assessed"] is False
    assert report["model_output_is_not_a_clinical_diagnosis"] is True
    assert len(report["feature_contributions"]) == 4
    checks.append("Local JSON download preserves numeric output, four contributions and research scope.")

    page.screenshot(path=str(artifacts / "calculator_desktop.png"), full_page=True)
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    assert page.get_by_role("button", name="Calculate research score").is_visible()
    page.screenshot(path=str(artifacts / "calculator_mobile.png"), full_page=True)
    checks.append("390px mobile layout has no horizontal overflow and retains its controls.")

    page.get_by_role("button", name="Clear", exact=True).click()
    assert page.locator("#envelope_area_mm2").input_value() == ""
    assert page.locator("#empty-result").is_visible()
    assert page.locator("#computed-result").is_hidden()
    checks.append("Clear resets inputs and removes the prior score.")
    assert not errors, errors
    assert not network_requests, network_requests
    browser.close()

summary = {
    "status": "passed",
    "offline": True,
    "url_scheme": "file",
    "checks": checks,
    "javascript_errors": errors,
    "external_network_requests": network_requests,
    "limitations": "Software checks and arithmetic parity do not establish clinical validation.",
}
(artifacts / "browser_verification.json").write_text(json.dumps(summary, indent=2) + "\n")
print(json.dumps(summary, indent=2))

