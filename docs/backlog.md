# Carnet de produit

Un récit par exigence du cahier des charges. Les récits `RAG-…` couvrent l'agent conversationnel (sections 7 et B.9), que le cahier décrit sans identifiant.
Les choix marqués H1 à H6 sont expliqués dans la [vision](vision.md).

Les points mesurent l'effort relatif (1, 2, 3, 5, 8), pas des heures. « Option » : récit Could, réalisé s'il reste du temps.

| Récit | Priorité | Points | Livrable | Issue |
|---|---|---|---|---|
| B-AUTH-01 · Créer un compte patient | Must | 5 | L1 | [#41](https://github.com/SouleymaneBa88/clinique-physio/issues/41) |
| B-AUTH-02 · Se connecter et garder une session sûre | Must | 8 | L1 | [#42](https://github.com/SouleymaneBa88/clinique-physio/issues/42) |
| B-AUTH-03 · Choisir et réinitialiser son mot de passe | Must | 5 | L1 | [#43](https://github.com/SouleymaneBa88/clinique-physio/issues/43) |
| B-AUTH-04 · Protéger les comptes du personnel par MFA | Must | 5 | L1 | [#44](https://github.com/SouleymaneBa88/clinique-physio/issues/44) |
| B-AUTH-05 · Limiter l'accès au dossier à la relation de soins | Must | 5 | L1 | [#45](https://github.com/SouleymaneBa88/clinique-physio/issues/45) |
| B-AUTH-06 · Freiner les attaques sur la connexion | Must | 3 | L1 | [#46](https://github.com/SouleymaneBa88/clinique-physio/issues/46) |
| B-AUTH-07 · Accéder à un dossier en urgence | Could | 5 | Option | [#47](https://github.com/SouleymaneBa88/clinique-physio/issues/47) |
| B-AVL-01 · Consulter les services | Must | 3 | L1 | [#48](https://github.com/SouleymaneBa88/clinique-physio/issues/48) |
| B-AVL-02 · Définir ses disponibilités | Must | 5 | L1 | [#49](https://github.com/SouleymaneBa88/clinique-physio/issues/49) |
| B-AVL-03 · Voir les plages réellement libres | Must | 8 | L1 | [#50](https://github.com/SouleymaneBa88/clinique-physio/issues/50) |
| B-AVL-04 · Réserver une salle avec le rendez-vous | Should | 5 | L2 | [#51](https://github.com/SouleymaneBa88/clinique-physio/issues/51) |
| B-AVL-05 · Découvrir un thérapeute | Should | 2 | L3 | [#52](https://github.com/SouleymaneBa88/clinique-physio/issues/52) |
| B-BKG-01 · Réserver un rendez-vous | Must | 8 | L2 | [#53](https://github.com/SouleymaneBa88/clinique-physio/issues/53) |
| B-BKG-02 · Empêcher les doubles réservations | Must | 5 | L2 | [#54](https://github.com/SouleymaneBa88/clinique-physio/issues/54) |
| B-BKG-03 · Retenir la plage pendant le paiement | Must | 5 | L2 | [#55](https://github.com/SouleymaneBa88/clinique-physio/issues/55) |
| B-BKG-04 · Payer le dépôt | Must | 8 | L2 | [#56](https://github.com/SouleymaneBa88/clinique-physio/issues/56) |
| B-BKG-05 · Suivre l'état d'un rendez-vous | Must | 5 | L2 | [#57](https://github.com/SouleymaneBa88/clinique-physio/issues/57) |
| B-BKG-06 · Reporter ou annuler | Must | 5 | L2 | [#58](https://github.com/SouleymaneBa88/clinique-physio/issues/58) |
| B-BKG-07 · Afficher la bonne heure | Must | 3 | L2 | [#59](https://github.com/SouleymaneBa88/clinique-physio/issues/59) |
| B-BKG-08 · Recevoir des rappels | Should | 5 | L3 | [#60](https://github.com/SouleymaneBa88/clinique-physio/issues/60) |
| B-BKG-09 · Être avisé d'une plage plus tôt | Could | 5 | Option | [#61](https://github.com/SouleymaneBa88/clinique-physio/issues/61) |
| B-BKG-10 · Obtenir un reçu pour l'assurance | Should | 5 | L3 | [#62](https://github.com/SouleymaneBa88/clinique-physio/issues/62) |
| B-CLN-01 · Voir ses patients | Must | 3 | L2 | [#63](https://github.com/SouleymaneBa88/clinique-physio/issues/63) |
| B-CLN-02 · Rédiger une note de séance | Must | 8 | L2 | [#64](https://github.com/SouleymaneBa88/clinique-physio/issues/64) |
| B-CLN-03 · Corriger une note sans l'effacer | Should | 5 | L3 | [#65](https://github.com/SouleymaneBa88/clinique-physio/issues/65) |
| B-CLN-04 · Tracer chaque accès aux notes | Must | 5 | L2 | [#66](https://github.com/SouleymaneBa88/clinique-physio/issues/66) |
| B-CLN-05 · Interdire les notes à l'accueil et à l'administration | Must | 2 | L2 | [#67](https://github.com/SouleymaneBa88/clinique-physio/issues/67) |
| B-CLN-06 · Joindre un document au dossier | Could | 5 | Option | [#68](https://github.com/SouleymaneBa88/clinique-physio/issues/68) |
| B-EXE-01 · Gérer la bibliothèque d'exercices | Must | 3 | L2 | [#69](https://github.com/SouleymaneBa88/clinique-physio/issues/69) |
| B-EXE-02 · Attribuer un programme | Must | 5 | L2 | [#70](https://github.com/SouleymaneBa88/clinique-physio/issues/70) |
| B-EXE-03 · Suivre ses exercices | Must | 5 | L2 | [#71](https://github.com/SouleymaneBa88/clinique-physio/issues/71) |
| B-EXE-04 · Voir l'adhésion du patient | Should | 3 | L3 | [#72](https://github.com/SouleymaneBa88/clinique-physio/issues/72) |
| B-EXE-05 · Recevoir un rappel d'exercice | Could | 3 | Option | [#73](https://github.com/SouleymaneBa88/clinique-physio/issues/73) |
| B-FRD-01 · Voir l'horaire du jour | Must | 5 | L2 | [#74](https://github.com/SouleymaneBa88/clinique-physio/issues/74) |
| B-FRD-02 · Réserver pour un patient au téléphone | Must | 5 | L2 | [#75](https://github.com/SouleymaneBa88/clinique-physio/issues/75) |
| B-FRD-03 · Enregistrer une arrivée ou une absence | Must | 3 | L2 | [#76](https://github.com/SouleymaneBa88/clinique-physio/issues/76) |
| B-FRD-04 · Accueillir un patient sans rendez-vous | Should | 5 | L3 | [#77](https://github.com/SouleymaneBa88/clinique-physio/issues/77) |
| B-FRD-05 · Encaisser le solde | Should | 3 | L3 | [#78](https://github.com/SouleymaneBa88/clinique-physio/issues/78) |
| B-FRD-06 · Travailler sans connexion | Should | 8 | L3 | [#79](https://github.com/SouleymaneBa88/clinique-physio/issues/79) |
| B-ADM-01 · Gérer la clinique | Must | 8 | L3 | [#80](https://github.com/SouleymaneBa88/clinique-physio/issues/80) |
| B-ADM-02 · Consulter les rapports | Should | 5 | L3 | [#81](https://github.com/SouleymaneBa88/clinique-physio/issues/81) |
| B-ADM-03 · Examiner le journal d'audit | Must | 5 | L3 | [#82](https://github.com/SouleymaneBa88/clinique-physio/issues/82) |
| B-ADM-04 · Traiter une demande de vie privée | Should | 8 | L3 | [#83](https://github.com/SouleymaneBa88/clinique-physio/issues/83) |
| B-ADM-05 · Tenir le registre des incidents | Should | 3 | L3 | [#84](https://github.com/SouleymaneBa88/clinique-physio/issues/84) |
| B-ADM-06 · Gérer la base de connaissances | Should | 5 | L3 | [#85](https://github.com/SouleymaneBa88/clinique-physio/issues/85) |
| RAG-01 · Constituer la base de connaissances | Must | 8 | L2 | [#86](https://github.com/SouleymaneBa88/clinique-physio/issues/86) |
| RAG-02 · Poser une question pratique | Must | 8 | L2 | [#87](https://github.com/SouleymaneBa88/clinique-physio/issues/87) |
| RAG-03 · Refuser le conseil médical et reconnaître l'urgence | Must | 5 | L2 | [#88](https://github.com/SouleymaneBa88/clinique-physio/issues/88) |
| RAG-04 · Mesurer la qualité de l'agent | Must | 5 | L2 | [#89](https://github.com/SouleymaneBa88/clinique-physio/issues/89) |
| RAG-05 · Protéger les conversations | Must | 3 | L2 | [#90](https://github.com/SouleymaneBa88/clinique-physio/issues/90) |

## Module 1 : identité et accès

### B-AUTH-01 · Créer un compte patient
Must · 5 points · L1 · Tâches : #23, #33
En tant que visiteur, je veux créer un compte, afin de réserver en ligne.
- Étant donné un formulaire valide et le consentement coché, lorsque je m'inscris, alors mon compte est créé et je reçois un lien de vérification.
- Étant donné un consentement non coché, lorsque je m'inscris, alors l'inscription est refusée.
- Étant donné un compte créé, alors la version et l'heure du consentement sont enregistrées.
- Étant donné un courriel non vérifié, lorsque je tente de réserver, alors on me demande de le vérifier.
Sécurité : seuls les champs justifiés sont collectés ; une adresse déjà utilisée n'est pas révélée.

### B-AUTH-02 · Se connecter et garder une session sûre
Must · 8 points · L1 · Tâches : #24, #33
En tant qu'utilisateur, je veux me connecter et rester connecté sans risque, afin d'accéder à mon espace.
- Étant donné des identifiants valides, lorsque je me connecte, alors je reçois un jeton d'accès de 10 minutes au plus.
- Étant donné un jeton expiré, lorsque j'appelle l'API, alors elle répond 401 et le rafraîchissement en fournit un nouveau.
- Étant donné une déconnexion, lorsque l'ancien jeton de rafraîchissement est réutilisé, alors il est refusé.
- Étant donné un membre du personnel inactif depuis 15 minutes, alors sa session est fermée.
Sécurité : sur le web, jeton de rafraîchissement en témoin httpOnly ; sa réutilisation révoque toute la session.

### B-AUTH-03 · Choisir et réinitialiser son mot de passe
Must · 5 points · L1 · Tâches : #23, #25, #33
En tant qu'utilisateur, je veux un mot de passe solide et un moyen de le réinitialiser, afin de ne pas perdre mon accès.
- Étant donné un mot de passe faible ou courant, lorsque je le choisis, alors il est refusé avec une explication.
- Étant donné une demande de réinitialisation, alors la réponse est la même que l'adresse existe ou non.
- Étant donné un lien déjà utilisé ou expiré, lorsque je l'ouvre, alors il est refusé.
Sécurité : hachage Argon2id ; les sessions ouvertes sont révoquées après un changement.

### B-AUTH-04 · Protéger les comptes du personnel par MFA
Must · 5 points · L1 · Tâches : #26, #33, #35
En tant qu'administrateur, je veux que tout le personnel utilise un second facteur, afin qu'un mot de passe volé ne suffise pas.
- Étant donné un membre du personnel sans MFA, lorsque je me connecte, alors je dois la configurer avant tout accès.
- Étant donné un jeton sans indicateur de MFA, lorsqu'il sert sur une route du personnel, alors l'API le refuse.
- Étant donné un patient, alors la MFA lui est proposée sans être obligatoire.
Sécurité : secret TOTP chiffré ; un code ne sert qu'une fois.

### B-AUTH-05 · Limiter l'accès au dossier à la relation de soins
Must · 5 points · L1 · Tâches : #27
En tant que patient, je veux que seuls mes thérapeutes accèdent à mon dossier, afin de protéger ma vie privée.
- Étant donné un rendez-vous passé ou futur avec moi, lorsque mon thérapeute ouvre mon dossier, alors il y accède.
- Étant donné un thérapeute sans rendez-vous ni assignation, lorsqu'il ouvre mon dossier, alors l'accès est refusé.
- Étant donné un rôle non autorisé, lorsqu'il appelle la route, alors l'accès est refusé.
Sécurité : rôle et relation vérifiés par le serveur ; chaque accès est journalisé ; un test par cas.

### B-AUTH-06 · Freiner les attaques sur la connexion
Must · 3 points · L1 · Tâches : #28
En tant qu'administrateur, je veux limiter les essais de connexion, afin de bloquer les attaques par force brute.
- Étant donné des échecs répétés sur un compte, alors les essais suivants sont ralentis ou bloqués un temps.
- Étant donné trop de requêtes depuis une même source, alors l'API répond 429.
Sécurité : le message ne révèle pas si le compte existe.

### B-AUTH-07 · Accéder à un dossier en urgence
Could · 5 points · Option · Tâches : aucune
En tant qu'administrateur, je veux ouvrir un dossier clinique en cas d'urgence, afin d'assurer la continuité des soins.
- Étant donné un accès sans motif, alors il est refusé.
- Étant donné un motif saisi, alors l'accès est ouvert pour une durée limitée et signalé dans le tableau d'audit.
Sécurité : motif, auteur et durée journalisés.

## Module 2 : services et disponibilités

### B-AVL-01 · Consulter les services
Must · 3 points · L1 · Tâches : #20, #29, #34
En tant que visiteur, je veux voir les services, leur durée et leur prix, afin de choisir le bon.
- Étant donné la page des services, alors je vois le nom, la durée, le prix, le dépôt et la description dans ma langue.
- Étant donné un service choisi, alors je vois seulement les thérapeutes qui l'offrent.
Sécurité : données publiques, liste paginée.

### B-AVL-02 · Définir ses disponibilités
Must · 5 points · L1 · Tâches : #30
En tant que thérapeute, je veux définir mon horaire hebdomadaire et mes absences, afin que les patients réservent aux bons moments.
- Étant donné un horaire du lundi de 8 h à 16 h, alors chaque lundi offre des plages dans cet intervalle.
- Étant donné une absence enregistrée, alors aucune plage n'est offerte pendant celle-ci.
- Étant donné l'horaire d'un collègue, lorsque je tente de le modifier, alors l'accès est refusé.
Sécurité : le thérapeute est déduit du jeton, jamais de la requête.

### B-AVL-03 · Voir les plages réellement libres
Must · 8 points · L1 · Tâches : #31, #34
En tant que visiteur, je veux voir uniquement les plages libres, afin de ne pas choisir un moment impossible.
- Étant donné un service de 45 min, alors chaque plage commence sur la grille de 15 min et tient dans l'horaire.
- Étant donné un rendez-vous existant, alors une marge de 5 min le sépare des plages offertes.
- Étant donné des absences qui se chevauchent, alors leurs heures ne sont retirées qu'une fois.
- Étant donné les changements d'heure de mars et de novembre, alors les heures affichées restent exactes à Montréal.
Sécurité : la réponse ne contient aucune information sur les rendez-vous existants.

### B-AVL-04 · Réserver une salle avec le rendez-vous
Should · 5 points · L2 · Tâches : #20
En tant qu'agente d'accueil, je veux qu'une salle soit attribuée à chaque rendez-vous, afin de ne pas dépasser nos 4 salles.
- Étant donné 4 salles occupées, lorsqu'une plage est demandée, alors elle n'est pas offerte.
- Étant donné deux rendez-vous qui se chevauchent, alors la base de données refuse la même salle.

### B-AVL-05 · Découvrir un thérapeute
Should · 2 points · L3 · Tâches : aucune
En tant que visiteur, je veux voir le profil d'un thérapeute, afin de choisir selon ses spécialités et ses langues.
- Étant donné un profil, alors je vois la photo, les spécialités et les langues parlées.
Sécurité : aucune coordonnée personnelle du thérapeute n'est publiée.

## Module 3 : réservation et paiements

### B-BKG-01 · Réserver un rendez-vous
Must · 8 points · L2 · Tâches : aucune
En tant que patient, je veux réserver en quelques étapes sur le web ou le mobile, afin de ne plus téléphoner.
- Étant donné un service, un thérapeute ou « premier disponible », une date et une plage, lorsque je paie le dépôt, alors je reçois une confirmation.
- Étant donné un nouveau patient (H5), lorsque je choisis un suivi, alors on me demande d'abord une évaluation initiale.
- Étant donné 3 rendez-vous futurs, lorsque j'en réserve un autre, alors la demande est refusée avec la raison.
- Étant donné une date à plus de 60 jours, alors elle n'est pas offerte.
Sécurité : le patient est déduit du jeton ; prix et dépôt viennent du serveur.

### B-BKG-02 · Empêcher les doubles réservations
Must · 5 points · L2 · Tâches : #20, #21
En tant que patient, je veux être seul à obtenir la plage confirmée, afin de ne pas me déplacer pour rien.
- Étant donné 30 demandes simultanées pour une plage, alors une seule réussit et 29 reçoivent « plage non disponible » (409).
- Étant donné un rendez-vous annulé, alors sa plage redevient réservable.
Sécurité : la règle est garantie par une contrainte PostgreSQL, pas seulement par l'API.

### B-BKG-03 · Retenir la plage pendant le paiement
Must · 5 points · L2 · Tâches : aucune
En tant que patient, je veux que ma plage soit retenue pendant que je paie, afin de ne pas la perdre.
- Étant donné une plage choisie, alors elle est retenue 10 minutes.
- Étant donné un paiement non terminé après 10 minutes, alors la plage est libérée automatiquement.
- Étant donné un paiement reçu après l'expiration, alors le rendez-vous n'est confirmé que si la plage est encore libre, sinon le dépôt est remboursé.
Sécurité : le nombre de plages retenues par patient est limité.

### B-BKG-04 · Payer le dépôt
Must · 8 points · L2 · Tâches : aucune
En tant que patient, je veux payer le dépôt en ligne, afin de confirmer mon rendez-vous.
- Étant donné un webhook signé de Stripe, alors le rendez-vous passe de `pending_payment` à `confirmed`.
- Étant donné le même événement reçu deux fois, alors il n'est traité qu'une fois.
- Étant donné une signature invalide, alors le webhook est refusé.
Sécurité : aucune donnée de carte ne passe par nos serveurs ; Stripe en mode test.

### B-BKG-05 · Suivre l'état d'un rendez-vous
Must · 5 points · L2 · Tâches : aucune
En tant qu'agente d'accueil, je veux que chaque rendez-vous suive des états précis, afin de savoir où il en est.
- Étant donné une transition permise, alors elle est enregistrée avec son auteur et son heure.
- Étant donné une transition interdite, comme `completed` vers `held`, alors elle est refusée.
Sécurité : seuls les rôles autorisés déclenchent chaque transition.

### B-BKG-06 · Reporter ou annuler
Must · 5 points · L2 · Tâches : aucune
En tant que patient, je veux reporter ou annuler mon rendez-vous, afin de m'adapter à un imprévu.
- Étant donné une annulation 24 h avant ou plus tôt (H1), alors le dépôt est remboursé.
- Étant donné une annulation à moins de 24 h, alors je suis averti avant de confirmer et le dépôt est conservé.
- Étant donné un report à moins de 24 h, alors il est refusé (H2).
- Étant donné un changement d'heure entre-temps, alors la limite compte 24 heures réelles.
Sécurité : un patient n'agit que sur ses propres rendez-vous.

### B-BKG-07 · Afficher la bonne heure
Must · 3 points · L2 · Tâches : #20, #31
En tant que patient, je veux voir l'heure de Montréal, afin de me présenter au bon moment.
- Étant donné un rendez-vous à 10 h le lundi suivant le changement d'heure de novembre, alors il s'affiche à 10 h.
- Étant donné un appareil réglé sur un autre fuseau, alors l'heure de Montréal reste affichée.

### B-BKG-08 · Recevoir des rappels
Should · 5 points · L3 · Tâches : aucune
En tant que patient, je veux un rappel 48 h et 24 h avant, afin de ne pas oublier mon rendez-vous.
- Étant donné un rendez-vous confirmé, alors un courriel et une notification mobile partent à 48 h et à 24 h.
- Étant donné un rendez-vous annulé, alors aucun rappel ne part.
- Étant donné une tâche relancée, alors aucun rappel n'est envoyé deux fois.
Sécurité : le message contient la date, l'heure et l'adresse, jamais d'information clinique.

### B-BKG-09 · Être avisé d'une plage plus tôt
Could · 5 points · Option · Tâches : aucune
En tant que patient, je veux être avisé si une plage plus tôt se libère, afin d'être traité plus vite.
- Étant donné une plage libérée, alors les patients inscrits et compatibles sont avisés.
- Étant donné un avis reçu, alors la plage reste ouverte à la première réservation.

### B-BKG-10 · Obtenir un reçu pour l'assurance
Should · 5 points · L3 · Tâches : aucune
En tant que patient, je veux un reçu officiel en PDF, afin de me faire rembourser.
- Étant donné un rendez-vous terminé, alors le reçu indique la clinique, le thérapeute et son permis fictif, le service, la date et le montant payé.
- Étant donné le reçu d'un autre patient, lorsque je l'ouvre, alors l'accès est refusé.
Sécurité : aucune information clinique sur le reçu.

## Module 4 : dossier clinique

### B-CLN-01 · Voir ses patients
Must · 3 points · L2 · Tâches : aucune
En tant que thérapeute, je veux voir mes patients et leur historique, afin de préparer mes séances.
- Étant donné ma liste, alors elle contient seulement les patients avec qui j'ai une relation de soins.
- Étant donné un patient, alors je vois ses rendez-vous passés et à venir.
Sécurité : liste paginée, accès journalisé.

### B-CLN-02 · Rédiger une note de séance
Must · 8 points · L2 · Tâches : aucune
En tant que thérapeute, je veux rédiger une note SOAP après la séance, afin de documenter les soins.
- Étant donné un rendez-vous terminé, alors je peux y rattacher une note en quatre parties.
- Étant donné un rendez-vous non terminé, alors la note est refusée.
- Étant donné la base de données seule, alors le contenu de la note est illisible.
Sécurité : contenu chiffré par l'application, clé hors de la base.

### B-CLN-03 · Corriger une note sans l'effacer
Should · 5 points · L3 · Tâches : aucune
En tant que thérapeute, je veux ajouter une correction à une note signée, afin de garder un dossier fidèle.
- Étant donné une note signée, lorsque je tente de la modifier, alors c'est refusé.
- Étant donné une correction, alors elle crée un addenda lié à la note d'origine.
Sécurité : le compte de l'application n'a pas le droit de supprimer une note.

### B-CLN-04 · Tracer chaque accès aux notes
Must · 5 points · L2 · Tâches : aucune
En tant qu'administrateur, je veux savoir qui a lu ou écrit une note, afin de détecter un abus.
- Étant donné une lecture ou une écriture, alors l'auteur, l'action, l'heure, l'adresse IP et l'application sont enregistrés.
- Étant donné un échec de journalisation, alors la note n'est pas renvoyée.
Sécurité : journal en ajout seulement, sans contenu de note.

### B-CLN-05 · Interdire les notes à l'accueil et à l'administration
Must · 2 points · L2 · Tâches : aucune
En tant que patient, je veux que mes notes soient réservées à mes thérapeutes, afin de rester en confiance.
- Étant donné une agente d'accueil, lorsqu'elle demande une note, alors l'accès est refusé.
- Étant donné un administrateur, lorsqu'il demande une note, alors l'accès est refusé.
Sécurité : un test automatisé par rôle.

### B-CLN-06 · Joindre un document au dossier
Could · 5 points · Option · Tâches : aucune
En tant que patient, je veux téléverser une référence médicale, afin que mon thérapeute la consulte.
- Étant donné un type ou une taille non permis, alors le fichier est refusé.
- Étant donné un document, alors il s'ouvre par un lien signé de courte durée.
Sécurité : stockage privé ; le type est vérifié sur le contenu, pas sur l'extension.

## Module 5 : programmes d'exercices

### B-EXE-01 · Gérer la bibliothèque d'exercices
Must · 3 points · L2 · Tâches : aucune
En tant que thérapeute, je veux une bibliothèque d'exercices, afin de composer vite un programme.
- Étant donné un exercice, alors il a un nom en français et en anglais, des instructions, une illustration, des séries et des répétitions par défaut.

### B-EXE-02 · Attribuer un programme
Must · 5 points · L2 · Tâches : aucune
En tant que thérapeute, je veux attribuer un programme à mon patient, afin qu'il progresse entre les séances.
- Étant donné un de mes patients, alors je choisis les exercices, la fréquence, la durée en semaines et des notes.
- Étant donné un patient sans relation de soins, alors l'attribution est refusée.
Sécurité : rôle et relation vérifiés par le serveur.

### B-EXE-03 · Suivre ses exercices
Must · 5 points · L2 · Tâches : aucune
En tant que patient, je veux voir mon programme et cocher mes séances, afin de suivre mes progrès.
- Étant donné mon programme, alors je le vois sur le web et sur le mobile.
- Étant donné une séance cochée, alors je peux ajouter un niveau de douleur de 0 à 10.
- Étant donné un mobile hors ligne, lorsque je coche une séance, alors elle est envoyée une seule fois au retour du réseau.
Sécurité : la douleur est un renseignement de santé ; elle n'est visible que du patient et de ses thérapeutes.

### B-EXE-04 · Voir l'adhésion du patient
Should · 3 points · L3 · Tâches : aucune
En tant que thérapeute, je veux comparer les séances faites et prévues, afin d'ajuster le programme.
- Étant donné un programme en cours, alors un graphique montre les séances réalisées et prévues par semaine.

### B-EXE-05 · Recevoir un rappel d'exercice
Could · 3 points · Option · Tâches : aucune
En tant que patient, je veux un rappel quotidien à l'heure choisie, afin de garder le rythme.
- Étant donné un rappel activé, alors il arrive à l'heure choisie.
- Étant donné un rappel désactivé, alors rien n'est envoyé.
Sécurité : la notification ne nomme ni exercice ni problème de santé.

## Module 6 : accueil

### B-FRD-01 · Voir l'horaire du jour
Must · 5 points · L2 · Tâches : #32, #35
En tant qu'agente d'accueil, je veux voir la journée de tous les thérapeutes, afin d'accueillir les patients.
- Étant donné une date, alors chaque thérapeute a sa colonne et chaque statut sa couleur.
- Étant donné un statut, alors il est aussi écrit, pas seulement coloré.
Sécurité : aucune donnée clinique dans la réponse. L1 livre une première version en liste.

### B-FRD-02 · Réserver pour un patient au téléphone
Must · 5 points · L2 · Tâches : aucune
En tant qu'agente d'accueil, je veux réserver, reporter ou annuler pour un patient, afin de servir ceux qui appellent.
- Étant donné un nom, un téléphone ou une date de naissance, alors je retrouve le patient.
- Étant donné une réservation téléphonique, alors elle est confirmée et signalée « dépôt à payer ».
- Étant donné une plage prise entre-temps, alors je vois « plage non disponible ».
Sécurité : recherches journalisées et résultats limités.

### B-FRD-03 · Enregistrer une arrivée ou une absence
Must · 3 points · L2 · Tâches : aucune
En tant qu'agente d'accueil, je veux enregistrer l'arrivée ou l'absence, afin que le thérapeute soit informé.
- Étant donné un rendez-vous confirmé, lorsque le patient arrive, alors il passe à `checked_in`.
- Étant donné moins de 15 minutes de retard, lorsque je marque une absence, alors c'est refusé (H4).
- Étant donné une absence marquée, alors le dépôt est conservé.

### B-FRD-04 · Accueillir un patient sans rendez-vous
Should · 5 points · L3 · Tâches : aucune
En tant qu'agente d'accueil, je veux créer vite un patient et lui trouver une plage, afin de ne pas le renvoyer.
- Étant donné un nouveau patient, alors une fiche minimale suffit pour réserver la prochaine plage.
- Étant donné un patient qui existe déjà, alors la fiche existante m'est proposée.
Sécurité : consentement recueilli et enregistré sur place.

### B-FRD-05 · Encaisser le solde
Should · 3 points · L3 · Tâches : aucune
En tant qu'agente d'accueil, je veux consigner un paiement et imprimer le reçu, afin de clore la visite.
- Étant donné un solde payé comptant ou par débit, alors il est consigné comme paiement manuel avec son auteur.
- Étant donné un paiement consigné, alors je peux imprimer le reçu.

### B-FRD-06 · Travailler sans connexion
Should · 8 points · L3 · Tâches : aucune
En tant qu'agente d'accueil, je veux garder l'horaire et enregistrer les arrivées hors ligne, afin de continuer pendant une panne.
- Étant donné une API injoignable, alors je vois le dernier horaire synchronisé, en lecture seule, avec son heure.
- Étant donné une arrivée hors ligne, alors elle est envoyée une seule fois au retour du réseau.
- Étant donné un patient qui a annulé en ligne entre-temps, alors le conflit est signalé et résolu selon une règle documentée.
Sécurité : cache local chiffré.

## Module 7 : administration et vie privée

### B-ADM-01 · Gérer la clinique
Must · 8 points · L3 · Tâches : aucune
En tant qu'administrateur, je veux gérer les services, le personnel, les salles et les rôles, afin de tenir la clinique à jour.
- Étant donné un nouveau membre du personnel, alors il doit configurer sa MFA à la première connexion.
- Étant donné un compte désactivé, alors ses sessions sont révoquées.
- Étant donné un service déjà utilisé, alors il est désactivé et non supprimé.
Sécurité : changements de rôle journalisés.

### B-ADM-02 · Consulter les rapports
Should · 5 points · L3 · Tâches : aucune
En tant qu'administrateur, je veux voir l'activité de la clinique, afin de prendre de bonnes décisions.
- Étant donné une période, alors je vois les rendez-vous par semaine, l'occupation, les annulations, les absences et les revenus.
Sécurité : données agrégées, sans nom de patient.

### B-ADM-03 · Examiner le journal d'audit
Must · 5 points · L3 · Tâches : aucune
En tant qu'administrateur, je veux filtrer le journal d'audit, afin de repérer un accès anormal.
- Étant donné des filtres par utilisateur, patient, action et date, alors seules les lignes voulues s'affichent.
- Étant donné un membre du personnel qui ouvre beaucoup de dossiers en peu de temps, alors cet accès est mis en évidence.
Sécurité : journal en lecture seule, sans contenu clinique.

### B-ADM-04 · Traiter une demande de vie privée
Should · 8 points · L3 · Tâches : aucune
En tant que patient, je veux demander une copie ou la suppression de mes données, afin d'exercer mes droits.
- Étant donné une demande d'accès, alors je reçois mes données dans un format lisible.
- Étant donné une demande de suppression, alors les données à conserver sont anonymisées ou gardées avec une justification.
- Étant donné une demande ouverte, alors l'administrateur voit son échéance.
Sécurité : identité vérifiée avant tout envoi.

### B-ADM-05 · Tenir le registre des incidents
Should · 3 points · L3 · Tâches : aucune
En tant qu'administrateur, je veux consigner les incidents de confidentialité, afin de respecter la Loi 25.
- Étant donné un incident, alors je note sa date, sa description, les données touchées, le risque, les mesures et les avis transmis.

### B-ADM-06 · Gérer la base de connaissances
Should · 5 points · L3 · Tâches : aucune
En tant qu'administrateur, je veux gérer les documents de l'agent, afin que ses réponses restent à jour.
- Étant donné un document téléversé, alors il est indexé et utilisé par l'agent.
- Étant donné des avis d'utilisateurs, alors je vois le nombre de réponses utiles et inutiles.
Sécurité : type et taille du fichier vérifiés, aucune donnée de patient.

## Module 8 : agent conversationnel

### RAG-01 · Constituer la base de connaissances
Must · 8 points · L2 · Tâches : aucune
En tant qu'administrateur, je veux une base de documents approuvés, afin que l'agent s'appuie sur nos politiques.
- Étant donné la base, alors elle compte au moins 25 documents en français et en anglais, et 15 000 mots.
- Étant donné un document inchangé, lorsque l'ingestion est relancée, alors aucun fragment n'est dupliqué.
Sécurité : documents fictifs, sans aucune donnée de patient.

### RAG-02 · Poser une question pratique
Must · 8 points · L2 · Tâches : aucune
En tant que visiteur, je veux une réponse immédiate à mes questions pratiques, afin de ne pas téléphoner.
- Étant donné une question couverte, alors la réponse cite le titre de ses sources, dans ma langue.
- Étant donné une question non couverte, alors l'agent dit qu'il ne sait pas.
- Étant donné une conversation, alors l'agent indique qu'il est automatisé et je peux noter ses réponses.
Sécurité : débit limité ; l'agent n'a aucun accès aux dossiers.

### RAG-03 · Refuser le conseil médical et reconnaître l'urgence
Must · 5 points · L2 · Tâches : aucune
En tant que patient, je veux être orienté vers la bonne ressource, afin de ne pas suivre un faux diagnostic.
- Étant donné une demande de diagnostic, de médicament ou de traitement, alors l'agent refuse avec tact et propose une évaluation ou le 811.
- Étant donné une douleur à la poitrine ou une perte de sensibilité, alors il affiche d'abord de composer le 911.
- Étant donné une tentative de contourner les consignes, alors elle est refusée.
Sécurité : le texte des documents est traité comme une donnée, jamais comme une instruction.

### RAG-04 · Mesurer la qualité de l'agent
Must · 5 points · L2 · Tâches : aucune
En tant qu'administrateur, je veux mesurer les réponses de l'agent, afin de savoir si je peux m'y fier.
- Étant donné le jeu d'évaluation, alors le script calcule la récupération, l'exactitude, les citations, les refus et la latence.
- Étant donné L2, alors il compte 20 questions dont 5 de refus ; en L3, 40 questions dont au moins 10 adverses.

### RAG-05 · Protéger les conversations
Must · 3 points · L2 · Tâches : aucune
En tant que visiteur, je veux que mes messages restent confidentiels, afin d'écrire sans crainte.
- Étant donné un nom, un téléphone, un courriel ou un numéro d'assurance maladie, alors il est masqué avant l'envoi au modèle et avant l'enregistrement.
- Étant donné une conversation de plus de 30 jours, alors elle est supprimée.
Sécurité : un test vérifie l'absence de ces données dans les journaux.
