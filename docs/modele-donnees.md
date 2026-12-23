# Modèle de données

Le modèle couvre toutes les entités du cahier des charges (section B.6), plus les tables nécessaires aux sessions et aux liens envoyés par courriel. Les migrations du lot 2 créent les tables marquées **L1** ; les autres suivront avec leur fonctionnalité.

## Règles communes

- **Identifiants :** `uuid`, pour qu'on ne puisse pas deviner celui d'un autre patient. Cela ne remplace jamais le contrôle d'accès.
- **Dates :** `timestamptz`, enregistrées en UTC et affichées à l'heure de Montréal.
- **Montants :** nombres entiers en cents.
- **Listes de valeurs :** `text` avec une contrainte `CHECK`, plus simple à faire évoluer qu'un type `ENUM`.
- **Suppression :** aucune suppression en cascade. Un compte, un service ou une salle est désactivé.
- **Champs `*_encrypted` :** chiffrés par l'API avec une clé absente de la base.

## Diagrammes

Les diagrammes montrent les relations. Les champs sont décrits dans le [dictionnaire](#dictionnaire-de-données).

### Comptes et accès

```mermaid
erDiagram
  users ||--o| patients : "est"
  users ||--o| therapists : "est"
  users ||--o{ auth_sessions : "ouvre"
  auth_sessions ||--|{ refresh_tokens : "renouvelle"
  users ||--o{ email_tokens : "reçoit"
  users ||--o{ consents : "donne"
  therapists ||--o{ care_assignments : "suit"
  patients ||--o{ care_assignments : "est suivi"
```

### Agenda et paiements

```mermaid
erDiagram
  therapists ||--o{ therapist_services : "offre"
  services ||--o{ therapist_services : "est offert"
  therapists ||--o{ availability_rules : "définit"
  therapists ||--o{ availability_exceptions : "déclare"
  patients ||--o{ appointments : "prend"
  therapists ||--o{ appointments : "assure"
  services ||--o{ appointments : "concerne"
  rooms |o--o{ appointments : "accueille"
  appointments ||--|{ appointment_status_history : "change d'état"
  appointments ||--o{ payments : "est payé"
  payments |o--o{ payment_events : "est confirmé"
```

### Dossier clinique et exercices

```mermaid
erDiagram
  appointments ||--o{ clinical_notes : "est documenté"
  therapists ||--o{ clinical_notes : "rédige"
  clinical_notes |o--o{ clinical_notes : "est corrigée"
  patients ||--o{ programs : "suit"
  therapists ||--o{ programs : "attribue"
  programs ||--|{ program_items : "contient"
  exercises ||--o{ program_items : "compose"
  program_items ||--o{ exercise_logs : "est réalisé"
```

### Conformité et agent conversationnel

```mermaid
erDiagram
  users |o--o{ audit_logs : "agit"
  patients |o--o{ audit_logs : "est concerné"
  patients ||--o{ privacy_requests : "demande"
  users |o--o{ privacy_requests : "traite"
  incident_register
  kb_documents ||--|{ document_chunks : "est découpé"
  chat_sessions ||--|{ chat_messages : "contient"
  chat_messages ||--o| chat_feedback : "est évalué"
```

Les tables de l'agent ne sont reliées ni aux comptes ni aux patients. Cette séparation est expliquée dans l'[architecture](architecture.md#séparation-de-lagent-conversationnel-l2).

## Dictionnaire de données

PK : clé primaire. FK : clé étrangère. Un champ est obligatoire, sauf s'il est noté « facultatif ». Chaque table a un `id` de type `uuid` comme clé primaire, sauf indication contraire.

### users (L1)

| Champ | Type | Description |
|---|---|---|
| email | text | Unique, sans tenir compte des majuscules |
| password_hash | text, facultatif | Empreinte Argon2id ; vide si le compte n'est pas encore activé |
| role | text | `patient`, `therapist`, `receptionist`, `admin` |
| language | text | `fr` ou `en`, `fr` par défaut |
| email_verified_at | timestamptz, facultatif | Vérification du courriel |
| mfa_secret_encrypted | bytea, facultatif | Secret TOTP |
| mfa_enabled_at | timestamptz, facultatif | Activation de la MFA |
| mfa_last_step | bigint, facultatif | Dernier code accepté, pour refuser sa réutilisation |
| failed_login_count | integer | Échecs depuis la dernière connexion réussie |
| locked_until | timestamptz, facultatif | Fin du blocage temporaire |
| is_active | boolean | Un compte inactif ne peut pas se connecter |
| last_login_at | timestamptz, facultatif | Dernière connexion |
| created_at | timestamptz | Création |

### patients (L1)

| Champ | Type | Description et justification |
|---|---|---|
| user_id | uuid, FK users, unique | Compte du patient |
| first_name, last_name | text | Identifier le patient à l'accueil et sur le reçu |
| date_of_birth | date | Distinguer deux patients du même nom |
| phone | text | Joindre le patient si la clinique annule |
| emergency_contact_encrypted | bytea, facultatif | Prévenir un proche pendant une séance |
| created_at | timestamptz | Création |

### therapists (L1)

| Champ | Type | Description |
|---|---|---|
| user_id | uuid, FK users, unique | Compte du thérapeute |
| first_name, last_name | text | Nom affiché |
| profession | text | `physiotherapist` ou `rehabilitation_therapist` |
| licence_number | text, unique | Numéro de permis fictif, imprimé sur les reçus |
| specialties, languages | text[] | Spécialités et langues parlées |
| bio_fr, bio_en | text, facultatifs | Présentation |
| photo_url | text, facultatif | Photo du profil |

### auth_sessions et refresh_tokens (L1)

| Table.champ | Type | Description |
|---|---|---|
| auth_sessions.user_id | uuid, FK users | Propriétaire |
| auth_sessions.client_app | text | `web`, `mobile` ou `desktop` |
| auth_sessions.mfa_verified | boolean | Second facteur validé |
| auth_sessions.created_at, last_used_at, expires_at | timestamptz | Durée de vie et inactivité |
| auth_sessions.revoked_at | timestamptz, facultatif | Déconnexion ou réutilisation suspecte |
| refresh_tokens.session_id | uuid, FK auth_sessions | Session |
| refresh_tokens.token_hash | text, unique | Empreinte ; le jeton lui-même n'est jamais enregistré |
| refresh_tokens.created_at | timestamptz | Émission |
| refresh_tokens.used_at | timestamptz, facultatif | Un jeton déjà utilisé qui revient révoque la session |

### email_tokens (L1)

| Champ | Type | Description |
|---|---|---|
| user_id | uuid, FK users | Destinataire |
| purpose | text | `verify_email` ou `reset_password` |
| token_hash | text, unique | Empreinte du jeton placé dans le lien |
| expires_at | timestamptz | Expiration |
| used_at | timestamptz, facultatif | Un lien ne sert qu'une fois |

### consents (L1)

| Champ | Type | Description |
|---|---|---|
| user_id | uuid, FK users | Personne qui consent |
| type | text | `privacy_policy` ou `electronic_communications` |
| version | text | Version du texte accepté |
| granted_at | timestamptz | Accord |
| revoked_at | timestamptz, facultatif | Retrait |

### care_assignments (L1)

Assignation explicite d'un patient à un thérapeute. L'autre forme de relation de soins se déduit des rendez-vous.

| Champ | Type | Description |
|---|---|---|
| therapist_id, patient_id | uuid, PK commune, FK | Thérapeute et patient |
| assigned_by | uuid, FK users | Auteur |
| created_at | timestamptz | Date |

### services et therapist_services (L1)

| Table.champ | Type | Description |
|---|---|---|
| services.name_fr, name_en | text | Nom |
| services.description_fr, description_en | text | Description |
| services.duration_min | integer | 30, 45 ou 60 |
| services.price_cents | integer | Prix, positif ou nul |
| services.deposit_cents | integer | Dépôt, entre 0 et le prix |
| services.is_initial_evaluation | boolean | Évaluation exigée avant un premier suivi |
| services.is_active | boolean | Offert ou retiré |
| therapist_services.therapist_id, service_id | uuid, PK commune, FK | Qui offre quoi |

### availability_rules et availability_exceptions (L1)

| Table.champ | Type | Description |
|---|---|---|
| availability_rules.therapist_id | uuid, FK therapists | Thérapeute |
| availability_rules.weekday | smallint | 1 (lundi) à 7 (dimanche) |
| availability_rules.start_time, end_time | time | Heure **locale de Montréal**, fin après le début |
| availability_exceptions.therapist_id | uuid, FK therapists | Thérapeute |
| availability_exceptions.during | tstzrange | Période non disponible |
| availability_exceptions.reason | text, facultatif | Vacances, formation ; visible du personnel seulement |

### rooms (L1)

| Champ | Type | Description |
|---|---|---|
| name | text, unique | Nom de la salle |
| is_active | boolean | Utilisable ou non |

### appointments (L1)

| Champ | Type | Description |
|---|---|---|
| patient_id | uuid, FK patients | Patient |
| therapist_id | uuid, FK therapists | Thérapeute |
| service_id | uuid, FK services | Service |
| room_id | uuid, FK rooms, facultatif | Salle ; deviendra obligatoire avec B-AVL-04 |
| during | tstzrange | Début inclus, fin exclue |
| status | text | Voir les états ci-dessous |
| hold_expires_at | timestamptz, facultatif | Fin de la retenue de 10 minutes |
| price_cents, deposit_cents | integer | Montants au moment de la réservation |
| created_by | uuid, FK users | Patient ou agente d'accueil |
| created_at | timestamptz | Création |

**États :** `held`, `pending_payment`, `confirmed`, `checked_in`, `completed`, `cancelled_by_patient`, `cancelled_by_clinic`, `no_show`, `expired`.

**Contraintes :** deux contraintes d'exclusion empêchent le chevauchement, l'une par thérapeute, l'autre par salle. Elles ignorent les rendez-vous annulés, absents ou expirés ([décision 0001](adr/0001-double-reservation.md)).

**Transitions :** un déclencheur refuse toute transition hors de la machine à états et la création ailleurs que dans `held` ou `confirmed` ([décision 0009](adr/0009-machine-etats.md)).

```mermaid
stateDiagram-v2
  [*] --> held : patient en ligne
  [*] --> confirmed : accueil, dépôt à l'arrivée
  held --> pending_payment
  held --> expired
  held --> cancelled_by_patient
  pending_payment --> confirmed : paiement reçu
  pending_payment --> expired
  pending_payment --> cancelled_by_patient
  pending_payment --> cancelled_by_clinic
  confirmed --> checked_in
  confirmed --> cancelled_by_patient
  confirmed --> cancelled_by_clinic
  confirmed --> no_show
  checked_in --> completed
```

### appointment_status_history (L1)

| Champ | Type | Description |
|---|---|---|
| appointment_id | uuid, FK appointments | Rendez-vous |
| from_status | text, facultatif | Vide à la création |
| to_status | text | Nouvel état |
| actor_id | uuid, FK users, facultatif | Vide si le système a agi |
| created_at | timestamptz | Moment du changement |

Écrite par le déclencheur des transitions, jamais par l'API : l'historique ne peut pas manquer un changement.

### payments et payment_events (L2)

| Table.champ | Type | Description |
|---|---|---|
| payments.appointment_id | uuid, FK appointments | Rendez-vous payé |
| payments.amount_cents | integer | Montant, supérieur à 0 |
| payments.type | text | `deposit`, `balance`, `refund`, `fee` |
| payments.method | text | `stripe`, `cash`, `debit` |
| payments.status | text | `pending`, `succeeded`, `failed` |
| payments.stripe_id | text, unique, facultatif | Référence Stripe |
| payments.recorded_by | uuid, FK users, facultatif | Agente, pour un paiement manuel |
| payments.created_at | timestamptz | Création |
| payment_events.stripe_event_id | text, unique | Empêche de traiter deux fois le même événement |
| payment_events.payment_id | uuid, FK payments, facultatif | Paiement concerné |
| payment_events.type | text | Type d'événement Stripe |
| payment_events.received_at | timestamptz | Réception |
| payment_events.processed_at | timestamptz, facultatif | Fin du traitement |

Un seul dépôt `pending` ou `succeeded` par rendez-vous (index unique partiel). Un rendez-vous `pending_payment` a toujours une échéance dans `hold_expires_at` : 30 minutes de paiement chez Stripe, plus 5 minutes ([ADR 0011](adr/0011-paiement-stripe.md)).

Une ligne `fee` indique qu'un dépôt déjà payé est conservé. Elle ne compte pas une seconde fois dans les revenus.

### clinical_notes (L2)

| Champ | Type | Description |
|---|---|---|
| appointment_id | uuid, FK appointments | Rendez-vous terminé |
| therapist_id | uuid, FK therapists | Auteur |
| content_encrypted | bytea | Les quatre parties SOAP, chiffrées ensemble (AES-256-GCM, liées à l'identifiant de la note) |
| version | integer | 1 pour l'original, puis 2, 3… sur le même rendez-vous |
| amends_note_id | uuid, FK clinical_notes, facultatif | Note corrigée, du même rendez-vous ; vide seulement pour la version 1 |
| signed_at | timestamptz, facultatif | Signature ; la note ne change plus ensuite |
| created_at | timestamptz | Création |

**Contraintes :** une seule version 1 par rendez-vous ; un addenda corrige une note du même rendez-vous. Deux déclencheurs (migration 0007) refusent toute suppression et toute modification d'une note signée ; l'identité d'une note (rendez-vous, auteur, version) ne change jamais. Le compte de l'API n'a pas le droit `DELETE`. La clé utilisée se lit dans le premier octet de la valeur chiffrée : aucune colonne `key_version`.

### exercises, programs, program_items et exercise_logs (L2)

| Table.champ | Type | Description |
|---|---|---|
| exercises.name_fr, name_en | text | Nom |
| exercises.description_fr, description_en | text | Description |
| exercises.instructions_fr, instructions_en | text | Consignes |
| exercises.image_url | text, facultatif | Illustration |
| exercises.default_sets, default_reps | integer | Valeurs proposées |
| exercises.is_active | boolean | Proposé ou retiré |
| programs.patient_id, therapist_id | uuid, FK | Patient et auteur |
| programs.start_date | date | Début |
| programs.weeks | integer | Durée |
| programs.notes_encrypted | bytea, facultatif | Consignes personnelles |
| programs.created_at | timestamptz | Création |
| program_items.program_id, exercise_id | uuid, FK | Programme et exercice |
| program_items.sets, reps | integer | Séries et répétitions |
| program_items.frequency | integer | Séances par semaine |
| program_items.position | integer | Ordre d'affichage |
| exercise_logs.id | uuid, PK | Créé par le téléphone : un second envoi ne crée pas de doublon |
| exercise_logs.program_item_id | uuid, FK program_items | Exercice réalisé |
| exercise_logs.done_at | timestamptz | Moment |
| exercise_logs.pain_level | smallint, facultatif | 0 à 10 |
| exercise_logs.created_at | timestamptz | Réception par l'API |

**Contraintes :** séries de 1 à 10, répétitions de 1 à 100, de 1 à 14 séances par semaine, programme de 1 à 52 semaines, douleur de 0 à 10 ; une seule ligne par position dans un programme. Les consignes du programme sont chiffrées comme les notes et rechiffrées par le script de rotation. La bibliothèque fictive (12 exercices FR/EN) est chargée par le script de données. Le compte de l'API ne supprime ni exercice ni programme : un exercice se retire avec `is_active`.

### audit_logs (L1)

| Champ | Type | Description |
|---|---|---|
| id | bigint, PK | Numéro croissant |
| actor_id | uuid, FK users, facultatif | Auteur ; vide pour un échec de connexion |
| action | text | Par exemple `patient.read` |
| resource_type, resource_id | text, facultatifs | Élément consulté ou modifié |
| patient_id | uuid, FK patients, facultatif | Patient concerné |
| ip | inet, facultatif | Adresse IP |
| client_app | text, facultatif | Application utilisée |
| created_at | timestamptz | Moment |

Index sur `(patient_id, created_at)` et `(actor_id, created_at)`. Aucun contenu clinique n'y est écrit.

### privacy_requests et incident_register (L3)

| Table.champ | Type | Description |
|---|---|---|
| privacy_requests.patient_id | uuid, FK patients | Demandeur |
| privacy_requests.type | text | `access`, `deletion`, `rectification` |
| privacy_requests.status | text | `received`, `in_progress`, `completed`, `refused` |
| privacy_requests.details | text, facultatif | Précisions du patient ; obligatoire pour une rectification |
| privacy_requests.requested_at | timestamptz | Demande ; la réponse est due 30 jours plus tard |
| privacy_requests.completed_at | timestamptz, facultatif | Fin ; l'export d'une demande d'accès reste téléchargeable 30 jours |
| privacy_requests.handled_by | uuid, FK users, facultatif | Administrateur qui a traité la demande |
| privacy_requests.response | text, facultatif | Réponse envoyée au patient : obligatoire pour un refus, elle explique aussi ce qui est conservé après une suppression |
| incident_register.occurred_at, discovered_at | timestamptz | Incident et découverte ; la découverte ne précède jamais l'incident |
| incident_register.description | text | Faits, sans nom de patient |
| incident_register.data_categories | text[] | Renseignements touchés : `identity`, `contact`, `health`, `payment`, `account` |
| incident_register.people_affected | integer, facultatif | Nombre de personnes touchées, s'il est connu |
| incident_register.risk_level | text | `low`, `medium`, `high` ; `high` oblige à aviser la Commission d'accès à l'information et les personnes |
| incident_register.measures | text | Mesures prises |
| incident_register.cai_notified_at, people_notified_at | timestamptz, facultatif | Avis transmis à la Commission et aux personnes touchées |
| incident_register.recorded_by | uuid, FK users | Administrateur qui a consigné l'incident |

Un index unique partiel empêche deux demandes ouvertes du même type pour un patient. L'API peut lire, ajouter et modifier ces deux tables, jamais en supprimer une ligne : le registre des incidents ne se vide pas.

Une suppression traitée ferme le compte : courriel remplacé par une adresse anonyme, mot de passe, double authentification, téléphone et contact d'urgence effacés. Sans dossier clinique, le nom et la date de naissance sont aussi anonymisés ; sinon le dossier est gardé 5 ans et les paiements 6 ans, et la réponse au patient l'explique.

### kb_documents, document_chunks et chat_* (L2)

| Table.champ | Type | Description |
|---|---|---|
| kb_documents.source_id | text, unique | Identifiant de l'en-tête du document (`politique-annulation-fr`), ou `televerse-…` pour un document téléversé |
| kb_documents.title, language, category, version | text | Métadonnées du document |
| kb_documents.published_on | date | Date de l'en-tête |
| kb_documents.content_hash | text | Texte, modèle, dimension et découpage : évite de réindexer un document inchangé |
| kb_documents.updated_at | timestamptz | Mise à jour |
| kb_documents.origin | text | `repository` (rag/sources, géré dans Git) ou `admin` (téléversé dans l'administration, L3) |
| kb_documents.body | text, facultatif | Texte d'un document téléversé, gardé pour le réindexer si le modèle change ; obligatoire si `origin = 'admin'` |
| kb_documents.filename | text, facultatif | Nom du fichier téléversé (.md ou .txt) |
| kb_documents.uploaded_by | uuid, FK users, facultatif | Administrateur qui l'a téléversé ; vidé si le compte disparaît |
| document_chunks.document_id | uuid, FK kb_documents, suppression en cascade | Document d'origine |
| document_chunks.position | integer, unique avec document_id | Ordre dans le document |
| document_chunks.heading | text | Titres des sections couvertes |
| document_chunks.content | text | Fragment de 300 à 800 jetons |
| document_chunks.tokens | integer | Estimation du nombre de jetons |
| document_chunks.embedding | vector(768) | `gemini-embedding-001`, normalisé ; index HNSW cosinus ([ADR 0010](adr/0010-assistant-rag.md)) |
| chat_sessions.created_at | timestamptz | Suppression après 30 jours |
| chat_sessions.last_message_at | timestamptz | Dernier message |
| chat_messages.session_id | uuid, FK chat_sessions, suppression en cascade | Conversation |
| chat_messages.role | text | `user` ou `assistant` |
| chat_messages.content | text | Texte déjà masqué (noms, téléphones, courriels, assurance maladie, codes postaux) |
| chat_messages.language | text | `fr` ou `en` |
| chat_messages.kind | text, facultatif | Pour une réponse : `answer`, `unknown`, `refusal` ou `emergency` |
| chat_messages.sources | jsonb, facultatif | Documents cités : titre et identifiant |
| chat_messages.latency_ms | integer, facultatif | Temps de réponse |
| chat_messages.created_at | timestamptz | Moment |
| chat_feedback.message_id | uuid, clé primaire, FK chat_messages | Réponse évaluée ; un second avis remplace le premier |
| chat_feedback.helpful | boolean | Utile ou non |

## Choix à retenir

1. **Les horaires récurrents sont en heure locale.** « Lundi à 8 h » doit rester 8 h après un changement d'heure. En UTC, l'horaire se décalerait d'une heure deux fois par an. Les rendez-vous, eux, sont des moments précis, donc en UTC.
2. **Les montants sont copiés dans le rendez-vous.** Un changement de tarif ne modifie pas une réservation déjà faite.
3. **`deposit_payment_id` est retiré.** Le cahier le propose dans `appointments`, mais `payments` pointe déjà vers le rendez-vous. Garder les deux liens permettrait qu'ils se contredisent.
4. **Un patient créé par l'accueil a un compte sans mot de passe.** Il l'active avec un lien reçu par courriel. Cela suppose une adresse courriel (H6, voir la [vision](vision.md)).
5. **Deux comptes PostgreSQL.** Le propriétaire exécute les migrations. L'API utilise un compte membre du rôle `clinique_api`, qui ne peut ni changer les tables, ni modifier ou supprimer une ligne d'audit ou d'historique. Chaque migration qui ajoute une table lui accorde seulement les droits nécessaires.

## Conservation

| Données | Durée |
|---|---|
| Notes cliniques et rendez-vous | 5 ans après la dernière visite (valeur fictive du cahier) |
| Conversations avec l'agent | 30 jours |
| Sessions et liens expirés | Suppression périodique, durée à fixer dans la tâche L1-18 |
| Journal d'audit | À fixer avec le dossier de vie privée, en L3 |
| Demandes liées à la vie privée et registre des incidents | Conservés ; le registre ne se vide jamais |
| Dossier clinique après une demande de suppression | 5 ans (OPPQ) ; paiements 6 ans |
