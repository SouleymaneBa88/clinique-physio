# DevOps du projet

Ce guide explique comment le code passe de l'ordinateur au site en ligne, et pourquoi chaque étape existe. Il décrit ce qui est réellement configuré dans le dépôt.

## 1. L'idée en une phrase

**DevOps** désigne l'ensemble des outils et des habitudes qui permettent de livrer souvent, sans casser ce qui marche. Chaque changement suit le même chemin automatique : il est vérifié, puis il est publié.

```mermaid
flowchart LR
  A[Branche feature/...] --> B[Pull request]
  B --> C{CI : 7 contrôles}
  C -- échec --> A
  C -- tout vert --> D[Fusion dans main]
  D --> E[Vercel republie le web]
  D --> F[Render republie l'API<br/>si la CI de main réussit]
  F --> G[Migrations Alembic<br/>puis démarrage]
```

## 2. Le vocabulaire

| Terme | Sens |
|---|---|
| **Branche** | Copie de travail du code. On ne travaille jamais directement sur `main`. |
| **Pull request (PR)** | Demande de fusion d'une branche dans `main`. C'est là que les contrôles s'exécutent et que la revue a lieu. |
| **CI** (intégration continue) | Programmes qui s'exécutent sur les serveurs de GitHub à chaque PR : ils analysent le code, lancent les tests et compilent. |
| **CD** (déploiement continu) | Publication automatique en ligne après une fusion dans `main`. |
| **Workflow** | Fichier `.github/workflows/*.yml` qui décrit une CI : quand elle se lance et quelles commandes elle exécute. |
| **Job / step** | Un workflow contient des jobs. Chaque job tourne sur une machine neuve et exécute ses steps dans l'ordre. Le premier step en échec arrête le job. |
| **Linter** | Outil qui signale le code mal écrit ou mal formaté (ruff, ESLint, `dotnet format`). |
| **Migration** | Script versionné qui modifie le schéma de la base. Alembic les applique dans l'ordre. |
| **Variable d'environnement** | Valeur donnée au programme par l'hébergeur, hors du code. C'est là que vivent les secrets. |
| **Étiquette (tag)** | Nom fixé sur un commit, par exemple `v0.1.0`. Chaque livrable en est une. |

## 3. Le chemin d'un changement

1. **Créer une issue** sur GitHub, à partir du gabarit `recit` ou `tache`. Elle porte un numéro, par exemple #39.
2. **Créer une branche** nommée d'après l'issue, comme l'exige le cahier :
   ```bash
   git switch main && git pull
   git switch -c feature/39-recette
   ```
3. **Commiter** au format Conventional Commits : `feat:`, `fix:`, `docs:`, `test:`, `refactor:`, `chore:`.
   ```bash
   git commit -m "feat: calcule les plages libres"
   ```
4. **Pousser et ouvrir la PR.** Le [gabarit de PR](../.github/pull_request_template.md) s'affiche : remplir *Quoi*, *Pourquoi*, *Comment c'est testé* et la liste de sécurité. `Closes #39` fermera l'issue à la fusion.
   ```bash
   git push -u origin feature/39-recette
   gh pr create
   ```
5. **Attendre la CI.** Si un contrôle est rouge, ouvrir l'onglet *Checks* de la PR, lire le step en échec, corriger et pousser de nouveau. La CI repart toute seule.
6. **Fusionner.** Le bouton n'est actif que si les 7 contrôles sont verts.
7. **Vérifier en ligne** que le changement fonctionne. C'est la dernière condition de la définition de « terminé » (section 11 du cahier).

## 4. La protection de `main`

Réglée sur GitHub (*Settings → Branches*) :

| Règle | Effet |
|---|---|
| Contrôles obligatoires : `api`, `web`, `mobile`, `desktop`, `codeql (python)`, `codeql (javascript-typescript)`, `codeql (csharp)` | Impossible de fusionner tant qu'un seul est rouge |
| Appliquée aussi aux administrateurs | Même le propriétaire du dépôt ne peut pas contourner la règle |
| Poussée forcée et suppression interdites | L'historique de `main` ne peut pas être réécrit |
| Nombre d'approbations : 0 | Le cahier en demande une. Dans une équipe d'une seule personne, personne d'autre ne peut approuver : à mettre à 1 si un coéquipier arrive. |

**Pourquoi chaque workflow se lance sur toutes les PR :** un contrôle obligatoire qui ne démarre pas reste « en attente » pour toujours et bloque la fusion. Les workflows filtrent donc par dossier seulement pour les poussées sur `main`, pas pour les PR.

## 5. Les cinq workflows

### `api-ci` : [api-ci.yml](../.github/workflows/api-ci.yml)

Tourne sur Ubuntu avec un vrai PostgreSQL 18 + pgvector lancé à côté (bloc `services:`), pour tester contre la même base qu'en production.

| Step | Ce qu'il vérifie | Exigence |
|---|---|---|
| `ruff check .` | Erreurs et mauvaises pratiques Python | ENF-11 |
| `ruff format --check .` | Formatage uniforme | ENF-11 |
| `alembic upgrade head && downgrade base && upgrade head` | Les migrations s'appliquent, s'annulent et se réappliquent sans erreur | Artefact 3 de L1 |
| `pytest --cov=app --cov-fail-under=60` | Tous les tests passent **et** la couverture dépasse 60 % ; sinon le job échoue | ENF-12 |
| `bandit -r app` | Failles connues dans notre code Python (mot de passe en dur, `eval`…) | Section 6.2 |
| `pip-audit` | Failles connues dans les bibliothèques installées | Section 6.2 |

### `web-ci` : [web-ci.yml](../.github/workflows/web-ci.yml)

`npm ci` (installation exacte selon `package-lock.json`) → ESLint → tests Vitest → `npm run build` → `npm audit --audit-level=high` (échoue seulement sur les failles élevées ou critiques).

### `mobile-ci` : [mobile-ci.yml](../.github/workflows/mobile-ci.yml)

`npm ci` → ESLint → vérification des types TypeScript → tests → `expo export --platform android`, qui compile tout le code JavaScript de l'application pour prouver qu'il s'assemble.

### `desktop-ci` : [desktop-ci.yml](../.github/workflows/desktop-ci.yml)

Tourne sur Ubuntu : l'application Avalonia se compile et s'exécute sur tous les systèmes ([ADR 0008](adr/0008-bureau-avalonia.md)). `dotnet restore` → `dotnet format --verify-no-changes` → `dotnet build` → `dotnet test` (xUnit).

### `security` : [security.yml](../.github/workflows/security.yml)

**CodeQL** lit le code Python, TypeScript et C# à la recherche de failles (injection, chemins non validés…). Il tourne à chaque PR, à chaque poussée sur `main` et **chaque lundi à 6 h UTC** (`cron: "0 6 * * 1"`), parce qu'une nouvelle règle de détection peut trouver une faille dans du code qui n'a pas changé. Les résultats sont dans *Security → Code scanning*.

### Ce qui se répète dans tous les workflows

- `permissions: contents: read` : le jeton de la CI peut lire le code, pas le modifier. Si une action tierce était compromise, elle ne pourrait rien pousser.
- `cache:` sur Python et Node : les dépendances sont gardées d'une exécution à l'autre, donc la CI est plus rapide.
- `working-directory:` : chaque job travaille dans son dossier (`api`, `web`…), car le dépôt est un monodépôt.

## 6. Les autres protections GitHub

| Outil | Où | Rôle |
|---|---|---|
| **Dependabot** | [dependabot.yml](../.github/dependabot.yml) | Chaque semaine, ouvre une PR pour mettre à jour les dépendances pip, npm (web et mobile), NuGet et les actions GitHub. Certaines mises à jour sont ignorées volontairement : React 18 est imposé par le cahier, et Expo fixe ses propres versions. |
| **Détection de secrets et protection à la poussée** | Paramètres du dépôt | Refuse une poussée qui contient une clé d'API reconnue. |
| **CODEOWNERS** | [CODEOWNERS](../.github/CODEOWNERS) | Désigne qui est responsable de la revue de chaque partie du code. |
| **Gabarits d'issue et de PR** | [.github](../.github) | Imposent la même structure à chaque demande. |
| **`.gitignore`** | [.gitignore](../.gitignore) | Empêche de versionner `.env`, `node_modules`, les builds… Seul `.env.example` est versionné, sans aucune vraie valeur. |

## 7. Le déploiement

| Partie | Hébergeur | Déclencheur | Configuration |
|---|---|---|---|
| Web | Vercel | Toute fusion dans `main` | [web/vercel.json](../web/vercel.json) |
| API | Render (Ohio), offre gratuite | Fusion qui touche `api/`, **seulement si la CI de ce commit a réussi** (`autoDeployTrigger: checksPass`) | [render.yaml](../render.yaml), [api/Dockerfile](../api/Dockerfile) |
| Base | Neon (Ohio), PostgreSQL 18 | Aucun : les migrations passent au démarrage de l'API | |
| Bureau | GitHub Releases | À faire en L3 : installateur attaché à une version | |
| Mobile | Expo Go (L1), APK ou lien Expo (L3) | Manuel | |

Le choix des hébergeurs est justifié dans l'[ADR 0006](adr/0006-hebergement.md).

### Vercel et le relais `/api`

`vercel.json` fait deux choses :

1. **Relayer** `/api/...` vers l'API Render. Pour le navigateur, le site et l'API ont la même adresse : pas de problème de CORS, et les témoins (cookies) restent sur le même site ([ADR 0003](adr/0003-relais-api.md)).
2. **Ajouter les en-têtes de sécurité** exigés par ENF-03 : `Content-Security-Policy`, `Strict-Transport-Security`, `X-Content-Type-Options`, `Referrer-Policy`.

### Render et l'image Docker

Render construit l'image décrite par le `Dockerfile`, puis lance :

```sh
alembic upgrade head && unset MIGRATION_DATABASE_URL && exec uvicorn app.main:app ...
```

- Les migrations utilisent le **compte propriétaire** de la base (`MIGRATION_DATABASE_URL`), qui peut créer et modifier des tables.
- Ce compte est ensuite effacé de l'environnement. L'API ne tourne qu'avec `clinique_app`, un compte qui lit et écrit les données mais ne peut ni changer le schéma ni effacer le journal d'audit. Si l'API était piratée, l'attaquant hériterait de ces droits limités.
- Le conteneur tourne sous un utilisateur sans privilèges (`USER clinique`), pas sous `root`.
- `healthCheckPath: /health` : Render n'envoie le trafic vers la nouvelle version que si `/health` répond. Sinon, l'ancienne version reste en ligne.

### Les secrets

Aucun secret n'est dans le dépôt (ENF-02). Dans `render.yaml` :

- `sync: false` : la valeur se saisit à la main dans le tableau de bord Render (*Environment*). Le fichier ne contient que le nom.
- `generateValue: true` : Render invente lui-même une valeur aléatoire (`JWT_SECRET`).

La liste complète des variables est dans le [README](../README.md#variables-de-lapi). En local, elles sont dans `api/.env`, copié de `.env.example` et jamais versionné.

**Si un secret fuit :** le changer immédiatement chez le fournisseur (Neon, Brevo…), mettre la nouvelle valeur dans Render, puis redéployer. L'effacer de Git ne suffit pas, car il reste dans l'historique. Pour `ENCRYPTION_KEY`, suivre la procédure du [guide d'exploitation](exploitation.md) : la remplacer sans rechiffrer rendrait les données illisibles.

### Première mise en ligne de la base

À faire une seule fois, avec `python -m scripts.setup_online` (voir le [README](../README.md#première-mise-en-ligne)). Le script crée `clinique_app`, **vérifie qu'il ne peut pas** supprimer l'audit ni créer de table, puis charge les données de démonstration.

## 8. L'environnement local

```bash
docker compose up -d
```

[docker-compose.yml](../docker-compose.yml) lance :

- `db` : la même image PostgreSQL 18 + pgvector qu'en CI, sur le port 5435 ;
- `mail` : Mailpit, un faux serveur de courriel. Les messages envoyés par l'API s'affichent sur http://localhost:8025 au lieu de partir sur Internet.

Les deux ports n'écoutent que sur `127.0.0.1`, donc pas depuis le réseau.

Avant de pousser, lancer les mêmes commandes que la CI évite un aller-retour :

```bash
cd api && .venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/pytest --cov=app
cd web && npm run lint && npm test
```

## 9. Les versions étiquetées

Chaque livrable est une version GitHub (section 8 du cahier) : `v0.1.0` pour L1, `v0.2.0` pour L2, `v1.0.0` pour L3. Une fois la recette terminée et `main` au vert :

```bash
gh release create v0.1.0 --target main --title "v0.1.0 : fondations" --notes-file docs/notes-v0.1.0.md
```

La version fige le code et ses notes. Le correcteur évalue ce commit-là, pas `main` qui continue d'avancer.

## 10. Dépanner

| Symptôme | Où regarder |
|---|---|
| Contrôle rouge sur une PR | Onglet *Checks*, puis le step rouge et ses dernières lignes |
| `ruff format --check` échoue | Lancer `ruff format .` en local, puis commiter |
| `dotnet format` échoue | Lancer `dotnet format` dans `desktop`, puis commiter |
| Couverture sous 60 % | Ajouter des tests ; la ligne `TOTAL` du rapport `pytest --cov` donne le pourcentage |
| `pip-audit` ou `npm audit` échoue | Mettre à jour la bibliothèque signalée, ou fusionner la PR Dependabot correspondante |
| Le site fonctionne mais l'API ne répond pas | L'API gratuite dort : attendre environ une minute. Sinon, consulter les *Logs* de Render. |
| Render ne déploie pas | Vérifier que la CI du commit sur `main` est verte et que `api/` a changé |
| Erreur de migration au démarrage | *Logs* de Render ; tester `alembic upgrade head` en local sur une base vide |

## 11. Ce qui reste à faire en DevOps

| Quand | Quoi |
|---|---|
| L1 | Étiquette `v0.1.0` après la recette |
| L2 | Rapport de couverture joint au livrable ; tests de charge (Locust ou k6) |
| L3 | Installateur de bureau publié dans GitHub Releases ; APK ou lien Expo ; analyse OWASP ZAP avant et après ; sauvegarde et restauration de Neon testées ; guide d'exploitation (rotation des clés, redéploiement) |
| Toujours | Passer les approbations à 1 si l'équipe s'agrandit |
