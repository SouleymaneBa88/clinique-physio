# Clinique Physio Mont-Royal

Réservation en ligne et portail patient pour une clinique de physiothérapie fictive de Montréal.
Un serveur unique alimente trois applications : le web, le mobile pour les patients et le bureau pour l'accueil.
Toutes les données sont fictives.

État : socle technique en place (lot 0 du [plan](docs/plan.md)). Pas encore d'URL en ligne.

## Architecture

```mermaid
flowchart LR
  web[Web, React] --> api[API, FastAPI]
  mobile[Mobile, Expo] --> api
  bureau[Bureau, WPF] --> api
  api --> db[(PostgreSQL 16 + pgvector)]
```

| Dossier | Contenu |
|---|---|
| `api` | FastAPI, SQLAlchemy, Alembic |
| `web` | React 18, Vite |
| `mobile` | Expo, TypeScript |
| `desktop` | .NET 8 : `Clinique.Desktop` (fenêtres WPF), `Clinique.Core` (logique), `Clinique.Tests` |
| `rag` | Base de connaissances de l'agent conversationnel |
| `docs` | Plan, décisions, comptes rendus |

## Installation locale

Prérequis : Docker, Python 3.12, Node.js 22 ou plus, SDK .NET 8 ou plus. L'application de bureau se compile partout, mais ne s'exécute que sous Windows.

Base de données et courriel de test (messages visibles sur http://localhost:8025) :

```bash
docker compose up -d
```

API, sur http://localhost:8010 (documentation : http://localhost:8010/api/docs) :

```bash
cd api
cp .env.example .env
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/alembic upgrade head
.venv/bin/uvicorn app.main:app --reload --port 8010
```

Web, sur http://localhost:5175 :

```bash
cd web
npm ci
npm run dev
```

Mobile, avec l'application Expo Go sur le téléphone. Indiquer dans `.env` l'adresse IP de l'ordinateur, et lancer l'API avec `--host 0.0.0.0` :

```bash
cd mobile
cp .env.example .env
npm ci
npm start
```

Bureau, sous Windows (URL de l'API dans `Clinique.Desktop/appsettings.json`) :

```bash
cd desktop
dotnet run --project Clinique.Desktop
```

## Variables de l'API

| Variable | Rôle |
|---|---|
| `ENVIRONMENT` | `local`, `test` ou `production` |
| `DATABASE_URL` | Connexion PostgreSQL |
| `CORS_ORIGINS` | Origines web autorisées, au format JSON |
| `LOG_LEVEL` | Niveau des journaux, `INFO` par défaut |

## Tests

| Dossier | Commande |
|---|---|
| `api` | `.venv/bin/pytest --cov=app` (la base doit être démarrée) |
| `web` | `npm test` |
| `mobile` | `npm run lint && npm run typecheck` |
| `desktop` | `dotnet test` |

## Équipe

Souleymane Ba
