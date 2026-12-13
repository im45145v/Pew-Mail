# Pew Mail Project Status Report

**Date:** 13 December 2026

An earlier version of this report called milestones 0 and 2 to 5 "fully
implemented". That was not accurate: until 13 December 2026 the backend did
not import and the test suite did not run. This version lists only what has
been checked in the code.

## Works now

- **Backend starts.** Every module under `backend/app` imports;
  `backend/scripts/check_imports.py` checks this in CI.
- **Tests.** 165 backend tests pass (`cd backend && python -m pytest`), on
  in-memory SQLite and with mocked AI providers.
- **CI.** `.github/workflows/ci.yml` runs on every push to `main` and on every
  pull request: a backend syntax check, the import check and the tests, and a
  frontend `npm run lint` and `npm run build`.
- **Rendering and validation.** Email documents render to MJML and HTML
  (`app/services/email/rendering.py`), and the validation engine checks them
  (`app/services/email/validation.py`).
- **PewPew skills.** Built-in skills (`app/ai/skills.py`) and YAML skills from
  `ai_skills/` are loaded and picked by keyword. The prompt now carries each
  selected skill's instructions and constraints, up to about 12,000
  characters; the lowest-priority skills are cut first.
- **AI operations.** The operation types the prompts list are the same ones
  `app/ai/document_operations.py` validates and applies.
- **Safe preview.** The editor preview renders email HTML in a sandboxed
  iframe (`frontend/src/features/email-editor/PreviewPanel.tsx`).
- **Frontend builds** with `npm run build`.

## Partial or mock

- **Contacts (frontend).** `frontend/src/features/contacts/services.ts` is a
  mock client. It logs requests and does not call the backend.
- **Editor save.** Save in the editor only logs the document to the console
  (`handleSave` in `frontend/src/App.tsx`). Nothing is stored.
- **Testing Lab.** `frontend/src/features/testing-lab/TestingLab.tsx` shows
  hard-coded sample snapshots and validation results.
- **AI chat.** The `/ai` endpoints need real organization and project UUIDs,
  but the frontend passes the placeholders `"org-placeholder"` and
  `"test-project-id"`, so chat requests from the UI fail validation. Real
  responses also need an AI provider key.
- **Test sends.** The test delivery service defaults to a mock provider.
  There is a Mailpit provider for local use. The Gmail integration can create
  drafts; its `send_test_email` is not exposed by any route.

## Missing

- **Authentication.** There is no login, registration or token handling.
  The contacts router and the Google router build a fake current user
  (`get_current_user` placeholders), and the staging router uses
  `"mock-user-id"`.
- **Routers not mounted.** `app/main.py` mounts only the email, AI and Google
  routers. The contacts router (`app/api/contacts/router.py`) and the staging
  router (`app/api/email/staging_router.py`) are not mounted, so their
  endpoints cannot be reached.
- **Production sending.** There is no way to send a campaign to real
  recipients.
- **Database migrations.** `backend/alembic/versions/` does not exist, so
  there are no migrations to run. `alembic/env.py` used to point at an empty
  `Base` in `app/database/session.py`, while every model subclasses
  `app.models.base.Base`, so autogenerate would have seen no tables. It now
  imports `app.models` and uses `app.models.base.Base` (47 tables), so a
  first migration can be generated.

## Next steps

1. Add authentication and replace the placeholder users.
2. Mount the contacts and staging routers once they are behind auth.
3. Generate and review the first Alembic migration.
4. Connect the frontend contacts client, editor save and Testing Lab to the
   backend.
5. Pass real organization and project IDs to the AI chat.
