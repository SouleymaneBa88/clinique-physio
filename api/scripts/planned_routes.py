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
    ("post", "/appointments/hold", "Retenir une plage pendant 10 minutes", "Patient", "L2"),
    ("post", "/appointments/{id}/pay", "Payer le dépôt", PATIENT, "L2"),
    ("post", "/appointments/{id}/reschedule", "Reporter un rendez-vous", PATIENT, "L2"),
    ("post", "/appointments/{id}/cancel", "Annuler un rendez-vous", PATIENT, "L2"),
    ("post", "/webhooks/stripe", "Recevoir un événement de paiement", "Stripe (signature)", "L2"),
    ("get", "/me/program", "Lire son programme d'exercices", PATIENT, "L2"),
    ("post", "/me/program/logs", "Noter une séance d'exercices", PATIENT, "L2"),
    ("get", "/me/receipts/{id}.pdf", "Télécharger un reçu", PATIENT, "L3"),
    ("get", "/therapist/schedule", "Lire son horaire", "Thérapeute", "L2"),
    ("get", "/therapist/patients", "Lister ses patients", THERAPIST, "L2"),
    ("post", "/therapist/appointments/{id}/notes", "Rédiger une note", THERAPIST, "L2"),
    ("get", "/therapist/notes/{id}", "Lire une note", THERAPIST, "L2"),
    ("post", "/therapist/patients/{id}/programs", "Attribuer un programme", THERAPIST, "L2"),
    ("post", "/desk/appointments", "Réserver pour un patient au téléphone", DESK, "L2"),
    ("post", "/desk/appointments/{id}/check-in", "Enregistrer une arrivée", DESK, "L2"),
    ("post", "/desk/sync", "Envoyer les actions faites hors ligne", DESK, "L3"),
    ("get", "/admin/audit", "Consulter le journal d'audit", ADMIN, "L3"),
    ("get", "/admin/privacy-requests", "Traiter les demandes de vie privée", ADMIN, "L3"),
    ("get", "/admin/incidents", "Tenir le registre des incidents", ADMIN, "L3"),
    ("get", "/admin/reports/{report}", "Lire un rapport", ADMIN, "L3"),
    ("post", "/chat/messages", "Poser une question à l'assistant", PUBLIC, "L2"),
    ("post", "/chat/feedback", "Noter une réponse de l'assistant", PUBLIC, "L2"),
]
