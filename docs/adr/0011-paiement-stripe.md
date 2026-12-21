# 0011 : Encaisser le dépôt avec Stripe Checkout, confirmé par le webhook seulement

**Statut :** remplacée par [0012](0012-paiement-carte-dans-la-page.md) · **Date :** 2026-12-21 · **Exigences :** B-BKG-03, B-BKG-04, B-BKG-05

## Contexte

Un patient qui réserve en ligne paie un dépôt pour confirmer son rendez-vous. La plage est d'abord retenue 10 minutes (`held`, L2-01). Le cahier impose Stripe en mode test. Aucune donnée de carte ne doit passer par nos serveurs.

L'API tourne sur l'offre gratuite de Render. Elle s'endort après une pause, et aucune tâche planifiée n'est possible (L2-02).

## Options

| Question | Option retenue | Options écartées |
|---|---|---|
| Saisie de la carte | Stripe Checkout : page hébergée par Stripe | Stripe Elements dans notre page : la carte reste chez Stripe, mais notre page charge leur script, ce qui ouvre la CSP (`script-src`, `frame-src`) |
| Client | `httpx`, déjà présent, comme pour Gemini (ADR 0010) | SDK `stripe` : une dépendance de plus, plus difficile à simuler |
| Confirmation | Webhook signé de Stripe (L2-04) | Retour du navigateur sur `success_url` : un patient peut ouvrir cette adresse sans avoir payé |
| Expiration d'un paiement abandonné | Échéance dans `hold_expires_at`, vérifiée à chaque demande, comme une retenue | Tâche planifiée : impossible sur l'offre gratuite |

## Décision

### Parcours

1. Le patient retient une plage (`held`, 10 minutes).
2. Il clique sur « Payer le dépôt ». `POST /api/v1/appointments/{id}/checkout` :
   - crée une ligne `payments` (`deposit`, `stripe`, `pending`) ;
   - crée une session Stripe Checkout de 30 minutes, la durée minimale chez Stripe ;
   - passe le rendez-vous à `pending_payment`, avec une échéance de 35 minutes : 30 minutes de paiement, plus 5 minutes pour un webhook en retard.
3. Le site envoie le patient sur `https://checkout.stripe.com/…`. Il refuse toute autre adresse.
4. Stripe envoie l'événement signé `checkout.session.completed` à `POST /api/v1/payments/webhook`. Le webhook passe le paiement à `succeeded` et le rendez-vous à `confirmed`, avec l'auteur `system`. `checkout.session.expired` passe le paiement à `failed` et libère la plage.
5. Le navigateur revient sur `/compte?paiement=recu` ou `/compte?paiement=annule`. Ce retour affiche seulement un message : il ne confirme rien.

Redemander le paiement rouvre la même session Stripe, sans en créer une deuxième. Un rendez-vous sans dépôt (0 $) est confirmé tout de suite.

### Données envoyées à Stripe

Montant, devise `cad`, nom du soin, langue, adresses de retour, échéance, et deux identifiants internes en métadonnées : `appointment_id` et `payment_id`. Aucun nom, courriel ni téléphone : Stripe demande lui-même le courriel sur sa page.

### Garanties

- **Mode test seulement.** L'API refuse de démarrer avec une clé qui ne commence pas par `sk_test_` ou `rk_test_`. Les données sont fictives : une vraie carte ne doit jamais être débitée.
- **Un seul dépôt par rendez-vous.** Un index unique partiel sur `payments (appointment_id)`, pour les dépôts `pending` ou `succeeded`. Le rendez-vous est aussi verrouillé (`FOR UPDATE`) pendant la demande.
- **Pas de double session chez Stripe.** La clé d'idempotence `deposit-{payment_id}` fait qu'un nouvel envoi après une coupure renvoie la même session.
- **Stripe injoignable.** Un point de sauvegarde annule la ligne `payments`. La plage reste retenue et l'API répond 503 `payment_unavailable`.
- **Paiement abandonné.** Une contrainte impose une échéance à tout rendez-vous `pending_payment`. Passé cette échéance, la plage est libérée par le même ménage que les retenues (`expired`, auteur `system`).
- **Pièces comptables.** Le compte de l'API n'a pas le droit `DELETE` sur `payments` ni sur `payment_events`.
- **Sans clé** : le paiement répond 503 ; le reste de l'API fonctionne. Les tests n'utilisent jamais la vraie clé.

### Webhook

- **Signature.** L'en-tête `Stripe-Signature` est vérifié sur le corps exact : HMAC-SHA256 de `t.corps` avec `STRIPE_WEBHOOK_SECRET`, comparaison en temps constant, 5 minutes de tolérance contre le rejeu. Une signature absente, fausse ou ancienne répond 400 et ne change rien. La route n'exige aucune connexion : la signature en tient lieu.
- **Idempotence.** L'identifiant de l'événement est inséré dans `payment_events` (unique), dans la même transaction que son effet. Un événement déjà reçu répond 204 sans rien refaire. Deux envois simultanés : le second attend le premier sur l'index unique. Si le traitement échoue, rien n'est noté et Stripe renvoie l'événement plus tard.
- **Vérifications.** Le paiement doit être `paid`, en `cad`, du montant attendu. Sinon, rien n'est confirmé et une alerte est journalisée.
- **Paiement en retard.** Si la plage a déjà été libérée, le dépôt est remboursé aussitôt (`POST /v1/refunds`, clé d'idempotence `refund-{payment_id}`), et une ligne `refund` est ajoutée.
- **Journaux.** Seuls le type d'événement et l'identifiant du paiement sont journalisés, jamais le contenu de l'événement.

## Conséquences

- Le paiement (#133) et le webhook (#134) sont mis en ligne ensemble. Sans `STRIPE_WEBHOOK_SECRET`, le webhook répond 503 : Stripe réessaie pendant 3 jours, puis le rendez-vous non confirmé expire.
- Un patient qui interrompt le paiement garde sa plage bloquée jusqu'à 35 minutes. Elle compte dans ses 3 rendez-vous à venir pendant ce temps.
- Variables : `STRIPE_SECRET_KEY` et `STRIPE_WEBHOOK_SECRET`, dans `api/.env` en local et dans Render en ligne. Jamais dans le dépôt.
