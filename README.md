# Clinique Physio Mont-Royal

Réservation en ligne et portail patient pour une clinique de physiothérapie fictive de Montréal.
Un serveur unique alimente trois applications : le web, le mobile pour les patients et le bureau pour l'accueil.
Toutes les données sont fictives.

- Site : https://clinique-physio-tawny.vercel.app
- API : https://clinique-api-v4m1.onrender.com/api/docs (environ une minute de réveil après une pause)

État : L3 en cours. Le site (patients, accueil, thérapeutes et administration) est en ligne ; les applications mobile et de bureau sont à compléter. Voir le [plan](docs/plan.md), le [carnet de produit](docs/backlog.md) et la [gestion de projet](docs/gestion/README.md).

## Architecture

Un serveur, trois clients. Le détail et les décisions sont dans [docs/architecture.md](docs/architecture.md).

```mermaid
flowchart LR
  web[Web, React] --> api[API, FastAPI]
  mobile[Mobile, Expo] --> api
  bureau[Bureau, Avalonia] --> api
  api --> db[(PostgreSQL 18 + pgvector)]
```

| Dossier | Contenu |
|---|---|
| `api` | FastAPI, SQLAlchemy, Alembic |
| `web` | React 18, Vite |
| `mobile` | Expo, TypeScript |
| `desktop` | .NET 8 : `Clinique.Desktop` (fenêtres Avalonia), `Clinique.Core` (logique), `Clinique.Tests` |
| `rag` | Base de connaissances de l'agent conversationnel |
| `docs` | Plan, décisions, comptes rendus |

## Installation locale

Prérequis : Docker, Python 3.12, Node.js 22 ou plus, SDK .NET 8 ou plus. L'application de bureau s'exécute sous Windows, macOS et Linux.

Base de données et courriel de test (messages visibles sur http://localhost:8025) :

```bash
docker compose up -d
```

API, sur http://localhost:8010 (documentation : http://localhost:8010/api/docs) :

```bash
cd api
cp .env.example .env
sed -i "s|^ENCRYPTION_KEY=.*|ENCRYPTION_KEY=$(openssl rand -base64 32)|" .env
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/alembic upgrade head
.venv/bin/uvicorn app.main:app --reload --port 8010
```

Données de démonstration fictives (6 thérapeutes, 50 patients, 100 rendez-vous). Choisir un mot de passe d'au moins 12 caractères, commun aux comptes de démonstration :

```bash
read -rs SEED_PASSWORD && export SEED_PASSWORD
.venv/bin/python -m scripts.seed
```

Le script se relance sans créer de doublon. Sur une base distante, il exige l'option `--remote`. Comptes : `admin@example.com`, `accueil@example.com`, `therapeute1@example.com` à `therapeute6@example.com`, `patient01@example.com` à `patient50@example.com`.

Le personnel configure la vérification en deux étapes à sa première connexion. Si un téléphone est perdu, après avoir vérifié l'identité de la personne :

```bash
.venv/bin/python -m scripts.reset_mfa therapeute1@example.com
```

Le contrat de l'API est dans [docs/openapi.json](docs/openapi.json), avec les routes prévues. Après un changement de route : `.venv/bin/python -m scripts.export_openapi`.

Les courriels envoyés en local arrivent dans Mailpit, sur http://localhost:8025.

L'administration (`admin@example.com`, puis `/administration`) gère les services, le personnel, les salles, les rapports, le journal d'audit, les demandes liées à la vie privée, le registre des incidents et la base de connaissances de l'assistant. Les opérations courantes sont décrites dans le [guide d'exploitation](docs/exploitation.md).

Paiement du dépôt, en mode test seulement ([ADR 0011](docs/adr/0011-paiement-stripe.md)). Mettre `STRIPE_SECRET_KEY` (`sk_test_…`) dans `api/.env`, puis faire suivre les événements de Stripe vers l'API locale avec la [Stripe CLI](https://docs.stripe.com/stripe-cli) :

```bash
stripe listen --forward-to localhost:8010/api/v1/payments/webhook
```

La commande affiche un secret `whsec_…`, à mettre dans `STRIPE_WEBHOOK_SECRET`. Carte de test : `4242 4242 4242 4242`, date future, n'importe quel code.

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

Bureau, sous Windows, macOS ou Linux. L'application utilise l'API en ligne ; pour une API locale, mettre `http://127.0.0.1:8010` dans `Clinique.Desktop/appsettings.json` (hors du poste, seul `https://` est accepté) :

```bash
cd desktop
dotnet run --project Clinique.Desktop
```

## Variables de l'API

| Variable | Rôle |
|---|---|
| `ENVIRONMENT` | `local`, `test` ou `production` |
| `DATABASE_URL` | Connexion PostgreSQL de l'API ; en ligne, compte aux droits limités |
| `MIGRATION_DATABASE_URL` | Compte propriétaire, pour les migrations ; facultatif en local |
| `CORS_ORIGINS` | Origines web autorisées, au format JSON |
| `JWT_SECRET` | Signature des jetons d'accès, 32 caractères ou plus ; facultatif en local |
| `ENCRYPTION_KEY` | Chiffrement des champs sensibles, 32 octets en base64 ; la perdre rend ces champs illisibles |
| `ENCRYPTION_KEY_PREVIOUS` | Ancienne clé, seulement pendant une rotation ([guide d'exploitation](docs/exploitation.md)) |
| `PUBLIC_WEB_URL` | Adresse du site, utilisée dans les liens des courriels |
| `BREVO_API_KEY` | Envoi des courriels en ligne |
| `EMAIL_FROM` | Expéditeur des courriels, à valider chez Brevo |
| `SMTP_HOST`, `SMTP_PORT` | Envoi des courriels en local, vers Mailpit |
| `STRIPE_SECRET_KEY` | Paiement du dépôt ; clé de test seulement (`sk_test_`), sinon l'API refuse de démarrer ([ADR 0011](docs/adr/0011-paiement-stripe.md)) |
| `STRIPE_WEBHOOK_SECRET` | Signature des webhooks de Stripe |
| `LOG_LEVEL` | Niveau des journaux, `INFO` par défaut |

## Tests

| Dossier | Commande |
|---|---|
| `api` | `.venv/bin/pytest --cov=app` (Docker démarré ; la base `clinique_test` est créée automatiquement) |
| `web` | `npm test` |
| `mobile` | `npm run lint && npm run typecheck && npm test` |
| `desktop` | `dotnet test` |

Défis, dans `api` (détails dans [docs/challenges.md](docs/challenges.md)) :
- concurrence, 30 demandes sur une même plage : `.venv/bin/pytest tests/test_concurrency.py -v` ;
- contrôle d'accès aux dossiers et aux notes : `.venv/bin/pytest tests/test_challenge_b_d3.py -v`.

## Déploiement

Une fusion dans `main` republie le web sur Vercel. Render republie l'API quand `api/` change et que la CI réussit ; les migrations passent au démarrage. Configuration : `web/vercel.json` et `render.yaml`.

### Première mise en ligne

En ligne, l'API n'utilise pas le compte propriétaire de la base. À faire une seule fois :

1. Depuis `api`, lancer `.venv/bin/python -m scripts.setup_online`. Le script demande l'URL du propriétaire (Neon, bouton « Connect »), crée le compte restreint `clinique_app`, vérifie ses droits et propose d'ajouter les données de démonstration.
2. Dans Render, page « Environment » de l'API, donner à `DATABASE_URL` et `MIGRATION_DATABASE_URL` les valeurs écrites dans `api/.env.render`, puis effacer ce fichier.
3. Au même endroit, régler `BREVO_API_KEY` et `EMAIL_FROM`.
4. Assistant : dans Render, régler `GEMINI_API_KEY`. Puis charger la base de connaissances en ligne, depuis `api` : `DATABASE_URL='<URL de clinique_app sur Neon>' .venv/bin/python -m scripts.ingest_knowledge`. Relancer après chaque changement de `rag/sources` : seuls les documents modifiés sont revectorisés, et les documents téléversés dans l'administration sont gardés.
5. Dans le tableau de bord Stripe, en mode test : Développeurs, Webhooks, ajouter l'endpoint `https://clinique-api-v4m1.onrender.com/api/v1/payments/webhook` avec les événements `payment_intent.succeeded` et `payment_intent.canceled`. Dans Render, régler `STRIPE_SECRET_KEY` (`sk_test_…`), `STRIPE_PUBLISHABLE_KEY` (`pk_test_…`, remise au navigateur pour le champ carte) et `STRIPE_WEBHOOK_SECRET`, le secret de signature de cet endpoint ([ADR 0012](docs/adr/0012-paiement-carte-dans-la-page.md)).

Les comptes de démonstration sont accessibles à tous sur Internet : leur donner un mot de passe long et unique, jamais écrit dans le dépôt. Configurer ensuite la vérification en deux étapes de chaque compte du personnel utilisé.

Les points à vérifier en ligne sont dans la [recette de L1](docs/recette-l1.md).

## Équipe

Souleymane Ba
