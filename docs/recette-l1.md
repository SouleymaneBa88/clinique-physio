# Recette de L1

Vérification des huit artefacts de la section 9.1 du cahier, sur la version en ligne.

- Site : <https://clinique-physio-tawny.vercel.app>
- API : <https://clinique-api-v4m1.onrender.com>

**État au 17 décembre 2026 :** contrôles automatiques réussis ; la version `v0.1.0` attend les essais de la section 3.

## 1. Artefacts

| N° | Artefact | Où | État |
|---|---|---|---|
| 1 | Vision et exigences | [vision.md](vision.md), [backlog.md](backlog.md) | Fait |
| 2 | Architecture et ADR | [architecture.md](architecture.md), [7 ADR](adr) | Fait |
| 3 | Modèle de données | [modele-donnees.md](modele-donnees.md), migrations 0001 à 0005 | Fait |
| 4 | Modèle de menaces, classification | [modele-menaces.md](modele-menaces.md), [classification-donnees.md](classification-donnees.md) | Fait |
| 5 | Contrat d'API | [openapi.json](openapi.json) | Fait |
| 6 | Incrément fonctionnel en ligne | Sections 2 et 3 | À terminer |
| 7 | DevOps | CI par application, `main` protégée, CodeQL, Dependabot, [README](../README.md) | Fait |
| 8 | Gestion de projet | [gestion](gestion/README.md) | À remplir : heures, rencontres, rapports de sprint |

## 2. Contrôles faits en ligne, sans compte

| Contrôle | Résultat |
|---|---|
| API et base disponibles, directement et par le relais du site | 200 |
| `/auth/me`, `/desk/schedule`, `/me/appointments` sans jeton | 401 |
| Services et thérapeutes publics | 200, mais listes vides : données à charger |
| HTTP vers l'API | Redirigé vers HTTPS |
| En-têtes du site : CSP, HSTS, `nosniff`, `Referrer-Policy` | Présents |
| En-têtes de l'API : HSTS, `nosniff`, `X-Frame-Options` | Présents |
| Pages d'accueil, services, thérapeutes, connexion, inscription | 200 |

## 3. Essais à faire en ligne

### Préparation
- [ ] Compte `clinique_app`, données de démonstration et variables de Render en place ([README, première mise en ligne](../README.md))
- [ ] API relancée et disponible

### Patient, sur le site
- [ ] Services, thérapeutes et plages libres affichés, en français et en anglais
- [ ] Inscription, courriel reçu, adresse confirmée, connexion
- [ ] Mot de passe oublié : courriel reçu, nouveau mot de passe accepté, ancien refusé

### Personnel
- [ ] Première connexion : code QR, puis code à 6 chiffres
- [ ] Bureau (Windows, macOS ou Linux) : connexion, horaire du jour, fermeture après 15 minutes sans activité (#35)

### Patient, sur un téléphone
- [ ] Expo Go : connexion, rendez-vous à venir (#12, #36)
- [ ] Application fermée puis rouverte : la session est reprise
- [ ] Déconnexion

## 4. Publier la version

Quand toutes les cases sont cochées et que la CI de `main` est au vert :

```bash
gh release create v0.1.0 --target main --title "v0.1.0 : fondations" --notes-file docs/notes-v0.1.0.md
```

## 5. Limites connues

- L'API gratuite se met en veille : la première réponse peut prendre une minute.
- Deux alertes Dependabot modérées sur `minimatch`, un outil de compilation du mobile absent de l'application livrée.
- La réservation, le paiement, les notes cliniques et l'agent conversationnel arrivent avec L2.
