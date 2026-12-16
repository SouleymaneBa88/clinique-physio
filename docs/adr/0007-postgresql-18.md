# 0007 : Utiliser PostgreSQL 18

**Statut :** en attente de l'approbation de l'enseignant (issue #98) · **Date :** 2026-12-16 · **Exigences :** section 4.1 du cahier

## Contexte

Le cahier exige PostgreSQL 16. Neon a créé la base en ligne en PostgreSQL 18, sa version la plus récente.

## Options

| Option | Avantage | Limite |
|---|---|---|
| Recréer la base en 16 | Conforme au cahier | Version plus ancienne, maintenue moins longtemps |
| Garder la 18 | Version récente | Écart au cahier, à faire approuver |

## Décision

Garder la 18, et utiliser la même version en local et en CI. Un test réussi doit valoir aussi pour la base en ligne.

## Conséquences

- Les contraintes d'exclusion, `tstzrange`, `btree_gist` et `pgvector` fonctionnent en 18.
- Le code n'utilise aucune fonction propre à la 18, pour qu'un retour à la 16 reste possible.
- Si l'enseignant refuse, il faut recréer la base en 16 et revenir à cette version en local et en CI.
