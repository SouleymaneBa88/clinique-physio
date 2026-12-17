# Registre des risques

Part des risques du cahier (section 12), adaptés à un projet réalisé seul. Revu à chaque sprint.

| N° | Risque | Probabilité | Impact | Réponse | État |
|---|---|---|---|---|---|
| R1 | Portée trop large pour une seule personne, alors que le cahier vise une équipe | Élevée | Élevé | Les Must d'abord ([carnet](../backlog.md)), gel des fonctionnalités au jour 2 de la semaine 8, portée à confirmer avec l'enseignant | Ouvert |
| R2 | Échéances contradictoires dans le cahier (semaines 2, 4, 5 ou 3, 6, 8) | Moyenne | Élevé | Demander la confirmation ([plan, section 2](../plan.md)) | Ouvert |
| R3 | Absence : personne ne peut prendre la relève | Faible | Élevé | Documentation et CI à jour, renégocier la portée rapidement | Ouvert |
| R4 | Aucune révision par un coéquipier : une erreur peut passer | Élevée | Moyen | Tests et CI obligatoires, CodeQL, PR courtes relues avant la fusion, dispense à demander | Ouvert |
| R5 | Code produit avec l'aide d'une IA et mal maîtrisé à l'entrevue | Moyenne | Élevé | Assistance déclarée dans chaque PR, chaque partie expliquée avant la suite | Ouvert |
| R6 | Écart de version accepté trop tard : PostgreSQL 18 au lieu de 16 (#98), .NET 8 hors soutien | Moyenne | Moyen | Faire confirmer avant L2 ([ADR 0007](../adr/0007-postgresql-18.md)) | Ouvert |
| R7 | Problème de déploiement en fin de projet | Moyenne | Élevé | Déploiement automatique depuis le début, vérification en ligne après les fusions | Réduit |
| R8 | API en veille sur l'offre gratuite : première réponse lente | Élevée | Moyen | Message d'attente dans les clients, réveiller l'API avant une démonstration | Réduit |
| R9 | Fuite d'un secret dans un dépôt public | Moyenne | Élevé | Détection de secrets en CI, `.env` ignoré par Git, remplacer tout de suite une clé exposée | Réduit |
| R10 | L'API en ligne utilise encore un compte PostgreSQL trop puissant | Moyenne | Élevé | Créer le compte restreint dans Neon et l'utiliser dans Render (#96) | Ouvert |
| R11 | Courriels non configurés en ligne : un patient ne peut pas confirmer son compte | Élevée | Élevé | Régler le fournisseur et l'adresse du site dans Render avant la recette (#39) | Ouvert |
| R12 | Bureau jamais ouvert, mobile jamais essayé sur un téléphone | Moyenne | Élevé | Bureau passé à Avalonia, qui s'ouvre aussi sous Linux (#122) ; essais avant la recette (#12, #39) ; repli : Expo Go | Ouvert |
| R13 | Double réservation en cas de demandes simultanées | Moyenne | Élevé | Contrainte d'exclusion et essai de 30 demandes ([défi B-D1](../challenges.md)) | Réduit |
| R14 | Vrais renseignements de santé saisis dans la démonstration | Faible | Élevé | Données fictives seulement, courriels en `example.com` | Réduit |

**Réduit :** la réponse est en place, le risque reste surveillé.
