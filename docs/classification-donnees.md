# Classification des données

Chaque champ du [modèle de données](modele-donnees.md) a un niveau de sensibilité et une mesure de protection. Toutes les données du projet sont fictives, mais elles sont traitées comme si elles étaient réelles.

## Niveaux

| Niveau | Définition | Exemple | Si elle fuit |
|---|---|---|---|
| **Publique** | Visible par tous sur le site | Nom d'un service | Sans conséquence |
| **Interne** | Utile au fonctionnement, réservée au système ou au personnel | État d'un paiement | Aide un attaquant, gêne la clinique |
| **Personnelle** | Concerne une personne identifiable | Téléphone | Atteinte à la vie privée |
| **Santé** | Révèle l'état de santé ou les soins d'une personne | Note clinique | Préjudice grave pour le patient |

En cas de doute, le niveau le plus élevé s'applique. Un champ interne qui permettrait de prendre le contrôle d'un compte est noté « Interne, secret ».

## Mesures

**Pour toutes les données :** HTTPS, connexion chiffrée à la base, requêtes paramétrées, autorisations vérifiées par l'API.

| Code | Mesure |
|---|---|
| RÔLE | Réservé aux rôles autorisés |
| PROPRIO | Le patient ne voit que ses propres données |
| SOIN | Le thérapeute doit avoir une relation de soins avec le patient |
| CHIFFRÉ | Chiffré par l'API, clé absente de la base |
| EMPREINTE | Seule une empreinte est enregistrée, la valeur d'origine est irrécupérable |
| AUDIT | Chaque lecture ou écriture est journalisée |
| MASQUÉ | Jamais écrit dans les journaux techniques, les courriels ou les notifications |
| FIGÉ | Ni modification ni suppression par le compte de l'API |
| JAMAIS | Jamais renvoyé par l'API |

Le champ `id` de chaque table est **interne** : il est impossible à deviner, mais n'accorde aucun droit.

## Accès par rôle

| Données | Visiteur | Patient | Thérapeute | Accueil | Administrateur |
|---|---|---|---|---|---|
| Services, thérapeutes, plages libres | Oui | Oui | Oui | Oui | Oui |
| Coordonnées d'un patient | Non | Les siennes | Ses patients | Oui | Pour une demande de vie privée |
| Rendez-vous | Non | Les siens | Les siens et ceux de ses patients | Oui | Statistiques seulement |
| Paiements et reçus | Non | Les siens | Non | Oui | Statistiques seulement |
| Notes cliniques | Non | Non, sauf par une demande d'accès | Ses patients | Non | Non |
| Programmes d'exercices | Non | Les siens | Ses patients | Non | Non |
| Journal d'audit | Non | Non | Non | Non | Oui |

## Classement de chaque champ

### Comptes et accès

| Table | Champs | Niveau | Mesures |
|---|---|---|---|
| users | email | Personnelle | RÔLE, PROPRIO, MASQUÉ |
| users | password_hash | Interne, secret | EMPREINTE, JAMAIS, MASQUÉ |
| users | mfa_secret_encrypted | Interne, secret | CHIFFRÉ, JAMAIS après l'activation, MASQUÉ |
| users | mfa_last_step | Interne, secret | JAMAIS |
| users | role, email_verified_at, mfa_enabled_at, failed_login_count, locked_until, is_active, created_at | Interne | RÔLE |
| users | language, last_login_at | Personnelle | RÔLE, PROPRIO |
| patients | first_name, last_name, date_of_birth, phone | Personnelle | RÔLE, PROPRIO, SOIN, AUDIT, MASQUÉ |
| patients | emergency_contact_encrypted | Personnelle | CHIFFRÉ, PROPRIO, SOIN, AUDIT, MASQUÉ |
| patients | user_id, created_at | Interne | RÔLE |
| therapists | first_name, last_name, profession, licence_number, specialties, languages, bio_fr, bio_en, photo_url | Publique | Modification par l'administrateur |
| therapists | user_id | Interne | RÔLE |
| auth_sessions | user_id, client_app, mfa_verified, created_at, last_used_at, expires_at, revoked_at | Interne | JAMAIS |
| refresh_tokens | token_hash | Interne, secret | EMPREINTE, JAMAIS, MASQUÉ |
| refresh_tokens | session_id, created_at, used_at | Interne | JAMAIS |
| email_tokens | token_hash | Interne, secret | EMPREINTE, JAMAIS, MASQUÉ |
| email_tokens | user_id, purpose, expires_at, used_at | Interne | JAMAIS |
| consents | user_id, type, version, granted_at, revoked_at | Personnelle | RÔLE, PROPRIO |
| care_assignments | therapist_id, patient_id | Santé | RÔLE, AUDIT |
| care_assignments | assigned_by, created_at | Interne | RÔLE |

### Agenda et paiements

| Table | Champs | Niveau | Mesures |
|---|---|---|---|
| services | name_fr, name_en, description_fr, description_en, duration_min, price_cents, deposit_cents, is_initial_evaluation | Publique | Modification par l'administrateur |
| services | is_active | Interne | RÔLE |
| therapist_services | therapist_id, service_id | Publique | Modification par l'administrateur |
| availability_rules | therapist_id, weekday, start_time, end_time | Interne | RÔLE ; seules les plages libres sont publiques |
| availability_exceptions | reason | Personnelle | RÔLE, MASQUÉ |
| availability_exceptions | therapist_id, during | Interne | RÔLE |
| rooms | name, is_active | Interne | RÔLE |
| appointments | patient_id, therapist_id, service_id, during, status | Santé | RÔLE, PROPRIO, SOIN, AUDIT |
| appointments | price_cents, deposit_cents | Personnelle | RÔLE, PROPRIO |
| appointments | room_id, hold_expires_at, created_by, created_at | Interne | RÔLE |
| appointment_status_history | appointment_id, from_status, to_status | Santé | RÔLE, SOIN |
| appointment_status_history | actor_id, created_at | Interne | RÔLE |
| payments | appointment_id, amount_cents, type, method, created_at | Personnelle | RÔLE, PROPRIO, MASQUÉ |
| payments | status, stripe_id, recorded_by | Interne | RÔLE |
| payment_events | stripe_event_id, payment_id, type, received_at, processed_at | Interne | JAMAIS |

### Dossier clinique et exercices

| Table | Champs | Niveau | Mesures |
|---|---|---|---|
| clinical_notes | content_encrypted | Santé | CHIFFRÉ, SOIN, AUDIT, MASQUÉ, FIGÉ après signature |
| clinical_notes | appointment_id, therapist_id, version, amends_note_id, signed_at, created_at | Santé | SOIN, AUDIT, FIGÉ après signature |
| exercises | name_fr, name_en, description_fr, description_en, instructions_fr, instructions_en, image_url, default_sets, default_reps, is_active | Interne | RÔLE ; le patient voit ceux de son programme |
| programs | notes_encrypted | Santé | CHIFFRÉ, PROPRIO, SOIN, AUDIT, MASQUÉ |
| programs | patient_id, therapist_id, start_date, weeks, created_at | Santé | PROPRIO, SOIN, AUDIT |
| program_items | program_id, exercise_id, sets, reps, frequency, position | Santé | PROPRIO, SOIN |
| exercise_logs | program_item_id, done_at, pain_level | Santé | PROPRIO, SOIN, MASQUÉ |

### Conformité et agent conversationnel

| Table | Champs | Niveau | Mesures |
|---|---|---|---|
| audit_logs | actor_id, patient_id, ip | Personnelle | RÔLE, FIGÉ |
| audit_logs | action, resource_type, resource_id, client_app, created_at | Interne | RÔLE, FIGÉ |
| privacy_requests | patient_id, type, status, details, requested_at, completed_at, response | Personnelle | RÔLE, PROPRIO, AUDIT |
| privacy_requests | handled_by | Interne | RÔLE |
| incident_register | occurred_at, discovered_at, description, data_categories, people_affected, risk_level, measures, cai_notified_at, people_notified_at, recorded_by | Interne | RÔLE, AUDIT ; aucun nom de patient dans le texte ; jamais supprimé |
| kb_documents | title, language, category, version, updated_at, filename | Publique | Modification par l'administrateur, AUDIT |
| kb_documents | body | Publique | Aucune donnée de patient : attestation de l'administrateur, numéro d'assurance maladie refusé |
| kb_documents | origin, uploaded_by | Interne | RÔLE |
| kb_documents | content_hash | Interne | JAMAIS |
| document_chunks | content | Publique | Aucune donnée de patient |
| document_chunks | document_id, position, embedding | Interne | JAMAIS |
| chat_sessions | created_at | Interne | Suppression après 30 jours |
| chat_messages | content | Santé | Renseignements personnels masqués avant l'enregistrement, suppression après 30 jours |
| chat_messages | session_id, role, sources, created_at | Interne | Suppression après 30 jours |
| chat_feedback | message_id, helpful | Interne | Suppression après 30 jours ; l'administrateur n'en voit que les totaux |

## Choix à retenir

1. **Un rendez-vous est une donnée de santé.** Le seul fait de consulter un physiothérapeute renseigne sur l'état d'une personne.
2. **L'accueil voit les rendez-vous, mais pas les notes.** Le niveau Santé n'interdit pas tout accès : il exige une raison liée au travail.
3. **Tout n'est pas chiffré par l'API.** Un champ chiffré ne peut plus servir à chercher ni à trier. Le nom, le téléphone et la date de naissance doivent rester cherchables pour l'accueil. Le chiffrement est donc réservé aux textes libres et aux secrets.
4. **Une note clinique n'est jamais supprimée (RA-B-07).** Un déclencheur refuse toute suppression, pour tous les comptes. Conservation : 5 ans après la dernière visite du patient (valeur fictive pour ce projet). À l'échéance, la note est archivée hors ligne par le responsable, jamais effacée par l'API.
5. **Les messages de l'agent sont classés Santé.** Un visiteur peut y décrire ses symptômes, même si on ne le lui demande pas.

## Risques restants

- Une personne ayant accès à la base lirait les champs non chiffrés, dont les rendez-vous et les niveaux de douleur. L'accès à Neon doit donc rester limité au responsable du projet et être protégé par MFA.
- Une note signée ne change plus, sauf quand le script de rotation de clé la rechiffre. Il l'annonce par le réglage `clinique.key_rotation`, que le compte de l'API pourrait aussi poser : la base ne peut pas vérifier que le contenu déchiffré reste le même. Le code de l'API ne pose jamais ce réglage, et chaque rotation est inscrite au journal d'audit.
- Le masquage automatique des messages peut manquer un nom inhabituel. La suppression après 30 jours limite la portée de cet oubli.
