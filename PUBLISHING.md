# Publication kit

The repository is fully prepared and committed locally. Publishing is blocked by a
**token permission**, not by the code, the network, or the remote.

## Current state

| Item | Status |
| --- | --- |
| Local git repository | Initialised on branch `main` |
| Commit | `067bd91` — 132 files, 36 606 insertions |
| Remote | `https://github.com/AdemolaTolulope/QORVEX.git` (configured) |
| GitHub repository | **Created** — https://github.com/AdemolaTolulope/QORVEX (empty) |
| Secrets in history or working tree | 0 occurrences |
| Push | **Blocked — HTTP 403** |

## The exact blocker

The supplied fine-grained token authenticates correctly and can create a repository,
but it holds **Contents: Read** without **Contents: Read and write**. Evidence:

```
GET  /repos/AdemolaTolulope/VERITAS-Bio/contents/      -> 200   (read works)
git clone https://x-access-token:***@github.com/...     -> OK   (read works)
PUT  /repos/.../contents/<file>                        -> 403   "Resource not accessible by personal access token"
git push                                               -> 403   "Permission to AdemolaTolulope/VERITAS-Bio.git denied"
POST /user/repos                                       -> 201   (creation works)
```

`Resource not accessible by personal access token` is GitHub's message for a missing
fine-grained scope. Repository creation succeeded because that is governed by a
different permission than writing files.

## Fix (required before publishing)

Update the token's permissions at
<https://github.com/settings/personal-access-tokens>:

1. Open the token used for this attempt.
2. Under **Repository permissions**, set **Contents → Read and write**
   (this is the one that matters).
3. Under **Repository access**, ensure the newly created `AdemolaTolulope/QORVEX`
   repository is included. Selecting *All repositories* also covers it.
4. Save, then either supply the new token or push manually:

```bash
cd QORVEX
git push -u origin main
```

Git will prompt for credentials; use your GitHub username and the token as the
password (`x-access-token` also works as the username).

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

## What to expect once the push succeeds

The remote will contain:

- `backend/` — the full FastAPI application and 192-test suite
- `frontend/` — the React + TypeScript source (build output is gitignored)
- `scripts/` — acquisition, training, SHAP, audit, reproducibility
- `docs/DEVELOPMENT_LOG.md` — the complete record, including every defect found
- `backend/app/machine_learning/artifacts/` — the seven trained models, metrics,
  SHAP background, evaluation audit and reproducibility record
- `datasets/processed/` — the 120-record annotated dataset and its metadata

The Docker image is defined but untested; there was no Docker daemon in the build
environment. Do not present it as verified until `docker build -t qorvex .` has been run
and the container responds on `/api/system/health`.
