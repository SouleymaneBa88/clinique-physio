from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.passwords import hash_password
from app.core.tokens import hash_token, new_token
from app.models import AuditLog, Consent, EmailToken, Patient, User
from app.schemas.auth import RegisterRequest
from app.services.email import Email
from app.services.email_texts import already_registered_email, verification_email

PRIVACY_POLICY_VERSION = "2026-12"
VERIFICATION_LIFETIME = timedelta(hours=24)


class InvalidLinkError(AppError):
    code = "invalid_link"
    message = "Lien invalide ou expiré"


def register_patient(session: Session, data: RegisterRequest) -> Email:
    """Crée le compte et renvoie le courriel à envoyer.

    L'appelant répond toujours la même chose : seul le titulaire de l'adresse
    apprend, par courriel, si un compte existait déjà.
    """
    # Calculé dans tous les cas, pour que la durée ne révèle pas un compte existant.
    password_hash = hash_password(data.password.get_secret_value())
    user = find_user(session, data.email)
    if user is None:
        try:
            return create_patient(session, data, password_hash)
        except IntegrityError as error:
            session.rollback()
            if error.orig.diag.constraint_name != "uq_users_email_lower":
                raise
        # Deux inscriptions simultanées avec la même adresse : l'autre l'a emporté.
        user = find_user(session, data.email)
    if user.email_verified_at or not user.is_active:
        session.rollback()
        return already_registered_email(data.email, data.language)
    return restart_registration(session, user, data, password_hash)


def create_patient(session: Session, data: RegisterRequest, password_hash: str) -> Email:
    user = User(
        email=data.email, password_hash=password_hash, role="patient", language=data.language
    )
    session.add(user)
    session.flush()
    patient = Patient(
        user_id=user.id,
        first_name=data.first_name,
        last_name=data.last_name,
        date_of_birth=data.date_of_birth,
        phone=data.phone,
    )
    session.add(patient)
    session.flush()
    add_consents(session, user, data)
    session.add(AuditLog(actor_id=user.id, patient_id=patient.id, action="account.create"))
    email = new_verification(session, user)
    session.commit()
    return email


def restart_registration(
    session: Session, user: User, data: RegisterRequest, password_hash: str
) -> Email:
    """Remplace une inscription jamais confirmée.

    Sinon, quelqu'un pourrait inscrire l'adresse d'un autre avec son propre mot de
    passe, puis attendre que le titulaire confirme ce compte.
    """
    patient = session.scalar(select(Patient).where(Patient.user_id == user.id))
    if patient:
        user.password_hash = password_hash
        user.language = data.language
        patient.first_name = data.first_name
        patient.last_name = data.last_name
        patient.date_of_birth = data.date_of_birth
        patient.phone = data.phone
        session.execute(
            update(Consent)
            .where(Consent.user_id == user.id, Consent.revoked_at.is_(None))
            .values(revoked_at=datetime.now(UTC))
        )
        add_consents(session, user, data)
        session.add(
            AuditLog(actor_id=user.id, patient_id=patient.id, action="account.restart_registration")
        )
    email = new_verification(session, user)
    session.commit()
    return email


def add_consents(session: Session, user: User, data: RegisterRequest) -> None:
    kinds = ["privacy_policy"]
    if data.accept_electronic_communications:
        kinds.append("electronic_communications")
    session.add_all(
        Consent(user_id=user.id, type=kind, version=PRIVACY_POLICY_VERSION) for kind in kinds
    )


def find_user(session: Session, email: str) -> User | None:
    """Trouve le compte et le verrouille : sa confirmation ne peut pas se croiser."""
    return session.scalar(
        select(User).where(func.lower(User.email) == email.lower()).with_for_update()
    )


def resend_verification(session: Session, email: str) -> Email | None:
    user = find_user(session, email)
    if user is None or user.email_verified_at or not user.is_active:
        session.rollback()
        return None
    message = new_verification(session, user)
    session.commit()
    return message


def new_verification(session: Session, user: User) -> Email:
    """Prépare un nouveau lien et annule les précédents."""
    now = datetime.now(UTC)
    session.execute(
        update(EmailToken)
        .where(
            EmailToken.user_id == user.id,
            EmailToken.purpose == "verify_email",
            EmailToken.used_at.is_(None),
        )
        .values(used_at=now)
    )
    token = new_token()
    session.add(
        EmailToken(
            user_id=user.id,
            purpose="verify_email",
            token_hash=hash_token(token),
            expires_at=now + VERIFICATION_LIFETIME,
        )
    )
    return verification_email(user.email, user.language, token)


def verify_email(session: Session, token: str) -> None:
    now = datetime.now(UTC)
    # Même ordre de verrouillage que l'inscription : le compte, puis ses liens.
    owner = select(EmailToken.user_id).where(EmailToken.token_hash == hash_token(token))
    session.execute(select(User.id).where(User.id == owner.scalar_subquery()).with_for_update())
    # Une seule requête marque le lien comme utilisé : il ne peut pas servir deux fois.
    user_id = session.scalar(
        update(EmailToken)
        .where(
            EmailToken.token_hash == hash_token(token),
            EmailToken.purpose == "verify_email",
            EmailToken.used_at.is_(None),
            EmailToken.expires_at > now,
        )
        .values(used_at=now)
        .returning(EmailToken.user_id)
    )
    if user_id is None:
        session.rollback()
        raise InvalidLinkError
    session.execute(update(User).where(User.id == user_id).values(email_verified_at=now))
    session.add(AuditLog(actor_id=user_id, action="account.verify_email"))
    session.commit()
