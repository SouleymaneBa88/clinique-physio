"""Calcul des plages libres, sans accès à la base : facile à tester.

Plages = horaire du thérapeute - rendez-vous - absences (B-AVL-03). Les calculs se font
en temps universel ; seul l'horaire hebdomadaire est lu à l'heure de Montréal. Le jour
d'un changement d'heure, une période garde ainsi sa durée réelle.
"""

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import Protocol

from app.core.clinic_time import clinic_datetime

GRID = timedelta(minutes=15)
# Temps de préparation avant et après chaque rendez-vous.
MARGIN = timedelta(minutes=5)


@dataclass(frozen=True, order=True)
class Period:
    start: datetime
    end: datetime

    def overlaps(self, other: "Period") -> bool:
        return self.start < other.end and other.start < self.end


class Rule(Protocol):
    weekday: int
    start_time: time
    end_time: time


def free_slots(
    *,
    rules: Iterable[Rule],
    appointments: Iterable[Period],
    absences: Iterable[Period],
    duration: timedelta,
    first_day: date,
    last_day: date,
    now: datetime,
) -> list[Period]:
    busy = [Period(a.start - MARGIN, a.end + MARGIN) for a in appointments]
    busy.extend(absences)
    return [
        slot
        for period in working_periods(list(rules), first_day, last_day)
        for slot in grid(period, duration)
        if slot.start > now and not any(slot.overlaps(b) for b in busy)
    ]


def working_periods(rules: list[Rule], first_day: date, last_day: date) -> list[Period]:
    """Périodes de travail en temps universel. Deux périodes qui se touchent sont réunies."""
    periods = sorted(
        Period(
            clinic_datetime(day, rule.start_time).astimezone(UTC),
            clinic_datetime(day, rule.end_time).astimezone(UTC),
        )
        for day in each_day(first_day, last_day)
        for rule in rules
        if rule.weekday == day.isoweekday()
    )
    merged: list[Period] = []
    for period in periods:
        if merged and period.start <= merged[-1].end:
            merged[-1] = Period(merged[-1].start, max(merged[-1].end, period.end))
        else:
            merged.append(period)
    return merged


def grid(period: Period, duration: timedelta) -> Iterator[Period]:
    """Plages commençant à :00, :15, :30 ou :45 et tenant en entier dans la période."""
    late = (period.start - datetime.min.replace(tzinfo=UTC)) % GRID
    start = period.start + (GRID - late if late else timedelta())
    while start + duration <= period.end:
        yield Period(start, start + duration)
        start += GRID


def each_day(first: date, last: date) -> Iterator[date]:
    for offset in range((last - first).days + 1):
        yield first + timedelta(days=offset)
