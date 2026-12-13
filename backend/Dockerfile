# Production image for the backend.
# Build from the repository root so PewPew's YAML skills (ai_skills/) can be copied in:
#   docker build -f backend/Dockerfile -t pew-mail-backend .

# --- Build stage: compile dependencies (psycopg2 builds from source) ---
FROM python:3.11-slim AS builder

RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc libc6-dev libpq-dev \
    && rm -rf /var/lib/apt/lists/*

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY backend/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r /tmp/requirements.txt

# --- Runtime stage ---
FROM python:3.11-slim

# libpq5 is the PostgreSQL client library psycopg2 links against
RUN apt-get update \
    && apt-get install -y --no-install-recommends libpq5 \
    && rm -rf /var/lib/apt/lists/*

RUN groupadd -r pewmail && useradd -r -g pewmail pewmail

ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    AI_SKILLS_DIR=/opt/pew-mail/ai_skills

COPY --from=builder /opt/venv /opt/venv

WORKDIR /app
COPY --chown=pewmail:pewmail backend/ ./
COPY --chown=pewmail:pewmail ai_skills/ /opt/pew-mail/ai_skills/

USER pewmail

EXPOSE 8000

# slim images have no curl, so check /health with Python's standard library
HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=5)" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
