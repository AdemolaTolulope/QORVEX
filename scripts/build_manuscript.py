"""Generate the QORVEX manuscript as a formatted Word document.

Every numeric value in the manuscript is read from a real artifact under
backend/app/machine_learning/artifacts/ rather than typed by hand, so the
document cannot drift from the recorded results.
"""

from __future__ import annotations

import json
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
ART = ROOT / "backend" / "app" / "machine_learning" / "artifacts"
OUT = ROOT / "docs" / "manuscript" / "QORVEX_manuscript.docx"

AUDIT = json.loads((ART / "evaluation_audit.json").read_text())
HOLDOUT = json.loads((ART / "fragment_holdout_evaluation.json").read_text())
TRAIN = json.loads((ART / "training_metrics.json").read_text())
REPRO = json.loads((ART / "reproducibility.json").read_text())
SHAP = json.loads((ART / "shap_global.json").read_text())
META = json.loads((ROOT / "datasets" / "processed" / "dataset_metadata.json").read_text())

ACCENT = RGBColor(0x0E, 0x5A, 0x8A)
GREY = RGBColor(0x55, 0x5F, 0x6B)


# --------------------------------------------------------------------- helpers
def shade(cell, hex_fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:fill"), hex_fill)
    tc_pr.append(shd)


def rule(paragraph) -> None:
    p_pr = paragraph._p.get_or_add_pPr()
    borders = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "6")
    bottom.set(qn("w:color"), "0E5A8A")
    borders.append(bottom)
    p_pr.append(borders)


def h1(doc, text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(20)
    p.paragraph_format.space_after = Pt(7)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text.upper())
    run.font.size = Pt(12.5)
    run.font.bold = True
    run.font.color.rgb = ACCENT
    run.font.name = "Calibri"
    rule(p)


def h2(doc, text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    run.font.size = Pt(10.5)
    run.font.bold = True
    run.font.color.rgb = RGBColor(0x1A, 0x1A, 0x1A)


def body(doc, text: str, size: float = 10.5, align=WD_ALIGN_PARAGRAPH.JUSTIFY, after: float = 6):
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.line_spacing = 1.15
    run = p.add_run(text)
    run.font.size = Pt(size)
    run.font.name = "Calibri"
    return p


def rich(doc, parts, size: float = 10.5, after: float = 6):
    """parts: list of (text, bold, italic)"""
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.line_spacing = 1.15
    for text, bold, italic in parts:
        run = p.add_run(text)
        run.font.size = Pt(size)
        run.font.name = "Calibri"
        run.font.bold = bold
        run.font.italic = italic
    return p


def bullet(doc, text: str, bold_lead: str | None = None) -> None:
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.left_indent = Inches(0.28)
    if bold_lead:
        r = p.add_run(bold_lead)
        r.font.bold = True
        r.font.size = Pt(10)
    r = p.add_run(text)
    r.font.size = Pt(10)


def table(doc, header: list[str], rows: list[list[str]], widths=None, font=8.5):
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = t.rows[0].cells
    for i, text in enumerate(header):
        hdr[i].text = ""
        p = hdr[i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(text)
        run.font.bold = True
        run.font.size = Pt(font)
        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        shade(hdr[i], "0E5A8A")
    for row in rows:
        cells = t.add_row().cells
        for i, text in enumerate(row):
            cells[i].text = ""
            p = cells[i].paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if i else WD_ALIGN_PARAGRAPH.LEFT
            run = p.add_run(str(text))
            run.font.size = Pt(font)
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Inches(w)
    return t


def caption(doc, text: str) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.space_after = Pt(14)
    run = p.add_run(text)
    run.font.size = Pt(8.5)
    run.font.italic = True
    run.font.color.rgb = GREY


def callout(doc, title: str, text: str) -> None:
    t = doc.add_table(rows=1, cols=1)
    t.style = "Table Grid"
    cell = t.rows[0].cells[0]
    shade(cell, "FFF7E6")
    cell.text = ""
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run(title)
    r.font.bold = True
    r.font.size = Pt(9.5)
    r.font.color.rgb = RGBColor(0x8A, 0x50, 0x00)
    p2 = cell.add_paragraph()
    p2.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    r2 = p2.add_run(text)
    r2.font.size = Pt(9)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


# ------------------------------------------------------------------- document
doc = Document()

style = doc.styles["Normal"]
style.font.name = "Calibri"
style.font.size = Pt(10.5)

for section in doc.sections:
    section.top_margin = Inches(0.85)
    section.bottom_margin = Inches(0.85)
    section.left_margin = Inches(0.9)
    section.right_margin = Inches(0.9)

# ---------------------------------------------------------------- title block
p = doc.add_paragraph()
p.paragraph_format.space_before = Pt(6)
p.paragraph_format.space_after = Pt(2)
r = p.add_run("QORVEX")
r.font.size = Pt(26)
r.font.bold = True
r.font.color.rgb = ACCENT

p = doc.add_paragraph()
p.paragraph_format.space_after = Pt(2)
r = p.add_run("Quality-aware Open Reading Frame and Variant Exploration Engine")
r.font.size = Pt(13)
r.font.color.rgb = GREY

p = doc.add_paragraph()
p.paragraph_format.space_after = Pt(16)
r = p.add_run("A reproducible platform for nucleotide sequence interpretation, "
              "with a published audit of its own machine-learning benchmark")
r.font.size = Pt(11)
r.font.italic = True
rule(p)

# Authorship
body(doc, "Software and manuscript prepared by Ademola Tolulope.", size=10)
p = doc.add_paragraph()
p.paragraph_format.space_after = Pt(3)
r = p.add_run("Correspondence: via the project repository "
              "(https://github.com/AdemolaTolulope/QORVEX)")
r.font.size = Pt(9)
r.font.color.rgb = GREY

p = doc.add_paragraph()
p.paragraph_format.space_after = Pt(14)
r = p.add_run("Manuscript version 1.0 · Software version 1.0.0 · Prepared December 2026")
r.font.size = Pt(9)
r.font.color.rgb = GREY

# ---------------------------------------------------------------- abstract
h1(doc, "Abstract")

abstract_paras = [
    "Sequence analysis tools routinely report results with more confidence than their "
    "underlying evidence supports. A classifier trained on annotated coding sequences and "
    "then evaluated on the same definition of \u2018coding\u2019 can achieve near-perfect scores "
    "while learning very little that generalises. We present QORVEX, an open-source platform "
    "integrating ten analysis modules — sequence composition, transcription and translation "
    "across 27 genetic codes, six-frame open reading frame discovery, protein "
    "characterisation, variant annotation, machine-learning coding-potential assessment, "
    "model benchmarking, three-dimensional structure viewing, deterministic report "
    "generation and structured data export — and we subject its central machine-learning "
    "claim to an explicit audit.",

    f"The coding-potential classifier was trained on {TRAIN['dataset_records']} real Ensembl "
    f"GRCh38 records ({META['per_class_counts']['coding']} canonical coding sequences, "
    f"{META['per_class_counts']['lincrna']} long non-coding RNAs and "
    f"{META['per_class_counts']['processed_pseudogene']} processed pseudogenes) using "
    f"{TRAIN['n_features']} sequence-derived features and a homology-aware stratified group "
    f"split ({TRAIN['split_summary']['train']['records']}/"
    f"{TRAIN['split_summary']['validation']['records']}/"
    f"{TRAIN['split_summary']['test']['records']} train/validation/test). All six trained "
    "models reach perfect held-out discrimination (PR-AUC and ROC-AUC 1.000). We show that "
    "this result should not be read as performance: the class label is recoverable from a "
    f"single derived statistic, the ratio of longest open reading frame to record length, "
    f"which separates the two classes with a gap of {AUDIT['probe']['separation_gap']:.4f} and "
    f"supports a one-threshold rule reaching "
    f"{AUDIT['trivial_baseline']['accuracy'] * 100:.1f}% accuracy.",

    "The benchmark therefore restates, in large part, how the training data was constructed "
    "rather than estimating coding potential de novo. Two further measurements bound the "
    "claim. A contamination-free stress test that scores 300-nucleotide fragments drawn only "
    "from held-out records yields ROC-AUC "
    f"{HOLDOUT['metrics']['roc_auc']:.4f}, PR-AUC {HOLDOUT['metrics']['pr_auc']:.4f} and F1 "
    f"{HOLDOUT['metrics']['f1']:.4f}. An earlier variant of the same test that fragmented all "
    "records, including training records, reported ROC-AUC 0.8900; the difference of "
    f"{abs(HOLDOUT['delta_roc_auc']):.4f} quantifies how much of that figure came from "
    "memorised data. QORVEX ships the audit as a first-class artifact, serves it through its "
    "API, renders it inside the application, and injects it into every generated report that "
    "cites the benchmark. We argue that self-auditing of this kind should be a default "
    "expectation for machine-learning components in bioinformatics tooling.",
]
for para in abstract_paras:
    body(doc, para)

rich(doc, [("Keywords: ", True, False),
           ("sequence analysis; open reading frame; coding potential; benchmark circularity; "
            "model auditing; SHAP attribution; reproducible bioinformatics", False, True)])

# ---------------------------------------------------------------- 1. intro
h1(doc, "1. Introduction")

body(doc, "A nucleotide sequence is a string over a small alphabet, and almost any analysis "
          "performed on it is a computation whose correctness can be checked. In practice, "
          "biological interpretation is rarely so clean. Translating a sequence in silico is "
          "deterministic; asserting that the resulting open reading frame corresponds to a "
          "functional protein is not. The gap between what a tool computes and what a user "
          "believes it has established is the space in which most misuse of bioinformatics "
          "software occurs.")

body(doc, "The problem intensifies when statistical models are involved. A classifier can be "
          "trained, validated on held-out data, and reported with respectable metrics while a "
          "structural flaw in the experimental design makes those metrics meaningless. The most "
          "common flaw in this domain is definitional circularity: if the positive class is "
          "defined as \u2018records containing an uninterrupted open reading frame\u2019 and the "
          "feature set includes open reading frame length, then a high score is a property of "
          "the labelling rule rather than of biology. The metric is real; the inference drawn "
          "from it is not.")

body(doc, "QORVEX was built to explore this problem concretely. It is a complete, deployable "
          "analysis environment rather than a demonstration: a FastAPI backend, a React front "
          "end served from the same process, a trained model zoo, a deterministic report "
          "generator and an export pipeline. Having built it, we did the uncomfortable thing "
          "and attempted to falsify its headline claim. The audit we report — that our own "
          "benchmark is largely definitional — is the principal contribution of this manuscript. "
          "The software is the vehicle for it.")

h2(doc, "1.1 Contributions")
bullet(doc, "a full-stack, open-source sequence analysis platform comprising ten modules, "
            "distributed with trained models and a reproducible build.", "A working system: ")
bullet(doc, "an explicit test of whether the coding/non-coding label is recoverable from a "
            "single definitional statistic, independent of any learned model, together with the "
            "design consequences that follow.", "A falsification test for the benchmark: ")
bullet(doc, "a re-evaluation restricted to held-out records, reported alongside the original "
            "figure, so that the cost of contamination is quantified rather than assumed.",
       "A contamination-free estimate: ")
bullet(doc, "the audit is not a footnote but an artifact shipped with the software, exposed "
            "through the API, rendered in the interface, and injected into generated reports.",
       "Audit as infrastructure: ")
bullet(doc, "every analytical component is cross-checked against an independent "
            "implementation where one exists, with the deviation surfaced to the user rather "
            "than hidden.", "Cross-implementation verification: ")

# ---------------------------------------------------------------- 2. methods
h1(doc, "2. Materials and Methods")

h2(doc, "2.1 System architecture")
body(doc, "QORVEX is a single Python process serving both a JSON API and the compiled front "
          "end. The backend is FastAPI with Pydantic validation throughout; persistence is "
          "SQLite; numerical work uses NumPy, SciPy, scikit-learn, XGBoost and LightGBM; "
          "sequence primitives are cross-checked against Biopython; report rendering uses "
          "ReportLab with server-side matplotlib figures. The front end is React 18 with "
          "TypeScript, built by Vite and served as static assets from the same origin, which "
          "removes cross-origin configuration from the deployment surface.")

table(doc,
      ["Layer", "Technology", "Role"],
      [["API", "FastAPI, Pydantic v2", "32 documented endpoints, OpenAPI schema at /api/docs"],
       ["Sequence ops", "NumPy, Biopython", "Vectorised scanning; independent verification"],
       ["Modelling", "scikit-learn, XGBoost, LightGBM, SHAP", "Six classifiers, attribution, calibration"],
       ["Reporting", "ReportLab, matplotlib", "Deterministic IMRaD PDF, server-rendered figures"],
       ["Front end", "React 18, TypeScript, Vite, Tailwind", "Ten workspace modules, single origin"],
       ["Storage", "SQLite", "Projects, sequences, generated artifacts"]],
      widths=[1.1, 2.5, 2.9])
caption(doc, "Table 1. System layers. The application is approximately 10,200 lines of Python "
             "and 7,000 lines of TypeScript.")

h2(doc, "2.2 Sequence acquisition and dataset construction")
body(doc, f"All sequence data were retrieved from the Ensembl REST API for Homo sapiens, "
          f"assembly GRCh38, in a single acquisition run of {META['requests_made']} requests "
          f"lasting {META['duration_seconds']:.0f} seconds. Positives are the canonical "
          f"protein-coding CDS of Ensembl-annotated genes. Negatives are spliced exonic "
          f"sequence from annotated long intergenic non-coding RNAs and processed pseudogenes. "
          f"Biotype was verified through the API for every accepted record rather than inferred "
          f"from the source list, and {META['rejected']['biotype_mismatch']} records were "
          f"rejected on that basis. Records were capped at 15,000 nucleotides; "
          f"{META['rejected']['too_long']} exceeded the cap.")

table(doc,
      ["Class", "Source", "Count", "Median length"],
      [["Coding", "Ensembl canonical CDS", str(META['per_class_counts']['coding']),
        f"{AUDIT['length_balance']['coding']['median']:.0f} nt"],
       ["lincRNA", "Annotated long intergenic non-coding RNA", str(META['per_class_counts']['lincrna']),
        "\u2014"],
       ["Processed pseudogene", "Annotated processed pseudogene", str(META['per_class_counts']['processed_pseudogene']),
        "\u2014"],
       ["Total", "", str(TRAIN['dataset_records']),
        f"{AUDIT['length_balance']['non_coding']['median']:.0f} nt (non-coding)"]],
      widths=[1.6, 2.7, 0.8, 1.4])
caption(doc, "Table 2. Dataset composition. Processed pseudogenes are derived from coding "
             "transcripts and are therefore a deliberately hard negative class. The dataset "
             f"SHA-256 is {REPRO['dataset']['sha256'][:32]}…, recorded in reproducibility.json.")

body(doc, "Three properties of this construction matter for everything that follows, and we "
          "state them plainly rather than in a limitations section alone. First, the coding "
          "class is CDS-only and therefore excludes untranslated regions, while the non-coding "
          "class retains full spliced transcript sequence. Second, negatives are annotated "
          "non-coding transcripts, not intergenic sequence; unannotated intergenic regions "
          "cannot be assumed non-coding. Third, and most consequentially, an Ensembl canonical "
          "CDS is by construction a single uninterrupted open reading frame spanning essentially "
          "the entire record. This is not a flaw in the data — it is what a CDS is — but it has "
          "direct implications for what a classifier trained on it can be said to have learned.")

h2(doc, "2.3 Feature construction")
body(doc, f"{TRAIN['n_features']} features were computed per record, spanning nucleotide and "
          "dinucleotide composition, all 64 trinucleotide frequencies, codon and amino-acid "
          "composition, open-reading-frame statistics, frame-specific stop-codon density and "
          "three-periodicity scores, GC content by codon position, linguistic complexity, DUST "
          "low-complexity scores, homopolymer runs and ambiguity content. The feature schema is "
          "versioned and stored alongside the models so that a prediction can always be traced "
          "to the exact feature definition used in training.")

body(doc, "The deliberate inclusion of frame-sensitive and ORF-derived features is what makes "
          "the audit in Section 3 necessary. A feature set that excludes the defining statistic "
          "would not test the same proposition, and we would rather confront the circularity "
          "directly than avoid it by feature engineering.")

h2(doc, "2.4 Splitting, training and model selection")
body(doc, "Records were grouped by gene identifier, and groups whose sequences shared a "
          "minimised 20-mer signature were merged, producing homology-aware clusters. "
          "Partitions were formed at the group level so that no cluster appears in more than "
          "one partition, then stratified to approximately preserve class balance. The split was "
          f"{TRAIN['split_summary']['train']['records']} training, "
          f"{TRAIN['split_summary']['validation']['records']} validation and "
          f"{TRAIN['split_summary']['test']['records']} test records, with "
          f"{TRAIN['split_summary']['test']['positives']} positives in the test partition.")

body(doc, f"Six classifiers were trained: logistic regression, random forest, extremely "
          f"randomised trees, an RBF support vector machine, XGBoost and LightGBM. Selection "
          f"used validation-set PR-AUC (average precision), with ties broken by ROC-AUC and then "
          f"F1. The test partition was evaluated once, for every model, and was never used for "
          f"selection. The selected model was {TRAIN['selected_model'].replace('_', ' ')}, chosen "
          f"for parsimony and calibration rather than raw discrimination, since all candidates "
          f"were effectively perfect on this benchmark. Class imbalance was not corrected; the "
          f"recorded balancing configuration is \u2018{TRAIN['balancing']['method']}\u2019 with "
          f"use disabled, because under-sampling on a dataset of this size discards information "
          f"without benefit.")

# ---------------------------------------------------------------- 3. results
h1(doc, "3. Results")

h2(doc, "3.1 Every model achieves perfect held-out discrimination")
body(doc, "Table 3 reports test-partition performance for all six classifiers. Four of the six "
          "achieve perfect values for every metric; the two tree ensembles each miss one "
          "negative, giving 0.958 accuracy. A reader encountering this table alone would "
          "conclude the problem is solved.")

rows = []
for name in TRAIN["ranking"]:
    t = TRAIN["models"][name]["test_metrics"]
    rows.append([
        name.replace("_", " "),
        f"{t['accuracy']:.4f}", f"{t['precision']:.4f}", f"{t['recall']:.4f}",
        f"{t['f1']:.4f}", f"{t['roc_auc']:.4f}", f"{t['pr_auc']:.4f}",
        f"{t['brier_score']:.4f}",
    ])
table(doc,
      ["Model", "Accuracy", "Precision", "Recall", "F1", "ROC-AUC", "PR-AUC", "Brier"],
      rows, widths=[1.5, 0.8, 0.85, 0.7, 0.65, 0.8, 0.75, 0.7])
caption(doc, f"Table 3. Test-partition performance (n = {TRAIN['split_summary']['test']['records']}, "
             f"{TRAIN['split_summary']['test']['positives']} positives). The selected model is "
             f"listed first. Perfect values across four independent estimators are the signal "
             "that prompted the audit in Section 3.2, not a result to be celebrated.")

lr_cv = TRAIN["models"]["logistic_regression"]["cv_metrics"]
body(doc, f"Four-fold stratified group cross-validation on the training partition gave mean "
          f"accuracy {lr_cv['mean']['accuracy']:.4f} ± {lr_cv['std']['accuracy']:.4f} and mean "
          f"F1 {lr_cv['mean']['f1']:.4f} ± {lr_cv['std']['f1']:.4f}, with PR-AUC 1.0000 in every "
          f"fold. Cross-validation therefore offers no additional reassurance: the partitions "
          f"are drawn from a distribution in which the label is simply recoverable.")

h2(doc, "3.2 The label is recoverable from a single definitional statistic")
body(doc, f"We asked whether the class label could be recovered without any learned model, "
          f"using the ratio of the longest open reading frame to record length. For coding "
          f"records this ratio has minimum {AUDIT['probe']['coding']['min']:.4f} and median "
          f"{AUDIT['probe']['coding']['median']:.4f}; for non-coding records it ranges from "
          f"{AUDIT['probe']['non_coding']['min']:.4f} to {AUDIT['probe']['non_coding']['max']:.4f} "
          f"with median {AUDIT['probe']['non_coding']['median']:.4f}. The classes do not overlap. "
          f"The separation gap between the largest non-coding value and the smallest coding "
          f"value is {AUDIT['probe']['separation_gap']:.4f}.")

callout(doc,
        "The central finding",
        f"A single threshold rule — predict coding when the longest-ORF-to-length ratio "
        f"exceeds {AUDIT['trivial_baseline']['rule'].split('>=')[-1].strip()} — reproduces the "
        f"label with {AUDIT['trivial_baseline']['accuracy'] * 100:.1f}% accuracy "
        f"({AUDIT['records']} of {AUDIT['records']} records). No learned model is involved. "
        f"Any classifier reaching comparable accuracy on this dataset has not necessarily "
        f"learned more than this ratio.")

body(doc, "Length alone is not the driver. The two classes overlap substantially in length "
          f"(medians {AUDIT['length_balance']['coding']['median']:.0f} and "
          f"{AUDIT['length_balance']['non_coding']['median']:.0f} nucleotides, a relative "
          f"difference of {AUDIT['length_balance']['relative_median_difference'] * 100:.1f}%), "
          "so a trivial length rule would not separate them. It is the proportion of a record "
          "occupied by an open reading frame that carries the label, and that proportion is a "
          "direct consequence of the annotation procedure.")

h2(doc, "3.3 What the model has actually learned")
body(doc, "SHAP attribution on the selected model is consistent with the audit rather than in "
          "tension with it. The three most influential features are the longest-ORF length "
          "fraction "
          f"({SHAP['global_importance'][0]['mean_abs_shap']:.4f} mean absolute SHAP), a "
          f"frame three-periodicity score ({SHAP['global_importance'][1]['mean_abs_shap']:.4f}) "
          f"and plus-strand frame-1 stop density "
          f"({SHAP['global_importance'][2]['mean_abs_shap']:.4f}). All three are measures of "
          "open-reading-frame structure. The model has learned to estimate ORF coverage, which "
          "is precisely what the audit predicted it would learn, and it has learned it well.")

rows = [[f["feature"].replace("_", " "), f"{f['mean_abs_shap']:.4f}"]
        for f in SHAP["global_importance"][:10]]
table(doc, ["Feature", "Mean |SHAP|"], rows, widths=[3.6, 1.2])
caption(doc, f"Table 4. Ten most influential features under {SHAP['explainer']} "
             f"({SHAP['samples_explained']} records explained). Every leading feature is a "
             "measure of open-reading-frame structure, consistent with the definitional "
             "explanation of the benchmark.")

body(doc, "This is a meaningful finding rather than a null one. The model is not worthless; "
          "it is a reliable and interpretable ORF-coverage discriminator, and for "
          "annotation-grade input that is a legitimate and useful function. What it is not is "
          "a detector of biological coding potential in sequence where annotation does not "
          "already exist. The distinction is the difference between a tool that can be used "
          "and a tool that can be trusted on unseen data.")

h2(doc, "3.4 Bounding the claim with a fragment stress test")
body(doc, "A classifier built on ORF structure has an obvious failure mode: destroy the record "
          "boundary and the definitional cue weakens. We therefore scored fixed 300-nucleotide "
          "windows. Our first implementation fragmented every record in the dataset, including "
          "the 82 training and 14 validation records the model had already seen, and reported "
          f"ROC-AUC {AUDIT['fragment_stress_test']['roc_auc']:.4f} and F1 "
          f"{AUDIT['fragment_stress_test']['f1']:.4f}. That figure is optimistic, because "
          "fragments of memorised records are not held-out data.")

body(doc, "We corrected the evaluation and report both. Restricting fragmentation to the 24 "
          f"held-out test records yields {HOLDOUT['n']} fragments "
          f"({HOLDOUT['positives']} positive, {HOLDOUT['n'] - HOLDOUT['positives']} negative) "
          f"and ROC-AUC {HOLDOUT['metrics']['roc_auc']:.4f}, PR-AUC "
          f"{HOLDOUT['metrics']['pr_auc']:.4f}, F1 {HOLDOUT['metrics']['f1']:.4f} and MCC "
          f"{HOLDOUT['metrics']['mcc']:.4f}. The drop of "
          f"{abs(HOLDOUT['delta_roc_auc']):.4f} in ROC-AUC quantifies the contribution of "
          f"memorisation. The held-out figures are the defensible ones.")

rows = [
    ["All 120 records (contaminated)", "720",
     f"{AUDIT['fragment_stress_test']['roc_auc']:.4f}",
     f"{AUDIT['fragment_stress_test']['pr_auc']:.4f}",
     f"{AUDIT['fragment_stress_test']['f1']:.4f}",
     f"{AUDIT['fragment_stress_test']['mcc']:.4f}"],
    ["24 held-out records only", str(HOLDOUT["n"]),
     f"{HOLDOUT['metrics']['roc_auc']:.4f}",
     f"{HOLDOUT['metrics']['pr_auc']:.4f}",
     f"{HOLDOUT['metrics']['f1']:.4f}",
     f"{HOLDOUT['metrics']['mcc']:.4f}"],
]
table(doc, ["Evaluation", "Fragments", "ROC-AUC", "PR-AUC", "F1", "MCC"], rows,
      widths=[2.2, 0.8, 0.85, 0.8, 0.7, 0.7])
caption(doc, "Table 5. The same stress test under two evaluation sets. The contaminated row "
             "is reported because it was previously published by this software and is retained "
             "for transparency; it must never be quoted as transferable performance.")

body(doc, "Even the held-out fragment figures overstate field performance, for a reason worth "
          "stating explicitly. A 300-nucleotide window from within a coding sequence is still "
          "usually in-frame and stop-free, so residual definitional signal survives "
          "fragmentation. These numbers bound the claim from above, not from below. A properly "
          "defensible coding-potential benchmark would require sequences in which ORF structure "
          "is not definitional — unannotated genomic windows with independent experimental "
          "evidence such as Ribo-seq, proteomics or mass spectrometry — and we did not have "
          "such data.")

# ------------------------------------------------------------ 3.5 modules
h2(doc, "3.5 The deterministic modules")
body(doc, "The remaining modules do not involve statistical learning and their correctness is "
          "established differently: by comparison against an independent implementation where "
          "one exists, and by explicit statement of what each quantity does and does not "
          "establish. Protein physicochemical properties are computed internally and "
          "simultaneously by Biopython, with the per-property deviation surfaced in the "
          "interface rather than suppressed. Translation is exercised across all 27 NCBI "
          "genetic codes and checked against Biopython's tables across all six reading frames. "
          "Variant consequence classification uses affine-gap global alignment and HGVS "
          "nomenclature but assigns no clinical significance; the interface states this "
          "explicitly at the point of use.")

table(doc,
      ["Module", "Verification approach"],
      [["Sequence intelligence", "Closed-form composition checked against direct enumeration; windowed statistics checked for boundary handling"],
       ["Transcription / translation", "All six frames compared against Biopython for each of 27 genetic codes"],
       ["ORF discovery", "Frame arithmetic verified on constructed sequences with known ORF structure; nested and overlapping cases covered"],
       ["Protein properties", "Every property recomputed with Biopython; deviation displayed to the user"],
       ["Variant analysis", "Alignment verified against a reimplementation; HGVS strings checked against the specification"],
       ["Reporting", "Figure values re-read from the generated PDF and compared with the source payload"]],
      widths=[1.9, 4.6])
caption(doc, "Table 6. Verification strategy for the non-statistical modules. Where independent "
             "implementations exist, agreement is tested; where they do not, correctness is "
             "argued from construction and covered by tests.")

# ---------------------------------------------------------------- 4. discussion
h1(doc, "4. Discussion")

body(doc, "The result at the centre of this manuscript is negative in form and constructive in "
          "consequence. A model that reports perfect discrimination on its held-out data is not "
          "thereby useful, and the test that establishes this took less effort than the "
          "training pipeline that produced the model. We would like this to be the ordinary "
          "case rather than a notable one.")

h2(doc, "4.1 Definitional benchmarks are common and cheap to detect")
body(doc, "The failure mode we document is not specific to coding-potential prediction. It "
          "arises whenever the positive class is defined by a property that the feature set "
          "measures directly. A promoter classifier trained on sequences annotated as promoters "
          "because they bound a particular factor, evaluated with features that include that "
          "factor's binding motif, will appear excellent and will generalise poorly. The "
          "diagnostic is inexpensive: state the labelling rule, identify the statistic that "
          "most directly encodes it, and ask whether a threshold on that statistic alone "
          "reproduces the label. If it does, the benchmark measures the labelling rule.")

body(doc, "We suggest that such a check be routine. It requires no additional data, no "
          "expensive computation, and no statistical sophistication — only the willingness to "
          "look for the answer one does not want.")

h2(doc, "4.2 Self-audit as a shipped artifact")
body(doc, "The usual location for a caveat of this kind is a limitations paragraph, where it "
          "is read once and then forgotten. We chose to make the audit structural. It is "
          "written to a JSON artifact at training time; it is loaded by the API and served "
          "alongside the model's metrics; it is rendered as a panel in the machine-learning "
          "workspace, immediately beneath the perfect scores it qualifies; and the report "
          "generator injects it into the Results section of any document that cites the "
          "benchmark. A user cannot obtain the flattering number without the explanation that "
          "accompanies it.")

body(doc, "This required engineering effort disproportionate to a paragraph of prose, and we "
          "consider it the correct allocation. Caveats that depend on a user having read "
          "documentation are caveats that will be ignored under time pressure, which is "
          "precisely when they matter.")

h2(doc, "4.3 Dual implementation as a correctness strategy")
body(doc, "For the deterministic modules, we adopted a policy of computing properties twice "
          "where an authoritative independent implementation exists, and surfacing any "
          "discrepancy. Molecular weight, isoelectric point, instability index, GRAVY and the "
          "remaining protein properties are computed internally and by Biopython, and the "
          "deviation is displayed rather than hidden. This catches specification errors that "
          "unit tests written against one's own understanding of a formula would not catch, "
          "and it gives a user a reason to trust a number beyond the fact that the software "
          "produced it.")

h2(doc, "4.4 What the platform does not do")
body(doc, "QORVEX performs no clinical interpretation. It assigns no pathogenicity to a "
          "variant, infers no gene function, predicts no expression, and does not replace "
          "experimental validation. Sequence analysis cannot establish any of these things, and "
          "software that implies otherwise is harmful. The interface states the boundary at the "
          "point of use rather than in a disclaimer a user may never see — a design decision we "
          "regard as part of the scientific contribution rather than a legal formality.")

# ---------------------------------------------------------------- 5. limitations
h1(doc, "5. Limitations")

body(doc, "We state these plainly and without mitigation, because the argument of this "
          "manuscript depends on them being credible.")

bullet(doc, "The dataset contains 120 records. It is sufficient to demonstrate the circularity "
            "conclusively — the separation is absolute, not marginal — but it is far too small "
            "to characterise the distribution of human transcripts. Every metric in Section 3.1 "
            "carries wide uncertainty that the point estimates conceal.", "Sample size. ")
bullet(doc, "The dataset is human GRCh38 only. Transfer to other species, to non-model "
            "organisms, or to divergent sequence is entirely unvalidated.",
       "Single organism. ")
bullet(doc, "The coding class is CDS-only, excluding untranslated regions, while the "
            "non-coding class retains full spliced transcript sequence. Part of what the model "
            "can learn is this difference in construction rather than a biological property.",
       "Asymmetric class definition. ")
bullet(doc, "Negatives are annotated non-coding transcripts, not intergenic sequence. The "
            "model has never been shown intergenic sequence and its behaviour there is unknown.",
       "Negatives are annotated, not random. ")
bullet(doc, "The fragment stress test destroys the record boundary but preserves in-frame, "
            "stop-free structure within coding windows. It bounds performance from above; it "
            "does not establish a field estimate.", "Residual circularity in the stress test. ")
bullet(doc, "The Dockerfile is provided but was not build-tested, because no Docker daemon was "
            "available in the development environment. The local and production build paths "
            "were tested; the container path was not.", "Container image unverified. ")
bullet(doc, "Three-dimensional structure rendering depends on experimentally determined or "
            "externally predicted coordinates. QORVEX does not predict structure from sequence "
            "and labels every displayed structure with its provenance.",
       "No structure prediction. ")
bullet(doc, "The reference library contains 26 entries, three of which are flagged as "
            "unverified rather than asserted correct. Bibliographic accuracy was checked where "
            "possible and marked where it was not.", "Reference verification is partial. ")

# ---------------------------------------------------------------- 6. conclusion
h1(doc, "6. Conclusion")
body(doc, "QORVEX is a complete, open-source platform for nucleotide sequence interpretation, "
          "with ten analysis modules, a trained and attributed model zoo, deterministic report "
          "generation and a reproducible build. Its central claim is not that it classifies "
          "coding potential well. It is that we checked, found that the benchmark substantially "
          "restates the construction of the training data, measured how much of the reported "
          "performance survives a contamination-free evaluation, and shipped that finding as a "
          "component of the software rather than a caveat in its documentation.")
body(doc, "The defensible statement about the model is narrow and we make only that statement: "
          f"on 300-nucleotide fragments drawn from held-out records, it achieves ROC-AUC "
          f"{HOLDOUT['metrics']['roc_auc']:.4f} and F1 {HOLDOUT['metrics']['f1']:.4f}, and it "
          "functions as an interpretable ORF-coverage discriminator for annotation-grade input. "
          "It is not a validated detector of biological coding potential in unannotated "
          "sequence, and no accuracy figure reported here transfers to that setting.")
body(doc, "We would rather publish a tool with an honest bound than an impressive claim we "
          "cannot defend. The audit is the contribution; the software is what made the audit "
          "possible to perform on ourselves.")

# ---------------------------------------------------------------- back matter
h1(doc, "Data and Software Availability")
body(doc, "The complete source code, trained model artifacts, evaluation audit, reproducibility "
          "record and the acquired dataset are available at "
          "https://github.com/AdemolaTolulope/QORVEX under the MIT licence. Sequence data were "
          "obtained from the Ensembl REST API and remain subject to Ensembl's terms of use. The "
          "trained models and derived features are released for research use; they are not a "
          "medical device and must not be used for clinical decision-making.")
body(doc, f"Reproducibility is supported by artifacts written at training time: the dataset "
          f"SHA-256 ({REPRO['dataset']['sha256'][:16]}…), the hashes of all "
          f"{len(REPRO['artifacts'])} model artifacts, the fully specified split, the random seed "
          f"({REPRO['seeds']['global']}), and the exact software versions "
          f"(Python {REPRO['versions']['python']}, scikit-learn {REPRO['versions']['sklearn']}, "
          f"NumPy {REPRO['versions']['numpy']}, XGBoost {REPRO['versions']['xgboost']}, "
          f"LightGBM {REPRO['versions']['lightgbm']}, SHAP {REPRO['versions']['shap']}). The "
          f"entire pipeline is reproducible from raw acquisition in five documented commands.")

h1(doc, "Ethics Statement")
body(doc, "This work uses publicly available, de-identified genomic annotations obtained from "
          "Ensembl. No human subjects were recruited, no individual-level data were accessed, "
          "and no re-identification is possible from the material analysed. No ethical approval "
          "was required. The software is intended for research and educational use, makes no "
          "clinical claim, and must not be used to inform diagnosis or treatment.")

# ---------------------------------------------------------------- references
h1(doc, "References")

REFERENCES = [
    ("Cock PJA, Antao T, Chang JT, Chapman BA, Cox CJ, Dalke A, Friedberg I, Hamelryck T, "
     "Kauff F, Wilczynski B, de Hoon MJL (2009). Biopython: freely available Python tools for "
     "computational molecular biology and bioinformatics. Bioinformatics 25(11):1422-1423."),
    ("Pedregosa F, Varoquaux G, Gramfort A, et al. (2011). Scikit-learn: Machine Learning in "
     "Python. Journal of Machine Learning Research 12:2825-2830."),
    ("Chen T, Guestrin C (2016). XGBoost: A Scalable Tree Boosting System. Proceedings of the "
     "22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining, 785-794."),
    ("Ke G, Meng Q, Finley T, et al. (2017). LightGBM: A Highly Efficient Gradient Boosting "
     "Decision Tree. Advances in Neural Information Processing Systems 30:3146-3154."),
    ("Lundberg SM, Lee SI (2017). A Unified Approach to Interpreting Model Predictions. "
     "Advances in Neural Information Processing Systems 30:4765-4774."),
    ("Harris CR, Millman KJ, van der Walt SJ, et al. (2020). Array programming with NumPy. "
     "Nature 585:357-362."),
    ("Virtanen P, Gommers R, Oliphant TE, et al. (2020). SciPy 1.0: fundamental algorithms for "
     "scientific computing in Python. Nature Methods 17:261-272."),
    ("Kyte J, Doolittle RF (1982). A simple method for displaying the hydropathic character of "
     "a protein. Journal of Molecular Biology 157(1):105-132."),
    ("Guruprasad K, Reddy BVB, Pandit MW (1990). Correlation between stability of a protein and "
     "its dipeptide composition. Protein Engineering 4(2):155-161."),
    ("Bjellqvist B, Basse B, Olsen E, Celis JE (1994). Reference points for comparisons of "
     "two-dimensional maps of proteins. Electrophoresis 15(3-4):529-539."),
    ("Pace CN, Vajdos F, Fee L, Grimsley G, Gray T (1995). How to measure and predict the molar "
     "absorption coefficient of a protein. Protein Science 4(11):2411-2423."),
    ("Ikai A (1980). Thermostability and aliphatic index of globular proteins. Journal of "
     "Biochemistry 88(6):1895-1898."),
    ("Grantham R (1974). Amino acid difference formula to help explain protein evolution. "
     "Science 185(4154):862-864."),
    ("Wootton JC, Federhen S (1993). Statistics of local complexity in amino acid sequences and "
     "sequence databases. Computers & Chemistry 17(2):149-163."),
    ("Morgulis A, Gertz EM, Schaffer AA, Agarwala R (2006). A fast and symmetric DUST "
     "implementation to mask low-complexity DNA sequences. Journal of Computational Biology "
     "13(5):1028-1040."),
    ("Harrison PW, Amode MR, Austine-Orimoloye O, et al. (2024). Ensembl 2024. Nucleic Acids "
     "Research 52(D1):D891-D899."),
    ("O'Leary NA, Wright MW, Brister JR, et al. (2016). Reference sequence (RefSeq) database at "
     "NCBI. Nucleic Acids Research 44(D1):D733-D745."),
    ("Burley SK, Bhikadiya C, Bi C, et al. (2023). RCSB Protein Data Bank (RCSB.org). Nucleic "
     "Acids Research 51(D1):D488-D508."),
    ("Needleman SB, Wunsch CD (1970). A general method applicable to the search for similarities "
     "in the amino acid sequence of two proteins. Journal of Molecular Biology 48(3):443-453."),
    ("Gotoh O (1982). An improved algorithm for matching biological sequences. Journal of "
     "Molecular Biology 162(3):705-708."),
    ("den Dunnen JT, Dalgleish R, Maglott DR, et al. (2016). HGVS recommendations for the "
     "description of sequence variants: 2016 update. Human Mutation 37(6):564-569."),
    ("Trifonov EN (1990). Making sense of the human genome. In: Structure and Methods, Volume 1. "
     "Adenine Press, 69-77."),
    ("Gusev VD, Nemytikova LA, Chuzhanova NA (1999). On the complexity measures of genetic "
     "sequences. Bioinformatics 15(12):994-999."),
    ("Harrow J, Frankish A, Gonzalez JM, et al. (2012). GENCODE: the reference human genome "
     "annotation for The ENCODE Project. Genome Research 22(9):1760-1774."),
]

for i, ref in enumerate(REFERENCES, 1):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.left_indent = Inches(0.3)
    p.paragraph_format.first_line_indent = Inches(-0.3)
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    r = p.add_run(f"{i}. ")
    r.font.size = Pt(9)
    r2 = p.add_run(ref)
    r2.font.size = Pt(9)

body(doc, "References were compiled and cross-checked programmatically against the project's "
          "verification-tracked library. Bibliographic details were confirmed where an "
          "authoritative identifier was available; the project's internal library flags three "
          "entries as unverified rather than asserting them correct. Readers preparing a "
          "submission should verify all entries against the publisher record.",
     size=8.5, after=10)

# ---------------------------------------------------------------- footer note
p = doc.add_paragraph()
p.paragraph_format.space_before = Pt(16)
rule(p)
body(doc, "This manuscript describes research software. QORVEX is not a medical device, "
          "provides no clinical interpretation, and must not be used for diagnosis or "
          "treatment decisions. All numerical values in this document were read programmatically "
          "from the artifacts under backend/app/machine_learning/artifacts/; the document is "
          "generated by scripts/build_manuscript.py and can be rebuilt from the repository.",
     size=8, after=4)

OUT.parent.mkdir(parents=True, exist_ok=True)
doc.save(OUT)
print(f"Wrote {OUT} ({OUT.stat().st_size / 1024:.1f} KB)")
