"""Masque les renseignements personnels d'un message (RAG-05, B.9.2).

Appliqué avant l'envoi au modèle et avant l'enregistrement : courriels, téléphones,
numéros d'assurance maladie, codes postaux et noms annoncés (« je m'appelle… »).

Appelé par assistant.py avant l'appel au modèle et avant l'enregistrement du message.
"""

import re

# Répétitions bornées : un texte piégé (« ++++… ») ne peut pas ralentir la recherche.
EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]{1,64}@[\w-]{1,63}(?:\.[\w-]{1,63}){1,8}")
# 514 555-0123, (514) 555 0123, +1 514.555.0123, 5145550123
PHONE = re.compile(r"(?<!\w)(?:\+?1[\s.-]?)?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}(?!\w)")
# Carte d'assurance maladie du Québec : 4 lettres et 8 chiffres.
HEALTH_CARD = re.compile(r"\b[A-Za-z]{4}[\s-]?\d{4}[\s-]?\d{4}\b")
POSTAL_CODE = re.compile(r"\b[A-Za-z]\d[A-Za-z][\s-]?\d[A-Za-z]\d\b")
NAME_WORD = r"[A-ZÀ-Ý][\w'’-]+"
NAME = re.compile(
    r"(?i:\b(je m['’]appelle|mon nom est|mon nom c['’]est|my name is|i am|i['’]m|"
    r"je suis|c['’]est|ici)\s+)"
    rf"({NAME_WORD}(?:\s+{NAME_WORD}){{0,2}})"
)
# Seulement après « je suis », « I am »… : des mots qui ne sont pas des noms.
NOT_NAMES = {
    "Je",
    "En",
    "Un",
    "Une",
    "Le",
    "La",
    "Les",
    "Pas",
    "Très",
    "A",
    "An",
    "The",
    "Not",
    "Very",
    "In",
    "Patient",
    "Patiente",
    "Nouveau",
    "Nouvelle",
    "New",
}


def redact(text: str) -> str:
    """Remplace courriel, numéro d'assurance maladie, téléphone, code postal et nom annoncé par
    une étiquette entre crochets.
    """
    text = EMAIL.sub("[courriel]", text)
    text = HEALTH_CARD.sub("[assurance maladie]", text)
    text = PHONE.sub("[téléphone]", text)
    text = POSTAL_CODE.sub("[code postal]", text)
    return NAME.sub(replace_name, text)


def replace_name(match: re.Match) -> str:
    """Masque le nom après « je m'appelle… », sauf si le mot qui suit n'est pas un nom (« je suis
    inquiet »).
    """
    words = match.group(2).split()
    if words[0] in NOT_NAMES:
        return match.group(0)
    return f"{match.group(1)} [nom]"
