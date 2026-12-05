# Publication kit

The repository is fully prepared and committed locally. Publishing is blocked by a
**token permission**, not by the code, the network, or the remote.

## Current state — PUBLISHED

| Item | Status |
| --- | --- |
| GitHub repository | **Live** — https://github.com/AdemolaTolulope/QORVEX |
| Default branch | `main` at commit `11b8fca` |
| Files | 133 |
| Visibility | Public |
| Clean clone verified | Yes — 133 files, model loads, inference runs, audit intact |
| Secrets in history or tree | 0 occurrences |

Verified by cloning into a fresh directory and loading the published artifacts:

```
model available : True
selected        : logistic_regression
features        : 131
records         : 120
audit verdict   : definitional_separation
training domain : 333 - 10257 nt
```

## The blocker that was resolved

The first push failed with **HTTP 403**. The token could authenticate, create a
repository and read contents, but lacked **Contents: Read and write** — a fine-grained
scope distinct from the permission that governs repository creation. Evidence collected:

```
GET  /repos/.../VERITAS-Bio/contents/   -> 200   read works
git clone (token as password)           -> OK    read works
PUT  /repos/.../contents/<file>         -> 403   "Resource not accessible by personal access token"
git push                                -> 403   "Permission ... denied"
POST /user/repos                        -> 201   creation works
```

After the permission was granted, the same probe returned `201` and the push succeeded.

> Note: `Resource not accessible by personal access token` is GitHub's message for a
> missing fine-grained scope. An earlier `404` on `GET /contents` was **not** a
> permission failure — the body read `"This repository is empty."`, which is correct
> for a repository with no commits.

## A second, unrelated obstacle

After the rebase, the push was rejected because the remote already contained two
commits — the leftovers of the write probe (`probe`, `remove probe`). The remote had
**zero files**, so nothing of value needed preserving; the local branch was rebased
onto it and pushed cleanly.

## Verification after pushing

```bash
git ls-remote origin main          # should list the commit
curl -s https://api.github.com/repos/AdemolaTolulope/QORVEX | grep -E '"size"|"pushed_at"'
```

Then confirm on GitHub that the README renders, the `evaluation_audit.json` artifact is
present under `backend/app/machine_learning/artifacts/`, and the Actions-free CI note in
the README matches what is actually configured.

## Security

The token supplied in chat should be treated as compromised: it appeared in plaintext in
a conversation transcript. It has been used only in-memory, was never written into the
repository or its git history (verified: 0 occurrences in both), and the temporary file
holding it has been shredded.

**Revoke or rotate it at <https://github.com/settings/tokens> once publishing is
complete**, regardless of whether the permission is fixed.

## What is on the remote

- `backend/` — FastAPI application, 192-test suite, all 14 model artifacts
- `frontend/` — React + TypeScript source (build output is gitignored)
- `scripts/` — acquisition, training, SHAP, audit, reproducibility
- `docs/DEVELOPMENT_LOG.md` — complete record including every defect found
- `datasets/processed/` — the 120-record annotated dataset and metadata

The Docker image is defined but **not build-tested** — there was no Docker daemon in the
build environment. Do not present it as verified until `docker build -t qorvex .` has run
and the container answers on `/api/system/health`.
