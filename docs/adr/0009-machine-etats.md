# 0009 : Faire garder la machine à états du rendez-vous par PostgreSQL

**Statut :** acceptée · **Date :** 2026-12-17 · **Exigences :** B-BKG-05, RA-B-02

## Contexte

Un rendez-vous suit `held → pending_payment → confirmed → checked_in → completed`, avec les annulations, l'absence et l'expiration. Chaque transition doit être journalisée avec son auteur. Plusieurs parties du code changeront l'état : retenue, webhook Stripe, annulation, accueil, thérapeute. Un oubli dans l'une d'elles suffirait à créer un état impossible ou un trou dans l'historique.

## Options

| Option | Avantage | Limite |
|---|---|---|
| Vérifier dans chaque route | Simple | Une route oubliée casse la règle |
| Une fonction Python unique | Messages clairs, rôles vérifiés | Une requête directe la contourne |
| Un déclencheur PostgreSQL seul | Toujours appliqué | Erreurs peu lisibles, rôle inconnu de la base |
| Fonction Python et déclencheur | Messages clairs et garantie | Liste des transitions écrite deux fois |

## Décision

`app/services/appointment_status.py` est la seule entrée du code : `change_status` vérifie la transition et le rôle (409 `invalid_transition`, 403 `transition_not_allowed`).

Le déclencheur `appointments_follow_status` (migration 0006) :
- refuse la création d'un rendez-vous ailleurs que dans `held` (patient en ligne) ou `confirmed` (accueil, dépôt payé à l'arrivée) ;
- refuse toute transition absente de la liste ;
- écrit lui-même la ligne d'historique, avec l'auteur lu dans le réglage de transaction `clinique.actor_id`. Vide, l'auteur est le système.

Le rôle `clinique_api` ne peut ni désactiver ni supprimer le déclencheur.

## Conséquences

- L'historique est complet par construction : aucun changement d'état ne lui échappe, même par une requête SQL directe.
- La liste est figée dans la migration ; un test vérifie qu'elle reste identique à celle du code. Changer la machine demande une nouvelle migration.
- Un code qui oublie `set_actor` produit une ligne sans auteur, attribuée au système. `change_status` et la retenue l'appellent toujours.
- Les données de démonstration et les tests suivent les transitions, au lieu de créer directement un rendez-vous terminé.
- L'heure de l'historique est `clock_timestamp()` : deux changements dans une même transaction restent dans l'ordre.
