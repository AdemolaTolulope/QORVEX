"""Capture real screenshots of the running QORVEX app for the repository docs.

Drives the live server through Playwright the way a user would: load the example
sequence, then actually run each analysis so the screenshots show results rather
than empty call-to-action panels. No mockups, no staged data.
"""

from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

BASE = "http://localhost:8000"
OUT = Path(__file__).resolve().parent.parent / "docs" / "screenshots"
VIEWPORT = {"width": 1600, "height": 1000}
SETTLE = 2500  # ms; Plotly, Molstar and the PDF renderer need time to paint

CLICK_LABELS = {
    "orf": ("Detect open reading frames", "Detect ORFs"),
    "protein": ("Characterise protein", "Characterise"),
    "ml": ("Predict coding potential", "Predict"),
    "reporting": ("Generate report", "Generate PDF", "Generate"),
}

RESULTS: list[str] = []


def shot(page: Page, name: str, full: bool = False) -> None:
    out = OUT / f"{name}.png"
    page.screenshot(path=str(out), full_page=full)
    print(f"  {name + '.png':<34} {out.stat().st_size / 1024:>8.1f} KB")
    RESULTS.append(name)


def click_any(page: Page, labels: tuple[str, ...], timeout: int = 4000) -> str | None:
    """Click the first matching button, ignoring ones that are absent or disabled."""
    for label in labels:
        locator = page.get_by_role("button", name=label, exact=False).first
        try:
            if locator.count() and locator.is_visible() and locator.is_enabled():
                locator.click(timeout=timeout)
                return label
        except Exception:
            continue
    return None


def wait_idle(page: Page, extra: int = 0) -> None:
    try:
        page.wait_for_load_state("networkidle", timeout=30_000)
    except Exception:
        pass
    page.wait_for_timeout(SETTLE + extra)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])
        page = browser.new_page(viewport=VIEWPORT, device_scale_factor=1, color_scheme="dark")

        failed: list[tuple[str, str, int]] = []
        console: list[str] = []
        page.on("response", lambda r: failed.append((r.request.method, r.url, r.status)) if r.status >= 400 else None)
        page.on("console", lambda m: console.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: console.append(f"pageerror: {e}"))

        print("capturing:")

        # 1. Landing
        page.goto(BASE, wait_until="networkidle", timeout=60_000)
        wait_idle(page, 800)
        shot(page, "01-landing")
        shot(page, "01-landing-full", full=True)

        # 2. Overview, seeded with the example sequence
        page.goto(f"{BASE}/workspace/overview", wait_until="networkidle", timeout=60_000)
        wait_idle(page)
        print(f"  example: {click_any(page, ('Load example',))}")
        wait_idle(page, 1000)
        shot(page, "02-overview")
        shot(page, "02-overview-full", full=True)

        # 3. Sequence intelligence - run the composition analysis
        page.goto(f"{BASE}/workspace/sequence", wait_until="networkidle", timeout=60_000)
        wait_idle(page)
        clicked = click_any(page, ("Run sequence analysis", "Run analysis"))
        print(f"  sequence: {clicked}")
        wait_idle(page, 1200)
        shot(page, "03-sequence-intelligence")

        # 4. Transcription / translation - run six-frame translation
        page.goto(f"{BASE}/workspace/transcription", wait_until="networkidle", timeout=60_000)
        wait_idle(page)
        clicked = click_any(page, ("Translate six frames", "Transcribe sequence"))
        print(f"  translation: {clicked}")
        wait_idle(page, 1500)
        shot(page, "04-transcription-translation")
        shot(page, "04-transcription-translation-full", full=True)

        # 5. ORF explorer - actually detect ORFs
        page.goto(f"{BASE}/workspace/orf", wait_until="networkidle", timeout=60_000)
        wait_idle(page)
        clicked = click_any(page, CLICK_LABELS["orf"])
        print(f"  orf: {clicked}")
        wait_idle(page, 2000)
        shot(page, "05-orf-explorer")
        shot(page, "05-orf-explorer-full", full=True)

        # 6. Protein intelligence - characterise the longest ORF
        page.goto(f"{BASE}/workspace/protein", wait_until="networkidle", timeout=60_000)
        wait_idle(page)
        clicked = click_any(page, CLICK_LABELS["protein"])
        print(f"  protein: {clicked}")
        wait_idle(page, 2000)
        shot(page, "06-protein-intelligence")
        shot(page, "06-protein-intelligence-full", full=True)

        # 7. Machine learning - prediction plus the evaluation audit
        page.goto(f"{BASE}/workspace/ml", wait_until="networkidle", timeout=60_000)
        wait_idle(page)
        clicked = click_any(page, CLICK_LABELS["ml"])
        print(f"  ml: {clicked}")
        wait_idle(page, 2500)
        shot(page, "07-machine-learning")
        shot(page, "07-machine-learning-full", full=True)

        # 8. Model benchmarking
        page.goto(f"{BASE}/workspace/benchmark", wait_until="networkidle", timeout=60_000)
        wait_idle(page, 1200)
        shot(page, "08-model-benchmarking")
        shot(page, "08-model-benchmarking-full", full=True)

        # 9. Reporting - generate a real PDF
        page.goto(f"{BASE}/workspace/reports", wait_until="networkidle", timeout=60_000)
        wait_idle(page)
        clicked = click_any(page, CLICK_LABELS["reporting"])
        print(f"  reporting: {clicked}")
        wait_idle(page, 3000)
        shot(page, "09-research-reporting")

        # 10. Documentation
        page.goto(f"{BASE}/workspace/docs", wait_until="networkidle", timeout=60_000)
        wait_idle(page, 800)
        shot(page, "10-documentation")

        browser.close()

    print(f"\n{len(RESULTS)} screenshots")
    print(f"failed requests: {len(failed)}")
    for m, u, s in failed[:8]:
        print(f"  {m} {u} -> {s}")
    print(f"console errors: {len(console)}")
    for c in console[:6]:
        print("  ", c[:150])
    return 0 if not failed and not console else 1


if __name__ == "__main__":
    sys.exit(main())
