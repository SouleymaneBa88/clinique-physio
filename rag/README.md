# Assistant conversationnel (RAG)

Ce dossier contient la base de connaissances de l'assistant virtuel de la Clinique Physio Mont-Royal (clinique fictive), son ingestion, puis, plus tard, le jeu d'évaluation (section 7 du cahier des charges).

Le modèle de langage et les embeddings viendront de Gemini (L2-21).

## `sources/` : la base de connaissances

Il y a 18 sujets, chacun en français (`sources/fr`) et en anglais (`sources/en`), soit 36 documents et plus de 15 000 mots :

| Catégorie | Sujets |
|---|---|
| Politiques | réservation ; dépôt et paiement ; annulation et report ; retards et absences ; quoi apporter ; tenue vestimentaire ; stationnement, transport et heures ; accessibilité ; confidentialité |
| Assurances | assurances et reçus |
| Information générale | qu'est-ce que la physiothérapie ; évaluation initiale ; physiothérapeute et T.R.P. ; posture et ergonomie ; assistant virtuel |
| Services | services et thérapeutes ; programme d'exercices à la maison |
| FAQ | foire aux questions |

Les règles décrites dans les documents sont celles que l'API applique déjà :
- règle des 24 heures ;
- plage retenue 10 minutes ;
- réservation au plus 60 jours à l'avance ;
- au plus 3 rendez-vous à venir ;
- évaluation initiale d'abord ;
- absence au plus tôt 15 minutes après l'heure prévue.

Si une de ces règles change, il faut changer les documents en même temps.

### Métadonnées

Chaque document commence par un en-tête :

```yaml
---
id: politique-annulation-fr        # unique
title: Politique d'annulation et de report
language: fr                       # fr ou en, comme son dossier
category: politiques
version: "1.0"
date: 2026-12-17                   # AAAA-MM-JJ
translation: cancellation-policy-en  # identifiant de la version dans l'autre langue
---
```

### Aucun renseignement personnel

La base ne contient que des politiques et de l'information générale : jamais de renseignement sur un patient. L'assistant n'est relié à aucun dossier. Seules les coordonnées de démonstration sont permises (`@example.com`, numéros en 555).

## Vérifier la base

```bash
python rag/scripts/check_sources.py
```

Le script vérifie :
- les métadonnées ;
- les paires de traductions ;
- le nombre de documents et de mots ;
- l'absence de courriels, de téléphones et de numéros d'assurance maladie réels.

Le test `api/tests/test_knowledge_base.py` le lance dans la CI.

## Indexer la base (L2-23)

Il faut d'abord ajouter `GEMINI_API_KEY` dans `api/.env`. Ne la mettez jamais dans le dépôt. Ensuite, depuis `api/` :

```bash
.venv/bin/python -m scripts.ingest_knowledge
```

Le script :
- découpe chaque document en fragments de 300 à 800 jetons qui se chevauchent un peu ;
- les vectorise avec `gemini-embedding-001` en 768 dimensions ;
- les range dans `document_chunks`, avec un index HNSW.

Relancer la commande ne revectorise que les documents nouveaux ou modifiés, et supprime ceux qui ont été retirés : aucun doublon. Pour la base en ligne, lancez la même commande avec `DATABASE_URL` pointant vers Neon. Les choix sont expliqués dans l'[ADR 0010](../docs/adr/0010-assistant-rag.md).
