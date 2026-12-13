---
name: add-backend-model
description: Steps for adding or changing a SQLAlchemy model in the Pew Mail backend so it works on PostgreSQL and on in-memory SQLite in tests - model file, portable types, exports in app/models/__init__.py, Alembic status, and a test. Use whenever you create a table or add columns under backend/app/models.
---

# Add a backend model

## 1. Write the model file

- Platform models go in `backend/app/models/<name>.py`; email-domain models in
  `backend/app/models/email/<name>.py`.
- Subclass `BaseModel` from `app/models/base.py`. It gives `id` (UUID primary key),
  `created_at` and `updated_at`. Do not import `Base` from `app/database/session.py`; that is a
  separate, empty declarative base.

```python
import enum
from sqlalchemy import Column, String, Text, ForeignKey, Enum, JSON, Integer
from sqlalchemy import Uuid as UUID  # portable: native UUID on PostgreSQL, CHAR(32) elsewhere
from app.models.base import BaseModel


class SignupFormStatus(str, enum.Enum):
    DRAFT = "draft"
    LIVE = "live"


class SignupForm(BaseModel):
    __tablename__ = "signup_forms"

    project_id = Column(UUID(as_uuid=True), ForeignKey("projects.id"), nullable=False, index=True)
    title = Column(String, nullable=False)
    status = Column(Enum(SignupFormStatus), default=SignupFormStatus.DRAFT, nullable=False)
    details = Column("metadata", JSON, nullable=True)  # attribute must not be called `metadata`

    def __repr__(self):
        return f"<SignupForm(id={self.id}, title='{self.title}')>"
```

Rules:
- **Portable types only.** `sqlalchemy.Uuid` (aliased `UUID`), `String`, `Text`, `Integer`,
  `Boolean`, `DateTime`, `JSON`, `Enum`. Never `sqlalchemy.dialects.postgresql.UUID` or `JSONB`
  directly. If you need a PostgreSQL-only type, add a SQLite variant, as `contact.py` does:
  `TSVECTOR().with_variant(Text(), "sqlite")`.
- **Never name an attribute `metadata`** (reserved by SQLAlchemy's declarative API). Use
  `details = Column("metadata", JSON)` if the column name matters.
- Table names are snake_case, usually plural. Check no other model already uses the name
  (`grep -rn "__tablename__ = \"<name>\"" backend/app/models`); a duplicate `campaigns` table
  once broke every import.
- Foreign keys point at existing tables: `users.id`, `organizations.id`, `projects.id`,
  `emails.id`, `staging_snapshots.id`, ...
- Organisation-scoped data carries `organization_id` (multi-organisation is a core product
  rule). Encrypt secrets with `TokenEncryption` (`app/core/security.py`) as
  `google_account.py` does; never store a token in plain text.
- Add `relationship(...)` only when both sides exist; mismatched `back_populates` names fail
  at mapper configuration, which shows up in tests, not at import.

## 2. Export it

Add the class (and its enums) to `backend/app/models/email/__init__.py` if it is an email
model, and to `backend/app/models/__init__.py` in every case. `Base.metadata.create_all()` in
tests only creates tables for models that have been imported.

## 3. Alembic

There are **no migration versions** yet (`backend/alembic/` holds only `env.py` and the
template), and `env.py` sets `target_metadata` from `app.database.session.Base`, which has no
models, so `alembic revision --autogenerate` would produce an empty migration. Do not hand
write a first migration as part of a model change. Say in your PR that the model needs a
migration once the baseline migration exists (and that env.py should import
`app.models.base.Base`). If you add the model import to `env.py`'s list, keep it in step with
`app/models/__init__.py`.

## 4. Test with SQLite

```python
import uuid
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.models.base import Base
import app.models  # noqa: F401 - registers all models
from app.models.signup_form import SignupForm, SignupFormStatus


def test_signup_form_round_trip():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    form = SignupForm(project_id=uuid.uuid4(), title="Hackathon RSVP")
    db.add(form); db.commit()
    assert db.query(SignupForm).one().status == SignupFormStatus.DRAFT
```

## 5. Check

```bash
cd backend && python scripts/check_imports.py && python -m pytest -q
```

If the model adds settings, update `app/core/config.py`, `.env.example` and
`docs/ENVIRONMENT_VARIABLES.md` together.
