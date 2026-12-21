# Modèle de menaces

Ce document cherche ce qui pourrait mal tourner, avant d'écrire le code. Il suit la méthode STRIDE et s'appuie sur l'[architecture](architecture.md) et la [classification des données](classification-donnees.md).

| Lettre | Menace | Question posée |
|---|---|---|
| **S** | Usurpation d'identité | Peut-on se faire passer pour un autre ? |
| **T** | Altération | Peut-on modifier une donnée sans en avoir le droit ? |
| **R** | Répudiation | Peut-on nier une action ? |
| **I** | Divulgation | Peut-on lire une donnée interdite ? |
| **D** | Déni de service | Peut-on bloquer le service ? |
| **E** | Élévation de privilèges | Peut-on obtenir plus de droits ? |

**Gravité :** élevée (données de santé ou prise de contrôle d'un compte), moyenne (données personnelles, argent ou service interrompu), faible (gêne limitée).
**État :** « En place » ou livrable prévu. Une mesure prévue ne protège pas encore.

## Ce qu'il faut protéger

1. Les notes cliniques et les rendez-vous des patients
2. Les comptes, surtout ceux du personnel
3. La justesse de l'agenda et des paiements
4. Les clés et les secrets
5. Le journal d'audit, qui sert de preuve

## Qui pourrait attaquer

| Profil | But possible |
|---|---|
| Inconnu sur Internet | Voler des comptes ou des données, bloquer le site |
| Patient curieux | Voir les données d'un autre patient, éviter les frais |
| Membre du personnel | Lire un dossier sans raison professionnelle |
| Dépendance piégée | Exécuter du code dans l'API ou le navigateur |

## Frontières de confiance

Une frontière est un endroit où l'on ne peut plus croire ce qui arrive sans le vérifier.

```mermaid
flowchart LR
  subgraph z1[Zone non fiable]
    clients[Navigateur, mobile, bureau]
  end
  subgraph z2[Services externes]
    stripe[Stripe]
    llm[Modèle de langage]
    courriel[Service de courriel]
  end
  subgraph z3[Zone contrôlée]
    api[API]
    cles[Clés et secrets]
  end
  subgraph z4[Données]
    db[(PostgreSQL)]
  end

  clients -->|F1| api
  stripe -->|F2| api
  api -->|F3| llm
  api -->|F3| courriel
  api -->|F4| db
  cles --> api
```

| Frontière | Règle |
|---|---|
| F1 : clients vers API | Tout est vérifié : identité, droits, format. Aucun prix ni rôle envoyé par un client n'est accepté |
| F2 : Stripe vers API | Seul un webhook à la signature valide est traité |
| F3 : API vers services externes | Aucune information clinique ne sort |
| F4 : API vers base | Compte restreint, champs sensibles déjà chiffrés |

## Flux 1 : authentification

| N° | Type | Menace | Gravité | Mesures | Exigences | État |
|---|---|---|---|---|---|---|
| A1 | S | Essais massifs de mots de passe | Élevée | Limitation de débit, blocage temporaire, MFA du personnel | B-AUTH-04, B-AUTH-06 | L1 |
| A2 | S | Vol du jeton de rafraîchissement | Élevée | Témoin `httpOnly`, rotation, révocation si un ancien jeton revient | B-AUTH-02 | L1 |
| A3 | S | Code MFA intercepté puis réutilisé | Moyenne | Chaque code n'est accepté qu'une fois | B-AUTH-04 | L1 |
| A4 | T | Jeton d'accès modifié ou signé avec un autre algorithme | Élevée | Signature vérifiée, algorithme imposé par l'API | B-AUTH-02 | L1 |
| A5 | R | Un employé nie s'être connecté | Moyenne | Connexions réussies et échouées journalisées | B-CLN-04, B-ADM-03 | L1 |
| A6 | I | Découvrir qui est patient grâce aux messages d'erreur | Moyenne | Réponse identique, que le compte existe ou non | B-AUTH-01, B-AUTH-03 | L1 |
| A7 | I | Vol de la base, puis recherche des mots de passe | Élevée | Argon2id, empreintes des jetons, secret MFA chiffré | B-AUTH-03, ENF-02 | L1 |
| A8 | D | Bloquer volontairement le compte d'un autre | Faible | Blocage court et progressif, jamais définitif | B-AUTH-06 | L1 |
| A9 | E | Utiliser un jeton sans MFA sur une route du personnel | Élevée | Indicateur de MFA exigé sur ces routes | B-AUTH-04 | L1 |
| A10 | E | S'inscrire en s'attribuant le rôle administrateur | Élevée | L'inscription crée toujours un patient, champ de rôle refusé | B-AUTH-01, B-AUTH-05 | L1 |
| A11 | D | Envoyer des corps énormes ou beaucoup de connexions à la fois | Moyenne | Corps limité à 64 Kio, deux calculs Argon2id à la fois, limitation de débit | B-AUTH-06 | L1 |
| A12 | S | Prendre un compte par le lien « mot de passe oublié » | Élevée | Lien de 30 minutes à usage unique, sessions fermées, titulaire averti, MFA toujours exigée du personnel | B-AUTH-03 | L1 |

## Flux 2 : réservation et paiement

| N° | Type | Menace | Gravité | Mesures | Exigences | État |
|---|---|---|---|---|---|---|
| R1 | S | Faux webhook pour confirmer sans payer | Moyenne | Signature de Stripe vérifiée sur le corps exact, 5 minutes de tolérance ; le retour du navigateur ne confirme rien (`test_webhook_api.py`) | B-BKG-04 | En place |
| R2 | T | Modifier le prix ou le dépôt dans la requête | Moyenne | Montants lus dans la base ; le webhook vérifie montant et devise (`test_payment_api.py`, `test_webhook_api.py`) | B-BKG-01 | En place |
| R3 | T | Deux patients obtiennent la même plage | Moyenne | Contrainte d'exclusion PostgreSQL | B-BKG-02, RA-B-01 | L1 |
| R4 | T | Le même webhook traité deux fois | Moyenne | Identifiant d'événement unique, noté avec son effet dans une transaction (`test_webhook_api.py`) | B-BKG-04 | En place |
| R5 | T | Annuler le rendez-vous d'un autre en changeant l'identifiant | Moyenne | Propriété vérifiée à chaque requête | B-BKG-06, ENF-04 | L2 |
| R6 | R | Contester une annulation tardive | Moyenne | Historique des états avec auteur et heure | B-BKG-05 | L2 |
| R7 | I | Déduire qui consulte à partir des plages publiques | Moyenne | Seules les plages libres sont renvoyées | B-AVL-03 | L1 |
| R8 | I | Reçu d'un autre patient ouvert par son adresse | Moyenne | Propriété vérifiée à chaque téléchargement | B-BKG-10, ENF-04 | L3 |
| R9 | I | Information clinique dans un rappel | Élevée | Date, heure et adresse seulement | B-BKG-08, RA-B-08 | L3 |
| R10 | D | Retenir toutes les plages sans payer | Moyenne | Retenue de 10 minutes, paiement de 35 minutes au plus, 3 rendez-vous futurs au plus | B-BKG-03, RA-B-05 | En place |
| R11 | I | Carte bancaire captée par la clinique | Élevée | Champ carte servi par Stripe dans un cadre : la carte va directement chez Stripe ; la CSP n'ouvre la page qu'aux domaines de Stripe ; seules les clés de test sont acceptées ([ADR 0012](adr/0012-paiement-carte-dans-la-page.md)) | B-BKG-04 | En place |

## Flux 3 : dossier clinique

| N° | Type | Menace | Gravité | Mesures | Exigences | État |
|---|---|---|---|---|---|---|
| D1 | S | Poste laissé ouvert à l'accueil ou en salle | Élevée | Fermeture après 15 minutes d'inactivité | B-AUTH-02 | L1 |
| D2 | T | Modifier une note après coup | Élevée | Note figée après signature, correction par addenda | B-CLN-03 | L3 |
| D3 | T | Effacer des traces dans le journal d'audit | Élevée | Ajout seulement pour le compte de l'API | B-CLN-04 | L1 |
| D4 | R | Nier avoir lu un dossier | Moyenne | Lecture journalisée, refusée si la journalisation échoue | B-CLN-04 | L2 |
| D5 | I | Un thérapeute ouvre le dossier du patient d'un collègue | Élevée | Relation de soins vérifiée par l'API | B-AUTH-05, RA-B-06 | L1 |
| D6 | I | L'accueil ou l'administrateur lit une note | Élevée | Rôles exclus, un test par rôle | B-CLN-05 | L2 |
| D7 | I | Vol de la base de données | Élevée | Notes chiffrées, clé hors de la base | B-CLN-02 | L2 |
| D8 | I | Donnée de patient dans les journaux techniques | Élevée | Ni paramètres d'URL ni messages d'exception dans les journaux ; identifiants de patient seulement | ENF-13 | En place, à revérifier en L3 |
| D9 | I | Dossier resté dans le cache du navigateur | Moyenne | `Cache-Control: no-store` sur l'API | ENF-03 | En place |
| D10 | I | Employé qui consulte beaucoup de dossiers | Élevée | Accès inhabituels mis en évidence | B-ADM-03 | L3 |
| D11 | T | Script injecté dans un champ texte | Élevée | Échappement de React, politique CSP | ENF-03 | En place, test en L3 |
| D12 | D | Perte de la clé ou de la base | Élevée | Sauvegarde et restauration testées, copie protégée de la clé | ENF-08 | L3 |
| D13 | E | Élargir ses accès en changeant l'identifiant dans l'URL | Élevée | Droits vérifiés par l'API, un test par cas | ENF-04, B-AUTH-05 | L1 |

## Menaces communes

| N° | Type | Menace | Gravité | Mesures | Exigences | État |
|---|---|---|---|---|---|---|
| C1 | I | Secret publié sur GitHub | Élevée | Fichiers `.env` ignorés, détection et blocage à la poussée | ENF-02 | En place |
| C2 | T | Dépendance vulnérable ou piégée | Élevée | Dependabot, `pip-audit`, `npm audit`, CodeQL | ENF-01 | En place |
| C3 | T | Changement non contrôlé de la production | Élevée | `main` protégée, CI obligatoire | Section 6.1 | En place |
| C4 | T | Injection SQL | Élevée | Requêtes paramétrées de SQLAlchemy | ENF-01 | L1 |
| C5 | D | Requêtes trop nombreuses ou trop lourdes | Moyenne | Limitation de débit, listes paginées | ENF-05, ENF-07 | L1 |
| C6 | E | Agent manipulé par une question piégée | Moyenne | Aucun accès aux dossiers, refus testés | RAG-02, RAG-03 | L2 |
| C7 | I | Donnée personnelle envoyée au modèle de langage | Élevée | Masquage avant l'envoi et avant l'enregistrement | RAG-05 | L2 |

## Risques restants

| Risque | Pourquoi il reste | Suite |
|---|---|---|
| Fusion sans relecture par un autre | Projet réalisé par une seule personne | Question posée à l'enseignant ; la CI reste obligatoire |
| Adresse IP falsifiable | L'API est joignable sans passer par Vercel | Seconde limite sur l'adresse de connexion réelle ; le blocage par compte ne dépend pas de l'IP. L'IP du journal d'audit reste indicative |
| Compte maintenu bloqué par un tiers | Un échec suffit à relancer le blocage | Accepté : 15 minutes au plus, sessions ouvertes conservées, titulaire averti par courriel |
| Compteurs de débit perdus au redémarrage | Ils sont en mémoire, car l'API n'a qu'une instance | Accepté ; le blocage par compte est dans la base |
| Jeton d'accès volé valable 10 minutes | Rien ne le distingue du vrai avant la déconnexion | Accepté : durée courte, page protégée par la CSP |
| Employé légitime malveillant | Il a besoin de ses accès pour travailler | Audit et détection, pas de blocage total |
| Accès complet de l'hébergeur | Render détient la clé, Neon détient les données | Accepté pour un projet fictif ; les deux sont séparés |

## Mise à jour

Ce modèle est revu à chaque livrable et lorsqu'un nouveau flux apparaît, par exemple le paiement en L2 ou le mode hors ligne du bureau en L3. Chaque mesure terminée passe à « En place », avec un test qui la vérifie.
