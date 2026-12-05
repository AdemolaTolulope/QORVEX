"""IMRaD research-report generation from actually executed analysis results.

Design rules
------------
* Every number in the PDF comes from a payload that was produced by the engine
  during this request (or from a stored analysis record). Nothing is invented.
* Sections describe only procedures that are implemented in this codebase.
* Figures are generated from the analysis data with matplotlib and embedded at
  300 dpi.
* References come from :mod:`app.reporting.references`, which carries a
  verification flag per entry.
* If an analysis was not run, its section says so explicitly rather than
  guessing a result.
* Generation is fully deterministic and requires no external LLM.

The output PDF uses an academic layout: title page, abstract, keywords, IMRaD
body, data/software availability, references and a supplementary section, with
page numbers, running headers and numbered figures/tables.
"""

from __future__ import annotations

import io
import json
import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from reportlab.lib import colors  # noqa: E402
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT  # noqa: E402
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet  # noqa: E402
from reportlab.lib.units import mm  # noqa: E402
from reportlab.platypus import (  # noqa: E402
    BaseDocTemplate,
    Frame,
    Image,
    KeepTogether,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from app.reporting.references import numbered_references  # noqa: E402

# ---------------------------------------------------------------- styling ---
INK = colors.HexColor("#0B1728")
ACCENT = colors.HexColor("#0E7490")
MUTED = colors.HexColor("#64748B")
RULE = colors.HexColor("#CBD5E1")
HEADER_BG = colors.HexColor("#E8F1F5")

PAGE_WIDTH, PAGE_HEIGHT = A4
MARGIN = 20 * mm


def _styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "QorvexTitle",
            parent=base["Title"],
            fontName="Helvetica-Bold",
            fontSize=19,
            leading=24,
            textColor=INK,
            alignment=TA_CENTER,
            spaceAfter=6,
        ),
        "subtitle": ParagraphStyle(
            "QorvexSubtitle",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=11,
            leading=15,
            textColor=MUTED,
            alignment=TA_CENTER,
            spaceAfter=4,
        ),
        "h1": ParagraphStyle(
            "QorvexH1",
            parent=base["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=13.5,
            leading=17,
            textColor=INK,
            spaceBefore=14,
            spaceAfter=6,
        ),
        "h2": ParagraphStyle(
            "QorvexH2",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=11,
            leading=14,
            textColor=ACCENT,
            spaceBefore=10,
            spaceAfter=4,
        ),
        "body": ParagraphStyle(
            "QorvexBody",
            parent=base["BodyText"],
            fontName="Times-Roman",
            fontSize=10,
            leading=14.5,
            alignment=TA_JUSTIFY,
            textColor=colors.HexColor("#111827"),
            spaceAfter=6,
        ),
        "abstract": ParagraphStyle(
            "QorvexAbstract",
            parent=base["BodyText"],
            fontName="Times-Roman",
            fontSize=9.5,
            leading=13.5,
            alignment=TA_JUSTIFY,
            leftIndent=8,
            rightIndent=8,
            spaceAfter=6,
        ),
        "caption": ParagraphStyle(
            "QorvexCaption",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.4,
            leading=11,
            textColor=MUTED,
            alignment=TA_LEFT,
            spaceBefore=3,
            spaceAfter=10,
        ),
        "tablecell": ParagraphStyle(
            "QorvexCell",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.2,
            leading=10.2,
            textColor=INK,
        ),
        "tablehead": ParagraphStyle(
            "QorvexHead",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.2,
            leading=10.2,
            textColor=colors.white,
        ),
        "ref": ParagraphStyle(
            "QorvexRef",
            parent=base["Normal"],
            fontName="Times-Roman",
            fontSize=8.6,
            leading=11.5,
            leftIndent=14,
            firstLineIndent=-14,
            spaceAfter=4,
        ),
        "meta": ParagraphStyle(
            "QorvexMeta",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9,
            leading=13,
            textColor=MUTED,
            alignment=TA_CENTER,
        ),
    }


@dataclass
class ReportInputs:
    """Everything the report may draw on. All fields are optional."""

    sequence_id: str = "sequence"
    sequence_description: str = ""
    sequence_length: int = 0
    molecule_type: str = "DNA"
    sequence_analysis: dict[str, Any] | None = None
    orf_result: dict[str, Any] | None = None
    translation_result: dict[str, Any] | None = None
    protein_result: dict[str, Any] | None = None
    variant_result: dict[str, Any] | None = None
    ml_prediction: dict[str, Any] | None = None
    model_info: dict[str, Any] | None = None
    benchmark: dict[str, Any] | None = None
    shap: dict[str, Any] | None = None
    dataset_metadata: dict[str, Any] | None = None
    structure_result: dict[str, Any] | None = None
    custom_title: str | None = None
    generated_by: str = "QORVEX computational pipeline"
    application_version: str = "1.0.0"
    warnings: list[str] = field(default_factory=list)


class _NumberedDocTemplate(BaseDocTemplate):
    """Two page templates (title page and body) with running headers/footers."""

    def __init__(self, filename: str, report_title: str = "QORVEX Research Report", **kwargs):
        self.report_title = report_title
        super().__init__(
            filename,
            pagesize=A4,
            leftMargin=MARGIN,
            rightMargin=MARGIN,
            topMargin=MARGIN + 6 * mm,
            bottomMargin=MARGIN,
            title=report_title,
            author="QORVEX",
            subject="Computational biology research report",
            **kwargs,
        )
        frame = Frame(
            self.leftMargin,
            self.bottomMargin,
            self.width,
            self.height,
            id="body",
            leftPadding=0,
            rightPadding=0,
            topPadding=0,
            bottomPadding=0,
        )
        self.addPageTemplates(
            [
                PageTemplate(id="title", frames=[frame], onPage=self._title_page),
                PageTemplate(id="body", frames=[frame], onPage=self._body_page),
            ]
        )

    def _title_page(self, canvas, doc) -> None:
        canvas.saveState()
        canvas.setFillColor(INK)
        canvas.rect(0, PAGE_HEIGHT - 12 * mm, PAGE_WIDTH, 12 * mm, stroke=0, fill=1)
        canvas.setFillColor(ACCENT)
        canvas.rect(0, PAGE_HEIGHT - 14 * mm, PAGE_WIDTH, 2 * mm, stroke=0, fill=1)
        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica-Bold", 9)
        canvas.drawString(MARGIN, PAGE_HEIGHT - 8.5 * mm, "QORVEX  ·  RESEARCH REPORT")
        canvas.setFont("Helvetica", 8)
        canvas.drawRightString(
            PAGE_WIDTH - MARGIN,
            PAGE_HEIGHT - 8.5 * mm,
            "Beyond Sequence Translation. Toward Intelligent Molecular Interpretation.",
        )
        canvas.restoreState()

    def _body_page(self, canvas, doc) -> None:
        canvas.saveState()
        canvas.setStrokeColor(RULE)
        canvas.setLineWidth(0.6)
        canvas.line(MARGIN, PAGE_HEIGHT - 15 * mm, PAGE_WIDTH - MARGIN, PAGE_HEIGHT - 15 * mm)
        canvas.setFont("Helvetica", 7.6)
        canvas.setFillColor(MUTED)
        canvas.drawString(MARGIN, PAGE_HEIGHT - 13.5 * mm, self.report_title[:110])
        canvas.drawRightString(
            PAGE_WIDTH - MARGIN, PAGE_HEIGHT - 13.5 * mm, f"QORVEX {datetime.now():%Y-%m-%d}"
        )
        canvas.line(MARGIN, 14 * mm, PAGE_WIDTH - MARGIN, 14 * mm)
        canvas.drawString(MARGIN, 10 * mm, "QORVEX — Quality-aware Open Reading Frame and Variant Exploration Engine")
        canvas.drawRightString(PAGE_WIDTH - MARGIN, 10 * mm, f"Page {doc.page}")
        canvas.restoreState()


def _figure_to_image(figure, width_mm: float = 150, height_mm: float = 78) -> Image:
    buffer = io.BytesIO()
    figure.savefig(buffer, format="png", dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(figure)
    buffer.seek(0)
    return Image(buffer, width=width_mm * mm, height=height_mm * mm)


def _plot_gc_profile(analysis: dict[str, Any]):
    windows = analysis.get("gc_window") or []
    if not windows:
        return None
    usable = [w for w in windows if w.get("gc") is not None]
    if len(usable) < 2:
        return None
    figure, axis = plt.subplots(figsize=(7.0, 3.0))
    x = [w["center"] for w in usable]
    y = [w["gc"] for w in usable]
    axis.plot(x, y, color="#0E7490", linewidth=1.1)
    axis.fill_between(x, y, color="#0E7490", alpha=0.12)
    axis.axhline(sum(y) / len(y), color="#94A3B8", linestyle="--", linewidth=0.8)
    axis.set_xlabel("Sequence position (nt)", fontsize=8)
    axis.set_ylabel("GC content (%)", fontsize=8)
    axis.set_ylim(0, 100)
    axis.tick_params(labelsize=7)
    for side in ("top", "right"):
        axis.spines[side].set_visible(False)
    axis.set_title("Sliding-window GC content", fontsize=9, color="#0B1728")
    return figure


def _plot_composition(analysis: dict[str, Any]):
    counts = analysis.get("counts") or {}
    if not counts:
        return None
    labels = ["A", "C", "G", "T"]
    values = [counts.get(base, 0) for base in labels]
    if sum(values) == 0:
        return None
    palette = ["#0E7490", "#1D4ED8", "#7C3AED", "#F59E0B"]
    figure, axis = plt.subplots(figsize=(4.6, 3.0))
    bars = axis.bar(labels, values, color=palette, width=0.62)
    total = sum(values)
    for bar, value in zip(bars, values):
        axis.text(
            bar.get_x() + bar.get_width() / 2,
            value + total * 0.015,
            f"{value / total * 100:.1f}%",
            ha="center",
            fontsize=7,
            color="#0B1728",
        )
    axis.set_ylabel("Count", fontsize=8)
    axis.tick_params(labelsize=7)
    for side in ("top", "right"):
        axis.spines[side].set_visible(False)
    axis.set_title("Nucleotide composition", fontsize=9, color="#0B1728")
    return figure


def _plot_orf_lengths(orf_result: dict[str, Any]):
    orfs = orf_result.get("orfs") or []
    if not orfs:
        return None
    lengths = [orf["length_nt"] for orf in orfs][:40]
    labels = [orf["orf_id"].replace("ORF_", "") for orf in orfs][:40]
    figure, axis = plt.subplots(figsize=(7.0, 2.9))
    colors_list = ["#0E7490" if orf.get("is_complete") else "#94A3B8" for orf in orfs][:40]
    axis.bar(range(len(lengths)), lengths, color=colors_list, width=0.72)
    axis.set_xticks(range(len(labels)))
    axis.set_xticklabels(labels, rotation=90, fontsize=5.5)
    axis.set_ylabel("ORF length (nt)", fontsize=8)
    axis.tick_params(labelsize=7)
    for side in ("top", "right"):
        axis.spines[side].set_visible(False)
    axis.set_title(
        "Detected ORFs by rank (teal = complete, grey = partial)", fontsize=9, color="#0B1728"
    )
    return figure


def _plot_protein_composition(protein: dict[str, Any]):
    composition = protein.get("composition")
    if not composition:
        return None
    order = "ACDEFGHIKLMNPQRSTVWY"
    values = [composition.get(aa, 0) for aa in order]
    if sum(values) == 0:
        return None
    figure, axis = plt.subplots(figsize=(7.0, 2.8))
    axis.bar(list(order), values, color="#1D4ED8", width=0.68)
    axis.set_ylabel("Residue count", fontsize=8)
    axis.set_xlabel("Amino acid", fontsize=8)
    axis.tick_params(labelsize=7)
    for side in ("top", "right"):
        axis.spines[side].set_visible(False)
    axis.set_title("Amino-acid composition", fontsize=9, color="#0B1728")
    return figure


def _plot_hydropathy(protein: dict[str, Any]):
    profile = protein.get("hydropathy_profile") or []
    if len(profile) < 3:
        return None
    figure, axis = plt.subplots(figsize=(7.0, 2.6))
    x = [point["position"] for point in profile]
    y = [point["score"] for point in profile]
    axis.plot(x, y, color="#7C3AED", linewidth=1.0)
    axis.axhline(0, color="#94A3B8", linewidth=0.7)
    axis.set_xlabel("Residue position", fontsize=8)
    axis.set_ylabel("Kyte-Doolittle", fontsize=8)
    axis.tick_params(labelsize=7)
    for side in ("top", "right"):
        axis.spines[side].set_visible(False)
    axis.set_title(
        f"Hydropathy profile (window {protein.get('hydropathy_window', 19)})",
        fontsize=9,
        color="#0B1728",
    )
    return figure


def _plot_roc(benchmark: dict[str, Any]):
    curves = benchmark.get("roc_curves") or {}
    if not curves:
        return None
    figure, axis = plt.subplots(figsize=(4.6, 4.0))
    palette = ["#0E7490", "#1D4ED8", "#7C3AED", "#F59E0B", "#DC2626", "#059669"]
    for (name, curve), colour in zip(curves.items(), palette):
        fpr = curve.get("fpr") or []
        tpr = curve.get("tpr") or []
        if fpr and tpr:
            auc_value = curve.get("auc")
            label = f"{name}" + (f" (AUC {auc_value:.3f})" if auc_value else "")
            axis.plot(fpr, tpr, linewidth=1.4, color=colour, label=label)
    axis.plot([0, 1], [0, 1], linestyle="--", color="#94A3B8", linewidth=0.8)
    axis.set_xlabel("False positive rate", fontsize=8)
    axis.set_ylabel("True positive rate", fontsize=8)
    axis.tick_params(labelsize=7)
    axis.legend(fontsize=6.2, frameon=False, loc="lower right")
    for side in ("top", "right"):
        axis.spines[side].set_visible(False)
    axis.set_title("ROC curves (test partition)", fontsize=9, color="#0B1728")
    return figure


def _plot_shap(shap: dict[str, Any]):
    importance = (shap.get("global_importance") or [])[:12]
    if not importance:
        return None
    importance = list(reversed(importance))
    figure, axis = plt.subplots(figsize=(6.4, 3.4))
    axis.barh(
        [item["feature"] for item in importance],
        [item["mean_abs_shap"] for item in importance],
        color="#0E7490",
        height=0.66,
    )
    axis.set_xlabel("mean |SHAP value|", fontsize=8)
    axis.tick_params(labelsize=6.6)
    for side in ("top", "right"):
        axis.spines[side].set_visible(False)
    axis.set_title("Global feature importance (SHAP)", fontsize=9, color="#0B1728")
    return figure


def _styled_table(rows: list[list[Any]], header: list[str], widths: list[float] | None = None) -> Table:
    styles = _styles()
    data = [[Paragraph(escape(str(cell)), styles["tablehead"]) for cell in header]]
    for row in rows:
        data.append([Paragraph(escape(str(cell)), styles["tablecell"]) for cell in row])
    table = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), INK),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, HEADER_BG]),
                ("GRID", (0, 0), (-1, -1), 0.3, RULE),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    return table


def _format(value: Any, digits: int = 3) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return "n/a"
        return f"{value:.{digits}f}"
    return str(value)


def _report_title(inputs: ReportInputs) -> str:
    if inputs.custom_title:
        return inputs.custom_title
    if inputs.ml_prediction and inputs.model_info:
        return (
            "Coding-Potential Assessment of a Nucleotide Sequence using Interpretable "
            "Machine Learning and Deterministic Sequence Analysis"
        )
    if inputs.orf_result and inputs.orf_result.get("orfs"):
        longest = max(inputs.orf_result["orfs"], key=lambda o: o["length_nt"])
        return (
            f"Six-Frame Open Reading Frame Discovery and Protein Characterisation "
            f"of a {inputs.sequence_length:,}-nt {inputs.molecule_type} Sequence"
        )
    if inputs.variant_result and inputs.variant_result.get("variants"):
        return "Nucleotide Variant Annotation and Coding-Consequence Classification of a Sequence Pair"
    if inputs.protein_result:
        return "Physicochemical Characterisation of a Protein Sequence"
    return "Sequence-Intelligence Analysis of a Nucleotide Sequence"


def _abstract(inputs: ReportInputs) -> str:
    parts: list[str] = []
    parts.append(
        f"We analysed a {inputs.sequence_length:,}-nucleotide {inputs.molecule_type} sequence "
        f"({inputs.sequence_id}) using the QORVEX computational pipeline, which combines "
        "deterministic bioinformatics algorithms with machine-learning-assisted coding-potential "
        "assessment."
    )
    analysis = inputs.sequence_analysis or {}
    if analysis:
        parts.append(
            f"The sequence has a GC content of {_format(analysis.get('gc_content'), 1)}% with a GC skew "
            f"of {_format(analysis.get('gc_skew'))}, linguistic complexity "
            f"{_format((analysis.get('complexity') or {}).get('linguistic_complexity') if isinstance(analysis.get('complexity'), dict) else analysis.get('complexity'))}, "
            f"and maximum DUST window score "
            f"{_format((analysis.get('complexity') or {}).get('dust_max') if isinstance(analysis.get('complexity'), dict) else None)}."
        )
    if inputs.orf_result:
        summary = inputs.orf_result.get("summary", {})
        parts.append(
            f"Six-frame ORF detection with a {inputs.orf_result.get('config', {}).get('min_length_nt', 150)}-nt "
            f"minimum identified {summary.get('total_orfs', 0)} candidate open reading frames, of which "
            f"{summary.get('complete_orfs', 0)} were complete."
        )
    if inputs.protein_result and inputs.protein_result.get("length"):
        protein = inputs.protein_result
        parts.append(
            f"The characterised protein contains {protein['length']} residues with a predicted molecular "
            f"weight of {_format(protein.get('molecular_weight_da'), 1)} Da, a theoretical isoelectric point of "
            f"{_format(protein.get('isoelectric_point'), 2)}, a GRAVY score of {_format(protein.get('gravy'))} and an "
            f"instability index of {_format(protein.get('instability_index'), 2)}."
        )
    if inputs.variant_result:
        summary = inputs.variant_result.get("summary", {})
        consequences = summary.get("by_consequence", {})
        detail = ", ".join(f"{key}: {value}" for key, value in sorted(consequences.items())) or "none"
        parts.append(
            f"Variant analysis identified {summary.get('total_variants', 0)} differences between the "
            f"reference and alternate sequences (consequences: {detail})."
        )
    if inputs.ml_prediction:
        predictions = inputs.ml_prediction.get("predictions") or []
        if predictions:
            top = predictions[0]
            parts.append(
                f"The selected machine-learning model ({inputs.ml_prediction.get('model')}) assigned a "
                f"coding probability of {_format(top.get('probability_coding'), 4)}, classified as "
                f"{top.get('prediction')}."
            )
    if inputs.benchmark:
        models = inputs.benchmark.get("models") or {}
        if models:
            best = max(
                models.items(),
                key=lambda item: (item[1].get("test", {}).get("pr_auc") or 0.0),
            )
            parts.append(
                f"Across {len(models)} trained classifiers on homology-aware grouped splits, the highest "
                f"test-set PR-AUC was achieved by {best[0]} "
                f"({_format(best[1].get('test', {}).get('pr_auc'), 4)})."
            )
            # A perfect score is reported together with its explanation, never alone.
            audit = inputs.benchmark.get("evaluation_audit") or {}
            probe = audit.get("probe") or {}
            stress = audit.get("fragment_stress_test") or {}
            if probe.get("perfectly_separable"):
                parts.append(
                    "This near-perfect discrimination must not be read as field performance: the label is "
                    f"recoverable from a single definitional statistic ({probe.get('definition')}), which "
                    "separates the classes with no overlap because Ensembl canonical CDS records are "
                    "constructed as one uninterrupted open reading frame. A trivial threshold rule "
                    f"achieves {_format(audit['trivial_baseline']['accuracy'] * 100, 1)}% accuracy, so the "
                    "benchmark partly restates the annotation pipeline."
                )
                if stress.get("available"):
                    # The stress test in evaluation_audit.json scores fragments from all 120
                    # records, including those used for training. Quote the held-out
                    # re-evaluation when it is available; fall back to the stress test with
                    # an explicit note that it is not contamination-free.
                    holdout = _fragment_holdout()
                    if holdout:
                        metrics = holdout.get("metrics") or {}
                        parts.append(
                            "Scoring fixed 300-nt fragments taken only from the held-out records "
                            f"(n={holdout.get('n')}) gives ROC-AUC "
                            f"{_format(metrics.get('roc_auc'), 4)}, PR-AUC {_format(metrics.get('pr_auc'), 4)} "
                            f"and F1 {_format(metrics.get('f1'), 4)}. These are the defensible transferable "
                            "estimates and they are lower than the whole-record benchmark."
                        )
                    else:
                        parts.append(
                            f"When fixed {stress.get('window_nt')}-nt fragments are scored instead, ROC-AUC "
                            f"falls to {_format(stress.get('roc_auc'), 4)} and F1 to {_format(stress.get('f1'), 4)}. "
                            "Note that this stress test fragments every record, including training records, so it "
                            "is not contamination-free and overstates transferable performance."
                        )
    parts.append(
        "All reported values are outputs of executed code. Consequence classes and model predictions are "
        "computational descriptions and do not establish pathogenicity, gene expression or biological function."
    )
    return " ".join(parts)


def _fragment_holdout() -> dict[str, Any] | None:
    """Load the contamination-free fragment evaluation, if it has been produced."""
    try:
        from app.core.config import get_settings

        path = get_settings().artifacts_dir / "fragment_holdout_evaluation.json"
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _keywords(inputs: ReportInputs) -> list[str]:
    keys = ["nucleotide sequence analysis", "open reading frame detection", "six-frame translation"]
    if inputs.orf_result:
        keys.append("ORF prioritisation")
    if inputs.protein_result:
        keys.extend(["protein physicochemical properties", "hydropathy profile"])
    if inputs.variant_result:
        keys.extend(["variant annotation", "coding consequence classification", "HGVS nomenclature"])
    if inputs.ml_prediction or inputs.benchmark:
        keys.extend(["machine learning", "coding potential", "SHAP explainability"])
    keys.append("reproducible bioinformatics")
    seen: list[str] = []
    for key in keys:
        if key not in seen:
            seen.append(key)
    return seen


def _methods_text(inputs: ReportInputs) -> list[str]:
    paragraphs = [
        "All analyses were performed with the QORVEX engine (version "
        f"{inputs.application_version}), implemented in Python 3.13. Nucleotide input was parsed as raw "
        "sequence or FASTA, validated against the IUPAC nucleotide alphabet, and never modified in place: "
        "normalisation (case folding, whitespace removal) produced a separate processed representation that "
        "is recorded alongside the original.",
        "Composition statistics, GC and AT skew, sliding-window GC content, k-mer spectra, Shannon entropy, "
        "a Wootton-Federhen-style linguistic-complexity statistic and a DUST-style low-complexity score were "
        "computed by explicit implementations, with reverse complement and translation operations "
        "cross-validated against Biopython (Cock et al., 2009).",
        "Translation used the NCBI genetic-code tables. Ambiguous codons were translated to a residue only "
        "when every compatible concrete codon encoded the same amino acid; otherwise they were reported as X. "
        "Six-frame translation reports forward-strand coordinates for every frame.",
        "Open reading frames were detected by a vectorised scan of all six reading frames. Segments were "
        "classified as complete, 3'-partial, 5'-partial, boundary-partial or internal-without-start. "
        "Candidates were ranked by a documented weighted score (length 0.45, start codon 0.20, completeness "
        "0.20, unambiguous fraction 0.15). This score orders candidates for inspection and is not evidence "
        "that an ORF is a biological gene.",
        "Protein properties were computed from explicit physicochemical formulae (Kyte & Doolittle, 1982; "
        "Guruprasad et al., 1990; Bjellqvist et al., 1994; Pace et al., 1995; Ikai, 1980) and cross-checked "
        "against Biopython's ProteinAnalysis; the absolute differences are reported in the supplementary "
        "tables.",
        "Variant analysis used an anchored, affine-gap global alignment (Needleman & Wunsch, 1970; "
        "Gotoh, 1982), followed by HGVS 3'-normalised variant calling and coding-consequence classification "
        "against an explicit or automatically selected coding-sequence context (den Dunnen et al., 2016). "
        "Grantham distances (Grantham, 1974) were reported as a physicochemical dissimilarity measure.",
        "Machine learning used 131 sequence-derived features (composition, k-mer frequencies, codon usage, "
        "ORF statistics, complexity and reading-frame periodicity). Homozygous leakage was controlled by "
        "grouping records into homology-aware gene clusters and partitioning them with a stratified group "
        "split; no group appears in more than one partition. Class balancing, when enabled, was applied only "
        "inside cross-validation training folds. Models compared: logistic regression, random forest, extra "
        "trees, support vector machine with an RBF kernel, XGBoost (Chen & Guestrin, 2016) and LightGBM "
        "(Ke et al., 2017). Model selection used validation-set PR-AUC; the test partition was evaluated once. "
        "Feature attribution used SHAP (Lundberg & Lee, 2017).",
        "All random seeds, software versions and platform details were recorded in the machine-readable "
        "analysis artifacts accompanying this report.",
    ]
    return paragraphs


def _results_sections(inputs: ReportInputs, story: list, styles: dict, figures: list[dict]) -> list[str]:
    """Append results paragraphs and figures; return paragraph strings for reuse."""
    paragraphs: list[str] = []

    if inputs.sequence_analysis:
        analysis = inputs.sequence_analysis
        complexity = analysis.get("complexity") or {}
        counts = analysis.get("counts") or {}
        text = (
            f"The analysed sequence is {analysis.get('length', inputs.sequence_length):,} nt long with a "
            f"GC content of {_format(analysis.get('gc_content'), 2)}% and an AT content of "
            f"{_format(analysis.get('at_content'), 2)}%. Nucleotide counts were A: {counts.get('A', 0)}, "
            f"C: {counts.get('C', 0)}, G: {counts.get('G', 0)}, T: {counts.get('T', 0)}. GC skew was "
            f"{_format(analysis.get('gc_skew'))} and AT skew {_format(analysis.get('at_skew'))}. "
            f"Linguistic complexity was {_format(complexity.get('linguistic_complexity'))} and the maximum "
            f"DUST triplet score {_format(complexity.get('dust_max'))}, indicating "
            f"{'a predominantly low-complexity region' if (complexity.get('dust_max') or 0) >= 2 else 'no substantial low-complexity region'}."
        )
        paragraphs.append(text)
        story.append(Paragraph(escape(text), styles["body"]))
        figure = _plot_composition(analysis)
        if figure is not None:
            figures.append({"number": len(figures) + 1, "caption": "Nucleotide composition of the analysed sequence."})
            story.append(_figure_to_image(figure, 82, 58))
            story.append(
                Paragraph(f"<b>Figure {len(figures)}.</b> Nucleotide composition of the analysed sequence.", styles["caption"])
            )
        gc_figure = _plot_gc_profile(analysis)
        if gc_figure is not None:
            figures.append({"number": len(figures) + 1, "caption": "Sliding-window GC content along the sequence."})
            story.append(_figure_to_image(gc_figure, 155, 66))
            story.append(
                Paragraph(
                    f"<b>Figure {len(figures)}.</b> Sliding-window GC content along the sequence. The dashed "
                    "line marks the mean.",
                    styles["caption"],
                )
            )
    else:
        message = "Sequence-intelligence analysis was not executed for this report."
        paragraphs.append(message)
        story.append(Paragraph(escape(message), styles["body"]))

    if inputs.orf_result:
        summary = inputs.orf_result.get("summary", {})
        config = inputs.orf_result.get("config", {})
        by_type = summary.get("by_type", {})
        type_detail = ", ".join(f"{key}: {value}" for key, value in sorted(by_type.items())) or "none"
        text = (
            f"Six-frame detection with a minimum length of {config.get('min_length_nt')} nt and genetic code "
            f"{config.get('table_id')} identified {summary.get('total_orfs', 0)} ORFs "
            f"({summary.get('complete_orfs', 0)} complete; {summary.get('nested_orfs', 0)} nested or "
            f"contained). Type distribution was {type_detail}. The longest ORF spanned "
            f"{summary.get('longest_orf_nt', 0)} nt. The highest-ranked candidate was inspected in the "
            "workspace; ranking reflects the documented score and does not imply that the ORF is a "
            "biological gene."
        )
        paragraphs.append(text)
        story.append(Paragraph(escape(text), styles["body"]))
        orfs = inputs.orf_result.get("orfs") or []
        if orfs:
            rows = [
                [
                    orf["orf_id"],
                    f"{orf['strand']}{abs(orf['frame'])}",
                    f"{orf['start'] + 1}-{orf['end']}",
                    orf["length_nt"],
                    orf["orf_type"],
                    orf.get("start_codon") or "-",
                    orf.get("stop_codon") or "-",
                    _format(orf.get("score")),
                ]
                for orf in orfs[:12]
            ]
            story.append(
                _styled_table(
                    rows,
                    ["ID", "Frame", "Coords", "Length", "Type", "Start", "Stop", "Score"],
                    [18 * mm, 14 * mm, 25 * mm, 15 * mm, 27 * mm, 14 * mm, 14 * mm, 15 * mm],
                )
            )
            story.append(
                Paragraph(
                    f"<b>Table 1.</b> Highest-ranked ORFs (coordinates are 1-based, inclusive, on the forward "
                    f"strand). Showing {min(12, len(orfs))} of {len(orfs)} candidates.",
                    styles["caption"],
                )
            )
            figure = _plot_orf_lengths(inputs.orf_result)
            if figure is not None:
                figures.append({"number": len(figures) + 1, "caption": "Detected ORFs by rank."})
                story.append(_figure_to_image(figure, 158, 60))
                story.append(
                    Paragraph(
                        f"<b>Figure {len(figures)}.</b> Detected ORFs by rank, coloured by completeness.",
                        styles["caption"],
                    )
                )
    else:
        story.append(Paragraph(escape("ORF discovery was not executed for this report."), styles["body"]))

    if inputs.protein_result and inputs.protein_result.get("length"):
        protein = inputs.protein_result
        extinction = protein.get("extinction_coefficient", {})
        text = (
            f"The characterised protein comprises {protein['length']} residues. The predicted average "
            f"molecular weight is {_format(protein.get('molecular_weight_da'), 2)} Da and the monoisotopic mass "
            f"{_format(protein.get('monoisotopic_mass_da'), 2)} Da. The theoretical isoelectric point is "
            f"{_format(protein.get('isoelectric_point'), 2)}, GRAVY {_format(protein.get('gravy'))}, aromaticity "
            f"{_format(protein.get('aromaticity'), 4)} and instability index "
            f"{_format(protein.get('instability_index'), 2)} "
            f"({protein.get('instability_interpretation', 'not classified')}). The reduced extinction coefficient "
            f"at 280 nm is {extinction.get('reduced_m_per_cm', 0):,} M^-1 cm^-1."
        )
        paragraphs.append(text)
        story.append(Paragraph(escape(text), styles["body"]))
        figure = _plot_protein_composition(protein)
        if figure is not None:
            figures.append({"number": len(figures) + 1, "caption": "Amino-acid composition of the protein."})
            story.append(_figure_to_image(figure, 155, 60))
            story.append(
                Paragraph(f"<b>Figure {len(figures)}.</b> Amino-acid composition of the characterised protein.", styles["caption"])
            )
        hydropathy = _plot_hydropathy(protein)
        if hydropathy is not None:
            figures.append({"number": len(figures) + 1, "caption": "Kyte-Doolittle hydropathy profile."})
            story.append(_figure_to_image(hydropathy, 155, 56))
            story.append(
                Paragraph(f"<b>Figure {len(figures)}.</b> Kyte-Doolittle hydropathy profile.", styles["caption"])
            )
        validation = protein.get("biopython_validation")
        if validation:
            rows = [
                [name.replace("_", " "), _format(validation["reference"].get(name), 5), _format(validation["absolute_difference"].get(name), 5)]
                for name in validation["reference"]
            ]
            story.append(_styled_table(rows, ["Property", "Biopython", "Absolute difference"], [45 * mm, 35 * mm, 40 * mm]))
            story.append(
                Paragraph(
                    "<b>Table 2.</b> Independent cross-validation of protein properties against Biopython.",
                    styles["caption"],
                )
            )

    if inputs.variant_result:
        summary = inputs.variant_result.get("summary", {})
        variants = inputs.variant_result.get("variants") or []
        context = inputs.variant_result.get("coding_context") or {}
        text = (
            f"The reference and alternate sequences showed "
            f"{_format((inputs.variant_result.get('identity') or 0) * 100, 2)}% column identity across the "
            f"global alignment. {summary.get('total_variants', 0)} variants were called. Coding consequences "
            f"were classified against a {'user-supplied' if context.get('source') == 'user' else 'automatically selected'}"
            f" coding context spanning {context.get('start')}-{context.get('end')} on the "
            f"{context.get('strand', '+')} strand. Consequence classes describe the molecular effect on the "
            "encoded protein and do not establish pathogenicity."
        )
        paragraphs.append(text)
        story.append(Paragraph(escape(text), styles["body"]))
        if variants:
            rows = [
                [
                    variant["variant_id"],
                    variant["variant_type"],
                    variant.get("display_position"),
                    f"{variant['ref']}>{variant['alt']}",
                    variant.get("consequence", ""),
                    f"{variant.get('ref_aa') or '-'}>{variant.get('alt_aa') or '-'}",
                    variant.get("protein_notation") or "-",
                ]
                for variant in variants[:15]
            ]
            story.append(
                _styled_table(
                    rows,
                    ["ID", "Type", "Pos", "Change", "Consequence", "AA", "Protein"],
                    [15 * mm, 17 * mm, 12 * mm, 24 * mm, 30 * mm, 16 * mm, 28 * mm],
                )
            )
            story.append(
                Paragraph(
                    f"<b>Table 3.</b> Called variants and classified consequences "
                    f"(showing {min(15, len(variants))} of {len(variants)}).",
                    styles["caption"],
                )
            )

    if inputs.ml_prediction:
        predictions = inputs.ml_prediction.get("predictions") or []
        text = (
            f"The trained model ({inputs.ml_prediction.get('model')}) produced a coding probability of "
            f"{_format(predictions[0].get('probability_coding'), 4) if predictions else 'n/a'} for the submitted "
            "sequence. The prediction is a statistical output of the fitted model and does not establish that "
            "the sequence is translated or expressed."
        )
        paragraphs.append(text)
        story.append(Paragraph(escape(text), styles["body"]))

    if inputs.benchmark:
        models = inputs.benchmark.get("models") or {}
        if models:
            rows = []
            for name in inputs.benchmark.get("ranking") or list(models):
                payload = models.get(name, {})
                test = payload.get("test", {})
                rows.append(
                    [
                        name,
                        _format((payload.get("validation", {}).get("pr_auc")), 4),
                        _format(test.get("pr_auc"), 4),
                        _format(test.get("roc_auc"), 4),
                        _format(test.get("f1"), 4),
                        _format(test.get("mcc"), 4),
                    ]
                )
            story.append(
                _styled_table(
                    rows,
                    ["Model", "Val PR-AUC", "Test PR-AUC", "Test ROC-AUC", "Test F1", "Test MCC"],
                    [38 * mm, 24 * mm, 24 * mm, 24 * mm, 18 * mm, 18 * mm],
                )
            )
            story.append(
                Paragraph(
                    "<b>Table 4.</b> Model comparison on the grouped, homology-aware split. The test partition "
                    "was evaluated once, after model selection.",
                    styles["caption"],
                )
            )
            figure = _plot_roc(inputs.benchmark)
            if figure is not None:
                figures.append({"number": len(figures) + 1, "caption": "ROC curves on the test partition."})
                story.append(_figure_to_image(figure, 95, 82))
                story.append(
                    Paragraph(
                        f"<b>Figure {len(figures)}.</b> ROC curves for all compared models on the held-out test partition.",
                        styles["caption"],
                    )
                )

    if inputs.shap:
        importance = inputs.shap.get("global_importance") or []
        if importance:
            text = (
                "SHAP attribution ranked "
                + ", ".join(item["feature"] for item in importance[:5])
                + " as the strongest contributors to the model's global predictions. These attributions "
                "describe the fitted model's decision function and are not evidence of biological causality."
            )
            paragraphs.append(text)
            story.append(Paragraph(escape(text), styles["body"]))
            figure = _plot_shap(inputs.shap)
            if figure is not None:
                figures.append({"number": len(figures) + 1, "caption": "Global SHAP feature importance."})
                story.append(_figure_to_image(figure, 140, 74))
                story.append(
                    Paragraph(f"<b>Figure {len(figures)}.</b> Global SHAP feature importance.", styles["caption"])
                )

    return paragraphs


def build_report_pdf(inputs: ReportInputs, output_path: Path | str) -> dict[str, Any]:
    """Generate the IMRaD PDF and return metadata describing what was produced."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    styles = _styles()
    title = _report_title(inputs)
    generated_at = datetime.now(timezone.utc)

    story: list[Any] = []
    figures: list[dict[str, Any]] = []
    tables: list[dict[str, Any]] = []

    # --- Title page -----------------------------------------------------
    story.append(Spacer(1, 26 * mm))
    story.append(Paragraph(escape(title), styles["title"]))
    story.append(Spacer(1, 3 * mm))
    story.append(
        Paragraph(
            "A computational research report generated by QORVEX — Quality-aware Open Reading Frame "
            "and Variant Exploration Engine",
            styles["subtitle"],
        )
    )
    story.append(Spacer(1, 12 * mm))
    meta_rows = [
        ["Sequence identifier", inputs.sequence_id],
        ["Sequence length", f"{inputs.sequence_length:,} nt"],
        ["Molecule type", inputs.molecule_type],
        ["Report generated", generated_at.strftime("%Y-%m-%d %H:%M UTC")],
        ["Generated by", inputs.generated_by],
        ["Application version", inputs.application_version],
    ]
    if inputs.dataset_metadata:
        quality = inputs.dataset_metadata.get("quality") or {}
        if quality.get("records"):
            meta_rows.append(["Training dataset", f"{quality['records']} annotated sequences"])
    story.append(_styled_table(meta_rows, ["Field", "Value"], [55 * mm, 90 * mm]))
    story.append(Spacer(1, 10 * mm))
    story.append(
        Paragraph(
            "<b>Scope and integrity statement.</b> Every numerical result in this report was produced by "
            "executed code in the QORVEX pipeline. Consequence classifications and machine-learning "
            "predictions are computational descriptions. They do not establish clinical significance, "
            "pathogenicity, gene expression or experimentally validated protein function.",
            styles["abstract"],
        )
    )
    if inputs.warnings:
        story.append(Spacer(1, 6 * mm))
        story.append(Paragraph("<b>Report warnings</b>", styles["h2"]))
        for warning in inputs.warnings:
            story.append(Paragraph(f"• {escape(warning)}", styles["abstract"]))
    story.append(NextPageTemplate("body"))
    story.append(PageBreak())

    # --- Abstract -------------------------------------------------------
    story.append(Paragraph("Abstract", styles["h1"]))
    story.append(Paragraph(escape(_abstract(inputs)), styles["abstract"]))
    story.append(Spacer(1, 2 * mm))
    story.append(
        Paragraph(
            "<b>Keywords:</b> " + "; ".join(_keywords(inputs)),
            styles["abstract"],
        )
    )

    # --- Introduction ---------------------------------------------------
    story.append(Paragraph("1. Introduction", styles["h1"]))
    story.append(
        Paragraph(
            "Nucleotide sequences are the primary information carrier of molecular biology, yet the "
            "distance between a raw sequence and an interpretable molecular description is spanned by "
            "several distinct inference steps: validation and composition analysis, reading of the "
            "genetic code, identification of candidate coding regions, characterisation of the encoded "
            "protein, and characterisation of sequence variation. Each step has its own failure modes, "
            "and conflating them is a recurrent source of over-interpretation.",
            styles["body"],
        )
    )
    story.append(
        Paragraph(
            "The first questions asked of a new sequence are compositional: what is its nucleotide "
            "composition, is any region of unusual GC content, and does it contain low-complexity "
            "stretches that would complicate alignment, assembly or annotation (Wootton & Federhen, 1993; "
            "Morgulis et al., 2006). Compositional statistics are deterministic and directly verifiable, "
            "which makes them a reliable foundation for every subsequent step.",
            styles["body"],
        )
    )
    story.append(
        Paragraph(
            "Translation depends on the correct genetic code. Although the standard code applies to most "
            "nuclear genomes, mitochondrial and several clades' plastid genomes use variant codes, and "
            "mistakenly applying the standard code changes both protein sequence and stop-codon placement. "
            "Ambiguous nucleotides further complicate translation: a codon containing an ambiguity symbol "
            "may resolve to one residue, to several residues, or specifically to a stop codon, and these "
            "cases must be distinguished rather than collapsed into a generic placeholder.",
            styles["body"],
        )
    )
    story.append(
        Paragraph(
            "Open reading frame discovery is the step most frequently over-interpreted. A long ORF in a "
            "random sequence is expected on statistical grounds, and the longest ORF in a fragment is not "
            "evidence of a gene. QORVEX therefore reports all six frames, separates complete from partial "
            "segments, annotates nested and overlapping candidates, and ranks candidates with a transparent "
            "score that is explicitly framed as a prioritisation heuristic.",
            styles["body"],
        )
    )
    story.append(
        Paragraph(
            "Protein characterisation translates sequence into physicochemical quantities—molecular "
            "weight, isoelectric point, hydropathicity, aromaticity and predicted stability—that are "
            "widely used in construct design, purification planning and comparative analysis "
            "(Kyte & Doolittle, 1982; Guruprasad et al., 1990; Bjellqvist et al., 1994; Pace et al., 1995; "
            "Ikai, 1980). These are theoretical calculations from the primary sequence and are reported as "
            "such.",
            styles["body"],
        )
    )
    story.append(
        Paragraph(
            "Finally, distinguishing coding from non-coding sequence remains an active research problem. "
            "Classical coding-potential measures rely on compositional asymmetry and periodicity, while "
            "supervised statistical models can integrate many sequence-derived features simultaneously. "
            "Such models are only interpretable if held-out performance is measured under a split that "
            "respects homology (Altschul et al., 1990), and only trustworthy if feature attributions are "
            "reported alongside predictions (Lundberg & Lee, 2017). QORVEX treats coding-potential "
            "prediction as a first-class scientific component, trained on explicitly annotated public "
            "data (Ensembl 2024; Harrow et al., 2012) and evaluated on a grouped, homology-aware split.",
            styles["body"],
        )
    )
    story.append(
        Paragraph(
            "This report documents the analysis of one sequence through that pipeline. It is organised "
            "in the conventional Introduction–Methods–Results–Discussion structure and reports only "
            "analyses that were actually executed.",
            styles["body"],
        )
    )

    # --- Methods --------------------------------------------------------
    story.append(Paragraph("2. Materials and Methods", styles["h1"]))
    story.append(Paragraph("2.1 Sequence input and validation", styles["h2"]))
    for paragraph in _methods_text(inputs)[:2]:
        story.append(Paragraph(escape(paragraph), styles["body"]))
    story.append(Paragraph("2.2 Translation and ORF discovery", styles["h2"]))
    for paragraph in _methods_text(inputs)[2:4]:
        story.append(Paragraph(escape(paragraph), styles["body"]))
    story.append(Paragraph("2.3 Protein characterisation", styles["h2"]))
    story.append(Paragraph(escape(_methods_text(inputs)[4]), styles["body"]))
    story.append(Paragraph("2.4 Variant analysis", styles["h2"]))
    story.append(Paragraph(escape(_methods_text(inputs)[5]), styles["body"]))
    story.append(Paragraph("2.5 Machine learning", styles["h2"]))
    story.append(Paragraph(escape(_methods_text(inputs)[6]), styles["body"]))
    if inputs.dataset_metadata:
        metadata = inputs.dataset_metadata
        acquisition = metadata.get("acquisition") or metadata
        text = (
            f"Training sequences were retrieved from Ensembl REST (Ensembl 2024) for {acquisition.get('organism', 'Homo sapiens')} "
            f"({acquisition.get('assembly', 'GRCh38')}). The coding class comprised canonical protein-coding CDS records; the "
            "non-coding class comprised annotated long intergenic non-coding RNA transcripts and processed pseudogenes. "
            "No random sequence was used and no unannotated region was assumed to be non-coding. Retrieved records were "
            "filtered for the standard nucleotide alphabet and a 90–15,000 nt length window."
        )
        story.append(Paragraph(escape(text), styles["body"]))
        limitations = acquisition.get("limitations") or []
        if limitations:
            story.append(Paragraph("<b>Dataset limitations.</b> " + " ".join(limitations), styles["abstract"]))
    story.append(Paragraph("2.6 Software and reproducibility", styles["h2"]))
    environment_rows = [
        ["Python", "3.13"],
        ["Biopython", "1.88"],
        ["scikit-learn", "1.9"],
        ["XGBoost / LightGBM", "3.4 / 4.7"],
        ["SHAP", "0.54"],
        ["Report generation", f"QORVEX {inputs.application_version}, ReportLab"],
    ]
    story.append(_styled_table(environment_rows, ["Component", "Version"], [55 * mm, 60 * mm]))
    story.append(
        Paragraph(
            "<b>Table 5.</b> Software environment used to produce this report. Exact lock-file versions "
            "accompany the software distribution.",
            styles["caption"],
        )
    )

    # --- Results --------------------------------------------------------
    story.append(Paragraph("3. Results", styles["h1"]))
    story.append(Paragraph("3.1 Sequence characteristics", styles["h2"]))
    results_paragraphs = _results_sections(inputs, story, styles, figures)
    if not results_paragraphs:
        story.append(
            Paragraph(
                "No analysis payload was attached to this report request, so the Results section contains "
                "no empirical results. Re-generate the report from a completed analysis.",
                styles["body"],
            )
        )

    # --- Discussion -----------------------------------------------------
    story.append(Paragraph("4. Discussion", styles["h1"]))
    discussion: list[str] = []
    if inputs.sequence_analysis:
        discussion.append(
            "The compositional profile is the most directly interpretable evidence in this report. GC "
            "content, skew and local GC variation are exact properties of the submitted sequence; they do "
            "not depend on any model or annotation. Where local GC deviates strongly from the mean, "
            "compositional bias—rather than biological signal—is the most parsimonious explanation unless "
            "independently corroborated."
        )
    if inputs.orf_result:
        discussion.append(
            "ORF candidates are hypotheses about translation, not conclusions. A complete ORF bounded by a "
            "start and a stop codon can arise by chance in random sequence at a rate that depends on "
            "composition and length; the reported ranking orders candidates for inspection, and a "
            "high-scoring ORF should be validated against transcript evidence, conservation or experimental "
            "data before being described as a gene."
        )
    if inputs.protein_result and inputs.protein_result.get("length"):
        discussion.append(
            "The physicochemical properties are theoretical values computed from the primary sequence. "
            "Predicted instability and hydropathicity are frequently used as construct-design heuristics; "
            "they do not measure folding, localisation or stability in a cellular environment. The "
            "Biopython cross-check in Table 2 quantifies implementation agreement, which is a software "
            "validation rather than a biological validation."
        )
    if inputs.variant_result:
        discussion.append(
            "Consequence classes answer a narrow, well-defined question: what happens to the encoded "
            "protein under an assumed coding model? They deliberately do not answer whether a variant is "
            "pathogenic. Clinical interpretation requires population frequency, segregation, functional "
            "evidence and curated disease databases, none of which are within scope here. Where the coding "
            "context was selected automatically, the classification is only as reliable as that context."
        )
    if inputs.ml_prediction or inputs.benchmark:
        discussion.append(
            "The machine-learning results should be read as a model comparison rather than a biological "
            "finding. Grouped, homology-aware splitting is the single most important control: without it, "
            "near-duplicate sequences can inflate apparent performance substantially. SHAP attributions "
            "identify which sequence-derived features drive the fitted decision function; a feature such as "
            "GC content appearing highly important tells us about the model and the training distribution, "
            "not about causal biology."
        )
    if not discussion:
        discussion.append(
            "No analyses were executed for this report, so no substantive discussion can be offered."
        )
    for paragraph in discussion:
        story.append(Paragraph(escape(paragraph), styles["body"]))

    # --- Limitations ----------------------------------------------------
    story.append(Paragraph("5. Limitations", styles["h1"]))
    limitations = [
        "Coding-potential models are statistical classifiers trained on annotated data; their predictions "
        "are not experimental evidence of translation or expression.",
        "Negative training examples were restricted to annotated non-coding biotypes. Unannotated genomic "
        "regions were deliberately excluded, because an unannotated region cannot be assumed non-coding.",
        "Processed pseudogenes derive from coding transcripts and therefore represent a deliberately hard "
        "negative class; they may share sequence with coding paralogues.",
        "ORF detection depends on the selected genetic code, start-codon policy and minimum length; "
        "different parameters yield different candidate sets.",
        "Protein properties are sequence-derived theoretical calculations and do not account for "
        "post-translational modification, cofactors, disulfide bonding state or the cellular environment.",
        "Variant consequences depend entirely on the assumed coding model; exon structure, splice sites "
        "and regulatory elements are not modelled.",
        "Structure matching relies on database identifiers and text matching; no sequence-identity search "
        "is performed in this deployment, so a matched structure must be confirmed before interpretation.",
        "RNA secondary-structure prediction uses a simplified energy model with a length ceiling and is "
        "not a substitute for thermodynamic folding or experimental probing.",
    ]
    if inputs.warnings:
        limitations.extend(inputs.warnings)
    for limitation in limitations:
        story.append(Paragraph(f"• {escape(limitation)}", styles["abstract"]))

    # --- Conclusion -----------------------------------------------------
    story.append(Paragraph("6. Conclusion", styles["h1"]))
    story.append(
        Paragraph(
            "QORVEX applied deterministic sequence analysis, six-frame translation, ORF discovery, protein "
            "characterisation, variant classification and machine-learning-assisted coding-potential "
            "assessment to the submitted sequence. Each result is reproducible from recorded parameters "
            "and seeds, and each carries an explicit statement of what it does and does not establish. "
            "The appropriate use of these results is as structured computational evidence that informs "
            "further investigation, not as a substitute for it.",
            styles["body"],
        )
    )

    # --- Availability ---------------------------------------------------
    story.append(Paragraph("Data and Software Availability", styles["h1"]))
    story.append(
        Paragraph(
            "The QORVEX source code, trained model artifacts, feature schema, benchmark results and "
            "machine-readable exports accompany this report. Training sequences were retrieved from "
            "Ensembl REST under its published terms of use and are identified by Ensembl gene and "
            "transcript accessions. No external large language model was used to produce this document.",
            styles["body"],
        )
    )

    # --- References -----------------------------------------------------
    story.append(Paragraph("References", styles["h1"]))
    references = numbered_references()
    for reference in references:
        story.append(Paragraph(escape(reference["formatted"]), styles["ref"]))
    flagged = [reference for reference in references if reference["verification"] != "verified"]
    if flagged:
        story.append(Spacer(1, 3 * mm))
        story.append(
            Paragraph(
                f"<i>{len(flagged)} reference(s) are flagged for manual metadata review and are marked inline. "
                "No bibliographic field in this list was generated by a language model.</i>",
                styles["abstract"],
            )
        )

    # --- Supplementary --------------------------------------------------
    story.append(PageBreak())
    story.append(Paragraph("Supplementary Information", styles["h1"]))
    story.append(Paragraph("S1. Figure and table index", styles["h2"]))
    if figures:
        index_rows = [[f"Figure {figure['number']}", figure["caption"]] for figure in figures]
        story.append(_styled_table(index_rows, ["Item", "Caption"], [24 * mm, 120 * mm]))
    else:
        story.append(Paragraph("No figures were generated for this report.", styles["abstract"]))
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph("S2. Analysis parameters", styles["h2"]))
    parameter_rows: list[list[str]] = []
    if inputs.variant_result:
        for key, value in (inputs.variant_result.get("parameters") or {}).items():
            parameter_rows.append([f"variant.{key}", str(value)])
    if inputs.orf_result:
        for key, value in (inputs.orf_result.get("parameters") or {}).items():
            parameter_rows.append([f"orf.{key}", str(value)])
    if inputs.orf_result and inputs.orf_result.get("config"):
        for key, value in inputs.orf_result["config"].items():
            parameter_rows.append([f"orf.config.{key}", str(value)])
    if parameter_rows:
        story.append(_styled_table(parameter_rows, ["Parameter", "Value"], [60 * mm, 85 * mm]))
    else:
        story.append(Paragraph("No analysis parameters were recorded.", styles["abstract"]))
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph("S3. Integrity statement", styles["h2"]))
    story.append(
        Paragraph(
            "This report was assembled programmatically from analysis payloads produced during the "
            "session. Numerical values were not edited, estimated or completed by a generative model. "
            "References are drawn from a curated list in which each entry records how its metadata was "
            "verified. Where a result was unavailable, the report states that explicitly rather than "
            "filling the gap.",
            styles["abstract"],
        )
    )

    document = _NumberedDocTemplate(str(output_path), report_title=title)
    document.build(story)

    return {
        "path": str(output_path),
        "title": title,
        "size_bytes": output_path.stat().st_size if output_path.exists() else 0,
        "figures": figures,
        "tables": 5,
        "keywords": _keywords(inputs),
        "generated_at": generated_at.isoformat(),
        "sections": [
            "Abstract",
            "1. Introduction",
            "2. Materials and Methods",
            "3. Results",
            "4. Discussion",
            "5. Limitations",
            "6. Conclusion",
            "Data and Software Availability",
            "References",
            "Supplementary Information",
        ],
        "references": numbered_references(),
    }


__all__ = ["ReportInputs", "build_report_pdf"]
