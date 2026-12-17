# Sprint 2 : du AAAA-MM-JJ au AAAA-MM-JJ

> Brouillon tiré de GitHub. Les mentions « À compléter » attendent les dates, les heures et ce qui s'est réellement passé pendant la semaine.

## Objectif

Fondations du serveur : tables et migrations, protection contre la double réservation, données de démonstration, modèle de menaces, et authentification complète avec les rôles.

## Prévu et réalisé

| Issue | Tâche | Prévue | Terminée | PR |
|---|---|---|---|---|
| #17 | Classification des données | Oui | Oui | #94 |
| #18 | Modèle de menaces STRIDE | Oui | Oui | #95 |
| #98 | PostgreSQL 18 en local et en CI, comme en ligne | Non | Oui (approbation de l'écart en attente) | #99 |
| #19 | Migration « identité » : comptes, sessions, audit | Oui | Oui | #97 |
| #20 | Migration « agenda » et contrainte d'exclusion | Oui | Oui | #100 |
| #21 | Défi B-D1 : 30 demandes simultanées | Oui | Oui | #101 |
| #22 | Données de démonstration fictives | Oui | Oui | #102 |
| #96 | Compte PostgreSQL restreint pour l'API | Non | En partie : droits définis, compte à créer en ligne | #103 |
| #23 | Inscription, consentement, vérification du courriel | Oui | Oui | #104 |
| #24 | Connexion, jetons, rotation, déconnexion | Oui | Oui | #105 |
| #28 | Limitation de débit et verrouillage | Oui | Oui | #106 |
| #25 | Réinitialisation du mot de passe | Oui | Oui | #107 |
| #26 | Double authentification obligatoire pour le personnel | Oui | Oui | #108 |
| #27 | Rôles et relation de soins | Oui | Oui | #109 |

Issues prévues : 12 · terminées : 12 · ajoutées en cours de sprint : 2

## Démonstration

- Documentation de l'API en ligne : https://clinique-api-v4m1.onrender.com/api/docs
- Test de concurrence : 30 demandes sur la même plage, 1 réussite et 29 refus ([défi B-D1](../challenges.md)).
- Parcours d'authentification : inscription, courriel de confirmation (Mailpit en local), connexion, double authentification du personnel.

À compléter : ce qui a réellement été montré au responsable du projet.

## Heures

Total de la semaine : À compléter h (détail dans la [feuille de temps](feuille-de-temps.csv)).

## Obstacles

| Obstacle | Effet | Solution ou aide demandée |
|---|---|---|
| Neon a créé la base en PostgreSQL 18, le cahier exige la 16 | Écart avec le cahier | Local et CI passés en 18 ; demande de changement #98 ([ADR 0007](../adr/0007-postgresql-18.md)) |
| L'API en ligne utilise le compte propriétaire de la base | Une faille de l'API donnerait tous les droits sur la base | Rôle restreint créé par migration (#103) ; compte à créer en ligne (#96) |

À compléter : autres obstacles rencontrés.

## Risques

- Ajoutés : R10 (compte trop puissant), R13 (double réservation), R14 (vraies données de santé dans la démonstration).
- R6 (PostgreSQL 18) : demande de changement ouverte (#98).
- R13 passé à « Réduit » : contrainte d'exclusion et test de concurrence en place.

## Rétrospective

- À garder : À compléter (proposition : écrire le test de concurrence avant la réservation)
- À améliorer : À compléter
- Action pour le prochain sprint : À compléter (proposition : brancher les trois clients dès que les routes de lecture existent)
