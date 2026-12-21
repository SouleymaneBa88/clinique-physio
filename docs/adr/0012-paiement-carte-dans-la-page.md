# 0012 : Payer le dépôt par carte dans la page, pendant les 10 minutes de la retenue

**Statut :** acceptée · **Date :** 2026-12-21 · **Remplace :** [0011](0011-paiement-stripe.md) · **Exigences :** B-BKG-03, B-BKG-04, B-BKG-05

## Contexte

Le cahier exige une retenue de 10 minutes pendant le paiement, libérée si le dépôt n'est pas payé (B-BKG-03). La maquette de réservation montre le champ « Carte (Stripe, mode test) » sous le compte à rebours « Plage retenue encore 9 min 42 s ».

L'ADR 0011 envoyait le patient sur Stripe Checkout, la page de paiement hébergée par Stripe. Or Stripe refuse une session Checkout qui expire en moins de 30 minutes. Pour la garder, l'API prolongeait la retenue à 35 minutes au clic sur « Payer ». La règle des 10 minutes n'était donc plus tenue, et la maquette pas suivie.

## Options

| Question | Option retenue | Options écartées |
|---|---|---|
| Saisie de la carte | Payment Element de Stripe dans notre page : un cadre servi par Stripe | Stripe Checkout : session de 30 minutes au moins, page hors du site |
| Paiement chez Stripe | Payment Intent, sans échéance imposée | Checkout Session |
| Moyens de paiement | Ceux du tableau de bord, sauf ceux qui quittent la page (`allow_redirects=never`) : la carte et Link | `payment_method_types=card` : refusé par l'API actuelle de Stripe |
| Clé publique | Remise par l'API avec le paiement | Variable de construction du site : une configuration de plus sur Vercel |
| Confirmation | L'API relit le paiement chez Stripe ; le webhook signé fait de même si le navigateur ne revient pas | Le navigateur annonce le paiement : un patient pourrait l'imiter |

## Décision

### Parcours

1. Le patient retient une plage (`held`, 10 minutes).
2. Le site appelle aussitôt `POST /api/v1/appointments/{id}/pay`. L'API :
   - crée une ligne `payments` (`deposit`, `stripe`, `pending`) ;
   - crée un Payment Intent chez Stripe (montant, `cad`, clé d'idempotence `deposit-{payment_id}`) ;
   - passe le rendez-vous à `pending_payment` ;
   - répond avec le secret client du paiement, la clé publique et `pay_until`, la fin des 10 minutes.
3. Le site affiche le champ carte de Stripe sous le compte à rebours. La carte va directement chez Stripe.
4. Le patient clique sur « Payer le dépôt » : `stripe.confirmPayment` avec `redirect: 'if_required'`. Une carte se paie sans quitter la page ; seule une vérification de la banque (3-D Secure) peut s'ouvrir dans un cadre.
5. Le site rappelle `POST /pay`. L'API relit le paiement chez Stripe : s'il est `succeeded`, en `cad` et du bon montant, le rendez-vous passe à `confirmed` avec l'auteur `system`.
6. Le webhook `payment_intent.succeeded` confirme de la même façon si le navigateur s'est fermé. `payment_intent.canceled` libère la plage.

### Les 10 minutes

- Le champ carte se ferme à `pay_until`, la fin de la retenue. L'API ne rend plus le secret client après cette heure (409 `hold_expired`).
- Une carte validée à la dernière seconde est confirmée un instant plus tard. La plage attend donc 2 minutes de plus (`CONFIRMATION_GRACE`) avant d'être libérée.
- Un paiement qui arrive après la libération est remboursé aussitôt, comme dans l'ADR 0011.

### CSP

La page charge le script de Stripe. La politique s'ouvre aux seuls domaines de Stripe, et à rien d'autre :

| Directive | Ajout |
|---|---|
| `script-src` | `https://js.stripe.com https://*.js.stripe.com` |
| `frame-src` | `https://js.stripe.com https://*.js.stripe.com https://hooks.stripe.com` |
| `connect-src` | `https://api.stripe.com` |
| `img-src` | `https://*.stripe.com` |

Ni `unsafe-inline` ni `unsafe-eval`. Le test `la CSP n'ouvre la page qu'à Stripe` le vérifie. Le champ a été chargé dans Chrome avec ces en-têtes, sans aucun refus de la CSP.

### Garanties gardées de l'ADR 0011

Mode test seulement (`sk_test_`, `rk_test_`, et maintenant `pk_test_`), un seul dépôt par rendez-vous, idempotence chez Stripe, Stripe injoignable sans effet (503 et plage toujours retenue), webhook signé et idempotent, aucune donnée personnelle envoyée à Stripe.

## Conséquences

- La règle des 10 minutes du cahier est tenue, et la page suit la maquette.
- Une variable de plus en ligne : `STRIPE_PUBLISHABLE_KEY` (`pk_test_…`) dans Render. Sans elle, le paiement répond 503.
- Le webhook écoute `payment_intent.succeeded` et `payment_intent.canceled` au lieu des événements Checkout.
- La CSP du site n'est plus fermée à tout tiers : elle s'ouvre à Stripe, et à Stripe seulement.
- Vérifié contre Stripe en mode test : paiement créé, carte 4242 acceptée, paiement relu (2 500 ¢, `cad`), remboursement réussi ; une carte refusée laisse le paiement en attente d'une autre carte.
