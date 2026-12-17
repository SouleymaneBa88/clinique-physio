# Recette de L1

Vérification des huit artefacts de la section 9.1 du cahier, sur la version en ligne.

- Site : <https://clinique-physio-tawny.vercel.app>
- API : <https://clinique-api-v4m1.onrender.com>

**État au 17 décembre 2026 :** site, bureau et mobile vérifiés en ligne, en français et en anglais, avec la double authentification du personnel ; restent la fermeture du bureau après 15 minutes, la reprise de session et la déconnexion sur le mobile (section 3).

## 1. Artefacts

| N° | Artefact | Où | État |
|---|---|---|---|
| 1 | Vision et exigences | [vision.md](vision.md), [backlog.md](backlog.md) | Fait |
| 2 | Architecture et ADR | [architecture.md](architecture.md), [7 ADR](adr) | Fait |
| 3 | Modèle de données | [modele-donnees.md](modele-donnees.md), migrations 0001 à 0005 | Fait |
| 4 | Modèle de menaces, classification | [modele-menaces.md](modele-menaces.md), [classification-donnees.md](classification-donnees.md) | Fait |
| 5 | Contrat d'API | [openapi.json](openapi.json) | Fait |
| 6 | Incrément fonctionnel en ligne | Sections 2 et 3 | Presque fait : 3 essais restants |
| 7 | DevOps | CI par application, `main` protégée, CodeQL, Dependabot, [README](../README.md) | Fait |
| 8 | Gestion de projet | [gestion](gestion/README.md) | À remplir : heures, rencontres, rapports de sprint |

## 2. Contrôles faits en ligne, sans compte

| Contrôle | Résultat |
|---|---|
| API et base disponibles, directement et par le relais du site | 200 |
| `/auth/me`, `/desk/schedule`, `/me/appointments` sans jeton | 401 |
| Services et thérapeutes publics | 200 : 5 services (FR et EN), 6 thérapeutes |
| Plages libres sur 7 jours | 648 plages, 6 thérapeutes, heure de Montréal |
| Courriel envoyé trois fois de suite à la même adresse | 4e demande refusée : 429 |
| HTTP vers l'API | Redirigé vers HTTPS |
| En-têtes du site : CSP, HSTS, `nosniff`, `Referrer-Policy` | Présents |
| En-têtes de l'API : HSTS, `nosniff`, `X-Frame-Options` | Présents |
| Pages d'accueil, services, thérapeutes, connexion, inscription | 200 |

## 3. Essais à faire en ligne

### Préparation
- [x] Compte `clinique_app`, données de démonstration et variables de Render en place ([README, première mise en ligne](../README.md))
- [x] API relancée et disponible

### Patient, sur le site
- [x] Services, thérapeutes et plages libres affichés, en français et en anglais
- [x] Inscription, courriel reçu, adresse confirmée, connexion
- [x] Mot de passe oublié : courriel reçu, nouveau mot de passe accepté, ancien refusé

### Personnel
- [x] Première connexion : code QR affiché directement, sans bouton (#124)
- [x] Code à 6 chiffres de Google Authenticator accepté, puis accès à l'espace du personnel
- [x] Bureau sous Linux (Avalonia) : connexion avec code QR et code à 6 chiffres, horaire du jour, en français et en anglais (#35)
- [ ] Bureau : fermeture après 15 minutes sans activité

### Patient, sur un téléphone
- [x] Expo Go : connexion, rendez-vous à venir, en français et en anglais (#12, #36)
- [ ] Application fermée puis rouverte : la session est reprise
- [ ] Déconnexion

## Incidents relevés pendant la recette

| Incident | Cause | Correction |
|---|---|---|
| Aucun courriel reçu | Brevo refusait la clé (401) | Nouvelle clé d'API saisie dans Render |
| Courriel accepté puis rejeté par Brevo | `EMAIL_FROM` ne correspondait pas à l'expéditeur validé (faute de frappe) | Expéditeur validé dans Brevo, `EMAIL_FROM` corrigé dans Render |
| Code QR du personnel jamais affiché : erreur 503 à la création de la clé | `ENCRYPTION_KEY` absente dans Render : la clé de double authentification est chiffrée avant d'être enregistrée | Clé générée et saisie dans Render, copie gardée hors du dépôt |

Les courriels partent d'une adresse Gmail : ils peuvent arriver dans les indésirables. Une vraie clinique utiliserait son propre domaine, authentifié (DKIM, DMARC).

## 4. Publier la version

Quand toutes les cases sont cochées et que la CI de `main` est au vert :

```bash
gh release create v0.1.0 --target main --title "v0.1.0 : fondations" --notes-file docs/notes-v0.1.0.md
```

## 5. Limites connues

- L'API gratuite se met en veille : la première réponse peut prendre une minute.
- Deux alertes Dependabot modérées sur `minimatch`, un outil de compilation du mobile absent de l'application livrée.
- La réservation, le paiement, les notes cliniques et l'agent conversationnel arrivent avec L2.
