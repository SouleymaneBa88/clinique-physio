# Plan de réalisation : Clinique Physio Mont-Royal (projet B)

Source : cahier des charges du cours (non inclus dans le dépôt), version 1.0, octobre 2026.
Les identifiants `B-…` et `ENF-…` renvoient à ce document.

## 1. Les trois livrables

| Livrable | Étiquette | Échéance | Ce qui doit fonctionner |
|---|---|---|---|
| L1 Fondations | `v0.1.0` | fin de la semaine 3 | Authentification complète, calcul des disponibilités, contrainte contre la double réservation, trois clients connectés à l'API en ligne |
| L2 Parcours principaux et RAG | `v0.2.0` | fin de la semaine 6 | Réservation avec dépôt Stripe, notes cliniques chiffrées, programmes d'exercices, agent avec citations |
| L3 Version finale | `v1.0.0` | semaine 8 | Tous les Must, au moins 60 % des Should, conformité Loi 25, audit de sécurité |

## 2. Points à faire confirmer par l'enseignant

1. **Échéances.** La page de garde annonce L1, L2 et L3 aux semaines 2, 4 et 5. Les sections 3.3, 8, 9 et 10 disent 3, 6 et 8. Ce plan suit 3, 6 et 8.
2. **Taille de l'équipe.** 4 à 5 personnes sur la page de garde, 3 à 4 dans la section 3.1. Une approbation par un coéquipier est exigée pour chaque fusion (section 6.1), ce qui est impossible seul. Le projet est réalisé par une seule personne : demander une dispense, ou qui approuvera les PR, et si la portée est réduite.
3. **Organisation GitHub.** Le dépôt doit se trouver dans l'organisation du projet, avec un accès administrateur pour l'enseignant.
4. **Version de .NET.** Le cahier demande .NET 8, dont le soutien par Microsoft a pris fin en novembre 2026. Demander si .NET 10 est accepté.
5. **Version de PostgreSQL.** Le cahier exige la 16 ; le projet utilise la 18 (issue #98).

## 3. Découpage de L1

Une ligne correspond à une issue, une branche `feature/<numéro>-nom-court` et une PR. L'ordre respecte les dépendances.
Taille : P (petite), M (moyenne), G (grande, à diviser si la PR dépasse environ 400 lignes).

### Lot 0 : socle et déploiement

| N° | Tâche | Dépend de | Taille | Terminé quand |
|---|---|---|---|---|
| 01 | Dépôt : structure, README, `.env.example`, gabarits d'issue et de PR, CODEOWNERS, Dependabot | | P | Dépôt en ligne, `main` protégée |
| 02 | API : FastAPI, configuration, `/health`, journaux JSON avec identifiant de requête, Docker Compose (PostgreSQL 18 + pgvector, courriel de test) | 01 | M | `/health` répond en local, `api-ci` au vert |
| 03 | Web : React 18 + Vite, routage, i18n FR/EN, ESLint, Vitest | 01 | M | Page d'accueil dans les deux langues, `web-ci` au vert |
| 04 | Bureau : solution WPF .NET 8, MVVM, projet xUnit | 01 | M | `desktop-ci` au vert |
| 05 | Mobile : Expo avec TypeScript | 01 | P | S'ouvre sur un téléphone, `mobile-ci` au vert |
| 06 | Déploiement automatique : web, API, base de données, migrations | 02, 03 | M | Le web en ligne affiche l'état de l'API en ligne |
| 07 | Workflow `security` : CodeQL, détection de secrets | 01 | P | Analyse exécutée sur une PR |

### Lot 1 : conception

| N° | Tâche | Dépend de | Taille | Terminé quand |
|---|---|---|---|---|
| 08 | Vision et carnet de produit : récits, critères d'acceptation, priorités MoSCoW | | M | Chaque exigence B-… a un récit lié à une issue |
| 09 | Architecture : C4 niveaux 1 et 2, ADR (voir section 4) | 08 | M | Diagrammes Mermaid et au moins 3 ADR |
| 10 | Modèle entité-relation et dictionnaire de données | 08 | M | Toutes les entités Must y figurent |
| 11 | Classification des données : publique, interne, personnelle, santé | 10 | P | Chaque champ a un niveau et une mesure de protection |
| 12 | Modèle de menaces STRIDE : authentification, réservation, dossier clinique | 09, 11 | M | Chaque mesure renvoie à une exigence |

### Lot 2 : base de données

| N° | Tâche | Dépend de | Taille | Terminé quand |
|---|---|---|---|---|
| 13 | Migration « identité » : utilisateurs, patients, thérapeutes, consentements, jetons, audit | 02, 10 | M | Migration appliquée et annulable |
| 14 | Migration « agenda » : services, disponibilités, exceptions, salles, rendez-vous avec `EXCLUDE USING gist` | 13 | M | PostgreSQL refuse un chevauchement |
| 15 | Défi B-D1 : 30 insertions simultanées | 14 | P | 1 réussite et 29 erreurs 409 en CI |
| 16 | Amorçage : 6 thérapeutes, services, 4 salles, 50 patients fictifs, un compte par rôle | 14 | P | Script relançable sans doublon |

### Lot 3 : authentification et accès

| N° | Tâche | Exigence | Dépend de | Taille | Terminé quand |
|---|---|---|---|---|---|
| 17 | Inscription, consentement horodaté, vérification du courriel, Argon2id | B-AUTH-01, 03 | 13 | M | Version et date du consentement enregistrées |
| 18 | Connexion, jeton d'accès de 10 min au plus, rafraîchissement avec rotation, déconnexion | B-AUTH-02 | 17 | G | Jeton révoqué refusé, personnel déconnecté après 15 min d'inactivité |
| 19 | Réinitialisation du mot de passe | B-AUTH-03 | 17 | P | Même réponse que le compte existe ou non |
| 20 | MFA TOTP obligatoire pour le personnel | B-AUTH-04 | 18 | M | Jeton du personnel sans MFA refusé |
| 21 | Rôles et relation de soins | B-AUTH-05 | 14, 18 | M | Le thérapeute A n'accède pas au patient de B |
| 22 | Limitation de débit et verrouillage | B-AUTH-06 | 18 | P | Blocage après des échecs répétés |

### Lot 4 : services et disponibilités

| N° | Tâche | Exigence | Dépend de | Taille | Terminé quand |
|---|---|---|---|---|---|
| 23 | API des services et des thérapeutes | B-AVL-01 | 14 | P | Routes publiques paginées |
| 24 | Disponibilités récurrentes et exceptions | B-AVL-02 | 21, 23 | M | Un thérapeute ne modifie que les siennes |
| 25 | Calcul des plages : grille de 15 min, marge de 5 min, durée du service | B-AVL-03 | 24 | G | Tests : fin de journée, exceptions qui se chevauchent, changements d'heure de mars et de novembre |
| 26 | Lecture des horaires : `/desk/schedule` et `/me/appointments` | | 20, 21 | P | Testé par rôle et par propriétaire |

### Lot 5 : clients

| N° | Tâche | Dépend de | Taille | Terminé quand |
|---|---|---|---|---|
| 27 | Web : inscription, connexion, MFA, mot de passe oublié | 17 à 20 | G | Parcours complet en FR et en EN |
| 28 | Web : services, thérapeutes, plages disponibles | 25 | M | Page publique en ligne, utilisable au clavier |
| 29 | Bureau : connexion avec MFA et horaire du jour | 04, 26 | M | Horaire lu depuis l'API en ligne |
| 30 | Mobile : connexion et rendez-vous à venir, jetons dans SecureStore | 05, 26 | M | Rendez-vous lus depuis l'API en ligne |

### Lot 6 : remise

| N° | Tâche | Dépend de | Taille | Terminé quand |
|---|---|---|---|---|
| 31 | OpenAPI : routes implémentées et routes prévues | 26 | P | Contrat exporté dans `/docs` |
| 32 | Gestion de projet : tableau, rapports de sprint 1 à 3, feuilles de temps, comptes rendus, risques | | M | Rempli avec les heures et les rencontres réelles |
| 33 | Recette en ligne, version `v0.1.0`, présentation de 20 min | toutes | M | Les points de la section 9.1 du cahier sont vérifiés en ligne |

**Chemin le plus long :** 01 → 02 → 13 → 17 → 18 → 21 → 24 → 25 → 28 → 33. Les tâches 14 et 23 doivent aussi être finies avant la 24.
**En parallèle :** 03, 04 et 05 après 01 ; le lot 1 dès le départ. La tâche 10 doit précéder la 13.

## 4. Décisions techniques proposées

Chacune fera l'objet d'un ADR dans la tâche 09.

| Sujet | Proposition | Raison |
|---|---|---|
| Double réservation | Contrainte d'exclusion PostgreSQL | La base garantit la règle même si deux requêtes passent la vérification de l'API en même temps |
| Jetons sur le web | Accès en mémoire, rafraîchissement en témoin `httpOnly` | Un script injecté ne peut pas lire le jeton de rafraîchissement |
| Domaine de l'API | Le web relaie `/api` vers l'API | Sans relais, le témoin vient d'un autre site et certains navigateurs le bloquent |
| Mobile | Expo | Recommandé par le cahier, réutilise React |
| Bureau | WPF, avec les ViewModels dans un projet séparé sans interface | Recommandé par le cahier, et cette partie se teste sous Linux |
| Hébergement | Vercel (web), Render (API), Neon (base) | Cités par le cahier, offres gratuites. La base gratuite de Render expire après 30 jours, pas celle de Neon |

## 5. Découpage de L2

But (section 9.2 du cahier) : le cœur transactionnel reste correct sous pression, et l'assistant fonctionne sur un contenu fictif réaliste, avec une qualité mesurée. Étiquette `v0.2.0`, fin de la semaine 6.

### Avant de commencer

| Élément | État |
|---|---|
| `v0.1.0` publiée : aucun code de L2 dans `main` avant | À faire |
| Approbation de #98 (PostgreSQL 18) et #122 (Avalonia) | Demandée |
| Compte Stripe en mode test | À créer |
| Clé du modèle de langage fournie par le cours | À demander |
| API refusant de démarrer sans clé de chiffrement (#126) | PR #127 |
| Rotation de la clé de chiffrement (#128) | PR #129 |

### Lot 7 : réservation et paiement

| N° | Tâche | Exigence | Dépend de | Taille | Terminé quand |
|---|---|---|---|---|---|
| 01 | Route de retenue d'une plage : évaluation initiale exigée d'un nouveau patient, 3 rendez-vous futurs et 60 jours au plus | B-BKG-01, 03, RA-B-04, RA-B-05 | | M | 30 demandes simultanées : 1 réussite, 29 refus 409 |
| 02 | Libération des retenues après 10 min, sans tâche planifiée (l'API gratuite dort) | B-BKG-03 | 01 | P | Une plage retenue puis abandonnée redevient libre |
| 03 | Paiements : tables `payments` et `payment_events`, Stripe Checkout en mode test, ADR | B-BKG-04 | 01 | G | Le patient arrive sur la page de paiement Stripe |
| 04 | Webhook Stripe signé et idempotent : `pending_payment` → `confirmed` | B-BKG-04 | 03 | M | Signature fausse refusée ; même événement reçu deux fois traité une fois |
| 05 | Machine à états unique, chaque transition journalisée avec son auteur | B-BKG-05 | 01 | M | Transition interdite refusée ; historique complet |
| 06 | Report et annulation par le patient, règle des 24 h, remboursement test | B-BKG-06, RA-B-03 | 04, 05 | G | Règle testée à la limite des 24 h, y compris aux changements d'heure |
| 07 | Défi B-D2 : heures stockées en UTC, affichées à Montréal | B-BKG-07, B-D2 | 06 | P | `challenges.md` : plages, affichage et règle des 24 h en mars et en novembre |

### Lot 8 : réservation dans les clients

| N° | Tâche | Exigence | Dépend de | Taille | Terminé quand |
|---|---|---|---|---|---|
| 08 | Web : assistant de réservation (service, thérapeute, date, plage, paiement) et « Mes rendez-vous » avec report et annulation | B-BKG-01, 06 | 04, 06 | G | Parcours complet en FR et en EN, frais annoncés avant d'annuler |
| 09 | Mobile : réserver, reporter, annuler | B-BKG-01, 06 | 08 | M | Même parcours sur un téléphone |

### Lot 9 : dossier clinique

| N° | Tâche | Exigence | Dépend de | Taille | Terminé quand |
|---|---|---|---|---|---|
| 10 | Table `clinical_notes` : contenu chiffré, version, addenda, signature ; aucun droit DELETE ; champ ajouté au script de rotation | B-CLN-02, RA-B-07 | #128 | M | Suppression refusée par PostgreSQL ; test de rotation au vert |
| 11 | Liste des patients du thérapeute et historique de leurs rendez-vous | B-CLN-01 | | P | Seulement les patients liés par une relation de soins |
| 12 | Notes SOAP : écrire et lire, chaque accès dans le journal d'audit | B-CLN-02, 04 | 10, 11 | M | Contenu illisible dans la base ; qui, quoi, quand, IP et application journalisés |
| 13 | Défi B-D3 : contrôle d'accès aux notes et aux reçus | B-CLN-05, B-D3 | 12 | M | Thérapeute A refusé sur les patients de B, accueil et admin refusés, patient refusé sur le reçu d'un autre : un test par cas |
| 14 | Web : espace thérapeute (patients, dossier, éditeur SOAP) | B-CLN-01, 02 | 12 | G | Pages cliniques en « no-cache », rien dans le stockage du navigateur |

### Lot 10 : programmes d'exercices

| N° | Tâche | Exigence | Dépend de | Taille | Terminé quand |
|---|---|---|---|---|---|
| 15 | Tables des exercices, programmes et séances ; bibliothèque fictive FR/EN | B-EXE-01 | | M | Bibliothèque chargée par le script de données |
| 16 | Le thérapeute attribue un programme (API et web) | B-EXE-02 | 11, 15 | M | Seulement à ses propres patients |
| 17 | Le patient suit son programme (web et mobile) : séance cochée, douleur de 0 à 10 | B-EXE-03 | 16 | G | Fonctionne sur le mobile ; un patient ne voit que son programme |

### Lot 11 : accueil sur le bureau

| N° | Tâche | Exigence | Dépend de | Taille | Terminé quand |
|---|---|---|---|---|---|
| 18 | Horaire du jour en colonnes par thérapeute, couleurs selon le statut | B-FRD-01 | | M | Couleurs doublées d'un texte (accessibilité) |
| 19 | Réserver, reporter ou annuler pour un patient ; recherche par nom, téléphone ou date de naissance | B-FRD-02 | 05, 06 | G | Réservation téléphonique confirmée avec dépôt à payer à l'arrivée (RA-B-02) |
| 20 | Arrivée (`checked_in`) et absence (`no_show` 15 min après l'heure prévue) | B-FRD-03 | 05 | M | Absence refusée avant 15 min |

### Lot 12 : assistant conversationnel (RAG v1)

| N° | Tâche | Exigence | Dépend de | Taille | Terminé quand |
|---|---|---|---|---|---|
| 21 | ADR : modèle de langage, embeddings, découpage, garde-fous ; aucune donnée patient dans la base de connaissances | Section 7 | clé fournie | P | Décision écrite et justifiée |
| 22 | Base de connaissances dans `/rag/sources` : politiques, assurances, information générale, services | B.9.1, section 7.1 | | G | ≥ 25 documents FR et EN, ≥ 15 000 mots, métadonnées |
| 23 | Ingestion : fragments de 300 à 800 jetons avec chevauchement, table `document_chunks` (pgvector, index HNSW), réingestion idempotente | Section 7.1 | 21, 22 | M | Deux ingestions de suite ne créent aucun doublon |
| 24 | Récupération et génération : citations, « je ne sais pas », refus du diagnostic, 911 et 811, injection d'invite neutralisée, débit limité, journaux masqués et conservés 30 jours | B.9.2, ENF-05, ENF-07 | 23 | G | Première réponse en moins de 8 s ; les 5 exemples de B.9.3 se comportent comme prévu |
| 25 | Widget de clavardage sur le web, rétroaction utile / pas utile | Section 7.1 | 24 | M | Indique qu'il s'agit d'un assistant automatisé (Loi 25) |
| 26 | Évaluation : 20 questions dont 5 refus, script des métriques | Section 7.2 | 24 | M | Tableau : succès @k, exactitude, citations, refus, latence médiane et 95e centile |

### Lot 13 : qualité et remise

| N° | Tâche | Dépend de | Taille | Terminé quand |
|---|---|---|---|---|
| 27 | Rapport de tests : couverture de l'API, tests critiques, tests de charge (Locust ou k6) et de concurrence | 06, 13 | M | Couverture ≥ 60 % ; temps médian < 300 ms en lecture (ENF-07) |
| 28 | Documentation : modèle de données, ADR, OpenAPI, modèle de menaces (paiement, notes, RAG), README | toutes | M | Section 9.2, artefact 5 |
| 29 | Gestion : rapports des sprints 4 à 6, vélocité, feuilles de temps, risques, rétrospectives | | M | Section 9.2, artefact 6 |
| 30 | Recette en ligne, `v0.2.0`, démonstration de 25 min | toutes | M | Fonctions de L2 vérifiées en ligne sur les trois clients |

### Répartition sur les semaines (section 10 du cahier)

| Semaine | Contenu |
|---|---|
| 4 | Lot 7 (réservation, Stripe, webhook, machine à états) ; tâche 21 et début de la base de connaissances (22) |
| 5 | Défis B-D2 et B-D3 ; lots 9, 10 et 11 ; ingestion et récupération (23, 24) ; lot 8 |
| 6 | Widget et évaluation (25, 26) ; lot 13 ; recette et démonstration |

**Chemin le plus long :** 01 → 03 → 04 → 06 → 08 → 30. Le RAG avance en parallèle dès que la clé du modèle de langage est disponible.

### Hors de L2

Rappels (B-BKG-08), reçus PDF (B-BKG-10), addenda signés (B-CLN-03), graphique d'adhésion (B-EXE-04) et autres Should : L3.

## 6. Suite du projet

**L3**
1. Administration et journal d'audit (B-ADM-01, 03)
2. Should retenus : rappels, reçus PDF, rapports, demandes de vie privée, registre des incidents
3. Mode hors ligne du bureau, s'il est retenu (B-D5)
4. RAG v2 : 40 questions, dont au moins 10 adverses (B-D6)
5. Défis B-D4 et B-D7, audit OWASP, rapport ZAP, restauration testée
6. Couverture d'au moins 70 %, guides, vidéo, présentation finale

## 7. Risques propres à L1

| Risque | Réponse |
|---|---|
| WPF ne s'exécute que sous Windows | Compilation et tests en CI sur Windows ; prévoir un poste ou une machine virtuelle Windows pour la démonstration |
| L'authentification prend plus de place que prévu | Elle passe avant les écrans, car les trois clients en dépendent |
| Démarrage lent de l'API sur l'offre gratuite | Réveiller l'API avant la démonstration et documenter la limite |
| Envoi de courriels bloqué chez l'hébergeur | Utiliser un fournisseur avec une API HTTP, à valider dès la tâche 06 |
| Protection de `main` ou CodeQL absents d'un dépôt privé gratuit | Dépôt public, ou plan fourni par l'organisation du cours |

## 8. Règles de travail

- Une tâche est terminée selon la section 11 du cahier : PR révisée, CI au vert, tests, FR et EN, déployée et vérifiée.
- Chaque membre doit pouvoir expliquer chaque ligne qu'il soumet (section 13).
- La PR déclare l'assistance par IA : oui ou non, et pour quoi (section 13 et annexe B).
- Toutes les données sont fictives.
