"""Données de démonstration. Toutes les personnes sont fictives."""

from datetime import time

# (prénom, nom, spécialités, langues)
THERAPISTS = [
    ("Camille", "Laforest", ["Réadaptation sportive"], ["fr", "en"]),
    ("Mathis", "Beaurivage", ["Dos et cou"], ["fr"]),
    ("Inès", "Montclair", ["Réadaptation post-chirurgicale"], ["fr", "en", "ar"]),
    ("Olivier", "Duchesnay", ["Épaule et coude"], ["fr", "en"]),
    ("Sofia", "Delorimier", ["Genou et cheville"], ["fr", "es"]),
    ("Noah", "Valcourt", ["Posture et ergonomie"], ["fr", "en"]),
]

# Cents. L'évaluation initiale est exigée avant un premier suivi (RA-B-04).
SERVICES = [
    {
        "name_fr": "Évaluation initiale",
        "name_en": "Initial assessment",
        "description_fr": "Première rencontre : bilan, objectifs et plan de traitement.",
        "description_en": "First visit: assessment, goals and treatment plan.",
        "duration_min": 60,
        "price_cents": 11000,
        "deposit_cents": 3000,
        "is_initial_evaluation": True,
    },
    {
        "name_fr": "Suivi de 30 minutes",
        "name_en": "30-minute follow-up",
        "description_fr": "Traitement de suivi court.",
        "description_en": "Short follow-up treatment.",
        "duration_min": 30,
        "price_cents": 7500,
        "deposit_cents": 2000,
        "is_initial_evaluation": False,
    },
    {
        "name_fr": "Suivi de 45 minutes",
        "name_en": "45-minute follow-up",
        "description_fr": "Traitement de suivi complet.",
        "description_en": "Full follow-up treatment.",
        "duration_min": 45,
        "price_cents": 9500,
        "deposit_cents": 2500,
        "is_initial_evaluation": False,
    },
    {
        "name_fr": "Réadaptation sportive",
        "name_en": "Sports rehabilitation",
        "description_fr": "Retour progressif à l'activité sportive.",
        "description_en": "Gradual return to sport.",
        "duration_min": 45,
        "price_cents": 10500,
        "deposit_cents": 2500,
        "is_initial_evaluation": False,
    },
    {
        "name_fr": "Réadaptation post-chirurgicale",
        "name_en": "Post-surgical rehabilitation",
        "description_fr": "Récupération guidée après une opération.",
        "description_en": "Guided recovery after surgery.",
        "duration_min": 60,
        "price_cents": 11500,
        "deposit_cents": 3000,
        "is_initial_evaluation": False,
    },
]

ROOMS = ["Salle 1", "Salle 2", "Salle 3", "Salle 4"]

# Du lundi au vendredi, avec une pause le midi. Un thérapeute sur deux finit plus tard.
EARLY_HOURS = [(time(8), time(12)), (time(13), time(16))]
LATE_HOURS = [(time(10), time(13)), (time(14), time(19))]

FIRST_NAMES = ["Alice", "Béatrice", "Cédric", "Delphine", "Étienne"]
FIRST_NAMES += ["Fatou", "Gabriel", "Hélène", "Ismaël", "Jade"]
LAST_NAMES = ["Boisclair", "Champfleuri", "Grandpré", "Rivemont", "Valdoré"]

PATIENT_COUNT = len(FIRST_NAMES) * len(LAST_NAMES)
CONSENT_VERSION = "demo-1"
