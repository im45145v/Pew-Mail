# Pew Mail — guide for Claude Code

## What this product is for

Pew Mail is an AI-assisted studio for making and sending HTML emails without writing HTML.
It is aimed at college committees, student clubs, hackathon and event organisers, developer
communities and small businesses who send announcements, invitations, newsletters and
sponsorship outreach. A user describes the email in plain language; the assistant **PewPew**
turns that into a structured email document, which is rendered to MJML and then HTML.

Intended workflow (docs/PRODUCT_SPEC.md): Create → Design → Edit → Validate → Stage → Test →
Approve → Send → Archive. Core promises: brand memory per organisation, version history for
every email, and **no email reaches real recipients by accident** (test before production,
explicit approval). Keep it simple; it is not an enterprise marketing-automation suite.

## Repo map

```
backend/                 FastAPI + SQLAlchemy 2 (Python 3.11 in CI)
  app/main.py            mounts routers: /emails, /ai, /google  (no /api prefix)
  app/api/               email/router.py, email/google_router.py, email/staging_router.py,
                         ai/router.py, contacts/router.py
  app/ai/                PewPew: service.py (prompts), provider.py (OpenAI-compatible via httpx),
                         skills.py (skill registry), context.py (brand/project context),
                         document_operations.py (validated edits to the email document)
  app/services/email/    rendering.py (document → MJML → HTML), validation.py, staging.py,
                         approval.py, test_delivery.py, preview.py, google_integration.py
  app/services/contacts/ contact_service.py, personalization_service.py
  app/models/            SQLAlchemy models; email models in app/models/email/
  app/core/              config.py (pydantic-settings), security.py (Fernet token encryption)
  tests/                 pytest suite run by CI (pytest.ini: testpaths = tests)
  scripts/check_imports.py  imports every module under app/ and lists all failures
  alembic/               env.py only; there are no migration versions yet
frontend/                React 19 + TypeScript + Vite; lint is oxlint
  src/features/email-editor/  block editor, canvas, properties, AI chat panel, types.ts
  src/features/testing-lab/   testing lab UI
  src/features/contacts/      contacts UI (services.ts is a mock client)
ai_skills/               YAML skill write-ups + registry.json (see "Known gaps")
docs/                    product, architecture, roadmap, milestone reports (treat as claims)
tests/                   older copy of some backend tests; CI does not run this folder
.github/workflows/ci.yml backend import check + pytest; frontend lint + build
```

## Checks

Backend (from repo root):

```bash
cd backend && pip install -r requirements.txt && python scripts/check_imports.py && python -m pytest -q
```

CI also runs `python -m compileall -q app tests` and
`python -m pytest -q --tb=short -rfE -p no:warnings`.

Frontend:

```bash
cd frontend && npm ci && npm run lint && npm run build
```

Use the `run-checks` skill for reading CI results through the GitHub API.

## Conventions

- **Portable column types.** Models use `from sqlalchemy import Uuid as UUID` and
  `Column(UUID(as_uuid=True), ...)`, not the PostgreSQL dialect UUID. PostgreSQL-only types need
  a SQLite variant (see `TSVECTOR().with_variant(Text(), "sqlite")` in `contact.py`), so the
  whole schema can be created on in-memory SQLite in tests.
- **One declarative base.** Models subclass `BaseModel` from `app/models/base.py` (id, created_at,
  updated_at). Do not use the second `Base` in `app/database/session.py` for models.
- **No `metadata` attribute on models.** It is reserved by SQLAlchemy. Existing models use
  `details = Column("metadata", JSON)` to keep the column name.
- **Register models** in `app/models/__init__.py` (and `app/models/email/__init__.py` for email
  models) so `Base.metadata.create_all()` sees them.
- **Email document JSON** (shared by frontend `types.ts`, `app/ai/document_operations.py` and
  `app/services/email/rendering.py`):
  ```json
  {"schema_version": 1,
   "metadata": {"name": "...", "subject": "...", "preheader": "..."},
   "settings": {"width": 600, "background_color": "#ffffff", "content_background": "#ffffff"},
   "sections": [{"id": "section-<uuid>", "type": "heading", "props": {"text": "Hi", "level": 2}}]}
  ```
  Section types: header, hero, heading, paragraph, image, button, divider, spacer, columns,
  social, footer, html. `columns` holds `props.columns[].content[]` of nested sections.
- **AI edits are operations, not free HTML.** PewPew returns a list of operations:
  add_section, update_section, remove_section, reorder_sections, update_global_style,
  update_metadata, duplicate_section. The validator rejects other names, any prop whose key
  contains `url` unless it starts with http(s)://, and any `*color*` value that is not hex,
  rgb(a) or a common named colour.
- Keep backend tests offline: in-memory SQLite plus `unittest.mock` for Google, HTTP and AI.

## Known gaps (checked against code, December 2026)

- **No authentication.** `get_current_user()` in the Google and contacts routers returns a
  hard-coded fake user. No JWT issuing or checking exists despite docs/ARCHITECTURE.md.
- **Routers not mounted:** `contacts/router.py` and `email/staging_router.py` are not included
  in `app/main.py`, so contacts, staging, approvals and test-send endpoints are unreachable.
- **Frontend talks to mocks.** `features/contacts/services.ts` is a mock client;
  `AIChatPanel.tsx` calls `/api/ai/generate` but the backend serves `/ai/generate`.
- **HTML rendering is broken.** `rendering.py` does `from mjml import mjml2html`, which imports
  the `mjml.mjml2html` module (mjml 0.9.1 exports `mjml_to_html`), so compiling fails with
  "module is not callable". `columns` also nests `<mj-section>` inside `<mj-column>`, and
  values are interpolated without HTML escaping.
- **YAML skills are not loaded.** `app/ai/skills.py` imports yaml but uses eight hard-coded
  Python skills; nothing reads `ai_skills/`. The YAML files contain `---` separators, so
  `yaml.safe_load` fails on them ("expected a single document").
- PewPew's `modify_email` prompt names `delete_section` and `update_settings`, which the
  operation validator rejects. `document_operations.py` defines `apply_operations_to_document`
  twice; the second (dict-based) one wins.
- No production send path: Google integration has `create_draft` and `send_test_email` only.
  No billing or AI-usage services exist; their tests are placeholders.
- Alembic `env.py` targets `app.database.session.Base`, which has no models, so autogenerate
  would produce empty migrations.
- `validation.py` makes real HEAD requests to links and depends on `beautifulsoup4` and
  `requests`, which come in only transitively.
- On `ci-baseline` some backend tests still fail (model fields drifted from tests) and the
  frontend does not build until the `frontend-build` branch is merged.
- Some docs (PROJECT_STATUS_REPORT.md, MILESTONE_5_REPORT.md) say features are "fully
  implemented" or tick production sending. Verify in code before relying on them; the `product-truth-checker`
  agent does this.

## Safety rules for agents

- Never send real email. Do not call Gmail, SMTP or any delivery provider from tests, scripts
  or local experiments; mock `googleapiclient`/`google.oauth2` and `smtplib`. Local manual
  testing goes to Mailpit (docker-compose) only.
- Never call a real AI provider in tests. Mock `app.ai.provider.get_ai_provider` or the
  provider's `generate_response` / `stream_response`.
- Never commit secrets: `.env`, OAuth client secrets, refresh tokens, API keys. Use
  `.env.example` placeholders.
- When you add or rename a setting in `app/core/config.py`, update `.env.example` and
  docs/ENVIRONMENT_VARIABLES.md in the same change.
- Do not weaken the approval and staging rules (status transitions in `services/email/staging.py`);
  they are what stops accidental production sends.
- Update docs when behaviour changes, and do not mark something done that you did not run.

## Project agents and skills

Agents in `.claude/agents/`: `email-html-reviewer`, `backend-test-writer`,
`pewpew-skill-author`, `product-truth-checker`.
Skills in `.claude/skills/`: `run-checks`, `add-backend-model`, `email-design-rules`.
