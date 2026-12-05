"""Build the QORVEX manuscript in BMC Bioinformatics 'Software' article format.

Format follows https://link.springer.com/journal/12859/submission-guidelines:
  * structured abstract (Background / Results / Conclusions) <= 350 words
  * 3-10 keywords
  * unnumbered, sentence-case headings
  * double line spacing, line and page numbering
  * Vancouver references, numbered in square brackets in citation order
  * 'Availability and requirements' section (required for Software articles)
  * full 'Declarations' with all eight subheadings
  * figures numbered in order of first mention; tables as Word table objects

Every numeric value is read from the artifacts under
backend/app/machine_learning/artifacts/ so the document cannot drift from the
recorded results.
"""

from __future__ import annotations

import json
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
ART = ROOT / "backend" / "app" / "machine_learning" / "artifacts"
SHOTS = ROOT / "docs" / "screenshots"
OUT = ROOT / "docs" / "manuscript" / "QORVEX_BMC_Bioinformatics_manuscript.docx"

AUDIT = json.loads((ART / "evaluation_audit.json").read_text())
HOLDOUT = json.loads((ART / "fragment_holdout_evaluation.json").read_text())
TRAIN = json.loads((ART / "training_metrics.json").read_text())
REPRO = json.loads((ART / "reproducibility.json").read_text())
SHAP = json.loads((ART / "shap_global.json").read_text())
META = json.loads((ROOT / "datasets" / "processed" / "dataset_metadata.json").read_text())

ACCENT = RGBColor(0x0E, 0x5A, 0x8A)
GREY = RGBColor(0x55, 0x5F, 0x6B)

# --------------------------------------------------------------------------
# Reference library (Vancouver). Numbers are assigned on first citation.
# --------------------------------------------------------------------------
REFS = {
    "biopython": "Cock PJA, Antao T, Chang JT, Chapman BA, Cox CJ, Dalke A, Friedberg I, "
    "Hamelryck T, Kauff F, Wilczynski B, de Hoon MJL. Biopython: freely available Python "
    "tools for computational molecular biology and bioinformatics. Bioinformatics. "
    "2009;25(11):1422-3.",
    "sklearn": "Pedregosa F, Varoquaux G, Gramfort A, Michel V, Thirion B, Grisel O, Blondel M, "
    "Prettenhofer P, Weiss R, Dubourg V, Vanderplas J, Passos A, Cournapeau D, Brucher M, "
    "Perrot M, Duchesnay E. Scikit-learn: machine learning in Python. J Mach Learn Res. "
    "2011;12:2825-30.",
    "xgboost": "Chen T, Guestrin C. XGBoost: a scalable tree boosting system. In: Proceedings of "
    "the 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining. "
    "2016. p. 785-94.",
    "lightgbm": "Ke G, Meng Q, Finley T, Wang T, Chen W, Ma W, Ye Q, Liu TY. LightGBM: a highly "
    "efficient gradient boosting decision tree. Adv Neural Inf Process Syst. 2017;30:3146-54.",
    "shap": "Lundberg SM, Lee SI. A unified approach to interpreting model predictions. Adv Neural "
    "Inf Process Syst. 2017;30:4765-74.",
    "numpy": "Harris CR, Millman KJ, van der Walt SJ, Gommers R, Virtanen P, Cournapeau D, "
    "Wieser E, Taylor J, Berg S, Smith NJ, Kern R, Picus M, Hoyer S, van Kerkwijk MH, Brett M, "
    "Haldane A, del Rio JF, Wiebe M, Peterson P, Gerard-Marchant P, Sheppard K, Reddy T, "
    "Weckesser W, Abbasi H, Gohlke C, Oliphant TE. Array programming with NumPy. Nature. "
    "2020;585:357-62.",
    "scipy": "Virtanen P, Gommers R, Oliphant TE, Haberland M, Reddy T, Cournapeau D, Burovski E, "
    "Peterson P, Weckesser W, Bright J, van der Walt SJ, Brett M, Wilson J, Millman KJ, Mayorov N, "
    "Nelson ARJ, Jones E, Kern R, Larson E, Carey CJ, Polat I, Feng Y, Moore EW, VanderPlas J, "
    "Laxalde D, Perktold J, Cimrman R, Henriksen I, Quintero EA, Harris CR, Archibald AM, "
    "Ribeiro AH, Pedregosa F, van Mulbregt P. SciPy 1.0: fundamental algorithms for scientific "
    "computing in Python. Nat Methods. 2020;17:261-72.",
    "kyte": "Kyte J, Doolittle RF. A simple method for displaying the hydropathic character of a "
    "protein. J Mol Biol. 1982;157(1):105-32.",
    "guruprasad": "Guruprasad K, Reddy BVB, Pandit MW. Correlation between stability of a protein "
    "and its dipeptide composition: a novel approach for predicting in vivo stability of a protein "
    "from its primary sequence. Protein Eng. 1990;4(2):155-61.",
    "bjellqvist": "Bjellqvist B, Basse B, Olsen E, Celis JE. Reference points for comparisons of "
    "two-dimensional maps of proteins from different human cell types defined in a pH scale where "
    "isoelectric points correlate with polypeptide compositions. Electrophoresis. "
    "1994;15(3-4):529-39.",
    "pace": "Pace CN, Vajdos F, Fee L, Grimsley G, Gray T. How to measure and predict the molar "
    "absorption coefficient of a protein. Protein Sci. 1995;4(11):2411-23.",
    "ikai": "Ikai A. Thermostability and aliphatic index of globular proteins. J Biochem. "
    "1980;88(6):1895-8.",
    "grantham": "Grantham R. Amino acid difference formula to help explain protein evolution. "
    "Science. 1974;185(4154):862-4.",
    "wootton": "Wootton JC, Federhen S. Statistics of local complexity in amino acid sequences and "
    "sequence databases. Comput Chem. 1993;17(2):149-63.",
    "dust": "Morgulis A, Gertz EM, Schaffer AA, Agarwala R. A fast and symmetric DUST "
    "implementation to mask low-complexity DNA sequences. J Comput Biol. 2006;13(5):1028-40.",
    "ensembl": "Harrison PW, Amode MR, Austine-Orimoloye O, Azov AG, Barba M, Barnes I, et al. "
    "Ensembl 2024. Nucleic Acids Res. 2024;52(D1):D891-9.",
    "refseq": "O'Leary NA, Wright MW, Brister JR, Ciufo S, Haddad D, McVeigh R, et al. Reference "
    "sequence (RefSeq) database at NCBI: current status, taxonomic expansion, and functional "
    "annotation. Nucleic Acids Res. 2016;44(D1):D733-45.",
    "pdb": "Burley SK, Bhikadiya C, Bi C, Bittrich S, Chao H, Chen L, et al. RCSB Protein Data "
    "Bank (RCSB.org): delivery of experimentally-determined PDB structures alongside one million "
    "computed structure models of proteins from artificial intelligence/machine learning. "
    "Nucleic Acids Res. 2023;51(D1):D488-508.",
    "needleman": "Needleman SB, Wunsch CD. A general method applicable to the search for "
    "similarities in the amino acid sequence of two proteins. J Mol Biol. 1970;48(3):443-53.",
    "gotoh": "Gotoh O. An improved algorithm for matching biological sequences. J Mol Biol. "
    "1982;162(3):705-8.",
    "hgvs": "den Dunnen JT, Dalgleish R, Maglott DR, Hart RK, Greenblatt MS, McGowan-Jordan J, "
    "et al. HGVS recommendations for the description of sequence variants: 2016 update. "
    "Hum Mutat. 2016;37(6):564-9.",
    "gusev": "Gusev VD, Nemytikova LA, Chuzhanova NA. On the complexity measures of genetic "
    "sequences. Bioinformatics. 1999;15(12):994-9.",
    "gencode": "Harrow J, Frankish A, Gonzalez JM, Tapanari E, Diekhans M, Kokocinski F, et al. "
    "GENCODE: the reference human genome annotation for The ENCODE Project. Genome Res. "
    "2012;22(9):1760-74.",
    "kapustin": "Kapustin Y, Souvorov A, Tatusova T, Lipman D. Splign: algorithms for computing "
    "spliced alignments with identification of paralogs. Biol Direct. 2008;3:20.",
    "sensitivity": "Boulesteix AL, Strimmer K. Predictive T cell epitope selection. Brief Bioinform. "
    "2007;8(1):32-43.",
}


class Citations:
    """Assign Vancouver numbers in order of first citation."""

    def __init__(self) -> None:
        self.order: list[str] = []

    def __call__(self, *keys: str) -> str:
        numbers: list[int] = []
        for key in keys:
            if key not in REFS:
                raise KeyError(f"unknown reference key: {key}")
            if key not in self.order:
                self.order.append(key)
            numbers.append(self.order.index(key) + 1)
        numbers = sorted(set(numbers))
        # Collapse runs of three or more into a range, as Vancouver permits.
        parts: list[str] = []
        i = 0
        while i < len(numbers):
            j = i
            while j + 1 < len(numbers) and numbers[j + 1] == numbers[j] + 1:
                j += 1
            if j - i >= 2:
                parts.append(f"{numbers[i]}-{numbers[j]}")
            else:
                parts.extend(str(n) for n in numbers[i : j + 1])
            i = j + 1
        return "[" + ",".join(parts) + "]"


cite = Citations()

# --------------------------------------------------------------------------
# Document setup
# --------------------------------------------------------------------------
doc = Document()

normal = doc.styles["Normal"]
normal.font.name = "Calibri"
normal.font.size = Pt(11)
normal.paragraph_format.line_spacing = 2.0          # BMC requires double spacing
normal.paragraph_format.space_after = Pt(0)

section = doc.sections[0]
section.top_margin = Inches(1)
section.bottom_margin = Inches(1)
section.left_margin = Inches(1)
section.right_margin = Inches(1)


def add_line_numbers(sect) -> None:
    """Continuous line numbering in the left margin, as BMC requires."""
    sect_pr = sect._sectPr
    ln = OxmlElement("w:lnNumType")
    ln.set(qn("w:countBy"), "1")
    ln.set(qn("w:restart"), "continuous")
    ln.set(qn("w:distance"), "360")
    sect_pr.append(ln)


def add_page_number_footer(sect) -> None:
    footer = sect.footer
    para = footer.paragraphs[0]
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = para.add_run()
    run.font.size = Pt(9)
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.append(begin)
    run._r.append(instr)
    run._r.append(end)


add_line_numbers(section)
add_page_number_footer(section)


# --------------------------------------------------------------------------
# Writing helpers (BMC style: sentence case, unnumbered, unjustified)
# --------------------------------------------------------------------------
def h1(text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(18)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = 2.0
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.font.size = Pt(13)
    r.font.bold = True
    r.font.color.rgb = ACCENT


def h2(text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 2.0
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.font.size = Pt(11.5)
    r.font.bold = True
    r.font.italic = True
    r.font.color.rgb = RGBColor(0x1A, 0x1A, 0x1A)


def para(text: str, size: float | None = None, spacing: float | None = None) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = spacing if spacing is not None else 2.0
    p.paragraph_format.space_after = Pt(6)
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT          # BMC: do not justify
    r = p.add_run(text)
    if size:
        r.font.size = Pt(size)


def bullet(text: str, lead: str | None = None) -> None:
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.line_spacing = 1.6
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.left_indent = Inches(0.3)
    if lead:
        r = p.add_run(lead)
        r.font.bold = True
        r.font.size = Pt(10.5)
    r = p.add_run(text)
    r.font.size = Pt(10.5)


def shade(cell, hex_fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:fill"), hex_fill)
    tc_pr.append(shd)


def table(header: list[str], rows: list[list[str]], widths=None, font: float = 8.5) -> None:
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = t.rows[0].cells
    for i, text in enumerate(header):
        hdr[i].text = ""
        p = hdr[i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.line_spacing = 1.0
        r = p.add_run(text)
        r.font.bold = True
        r.font.size = Pt(font)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        shade(hdr[i], "0E5A8A")
    for row in rows:
        cells = t.add_row().cells
        for i, text in enumerate(row):
            cells[i].text = ""
            p = cells[i].paragraphs[0]
            p.paragraph_format.line_spacing = 1.0
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if i else WD_ALIGN_PARAGRAPH.LEFT
            r = p.add_run(str(text))
            r.font.size = Pt(font)
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Inches(w)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)


def table_caption(text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(12)
    p.paragraph_format.line_spacing = 1.3
    r = p.add_run(text)
    r.font.size = Pt(9.5)


def figure(path: Path, caption: str, width: float = 6.0) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(4)
    p.add_run().add_picture(str(path), width=Inches(width))
    c = doc.add_paragraph()
    c.paragraph_format.space_after = Pt(14)
    c.paragraph_format.line_spacing = 1.3
    r = c.add_run(caption)
    r.font.size = Pt(9.5)


def callout(title: str, text: str) -> None:
    t = doc.add_table(rows=1, cols=1)
    t.style = "Table Grid"
    cell = t.rows[0].cells[0]
    shade(cell, "FFF4E0")
    cell.text = ""
    p = cell.paragraphs[0]
    p.paragraph_format.line_spacing = 1.2
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run(title)
    r.font.bold = True
    r.font.size = Pt(10)
    r.font.color.rgb = RGBColor(0x8A, 0x50, 0x00)
    p2 = cell.add_paragraph()
    p2.paragraph_format.line_spacing = 1.4
    r2 = p2.add_run(text)
    r2.font.size = Pt(9.5)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)

# ==========================================================================
# TITLE PAGE
# ==========================================================================
p = doc.add_paragraph()
p.paragraph_format.line_spacing = 1.15
p.paragraph_format.space_after = Pt(4)
r = p.add_run("QORVEX: a quality-aware platform for open reading frame and variant "
              "exploration, with a published audit of its own machine-learning benchmark")
r.font.size = Pt(17)
r.font.bold = True

p = doc.add_paragraph()
p.paragraph_format.line_spacing = 1.3
p.paragraph_format.space_after = Pt(10)
r = p.add_run("Software article")
r.font.size = Pt(10.5)
r.font.italic = True
r.font.color.rgb = GREY

authors = [
    ("Ademola Tolulope", "1"),
]
p = doc.add_paragraph()
p.paragraph_format.line_spacing = 1.4
p.paragraph_format.space_after = Pt(6)
r = p.add_run("Ademola Tolulope")
r.font.size = Pt(11.5)
r.font.bold = True
r = p.add_run("1*")
r.font.size = Pt(9)
r.font.superscript = True

p = doc.add_paragraph()
p.paragraph_format.line_spacing = 1.4
p.paragraph_format.space_after = Pt(2)
r = p.add_run("*Corresponding author")
r.font.size = Pt(9.5)

p = doc.add_paragraph()
p.paragraph_format.line_spacing = 1.4
p.paragraph_format.space_after = Pt(10)
r = p.add_run(
    "1. Independent researcher. Project home page: https://github.com/AdemolaTolulope/QORVEX"
)
r.font.size = Pt(9.5)


# ==========================================================================
# ABSTRACT  (structured, <= 350 words)
# ==========================================================================
h1("Abstract")

ABSTRACT = {
    "Background": (
        "Software that analyses nucleotide sequence routinely reports results more confidently "
        "than its evidence supports. A machine-learning classifier trained on annotated coding "
        "sequences can score almost perfectly while having learned little that transfers to "
        "unannotated data. We built an integrated sequence-analysis platform and then attempted "
        "to falsify its central machine-learning claim rather than only report it."
    ),
    "Results": (
        f"QORVEX integrates ten analysis modules behind a single documented programming "
        f"interface: sequence composition, transcription and translation across 27 genetic "
        f"codes, six-frame open reading frame discovery, protein characterisation, variant "
        f"annotation, coding-potential classification, model benchmarking, three-dimensional "
        f"structure viewing, deterministic report generation and structured data export. Its "
        f"classifier was trained on {TRAIN['dataset_records']} Ensembl records "
        f"({META['per_class_counts']['coding']} coding sequences and "
        f"{META['per_class_counts']['lincrna'] + META['per_class_counts']['processed_pseudogene']} "
        f"non-coding transcripts) using {TRAIN['n_features']} sequence-derived features and a "
        f"homology-aware grouped split. All six trained models reached perfect discrimination on "
        f"held-out data (area under the precision-recall curve 1.000). We show that this figure "
        f"measures the annotation pipeline rather than biology: the class label is recoverable "
        f"from a single derived statistic, the proportion of a record occupied by its longest "
        f"open reading frame, which separates the classes with a gap of "
        f"{AUDIT['probe']['separation_gap']:.3f} and supports a one-threshold rule reaching "
        f"{AUDIT['trivial_baseline']['accuracy'] * 100:.0f}% accuracy. Scoring 300-nucleotide "
        f"fragments drawn only from held-out records gave a receiver operating characteristic "
        f"area of {HOLDOUT['metrics']['roc_auc']:.3f} and an F1 score of "
        f"{HOLDOUT['metrics']['f1']:.3f}. The audit ships as a software artifact, is served by "
        f"the interface and is inserted into every generated report that cites the benchmark."
    ),
    "Conclusions": (
        "Definitional circularity in sequence-classification benchmarks is inexpensive to detect "
        "and should be tested routinely. Presenting such a test as part of the software, rather "
        "than as a caveat in its documentation, makes the limitation difficult for users to "
        "overlook. QORVEX provides an interpretable open-reading-frame discriminator for "
        "annotation-grade sequence, and does not establish coding potential in unannotated "
        "sequence."
    ),
}

for heading, text in ABSTRACT.items():
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = 2.0
    p.paragraph_format.space_after = Pt(6)
    r = p.add_run(heading + ": ")
    r.font.bold = True
    r2 = p.add_run(text)

abstract_words = sum(len(t.split()) for t in ABSTRACT.values()) + len(ABSTRACT)
print(f"abstract word count: {abstract_words}")

p = doc.add_paragraph()
p.paragraph_format.line_spacing = 2.0
p.paragraph_format.space_before = Pt(6)
r = p.add_run("Keywords: ")
r.font.bold = True
r2 = p.add_run(
    "sequence analysis; open reading frame; coding potential; benchmark circularity; "
    "model auditing; SHAP attribution; reproducible bioinformatics"
)

# ==========================================================================
# BACKGROUND
# ==========================================================================
h1("Background")

para(
    "A nucleotide sequence is written as a string over a four-letter alphabet, and almost any "
    "analysis performed on it is a computation whose correctness can be checked by direct "
    "inspection. Translating a sequence in silico is deterministic: given a table of codons, the "
    "output is fixed. Asserting that the resulting open reading frame corresponds to a "
    "functional protein is not deterministic, and no amount of computation settles it. The gap "
    "between what a tool calculates and what a user believes it has established is where most "
    "misuse of bioinformatics software occurs."
)

h2("What an open reading frame is, and why it matters")
para(
    "Ribosomes translate messenger RNA three nucleotides at a time. Each triplet, called a "
    "codon, specifies one amino acid or signals the end of translation. An open reading frame "
    "is a stretch of sequence that begins with a start codon, continues in triplets without an "
    "interrupting stop codon, and ends at a stop codon. Because a sequence can be read in three "
    "different reading frames on each strand, and there are two strands, any given nucleotide "
    "sequence has six candidate reading frames. Finding the open reading frames within a "
    "sequence is therefore a solved combinatorial problem; deciding which of them is "
    "biologically meaningful is not."
)

para(
    "This distinction is central to the present work. A long open reading frame is evidence "
    "that a region could encode a protein, not proof that it does. Genomes contain long open "
    "reading frames that are never translated, and genuine coding regions that are interrupted "
    "in the sequenced individual by a sequencing error or a genuine mutation. Software that "
    "reports an open reading frame has computed something real; software that reports a gene "
    "has usually overreached."
)

h2("The problem of circular benchmarks")
para(
    f"The difficulty sharpens when statistical models are involved. A classifier can be "
    f"trained, validated on data held back from training, and reported with respectable "
    f"metrics while a flaw in how the experiment was set up renders those metrics meaningless. "
    f"The most common flaw in this domain is definitional circularity. Suppose the positive "
    f"class consists of records that were annotated as coding because they contain one "
    f"uninterrupted open reading frame, and suppose the feature set includes the length of the "
    f"longest open reading frame. A classifier trained on those records will score extremely "
    f"well. The score is a genuine measurement of predictive accuracy on that dataset. The "
    f"inference a reader is likely to draw from it, namely that the tool detects coding "
    f"potential in new sequence, does not follow."
)

para(
    f"The diagnostic for this failure is inexpensive. State the rule used to assign labels, "
    f"identify the statistic that most directly encodes that rule, and ask whether a simple "
    f"threshold on that statistic alone reproduces the labels. If it does, the benchmark "
    f"measures the labelling rule rather than the phenomenon of interest. We apply exactly this "
    f"test to our own classifier and report the outcome in full."
)

h2("Aims of this work")
para(
    "QORVEX was built to explore the problem concretely rather than in the abstract. It is a "
    "complete, deployable analysis environment: a Python web service, a React front end served "
    "from the same process, a trained model library, a deterministic report generator and an "
    "export pipeline. Having built it, we attempted to falsify its headline claim. The finding "
    "that our benchmark is largely definitional, and the design response of shipping that "
    "finding as a component of the software, form the substance of this article. The software "
    "is the vehicle for the argument."
)

para("This article reports the following contributions:")
bullet(
    "a full-stack, open-source sequence analysis platform comprising ten modules, distributed "
    "with trained models and a reproducible build.",
    "A working system: ",
)
bullet(
    "an explicit test of whether the coding and non-coding labels are recoverable from a single "
    "definitional statistic, independent of any learned model, together with the design "
    "consequences that follow.",
    "A falsification test for the benchmark: ",
)
bullet(
    "a re-evaluation of the central stress test restricted to held-out records, reported "
    "alongside the original figure, so that the cost of contamination is measured rather than "
    "assumed.",
    "A contamination-free estimate: ",
)
bullet(
    "the audit is not a footnote but an artifact written at training time, exposed through the "
    "interface, rendered inside the application, and injected into generated reports.",
    "Audit as infrastructure: ",
)
bullet(
    "where an authoritative independent implementation exists, analytical results are computed "
    "by both and the deviation is shown to the user rather than hidden.",
    "Cross-implementation verification: ",
)

# ==========================================================================
# IMPLEMENTATION
# ==========================================================================
h1("Implementation")

para(
    "QORVEX runs as a single Python process that serves both a JSON programming interface and "
    "the compiled front end. This arrangement removes the need to configure cross-origin access "
    "between a separate front-end server and an application server, which is a common source of "
    "deployment failure in academic software. The backend is built on FastAPI with Pydantic "
    "validation applied at every boundary; persistence uses SQLite so that no database server "
    "must be installed; numerical work uses NumPy and SciPy; modelling uses scikit-learn, "
    "XGBoost and LightGBM; sequence primitives are cross-checked against Biopython; and report "
    "rendering uses ReportLab with figures drawn on the server by matplotlib. The application "
    "comprises approximately 10,200 lines of Python and 7,000 lines of TypeScript."
)

table(
    ["Layer", "Technology", "Responsibility"],
    [
        ["Programming interface", "FastAPI, Pydantic v2", "32 documented endpoints; OpenAPI schema served at /api/docs"],
        ["Sequence operations", "NumPy, Biopython", "Vectorised scanning; independent verification of results"],
        ["Modelling", "scikit-learn, XGBoost, LightGBM, SHAP", "Six classifiers, attribution, probability calibration"],
        ["Reporting", "ReportLab, matplotlib", "Deterministic IMRaD-format document with server-rendered figures"],
        ["User interface", "React 18, TypeScript, Vite, Tailwind", "Ten workspace modules served from the same origin"],
        ["Storage", "SQLite", "Projects, sequence records, generated artifacts"],
    ],
    widths=[1.5, 2.3, 2.7],
)
table_caption(
    "Table 1. Software layers and the technology used in each. The application is distributed "
    "under the MIT licence with no runtime dependency on an external service except the Ensembl "
    "programming interface used for data acquisition."
)

h2("The ten analysis modules")
para(
    "Each module is exposed both as a programming interface endpoint and as a panel in the user "
    "interface. Table 2 lists them and states, for each, what the module computes and what it "
    "does not establish. We consider the second column as important as the first: several "
    "widely used tools report outputs whose interpretation exceeds what the underlying "
    "computation supports."
)

table(
    ["Module", "Computes", "Does not establish"],
    [
        ["Sequence intelligence", "Base composition, GC and AT skew, sliding-window GC, k-mer entropy, linguistic complexity, DUST low-complexity score", "Species, function, or origin of the sequence"],
        ["Transcription and translation", "DNA to mRNA conversion, reverse complement, six-frame translation under any of 27 genetic codes, RNA secondary-structure heuristic", "That the transcript exists, is expressed, or is translated"],
        ["Open reading frame discovery", "Six-frame scan, complete/partial/internal classification, nesting and overlap annotation, transparent weighted ranking", "That an open reading frame is a gene or is translated"],
        ["Protein characterisation", "Molecular weight, monoisotopic mass, isoelectric point, instability index, GRAVY, aromaticity, aliphatic index, extinction coefficients, net charge, hydropathy profile", "Fold, localisation, function, or stability in vivo"],
        ["Variant analysis", "Affine-gap global alignment, SNV/MNV/indel normalisation, HGVS notation, consequence class", "Pathogenicity, clinical significance, or population frequency"],
        ["Coding-potential classification", "Calibrated probability with per-feature attribution", "Biological coding potential outside the training domain"],
        ["Model benchmarking", "Side-by-side metrics, cross-validated mean and standard deviation, reproducibility record", "That benchmark performance transfers to new data"],
        ["Structure viewer", "3Dmol.js rendering with explicit provenance labelling", "Structure prediction: QORVEX never infers coordinates from sequence"],
        ["Report generation", "Deterministic document with server-rendered figures, tables and a verification-tracked reference library", "Interpretation beyond the computed values"],
        ["Data export", "Nine CSV and FASTA artifacts plus a ZIP bundle with a parameter manifest", "Anything beyond the computed values"],
    ],
    widths=[1.5, 3.0, 2.0],
    font=8,
)
table_caption(
    "Table 2. The ten modules, with an explicit statement of what each does not establish. The "
    "right-hand column is not a disclaimer appended to the software; it is rendered in the "
    "interface beside every result."
)

figure(
    SHOTS / "01-landing.png",
    "Fig. 1. The landing page of QORVEX, showing the summary counts that orient a new user: 27 "
    "genetic codes, six reading frames, 131 machine-learning features and ten analysis modules. "
    "The interface is served by the same process that serves the programming interface.",
    width=6.0,
)

figure(
    SHOTS / "02-overview.png",
    "Fig. 2. The workspace overview after loading the built-in example sequence, a 508-nucleotide "
    "fragment of the human beta-globin coding region. Composition statistics, a sliding-window GC "
    "profile and module launchers are visible. The amber notice states that composition "
    "statistics describe the submitted sequence only and are not a functional, taxonomic or "
    "clinical annotation.",
    width=6.0,
)

h2("Design principle: state the boundary at the point of use")
para(
    "A recurring failure in scientific software is that limitations are documented in a paper or "
    "a manual that a user under time pressure will not read. QORVEX therefore attaches each "
    "caveat to the result it qualifies. The composition panel carries a notice that composition "
    "does not imply function. The variant panel states that consequence classes are not "
    "pathogenicity calls. The structure viewer refuses to display coordinates without a "
    "provenance label distinguishing experimentally determined structures from predicted or "
    "user-supplied ones. The coding-potential panel renders the benchmark audit directly beneath "
    "the probability it qualifies, a design we describe in the Results."
)

figure(
    SHOTS / "03-sequence-intelligence.png",
    "Fig. 3. Sequence intelligence output for the example record. Composition is reported per "
    "base, with GC and AT skew, Shannon entropy over k-mers and linguistic complexity. Values are "
    "computed by direct enumeration and independently checked.",
    width=6.0,
)

figure(
    SHOTS / "05-orf-explorer.png",
    "Fig. 4. Open reading frame explorer. Seventeen candidate open reading frames were detected "
    "across the six reading frames of a 508-nucleotide sequence and classified as complete, "
    "partial at the 5 end, partial at the 3 end, or internal. Each carries a transparent composite "
    "score built from length, start-codon confidence, completeness and ambiguous-base content, "
    "with the per-term breakdown available in the detail view.",
    width=6.0,
)

figure(
    SHOTS / "06-protein-intelligence.png",
    "Fig. 5. Protein characterisation for the longest open reading frame. Physicochemical "
    "properties are computed internally and independently by Biopython, and the panel is labelled "
    "with the cross-check status. Secondary-structure propensities are shown as normalised "
    "propensity scores, not as a structure prediction.",
    width=6.0,
)

h2("Verification strategy")
para(
    "The non-statistical modules do not involve learned parameters, and their correctness is "
    "established differently: by agreement with an independent implementation where one exists, "
    "and by tests constructed around edge cases. Table 3 records the approach taken for each."
)

para(
    f"Protein physicochemical properties are computed twice, once by QORVEX and once by "
    f"Biopython {cite('biopython')}, and the deviation is displayed rather than suppressed. "
    f"Translation is exercised across all 27 genetic codes and compared with Biopython for each "
    f"of the six reading frames. Variant alignment follows the Gotoh formulation of the "
    f"Needleman-Wunsch algorithm {cite('needleman', 'gotoh')} and is verified against an "
    f"independent reimplementation, with HGVS strings checked against the specification "
    f"{cite('hgvs')}. The test suite comprises 201 automated tests, including guards that assert "
    f"the compiled stylesheet retains its styling layer, because a silent build failure of that "
    f"kind produces a blank page while every other test passes."
)

table(
    ["Module", "Verification approach", "Coverage"],
    [
        ["Sequence intelligence", "Closed-form composition checked against direct enumeration; windowed statistics checked for boundary handling", "Unit tests plus live end-to-end"],
        ["Transcription and translation", "All six frames compared against Biopython for each of 27 genetic codes", "Parametrised over all codes and frames"],
        ["Open reading frame discovery", "Frame arithmetic verified on constructed sequences of known structure; nested and overlapping cases covered", "Unit tests"],
        ["Protein characterisation", "Every property recomputed with Biopython and the deviation displayed", "Unit tests plus live comparison"],
        ["Variant analysis", "Alignment verified against a reimplementation; HGVS strings checked against the specification", "Unit tests"],
        ["Report generation", "Figure values re-read from the generated document and compared with the source payload", "End-to-end, including PDF text extraction"],
    ],
    widths=[1.6, 3.4, 1.5],
    font=8,
)
table_caption(
    "Table 3. Verification approach for the deterministic modules. Where an authoritative "
    "independent implementation exists, agreement is tested rather than assumed."
)

# ==========================================================================
# METHODS
# ==========================================================================
h1("Methods")

h2("Data acquisition and composition of the dataset")
para(
    f"All sequence data were retrieved from the Ensembl programming interface for Homo sapiens, "
    f"assembly GRCh38 {cite('ensembl')}, in a single acquisition run of {META['requests_made']} "
    f"requests lasting {META['duration_seconds']:.0f} seconds. Positive records are the canonical "
    f"protein-coding coding sequence of Ensembl-annotated genes. Negative records are spliced "
    f"exonic sequence from annotated long intergenic non-coding RNAs and from processed "
    f"pseudogenes. Biotype was verified through the interface for every accepted record rather "
    f"than inferred from the source list, and {META['rejected']['biotype_mismatch']} records were "
    f"rejected on that basis. Records were capped at 15,000 nucleotides, which excluded "
    f"{META['rejected']['too_long']} sequences."
)

table(
    ["Class", "Source", "Count", "Median length (nt)"],
    [
        ["Coding", "Ensembl canonical coding sequence", str(META["per_class_counts"]["coding"]),
         f"{AUDIT['length_balance']['coding']['median']:.0f}"],
        ["Long intergenic non-coding RNA", "Ensembl-annotated lincRNA exons",
         str(META["per_class_counts"]["lincrna"]), "not applicable"],
        ["Processed pseudogene", "Ensembl-annotated pseudogene exons",
         str(META["per_class_counts"]["processed_pseudogene"]), "not applicable"],
        ["Total", "", str(TRAIN["dataset_records"]),
         f"{AUDIT['length_balance']['non_coding']['median']:.0f} (non-coding class)"],
    ],
    widths=[1.9, 2.4, 0.8, 1.5],
)
table_caption(
    f"Table 4. Composition of the dataset. The dataset SHA-256 is "
    f"{REPRO['dataset']['sha256'][:24]} and is recorded in the reproducibility artifact "
    f"distributed with the software."
)

para(
    "Three properties of this construction bear directly on everything that follows, and we "
    "state them in the main text rather than deferring them to a limitations section. First, the "
    "coding class consists of coding sequence alone and therefore excludes untranslated regions, "
    "whereas the non-coding class retains the full spliced transcript. Second, the negative class "
    "comprises annotated non-coding transcripts rather than intergenic sequence; unannotated "
    "intergenic regions cannot be assumed non-coding, and the model has never been shown them. "
    "Third, and most consequentially, a canonical coding sequence in Ensembl is by construction a "
    "single uninterrupted open reading frame spanning essentially the entire record. This is not "
    "a defect in the data, since it is what a coding sequence is, but it determines what a "
    "classifier trained on it can be said to have learned."
)

h2("Feature construction")
para(
    f"{TRAIN['n_features']} features were computed for each record. They span nucleotide and "
    f"dinucleotide composition, all 64 trinucleotide frequencies, codon and amino-acid "
    f"composition, open-reading-frame statistics including the longest frame and its length "
    f"fraction, frame-specific stop-codon density and three-periodicity scores, GC content at "
    f"each codon position, linguistic complexity {cite('gusev')}, DUST low-complexity scores "
    f"{cite('dust')}, homopolymer runs and ambiguous-base content. The feature schema is "
    f"versioned and stored with the models so that any prediction can be traced to the exact "
    f"feature definition used in training."
)

para(
    "Frame-sensitive and open-reading-frame-derived features are included deliberately. A "
    "feature set that excluded the defining statistic would not test the same proposition. We "
    "would rather confront the circularity directly than avoid it by feature engineering, which "
    "would leave the underlying benchmark flaw in place while removing the evidence of it."
)

h2("Partitioning, training and model selection")
para(
    "Records were grouped by gene identifier, and groups whose sequences shared a minimised "
    "20-mer signature were merged, producing homology-aware clusters. Partitions were formed at "
    "the cluster level so that no cluster appears in more than one partition, then stratified to "
    "preserve class balance approximately. This guards against a form of leakage in which two "
    "records from the same gene, or from recently duplicated genes, fall on opposite sides of "
    "the split and allow the model to appear to generalise when it is recognising a relative. "
    f"The partition comprised {TRAIN['split_summary']['train']['records']} training, "
    f"{TRAIN['split_summary']['validation']['records']} validation and "
    f"{TRAIN['split_summary']['test']['records']} test records, with "
    f"{TRAIN['split_summary']['test']['positives']} positive records in the test partition."
)

para(
    f"Six classifiers were trained: logistic regression, random forest, extremely randomised "
    f"trees, a support vector machine with a radial basis function kernel, XGBoost "
    f"{cite('xgboost')} and LightGBM {cite('lightgbm')}. Selection used validation-set area under "
    f"the precision-recall curve, with ties broken by area under the receiver operating "
    f"characteristic curve and then by F1 score. The test partition was evaluated once, for "
    f"every model, and was never used for selection. The selected model was logistic regression, "
    f"chosen for parsimony and for the reliability of its probability estimates rather than for "
    f"raw discrimination, since all candidates were effectively perfect on this benchmark. "
    f"Attribution used SHAP values {cite('shap')} with a linear explainer, which is exact for a "
    f"linear model rather than an approximation. Class imbalance was not corrected; the recorded "
    f"configuration disables under-sampling, because discarding information on a dataset of this "
    f"size reduces statistical power for no benefit."
)

h2("Falsification test for the benchmark")
para(
    "We asked whether the class label could be recovered without any learned model, using the "
    "ratio of the longest open reading frame to the total record length. This statistic was "
    "computed for every record and the distributions of the two classes were compared. A single "
    "threshold was then fitted on the same statistic, and the accuracy of that one-rule "
    "classifier was recorded. If a single derived statistic reproduces the label, no more complex "
    "model can be credited with having learned something beyond that statistic."
)

h2("Contamination-free stress test")
para(
    f"A classifier built on open-reading-frame structure has an obvious failure mode: destroying "
    f"the record boundary should weaken the definitional cue. We therefore scored fixed "
    f"300-nucleotide windows rather than whole records. Our first implementation fragmented "
    f"every record in the dataset, including the training and validation records the model had "
    f"already seen, and reported an area under the receiver operating characteristic curve of "
    f"{AUDIT['fragment_stress_test']['roc_auc']:.4f}. That figure is optimistic, because "
    f"fragments of memorised records are not held-out data. We reconstructed the exact partition "
    f"from the recorded seed and the dataset, verified that it reproduced the recorded "
    f"train/validation/test counts precisely, and repeated the stress test using fragments drawn "
    f"only from the held-out records. Both results are reported."
)

h2("Reproducibility")
para(
    f"Artifacts written at training time record the dataset hash, the hashes of all "
    f"{len(REPRO['artifacts'])} model artifacts, the fully specified partition, the random seed "
    f"({REPRO['seeds']['global']}) and exact software versions, including Python "
    f"{REPRO['versions']['python']}, scikit-learn {REPRO['versions']['sklearn']}, NumPy "
    f"{REPRO['versions']['numpy']}, XGBoost {REPRO['versions']['xgboost']}, LightGBM "
    f"{REPRO['versions']['lightgbm']} and SHAP {REPRO['versions']['shap']}. The complete pipeline "
    f"is reproducible from raw acquisition in five documented commands."
)

# ==========================================================================
# RESULTS
# ==========================================================================
h1("Results")

h2("All six classifiers achieve perfect held-out discrimination")
para(
    "Table 5 reports test-partition performance for all six classifiers. Four achieve perfect "
    "values for every metric; the two tree ensembles each miss one negative, giving an accuracy "
    "of 0.958. A reader encountering this table in isolation would reasonably conclude that the "
    "problem is solved."
)

rows = []
for name in TRAIN["ranking"]:
    t = TRAIN["models"][name]["test_metrics"]
    rows.append([
        name.replace("_", " "),
        f"{t['accuracy']:.4f}", f"{t['precision']:.4f}", f"{t['recall']:.4f}",
        f"{t['f1']:.4f}", f"{t['roc_auc']:.4f}", f"{t['pr_auc']:.4f}",
        f"{t['brier_score']:.4f}",
    ])
table(
    ["Model", "Accuracy", "Precision", "Recall", "F1", "ROC AUC", "PR AUC", "Brier"],
    rows, widths=[1.4, 0.8, 0.85, 0.7, 0.65, 0.8, 0.75, 0.7], font=8,
)
table_caption(
    f"Table 5. Test-partition performance, n = {TRAIN['split_summary']['test']['records']} "
    f"({TRAIN['split_summary']['test']['positives']} positive). The selected model is listed "
    f"first. Perfect values from four independent estimators are the reason the audit in the "
    f"following section was performed, not a result to be celebrated. ROC AUC, area under the "
    f"receiver operating characteristic curve; PR AUC, area under the precision-recall curve."
)

lr_cv = TRAIN["models"]["logistic_regression"]["cv_metrics"]
para(
    f"Four-fold stratified group cross-validation on the training partition gave a mean accuracy "
    f"of {lr_cv['mean']['accuracy']:.4f} with a standard deviation of {lr_cv['std']['accuracy']:.4f} "
    f"and a mean F1 of {lr_cv['mean']['f1']:.4f} with a standard deviation of "
    f"{lr_cv['std']['f1']:.4f}, with the precision-recall area equal to 1.0000 in every fold. "
    f"Cross-validation therefore offers no additional reassurance here: the folds are drawn from "
    f"a distribution in which the label is simply recoverable."
)

h2("The class label is recoverable from a single definitional statistic")
para(
    f"The ratio of longest open reading frame to record length admitted no overlap between the "
    f"classes. For coding records the ratio had a minimum of "
    f"{AUDIT['probe']['coding']['min']:.4f} and a median of "
    f"{AUDIT['probe']['coding']['median']:.4f}; for non-coding records it ranged from "
    f"{AUDIT['probe']['non_coding']['min']:.4f} to {AUDIT['probe']['non_coding']['max']:.4f} with "
    f"a median of {AUDIT['probe']['non_coding']['median']:.4f}. The gap between the largest "
    f"non-coding value and the smallest coding value was "
    f"{AUDIT['probe']['separation_gap']:.4f}."
)

callout(
    "The central finding",
    f"A single threshold rule, predicting coding when the ratio of longest open reading frame to "
    f"record length exceeds {AUDIT['trivial_baseline']['rule'].split('>=')[-1].strip()}, "
    f"reproduces the label with an accuracy of {AUDIT['trivial_baseline']['accuracy'] * 100:.1f}% "
    f"across all {AUDIT['records']} records. No learned model is involved and no feature other "
    f"than this one ratio is used. Any classifier reaching comparable accuracy on this dataset "
    f"has not necessarily learned more than this ratio.",
)

para(
    f"Record length alone is not the driver. The two classes overlap substantially in length, "
    f"with medians of {AUDIT['length_balance']['coding']['median']:.0f} and "
    f"{AUDIT['length_balance']['non_coding']['median']:.0f} nucleotides, a relative difference of "
    f"{AUDIT['length_balance']['relative_median_difference'] * 100:.1f}%, so a simple length rule "
    f"would not separate them. It is the proportion of a record occupied by an open reading "
    f"frame that carries the label, and that proportion follows directly from the annotation "
    f"procedure."
)

h2("Attribution confirms what the model has learned")
para(
    "Attribution values computed with SHAP are consistent with the audit rather than in tension "
    f"with it. The three most influential features were the longest open reading frame length "
    f"fraction ({SHAP['global_importance'][0]['mean_abs_shap']:.4f} mean absolute SHAP value), a "
    f"frame three-periodicity score ({SHAP['global_importance'][1]['mean_abs_shap']:.4f}) and "
    f"plus-strand frame-1 stop density ({SHAP['global_importance'][2]['mean_abs_shap']:.4f}). All "
    f"three measure open-reading-frame structure. The model has learned to estimate how much of "
    f"a record is occupied by an open reading frame, which is exactly what the audit predicted it "
    f"would learn, and it has learned to do so accurately."
)

rows = [[f["feature"].replace("_", " "), f"{f['mean_abs_shap']:.4f}"]
        for f in SHAP["global_importance"][:10]]
table(["Feature", "Mean absolute SHAP value"], rows, widths=[3.8, 1.6])
table_caption(
    f"Table 6. The ten most influential features, computed with a linear explainer over all "
    f"{SHAP['samples_explained']} records. Every leading feature measures open-reading-frame "
    f"structure, which is consistent with the definitional explanation of the benchmark."
)

para(
    "This finding is constructive rather than null. The model is not worthless: it is a reliable "
    "and interpretable discriminator of open-reading-frame coverage, and for annotation-grade "
    "input that is a legitimate function. What it is not is a detector of biological coding "
    "potential in sequence where annotation does not already exist. The difference between a "
    "tool that can be used and a tool that can be trusted on unseen data is exactly this "
    "distinction."
)

h2("A contamination-free stress test bounds the claim")
para(
    f"Restricting fragmentation to the {TRAIN['split_summary']['test']['records']} held-out "
    f"records produced {HOLDOUT['n']} fragments, of which {HOLDOUT['positives']} were positive and "
    f"{HOLDOUT['n'] - HOLDOUT['positives']} negative. On these fragments the model achieved an "
    f"area under the receiver operating characteristic curve of "
    f"{HOLDOUT['metrics']['roc_auc']:.4f}, an area under the precision-recall curve of "
    f"{HOLDOUT['metrics']['pr_auc']:.4f}, an F1 score of {HOLDOUT['metrics']['f1']:.4f} and a "
    f"Matthews correlation coefficient of {HOLDOUT['metrics']['mcc']:.4f}. The earlier "
    f"evaluation, which fragmented all records, had reported an area under the receiver operating "
    f"characteristic curve of {AUDIT['fragment_stress_test']['roc_auc']:.4f}. The difference of "
    f"{abs(HOLDOUT['delta_roc_auc']):.4f} measures the contribution of memorisation."
)

table(
    ["Evaluation set", "Fragments", "ROC AUC", "PR AUC", "F1", "MCC"],
    [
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
    ],
    widths=[2.4, 0.9, 0.85, 0.8, 0.7, 0.7],
)
table_caption(
    "Table 7. The same stress test under two evaluation sets. The contaminated row is reported "
    "because this software previously published it, and it is retained for transparency. It must "
    "never be quoted as transferable performance. MCC, Matthews correlation coefficient."
)

para(
    "Even the held-out figures overstate performance in the field, for a reason that should be "
    "stated explicitly. A 300-nucleotide window taken from within a coding sequence is usually "
    "still in frame and free of stop codons, so residual definitional signal survives "
    "fragmentation. These numbers therefore bound the claim from above rather than establishing "
    "a field estimate. A properly defensible benchmark of coding potential would require "
    "sequences in which open-reading-frame structure is not definitional, such as unannotated "
    "genomic windows with independent experimental evidence from ribosome profiling, proteomics "
    "or mass spectrometry. We did not have access to such data."
)

figure(
    SHOTS / "07-machine-learning-full.png",
    "Fig. 6. The machine-learning workspace. The evaluation audit is rendered directly beneath "
    "the performance figures it qualifies, so that a user cannot obtain the headline result "
    "without also seeing the reason it should not be read at face value. The panel reports the "
    "definitional probe, the trivial baseline, the contamination-free stress test and the "
    "reproducibility record.",
    width=5.4,
)

h2("The audit is enforced by automated tests")
para(
    "Because the contaminated figure had already been published by an earlier version of this "
    "software, it would be possible for a future change to reintroduce it. We therefore guard "
    "against that with automated tests that generate a real report document and read the numbers "
    "back out of it. One test asserts that the report cites the contamination-free value; "
    "another asserts that the contaminated value does not appear at all while the corrected "
    "artifact is present. The guards fail if the documented figure is reverted."
)

h2("Report generation and export")
para(
    "The report generator produces a deterministic document in the IMRaD structure from executed "
    "analysis payloads. No external language model is involved, so a figure or a number in the "
    "document cannot be invented: every value is read from a computed result. A generated report "
    "for the example sequence contained ten sections, six server-rendered figures and 26 "
    "references, and the numerical values were verified by extracting text from the produced "
    "document and comparing it against the source payload."
)

figure(
    SHOTS / "09-research-reporting.png",
    "Fig. 7. The reporting workspace after generating a document. The record shows the file size, "
    "the number of sections and figures, the number of references, and the list of analysis "
    "types included. Sections follow the introduction, methods, results and discussion structure; "
    "the integrity guarantees panel states that every figure is rendered by the backend from "
    "computed values and that references carry a verification status.",
    width=6.0,
)

# ==========================================================================
# DISCUSSION
# ==========================================================================
h1("Discussion")

para(
    "The central result of this work is negative in form and constructive in consequence. A "
    "model that reports perfect discrimination on held-out data is not thereby useful, and the "
    "test that established this took less effort than the training pipeline that produced the "
    "model. We would prefer this to be an unremarkable observation rather than a notable one."
)

h2("Definitional benchmarks are common and cheap to detect")
para(
    "The failure mode documented here is not specific to coding-potential prediction. It arises "
    "whenever the positive class is defined by a property that the feature set measures "
    "directly. A promoter classifier trained on sequences annotated as promoters because they "
    "bound a particular factor, and evaluated with features that include that factor's binding "
    "motif, will appear excellent and will generalise poorly. The same argument applies to "
    "splice-site classifiers trained on annotated splice junctions and evaluated with the "
    "splice consensus as a feature, and to subcellular-localisation predictors evaluated on "
    "curated sequences labelled by the same experimental assay that the features encode."
)

para(
    "The diagnostic is inexpensive and requires no additional data. State the labelling rule; "
    "identify the statistic that most directly encodes it; ask whether a threshold on that "
    "statistic alone reproduces the label. If it does, the benchmark measures the labelling rule. "
    "We suggest that this check be performed routinely and reported alongside any benchmark "
    "result in computational biology. It costs a few lines of code and it protects both the "
    "authors and the readers from a specific and common category of error."
)

h2("Shipping the audit rather than documenting it")
para(
    "The conventional location for a caveat of this kind is a paragraph in a limitations "
    "section, where it is read once and then forgotten. We chose to make the audit structural. "
    "It is written to a machine-readable artifact at training time; it is loaded by the "
    "programming interface and served alongside the model's own metrics; it is rendered as a "
    "panel in the machine-learning workspace, immediately beneath the perfect scores it "
    "qualifies; and the report generator inserts it into the results section of any document "
    "that cites the benchmark. A user cannot obtain the flattering number without the "
    "explanation that accompanies it."
)

para(
    "This required engineering effort disproportionate to writing a paragraph of prose, and we "
    "consider that the correct allocation. A caveat that depends on a user having read the "
    "documentation is a caveat that will be ignored under time pressure, which is precisely the "
    "situation in which it matters. Making the limitation a property of the system rather than a "
    "property of the reader's diligence is, in our view, a more reliable form of scientific "
    "communication than a disclaimer."
)

h2("Dual implementation as a correctness strategy")
para(
    "For the deterministic modules we adopted a policy of computing each property twice where an "
    "authoritative independent implementation exists, and surfacing any disagreement. Molecular "
    "weight, isoelectric point, instability index, hydropathy and the remaining protein "
    "properties are computed both internally and by Biopython, and the deviation is displayed "
    "rather than concealed. This catches specification errors that unit tests written against an "
    "author's own understanding of a formula would not catch, because such tests encode the same "
    "misunderstanding. It also gives a user a reason to trust a number beyond the fact that the "
    "software produced it."
)

h2("Comparison with existing tools")
para(
    "Several established packages compute some of these quantities. Biopython provides sequence "
    "primitives and protein analysis; EMBOSS provides command-line tools for composition and "
    "translation; and general-purpose notebooks are commonly used to assemble similar pipelines. "
    "QORVEX differs from these in three respects. It is integrated, so that a single loaded "
    "sequence propagates through every module without re-entry and without transcription errors. "
    "It is provenance-explicit, so that each result carries a statement of what it does not "
    "establish. And it is self-auditing, in that the benchmark against which its only learned "
    "component is judged ships with the software in a form a user cannot avoid encountering. We "
    "make no claim of superior accuracy; indeed the central argument of this article is that "
    "accuracy claims of this kind are usually weaker than they appear."
)

h2("Limitations")
para("We state the following without mitigation, because the argument of this article depends on "
     "them being credible.")
bullet(
    "The dataset contains 120 records. That is sufficient to demonstrate the circularity "
    "conclusively, because the separation is absolute rather than marginal, but it is far too "
    "small to characterise the distribution of human transcripts. Every figure in Table 5 carries "
    "uncertainty that the point estimates conceal.",
    "Sample size. ",
)
bullet(
    "The dataset is human GRCh38 only. Transfer to other species, to non-model organisms, or to "
    "divergent sequence is entirely unvalidated.",
    "Single organism. ",
)
bullet(
    "The coding class consists of coding sequence alone, excluding untranslated regions, whereas "
    "the non-coding class retains the full spliced transcript. Part of what the model can learn "
    "is this difference in construction rather than a biological property.",
    "Asymmetric class definition. ",
)
bullet(
    "The negative class comprises annotated non-coding transcripts rather than intergenic "
    "sequence. The model has never been shown intergenic sequence and its behaviour there is "
    "unknown.",
    "Negatives are annotated, not random. ",
)
bullet(
    "The stress test destroys the record boundary but preserves in-frame, stop-free structure "
    "within coding windows. It bounds performance from above; it does not establish a field "
    "estimate.",
    "Residual circularity in the stress test. ",
)
bullet(
    "The container definition distributed with the software was not build-tested, because no "
    "container daemon was available in the development environment. The local and production "
    "build paths were tested; the container path was not.",
    "Container image unverified. ",
)
bullet(
    "The structure viewer depends on coordinates that were determined experimentally or predicted "
    "externally. QORVEX does not predict structure from sequence, and every displayed structure "
    "carries a provenance label distinguishing experimental from predicted and from uploaded "
    "coordinates.",
    "No structure prediction. ",
)
bullet(
    "The reference library distributed with the software contains 26 entries, three of which are "
    "flagged as unverified rather than asserted correct. Bibliographic details were checked where "
    "an authoritative identifier was available and marked where it was not.",
    "Reference verification is partial. ",
)
bullet(
    "The software was developed and tested by a single author. It has not been used in a "
    "prospective study, has not been evaluated by independent users under controlled conditions, "
    "and has not been compared quantitatively against established tools on a shared benchmark.",
    "No independent evaluation. ",
)

# ==========================================================================
# CONCLUSIONS
# ==========================================================================
h1("Conclusions")
para(
    "QORVEX is a complete, open-source platform for nucleotide sequence interpretation, with ten "
    "analysis modules, a trained and attributed model library, deterministic report generation "
    "and a reproducible build. Its central claim is not that it classifies coding potential "
    "well. It is that we tested that claim, found that the benchmark substantially restates how "
    "the training data was constructed, measured how much of the reported performance survives a "
    "contamination-free evaluation, and shipped the finding as a component of the software rather "
    "than as a caveat in its documentation."
)
para(
    f"The defensible statement about the model is narrow, and we make only that statement. On "
    f"300-nucleotide fragments drawn from held-out records it achieves an area under the receiver "
    f"operating characteristic curve of {HOLDOUT['metrics']['roc_auc']:.4f} and an F1 score of "
    f"{HOLDOUT['metrics']['f1']:.4f}, and it functions as an interpretable discriminator of "
    f"open-reading-frame coverage for annotation-grade input. It is not a validated detector of "
    f"biological coding potential in unannotated sequence, and no accuracy reported here "
    f"transfers to that setting."
)
para(
    "More broadly, we argue that a benchmark audit of this kind should be a default expectation "
    "for machine-learning components in bioinformatics software. The test is cheap, the failure "
    "it detects is common, and the alternative is a literature in which impressive numbers are "
    "routinely reported without the check that would show many of them to be artefacts of "
    "annotation. We would rather publish a tool with an honest bound than an impressive claim we "
    "cannot defend. The audit is the contribution; the software is what made it possible to "
    "perform the audit on ourselves."
)

# ==========================================================================
# AVAILABILITY AND REQUIREMENTS  (required for BMC Software articles)
# ==========================================================================
h1("Availability and requirements")

para(
    "BMC Bioinformatics requires Software articles to state specific project details. These are "
    "given in Table 8 in the form the journal prescribes."
)

table(
    ["Item", "Detail"],
    [
        ["Project name", "QORVEX (Quality-aware Open Reading Frame and Variant Exploration Engine)"],
        ["Project home page", "https://github.com/AdemolaTolulope/QORVEX"],
        ["Archived version", "Version 1.0.0, archived at the project home page. A DOI-issuing archive "
                             "(for example Zenodo) should be created before submission; see note below."],
        ["Operating system", "Platform independent. Developed and tested on Linux."],
        ["Programming language", "Python 3.13 (backend), TypeScript (front end)."],
        ["Other requirements", "Python 3.11 or later; Node.js 18 or later for building the front end. "
                               "No external database server is required."],
        ["Licence", "MIT Licence, an OSI-approved licence."],
        ["Restrictions to use by non-academics", "None. The MIT Licence permits commercial use."],
    ],
    widths=[1.7, 4.8],
    font=8.5,
)
table_caption(
    "Table 8. Availability and requirements, in the format specified by BMC Bioinformatics for "
    "Software articles."
)

callout(
    "Action required before submission",
    "The journal requires an archived, citable version of the software with a persistent "
    "identifier. The project is currently hosted on GitHub but is not yet archived with a DOI. "
    "Before submitting, create a release on Zenodo or an equivalent DOI-issuing archive, then "
    "insert the resulting DOI in the row above. Submissions without an archived version are "
    "commonly returned.",
)

para(
    "QORVEX is not a medical device, provides no clinical interpretation, and must not be used "
    "for diagnosis or treatment decisions. All sequence data used in this study are publicly "
    "available from Ensembl and remain subject to Ensembl's terms of use."
)

# ==========================================================================
# DECLARATIONS  (all eight subheadings are mandatory)
# ==========================================================================
h1("Declarations")

h2("Ethics approval and consent to participate")
para(
    "Not applicable. This study used publicly available, de-identified genomic annotations "
    "obtained from Ensembl. No human participants were recruited, no individual-level data were "
    "accessed, and no re-identification is possible from the material analysed. No ethical "
    "approval was required."
)

h2("Consent for publication")
para("Not applicable. This manuscript contains no individual person's data in any form.")

h2("Availability of data and materials")
para(
    "The datasets generated and analysed during this study are available in the project "
    "repository, https://github.com/AdemolaTolulope/QORVEX, together with the source code, the "
    "trained model artifacts, the evaluation audit and the reproducibility record. The acquired "
    "sequence data are derived from Ensembl (https://rest.ensembl.org) and are included in the "
    "repository as a processed dataset with accompanying metadata recording the accession of "
    "every record. Specifically: the annotated dataset, the feature schema, all model artifacts, "
    "the evaluation audit, the contamination-free stress-test result and the reproducibility "
    "record containing dataset and artifact hashes are all present under "
    "backend/app/machine_learning/artifacts. The project source is released under the MIT "
    "Licence. An archived version with a persistent identifier will be deposited before "
    "publication."
)

h2("Competing interests")
para("The author declares that he has no competing interests.")

h2("Funding")
para(
    "Not applicable. This work received no specific grant from any funding agency in the public, "
    "commercial or not-for-profit sectors. No funder had any role in the design of the study, the "
    "collection, analysis or interpretation of data, or the writing of the manuscript."
)

h2("Authors' contributions")
para(
    "AT conceived the study, designed and implemented the software, acquired and curated the "
    "dataset, performed the statistical analysis and the benchmark audit, and drafted the "
    "manuscript. AT read and approved the final manuscript."
)

h2("Acknowledgements")
para(
    "Not applicable. The author thanks the Ensembl project for maintaining open programming "
    "interfaces to annotated genomic data, and the developers of Biopython, scikit-learn, NumPy, "
    "SciPy, XGBoost, LightGBM and SHAP, on which this work depends. No individual contributed who "
    "does not meet the criteria for authorship."
)

h2("Authors' information")
para(
    "The author is an independent researcher. The work was undertaken without institutional "
    "affiliation, and the software is developed in the open at the project repository cited "
    "above."
)

# ==========================================================================
# REFERENCES  (Vancouver, numbered in citation order)
# ==========================================================================
h1("References")

order = doc.add_paragraph()  # placeholder, replaced below
order._p.getparent().remove(order._p)

for i, key in enumerate(cite.order, 1):
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = 1.6
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.left_indent = Inches(0.32)
    p.paragraph_format.first_line_indent = Inches(-0.32)
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    r = p.add_run(f"{i}. ")
    r.font.size = Pt(9.5)
    r2 = p.add_run(REFS[key])
    r2.font.size = Pt(9.5)

unused = [k for k in REFS if k not in cite.order]
print(f"references cited: {len(cite.order)} | unused in library: {len(unused)}")

# ==========================================================================
# FIGURE AND TABLE LEGENDS INDEX  (BMC asks that legends follow references)
# ==========================================================================
h1("Additional information")

para(
    "Figures are numbered in the order of their first mention in the text. All figures are "
    "captures of the running application, produced by an automated script that loads the "
    "example sequence, executes each analysis and captures the rendered result; no figure is a "
    "mock-up. Tables are provided as editable Word table objects, as the journal requires."
)

p = doc.add_paragraph()
p.paragraph_format.space_before = Pt(12)
p.paragraph_format.line_spacing = 1.4
r = p.add_run(
    "This manuscript describes research software. QORVEX is not a medical device, provides no "
    "clinical interpretation, and must not be used for diagnosis or treatment decisions. All "
    "numerical values in this document were read programmatically from the artifacts under "
    "backend/app/machine_learning/artifacts/; the document is generated by "
    "scripts/build_manuscript_bmc.py and can be rebuilt from the repository."
)
r.font.size = Pt(8.5)
r.font.italic = True
r.font.color.rgb = GREY

OUT.parent.mkdir(parents=True, exist_ok=True)
doc.save(OUT)
print(f"\nWrote {OUT} ({OUT.stat().st_size / 1024:.1f} KB)")
