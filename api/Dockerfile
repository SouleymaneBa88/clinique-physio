FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv

COPY pyproject.toml ./
COPY app ./app
RUN pip install --no-cache-dir .

COPY alembic.ini ./
COPY alembic ./alembic

RUN useradd --system --no-create-home clinique
USER clinique

# L'hébergeur fournit PORT. Les migrations passent avant le démarrage de l'API,
# qui ne reçoit jamais l'accès du compte propriétaire.
CMD ["sh", "-c", "alembic upgrade head && unset MIGRATION_DATABASE_URL && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
