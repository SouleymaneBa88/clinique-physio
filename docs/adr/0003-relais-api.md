# 0003 : Relayer l'API par le domaine du site

**Statut :** acceptée · **Date :** 2026-12-16 · **Exigences :** B-AUTH-02, ENF-03

## Contexte

Le site est sur `vercel.app` et l'API sur `onrender.com`. Pour le navigateur, ce sont deux sites différents : le témoin de rafraîchissement serait un témoin tiers, que certains navigateurs bloquent.

## Options

| Option | Limite |
|---|---|
| Appeler l'API directement, avec `SameSite=None` | Témoin tiers parfois bloqué, protection plus faible contre les requêtes d'un autre site |
| Sous-domaines d'un même domaine acheté | Solution propre, mais payante |
| Relais `/api` sur le domaine du site | Une étape réseau de plus |

## Décision

Vercel transmet `/api/*` à l'API, selon la règle écrite dans `web/vercel.json`. En développement, Vite fait le même relais.

## Conséquences

- Le témoin appartient au site et peut être en `SameSite=Strict`.
- `CORS_ORIGINS` reste vide en production : aucun autre site ne peut lire les réponses de l'API.
- Le mobile et le bureau appellent l'API directement.
- L'adresse de Render est écrite dans le dépôt. Si elle change, il faut une PR.
- Derrière le relais, l'API voit l'adresse IP de Vercel. Comme l'API reste aussi joignable directement, un client peut falsifier l'en-tête `X-Forwarded-For`. La limitation de débit et l'audit devront en tenir compte (tâche L1-22).
