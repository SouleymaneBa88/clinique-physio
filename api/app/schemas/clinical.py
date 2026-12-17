from typing import Annotated

from pydantic import StringConstraints

from app.schemas.fields import StrictModel

# Assez pour une séance détaillée, sans laisser grossir la base sans limite.
SoapPart = Annotated[str, StringConstraints(strip_whitespace=True, max_length=10_000)]


class SoapContent(StrictModel):
    """Note de séance : Subjectif, Objectif, Analyse, Plan."""

    subjective: SoapPart
    objective: SoapPart
    assessment: SoapPart
    plan: SoapPart
