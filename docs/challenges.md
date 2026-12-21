# Défis techniques

Pour chaque défi : le problème, la correction et la preuve.

| Défi | Sujet | État |
|---|---|---|
| B-D1 | Double réservation simultanée | Résolu |
| B-D2 | Fuseaux et changements d'heure | Résolu : plages, affichage et règle des 24 h testés en mars et en novembre |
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

## B-D2 : fuseau horaire et changements d'heure

### Le problème

La clinique vit à l'heure de Montréal, qui change deux fois par an : UTC−5 en hiver, UTC−4 en été. Trois calculs se trompent si on l'oublie.

**1. Les plages.** Un thérapeute travaille « de 8 h à 16 h », toute l'année. Converti avec un décalage fixe, cet horaire se décale d'une heure pendant la moitié de l'année. Et deux dimanches sont spéciaux :

| Jour | Ce qui se passe à 2 h | Piège |
|---|---|---|
| 2ᵉ dimanche de mars | L'horloge saute de 2 h à 3 h | 2 h 30 n'existe pas : une plage à cette heure n'a pas de sens |
| 1ᵉʳ dimanche de novembre | L'horloge revient de 2 h à 1 h | 1 h 30 existe deux fois : ce sont deux moments différents |

**2. L'affichage.** Un navigateur affiche les heures dans le fuseau de l'appareil. Un patient en voyage, ou un serveur réglé sur UTC, verrait un rendez-vous de 10 h à une autre heure. C'est le critère du cahier : un rendez-vous réservé à 10 h le lundi qui suit le changement de novembre doit s'afficher à 10 h.

**3. La règle des 24 h.** Le dépôt est remboursé si le patient annule au moins 24 h avant (RA-B-03). On l'a d'abord écrite comme une simple soustraction de deux heures de Montréal. Or Python, quand les deux heures portent le même fuseau, soustrait les heures de l'horloge et ignore le changement d'heure :

| Rendez-vous | Annulation | Écart sur l'horloge | Écart réel |
|---|---|---|---|
| Dim. 1ᵉʳ nov. 2026, 10 h | Sam. 31 oct., 10 h 30 | 23 h 30 : gardé | 24 h 30 : remboursé |
| Dim. 8 mars 2026, 10 h | Sam. 7 mars, 9 h 30 | 24 h 30 : remboursé | 23 h 30 : gardé |

Le patient de novembre aurait perdu son dépôt à tort, celui de mars l'aurait récupéré à tort. Les tests de la règle l'ont révélé.

### La correction

**1. Stocker des instants, jamais des heures d'horloge.** Toutes les dates sont des `timestamptz` dans PostgreSQL ; un rendez-vous occupe une période `tstzrange`. L'API refuse une heure sans fuseau (422) : elle ne devine jamais lequel l'appelant voulait dire.

**2. Un seul fuseau, nommé.** `America/Toronto` est l'identifiant officiel de l'heure de Montréal dans la base de données des fuseaux (IANA). Chaque application le nomme au même endroit :

| Application | Fichier |
|---|---|
| API | `api/app/core/clinic_time.py` |
| Site web | `web/src/dates.js` |
| Mobile | `mobile/src/format.ts` |
| Bureau | `desktop/Clinique.Core/Services/ClinicClock.cs` |

**3. Les plages, jour par jour.** L'horaire hebdomadaire reste en heure de Montréal. Pour chaque jour, l'API construit « tel jour à 8 h à Montréal », puis le convertit en UTC : le décalage est celui de ce jour-là. Le reste du calcul (chevauchements, marge de 5 minutes, grille de 15 minutes) se fait en UTC, où une heure dure toujours une heure. L'heure qui manque en mars n'est donc jamais offerte, et celle qui se répète en novembre donne deux plages distinctes.

**4. L'affichage, toujours à Montréal.** L'API rend chaque heure avec le décalage du jour (`2027-11-08T10:00:00-05:00`). Le site web formate avec `timeZone: 'America/Toronto'`, jamais avec le fuseau de l'appareil. Les jours du calendrier sont des dates `AAAA-MM-JJ` comptées en UTC : ajouter un jour ne tombe jamais sur 23 h ou 1 h.

**5. Les 24 h, en temps réel.** `refund_due` convertit les deux instants en UTC avant de les soustraire :

```python
def refund_due(start, now):
    return start.astimezone(UTC) - now.astimezone(UTC) >= FREE_CANCELLATION
```

L'heure de l'annulation est celle du serveur : régler l'horloge du téléphone n'y change rien. L'API donne aussi la limite au patient (`free_change_until`), et le site l'affiche avant qu'il annule.

### La preuve

Un test par cas du cahier, en mars et en novembre :

| Cas | Test | Résultat attendu |
|---|---|---|
| Plages : horaire de 8 h le jour du changement de mars | `test_slots.py::test_spring_day_keeps_the_displayed_hours` | 8 h à Montréal, soit 13 h UTC la veille et 12 h UTC le jour même |
| Plages : l'heure qui manque en mars | `test_slots.py::test_missing_spring_hour_is_never_offered` | Aucune plage de 2 h à 2 h 45 |
| Plages : l'heure qui se répète en novembre | `test_slots.py::test_repeated_autumn_hour_is_offered_twice` | Deux plages de 1 h, une période de 3 h qui dure 4 h |
| Affichage : 10 h avant et après novembre, après mars | `test_challenge_b_d2.py::test_ten_oclock_stays_ten_oclock` | Stocké à 14 h ou 15 h UTC, rendu `10:00-04:00` ou `10:00-05:00` |
| Affichage dans le site web | `web/tests/dates.test.js` | « 10 h 00 » et « 10:00 a.m. » aux trois dates, même jour à 21 h |
| Heure sans fuseau | `test_hold_api.py::test_start_needs_a_timezone` | 422 |
| 24 h : la limite exacte | `test_patient_changes_api.py::test_refund_at_exactly_24_hours_and_not_one_second_later` | Remboursé à 24 h, gardé une seconde plus tard |
| 24 h : novembre | `test_patient_changes_api.py::test_24_hours_across_the_fall_change_are_25_on_the_clock` | Rendez-vous dim. 10 h : remboursé jusqu'à sam. 11 h |
| 24 h : mars | `test_patient_changes_api.py::test_24_hours_across_the_spring_change_are_23_on_the_clock` | Rendez-vous dim. 10 h : remboursé jusqu'à sam. 9 h |

```bash
cd api
.venv/bin/pytest tests/test_slots.py tests/test_challenge_b_d2.py tests/test_patient_changes_api.py -v
cd ../web
TZ=Asia/Tokyo npx vitest run tests/dates.test.js
```

Le test du site web passe quel que soit le fuseau de la machine : il a été lancé à Montréal, en UTC et à Tokyo. Tous ces tests s'exécutent à chaque PR dans `api-ci` et `web-ci`.

### Limites

- Le mobile et le bureau nomment le même fuseau, mais n'ont pas encore leur propre test autour des changements d'heure. Ils s'ajouteront avec leurs écrans de rendez-vous.
- La grille de 15 minutes est alignée en UTC. C'est juste tant que le décalage de Montréal est un nombre entier d'heures, ce qui est le cas.
- La clinique n'ouvre pas la nuit : en pratique, aucun horaire ne touche l'heure qui manque ou celle qui se répète. Le calcul les gère quand même, et les tests le prouvent.

Code : `api/app/services/slots.py`, `api/app/services/payments.py` (`refund_due`), `web/src/dates.js`.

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
