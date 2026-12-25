"""Heure de la clinique (fuseau de Montréal) : dates et heures affichées aux patients."""

from datetime import date, datetime, time
from zoneinfo import ZoneInfo

CLINIC_TIMEZONE = ZoneInfo("America/Toronto")


def clinic_datetime(day: date, at: time) -> datetime:
    """Moment précis correspondant à une heure affichée à la clinique."""
    return datetime.combine(day, at, tzinfo=CLINIC_TIMEZONE)


def clinic_today() -> date:
    """Date du jour à Montréal, quel que soit le fuseau du serveur (Render est en UTC)."""
    return datetime.now(CLINIC_TIMEZONE).date()
