# Registre des risques

Part des risques du cahier (section 12), adaptés à un projet réalisé seul. Revu à chaque sprint.

**Dernière revue :** 2026-12-17, fin du sprint 3, avant la recette de L1.

| N° | Risque | Probabilité | Impact | Réponse | État |
|---|---|---|---|---|---|
| R1 | Portée trop large pour une seule personne, alors que le cahier vise une équipe | Élevée | Élevé | Les Must d'abord ([carnet](../backlog.md)), gel des fonctionnalités au jour 2 de la semaine 8, portée à confirmer avec l'enseignant. L2 ajoute Stripe, les notes chiffrées, les exercices et le RAG : c'est le livrable le plus chargé. | Ouvert |
| R2 | Échéances contradictoires dans le cahier (semaines 2, 4, 5 ou 3, 6, 8) | Moyenne | Élevé | Demander la confirmation ([plan, section 2](../plan.md)) | Ouvert |
| R3 | Absence : personne ne peut prendre la relève | Faible | Élevé | Documentation et CI à jour ([guide DevOps](../devops.md)), renégocier la portée rapidement | Ouvert |
| R4 | Aucune révision par un coéquipier : une erreur peut passer | Élevée | Moyen | Tests et CI obligatoires, CodeQL, PR courtes relues avant la fusion. `main` exige 0 approbation au lieu de 1 : dispense à demander. | Ouvert |
| R5 | Code produit avec l'aide d'une IA et mal maîtrisé à l'entrevue | Moyenne | Élevé | Assistance déclarée dans chaque PR, chaque partie expliquée avant la suite | Ouvert |
| R6 | Écart de version accepté trop tard : PostgreSQL 18 au lieu de 16 (#98), .NET 8 hors soutien | Moyenne | Moyen | Faire confirmer avant L2 ([ADR 0007](../adr/0007-postgresql-18.md)). #98 toujours sans réponse. | Ouvert |
| R7 | Problème de déploiement en fin de projet | Moyenne | Élevé | Déploiement automatique depuis le début, Render ne déploie que si la CI réussit, vérification en ligne après les fusions | Réduit |
| R8 | API en veille sur l'offre gratuite : première réponse lente | Élevée | Moyen | Message d'attente dans les clients, réveiller l'API avant une démonstration | Réduit |
| R9 | Fuite d'un secret dans un dépôt public | Moyenne | Élevé | Détection de secrets et protection à la poussée activées, `.env` ignoré par Git, remplacer tout de suite une clé exposée | Réduit |
| R10 | L'API en ligne utilise encore un compte PostgreSQL trop puissant | Moyenne | Élevé | Rôle restreint créé par migration (#103) ; `scripts.setup_online` crée le compte et vérifie ses droits (#120). Exécuté le 2026-12-17 : l'API en ligne utilise `clinique_app` (#96). | Réduit |
| R11 | Courriels non configurés en ligne : un patient ne peut pas confirmer son compte | Élevée | Élevé | Variables déclarées dans `render.yaml` (#120) ; Brevo configuré dans Render ; inscription et mot de passe oublié vérifiés en ligne le 2026-12-17. Envoi depuis une adresse Gmail : courriels parfois classés indésirables. | Réduit |
| R12 | Bureau jamais ouvert, mobile jamais essayé sur un téléphone | Moyenne | Élevé | Bureau passé à Avalonia, qui s'ouvre aussi sous Linux (#122) ; essais avant la recette (#12, #35, #36, #39) ; repli : Expo Go | Ouvert |
| R13 | Double réservation en cas de demandes simultanées | Moyenne | Élevé | Contrainte d'exclusion et essai de 30 demandes ([défi B-D1](../challenges.md)) | Réduit |
| R14 | Vrais renseignements de santé saisis dans la démonstration | Faible | Élevé | Données fictives seulement, courriels en `example.com` | Réduit |
| R15 | Gestion de projet en retard : feuille de temps vide, aucun compte rendu de rencontre, rapports de sprint en brouillon | Élevée | Moyen | Remplir avant la remise de L1 (#38, #121) ; à partir du sprint 4, noter les heures chaque jour et un compte rendu après chaque rencontre | Ouvert |
| R16 | Tout le travail de L1 fusionné en deux jours : l'historique GitHub ne montre pas le rythme hebdomadaire attendu | Élevée | Moyen | L'expliquer dans les rapports de sprint ; à partir de L2, fusionner au fil de la semaine, une PR par issue | Ouvert |
| R17 | Perte ou absence de `ENCRYPTION_KEY` : les champs chiffrés deviennent illisibles ou impossibles à enregistrer. Les notes cliniques de L2 seront chiffrées avec elle. | Faible | Élevé | Clé saisie dans Render le 2026-12-17, après une panne de la double authentification ; copie gardée hors du dépôt ; refuser le démarrage de l'API en production sans clé ; procédure de rotation à écrire avant les notes cliniques (L2) | Ouvert |
| R18 | Webhook Stripe reçu pendant la mise en veille de l'API, ou reçu deux fois | Moyenne | Élevé | Webhook signé et idempotent, Stripe renvoie l'événement en cas d'échec, retenue de la plage limitée à 10 min (L2) | Ouvert |
| R19 | Clé ou quota du modèle de langage indisponible pour le RAG | Moyenne | Moyen | Demander la clé fournie par le cours dès la semaine 4, limiter le débit de l'agent, garder le jeu d'évaluation petit | Ouvert |
| R20 | Deux alertes Dependabot modérées sur `minimatch` (mobile) | Faible | Faible | Outil de compilation absent de l'application livrée ; mettre à jour avec le SDK Expo | Accepté |

**Réduit :** la réponse est en place, le risque reste surveillé.
**Accepté :** le risque est connu et jugé tolérable ; il figure dans les limites connues.

## Changements de cette revue

- R12 : bureau passé à Avalonia (#122, #123), qui s'ouvre aussi sous Linux.
- R10 et R11 passés à « Réduit » après la préparation de la base en ligne et l'essai des courriels.

- Ajoutés : R15 à R20.
- R4 : précise que `main` exige 0 approbation.
- R10 et R11 : le script de mise en ligne et les variables de `render.yaml` sont fusionnés ; l'exécution en ligne reste à faire.
- R1 : la charge de L2 est signalée.
