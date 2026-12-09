# QORVEX Development Log

This log records operations that were **actually executed and verified** during the
build of QORVEX. It is not a plan. Entries are appended as work completes.

Environment (verified): Python 3.13.18, Node 20.20.2, 2 vCPU, ~2 GB RAM, 21 GB disk,
no Docker daemon, passwordless sudo, outbound HTTPS to PyPI/npm/GitHub/NCBI/Ensembl/RCSB.

---

## Phase 1 — Scientific planning and architecture

| Item | Status | Evidence |
| --- | --- | --- |
| Requirements decomposed into 15 phases and module map | Done | Repository scaffold (41 directories) |
| Scientific-safety constraints encoded as code-level rules | Done | Disclaimers in ORF, protein, variant, structure modules |
| Dependency set installed into `.venv` | Done | `requirements.lock.txt` (biopython 1.88, sklearn 1.9.1, xgboost 3.4.1, lightgbm 4.7.0, shap 0.54.1, reportlab 5.1.3, fastapi 0.165.0) |

## Phase 3 — Bioinformatics engine (sequence → protein)

All modules below were imported and executed in `.venv`; results quoted are real.

| Module | Verification performed | Actual result |
| --- | --- | --- |
| `sequence/iupac.py` | Reverse complement vs Biopython on a 500 nt random sequence | Exact match |
| `sequence/iupac.py` | RNA tables | Bug found and fixed: `_RNA_EXPANSION`/`_RNA_COMPLEMENT` replaced `T→U` in values but not keys, so `U` was rejected. Now `IUPAC_RNA` keys = `A B C D G H K M N R S U V W Y`. `validate_sequence("ACGU")` → valid RNA |
| `sequence/validation.py` | FASTA + raw parsing, DNA/RNA detection, invalid-character reporting | `>s1` + `>s2` parsed; `ACGU` valid; `ACGTX` invalid with `{'X': 1}` |
| `sequence/analysis.py` | Composition, GC/AT skew, sliding-window GC, k-mers, complexity, DUST | Executed; two numerical defects fixed (trinomial k-mer count formula, DUST denominator) |
| `translation/genetic_code.py` | Standard table (independent transcription) vs Biopython table 1 | Forward table and stop set identical |
| `translation/engine.py` | Six-frame translation vs `Bio.Seq.translate` on 500 nt random DNA | All 6 frames identical |
| `translation/engine.py` | Ambiguous codons | `GCN→A`, `AAR→K`, `TAR→X`, `NNN→X` |
| `orf/detector.py` | Vectorised six-frame ORF detection | `ATG + 20×GCT + TAA` → complete ORF, nt 4–69, 21 aa; reverse-complement construct → complete ORF on `-1` |
| `orf/detector.py` | Nested/overlap relation annotation | Parent ORF back-filled for cross-frame containment |
| `protein/properties.py` | Own implementation vs Biopython `ProteinAnalysis` | MW Δ0.005 Da; pI Δ0.008; instability 0.0; GRAVY 0.0; aromaticity 0.0; SS fractions 0.0 |
| `protein/properties.py` | Instability index | Bug found and fixed: `DIWV` is a nested dict and the formula needs the `10/length` factor. Now exact |
| `variants/aligner.py` | Anchored affine-gap global alignment | Exact DP under 4 M cells; anchored above that |
| `variants/caller.py` | SNV/mnv/indel calling + HGVS 3′ normalisation | Verified on 9 engineered variants (below) |
| `variants/grantham.py` | Grantham (1974) distance | Ala→Val = 64.43 |
| `transcription/engine.py` | Transcription + Nussinov-style RNA folding | `GGGGAAAACCCC` → `((((....))))`, ΔG proxy −12.0; 300 nt folded in 0.23 s |
| `structures/lookup.py` | RCSB PDB search + download + upload validation | Live: `sp|P69905` → 6 real haemoglobin entries (1FDH, 3S48, 8WXW…); 1HHO downloaded, 2 396 atoms |

### Variant classification matrix (verified outputs)

Reference: `GGG + ATG + 40×GCT + TAA + CCC` (132 nt, auto-detected CDS nt 4–129).

| Engineered change | Called variant | Consequence | HGVS |
| --- | --- | --- | --- |
| `TAA→TAG` at stop | SNV 128 A>G | synonymous | `c.126A>G`, `p.Ter42=` |
| `GCT→GTT` (Ala2) | SNV 7 C>T | missense | `c.5C>T`, `p.Ala2Val` |
| `GCT→TAA` (Ala2) | MNV 6 GCT>TAA | nonsense | `c.4_6delinsTAA`, `p.Ala2Ter` |
| `GCT→GCC` (Ala2) | SNV 8 T>C | synonymous | `c.6T>C`, `p.Ala2=` |
| `ATG→GTG` (start) | SNV 3 A>G | start_loss | `c.1A>G`, `p.Met1Val` |
| `TAA→CAA` (stop) | SNV 126 T>C | stop_loss | `c.124T>C`, `p.Ter42Glnext*?` |
| 1 nt deletion | deletion 10 C>- | frameshift | `c.8del`, `p.Ala3fsTer?` |
| 3 nt insertion `TTT` | insertion 9 ->TTT | in_frame_insertion | `c.6_7insTTT`, `p.Ala3_Ala4insF` |
| 3 nt deletion `GCT` | deletion 123 GCT>- | in_frame_deletion | `c.121_123del`, `p.Ala41del` |

## GitHub publication status

Re-probed at build start: no `gh` CLI, no git global config, no SSH keys, no token
environment variables, no credential files. The GitHub connector is not available in
this conversation. Anonymous `git ls-remote` to github.com succeeds, so the network is
not the blocker — **authentication is**. Publication remains blocked until credentials
are supplied; the local repository is being prepared for a one-command push.

## Defects found and fixed (real, not hypothetical)

1. `IUPAC_RNA` rejected `U` (key/value replacement bug) — fixed.
2. DUST complexity denominator used all window positions instead of valid triplets — fixed.
3. Distinct k-mer upper bound used a recursive partition formula that over-counted — replaced with a multinomial enumeration — fixed.
4. `instability_index` returned 0 for every input (nested-dict lookup + missing ×10 factor) — fixed.
5. Nussinov traceback used `0` as both "split" and "unset", producing wrong structures — replaced with distinct choice codes — fixed.
6. ORF `is_nested` could be true with `parent_orf_id = None` for cross-frame containment — fixed.

---

# Phase 4–8: dataset acquisition, real training, and the frontend

## Dataset acquisition (real Ensembl data)

The first acquisition attempt ran serially against Ensembl REST and was far too slow
(~6.5 s per lookup). Two genuine defects were found and fixed:

7. **Biotype mismatch.** `lookup/symbol` returns `lncRNA` for MALAT1, not `lincrna`.
   Every lincRNA record was being rejected as `biotype_mismatch`. Fixed by accepting an
   explicit set of Ensembl biotype strings per class.
8. **Serial fetching.** Replaced with a bounded thread pool plus a disk-backed JSON
   response cache, making the run resumable. Runtime fell from an estimated >1 h to
   370 s for 657 requests (5 HTTP errors, retried).

Final dataset: **120 records — 70 coding (canonical CDS), 35 lincRNA, 15 processed
pseudogene.** Rejections are recorded honestly in `dataset_metadata.json`
(80 `symbol_not_found`, 10 `biotype_mismatch`, 4 `too_long`, 1 `duplicate_sequence`).

## Training (all six models) and the finding that matters

`scripts/train_models.py --quick` trained logistic regression, random forest, extra
trees, SVM-RBF, XGBoost and LightGBM on a homology-aware grouped split
(82/14/24). **Every model scored PR-AUC = 1.0000 and ROC-AUC = 1.0000 on held-out data.**

That result is a defect signal, not an achievement, so it was investigated rather than
published. `scripts/audit_models.py` was written to test a falsifiable question: can the
label be recovered from a single definitional statistic?

- `longest_orf_nt / record_length` separates the classes with **no overlap**:
  coding 0.967–1.000, non-coding 0.047–0.755, gap 0.2122.
- A single threshold rule on that statistic reaches **100.0 % accuracy**.

The cause is definitional: Ensembl canonical CDS records *are* one uninterrupted open
reading frame spanning essentially the whole record, while annotated lncRNA and
processed-pseudogene transcripts are not. The classifier was partly re-deriving how the
training data was constructed. This is confirmed independently by SHAP, whose top
feature is `longest_orf_length_fraction` (mean |SHAP| 1.19, next 0.62).

**Mitigation and honest reporting.** A fragment stress test scores fixed 300-nt windows,
which destroys the whole-record boundary cue.

**Correction (later entry).** The first version of this test fragmented all 120 records
(720 fragments) — including the 82 training records — and reported PR-AUC 0.9093,
ROC-AUC 0.8900, F1 0.8082. It was described here as "the defensible numbers". That was
wrong: fragments of memorised records are not held-out data. The split was reconstructed
from the recorded seed using the project's own `build_groups()`/`split_dataset()`, which
reproduced the recorded 82/14/24 partition exactly, and the test was repeated on the 24
held-out records only (164 fragments): **PR-AUC 0.8984, ROC-AUC 0.8453, F1 0.7861,
MCC 0.4792**. The 0.0447 ROC-AUC difference is the contribution of memorisation. The
held-out figures are the defensible ones. See `fragment_holdout_evaluation.json`.

The finding is persisted to `evaluation_audit.json` and
`fragment_holdout_evaluation.json`, served through `/api/ml/status` and
`/api/ml/benchmark`, rendered in the ML workspace, and injected into the Results section
of every generated PDF that cites the benchmark. The abstract is never allowed to state
"PR-AUC 1.0000" without the accompanying explanation.

A defensible benchmark would need sequences whose ORF structure is *not* definitional —
unannotated genomic windows with independent experimental evidence (Ribo-seq,
proteomics). That is recorded as a limitation, not glossed over.

## ML defects found and fixed

9. **Degenerate SHAP.** `predict_sequences` passed the prediction batch as the SHAP
   background. For a single sequence the reference *was* the explained point, so every
   attribution was exactly 0.0. Fixed by persisting `shap_background.npy` (80 rows drawn
   from the training distribution) and refusing to explain without a real background.
10. **Contract mismatch.** The explainer returned `top_contributions` while the service
    read `contributions`, so `top_features` was always empty. Fixed and verified: a
    submitted CDS now returns 12 non-zero attributions led by
    `longest_orf_length_fraction` (+1.3582).
11. **No domain guard.** The training set contains nothing shorter than 333 nt, yet a
    117-nt fragment was scored as 0.745 "coding" with no warning. Fixed by recording
    `training_domain` in the metrics artifact and flagging `out_of_domain` with an
    explicit extrapolation note on the prediction.
12. **A test caught a missing field.** `model_info()` did not expose `training_domain`,
    so the guard was silently inert through the API. Fixed.

Test count: **174 → 182** (8 new integrity tests in `tests/unit/test_ml_integrity.py`
covering unavailable-state honesty, degenerate-background refusal, the domain guard, the
attribution contract, and the audit's verdict).

## Frontend (Phase 8)

Complete React 18 + TypeScript application, built and served by FastAPI:

- Landing page with animated DNA helix, molecular motif and the integrity manifesto.
- App shell: collapsible sidebar, ten working modules, live sequence context.
- Nine workspace pages: Overview, Sequence Intelligence, Transcription & Translation,
  ORF Explorer, Protein Intelligence, Variant Analysis, Machine Learning,
  Model Benchmarking, Research Reporting, Documentation.
- Shared components: `ui.tsx` primitives, `Plot.tsx` (themed Plotly wrapper),
  `MolecularViewer.tsx` (3Dmol with provenance labels and style controls),
  `EvaluationAudit.tsx` (circularity audit visualisation + banner).
- `src/lib/api.ts` was rewritten against the **verified** response shapes after an
  initial version was found to assume field names that did not exist.

Defects found and fixed:

13. `tsconfig` files were missing entirely — no type checking was possible. Added
    project references for app and node configs.
14. `api.ts` methods did not exist (`api.validateSequence`, `api.health`,
    `api.mlStatus`, `api.listReports`, `api.sequenceAnalysis`); the client is namespaced
    (`api.analysis.validate`, `api.system.health`, …). Rewritten to the real contracts.
15. `Overview.tsx` consumed a flat shape that the API never returns. Rewritten against
    the nested `analysis.*` payload.
16. `StaticFiles(html=True)` does not perform SPA fallback — every client route 404'd on
    hard refresh (`/workspace/ml` → 404). Replaced with an `/assets` mount plus a
    catch-all that returns `index.html`, with path-traversal guarding.
17. Plotly typing errors (`titlefont`, `markers+text`) and undefined-metric datum errors
    fixed.

Build: `tsc --noEmit` clean, `vite build` clean (Plotly 4.7 MB is inherent to the full
library; code-split into its own chunk).

## Live verification (HTTP, not TestClient)

Eleven stages exercised against the running server:

| # | Stage | Result |
| --- | --- | --- |
| 1 | validate | DNA 444 nt, valid |
| 2 | composition | GC 56.08 %, skew 0.0924, complexity 0.938 |
| 3 | transcription | mRNA 444 nt, structure predicted |
| 4 | translation | complete, 147 aa, stop TAA @441 |
| 5 | ORF discovery | 12 ORFs, 4 complete, 10 nested, longest 444 nt |
| 6 | protein | 15 998.4 Da, pI 6.74, GRAVY 0.014 |
| 7 | variants | 1 variant, missense |
| 8 | ML predict | P(coding) 0.9946, in-domain, 12 SHAP features |
| 9 | report PDF | 486 013 B, 10 sections, 6 figures, 26 references |
| 10 | data export | 9 files + ZIP |
| 11 | download | HTTP 200, `application/pdf`, 11 pages verified with pypdf |

SPA routes `/`, `/workspace/overview`, `/workspace/ml`, `/workspace/orf`,
`/workspace/docs`, `/workspace/reports` all return 200; `/api/system/health` reports
`ok` with the model loaded.

## Build-memory failure (found and fixed)

`npm run build` was **OOM-killed** on the 2 CPU / ~2 GB host after minifying the
4.7 MB full Plotly bundle, and the kill wiped `dist/`, leaving the served application
broken. Two fixes:

18. Switched `plotly.js-dist-min` (4.7 MB) → `plotly.js-basic-dist-min` (1.19 MB). All
    traces used by the application — `scatter`, `bar`, `histogram`, `pie`, `box` — are
    present in the basic bundle, verified by inspecting the built file.
19. Raised the Node heap for the build (`--max-old-space-size=1400`) so 3Dmol's 588 kB
    minification has headroom.

Result: build time 7.8 s (from >350 s then killed), largest chunk 1.2 MB (from 4.7 MB),
28 emitted assets.

## API 404 contract (found and fixed)

20. The SPA catch-all also swallowed unknown `/api/*` paths, returning **HTML with
    HTTP 200** for `GET /api/doesnotexist`. Any client calling a mistyped endpoint would
    have received a 200 and a web page. Fixed by raising `NotFoundError` for `api/`
    prefixes; verified `GET /api/doesnotexist` → `404` with
    `{"error":{"code":"not_found",...}}` while client routes still return `index.html`.

## Final verification

| Check | Result |
| --- | --- |
| Test suite | **182 passed** |
| TypeScript | `tsc --noEmit` clean |
| Production build | clean, 28 assets, 1.2 MB largest chunk |
| OpenAPI | 32 API paths |
| `GET /api/system/health` | `ok` — database, model, storage all true |
| `GET /api/system/dataset` | 120 records (70 coding / 50 non-coding) |
| `GET /api/analysis/genetic-codes` | 27 tables |
| `GET /api/ml/benchmark` | 6 models, audit = `definitional_separation` |
| `GET /api/ml/shap` | LinearExplainer, top = `longest_orf_length_fraction` |
| `GET /api/reports/references` | 26 total / 23 verified / 3 flagged |
| `GET /api/doesnotexist` | 404 JSON envelope `not_found` |
| SPA `/`, `/workspace/ml`, `/workspace/orf` | 200 `text/html` |

## White background: missing PostCSS config (found and fixed)

The deployed application rendered as an **unstyled white page**. The cause was not the
theme: `frontend/postcss.config.js` had never been created. Tailwind and Autoprefixer
were installed in `package.json` but nothing invoked them, so Vite passed `src/index.css`
through untouched.

The emitted stylesheet therefore contained the raw directives:

```css
body{@apply bg-bg-primary text-ink-primary font-sans antialiased; ...}
```

`@apply` is a Tailwind directive, not CSS. The browser discards it as an unknown at-rule
and throws away the whole declaration block, so `background-color` was never set and the
document fell back to the default white canvas. Every `@tailwind base/components/utilities`
directive was dead for the same reason, which is why *all* styling was missing rather than
just the body colour.

Evidence of the fix:

| | Before | After |
| --- | --- | --- |
| `@apply` / `@tailwind` in bundle | present (unprocessed) | 0 |
| Built CSS size | 37 559 B (mostly dead) | 74 885 B (real utilities) |
| `body` background | not set | `rgb(7 17 31)` = `#07111F` |
| Design tokens resolving | 0 of 7 | 7 of 7 |
| `@font-face` blocks | — | 40 (36 woff2 emitted) |

The same class of failure also silently disabled the fonts and every component class
(`qorvex-panel`, `qorvex-btn-primary`, `qorvex-table`, …), which is why the page looked
entirely unstyled rather than merely light-themed.

### Regression guard

`backend/tests/unit/test_frontend_build.py` (10 tests) asserts on the emitted artifacts:

- `postcss.config.js` exists and registers Tailwind;
- no `@apply` / `@tailwind` / `@layer` survives into the built CSS;
- the `body` rule carries the dark background token;
- all seven design tokens resolve to concrete `rgb()` values;
- component classes and `@font-face` assets are emitted;
- `index.html` links a stylesheet that actually exists on disk.

The guard was validated by deleting the config, rebuilding, and confirming **5 tests fail**
with the white-background signature, then restoring it. Full suite: **182 → 192 passed**.

---

## Defect: spurious 422 on "Load example" (found via screenshot automation)

**Symptom.** Driven by Playwright, loading the example sequence on the Overview page
produced `POST /api/analysis/sequence -> 422` with
`"FASTA record 'seq_1' does not contain any sequence characters."` The UI then
rendered correctly, so nothing was visibly wrong.

**Capture.** Wrapping `window.fetch` recorded two requests in sequence — one with
`len=0`, then one with `len=508`. Both originated from the same `queryFn` in
`Overview.tsx`, confirmed from the JavaScript stack captured at call time.

**Cause.** The Overview page observes a React Query keyed on the shared sequence:

```tsx
queryKey: ['overview-composition', sequence, molecule],
queryFn: () => api.analysis.sequence(sequence, 100, undefined, molecule),
enabled: hasSequence && molecule !== 'protein',
```

When the workspace sequence changes, React Query can observe the query in the
intermediate state where `enabled` has been re-evaluated on a stale render while the
fetcher closes over the new value, or vice versa. The result is a single request with
an empty payload. `enabled` alone is not a sufficient guard for a fetcher that closes
over reactive state.

**Fix.** Re-check inside the fetcher as well, and disable retry so a genuinely invalid
request is not repeated:

```tsx
queryFn: () => {
  if (!hasSequence) throw new Error('no sequence loaded')
  return api.analysis.sequence(sequence, 100, undefined, molecule)
},
enabled: hasSequence && molecule !== 'protein',
retry: false,
```

**Verification.** All eleven workspace routes plus the example load: **0 failed
requests, 0 console errors**. Before the fix: 1 request failing with 422.

**Regression guard.** Three tests added to
`backend/tests/unit/test_frontend_build.py::TestQueryGuards`:

- the Overview fetcher must contain the empty-sequence guard;
- the guarded query must set `retry: false`;
- every `useQuery` in `frontend/src/pages/` that calls a workspace-dependent
  endpoint must carry an `enabled` guard (parameterless catalog/status endpoints are
  allow-listed).

The first two were validated by a negative control: removing the guard makes the test
fail; restoring it makes it pass.

**Note on the third test.** The first draft of the static check flagged
`TranscriptionPage.tsx` and `ReportsPage.tsx`. Both were false positives — they fetch
`api.analysis.geneticCodes`, `api.reports.references` and `api.ml.status`, which take
no sequence input. The check was narrowed to allow-list parameterless endpoints rather
than relaxing the assertion.

## Screenshots

`scripts/capture_screenshots.py` drives the live server with Playwright and captures
seventeen images into `docs/screenshots/`. The script performs real interactions
(load example, run each analysis, generate a PDF) so the captures show computed
results rather than empty call-to-action panels. Images are quantised to a 256-colour
palette, which cut the set from 3.81 MB to 1.47 MB (−61%) with no visible loss on the
dark UI, and kept as PNG so text stays sharp in GitHub's renderer.
