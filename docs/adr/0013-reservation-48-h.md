# 0013 : Réserver en ligne au moins 48 h d'avance

**Statut :** acceptée · **Date :** 2026-12-21 · **Exigences :** B-BKG-01, B-BKG-06, B-BKG-08, RA-B-03, RA-B-05

## Contexte

Le cahier ne fixe aucun délai minimal pour réserver : un patient pouvait prendre à 9 h une plage de 15 h le jour même. Deux autres règles perdent alors leur sens :

- **Les rappels** partent 48 h et 24 h avant le rendez-vous (B-BKG-08). Un rendez-vous pris la veille n'en recevrait aucun.
- **L'annulation** n'est remboursée qu'à 24 h ou plus du début (RA-B-03). Un rendez-vous pris le jour même ne pourrait jamais être annulé sans frais, ni reporté en ligne.

## Décision

Un patient réserve en ligne au moins **48 h** avant le début du rendez-vous. C'est une décision du projet, qui complète le cahier.

| Où | Règle |
|---|---|
| `GET /availability` | Aucune plage dans les 48 prochaines heures |
| `POST /appointments/hold` | 422 `too_soon` à moins de 48 h |
| `POST /appointments/{id}/reschedule` | La nouvelle plage suit la même règle : 422 `too_soon` |
| Accueil (`/desk`) | Non concerné : au téléphone ou sans rendez-vous, le jour même reste possible (B-FRD-02, B-FRD-04) |

Les 48 h sont une durée réelle, comptée en UTC comme la règle des 24 h (défi B-D2). La constante est `BOOKING_NOTICE` dans `api/app/services/availability.py`.

Le site ne montre aucune plage à moins de 48 h. Aujourd'hui et demain sont marqués « — » et le calendrier s'ouvre sur la semaine du premier jour réservable. Une phrase sous le calendrier donne la règle et le numéro de la clinique. La liste des plages est redemandée chaque minute, et une plage devenue trop proche disparaît d'une page restée ouverte.

## Conséquences

- Tout rendez-vous pris en ligne reçoit ses deux rappels et peut être annulé sans frais pendant au moins 24 h.
- Un patient pressé appelle la clinique. Le message d'erreur et la note du calendrier le lui disent.
- Une heure passée est refusée par la même règle, avant même la recherche de la plage.
