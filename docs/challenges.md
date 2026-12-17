# Défis techniques

Pour chaque défi : le problème, la correction et la preuve.

| Défi | Sujet | État |
|---|---|---|
| B-D1 | Double réservation simultanée | Résolu |
| B-D2 | Fuseaux et changements d'heure | Partiel : plages testées aux deux changements d'heure (L1), règle des 24 h prévue en L2 |
| B-D3 | Accès au dossier d'un autre | Prévu : L2 |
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

**3. Une réponse claire.** L'API reconnaît l'erreur de la contrainte et répond 409 :

```json
{"detail": {"code": "slot_unavailable", "message": "Plage non disponible"}}
```

### La preuve

Le test `test_thirty_simultaneous_requests_give_one_appointment` prépare 30 patients, avec une connexion chacun. Une barrière les fait partir ensemble. Il vérifie :
- 1 réponse 201 et 29 réponses 409 ;
- un seul rendez-vous dans la base.

```bash
cd api
.venv/bin/pytest tests/test_concurrency.py -v
```

Il s'exécute à chaque PR dans `api-ci`.

### Limites

- Le test passe par une route d'essai. La vraie route, réservée aux patients connectés, arrive en L2 et utilisera le même service.
- Une retenue expirée bloque la plage jusqu'à la demande suivante, qui la libère avant d'enregistrer.

Code : `api/app/services/booking.py`. Raisonnement complet : [décision 0001](adr/0001-double-reservation.md).
