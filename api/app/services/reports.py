"""Rapports agrégés (B-ADM-02) et examen du journal d'audit (B-ADM-03).

Les rapports ne contiennent aucun nom ni identifiant de patient. Le journal est en lecture
seule et sans contenu clinique : il dit qui a fait quoi, sur quel dossier, et quand.

Appelé par : /admin/reports/{report}, /admin/audit, /admin/audit/alerts et /admin/audit/actions.
Côté web : web/src/pages/admin/DashboardPage.jsx, ReportsPage.jsx et AuditPage.jsx, par
web/src/api/reports.js.
"""

import uuid
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from sqlalchemy import Select, func, select
from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.orm import Session

from app.core.clinic_time import CLINIC_TIMEZONE, clinic_datetime
from app.core.errors import AppError
from app.models import (
    Appointment,
    AppointmentStatusHistory,
    AuditLog,
    AvailabilityException,
    AvailabilityRule,
    Payment,
    Therapist,
    User,
)
from app.schemas.reports import (
    ActivityReport,
    AuditEntry,
    Revenue,
    TherapistOccupation,
    UnusualAccess,
    WeekCount,
)
from app.services.audit import Actor, record_access

# Rendez-vous réellement pris : ni retenue, ni plage expirée, ni annulation.
BOOKED = ("confirmed", "checked_in", "completed", "no_show")
# Rendez-vous dont l'heure est passée et dont on sait s'il a eu lieu.
SETTLED = ("checked_in", "completed", "no_show")
CANCELLED = ("cancelled_by_patient", "cancelled_by_clinic")
LATE = timedelta(hours=24)
MAX_DAYS = 366

# Accès inhabituel : au moins 20 dossiers différents ouverts en 15 minutes par une même personne.
UNUSUAL_RECORDS = 20
UNUSUAL_WINDOW = timedelta(minutes=15)
DEFAULT_AUDIT_DAYS = 7


class InvalidPeriodError(AppError):
    status_code = 422
    code = "invalid_period"
    message = "Choisissez une période d'au plus un an, dont le début précède la fin"


def check_period(start: date, end: date) -> None:
    """Refuse une période inversée ou plus longue qu'un an (422)."""
    if end < start or (end - start).days >= MAX_DAYS:
        raise InvalidPeriodError


def instants(start: date, end: date) -> tuple[datetime, datetime]:
    """Du début du premier jour au début du lendemain du dernier, heure de Montréal."""
    return clinic_datetime(start, time(0)), clinic_datetime(end + timedelta(days=1), time(0))


def ratio(part: int, whole: int) -> float | None:
    """Rapport arrondi à 4 décimales, ou None si le total est nul."""
    return round(part / whole, 4) if whole else None


def monday(day: date) -> date:
    """Le lundi de la semaine de `day`."""
    return day - timedelta(days=day.weekday())


# Rapports


def activity_report(session: Session, actor: Actor, start: date, end: date) -> ActivityReport:
    """Rendez-vous, annulations, absences, occupation et revenus de la période,
    avec la période précédente de même durée pour comparer."""
    check_period(start, end)
    since, until = instants(start, end)
    begins = func.lower(Appointment.during)

    def count(*conditions) -> int:
        """Rendez-vous de la période qui remplissent ces conditions."""
        return session.scalar(
            select(func.count()).where(begins >= since, begins < until, *conditions)
        )

    booked = count(Appointment.status.in_(BOOKED))
    cancelled = count(Appointment.status.in_(CANCELLED))
    no_shows = count(Appointment.status == "no_show")
    settled = count(Appointment.status.in_(SETTLED))
    length = until - since
    previous = session.scalar(
        select(func.count()).where(
            begins >= since - length, begins < since, Appointment.status.in_(BOOKED)
        )
    )
    therapists = occupation(session, since, until)
    offered = sum(t.offered_minutes for t in therapists)
    report = ActivityReport(
        start=start,
        end=end,
        appointments=booked,
        previous_appointments=previous,
        cancellations=cancelled,
        late_cancellations=late_cancellations(session, since, until),
        no_shows=no_shows,
        cancellation_rate=ratio(cancelled, booked + cancelled),
        no_show_rate=ratio(no_shows, settled),
        occupation_rate=ratio(sum(t.booked_minutes for t in therapists), offered),
        weeks=weekly(session, start, end, since, until),
        therapists=therapists,
        revenue=revenue(session, since, until),
    )
    record_access(session, actor, "admin.report_read", None, "report", start)
    session.commit()
    return report


def weekly(
    session: Session, start: date, end: date, since: datetime, until: datetime
) -> list[WeekCount]:
    """Rendez-vous réservés par semaine (du lundi), de start à end, semaines vides comprises."""
    starts = session.scalars(
        select(func.lower(Appointment.during)).where(
            func.lower(Appointment.during) >= since,
            func.lower(Appointment.during) < until,
            Appointment.status.in_(BOOKED),
        )
    )
    counts = Counter(monday(instant.astimezone(CLINIC_TIMEZONE).date()) for instant in starts)
    weeks, week = [], monday(start)
    while week <= end:
        weeks.append(WeekCount(week_start=week, appointments=counts[week]))
        week += timedelta(weeks=1)
    return weeks


def late_cancellations(session: Session, since: datetime, until: datetime) -> int:
    """Annulations du patient faites à moins de 24 h du début : le dépôt est conservé."""
    begins = func.lower(Appointment.during)
    return session.scalar(
        select(func.count())
        .select_from(Appointment)
        .join(AppointmentStatusHistory, AppointmentStatusHistory.appointment_id == Appointment.id)
        .where(
            begins >= since,
            begins < until,
            Appointment.status == "cancelled_by_patient",
            AppointmentStatusHistory.to_status == "cancelled_by_patient",
            begins - AppointmentStatusHistory.created_at < LATE,
        )
    )


def occupation(session: Session, since: datetime, until: datetime) -> list[TherapistOccupation]:
    """Minutes réservées sur minutes offertes, par thérapeute actif."""
    therapists = session.scalars(
        select(Therapist)
        .join(User, User.id == Therapist.user_id)
        .where(User.is_active)
        .order_by(Therapist.last_name, Therapist.first_name)
    ).all()
    ids = [t.id for t in therapists]
    rules = defaultdict(list)
    for rule in session.scalars(
        select(AvailabilityRule).where(AvailabilityRule.therapist_id.in_(ids))
    ):
        rules[rule.therapist_id].append(rule)
    period = Range(since, until, bounds="[)")
    absences = defaultdict(list)
    for absence in session.scalars(
        select(AvailabilityException).where(
            AvailabilityException.therapist_id.in_(ids),
            AvailabilityException.during.overlaps(period),
        )
    ):
        absences[absence.therapist_id].append((absence.during.lower, absence.during.upper))
    booked = dict(
        session.execute(
            select(
                Appointment.therapist_id,
                func.sum(
                    func.extract(
                        "epoch", func.upper(Appointment.during) - func.lower(Appointment.during)
                    )
                ),
            )
            .where(
                Appointment.therapist_id.in_(ids),
                func.lower(Appointment.during) >= since,
                func.lower(Appointment.during) < until,
                Appointment.status.in_(BOOKED),
            )
            .group_by(Appointment.therapist_id)
        ).all()
    )
    result = []
    for therapist in therapists:
        offered = offered_minutes(rules[therapist.id], absences[therapist.id], since, until)
        minutes = int((booked.get(therapist.id) or 0) // 60)
        result.append(
            TherapistOccupation(
                therapist_id=therapist.id,
                first_name=therapist.first_name,
                last_name=therapist.last_name,
                booked_minutes=minutes,
                offered_minutes=offered,
                rate=min(1.0, round(minutes / offered, 4)) if offered else None,
            )
        )
    return result


def offered_minutes(
    rules: list[AvailabilityRule],
    absences: list[tuple[datetime, datetime]],
    since: datetime,
    until: datetime,
) -> int:
    """Horaire hebdomadaire jour par jour, en heure locale, moins les absences."""
    total = timedelta()
    day = since.astimezone(CLINIC_TIMEZONE).date()
    last = (until - timedelta(seconds=1)).astimezone(CLINIC_TIMEZONE).date()
    while day <= last:
        for rule in rules:
            if rule.weekday != day.isoweekday():
                continue
            begin = clinic_datetime(day, rule.start_time)
            finish = clinic_datetime(day, rule.end_time)
            total += (finish - begin) - overlap(begin, finish, absences)
        day += timedelta(days=1)
    return int(total.total_seconds() // 60)


def overlap(
    begin: datetime, finish: datetime, absences: list[tuple[datetime, datetime]]
) -> timedelta:
    """Durée couverte par les absences dans [begin, finish), sans compter deux fois."""
    pieces = sorted(
        (max(begin, low or begin), min(finish, high or finish))
        for low, high in absences
        if (low is None or low < finish) and (high is None or high > begin)
    )
    covered, reach = timedelta(), begin
    for low, high in pieces:
        low = max(low, reach)
        if high > low:
            covered += high - low
            reach = high
    return covered


def revenue(session: Session, since: datetime, until: datetime) -> Revenue:
    """Paiements réussis de la période, par type (dépôt, solde) et remboursements."""
    totals = dict(
        session.execute(
            select(Payment.type, func.sum(Payment.amount_cents))
            .where(
                Payment.status == "succeeded",
                Payment.created_at >= since,
                Payment.created_at < until,
            )
            .group_by(Payment.type)
        ).all()
    )
    deposits = int(totals.get("deposit") or 0)
    clinic = int((totals.get("balance") or 0) + (totals.get("fee") or 0))
    refunds = int(totals.get("refund") or 0)
    return Revenue(
        deposits_cents=deposits,
        clinic_payments_cents=clinic,
        refunds_cents=refunds,
        net_cents=deposits + clinic - refunds,
    )


# Journal d'audit


@dataclass(frozen=True)
class AuditFilters:
    """Filtres de la page Journal : période, auteur, patient et action."""

    start: date
    end: date
    actor_id: uuid.UUID | None = None
    patient_id: uuid.UUID | None = None
    action: str | None = None


def audit_query(filters: AuditFilters) -> Select:
    """Requête du journal d'audit selon les filtres, avec le courriel et le rôle de l'auteur."""
    since, until = instants(filters.start, filters.end)
    query = select(AuditLog, User.email, User.role).outerjoin(User, User.id == AuditLog.actor_id)
    query = query.where(AuditLog.created_at >= since, AuditLog.created_at < until)
    if filters.actor_id:
        query = query.where(AuditLog.actor_id == filters.actor_id)
    if filters.patient_id:
        query = query.where(AuditLog.patient_id == filters.patient_id)
    if filters.action:
        query = query.where(AuditLog.action == filters.action)
    return query


def read_audit(
    session: Session, actor: Actor, filters: AuditFilters, limit: int, offset: int
) -> tuple[list[AuditEntry], int]:
    """Lignes filtrées, les plus récentes d'abord. La consultation est elle-même journalisée."""
    check_period(filters.start, filters.end)
    query = audit_query(filters)
    total = session.scalar(select(func.count()).select_from(query.subquery()))
    rows = session.execute(
        query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(limit).offset(offset)
    ).all()
    flagged = unusual_rows(session, filters.start, filters.end)
    entries = [
        AuditEntry(
            id=log.id,
            created_at=log.created_at,
            actor_id=log.actor_id,
            actor_email=email,
            actor_role=role,
            action=log.action,
            patient_id=log.patient_id,
            resource_type=log.resource_type,
            client_app=log.client_app,
            ip=str(log.ip) if log.ip else None,
            unusual=log.id in flagged,
        )
        for log, email, role in rows
    ]
    record_access(session, actor, "admin.audit_read", filters.patient_id, "audit")
    session.commit()
    return entries, total


def audit_actions(session: Session) -> list[str]:
    """Les actions déjà présentes au journal, pour le filtre."""
    return list(session.scalars(select(AuditLog.action).distinct().order_by(AuditLog.action)))


def default_audit_period(today: date) -> tuple[date, date]:
    """Les 7 derniers jours, aujourd'hui compris."""
    return today - timedelta(days=DEFAULT_AUDIT_DAYS - 1), today


def record_reads(session: Session, start: date, end: date) -> list:
    """Ouvertures de dossiers par le personnel : toute ligne qui nomme un patient."""
    since, until = instants(start, end)
    return session.execute(
        select(AuditLog.id, AuditLog.actor_id, AuditLog.patient_id, AuditLog.created_at)
        .join(User, User.id == AuditLog.actor_id)
        .where(
            AuditLog.created_at >= since,
            AuditLog.created_at < until,
            AuditLog.patient_id.is_not(None),
            User.role != "patient",
        )
        .order_by(AuditLog.actor_id, AuditLog.created_at)
    ).all()


def bursts(rows: list) -> list[list]:
    """Suites de lignes d'une même personne où 20 dossiers ou plus tiennent en 15 minutes."""
    by_actor = defaultdict(list)
    for row in rows:
        by_actor[row.actor_id].append(row)
    found = []
    for actor_rows in by_actor.values():
        flagged = [False] * len(actor_rows)
        window, left = Counter(), 0
        for right, row in enumerate(actor_rows):
            window[row.patient_id] += 1
            while row.created_at - actor_rows[left].created_at > UNUSUAL_WINDOW:
                gone = actor_rows[left].patient_id
                window[gone] -= 1
                if not window[gone]:
                    del window[gone]
                left += 1
            if len(window) >= UNUSUAL_RECORDS:
                flagged[left : right + 1] = [True] * (right - left + 1)
        burst = []
        for row, mark in zip(actor_rows, flagged, strict=True):
            if mark:
                burst.append(row)
            elif burst:
                found.append(burst)
                burst = []
        if burst:
            found.append(burst)
    return found


def unusual_rows(session: Session, start: date, end: date) -> set[int]:
    """Lignes du journal qui font partie d'une rafale d'ouvertures de dossiers (UNUSUAL_RECORDS
    en UNUSUAL_WINDOW).
    """
    return {row.id for burst in bursts(record_reads(session, start, end)) for row in burst}


def unusual_access(session: Session, start: date, end: date) -> list[UnusualAccess]:
    """Les rafales de consultations : 20 dossiers différents ou plus ouverts par
    une même personne en 15 minutes, la plus récente d'abord."""
    check_period(start, end)
    found = bursts(record_reads(session, start, end))
    people = {
        user.id: user
        for user in session.scalars(select(User).where(User.id.in_({b[0].actor_id for b in found})))
    }
    alerts = [
        UnusualAccess(
            actor_id=burst[0].actor_id,
            actor_email=people[burst[0].actor_id].email,
            actor_role=people[burst[0].actor_id].role,
            records=len({row.patient_id for row in burst}),
            started_at=burst[0].created_at,
            ended_at=burst[-1].created_at,
        )
        for burst in found
    ]
    return sorted(alerts, key=lambda alert: alert.started_at, reverse=True)
