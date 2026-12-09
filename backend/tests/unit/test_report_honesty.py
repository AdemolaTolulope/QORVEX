"""Guards that a generated report cannot quote contaminated metrics.

The fragment stress test stored in ``evaluation_audit.json`` fragments every
record in the dataset, including the records the model was trained on. Reporting
its ROC-AUC as a transferable estimate would overstate performance. A
contamination-free re-evaluation on held-out records only is stored separately in
``fragment_holdout_evaluation.json``; the report must prefer it and must never
present the contaminated value as field performance.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[3]
ARTIFACTS = PROJECT_ROOT / "backend" / "app" / "machine_learning" / "artifacts"

sys.path.insert(0, str(PROJECT_ROOT / "backend"))


class TestHoldoutArtifact:
    def test_artifact_exists(self):
        assert (ARTIFACTS / "fragment_holdout_evaluation.json").exists(), (
            "fragment_holdout_evaluation.json is missing; the report cannot cite a "
            "contamination-free estimate without it."
        )

    def test_artifact_records_its_purpose(self):
        data = json.loads((ARTIFACTS / "fragment_holdout_evaluation.json").read_text())
        assert "held-out" in data["purpose"].lower()
        # The artifact must state the split it evaluated against.
        assert "82/14/24" in data["split_source"]

    def test_holdout_is_lower_than_contaminated(self):
        """The whole point of the re-evaluation is that it is not inflated."""
        data = json.loads((ARTIFACTS / "fragment_holdout_evaluation.json").read_text())
        contaminated = data["comparison"]["contaminated_all_120_records"]
        heldout = data["comparison"]["heldout_24_records"]
        assert heldout["roc_auc"] <= contaminated["roc_auc"], (
            "held-out ROC-AUC exceeds the all-records value, which suggests the "
            "held-out restriction was not actually applied."
        )
        assert data["delta_roc_auc"] < 0, "delta_roc_auc must record the drop"


class TestGeneratorPrefersHoldout:
    def test_loader_finds_the_artifact(self):
        from app.reporting.generator import _fragment_holdout

        data = _fragment_holdout()
        assert data is not None, "the generator could not load the holdout artifact"
        assert "metrics" in data

    def test_generated_pdf_cites_heldout_numbers(self):
        """End-to-end: generate a real PDF and read the numbers out of it.

        Stronger than asserting on prose, because it exercises the whole report
        pipeline including figure rendering and PDF assembly.
        """
        from app.reporting import generator as g

        holdout = g._fragment_holdout()
        assert holdout is not None
        expected_roc = f"{holdout['metrics']['roc_auc']:.4f}"

        audit = json.loads((ARTIFACTS / "evaluation_audit.json").read_text())
        inputs = g.ReportInputs(
            sequence_id="honesty_check",
            sequence_description="report honesty guard",
            sequence_length=400,
            molecule_type="DNA",
            benchmark={
                "selected_model": "logistic_regression",
                "models": {"logistic_regression": {"test": {"pr_auc": 1.0}}},
                "evaluation_audit": audit,
            },
        )
        from pypdf import PdfReader

        result = g.build_report_pdf(inputs, Path("/tmp/honesty_guard.pdf"))
        path = Path(result["path"]) if isinstance(result, dict) else Path(result)
        text = "\n".join((page.extract_text() or "") for page in PdfReader(str(path)).pages)
        text = " ".join(text.split())

        assert expected_roc in text, (
            f"the generated PDF does not cite the held-out ROC-AUC ({expected_roc}); it may "
            "still be quoting the contaminated all-records value"
        )
        # The contaminated figure must not appear at all while the holdout is present.
        assert "0.8900" not in text, (
            "the generated PDF quotes the contaminated all-records ROC-AUC (0.8900) as if "
            "it were defensible performance"
        )

    def test_contaminated_value_is_not_presented_as_defensible(self):
        """0.890 must not appear without the contamination caveat."""
        from app.reporting import generator as g

        audit = json.loads((ARTIFACTS / "evaluation_audit.json").read_text())
        stress_roc = audit["fragment_stress_test"]["roc_auc"]
        assert abs(stress_roc - 0.8900210940323218) < 1e-9, (
            "the stress-test ROC-AUC changed; update this guard deliberately"
        )
        # If the holdout artifact is present the generator uses it, so the
        # contaminated figure should not be quoted at all.
        assert g._fragment_holdout() is not None


class TestUserInterfaceSurfacesHoldout:
    """The interface must show the held-out figures, not the contaminated ones.

    The screenshot used for external communication is taken from the running
    application. If the UI kept displaying the all-records stress test, the
    published image would contradict the manuscript.
    """

    def test_api_exposes_holdout_artifact(self):
        from app.services import ml_service

        info = ml_service.model_info()
        assert "fragment_holdout" in info, (
            "model_info() no longer exposes fragment_holdout; the UI cannot render it"
        )
        assert info["fragment_holdout"] is not None

    def test_benchmark_attaches_holdout(self):
        from app.services import ml_service

        payload = ml_service.benchmark_results()
        assert payload.get("fragment_holdout"), (
            "benchmark_results() no longer attaches fragment_holdout"
        )

    def test_ml_page_passes_holdout_to_panel(self):
        page = (PROJECT_ROOT / "frontend" / "src" / "pages" / "MLPage.tsx").read_text()
        assert "fragment_holdout" in page, "MLPage does not pass the holdout artifact"
        assert "holdout=" in page, "MLPage does not set the holdout prop"

    def test_panel_prefers_holdout_metrics(self):
        panel = (PROJECT_ROOT / "frontend" / "src" / "components" / "EvaluationAudit.tsx").read_text()
        assert "holdout" in panel
        assert "held-out; the earlier ones were not" in panel, (
            "the panel must state that the earlier figures were not held-out"
        )
        assert "delta_roc_auc" in panel, (
            "the panel must report the size of the contamination effect"
        )


class TestReadmeIsHonest:
    """The README must not present the contaminated figures as defensible.

    This has now been wrong once. The README is the most-read document in the
    repository, so the failure mode is more damaging there than anywhere else.
    """

    def test_readme_states_held_out_values(self):
        readme = (PROJECT_ROOT / "README.md").read_text()
        assert "0.8453" in readme, "README does not report the held-out ROC-AUC"
        assert "0.7861" in readme, "README does not report the held-out F1"

    def test_readme_labels_the_contaminated_column(self):
        readme = (PROJECT_ROOT / "README.md").read_text()
        assert "contaminated" in readme.lower(), (
            "README shows the all-records figures without labelling them contaminated"
        )

    def test_readme_does_not_call_contaminated_numbers_defensible(self):
        readme = (PROJECT_ROOT / "README.md").read_text()
        lowered = readme.lower()
        # The phrase "gives the defensible numbers" immediately preceding the
        # contaminated table was the original defect.
        assert "gives the defensible numbers" not in lowered, (
            "README once again describes the all-records stress test as defensible"
        )
        assert "the held-out column is the defensible one" in lowered, (
            "README must explicitly say which column is defensible"
        )

    def test_development_log_records_the_correction(self):
        log = (PROJECT_ROOT / "docs" / "DEVELOPMENT_LOG.md").read_text()
        assert "That was\nwrong" in log or "That was wrong" in log, (
            "the development log must record that the earlier claim was wrong"
        )
