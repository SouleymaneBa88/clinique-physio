"""Cas limites du calcul des plages (critère de B-AVL-03), sans base de données."""

from datetime import UTC, date, datetime, time, timedelta
from types import SimpleNamespace

from app.core.clinic_time import CLINIC_TIMEZONE
from app.services.slots import Period, free_slots

MONDAY = date(2027, 3, 1)
LONG_AGO = datetime(2020, 1, 1, tzinfo=UTC)


def rule(start, end, weekday=1):
    return SimpleNamespace(
        weekday=weekday, start_time=time.fromisoformat(start), end_time=time.fromisoformat(end)
    )


def at(hour, day=MONDAY):
    return datetime.combine(day, time.fromisoformat(hour), tzinfo=CLINIC_TIMEZONE)


def starts(rules, minutes=30, first=MONDAY, last=None, now=LONG_AGO, **busy):
    """Heures de début affichées à Montréal."""
    periods = {
        name: [Period(at(start), at(end)) for start, end in busy.get(name, [])]
        for name in ("appointments", "absences")
    }
    slots = free_slots(
        rules=rules,
        duration=timedelta(minutes=minutes),
        first_day=first,
        last_day=last or first,
        now=now,
        **periods,
    )
    assert all(slot.end - slot.start == timedelta(minutes=minutes) for slot in slots)
    return [slot.start.astimezone(CLINIC_TIMEZONE).strftime("%H:%M") for slot in slots]


def test_slots_follow_a_15_minute_grid():
    assert starts([rule("08:00", "09:00")]) == ["08:00", "08:15", "08:30"]


def test_last_slot_ends_with_the_day():
    assert starts([rule("15:00", "16:00")], minutes=45) == ["15:00", "15:15"]
    assert starts([rule("15:00", "16:00")], minutes=60) == ["15:00"]
    assert starts([rule("15:15", "16:00")], minutes=60) == []


def test_grid_is_kept_when_the_day_starts_off_grid():
    assert starts([rule("08:10", "09:00")]) == ["08:15", "08:30"]


def test_five_minutes_separate_appointments():
    busy = [("09:00", "09:30")]
    assert starts([rule("08:00", "10:30")], appointments=busy) == [
        "08:00",
        "08:15",
        "09:45",
        "10:00",
    ]


def test_five_minutes_fit_exactly_after_an_appointment():
    assert starts([rule("09:00", "10:00")], appointments=[("09:00", "09:25")]) == ["09:30"]


def test_overlapping_absences_are_removed_once():
    absences = [("09:00", "11:00"), ("10:00", "12:00"), ("10:15", "10:30")]
    assert starts([rule("08:00", "13:00")], minutes=60, absences=absences) == ["08:00", "12:00"]


def test_absence_needs_no_margin():
    assert starts([rule("08:00", "10:00")], minutes=60, absences=[("09:00", "10:00")]) == ["08:00"]


def test_absence_of_several_days_removes_them():
    absence = [Period(at("00:00"), at("00:00", MONDAY + timedelta(days=7)))]
    slots = free_slots(
        rules=[rule("08:00", "16:00", weekday) for weekday in range(1, 8)],
        appointments=[],
        absences=absence,
        duration=timedelta(minutes=60),
        first_day=MONDAY,
        last_day=MONDAY + timedelta(days=7),
        now=LONG_AGO,
    )
    assert {slot.start.date() for slot in slots} == {MONDAY + timedelta(days=7)}


def test_touching_periods_form_one():
    rules = [rule("08:00", "12:00"), rule("12:00", "16:00")]
    assert "11:45" in starts(rules, minutes=60)


def test_lunch_break_is_respected():
    assert starts([rule("08:00", "09:00"), rule("10:00", "11:00")], minutes=60) == [
        "08:00",
        "10:00",
    ]


def test_other_days_are_empty():
    assert starts([rule("08:00", "16:00")], first=MONDAY + timedelta(days=1)) == []


def test_past_hours_are_not_offered():
    assert starts([rule("08:00", "09:30")], now=at("08:15")) == ["08:30", "08:45", "09:00"]


def test_spring_day_keeps_the_displayed_hours():
    """Le 14 mars 2027, l'heure passe de 2 h à 3 h : la clinique ouvre toujours à 8 h."""
    for day, offset in ((date(2027, 3, 13), 5), (date(2027, 3, 14), 4)):
        [slot] = free_slots(
            rules=[rule("08:00", "09:00", day.isoweekday())],
            appointments=[],
            absences=[],
            duration=timedelta(minutes=60),
            first_day=day,
            last_day=day,
            now=LONG_AGO,
        )
        assert slot.start == datetime(2027, 3, day.day, 8 + offset, tzinfo=UTC)


def test_missing_spring_hour_is_never_offered():
    day = date(2027, 3, 14)
    assert starts([rule("01:00", "04:00", 7)], minutes=60, first=day) == [
        "01:00",
        "01:15",
        "01:30",
        "01:45",
        "03:00",
    ]


def test_repeated_autumn_hour_is_offered_twice():
    """Le 7 novembre 2027, 1 h existe deux fois : ce sont deux moments différents."""
    day = date(2027, 11, 7)
    slots = free_slots(
        rules=[rule("00:00", "03:00", 7)],
        appointments=[],
        absences=[],
        duration=timedelta(minutes=60),
        first_day=day,
        last_day=day,
        now=LONG_AGO,
    )
    displayed = [s.start.astimezone(CLINIC_TIMEZONE).strftime("%H:%M") for s in slots]
    assert displayed.count("01:00") == 2
    assert len({slot.start for slot in slots}) == len(slots)
    # La période dure réellement 4 heures ce jour-là.
    assert slots[-1].end - slots[0].start == timedelta(hours=4)
