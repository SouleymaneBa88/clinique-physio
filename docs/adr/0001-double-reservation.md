# 0001 : Empêcher les doubles réservations dans PostgreSQL

**Statut :** acceptée · **Date :** 2026-12-16 · **Exigences :** B-BKG-02, B-BKG-03, RA-B-01, défi B-D1

## Contexte

Deux patients peuvent demander la même plage au même instant. Si l'API vérifie d'abord que la plage est libre, puis insère le rendez-vous, les deux vérifications peuvent réussir avant la première insertion.

## Options

| Option | Avantage | Limite |
|---|---|---|
| Vérifier puis insérer | Simple | Laisse passer la double réservation |
| Verrouiller la ligne du thérapeute | Fonctionne | Un seul oubli dans le code suffit à casser la règle |
| Transactions `SERIALIZABLE` | Général | Chaque transaction doit savoir recommencer |
| Contrainte d'exclusion | Toujours appliquée, quel que soit le code | Propre à PostgreSQL |

## Décision

La table `appointments` porte une contrainte d'exclusion sur le thérapeute et l'intervalle `tstzrange`, et une seconde sur la salle. Elles ignorent les rendez-vous annulés, expirés ou marqués absents.

```sql
EXCLUDE USING gist (therapist_id WITH =, during WITH &&)
  WHERE (status NOT IN ('cancelled_by_patient', 'cancelled_by_clinic', 'no_show', 'expired'))
```

Avant d'insérer, l'API verrouille la ligne du thérapeute (`FOR NO KEY UPDATE`), pour que les demandes passent une par une. Le verrou donne l'ordre, la contrainte donne la garantie : si un code futur oublie le verrou, la règle tient toujours.

L'API traduit l'erreur de PostgreSQL en réponse 409 « plage non disponible ».

## Conséquences

- L'intervalle est de forme `[début, fin)` : un rendez-vous peut commencer à l'heure exacte où un autre finit.
- La condition d'une contrainte ne peut pas dépendre de l'heure courante. Une retenue de plus de 10 minutes bloque donc la plage tant que son statut n'a pas changé. Avant d'insérer, la même transaction passe à `expired` les retenues dépassées de cette plage. Chaque demande de retenue fait aussi le ménage des autres retenues dépassées, sans tâche planifiée : l'hébergement gratuit de l'API s'endort.
- L'état `expired` s'ajoute à ceux du cahier des charges. Il est à faire valider par l'enseignant.
- La marge de 5 minutes n'est pas dans la contrainte. L'API relit donc les plages libres sous le verrou du thérapeute, juste avant d'insérer : deux demandes simultanées sur des plages voisines ne peuvent pas la réduire.
- Sans le verrou, les demandes simultanées s'attendent mutuellement et PostgreSQL doit les interrompre une à une. Mesuré sur 30 demandes : 29 secondes sans verrou, 0,13 seconde avec.
- Deux réservations de thérapeutes différents ne se bloquent pas. Quand une salle sera attribuée (B-AVL-04), un interblocage entre thérapeutes redeviendra possible et devra être traité.
