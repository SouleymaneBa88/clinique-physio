"""Routes prévues pour les livrables suivants, d'après la section B.7 du cahier des charges.

Retirer une ligne quand la route est écrite : un test le rappelle.
"""

PATIENT = "Patient (propriétaire)"
THERAPIST = "Thérapeute (relation de soins)"
DESK = "Accueil"
ADMIN = "Administrateur"
PUBLIC = "Public (débit limité)"

# (méthode, chemin, objet, accès, livrable)
PLANNED_ROUTES = [
    ("post", "/webhooks/stripe", "Recevoir un événement de paiement", "Stripe (signature)", "L2"),
    ("get", "/me/receipts/{id}.pdf", "Télécharger un reçu", PATIENT, "L3"),
    ("post", "/desk/sync", "Envoyer les actions faites hors ligne", DESK, "L3"),
]
