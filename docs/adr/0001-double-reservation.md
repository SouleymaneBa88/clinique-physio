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

L'API traduit l'erreur de PostgreSQL en réponse 409 « plage non disponible ».

## Conséquences

- L'intervalle est de forme `[début, fin)` : un rendez-vous peut commencer à l'heure exacte où un autre finit.
- La condition d'une contrainte ne peut pas dépendre de l'heure courante. Une retenue de plus de 10 minutes bloque donc la plage tant que son statut n'a pas changé. Avant d'insérer, la même transaction passe à `expired` les retenues dépassées de cette plage.
- L'état `expired` s'ajoute à ceux du cahier des charges. Il est à faire valider par l'enseignant.
- La marge de 5 minutes est appliquée au calcul des plages, pas par la contrainte. Deux demandes simultanées sur des plages voisines peuvent donc la réduire, sans jamais se chevaucher.
- Avec deux contraintes, des insertions simultanées peuvent provoquer un interblocage. PostgreSQL annule alors l'une d'elles, et l'API la recommence une fois.
