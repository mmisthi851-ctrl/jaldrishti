"""Click through the running app in Chrome and capture the screenshots used in the
submission document.

Run with the app already up on http://127.0.0.1:8000:

    python tools/capture_screenshots.py

Every capture is a real page state reached by the same clicks a user would make.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "screenshots"
BASE = "http://127.0.0.1:8000"
VIEWPORT = {"width": 1440, "height": 900}


def main() -> int:
    OUT.mkdir(exist_ok=True)
    errors: list[str] = []
    failed: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True,
                                    args=["--no-sandbox", "--disable-dev-shm-usage"])
        page = browser.new_page(viewport=VIEWPORT, device_scale_factor=2)
        # A sticky header repeats mid-image in a full-page capture, so pin it for shots.
        page.add_init_script("""
            addEventListener('DOMContentLoaded', () => {
                const s = document.createElement('style');
                s.textContent = '.nav{position:static !important;}';
                document.head.appendChild(s);
            });
        """)
        page.on("console", lambda m: errors.append(f"console:{m.type}:{m.text}")
                if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(f"pageerror:{e}"))
        page.on("requestfailed", lambda r: failed.append(f"{r.url} {r.failure}"))

        # 1. home
        page.goto(BASE + "/", wait_until="networkidle")
        page.wait_for_timeout(600)
        page.screenshot(path=str(OUT / "01-home.png"))

        # 2. single sample: click the arsenic preset, then analyse
        page.click("text=Handpump, arsenic-affected block")
        page.wait_for_selector("#resultBody .verdict-word", timeout=15000)
        page.wait_for_timeout(700)
        page.screenshot(path=str(OUT / "02-single-result.png"), full_page=True)
        page.locator("#resultCard").screenshot(path=str(OUT / "02b-result-panel.png"))
        verdict = page.inner_text("#resultBody .verdict-word")
        print("single sample verdict:", verdict)

        # 3. batch upload
        page.goto(BASE + "/batch", wait_until="networkidle")
        page.set_input_files("#fileInput", str(ROOT / "app" / "static" / "data" / "example_batch.csv"))
        page.wait_for_timeout(300)
        page.click("#runBtn")
        page.wait_for_selector("#resultTable tbody tr", timeout=20000)
        page.wait_for_timeout(800)
        page.screenshot(path=str(OUT / "03-batch.png"), full_page=True)
        page.locator("#results").screenshot(path=str(OUT / "03b-batch-results.png"))
        rows = page.locator("#resultTable tbody tr").count()
        print("batch rows rendered:", rows)

        # 4. reports: submit a new report, then show list and map
        page.goto(BASE + "/reports", wait_until="networkidle")
        page.fill("#location", "Motihari, Bihar")
        page.select_option("#state", "Bihar")
        page.fill("#reporter", "ASHA worker")
        page.check("text=Diarrhoea")
        page.check("text=Skin lesions")
        page.fill("#notes", "Handpump beside the school; children report stomach problems after drinking.")
        page.click("#submitBtn")
        page.wait_for_selector("#reportResultBody .badge", timeout=15000)
        page.wait_for_timeout(900)
        page.screenshot(path=str(OUT / "04-reports-list.png"))
        page.locator("#listView").screenshot(path=str(OUT / "04b-reports-list-panel.png"))

        page.click("#btnMap")
        page.wait_for_timeout(4800)  # let the confirmation toast clear
        page.screenshot(path=str(OUT / "05-reports-map.png"))
        page.locator("#mapView").screenshot(path=str(OUT / "05b-reports-map-panel.png"))
        dots = page.locator("#dots .dot").count()
        print("map dots:", dots)

        # 5. dashboard
        page.goto(BASE + "/dashboard", wait_until="networkidle")
        page.wait_for_timeout(1200)
        page.screenshot(path=str(OUT / "06-dashboard.png"), full_page=True)

        # 6. model page
        page.goto(BASE + "/model", wait_until="networkidle")
        page.wait_for_timeout(1200)
        page.screenshot(path=str(OUT / "07-model.png"), full_page=True)
        page.locator("#rocChart").locator("xpath=ancestor::div[contains(@class,'card')][1]").screenshot(
            path=str(OUT / "07b-model-eval.png"))
        page.locator("#thresholdTable").locator("xpath=ancestor::div[contains(@class,'card')][1]").screenshot(
            path=str(OUT / "07c-thresholds.png"))

        # quick responsive check at phone width
        page.set_viewport_size({"width": 390, "height": 844})
        page.goto(BASE + "/", wait_until="networkidle")
        page.wait_for_timeout(500)
        page.screenshot(path=str(OUT / "08-mobile.png"))
        page.set_viewport_size(VIEWPORT)

        browser.close()

    print("console errors:", len(errors))
    for e in errors[:10]:
        print(" ", e)
    print("failed requests:", len(failed))
    for f in failed[:10]:
        print(" ", f)
    if errors or failed:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
