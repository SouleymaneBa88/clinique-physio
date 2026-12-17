# Sprint 1 : du AAAA-MM-JJ au AAAA-MM-JJ

> Brouillon tiré de GitHub. Les mentions « À compléter » attendent les dates, les heures et ce qui s'est réellement passé pendant la semaine.

## Objectif

Projet lancé et compris : carnet de produit, architecture, ébauche du modèle de données, et une première version déployée sur toutes les cibles avec la CI en place.

## Prévu et réalisé

| Issue | Tâche | Prévue | Terminée | PR |
|---|---|---|---|---|
| #8 | Dépôt : structure, gabarits, protection de `main` | Oui | Oui | Commit initial |
| #9 | API : socle FastAPI, `/health`, Docker Compose | Oui | Oui | Commit initial |
| #10 | Web : socle React FR/EN | Oui | Oui | Commit initial |
| #11 | Bureau : socle WPF .NET 8 | Oui | Oui | Commit initial |
| #12 | Mobile : socle Expo | Oui | Non : CI au vert, essai sur un téléphone pas encore fait | Commit initial |
| #13 | Workflow `security` (CodeQL) | Oui | Oui | Commit initial |
| #6 | Déploiement automatique : Vercel, Render, Neon | Oui | Oui | #7, #40 |
| #14 | Vision et carnet de produit | Oui | Oui | #91 |
| #15 | Architecture, C4 et ADR | Oui | Oui | #92 |
| #16 | Modèle entité-relation et dictionnaire de données | Oui | Oui | #93 |

Issues prévues : 10 · terminées : 9

## Démonstration

- Site en ligne en français et en anglais : https://clinique-physio-tawny.vercel.app
- Le site interroge `/health` de l'API à travers le relais `/api` : API et base de données en ligne.
- PR avec les contrôles automatiques au vert.

À compléter : ce qui a réellement été montré au responsable du projet.

## Heures

Total de la semaine : À compléter h (détail dans la [feuille de temps](feuille-de-temps.csv)).

## Obstacles

| Obstacle | Effet | Solution ou aide demandée |
|---|---|---|
| Échéances contradictoires dans le cahier : semaines 2, 4, 5 en page de garde, 3, 6, 8 ailleurs | Planification incertaine | Le plan suit 3, 6, 8 ; confirmation demandée ([plan, section 2](../plan.md)) |
| Projet réalisé seul, alors que le cahier exige l'approbation d'un coéquipier pour chaque fusion | Règle impossible à respecter | Dispense à demander ; CI obligatoire en compensation |
| La base gratuite de Render expire après 30 jours | Perte de la base avant la fin du projet | Base sur Neon ([ADR 0006](../adr/0006-hebergement.md)) |
| API en Oregon, base en Ohio : environ 100 ms de plus par requête | Lenteur | API déplacée en Ohio (#7) |

À compléter : autres obstacles rencontrés.

## Risques

Registre créé avec les risques de la section 12 du cahier, adaptés à une personne seule : R1 à R9 ([registre](risques.md)).

## Rétrospective

- À garder : À compléter (proposition : déployer dès le premier jour, une issue par tâche)
- À améliorer : À compléter
- Action pour le prochain sprint : À compléter (proposition : faire confirmer les échéances et la taille de l'équipe)
