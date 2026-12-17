# Vision du projet

## Contexte

La Clinique Physio Mont-Royal est une clinique fictive du Plateau-Mont-Royal, à Montréal. Elle compte 6 physiothérapeutes, 2 thérapeutes en réadaptation physique et 2 agentes d'accueil, pour environ 250 rendez-vous par semaine.

Les rendez-vous se prennent par téléphone et sont notés dans un tableur partagé. Il en résulte des doubles réservations, environ 8 % de revenus perdus en annulations tardives et en absences, des programmes d'exercices sur papier souvent égarés, et des renseignements de santé sans contrôle d'accès.

## Vision

Permettre aux patients de réserver et de suivre leurs soins à toute heure, donner au personnel des outils fiables, et protéger les renseignements de santé à chaque étape.

## Objectifs mesurables

| Objectif | Preuve attendue |
|---|---|
| Réserver en ligne à toute heure | Un nouveau patient réserve, paie le dépôt et reçoit sa confirmation en moins de 4 minutes |
| Aucune double réservation | 30 demandes simultanées sur une plage : un seul rendez-vous confirmé |
| Moins d'absences | Rappels 48 h et 24 h avant, dépôt et règle d'annulation appliqués |
| Meilleur suivi des exercices | Le patient coche ses séances, le thérapeute voit l'adhésion |
| Renseignements de santé protégés | Rôles, MFA du personnel, notes chiffrées, accès journalisés |
| Moins de questions répétitives | L'agent répond bien à au moins 80 % des questions d'évaluation et refuse toute demande de diagnostic |

## Portée

**Inclus :** portail web du patient, espace web du thérapeute, administration web, application mobile du patient, application de bureau de l'accueil, agent conversationnel, conformité à la Loi 25.

**Exclu :** données de santé réelles, paiements réels (Stripe en mode test), facturation directe aux assureurs, téléconsultation, systèmes de santé gouvernementaux.

## Acteurs

| Acteur | Peut | Ne peut pas |
|---|---|---|
| Visiteur | Voir les services, les thérapeutes et les plages, utiliser l'agent, créer un compte | Réserver sans compte |
| Patient | Gérer ses rendez-vous, ses paiements, ses exercices et ses demandes de vie privée | Voir les données d'un autre patient |
| Thérapeute | Gérer ses disponibilités, suivre ses patients, rédiger des notes | Voir le dossier d'un patient sans relation de soins |
| Agente d'accueil | Voir tous les horaires, réserver pour un patient, enregistrer les arrivées | Lire les notes cliniques |
| Administrateur | Gérer le personnel, les services, l'audit et la vie privée | Lire les notes cliniques par défaut |
| Stripe et courriel | Confirmer les paiements, envoyer les messages | Recevoir une information clinique |

## Hypothèses à valider

Le cahier des charges ne tranche pas ces points. Voici les choix retenus en attendant une réponse.

| N° | Question | Choix retenu |
|---|---|---|
| H1 | Que se passe-t-il exactement 24 h avant le rendez-vous ? | Le dépôt est remboursé (RA-B-03 : « ≥ 24 h ») |
| H2 | Le report à moins de 24 h est-il permis ? | Non : le patient annule, et le dépôt est conservé |
| H3 | Et si la clinique annule ? | Le dépôt est toujours remboursé |
| H4 | L'absence est-elle marquée automatiquement ? | Non : l'accueil la marque, à partir de 15 min de retard |
| H5 | Que vaut « nouveau patient » ? | Un patient sans évaluation initiale terminée |
| H6 | Que faire d'un patient au téléphone sans courriel ? | Le courriel est exigé, car il sert aux confirmations et à l'activation du compte |
| H7 | À partir de quel âge peut-on s'inscrire seul ? | 14 ans, âge auquel un mineur consent seul à ses soins au Québec |
| H8 | Quels rendez-vous créent une relation de soins ? | Tous, passés ou futurs, sauf s'ils sont non payés, expirés ou annulés |
