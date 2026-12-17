# Sprint 3 : du AAAA-MM-JJ au AAAA-MM-JJ

> Brouillon tiré de GitHub. Les mentions « À compléter » attendent les dates, les heures et ce qui s'est réellement passé pendant la semaine.

## Objectif

Livrer L1 : services, disponibilités et plages libres, trois clients branchés sur l'API en ligne, contrat OpenAPI, recette et version `v0.1.0`.

## Prévu et réalisé

| Issue | Tâche | Prévue | Terminée | PR |
|---|---|---|---|---|
| #29 | API des services et des thérapeutes | Oui | Oui | #110 |
| #30 | Disponibilités récurrentes et absences | Oui | Oui | #111 |
| #31 | Calcul des plages libres | Oui | Oui | #112 |
| #32 | Lecture des horaires : accueil et patient | Oui | Oui | #113 |
| #37 | Contrat OpenAPI avec les routes prévues | Oui | Oui | #114 |
| #33 | Web : inscription, connexion, double authentification | Oui | Oui | #115 |
| #34 | Web : services, thérapeutes, plages libres | Oui | Oui | #116 |
| #35 | Bureau : connexion et horaire du jour | Oui | Code fusionné, puis passé à Avalonia (#123) ; essai à faire | #117 |
| #36 | Mobile : connexion et rendez-vous à venir | Oui | Code fusionné, essai sur un téléphone à faire | #118 |
| #38 | Gestion de projet : gabarits, rapports, heures, risques | Oui | Non : en cours | #119 |
| #39 | Recette en ligne, `v0.1.0`, présentation | Oui | Non : documents prêts, essais en ligne à faire | #120 |

Issues prévues : 11 · terminées : À compléter à la fin de la recette

## Démonstration

- Pages publiques : https://clinique-physio-tawny.vercel.app (services, thérapeutes, plages libres)
- Inscription, connexion et double authentification sur le site.
- Bureau : connexion en deux étapes et horaire du jour.
- Mobile, avec Expo Go : connexion et rendez-vous à venir.
- Support de présentation : [presentation-l1.md](../presentation-l1.md) ; vérifications : [recette-l1.md](../recette-l1.md).

À compléter : ce qui a réellement été montré, une fois la recette faite.

## Heures

Total de la semaine : À compléter h (détail dans la [feuille de temps](feuille-de-temps.csv)).

## Obstacles

| Obstacle | Effet | Solution ou aide demandée |
|---|---|---|
| Base en ligne vide : ni services ni thérapeutes | Pages publiques vides | `scripts.setup_online` crée le compte restreint et charge les données (#120) |
| Courriels non configurés en ligne | Un patient ne peut pas confirmer son compte | Régler `BREVO_API_KEY` et `EMAIL_FROM` dans Render avant la recette |
| Bureau jamais ouvert sous Windows, mobile jamais essayé sur un téléphone | Rien ne prouve encore qu'ils marchent hors de la CI | Essais prévus dans la recette (#12, #35, #36) |

À compléter : autres obstacles rencontrés.

## Risques

- Ajoutés : R11 (courriels en ligne), R12 (bureau et mobile jamais essayés sur appareil).
- Ajoutés à la revue de fin de sprint : R15 (gestion de projet en retard), R16 (travail fusionné en deux jours), R17 (perte de la clé de chiffrement), R18 (webhook Stripe), R19 (clé du modèle de langage), R20 (alertes Dependabot, accepté).
- R7 (déploiement en fin de projet) et R8 (API en veille) passés à « Réduit ».
- R10 : script de mise en ligne prêt, compte restreint encore à créer.

## Rétrospective

- À garder : À compléter (proposition : une PR courte par issue, CI obligatoire)
- À améliorer : À compléter (proposition : essayer les clients sur un vrai appareil plus tôt)
- Action pour le prochain sprint : À compléter (proposition : commencer la base de connaissances du RAG dès la semaine 4)
