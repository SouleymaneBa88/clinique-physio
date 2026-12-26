"""Textes des courriels. Aucun ne contient d'information clinique (RA-B-08)."""

from app.core.config import get_settings
from app.services.email import Email

SIGNATURE = "Clinique Physio Mont-Royal"

VERIFY = {
    "fr": (
        "Confirmez votre adresse courriel",
        "Bonjour,\n\nPour activer votre compte, ouvrez ce lien dans les 24 heures :\n{link}\n\n"
        "Si vous n'avez pas créé de compte, ignorez ce message.\n\n",
    ),
    "en": (
        "Confirm your email address",
        "Hello,\n\nTo activate your account, open this link within 24 hours:\n{link}\n\n"
        "If you did not create an account, ignore this message.\n\n",
    ),
}
ALREADY_REGISTERED = {
    "fr": (
        "Vous avez déjà un compte",
        "Bonjour,\n\nUne inscription a été demandée avec votre adresse, mais vous avez déjà un "
        "compte.\nPour vous connecter : {link}\n\n"
        "Si cette demande ne vient pas de vous, aucune action n'est nécessaire.\n\n",
    ),
    "en": (
        "You already have an account",
        "Hello,\n\nSomeone tried to sign up with your address, but you already have an account.\n"
        "To sign in: {link}\n\nIf this was not you, no action is needed.\n\n",
    ),
}

ACCOUNT_LOCKED = {
    "fr": (
        "Connexions bloquées pour quelques minutes",
        "Bonjour,\n\nPlusieurs mots de passe incorrects ont été essayés sur votre compte. Par "
        "sécurité, la connexion est bloquée pour quelques minutes, puis redevient possible "
        "toute seule : {link}\n\nVotre mot de passe n'a pas été modifié.\n\n",
    ),
    "en": (
        "Sign-in blocked for a few minutes",
        "Hello,\n\nSeveral incorrect passwords were tried on your account. For your security, "
        "sign-in is blocked for a few minutes, then becomes available again on its own: {link}"
        "\n\nYour password has not been changed.\n\n",
    ),
}

RESET_PASSWORD = {
    "fr": (
        "Choisissez un nouveau mot de passe",
        "Bonjour,\n\nPour choisir un nouveau mot de passe, ouvrez ce lien dans les 30 minutes :\n"
        "{link}\n\nSi vous n'avez rien demandé, ignorez ce message : votre mot de passe reste le "
        "même.\n\n",
    ),
    "en": (
        "Choose a new password",
        "Hello,\n\nTo choose a new password, open this link within 30 minutes:\n{link}\n\n"
        "If you did not request this, ignore this message: your password stays the same.\n\n",
    ),
}
PASSWORD_CHANGED = {
    "fr": (
        "Votre mot de passe a été modifié",
        "Bonjour,\n\nLe mot de passe de votre compte vient d'être modifié, et tous vos appareils "
        "ont été déconnectés.\n\nSi ce n'est pas vous, choisissez tout de suite un nouveau mot de "
        "passe : {link}\n\n",
    ),
    "en": (
        "Your password was changed",
        "Hello,\n\nThe password of your account was just changed, and all your devices were signed "
        "out.\n\nIf this was not you, choose a new password right away: {link}\n\n",
    ),
}

MFA_ENABLED = {
    "fr": (
        "Vérification en deux étapes activée",
        "Bonjour,\n\nLa vérification en deux étapes vient d'être activée sur votre compte : un "
        "code sera demandé à chaque connexion.\n\nSi ce n'est pas vous, changez votre mot de passe "
        "et avertissez la clinique : {link}\n\n",
    ),
    "en": (
        "Two-step verification turned on",
        "Hello,\n\nTwo-step verification was just turned on for your account: a code will be "
        "required at each sign-in.\n\nIf this was not you, change your password and tell the "
        "clinic: {link}\n\n",
    ),
}
MFA_DISABLED = {
    "fr": (
        "Vérification en deux étapes désactivée",
        "Bonjour,\n\nLa vérification en deux étapes vient d'être désactivée sur votre "
        "compte.\n\n"
        "Si ce n'est pas vous, changez votre mot de passe : {link}\n\n",
    ),
    "en": (
        "Two-step verification turned off",
        "Hello,\n\nTwo-step verification was just turned off for your account.\n\n"
        "If this was not you, change your password: {link}\n\n",
    ),
}

STAFF_INVITATION = {
    "fr": (
        "Votre compte à la Clinique Physio Mont-Royal",
        "Bonjour,\n\nUn compte du personnel vient d'être créé pour vous. Pour choisir votre mot "
        "de passe, ouvrez ce lien dans les 72 heures :\n{link}\n\nÀ votre première connexion, "
        "vous configurerez aussi la vérification en deux étapes.\n\n"
        "Si vous ne vous attendiez pas à ce message, ignorez-le.\n\n",
    ),
    "en": (
        "Your account at Clinique Physio Mont-Royal",
        "Hello,\n\nA staff account has just been created for you. To choose your password, "
        "open this link within 72 hours:\n{link}\n\nWhen you first sign in, you will also set "
        "up two-step verification.\n\nIf you were not expecting this message, ignore it.\n\n",
    ),
}

# Demandes liées à la vie privée (B-ADM-04) : la réponse détaillée est dans le portail.
PRIVACY_COMPLETED = {
    "fr": (
        "Votre demande sur vos renseignements est traitée",
        "Bonjour,\n\nLa clinique a traité votre demande concernant vos renseignements "
        "personnels. Vous trouverez la réponse, et l'export de vos données s'il y a lieu, dans "
        "votre espace :\n{link}\n\n",
    ),
    "en": (
        "Your request about your information has been handled",
        "Hello,\n\nThe clinic has handled your request about your personal information. "
        "You will find the answer, and your data export if applicable, in your account:\n"
        "{link}\n\n",
    ),
}
PRIVACY_REFUSED = {
    "fr": (
        "Réponse à votre demande sur vos renseignements",
        "Bonjour,\n\nLa clinique ne peut pas donner suite à votre demande concernant vos "
        "renseignements personnels. La raison est indiquée dans votre espace :\n{link}\n\n"
        "Vous pouvez soumettre une demande de révision à la Commission d'accès à "
        "l'information du Québec.\n\n",
    ),
    "en": (
        "Answer to your request about your information",
        "Hello,\n\nThe clinic cannot act on your request about your personal information. "
        "The reason is given in your account:\n{link}\n\nYou may ask the Commission "
        "d'accès à l'information du Québec to review this decision.\n\n",
    ),
}
PRIVACY_DELETED = {
    "fr": (
        "Votre compte est fermé",
        "Bonjour,\n\nComme vous l'avez demandé, votre compte est fermé et vos coordonnées sont "
        "effacées. Ce que la loi oblige la clinique à conserver :\n\n{link}\n\n"
        "Ce message est le dernier que vous recevrez de notre part.\n\n",
    ),
    "en": (
        "Your account is closed",
        "Hello,\n\nAs you asked, your account is closed and your contact details are erased. "
        "What the law requires the clinic to keep:\n\n{link}\n\n"
        "This is the last message you will receive from us.\n\n",
    ),
}


def build(texts: dict[str, tuple[str, str]], to: str, language: str, path: str) -> Email:
    """Courriel dans la langue du compte, avec le lien vers la page du site et la signature."""
    subject, body = texts[language]
    link = f"{get_settings().public_web_url.rstrip('/')}{path}"
    return Email(to=to, subject=subject, body=body.format(link=link) + SIGNATURE)


def verification_email(to: str, language: str, token: str) -> Email:
    """Lien de vérification du courriel après l'inscription."""
    # Après « # », le jeton n'est envoyé à aucun serveur et n'apparaît dans aucun journal.
    return build(VERIFY, to, language, f"/verifier-courriel#jeton={token}")


def already_registered_email(to: str, language: str) -> Email:
    """Envoyé à la place d'une inscription en double : la page d'inscription ne révèle pas qu'un
    compte existe.
    """
    return build(ALREADY_REGISTERED, to, language, "/connexion")


def account_locked_email(to: str, language: str) -> Email:
    """Avise le titulaire que son compte vient d'être bloqué après des échecs répétés."""
    return build(ACCOUNT_LOCKED, to, language, "/connexion")


def reset_password_email(to: str, language: str, token: str) -> Email:
    """Lien pour choisir un nouveau mot de passe."""
    return build(RESET_PASSWORD, to, language, f"/nouveau-mot-de-passe#jeton={token}")


def staff_invitation_email(to: str, language: str, token: str) -> Email:
    """Invitation d'un membre du personnel : même page que le nouveau mot de passe."""
    return build(STAFF_INVITATION, to, language, f"/nouveau-mot-de-passe#jeton={token}")


def password_changed_email(to: str, language: str) -> Email:
    """Avise que le mot de passe a changé, avec un lien si ce n'était pas le titulaire."""
    return build(PASSWORD_CHANGED, to, language, "/mot-de-passe-oublie")


def mfa_email(to: str, language: str, enabled: bool) -> Email:
    """Avise que la vérification en deux étapes a été activée ou retirée."""
    return build(MFA_ENABLED if enabled else MFA_DISABLED, to, language, "/mot-de-passe-oublie")


def privacy_answer_email(to: str, language: str, refused: bool) -> Email:
    """Avise le patient que sa demande liée à la vie privée a reçu une réponse."""
    return build(
        PRIVACY_REFUSED if refused else PRIVACY_COMPLETED, to, language, "/compte/parametres"
    )


def privacy_deleted_email(to: str, language: str, kept: str) -> Email:
    """Dernier courriel après une suppression : ce qui a été effacé et ce que la loi oblige à
    garder.
    """
    subject, body = PRIVACY_DELETED[language]
    return Email(to=to, subject=subject, body=body.format(link=kept) + SIGNATURE)
