"""Guards for the built frontend.

A stylesheet that silently loses its Tailwind layer produces a white, unstyled
page while every other test still passes — the build "succeeds", the server
serves 200, and the failure is only visible in a browser. These tests assert on
the emitted artifact so that regression cannot happen unnoticed.

The checks are skipped when ``frontend/dist`` has not been built (for example in
a backend-only CI job), and reported as failures when it *has* been built but is
broken.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DIST = PROJECT_ROOT / "frontend" / "dist"
POSTCSS_CONFIG = PROJECT_ROOT / "frontend" / "postcss.config.js"
TAILWIND_CONFIG = PROJECT_ROOT / "frontend" / "tailwind.config.js"

dist_built = pytest.mark.skipif(not DIST.exists(), reason="frontend/dist has not been built")


def _stylesheet() -> Path:
    sheets = sorted((DIST / "assets").glob("*.css"), key=lambda path: path.stat().st_size)
    assert sheets, "No CSS was emitted into frontend/dist/assets."
    return sheets[-1]


class TestPostcssConfiguration:
    """Tailwind is only applied when Vite finds a PostCSS config."""

    def test_postcss_config_exists(self):
        assert POSTCSS_CONFIG.exists(), (
            "frontend/postcss.config.js is missing. Without it Vite never invokes Tailwind, "
            "@apply directives are emitted verbatim, and the browser discards them — the app "
            "renders as an unstyled white page."
        )

    def test_postcss_config_registers_tailwind(self):
        text = POSTCSS_CONFIG.read_text(encoding="utf-8")
        assert "tailwindcss" in text, "The PostCSS config does not register the Tailwind plugin."

    def test_tailwind_config_exists(self):
        assert TAILWIND_CONFIG.exists(), "frontend/tailwind.config.js is missing."
        text = TAILWIND_CONFIG.read_text(encoding="utf-8")
        # The dark design tokens are defined here; losing them breaks the theme.
        assert "#07111F" in text or "#07111f" in text, "The dark background token is not defined."


@dist_built
class TestBuiltStylesheet:
    def test_no_unprocessed_directives(self):
        css = _stylesheet().read_text(encoding="utf-8")
        for directive in ("@apply", "@tailwind", "@layer"):
            assert directive not in css, (
                f"'{directive}' survived into the built CSS. Tailwind/PostCSS did not run, so the "
                "browser will discard every affected rule and the UI renders unstyled."
            )

    def test_body_has_dark_background(self):
        css = _stylesheet().read_text(encoding="utf-8")
        # bg-bg-primary = #07111F = rgb(7 17 31)
        assert "rgb(7 17 31" in css, (
            "The dark page background (#07111F) is absent from the built CSS. The body rule was "
            "dropped, which is the white-background symptom."
        )

    def test_design_tokens_present(self):
        css = _stylesheet().read_text(encoding="utf-8")
        expected = {
            "background primary": "rgb(7 17 31",
            "background secondary": "rgb(11 23 40",
            "surface": "rgb(16 31 51",
            "cyan accent": "rgb(56 189 248",
            "teal accent": "rgb(45 212 191",
            "violet accent": "rgb(167 139 250",
            "primary ink": "rgb(241 245 249",
        }
        missing = [name for name, token in expected.items() if token not in css]
        assert not missing, f"Design tokens missing from the built CSS: {missing}"

    def test_component_classes_exist(self):
        css = _stylesheet().read_text(encoding="utf-8")
        for cls in (
            "qorvex-panel",
            "qorvex-btn-primary",
            "qorvex-table",
            "qorvex-input",
            "qorvex-skeleton",
            "qorvex-stat-value",
        ):
            assert re.search(rf"\.{cls}\b", css), f"Component class '.{cls}' is missing."


@dist_built
class TestBuiltHtml:
    def test_links_a_stylesheet(self):
        html = (DIST / "index.html").read_text(encoding="utf-8")
        assert re.search(r'href="/assets/[^"]+\.css"', html), (
            "index.html does not link a built stylesheet."
        )

    def test_html_declares_dark_scheme(self):
        html = (DIST / "index.html").read_text(encoding="utf-8")
        assert 'class="dark"' in html, "The document element does not carry the dark class."

    def test_stylesheet_asset_exists(self):
        html = (DIST / "index.html").read_text(encoding="utf-8")
        match = re.search(r'href="/assets/([^"]+\.css)"', html)
        assert match, "No stylesheet reference found."
        assert (DIST / "assets" / match.group(1)).exists(), (
            f"index.html references {match.group(1)}, but that file was not emitted."
        )


class TestQueryGuards:
    """Sources that fetch on render must not fire on an empty workspace.

    The Overview page observes a React Query keyed on the active sequence. During
    the transition from "no sequence" to "sequence loaded" the query can be
    observed with an empty payload, producing a 422 in the network log even
    though the final UI is correct. The fetcher therefore re-checks for a
    sequence rather than trusting the ``enabled`` flag alone.
    """

    def test_overview_guards_empty_sequence(self):
        source = (PROJECT_ROOT / "frontend" / "src" / "pages" / "Overview.tsx").read_text()
        assert "if (!hasSequence) throw" in source, (
            "Overview.tsx must guard its composition fetcher against an empty "
            "sequence; otherwise load-example emits a spurious 422."
        )

    def test_overview_disables_retry_on_guarded_query(self):
        source = (PROJECT_ROOT / "frontend" / "src" / "pages" / "Overview.tsx").read_text()
        assert "retry: false" in source, (
            "The guarded composition query must not retry; a retry would repeat "
            "the same invalid request."
        )

    def test_no_page_fetches_with_bare_sequence(self):
        """Render-time fetches that depend on the active sequence need a guard.

        Parameterless catalog and status endpoints (genetic codes, reference
        library, model status) are safe to fetch immediately; only queries whose
        payload is derived from the workspace sequence can be observed empty
        during a transition.
        """
        import re as _re

        # Parameterless endpoints: no workspace state in the request payload.
        stateless = (
            "api.analysis.geneticCodes",
            "api.reports.references",
            "api.ml.status",
            "api.ml.benchmark",
            "api.ml.shap",
            "api.system.",
            "api.database.",
            "api.projects.list",
        )

        offenders = []
        for page in sorted((PROJECT_ROOT / "frontend" / "src" / "pages").glob("*.tsx")):
            text = page.read_text()
            if "useQuery" not in text:
                continue
            for block in _re.finditer(r"useQuery\(\{(.*?)\n  \}\)", text, _re.S):
                body = block.group(1)
                calls = _re.findall(r"api\.[\w.]+", body)
                if not calls:
                    continue
                if any(call.startswith(stateless) for call in calls):
                    continue
                if "enabled:" not in body:
                    offenders.append(f"{page.name}: {calls}")
        assert not offenders, (
            "useQuery fetch depending on workspace state without an `enabled` "
            f"guard: {offenders}"
        )
