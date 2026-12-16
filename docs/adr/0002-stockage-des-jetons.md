# 0002 : Conserver les jetons selon le type de client

**Statut :** acceptée · **Date :** 2026-12-16 · **Exigences :** B-AUTH-02, défi B-D4

## Contexte

L'API remet un jeton d'accès court et un jeton de rafraîchissement plus long. Un script injecté dans le site peut lire tout ce que JavaScript peut lire, dont `localStorage`.

## Options pour le web

| Option | Vol par un script injecté | Après rechargement de la page |
|---|---|---|
| `localStorage` | Les deux jetons sont lisibles, même plus tard | Session conservée |
| Mémoire seule | Limité à la page ouverte | Session perdue |
| Accès en mémoire, rafraîchissement en témoin `httpOnly` | Le jeton long reste illisible | Session rétablie par un appel à l'API |

## Décision

| Client | Jeton d'accès (10 min au plus) | Jeton de rafraîchissement |
|---|---|---|
| Web | Mémoire | Témoin `httpOnly`, `Secure`, `SameSite=Strict`, limité à `/api/v1/auth` |
| Mobile | Mémoire | SecureStore (Keychain ou Keystore) |
| Bureau | Mémoire | Mémoire : l'agente se reconnecte à chaque ouverture |

- Le serveur conserve seulement l'empreinte du jeton de rafraîchissement.
- Chaque utilisation le remplace. La réutilisation d'un ancien jeton révoque toute la session.
- Pour le personnel, il expire après 15 minutes sans activité.
- Quand l'API reçoit le jeton par témoin, elle ne le renvoie jamais dans le corps de la réponse.

## Conséquences

- Un script injecté pourrait encore agir tant que la page est ouverte. La politique CSP et l'échappement de React restent donc nécessaires.
- Un témoin est envoyé automatiquement par le navigateur. `SameSite=Strict` et la vérification de l'en-tête `Origin` protègent le rafraîchissement contre les requêtes venues d'un autre site.
- Deux onglets peuvent rafraîchir en même temps et déclencher à tort la révocation. Le client devra n'envoyer qu'un rafraîchissement à la fois.
- Un jeton d'accès déjà émis reste valable jusqu'à son expiration, soit 10 minutes au plus.
