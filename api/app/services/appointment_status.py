"""Machine à états du rendez-vous (B-BKG-05).

held → pending_payment → confirmed → checked_in → completed, plus les annulations,
l'absence et l'expiration. Chaque changement passe par change_status. PostgreSQL
refuse aussi toute autre transition et écrit l'historique avec son auteur
(migration 0006).

Appelé par : appointments.py, booking.py, payments.py, patient_changes.py, desk.py et
clinical_notes.py. Ne jamais changer Appointment.status ailleurs.
"""

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, ForbiddenError
from app.models import Appointment

# Le système agit seul : expiration d'une retenue, paiement confirmé par Stripe.
SYSTEM = "system"
STAFF = ("receptionist", "admin")

# État de départ → qui peut créer un rendez-vous dans cet état.
INITIAL = {
    "held": {"patient"},
    # Réservation téléphonique, dépôt à payer à l'arrivée (RA-B-02).
    "confirmed": set(STAFF),
}
# (avant, après) → qui peut faire la transition.
TRANSITIONS: dict[tuple[str, str], set[str]] = {
    ("held", "pending_payment"): {"patient"},
    ("held", "expired"): {SYSTEM},
    ("held", "cancelled_by_patient"): {"patient"},
    ("pending_payment", "confirmed"): {SYSTEM},
    ("pending_payment", "expired"): {SYSTEM},
    ("pending_payment", "cancelled_by_patient"): {"patient"},
    ("pending_payment", "cancelled_by_clinic"): set(STAFF),
    ("confirmed", "checked_in"): {"receptionist"},
    # L'accueil annule aussi à la demande du patient, au téléphone.
    ("confirmed", "cancelled_by_patient"): {"patient", "receptionist"},
    ("confirmed", "cancelled_by_clinic"): set(STAFF),
    ("confirmed", "no_show"): {"receptionist"},
    ("checked_in", "completed"): {"therapist", "receptionist"},
}


class InvalidTransitionError(ConflictError):
    code = "invalid_transition"
    message = "Ce changement d'état n'est pas permis"


class TransitionNotAllowedError(ForbiddenError):
    code = "transition_not_allowed"
    message = "Votre rôle ne permet pas ce changement d'état"


def change_status(
    session: Session,
    appointment: Appointment,
    new_status: str,
    *,
    actor: uuid.UUID | None,
    role: str,
) -> None:
    """Change l'état après vérification. Charger le rendez-vous avec un verrou (FOR UPDATE)."""
    allowed = TRANSITIONS.get((appointment.status, new_status))
    if allowed is None:
        raise InvalidTransitionError
    if role not in allowed:
        raise TransitionNotAllowedError
    set_actor(session, actor)
    appointment.status = new_status
    session.flush()


def check_creation(status: str, role: str) -> None:
    """Vérifie qu'un rendez-vous peut naître dans cet état avec ce rôle : held pour le patient,
    confirmed pour le personnel (réservation au téléphone).
    """
    if status not in INITIAL:
        raise InvalidTransitionError
    if role not in INITIAL[status]:
        raise TransitionNotAllowedError


def set_actor(session: Session, actor: uuid.UUID | None) -> None:
    """Auteur des prochains changements d'état de la transaction, lu par le déclencheur."""
    session.execute(select(func.set_config("clinique.actor_id", str(actor or ""), True)))
