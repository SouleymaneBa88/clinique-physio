# Présentation de L1 : déroulé de 20 minutes

| Temps | Sujet | Montrer |
|---|---|---|
| 0 à 2 min | Le besoin : réserver sans téléphoner, dossiers protégés | [vision.md](vision.md) |
| 2 à 5 min | Un serveur, trois clients, et pourquoi | Diagramme des conteneurs, [architecture.md](architecture.md) |
| 5 à 8 min | La double réservation, impossible même avec 30 demandes simultanées | [Défi B-D1](challenges.md) et son test |
| 8 à 11 min | Comptes et sécurité | Schéma des jetons, [modele-menaces.md](modele-menaces.md) |
| 11 à 17 min | Démonstration | Voir plus bas |
| 17 à 18 min | De la PR à la mise en ligne | Une PR et sa CI, tableau GitHub Projects |
| 18 à 20 min | Limites, risques, suite de L2 | [risques.md](gestion/risques.md) |

## Démonstration (6 minutes)

1. **Site :** services, puis plages libres d'un thérapeute. Passer en anglais.
2. **Site :** connexion d'un compte du personnel avec le code à 6 chiffres.
3. **Bureau :** connexion de l'accueil, horaire du jour, puis jour suivant.
4. **Mobile :** connexion d'un patient, rendez-vous à venir. Fermer et rouvrir l'application.
5. **Accès refusé :** le compte de l'accueil est refusé par l'application mobile.

## Avant de commencer

- [ ] Ouvrir `https://clinique-api-v4m1.onrender.com/health` cinq minutes avant, pour réveiller l'API
- [ ] Configurer la vérification en deux étapes des comptes du personnel
- [ ] Masquer les notifications et tout secret à l'écran
- [ ] Garder des captures d'écran, au cas où le réseau manque

## Questions probables

**Pourquoi la base de données et non l'API empêche-t-elle les doubles réservations ?**
Deux demandes peuvent passer la vérification de l'API au même instant. La contrainte d'exclusion de PostgreSQL n'en accepte qu'une.

**Pourquoi deux jetons ?**
Le jeton d'accès dure au plus 10 minutes : volé, il sert peu. Le jeton de renouvellement ne sert qu'une fois : s'il est réutilisé, la session est fermée.

**Où sont gardés les jetons ?**
Web : accès en mémoire, renouvellement dans un témoin `HttpOnly`. Mobile : SecureStore. Bureau : mémoire seulement, car le poste est partagé.

**Comment un thérapeute est-il empêché de lire le dossier d'un autre ?**
L'API vérifie la relation de soins à chaque demande, en plus du rôle.

**Pourquoi stocker les heures en UTC ?**
Aux changements d'heure, une heure locale peut manquer ou arriver deux fois. L'affichage est toujours à l'heure de Montréal.

**Quelle a été l'aide de l'IA ?**
Elle est déclarée dans chaque PR. Savoir expliquer chaque partie du code fait partie de l'évaluation.
