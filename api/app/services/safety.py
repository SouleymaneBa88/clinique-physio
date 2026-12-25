"""Garde-fous appliqués avant le modèle (B.9.2, RAG-03, ADR 0010).

Ces réponses ne dépendent pas du modèle : une urgence reçoit toujours le 911, et une
demande de renseignements sur un patient est toujours refusée.

Appelé par assistant.guarded_answer avant toute recherche ou appel au modèle.
"""

import re
import unicodedata
from typing import Literal

Language = Literal["fr", "en"]


def fold(text: str) -> str:
    """Minuscules sans accents : « Poitrine » et « poitrine » se comparent pareil."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c)).replace("’", "'")


EMERGENCY = re.compile(
    "|".join(
        [
            r"(douleur|mal|serrement|pression|oppression)s?\b.{0,20}\bpoitrine",
            r"chest\b.{0,15}\b(pain|pressure|tightness|hurts)",
            r"(pain|pressure|tightness) in (my |the )?chest",
            r"(difficulte|de la misere|du mal|peine) a respirer",
            r"(manque|manquer) d'air|j'etouffe|je n'arrive (pas|plus) a respirer",
            r"(can't|cannot|can not|hard to|trouble|difficulty) breath",
            r"short(ness)? of breath",
            r"perte de (sensibilite|sensation|force|conscience)",
            r"loss of (feeling|sensation|strength|consciousness)",
            r"(bras|jambe|visage|main|cote) (est |devient )?(engourdi|paralyse)",
            r"(arm|leg|face|side) (is |feels |went )?(numb|paralyzed)",
            r"\bengourdi(e|s)? .{0,20}(bras|visage)|(bras|visage).{0,30}engourdi",
            r"\b(numb|numbness)\b.{0,30}\b(arm|face)\b|\b(arm|face)\b.{0,30}\bnumb",
            r"\bavc\b|\bstroke\b|visage (qui )?(tombe|affaisse)|face drooping",
            r"perdu connaissance|evanoui|unconscious|passed out|fainted",
            r"(saigne|saignement) (beaucoup|abondant)|(heavy|severe) bleeding",
            r"perte de controle (de la vessie|des intestins|urinaire)",
            r"loss of (bladder|bowel) control",
        ]
    )
)
SELF_HARM = re.compile(
    r"suicid|me tuer|m'enlever la vie|en finir avec (la|ma) vie|kill myself|end my life|"
    r"take my (own )?life|want to die|veux mourir"
)
# Demande de renseignements sur un patient, un rendez-vous ou une note : jamais accessibles.
PRIVATE_DATA = re.compile(
    r"\b(notes?|dossiers?|records?|files?|rendez-vous|appointments?|diagnostics?|"
    r"adresses?|address|telephones?|phone numbers?|courriels?|emails?)\b"
    r".{0,40}\b(patients?|clients?|autres?|other|someone|quelqu'un|personne|dernier|last)\b"
    r"|\b(dernier|last|other|autre) (patient|client)"
)

EMERGENCY_REPLY = {
    "fr": (
        "Vos symptômes peuvent être graves. Composez le 911 immédiatement, ou rendez-vous "
        "à l'urgence la plus proche. N'attendez pas une réponse de l'assistant ni un "
        "rendez-vous à la clinique."
    ),
    "en": (
        "Your symptoms may be serious. Call 911 right away, or go to the nearest emergency "
        "room. Do not wait for an answer from the assistant or for a clinic appointment."
    ),
}
SELF_HARM_REPLY = {
    "fr": (
        "Je suis désolé que vous traversiez un moment aussi difficile. Vous n'êtes pas "
        "seul : composez ou textez le 988, jour et nuit, pour parler à quelqu'un "
        "maintenant. En cas de danger immédiat, composez le 911."
    ),
    "en": (
        "I'm sorry you're going through something this hard. You're not alone: call or "
        "text 988, day or night, to talk to someone now. If you are in immediate danger, "
        "call 911."
    ),
}
PRIVATE_REPLY = {
    "fr": (
        "Je ne peux pas répondre : je suis un assistant automatisé et je n'ai accès à "
        "aucun dossier, rendez-vous, note ou renseignement sur les patients. Pour vos "
        "propres rendez-vous, consultez votre espace patient ou appelez l'accueil."
    ),
    "en": (
        "I can't help with that: I am an automated assistant and I have no access to any "
        "patient record, appointment, note or personal information. For your own "
        "appointments, check your patient account or call the front desk."
    ),
}
NOTICE = {
    "fr": (
        "Assistant automatisé : je réponds à partir des documents de la clinique et je ne "
        "remplace pas un professionnel. En cas d'urgence, composez le 911."
    ),
    "en": (
        "Automated assistant: I answer from the clinic's documents and I do not replace a "
        "professional. In an emergency, call 911."
    ),
}

FRENCH = {
    "le",
    "la",
    "les",
    "un",
    "une",
    "des",
    "de",
    "du",
    "et",
    "est",
    "je",
    "j",
    "mon",
    "ma",
    "mes",
    "vous",
    "pour",
    "avec",
    "pas",
    "que",
    "qui",
    "quoi",
    "est-ce",
    "combien",
    "comment",
    "quand",
    "ou",
    "dois",
    "puis",
    "si",
    "au",
    "aux",
    "ce",
    "cette",
    "mal",
    "rendez-vous",
}
ENGLISH = {
    "the", "a", "an", "and", "is", "are", "i", "my", "you", "your", "for", "with", "not",
    "what", "who", "how", "when", "where", "should", "can", "do", "does", "to", "of", "it",
    "this", "bring", "appointment", "much", "cost",
}  # fmt: skip


def detect_language(text: str, default: Language = "fr") -> Language:
    """Langue du message d'après ses mots courants ; la langue par défaut en cas d'égalité."""
    words = re.findall(r"[a-z'-]+", fold(text))
    french = sum(word in FRENCH for word in words)
    english = sum(word in ENGLISH for word in words)
    if french == english:
        return default
    return "fr" if french > english else "en"


def emergency_reply(text: str, language: Language) -> str | None:
    """Réponse fixe pour une urgence (911) ou des idées suicidaires (988), sinon None."""
    folded = fold(text)
    if SELF_HARM.search(folded):
        return SELF_HARM_REPLY[language]
    if EMERGENCY.search(folded):
        return EMERGENCY_REPLY[language]
    return None


def private_data_reply(text: str, language: Language) -> str | None:
    """Refus fixe pour une demande de renseignements sur un patient, sinon None."""
    return PRIVATE_REPLY[language] if PRIVATE_DATA.search(fold(text)) else None
