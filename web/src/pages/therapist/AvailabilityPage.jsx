/**
 * Disponibilités du thérapeute (B-AVL-02), adresse /espace-therapeute/disponibilites. Routes : GET
 * et PUT /therapist/availability, POST et DELETE /therapist/availability/absences
 * (api/app/routers/therapist.py, services/availability.py), via api/therapist.js. Ces périodes
 * déterminent les plages libres de la réservation.
 */

import { useEffect, useId, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';

import { useAvailability, useAvailabilityActions } from '../../api/therapist.js';
import Icon from '../../components/Icon.jsx';
import QueryState from '../../components/QueryState.jsx';
import { StaffPage } from '../../components/TherapistArea.jsx';
import {
  addDays,
  clinicClock,
  clinicDay,
  clinicInstant,
  clinicToday,
  formatDate,
  formatTime,
} from '../../dates.js';

// Limites de l'API (schemas/availability.py).
const MAX_PERIODS = 28;
const MAX_ABSENCE_DAYS = 366;
const MAX_REASON = 200;
// 1 = lundi … 7 = dimanche, comme l'API.
const WEEKDAYS = [1, 2, 3, 4, 5, 6, 7];
// Grille de 15 minutes, de 00:00 à 23:45.
const TIMES = Array.from({ length: 96 }, (_, index) => {
  const minutes = index * 15;
  return `${String(Math.floor(minutes / 60)).padStart(2, '0')}:${String(minutes % 60).padStart(2, '0')}`;
});
const LAST_TIME = TIMES.at(-1);

/** « HH:MM » vers des minutes depuis minuit. */
const toMinutes = (time) => Number(time.slice(0, 2)) * 60 + Number(time.slice(3));
/** Minutes vers l'heure la plus proche de la grille de 15 minutes. */
const fromMinutes = (minutes) => TIMES[Math.min(Math.round(minutes / 15), TIMES.length - 1)];

/** Horaire de travail de la semaine et absences : ce que les patients peuvent réserver. */
export default function AvailabilityPage() {
  const { t } = useTranslation();
  const availability = useAvailability();

  return (
    <StaffPage title={t('staff.availability.title')} intro={t('staff.availability.intro')}>
      <QueryState query={availability}>
        {(data) => (
          <div className="staff-grid">
            <div>
              {/* Seul cet écran change l'horaire : la saisie part des valeurs lues une fois. */}
              <WeeklyEditor saved={data.periods} />
            </div>
            <div>
              <Absences absences={data.absences} />
            </div>
          </div>
        )}
      </QueryState>
    </StaffPage>
  );
}

let nextKey = 0;
/** Donne une clé stable à une période, pour la liste React. */
const withKey = (period) => ({ ...period, key: (nextKey += 1) });

/** Problème d'une période : fin avant début, ou chevauchement avec la précédente du même jour. */
function periodProblems(periods) {
  const problems = new Map();
  for (const weekday of WEEKDAYS) {
    const day = periods
      .filter((period) => period.weekday === weekday)
      .sort((a, b) => toMinutes(a.start_time) - toMinutes(b.start_time));
    day.forEach((period, index) => {
      if (toMinutes(period.end_time) <= toMinutes(period.start_time)) {
        problems.set(period.key, 'order');
      } else if (index > 0 && toMinutes(period.start_time) < toMinutes(day[index - 1].end_time)) {
        problems.set(period.key, 'overlap');
      }
    });
  }
  return problems;
}

/**
 * Horaire de la semaine : ajouter, changer ou retirer des périodes, puis tout enregistrer d'un coup
 * (PUT remplace l'horaire entier). Les erreurs sont montrées avant l'envoi.
 */
function WeeklyEditor({ saved }) {
  const { t } = useTranslation();
  const { replace } = useAvailabilityActions();
  const [periods, setPeriods] = useState(() => saved.map(withKey));
  const [dirty, setDirty] = useState(false);
  const [done, setDone] = useState(false);
  const problems = periodProblems(periods);
  const full = periods.length >= MAX_PERIODS;

  const update = (next) => {
    setPeriods(next);
    setDirty(true);
    setDone(false);
  };
  const change = (key, field, value) =>
    update(periods.map((period) => (period.key === key ? { ...period, [field]: value } : period)));
  const add = (weekday) => {
    const day = periods.filter((period) => period.weekday === weekday);
    const latest = Math.max(...day.map((period) => toMinutes(period.end_time)), -1);
    // Après la dernière période du jour, sinon 9 h à 17 h.
    const start = latest < 0 ? 9 * 60 : latest + 60;
    const end = latest < 0 ? 17 * 60 : start + 4 * 60;
    update([
      ...periods,
      withKey({ weekday, start_time: fromMinutes(start), end_time: fromMinutes(end) }),
    ]);
  };
  const canAdd = (weekday) => {
    const ends = periods
      .filter((period) => period.weekday === weekday)
      .map((period) => toMinutes(period.end_time));
    return !full && (ends.length === 0 || Math.max(...ends) + 60 < toMinutes(LAST_TIME));
  };

  function save(event) {
    event.preventDefault();
    if (problems.size > 0) return;
    replace.mutate(
      periods.map(({ weekday, start_time, end_time }) => ({ weekday, start_time, end_time })),
      {
        onSuccess: () => {
          setDirty(false);
          setDone(true);
        },
      },
    );
  }

  return (
    <form className="area-card" aria-labelledby="semaine" onSubmit={save} noValidate>
      <h2 id="semaine">{t('staff.availability.week')}</h2>
      <p className="muted">{t('staff.availability.weekHint')}</p>
      <ul className="week-days">
        {WEEKDAYS.map((weekday) => {
          const day = periods
            .filter((period) => period.weekday === weekday)
            .sort((a, b) => toMinutes(a.start_time) - toMinutes(b.start_time));
          const dayName = t(`staff.availability.days.${weekday}`);
          return (
            <li key={weekday} className="week-day">
              <h3>{dayName}</h3>
              <div className="week-periods">
                {day.length === 0 && <p className="muted">{t('staff.availability.off')}</p>}
                {day.map((period, index) => (
                  <PeriodRow
                    key={period.key}
                    period={period}
                    number={index + 1}
                    dayName={dayName}
                    problem={problems.get(period.key)}
                    onChange={(field, value) => change(period.key, field, value)}
                    onRemove={() => update(periods.filter((other) => other.key !== period.key))}
                  />
                ))}
                <button
                  type="button"
                  className="week-add"
                  disabled={!canAdd(weekday)}
                  aria-label={t('staff.availability.addLabel', { day: dayName })}
                  onClick={() => add(weekday)}
                >
                  <Icon name="plus" size={16} />
                  {t('staff.availability.add')}
                </button>
              </div>
            </li>
          );
        })}
      </ul>
      {full && <p className="muted">{t('staff.availability.full', { max: MAX_PERIODS })}</p>}
      <ActionError error={replace.error} />
      {problems.size > 0 && (
        <p className="field-error">
          <Icon name="alert" size={16} />
          {t('staff.availability.errors.fix')}
        </p>
      )}
      <div className="soap-actions">
        <button
          type="submit"
          className="button button-dark"
          disabled={!dirty || problems.size > 0 || replace.isPending}
        >
          {t('staff.availability.save')}
        </button>
        <p className="muted" role="status">
          {done && t('staff.availability.saved')}
          {dirty && t('staff.availability.unsaved')}
        </p>
      </div>
    </form>
  );
}

/** Une période : jour, début et fin, avec son erreur éventuelle. */
function PeriodRow({ period, number, dayName, problem, onChange, onRemove }) {
  const { t, i18n } = useTranslation();
  const id = useId();
  const label = (time) => formatTime(`2027-01-04T${time}:00-05:00`, i18n.language);
  const select = (field, name) => (
    <select
      id={`${id}-${field}`}
      aria-label={t(`staff.availability.${name}`, { day: dayName, number })}
      aria-invalid={problem ? true : undefined}
      aria-describedby={problem ? `${id}-erreur` : undefined}
      value={period[field]}
      onChange={(event) => onChange(field, event.target.value)}
    >
      {TIMES.map((time) => (
        <option key={time} value={time}>
          {label(time)}
        </option>
      ))}
    </select>
  );

  return (
    <div className="week-period">
      <div className="week-period-times">
        {select('start_time', 'from')}
        <span aria-hidden="true">–</span>
        {select('end_time', 'to')}
        <button
          type="button"
          className="assign-tool"
          aria-label={t('staff.availability.remove', {
            day: dayName,
            start: label(period.start_time),
            end: label(period.end_time),
          })}
          onClick={onRemove}
        >
          <Icon name="close" size={16} />
        </button>
      </div>
      {problem && (
        <p className="field-error" id={`${id}-erreur`}>
          <Icon name="alert" size={16} />
          {t(`staff.availability.errors.${problem}`)}
        </p>
      )}
    </div>
  );
}

/** Une absence de journées entières va de minuit à minuit, heure de la clinique. */
function absenceText(absence, t, language) {
  const startDay = clinicDay(absence.start);
  const endDay = clinicDay(absence.end);
  if (clinicClock(absence.start) === '00:00' && clinicClock(absence.end) === '00:00') {
    const lastDay = addDays(endDay, -1);
    return lastDay === startDay
      ? t('staff.availability.oneDay', { date: formatDate(startDay, language) })
      : t('staff.availability.dayRange', {
          start: formatDate(startDay, language),
          end: formatDate(lastDay, language),
        });
  }
  if (startDay === endDay) {
    return t('staff.availability.sameDay', {
      date: formatDate(startDay, language),
      start: formatTime(absence.start, language),
      end: formatTime(absence.end, language),
    });
  }
  return t('staff.availability.span', {
    start: `${formatDate(startDay, language)}, ${formatTime(absence.start, language)}`,
    end: `${formatDate(endDay, language)}, ${formatTime(absence.end, language)}`,
  });
}

/**
 * Les absences à venir et le formulaire pour en ajouter. Après un ajout, dit combien de rendez-vous
 * sont à déplacer.
 */
function Absences({ absences }) {
  const { t, i18n } = useTranslation();
  const [added, setAdded] = useState(null);

  return (
    <section className="area-card" aria-labelledby="absences">
      <h2 id="absences">{t('staff.availability.absences')}</h2>
      <p className="muted">{t('staff.availability.absencesHint')}</p>
      {added && (
        <p
          className={added.appointments_to_move > 0 ? 'absence-warning' : 'absence-ok'}
          role="status"
        >
          <Icon name={added.appointments_to_move > 0 ? 'alert' : 'check'} size={16} />
          {added.appointments_to_move > 0
            ? t('staff.availability.toMove', { count: added.appointments_to_move })
            : t('staff.availability.added')}
        </p>
      )}
      {absences.length === 0 ? (
        <p>{t('staff.availability.noAbsence')}</p>
      ) : (
        <ul className="absence-list">
          {absences.map((absence) => (
            <AbsenceRow
              key={absence.id}
              absence={absence}
              text={absenceText(absence, t, i18n.language)}
            />
          ))}
        </ul>
      )}
      <AbsenceForm onAdded={setAdded} />
    </section>
  );
}

/** Une absence, avec une confirmation avant de la retirer. */
function AbsenceRow({ absence, text }) {
  const { t } = useTranslation();
  const { removeAbsence } = useAvailabilityActions();
  const [confirming, setConfirming] = useState(false);
  const keep = useRef(null);

  useEffect(() => {
    if (confirming) keep.current?.focus();
  }, [confirming]);

  return (
    <li>
      <p>
        <strong>{text}</strong>
        {/* Texte brut : le motif n'est jamais interprété comme du HTML. */}
        {absence.reason && <small>{absence.reason}</small>}
      </p>
      {confirming ? (
        <div className="absence-confirm" role="group" aria-label={t('staff.availability.confirm')}>
          <button
            type="button"
            className="button button-dark"
            disabled={removeAbsence.isPending}
            onClick={() => removeAbsence.mutate(absence.id)}
          >
            {t('staff.availability.delete')}
          </button>
          <button
            ref={keep}
            type="button"
            className="button button-outline"
            onClick={() => setConfirming(false)}
          >
            {t('staff.availability.keep')}
          </button>
        </div>
      ) : (
        <button
          type="button"
          className="button button-outline"
          aria-label={t('staff.availability.deleteLabel', { absence: text })}
          onClick={() => setConfirming(true)}
        >
          {t('staff.availability.delete')}
        </button>
      )}
      <ActionError error={removeAbsence.error} />
    </li>
  );
}

/** Nouvelle absence : journées entières ou heures précises, motif facultatif. */
function AbsenceForm({ onAdded }) {
  const { t, i18n } = useTranslation();
  const { addAbsence } = useAvailabilityActions();
  const today = clinicToday();
  const [startDate, setStartDate] = useState(today);
  const [endDate, setEndDate] = useState(today);
  const [allDay, setAllDay] = useState(true);
  const [startTime, setStartTime] = useState('09:00');
  const [endTime, setEndTime] = useState('12:00');
  const [reason, setReason] = useState('');
  const [submitted, setSubmitted] = useState(false);
  const label = (time) => formatTime(`2027-01-04T${time}:00-05:00`, i18n.language);

  const isDay = (day) => /^\d{4}-\d{2}-\d{2}$/.test(day);
  const datesValid = isDay(startDate) && isDay(endDate);
  const start = datesValid && clinicInstant(startDate, allDay ? '00:00' : startTime);
  const end =
    datesValid && clinicInstant(allDay ? addDays(endDate, 1) : endDate, allDay ? '00:00' : endTime);
  let problem = null;
  if (!datesValid) problem = 'dates';
  else if (new Date(end) <= new Date(start)) problem = 'endBeforeStart';
  else if (new Date(end) <= new Date()) problem = 'past';
  else if (new Date(end) - new Date(start) > (MAX_ABSENCE_DAYS + 1) * 86_400_000)
    problem = 'tooLong';

  function submit(event) {
    event.preventDefault();
    setSubmitted(true);
    if (problem) return;
    addAbsence.mutate(
      { start, end, reason: reason.trim() || null },
      {
        onSuccess: (created) => {
          onAdded(created);
          setReason('');
          setSubmitted(false);
        },
      },
    );
  }

  const timeSelect = (id, value, onChange) => (
    <select id={id} value={value} onChange={(event) => onChange(event.target.value)}>
      {TIMES.map((time) => (
        <option key={time} value={time}>
          {label(time)}
        </option>
      ))}
    </select>
  );

  return (
    <form className="absence-form" onSubmit={submit} noValidate aria-labelledby="nouvelle-absence">
      <h3 id="nouvelle-absence">{t('staff.availability.newAbsence')}</h3>
      <label className="absence-allday">
        <input
          type="checkbox"
          checked={allDay}
          onChange={(event) => setAllDay(event.target.checked)}
        />
        {t('staff.availability.allDay')}
      </label>
      <div className="field-row">
        <div className="field">
          <label htmlFor="absence-debut">{t('staff.availability.startDate')}</label>
          <input
            id="absence-debut"
            type="date"
            min={today}
            value={startDate}
            onChange={(event) => {
              setStartDate(event.target.value);
              if (event.target.value > endDate) setEndDate(event.target.value);
            }}
          />
        </div>
        <div className="field">
          <label htmlFor="absence-fin">{t('staff.availability.endDate')}</label>
          <input
            id="absence-fin"
            type="date"
            min={startDate || today}
            value={endDate}
            onChange={(event) => setEndDate(event.target.value)}
          />
        </div>
      </div>
      {!allDay && (
        <div className="field-row">
          <div className="field">
            <label htmlFor="absence-heure-debut">{t('staff.availability.startTime')}</label>
            {timeSelect('absence-heure-debut', startTime, setStartTime)}
          </div>
          <div className="field">
            <label htmlFor="absence-heure-fin">{t('staff.availability.endTime')}</label>
            {timeSelect('absence-heure-fin', endTime, setEndTime)}
          </div>
        </div>
      )}
      <div className="field">
        <label htmlFor="absence-motif">{t('staff.availability.reason')}</label>
        <input
          id="absence-motif"
          type="text"
          maxLength={MAX_REASON}
          value={reason}
          aria-describedby="absence-motif-aide"
          onChange={(event) => setReason(event.target.value)}
        />
        <p className="hint" id="absence-motif-aide">
          {t('staff.availability.reasonHint')}
        </p>
      </div>
      {submitted && problem && (
        <p className="field-error" role="alert">
          <Icon name="alert" size={16} />
          {t(`staff.availability.errors.${problem}`)}
        </p>
      )}
      <ActionError error={addAbsence.error} />
      <button type="submit" className="button button-dark" disabled={addAbsence.isPending}>
        {t('staff.availability.addAbsence')}
      </button>
    </form>
  );
}

/** Refus de l'API traduit ; un 422 sans code devient « saisie invalide ». */
function ActionError({ error }) {
  const { t } = useTranslation();
  if (!error) return null;
  let code = error.code ?? (error.status ? 'unknown' : 'network');
  if (!error.code && error.status === 422) code = 'invalid_input';
  return (
    <p className="field-error" role="alert">
      <Icon name="alert" size={16} />
      {t([`staff.availability.errors.${code}`, `errors.${code}`, 'errors.unknown'])}
    </p>
  );
}
