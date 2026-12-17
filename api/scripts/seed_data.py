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

# Bibliothèque d'exercices (B-EXE-01). Textes de démonstration, pas un avis médical.
# (nom FR, nom EN, description FR, description EN, consignes FR, consignes EN, séries, répétitions)
EXERCISES = [
    (
        "Pont fessier",
        "Glute bridge",
        "Renforce les fessiers et le bas du dos.",
        "Strengthens the glutes and lower back.",
        "Couché sur le dos, genoux pliés. Soulevez le bassin jusqu'à aligner épaules, hanches "
        "et genoux. Tenez 3 secondes, puis redescendez lentement.",
        "Lie on your back, knees bent. Lift your hips until shoulders, hips and knees line up. "
        "Hold 3 seconds, then lower slowly.",
        3,
        10,
    ),
    (
        "Squat contre le mur",
        "Wall squat",
        "Renforce les cuisses en ménageant les genoux.",
        "Strengthens the thighs while sparing the knees.",
        "Dos au mur, pieds à 30 cm du mur. Glissez jusqu'à plier les genoux à 45 degrés, sans "
        "dépasser les orteils. Tenez 10 secondes.",
        "Back against a wall, feet 30 cm away. Slide down until your knees bend to 45 degrees, "
        "not past your toes. Hold 10 seconds.",
        3,
        8,
    ),
    (
        "Étirement des ischio-jambiers",
        "Hamstring stretch",
        "Assouplit l'arrière de la cuisse.",
        "Loosens the back of the thigh.",
        "Assis, une jambe tendue devant vous. Penchez-vous vers l'avant, dos droit, jusqu'à "
        "sentir un étirement doux. Tenez 30 secondes, sans rebondir.",
        "Sit with one leg straight in front of you. Lean forward with a straight back until you "
        "feel a gentle stretch. Hold 30 seconds without bouncing.",
        2,
        3,
    ),
    (
        "Rotation externe de l'épaule avec élastique",
        "Shoulder external rotation with band",
        "Renforce la coiffe des rotateurs.",
        "Strengthens the rotator cuff.",
        "Coude plié à 90 degrés contre le corps, élastique en main. Tournez l'avant-bras vers "
        "l'extérieur, puis revenez lentement.",
        "Elbow bent at 90 degrees against your side, band in hand. Rotate your forearm outward, "
        "then return slowly.",
        3,
        12,
    ),
    (
        "Bascule du bassin",
        "Pelvic tilt",
        "Mobilise le bas du dos et active les abdominaux profonds.",
        "Mobilizes the lower back and engages the deep abdominals.",
        "Couché sur le dos, genoux pliés. Aplatissez le bas du dos contre le sol en contractant "
        "le ventre. Tenez 5 secondes, puis relâchez.",
        "Lie on your back, knees bent. Flatten your lower back against the floor by tightening "
        "your stomach. Hold 5 seconds, then relax.",
        2,
        10,
    ),
    (
        "Chat-vache",
        "Cat-cow",
        "Assouplit toute la colonne vertébrale.",
        "Loosens the whole spine.",
        "À quatre pattes. Arrondissez le dos en rentrant le menton, puis creusez doucement le dos "
        "en levant la tête. Bougez lentement, avec la respiration.",
        "On hands and knees. Round your back while tucking your chin, then gently arch your back "
        "while lifting your head. Move slowly with your breath.",
        2,
        10,
    ),
    (
        "Équilibre sur une jambe",
        "Single-leg balance",
        "Améliore l'équilibre et la stabilité de la cheville.",
        "Improves balance and ankle stability.",
        "Debout près d'un appui, levez un pied. Tenez 30 secondes sans vous appuyer, puis "
        "changez de jambe.",
        "Stand near a support and lift one foot. Hold 30 seconds without leaning, then switch "
        "legs.",
        3,
        2,
    ),
    (
        "Élévation sur la pointe des pieds",
        "Calf raise",
        "Renforce les mollets et le tendon d'Achille.",
        "Strengthens the calves and the Achilles tendon.",
        "Debout, mains sur un appui. Montez sur la pointe des pieds, tenez 2 secondes, puis "
        "redescendez lentement.",
        "Stand with your hands on a support. Rise onto your toes, hold 2 seconds, then lower "
        "slowly.",
        3,
        15,
    ),
    (
        "Rentrée du menton",
        "Chin tuck",
        "Corrige la posture de la tête vers l'avant.",
        "Corrects forward head posture.",
        "Assis droit, regard à l'horizontale. Reculez le menton comme pour faire un double "
        "menton, sans pencher la tête. Tenez 5 secondes.",
        "Sit up straight, eyes level. Draw your chin back as if making a double chin, without "
        "tilting your head. Hold 5 seconds.",
        2,
        10,
    ),
    (
        "Pendule de l'épaule",
        "Shoulder pendulum",
        "Mobilise l'épaule en douceur après une blessure.",
        "Gently mobilizes the shoulder after an injury.",
        "Penché en avant, une main sur une table, laissez pendre l'autre bras. Faites de petits "
        "cercles avec le corps pour balancer le bras, sans forcer.",
        "Lean forward with one hand on a table and let the other arm hang. Make small circles "
        "with your body to swing the arm, without forcing.",
        2,
        10,
    ),
    (
        "Extension du genou assis",
        "Seated knee extension",
        "Renforce le quadriceps.",
        "Strengthens the quadriceps.",
        "Assis sur une chaise, tendez une jambe jusqu'à l'horizontale. Tenez 3 secondes, puis "
        "redescendez lentement.",
        "Sit on a chair and straighten one leg until it is level. Hold 3 seconds, then lower "
        "slowly.",
        3,
        12,
    ),
    (
        "Planche sur les avant-bras",
        "Forearm plank",
        "Renforce les muscles du tronc.",
        "Strengthens the core muscles.",
        "Appuyé sur les avant-bras et les orteils, corps aligné de la tête aux talons. Tenez "
        "20 secondes en respirant normalement ; sur les genoux pour commencer.",
        "Rest on your forearms and toes, body straight from head to heels. Hold 20 seconds while "
        "breathing normally; start on your knees if needed.",
        3,
        1,
    ),
]
