# Défis techniques

Pour chaque défi : le problème, la correction et la preuve.

| Défi | Sujet | État |
|---|---|---|
| B-D1 | Double réservation simultanée | Résolu |
| B-D2 | Fuseaux et changements d'heure | Partiel : plages testées aux deux changements d'heure (L1), règle des 24 h prévue en L2 |
| B-D3 | Accès au dossier d'un autre | Résolu pour les dossiers, les notes et les rendez-vous ; le reçu suivra avec le paiement |
| B-D4 | Jetons et script injecté | Prévu : L3 |
| B-D5 | Conflit hors ligne au bureau | Prévu : L3, si retenu |
| B-D6 | Dérive médicale de l'agent | Prévu : L3 |
| B-D7 | Données sensibles dans les journaux | Prévu : L3 |

## B-D1 : double réservation simultanée

### Le problème

L'idée naturelle est de vérifier que la plage est libre, puis d'enregistrer le rendez-vous. Deux demandes simultanées peuvent alors se croiser :

| Moment | Patient A | Patient B |
|---|---|---|
| 1 | Vérifie : plage libre | |
| 2 | | Vérifie : plage libre |
| 3 | Enregistre | |
| 4 | | Enregistre : double réservation |

Le test `test_checking_before_inserting_is_not_enough` reproduit ce scénario : la plage finit avec deux rendez-vous.

### La correction

**1. Une contrainte d'exclusion** dans PostgreSQL refuse deux rendez-vous actifs du même thérapeute dont les périodes se chevauchent. La base contrôle au moment de l'enregistrement, donc plus rien ne peut se glisser entre la vérification et l'écriture.

**2. Un verrou sur le thérapeute** fait passer les demandes une par une. La contrainte seule donne le bon résultat, mais très lentement, car les demandes s'attendent mutuellement jusqu'à ce que PostgreSQL les interrompe :

| 30 demandes simultanées | Réussites | Refus | Durée |
|---|---|---|---|
| Contrainte seule | 1 | 29 interblocages | 29 s |
| Contrainte et verrou | 1 | 29 plages non disponibles | 0,13 s |

Mesures faites en local sur PostgreSQL 18, sur une table d'essai.

**3. La marge de préparation, vérifiée sous verrou.** Deux rendez-vous doivent être séparés de 5 minutes. La contrainte ne voit que le chevauchement : 10 h et 10 h 30 passeraient tous les deux pour un service de 30 minutes. L'API relit donc les plages libres une fois le verrou obtenu, juste avant d'enregistrer.

**4. Une réponse claire.** L'API reconnaît l'erreur de la contrainte et répond 409 :

```json
{"detail": {"code": "slot_unavailable", "message": "Plage non disponible"}}
```

### La preuve

Le test `test_thirty_simultaneous_requests_give_one_appointment` prépare 30 patients connectés, avec une connexion à la base chacun. Ils appellent la vraie route `POST /api/v1/appointments/hold`, et une barrière les fait partir ensemble. Il vérifie :
- 1 réponse 201 et 29 réponses 409 ;
- un seul rendez-vous dans la base.

Le test `test_preparation_margin_holds_under_pressure` envoie 15 demandes pour 10 h et 15 pour 10 h 30 : une seule réussit. Sans la vérification sous verrou, il échoue.

```bash
cd api
.venv/bin/pytest tests/test_concurrency.py -v
```

Il s'exécute à chaque PR dans `api-ci`.

### Limites

- La contrainte ne connaît pas l'heure : une retenue de plus de 10 minutes reste `held` dans la base jusqu'à la prochaine demande de retenue. Celle-ci passe à `expired` les retenues dépassées (100 au plus par demande), puis libère celles qui gênent sa plage. La recherche de plages les ignore déjà.

Code : `api/app/services/appointments.py` et `api/app/services/booking.py`. Raisonnement complet : [décision 0001](adr/0001-double-reservation.md).

## B-D3 : accès au dossier ou aux notes d'un autre

### Le problème

Chaque note, dossier ou rendez-vous a un identifiant. Une route qui cherche la ressource par cet identifiant seul la rend à toute personne connectée qui le connaît. Or un identifiant se copie depuis un lien, se lit dans un journal ou se devine. C'est la faille IDOR (*Insecure Direct Object Reference*).

Le test `test_problem_an_identifier_alone_opens_any_note` le montre : une requête qui cherche la note de Bob par son seul identifiant la rend, contenu déchiffré compris, quel que soit l'appelant.

### La correction

**1. Le rôle d'abord.** Chaque groupe de routes exige un rôle : `/therapist` pour les thérapeutes, `/desk` pour l'accueil, `/me` et `/appointments` pour les patients. L'accueil et l'administrateur sont refusés (403) avant même la recherche d'une note (B-CLN-05). Le test `test_every_restricted_route_refuses_other_roles` parcourt toutes les routes : une nouvelle route est vérifiée sans rien ajouter.

**2. L'appelant fait partie de la requête.** L'identifiant ne suffit jamais :

| Ressource | Condition ajoutée à la requête |
|---|---|
| Dossier, historique, notes d'un patient | Relation de soins avec ce thérapeute : rendez-vous réel ou assignation (`in_care_of`) |
| Brouillon d'une note | Auteur seulement |
| Écriture d'une note | Thérapeute du rendez-vous |
| Rendez-vous d'un patient | Patient lu dans le jeton, jamais dans la requête |

**3. Un refus qui n'apprend rien.** La réponse est un 404 identique à celui d'une ressource inconnue : un curieux ne peut pas savoir qu'elle existe. La tentative est pourtant inscrite au journal d'audit (`note.read_denied`, `patient.read_denied`, `appointment.read_denied`…), avec l'auteur, l'application et l'adresse.

**4. Des identifiants impossibles à deviner.** Les identifiants sont des UUID aléatoires, pas des numéros qui se suivent. Ce n'est pas la protection : c'est une barrière de plus.

### La preuve

`api/tests/test_challenge_b_d3.py`, un test par cas du cahier :

| Cas | Test | Résultat attendu |
|---|---|---|
| Le problème | `test_problem_an_identifier_alone_opens_any_note` | La requête naïve rend la note d'un autre |
| Thérapeute A sur les notes des patients de B | `test_therapist_a_cannot_read_notes_of_b_patients` | 404 identique à une note inconnue, refus journalisé |
| Thérapeute A sur le dossier des patients de B | `test_therapist_a_cannot_open_the_record_of_b_patients` | 404, refus journalisé |
| Thérapeute A écrit chez B | `test_therapist_a_cannot_write_on_b_patients` | 404 |
| Accueil et administrateur sur les notes | `test_desk_and_admin_cannot_read_any_note` | 403 |
| Patient sur le rendez-vous d'un autre | `test_patient_cannot_read_another_patients_appointment` | 404 identique, refus journalisé |
| Patient sur une note | `test_patient_cannot_read_notes_even_their_own` | 403 |

```bash
cd api
.venv/bin/pytest tests/test_challenge_b_d3.py -v
```

D'autres tests couvrent les mêmes règles en détail : `test_notes_api.py`, `test_access.py`, `test_therapist_patients.py`. Tous s'exécutent à chaque PR dans `api-ci`.

### Limites

- Le reçu n'existe pas encore : il arrive avec le paiement (L2-03). Il suivra la règle du rendez-vous, et son test s'ajoutera à `test_challenge_b_d3.py`.
- Un thérapeute qui suit un patient lit les notes signées de ses collègues sur ce patient : c'est voulu, pour la continuité des soins. Chaque lecture est journalisée.
- Le journal enregistre les refus mais ne déclenche pas encore d'alerte. Le tableau de bord d'audit (L3) les fera ressortir.

Code : `api/app/services/care.py`, `api/app/services/clinical_notes.py`, `api/app/services/schedule.py`.
