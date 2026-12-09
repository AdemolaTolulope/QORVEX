# QORVEX — Quality-aware Open Reading Frame and Variant Exploration Engine

**Beyond Sequence Translation. Toward Intelligent Molecular Interpretation.**

QORVEX is a full-stack computational-biology platform for nucleotide sequence analysis.
It combines a deterministic, cross-validated sequence engine with trained machine-learning
models that estimate coding potential from sequence features alone — and it is built so
that every result states precisely what it does and does not establish.

---

---

## Screenshots

Every image below is a real capture of the running application, taken by
`scripts/capture_screenshots.py` with Playwright against a live server. The script
loads the built-in example sequence, clicks the actual analysis buttons, and waits
for results to render — no mockups or edited compositions.

| | |
| --- | --- |
| ![Landing page](docs/screenshots/01-landing.png) | ![Workspace overview](docs/screenshots/02-overview.png) |
| **Landing page** | **Overview** — live composition statistics for the loaded sequence |
| ![ORF Explorer](docs/screenshots/05-orf-explorer.png) | ![Protein Intelligence](docs/screenshots/06-protein-intelligence.png) |
| **ORF Explorer** — 17 ORFs across six frames with completeness classes | **Protein Intelligence** — physicochemical panel, cross-checked against Biopython |
| ![Machine Learning](docs/screenshots/07-machine-learning.png) | ![Research Reporting](docs/screenshots/09-research-reporting.png) |
| **Machine Learning** — prediction, attribution and the evaluation audit | **Research Reporting** — generated PDF, 10 sections, 6 figures, 26 references |

### The evaluation audit, as the user sees it

![Evaluation audit panel](docs/screenshots/07b-evaluation-audit.png)

This panel renders directly beneath the model's perfect scores. It shows the
definitional probe, the trivial one-threshold baseline at 100 % accuracy, and the
held-out stress test with the contamination warning attached. A user cannot reach
the headline result without reading why it should not be taken at face value.

Full-resolution captures, including full-page views of the longer panels, are in
[`docs/screenshots/`](docs/screenshots).

The **Machine Learning** panel is the one worth opening first. It carries the
evaluation audit inline, so the perfect scores are shown next to the reason they
should not be taken at face value.

## What it does

| Module | Capability |
| --- | --- |
| **Sequence Intelligence** | IUPAC-aware ingestion, composition, GC/AT skew, sliding-window GC, k-mer Shannon entropy, linguistic complexity, DUST low-complexity scoring |
| **Transcription & Translation** | DNA↔mRNA conversion, reverse complement, Nussinov-style RNA secondary-structure heuristic, six-frame translation across all 27 NCBI genetic codes |
| **ORF Explorer** | Vectorised six-frame ORF discovery, complete/partial/internal classification, nesting and overlap annotation, transparent weighted ranking with per-ORF score decomposition |
| **Protein Intelligence** | Molecular weight, monoisotopic mass, isoelectric point, instability index, GRAVY, aromaticity, aliphatic index, extinction coefficients, net charge, hydropathy profile — each cross-validated against Biopython with the deviation displayed |
| **Variant Analysis** | Affine-gap global alignment, SNV/MNV/indel normalisation, HGVS notation, consequence classification (synonymous, missense, nonsense, start/stop loss, frameshift, in-frame indel) |
| **Machine Learning** | Six trained classifiers on Ensembl-annotated data, homology-aware grouped splits, calibration, SHAP attribution, and a published evaluation audit |
| **Model Benchmarking** | Side-by-side metrics across all estimators, cross-validated mean ± std, training cost, reproducibility record |
| **3D Structure Viewer** | 3Dmol.js with explicit provenance labelling (experimental / predicted / uploaded / illustrative) and style + colour controls |
| **Research Reporting** | Deterministic IMRaD PDF generation with server-rendered figures, tables and a 26-entry verification-tracked reference library |
| **Data Export** | Nine CSV/FASTA artifacts plus a ZIP bundle with a parameter manifest |

---

## Quick start

### Docker (recommended)

```bash
docker build -t qorvex .
docker run --rm -p 8000:8000 qorvex
# open http://localhost:8000
```

### Local development

```bash
# backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --app-dir backend --reload --port 8000
# API docs: http://localhost:8000/api/docs

# frontend
cd frontend
npm install
npm run dev        # http://localhost:5173, proxies /api to :8000

# production build, served by FastAPI at /
npm run build
```

### Reproducing the model from scratch

```bash
# 1. acquire annotated sequences (Ensembl GRCh38): ~6 minutes, resumable cache
python scripts/acquire_dataset.py --per-class 70

# 2. train the six-model zoo
python scripts/train_models.py --quick

# 3. attribute the selected model
python scripts/generate_shap.py

# 4. audit the benchmark for definitional circularity
python scripts/audit_models.py

# 5. verify
pytest backend/tests -q          # 182 tests
```

---

## The evaluation audit

A perfect benchmark score is a warning sign, not a trophy. QORVEX ships the audit that
tests this.

Training on 70 canonical CDS records and 50 annotated lncRNA / processed-pseudogene
transcripts yields **PR-AUC 1.0000** for all six models. `scripts/audit_models.py`
establishes why, and the reason is uncomfortable:

- `longest_orf_nt / record_length` separates the two classes with **no overlap**
  (coding 0.967–1.000; non-coding 0.047–0.755).
- A single-threshold rule on that one statistic achieves **100.0 % accuracy**.

Ensembl canonical CDS records *are* one uninterrupted open reading frame by
construction, so the classifier was partly re-deriving how the training set was built.
SHAP confirms this independently: the top feature is `longest_orf_length_fraction`
(mean |SHAP| 1.19, next-highest 0.62).

Scoring fixed **300-nt fragments** instead destroys the whole-record boundary cue.

An earlier version of this test fragmented **all 120 records**, including the 82 the
model trained on, and reported ROC-AUC 0.8900. Fragments of memorised records are not
held-out data, so that figure was optimistic. The test was re-run on fragments drawn
only from the 24 **held-out** records:

| Metric | Whole records | Fragments, all 120 records (contaminated) | Fragments, held-out only (n = 164) |
| --- | --- | --- | --- |
| PR-AUC | 1.0000 | 0.9093 | **0.8984** |
| ROC-AUC | 1.0000 | 0.8900 | **0.8453** |
| F1 | 1.0000 | 0.8082 | **0.7861** |
| MCC | 1.0000 | 0.5709 | **0.4792** |

The gap between the last two columns — **0.0447 ROC-AUC** — is what memorisation was
worth. **The held-out column is the defensible one.** The contaminated column is shown
only because earlier releases published it, and the middle column must never be quoted
as transferable performance.

The held-out figures themselves still overstate field performance: a 300-nt window from
inside a coding sequence is usually still in-frame and stop-free, so residual definitional
signal survives. These bound the claim from above.

This finding is persisted to `artifacts/evaluation_audit.json` and
`artifacts/fragment_holdout_evaluation.json`, served through the API,
rendered in the ML workspace with its own visualisation, and injected into the Results
section of any generated report that cites the benchmark. The interface will not show
"PR-AUC 1.0000" without the explanation attached.

A defensible coding-potential benchmark requires sequences whose ORF structure is not
definitional — unannotated genomic windows with independent experimental evidence
(Ribo-seq, proteomics, mass spectrometry). That is recorded as a stated limitation.

---

## What QORVEX refuses to claim

These constraints are enforced in code and stated in the interface.

- **No clinical interpretation.** Variant consequences are molecular descriptions.
  QORVEX never assigns pathogenic or benign significance and is not a diagnostic device.
- **No proven function from prediction.** A high coding-potential probability is a
  statistical statement about annotation patterns in the training data. It is not
  evidence that a sequence is translated, expressed, or functional.
- **No experimental structure validation.** Structures are third-party deposited
  coordinates or files you uploaded. An unrelated protein is never rendered as if it
  represented your sequence, and every structure carries a provenance label.
- **No gene-expression inference.** Coding potential does not measure transcription rate,
  RNA stability, or protein abundance.
- **The longest ORF is not a gene.** Open reading frames occur by chance in any
  sufficiently long nucleotide sequence.
- **Predictions outside the training domain are flagged.** The training set contains
  nothing shorter than 333 nt; a shorter input is returned with an explicit
  extrapolation warning rather than a silent score.

---

## Architecture

```
backend/app/
├── bioinformatics/
│   ├── sequence/       IUPAC, validation, composition, complexity
│   ├── translation/    27 NCBI genetic codes, frame translation
│   ├── transcription/  DNA→mRNA, RNA secondary structure
│   ├── orf/            six-frame detection, nesting, scoring
│   ├── protein/        physicochemical properties, hydropathy
│   ├── variants/       alignment, normalisation, consequences
│   └── structures/     identifier resolution, PDB retrieval
├── machine_learning/
│   ├── data/           Ensembl acquisition (cached, concurrent)
│   ├── features/       131-feature extraction
│   ├── training/       model zoo, grouped splits, metrics
│   └── explainability/ SHAP
├── reporting/          IMRaD generator, exports, references
├── api/                FastAPI routers (33 endpoints)
├── services/           orchestration layer
└── main.py
frontend/src/           React 18 + TypeScript + Tailwind + Plotly + 3Dmol
scripts/                acquisition, training, SHAP, audit
docs/                   development log, methodology, validation, user guide
```

---

## Testing

```
182 tests passing
├── sequence validation, composition, complexity
├── translation against Biopython across genetic codes
├── ORF classification and nesting
├── protein properties against Biopython (Δ displayed)
├── variant consequence matrix (9 engineered variants)
├── API contracts and error envelopes
└── ML integrity: unavailable-state honesty, degenerate-background refusal,
    domain guard, attribution contract, audit verdict
```

---

## Data provenance and attribution

- **Sequences:** Ensembl REST API, *Homo sapiens* GRCh38 — canonical protein-coding CDS
  (positives) versus annotated lncRNA and processed-pseudogene transcripts (negatives).
  Subject to Ensembl terms of use. Not redistributed with this software.
- **Structures:** RCSB Protein Data Bank, under depositors' terms.
- **Genetic codes:** NCBI translation tables.
- **Reference implementation for cross-validation:** Biopython.

---

## Citation

```
QORVEX: Quality-aware Open Reading Frame and Variant Exploration Engine.
Computational Biology Research Software, version 1.0.0.
```

QORVEX claims no journal publication and no DOI. Cite the software record above or the
repository until peer-reviewed publication exists.

---

## License and scope

Independent computational-biology research software. **Not a medical device. Not for
clinical decision-making.** See `LICENSE`.
