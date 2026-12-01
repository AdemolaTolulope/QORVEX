"""Integrity tests for the machine-learning layer.

These tests do not check that the model is accurate. They check that the software
never *misrepresents* what the model can do:

* an untrained environment reports unavailability rather than a score;
* an explanation is never silently degenerate (all-zero SHAP values);
* a prediction outside the training length range is flagged as extrapolation;
* the evaluation audit records the definitional-separation finding.
"""

from __future__ import annotations

import numpy as np
import pytest

from app.machine_learning.explainability import shap_explainer
from app.services import ml_service


def _model_ready() -> bool:
    return ml_service.model_available()


needs_model = pytest.mark.skipif(
    not _model_ready(), reason="No trained model artifact in this environment."
)


class TestUnavailableState:
    def test_model_info_is_honest_when_untrained(self, monkeypatch, tmp_path):
        """An empty artifact directory must yield available=False with a reason."""
        monkeypatch.setattr(ml_service, "artifacts_dir", lambda: tmp_path)
        ml_service._cache.clear()
        try:
            info = ml_service.model_info()
            assert info["available"] is False
            assert info.get("message")
            with pytest.raises(Exception):
                ml_service.predict_sequences(["ATGGCT" * 40])
        finally:
            ml_service._cache.clear()


class TestExplanationIntegrity:
    def test_explain_single_rejects_degenerate_background(self):
        """Explaining a point against itself yields zeros; it must be refused."""
        background = np.random.default_rng(0).random((1, 5))
        result = shap_explainer.explain_single(
            model=None, feature_vector=background[0], feature_names=[f"f{i}" for i in range(5)],
            background=background,
        )
        assert result["available"] is False
        assert "background" in result["reason"].lower()

    def test_explain_single_rejects_missing_background(self):
        result = shap_explainer.explain_single(
            model=None, feature_vector=np.zeros(5), feature_names=[f"f{i}" for i in range(5)],
            background=None,
        )
        assert result["available"] is False


@needs_model
class TestDomainGuard:
    def test_short_sequence_is_flagged_out_of_domain(self):
        """A sequence shorter than anything in training must be flagged."""
        info = ml_service.model_info()
        domain = info.get("training_domain") or {}
        minimum = domain.get("length_min")
        assert minimum is not None, "training_domain must be recorded for this guard to work."

        short = "ATGGCTGCTGCTGCTGCTGCTGCTGCTGCTGCTGCTGCTGCTAA"
        assert len(short) < int(minimum)

        result = ml_service.predict_sequences([short])
        prediction = result["predictions"][0]
        assert prediction["out_of_domain"] is True
        assert prediction["domain_note"]
        assert "extrapolation" in prediction["domain_note"].lower()

    def test_in_domain_sequence_is_not_flagged(self):
        info = ml_service.model_info()
        domain = info.get("training_domain") or {}
        if not domain:
            pytest.skip("No training domain recorded.")
        length = int(domain["length_median"])
        sequence = ("ATGGCT" * ((length // 6) + 1))[: max(30, length - 1)]
        prediction = ml_service.predict_sequences([sequence])["predictions"][0]
        assert prediction["out_of_domain"] is False


@needs_model
class TestAttributionContract:
    def test_predictions_expose_real_shap_values(self):
        """Per-instance attribution must be non-degenerate when explain=True."""
        info = ml_service.model_info()
        domain = info.get("training_domain") or {}
        if not domain:
            pytest.skip("No training domain recorded.")
        length = int(domain["length_median"])
        sequence = ("ATGGCTGCTTCTCAGGATTCC" * ((length // 21) + 2))[: max(60, length - 6)]

        prediction = ml_service.predict_sequences([sequence], explain=True)["predictions"][0]
        top = prediction.get("top_features") or []
        assert top, "explain=True must return per-feature attributions."
        magnitudes = [abs(feature["shap"]) for feature in top]
        assert max(magnitudes) > 1e-6, (
            "SHAP values are all zero: the explainer is comparing the input against itself."
        )
        assert prediction.get("explanation_caveat")


class TestEvaluationAudit:
    def test_audit_records_definitional_separation(self):
        """The audit must exist and state the circularity verdict explicitly."""
        audit = ml_service.model_info().get("evaluation_audit")
        if not audit:
            pytest.skip("No evaluation audit artifact present.")

        probe = audit["probe"]
        assert probe["definition"] == "longest_orf_nt / record_length"
        # Two independent lines of evidence must agree.
        if probe["perfectly_separable"]:
            assert audit["trivial_baseline"]["accuracy"] >= 0.99
            assert audit["interpretation"]["verdict"] == "definitional_separation"
            assert audit["interpretation"]["consequences"]

    def test_audit_reports_a_fragment_stress_test(self):
        audit = ml_service.model_info().get("evaluation_audit")
        if not audit:
            pytest.skip("No evaluation audit artifact present.")
        stress = audit.get("fragment_stress_test") or {}
        if not stress.get("available"):
            pytest.skip("Fragment stress test unavailable.")
        assert 0.0 <= stress["roc_auc"] <= 1.0
        assert stress["caveat"], "A stress test must state its own limitations."
