Fondations de la clinique : comptes, agenda et trois clients reliés à la même API.

## Contenu
- **Comptes :** inscription avec consentement, courriel de confirmation, connexion, mot de passe oublié. Vérification en deux étapes obligatoire pour le personnel : le code QR s'affiche dès la première connexion, à scanner avec Google Authenticator.
- **Agenda :** services, thérapeutes, disponibilités, calcul des plages libres. PostgreSQL empêche les doubles réservations.
- **Web :** comptes, services, thérapeutes et plages libres, en français et en anglais.
- **Bureau (Avalonia, Windows, macOS, Linux) :** connexion de l'accueil, horaire du jour, fermeture de session après 15 minutes d'inactivité.
- **Mobile :** connexion du patient et rendez-vous à venir.
- **Sécurité :** rôles, relation de soins, limite de tentatives, chiffrement AES-256-GCM, journal d'audit. L'API refuse de démarrer en production sans clé de chiffrement, et la clé peut être changée sans perte de données.

## À savoir
- Données fictives seulement.
- La réservation en ligne et le paiement arrivent avec `v0.2.0`.
