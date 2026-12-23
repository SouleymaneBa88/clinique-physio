# Architecture

Ce document décrit l'architecture visée pour la version finale. Les éléments marqués L2 ou L3 ne sont pas encore construits.
Les raisons de chaque choix se trouvent dans les [décisions](#décisions).

## Niveau 1 : contexte

Qui utilise le système, et avec quels services externes il communique.

```mermaid
flowchart TB
  visiteur([Visiteur])
  patient([Patient])
  therapeute([Thérapeute])
  accueil([Agente d'accueil])
  admin([Administrateur])

  systeme[Système de la Clinique Physio Mont-Royal]

  stripe[Stripe, mode test]
  courriel[Service de courriel]
  llm[Fournisseur de modèle de langage : Gemini]

  visiteur -->|consulte, pose des questions| systeme
  patient -->|réserve, paie, suit ses exercices| systeme
  therapeute -->|gère son horaire et ses dossiers| systeme
  accueil -->|accueille et réserve| systeme
  admin -->|administre et contrôle| systeme

  systeme -->|demande un paiement, L2| stripe
  stripe -->|confirme par webhook signé, L2| systeme
  systeme -->|envoie sans information clinique| courriel
  systeme -->|envoie la question et des extraits publics, L2| llm
```

## Niveau 2 : conteneurs

Les applications et la base de données. Tous les échanges externes passent en HTTPS.

```mermaid
flowchart TB
  navigateur([Navigateur])
  telephone([Téléphone du patient])
  poste([Poste de l'accueil])

  subgraph vercel[Vercel]
    web[Application web<br>React et Vite]
    relais[Relais /api]
  end

  subgraph clients[Applications installées]
    mobile[Application mobile<br>Expo]
    bureau[Application de bureau<br>Avalonia]
  end

  subgraph render[Render, Ohio]
    api[API REST<br>FastAPI]
  end

  subgraph neon[Neon, Ohio]
    db[(PostgreSQL et pgvector)]
  end

  navigateur --> web
  navigateur -->|/api/v1| relais
  relais --> api
  telephone --> mobile
  poste --> bureau
  mobile -->|/api/v1| api
  bureau -->|/api/v1| api
  api -->|connexion TLS| db
```

| Conteneur | Responsabilité | Ne fait jamais |
|---|---|---|
| Application web | Afficher, saisir, guider | Décider d'un droit ou d'un prix |
| Application mobile | Rendez-vous, exercices, rappels | Garder un jeton en clair |
| Application de bureau | Horaire, arrivées, encaissement | Accéder à la base de données |
| API | Règles d'affaires, autorisations, journal d'audit | Faire confiance à une valeur calculée par un client |
| PostgreSQL | Conserver les données et garantir les contraintes | Contenir la clé qui déchiffre les notes |

## Intérieur de l'API

```mermaid
flowchart LR
  requete([Requête]) --> middleware[Middlewares<br>journal, en-têtes, CORS]
  middleware --> routeur[Routeur<br>validation, autorisation]
  routeur --> service[Service<br>règles d'affaires]
  service --> modele[Modèles SQLAlchemy]
  modele --> db[(PostgreSQL)]
```

- **`routers`** : reçoit la requête, valide les données avec un schéma, vérifie les droits et appelle un service. Aucune règle d'affaires.
- **`services`** : applique les règles et délimite la transaction.
- **`models`** : décrit les tables.
- **`schemas`** : définit ce qui entre et ce qui sort. Un modèle n'est jamais renvoyé directement, pour ne pas exposer un champ par erreur.

## Parcours d'une réservation (L2)

```mermaid
sequenceDiagram
  actor P as Patient
  participant A as API
  participant B as PostgreSQL
  participant S as Stripe

  P->>A: Choisit une plage
  A->>B: Insère le rendez-vous (held)
  alt La plage est libre
    B-->>A: Accepté
    A-->>P: Plage retenue 10 min
    P->>A: Demande à payer
    A->>B: Passe à pending_payment
    A->>S: Crée le paiement
    A-->>P: Lien de paiement
    P->>S: Paie le dépôt
    S->>A: Webhook signé
    A->>B: Passe à confirmed
    A-->>P: Courriel de confirmation
  else La plage est prise
    B-->>A: Refusé par la contrainte d'exclusion
    A-->>P: 409, plage non disponible
  end
```

## Séparation de l'agent conversationnel (L2)

L'agent répond seulement à partir de documents publics ou internes approuvés. Il n'a accès ni aux rendez-vous, ni aux dossiers, ni aux notes.

Ce choix est volontaire : une consigne donnée au modèle peut être contournée, alors qu'une donnée absente ne peut pas fuiter. Il évite aussi d'envoyer des renseignements de santé à un fournisseur externe. Les messages sont masqués avant d'être envoyés au modèle et avant d'être enregistrés, puis supprimés après 30 jours.

La base de connaissances (`rag/sources`) ne contient donc jamais de renseignement sur un patient ; un test le vérifie à chaque PR. Le fournisseur (Gemini), les embeddings, le découpage et les garde-fous sont décrits dans l'[ADR 0010](adr/0010-assistant-rag.md).

L'administrateur peut aussi téléverser des documents depuis le site (L3). Ils suivent le même découpage et sont indexés tout de suite ; l'ingestion de `rag/sources` les garde. Un fichier téléversé doit être un texte .md ou .txt, l'administrateur atteste qu'il ne contient aucune donnée de patient, et un numéro d'assurance maladie le fait refuser.

## Administration (L3)

Les pages de l'administration (`/administration` sur le site) appellent les routes `/admin` de l'API. Toutes exigent le rôle `admin` et une session validée par la vérification en deux étapes ; chaque modification laisse une ligne au journal d'audit.

| Page | Routes | Règles principales |
|---|---|---|
| Tableau de bord | `/admin/reports/activity`, `/admin/audit`, `/admin/audit/alerts` | Chiffres de la semaine, 8 dernières semaines, occupation, dernières lignes du journal |
| Services, Personnel, Salles | `/admin/services`, `/admin/staff`, `/admin/rooms` | Un élément déjà utilisé est désactivé, jamais supprimé ; un administrateur ne peut ni se rétrograder ni se désactiver |
| Rapports | `/admin/reports/activity` | Période d'au plus un an, comparée à la précédente ; au-delà de 13 semaines, le graphique passe au mois |
| Journal d'audit | `/admin/audit`, `/admin/audit/actions` | Filtres par personne, patient, action et période ; 20 dossiers ou plus ouverts en 15 minutes par une même personne lèvent une alerte |
| Vie privée | `/admin/privacy-requests` | Réponse due 30 jours après la demande ; une suppression attend l'annulation des rendez-vous à venir |
| Incidents | `/admin/incidents` | Registre conservé sans suppression ; un risque élevé rappelle les avis obligatoires |
| Base de connaissances | `/admin/knowledge` | Documents du dépôt en lecture seule ; avis des utilisateurs des 30 derniers jours |

Le patient exerce ses droits depuis son compte (`/me/privacy-requests`) : copie de ses renseignements (export JSON téléchargeable 30 jours), rectification ou suppression.

## Décisions

| N° | Décision | Statut |
|---|---|---|
| [0001](adr/0001-double-reservation.md) | Empêcher les doubles réservations dans PostgreSQL | Acceptée |
| [0002](adr/0002-stockage-des-jetons.md) | Conserver les jetons selon le type de client | Acceptée |
| [0003](adr/0003-relais-api.md) | Relayer l'API par le domaine du site | Acceptée |
| [0004](adr/0004-mobile-expo.md) | Construire le mobile avec Expo | Acceptée |
| [0005](adr/0005-bureau-wpf.md) | Construire le bureau avec WPF et isoler la logique | Remplacée par 0008 |
| [0008](adr/0008-bureau-avalonia.md) | Construire le bureau avec Avalonia (Windows, macOS, Linux) | Proposée (#122) |
| [0006](adr/0006-hebergement.md) | Héberger sur Vercel, Render et Neon | Acceptée |
| [0009](adr/0009-machine-etats.md) | Faire garder la machine à états du rendez-vous par PostgreSQL | Acceptée |
| [0010](adr/0010-assistant-rag.md) | Construire l'assistant avec Gemini, pgvector et des garde-fous avant le modèle | Acceptée |
| [0011](adr/0011-paiement-stripe.md) | Encaisser le dépôt avec Stripe Checkout, confirmé par le webhook seulement | Remplacée par 0012 |
| [0012](adr/0012-paiement-carte-dans-la-page.md) | Payer le dépôt par carte dans la page, pendant les 10 minutes de la retenue | Acceptée |
| [0013](adr/0013-reservation-48-h.md) | Réserver en ligne au moins 48 h d'avance | Acceptée |
| [0007](adr/0007-postgresql-18.md) | Utiliser PostgreSQL 18 | En attente de l'enseignant |
