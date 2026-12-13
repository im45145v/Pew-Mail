---
name: run-checks
description: Exact commands to run Pew Mail's backend checks (syntax, import check, pytest) and frontend checks (oxlint, TypeScript build), and how to read GitHub Actions CI results with the gh REST API. Use before committing, before saying something passes, or when CI is red.
---

# Run Pew Mail checks

CI (`.github/workflows/ci.yml`) runs two jobs on every pull request and on pushes to `main`.
Run the same steps locally before you claim anything passes.

## Backend (Python 3.11)

```bash
cd backend
pip install -r requirements.txt          # needs libpq-dev for psycopg2 on Linux
python -m compileall -q app tests        # syntax only; works without dependencies
python scripts/check_imports.py          # imports every app module, lists ALL failures
python -m pytest -q --tb=short -rfE -p no:warnings
```

- `check_imports.py` prints `N/M modules import cleanly` and one line per failure with the
  file and line. Fix import errors before reading test failures; they cascade.
- `pytest.ini` adds `--cov=app --cov-report=term-missing`, so coverage prints after the
  results. Only `backend/tests/` is collected; the root `tests/` folder is not.
- One test file: `python -m pytest -q tests/test_validation_engine.py`. One test:
  `python -m pytest -q tests/test_staging_service.py::test_is_valid_status_transition`.
- `app/database/session.py` creates `sqlite:///test.db` when pytest is loaded; delete the stray
  `backend/test.db` if a run leaves one, and never commit it.
- If you are not allowed to install packages, run only `compileall` and say that imports and
  tests were not run.

## Frontend (Node 22)

```bash
cd frontend
npm ci
npm run lint        # oxlint, config in .oxlintrc.json
npm run build       # tsc -b && vite build
```

`npm run build` is the type check; there is no separate test runner yet.

## Read CI with the GitHub API

Only REST via `gh api` is assumed to work. Repo: `im45145v/pew-mail`.

```bash
# latest runs for a branch
gh api "repos/im45145v/pew-mail/actions/runs?branch=<branch>&per_page=5" \
  --jq '.workflow_runs[] | [.id, .head_sha[0:7], .status, .conclusion] | @tsv'

# runs for a pull request's head commit
SHA=$(gh api repos/im45145v/pew-mail/pulls/<number> --jq .head.sha)
gh api "repos/im45145v/pew-mail/commits/$SHA/check-runs" \
  --jq '.check_runs[] | [.name, .status, .conclusion] | @tsv'

# jobs of a run, then the log of one job
gh api repos/im45145v/pew-mail/actions/runs/<run_id>/jobs --jq '.jobs[] | [.id, .name, .conclusion] | @tsv'
gh api repos/im45145v/pew-mail/actions/jobs/<job_id>/logs \
  | grep -E "modules import|passed|failed|FAILED|ERROR|error TS|×" | head -80
```

The backend job's summary line looks like `5 failed, 44 passed, 6 errors in 2.29s`; the
`-rfE` flag lists each `FAILED` and `ERROR` with its reason just above it. The frontend job
fails at the first failing step (`npm ci`, `lint` or `build`).

## Reporting

Quote the actual summary lines (import count, pytest totals, lint/build result) and the run
id or commit sha you read. Never report "passes" from a run you did not see finish.
