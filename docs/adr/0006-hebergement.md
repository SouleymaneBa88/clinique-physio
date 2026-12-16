# 0006 : Héberger sur Vercel, Render et Neon

**Statut :** acceptée · **Date :** 2026-12-16 · **Exigences :** section 6.3 du cahier, ENF-06, ENF-07

## Contexte

Le projet doit être en ligne dès le départ, uniquement avec des offres gratuites.

## Décision

| Élément | Hébergeur | Raison |
|---|---|---|
| Web | Vercel | Publication automatique et relais `/api` |
| API | Render, en Ohio | Exécute notre image Docker |
| Base de données | Neon, en Ohio | Accepte `btree_gist` et `pgvector` ; la base gratuite de Render expire après 30 jours |

L'API et la base sont dans la même région. Avec l'API en Oregon, une requête passant par la base prenait environ 100 ms de plus ; en Ohio, cet écart n'est plus mesurable.

## Conséquences

- L'API gratuite se met en veille : la première requête peut prendre environ une minute. Il faut la réveiller avant une démonstration.
- Les migrations s'exécutent au démarrage de l'API, car l'offre gratuite n'a pas d'étape séparée. Cela convient à une seule instance.
- Une API en veille n'exécute aucune tâche planifiée. Les rappels de L3 demanderont un déclencheur externe.
- Les données seraient hébergées hors du Québec. Pour une vraie clinique, la Loi 25 exigerait d'évaluer ce transfert au préalable. Ici, toutes les données sont fictives.
