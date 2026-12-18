import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';

import { useLogSession, useMyAppointments, useProgram } from '../api/me.js';
import { appointmentIcs, downloadIcs } from '../calendar.js';
import { CLINIC } from '../clinic.js';
import Icon from '../components/Icon.jsx';
import { usePageHeading } from '../components/Page.jsx';
import {
  addDays,
  clinicDay,
  clinicToday,
  dayParts,
  formatAmount,
  formatDay,
  formatShortDay,
  formatTime,
} from '../dates.js';
import MfaSettings from '../auth/MfaSettings.jsx';

// Le dépôt reste à payer tant que la plage n'est pas confirmée.
const UNPAID = ['held', 'pending_payment'];

/** Espace du patient : prochain rendez-vous, exercices du jour, suite, reçus, compte. */
export default function PortalPage({ account }) {
  const { t, i18n } = useTranslation();
  const name = account.first_name;
  const heading = usePageHeading(
    name ? t('portal.greeting', { name }) : t('portal.greetingAnonymous'),
  );
  const appointments = useMyAppointments();
  const program = useProgram();
  const [next, ...later] = appointments.data ?? [];

  return (
    <div className="portal">
      <span className="blob blob-coral portal-blob-1" aria-hidden="true" />
      <span className="blob blob-lime portal-blob-2" aria-hidden="true" />
      <div className="container">
        <header className="portal-head">
          <div>
            <p className="portal-date">{capitalize(formatDay(clinicToday(), i18n.language))}</p>
            <h1 ref={heading} tabIndex={-1}>
              {name ? t('portal.greeting', { name }) : t('portal.greetingAnonymous')}
            </h1>
          </div>
          <Link className="button button-dark" to="/reserver">
            <Icon name="plus" size={18} />
            {t('portal.newAppointment')}
          </Link>
        </header>

        <NextAppointment query={appointments} appointment={next} />

        <div className="portal-grid">
          <TodayExercises query={program} />
          <Later query={appointments} appointments={later.slice(0, 3)} />
          <LastReceipt />
        </div>

        {program.data && <Program program={program.data} />}

        <section className="portal-settings" aria-labelledby="mon-compte">
          <h2 id="mon-compte">{t('account.title')}</h2>
          <dl className="details">
            <dt>{t('fields.email')}</dt>
            <dd>{account.email}</dd>
          </dl>
          <h3>{t('mfa.title')}</h3>
          <MfaSettings key={String(account.mfa_configured)} account={account} />
        </section>

        <p className="portal-privacy">
          <Icon name="shield" size={16} />
          {t('portal.privacy')} <Link to="/confidentialite">{t('portal.privacyLink')}</Link>
        </p>
      </div>
    </div>
  );
}

function NextAppointment({ query, appointment }) {
  const { t, i18n } = useTranslation();

  if (query.isPending) return <div className="next-card skeleton" />;
  if (query.isError) {
    return (
      <div className="next-card next-empty" role="alert">
        <p>{t('errors.network')}</p>
        <button type="button" className="button button-lime" onClick={() => query.refetch()}>
          {t('common.retry')}
        </button>
      </div>
    );
  }
  if (!appointment) {
    return (
      <section className="next-card next-empty" aria-labelledby="prochain">
        <p className="next-eyebrow" id="prochain">
          {t('portal.next.label')}
        </p>
        <p className="next-when">{t('portal.next.none')}</p>
        <p className="next-what">{t('portal.next.noneHint')}</p>
        <Link className="button button-lime" to="/reserver">
          {t('nav.book')}
        </Link>
      </section>
    );
  }

  const service = appointment[`service_name_${i18n.language}`];
  const minutes = Math.round((new Date(appointment.end) - new Date(appointment.start)) / 60000);

  function addToCalendar() {
    const ics = appointmentIcs({
      id: appointment.id,
      start: appointment.start,
      end: appointment.end,
      summary: `${service} · ${t('clinic.name')}`,
      description: t('portal.next.with', {
        service,
        minutes,
        therapist: appointment.therapist_name,
      }),
    });
    downloadIcs(ics, 'rendez-vous-clinique.ics');
  }

  return (
    <section className="next-card" aria-labelledby="prochain">
      <span className="next-blob-lime" aria-hidden="true" />
      <span className="next-blob-coral" aria-hidden="true" />
      <div className="next-body">
        <p className="next-eyebrow" id="prochain">
          <span className="next-dot" aria-hidden="true" />
          {t('portal.next.label')} · {t(`portal.status.${appointment.status}`, appointment.status)}
        </p>
        <p className="next-when">
          {relativeDay(clinicDay(appointment.start), i18n.language, t)},{' '}
          {formatTime(appointment.start, i18n.language)}
        </p>
        <p className="next-what">
          {t('portal.next.with', { service, minutes, therapist: appointment.therapist_name })}
        </p>
        {UNPAID.includes(appointment.status) && (
          <p className="next-deposit">
            {t('portal.later.deposit', {
              amount: formatAmount(appointment.deposit_cents, i18n.language),
            })}
          </p>
        )}
      </div>
      <div className="next-actions">
        <a
          className="next-action primary"
          href={CLINIC.directions}
          target="_blank"
          rel="noreferrer"
        >
          <Icon name="pin" size={18} />
          {t('portal.next.directions')}
          <span className="visually-hidden"> {t('common.newTab')}</span>
        </a>
        <button type="button" className="next-action" onClick={addToCalendar}>
          <Icon name="calendar" size={18} />
          {t('portal.next.calendar')}
        </button>
        <a className="next-action" href={CLINIC.phoneHref}>
          <Icon name="repeat" size={18} />
          <span>
            {t('portal.next.change')}
            <small>{t('portal.next.changeHint', { phone: CLINIC.phone })}</small>
          </span>
        </a>
      </div>
    </section>
  );
}

function TodayExercises({ query }) {
  const { t, i18n } = useTranslation();
  const today = clinicToday();

  let body;
  if (query.isPending) body = <span className="skeleton portal-skeleton" />;
  else if (query.isError) body = <p className="muted">{t('errors.network')}</p>;
  else if (!query.data || query.data.items.length === 0) {
    body = <p className="muted">{t('portal.exercises.none')}</p>;
  } else {
    const items = query.data.items;
    const done = items.filter(
      (item) => item.last_done_at && clinicDay(item.last_done_at) === today,
    );
    const remaining = items.find((item) => !done.includes(item));
    body = (
      <>
        <div className="exercise-today">
          <ProgressRing done={done.length} total={items.length} />
          <p>
            {remaining ? (
              <>
                {t('portal.exercises.next')} <strong>{remaining[`name_${i18n.language}`]}</strong>
              </>
            ) : (
              t('portal.exercises.allDone')
            )}
          </p>
        </div>
        <a className="button button-dark portal-card-action" href="#programme">
          {t(remaining ? 'portal.exercises.continue' : 'portal.exercises.see')}
        </a>
      </>
    );
  }

  return (
    <section className="portal-card" aria-labelledby="exercices-du-jour">
      <h2 id="exercices-du-jour">{t('portal.exercises.title')}</h2>
      {body}
    </section>
  );
}

function ProgressRing({ done, total }) {
  const { t } = useTranslation();
  const radius = 36;
  const length = 2 * Math.PI * radius;

  return (
    <div
      className="progress-ring"
      role="img"
      aria-label={t('portal.exercises.progress', { done, total })}
    >
      <svg viewBox="0 0 88 88" aria-hidden="true">
        <circle cx="44" cy="44" r={radius} className="ring-track" />
        <circle
          cx="44"
          cy="44"
          r={radius}
          className="ring-value"
          strokeDasharray={length}
          strokeDashoffset={length * (1 - done / total)}
        />
      </svg>
      <span aria-hidden="true">
        {done}/{total}
      </span>
    </div>
  );
}

function Later({ query, appointments }) {
  const { t, i18n } = useTranslation();

  let body;
  if (query.isPending) body = <span className="skeleton portal-skeleton" />;
  else if (query.isError) body = <p className="muted">{t('errors.network')}</p>;
  else if (appointments.length === 0) body = <p className="muted">{t('portal.later.none')}</p>;
  else {
    body = (
      <ul className="later-list">
        {appointments.map((item) => {
          const day = clinicDay(item.start);
          const { number } = dayParts(day, i18n.language);
          const month = new Intl.DateTimeFormat(`${i18n.language}-CA`, {
            month: 'short',
            timeZone: 'UTC',
          }).format(new Date(`${day}T00:00:00Z`));
          const unpaid = UNPAID.includes(item.status);
          return (
            <li key={item.id}>
              <span className="date-tile" aria-hidden="true">
                <small>{month}</small>
                <strong>{number}</strong>
              </span>
              <span>
                <strong>
                  {capitalize(formatShortDay(day, i18n.language))} ·{' '}
                  {formatTime(item.start, i18n.language)}
                </strong>
                <small className={unpaid ? 'later-unpaid' : 'later-status'}>
                  {unpaid
                    ? t('portal.later.deposit', {
                        amount: formatAmount(item.deposit_cents, i18n.language),
                      })
                    : `${capitalize(t(`portal.status.${item.status}`, item.status))} · ${item.therapist_name}`}
                </small>
              </span>
            </li>
          );
        })}
      </ul>
    );
  }

  return (
    <section className="portal-card" aria-labelledby="ensuite">
      <h2 id="ensuite">{t('portal.later.title')}</h2>
      {body}
    </section>
  );
}

/** Les reçus arrivent avec le paiement en ligne : la carte l'annonce sans rien inventer. */
function LastReceipt() {
  const { t } = useTranslation();

  return (
    <section className="portal-card receipt-card" aria-labelledby="dernier-recu">
      <h2 id="dernier-recu">{t('portal.receipt.title')}</h2>
      <span className="receipt-icon" aria-hidden="true">
        <Icon name="card" size={22} />
      </span>
      <p className="muted">{t('portal.receipt.none')}</p>
    </section>
  );
}

function Program({ program }) {
  const { t, i18n } = useTranslation();
  const log = useLogSession();
  const today = clinicToday();

  return (
    <section id="programme" className="program" aria-labelledby="mon-programme">
      <header className="program-head">
        <h2 id="mon-programme">{t('portal.program.title')}</h2>
        <p className="muted">
          {program.week > 0
            ? t('portal.program.week', {
                week: program.week,
                weeks: program.weeks,
                therapist: program.therapist_name,
              })
            : t('portal.program.starts', {
                date: formatDay(program.start_date, i18n.language),
                therapist: program.therapist_name,
              })}
        </p>
      </header>
      {log.isError && (
        <p className="alert" role="alert">
          {t('errors.network')}
        </p>
      )}
      <ul className="program-list">
        {program.items.map((item) => {
          const doneToday = item.last_done_at && clinicDay(item.last_done_at) === today;
          const name = item[`name_${i18n.language}`];
          return (
            <li key={item.id} className={doneToday ? 'program-item done' : 'program-item'}>
              <div>
                <h3>{name}</h3>
                <p className="program-dose">
                  {t('portal.program.dose', { sets: item.sets, reps: item.reps })} ·{' '}
                  {t('portal.program.weekCount', {
                    done: item.done_this_week,
                    frequency: item.frequency,
                  })}
                </p>
                <p className="muted">{item[`description_${i18n.language}`]}</p>
              </div>
              {doneToday ? (
                <span className="program-done">
                  <Icon name="check" size={16} />
                  {t('portal.program.done')}
                </span>
              ) : (
                <button
                  type="button"
                  className="button button-outline"
                  disabled={log.isPending || program.week === 0}
                  onClick={() => log.mutate(item.id)}
                  aria-label={`${t('portal.program.markDone')} : ${name}`}
                >
                  {t('portal.program.markDone')}
                </button>
              )}
            </li>
          );
        })}
      </ul>
    </section>
  );
}

/** « Aujourd'hui », « Demain », sinon « Ven. 8 janv. ». */
function relativeDay(day, language, t) {
  const today = clinicToday();
  if (day === today) return t('portal.next.today');
  if (day === addDays(today, 1)) return t('portal.next.tomorrow');
  return capitalize(formatShortDay(day, language));
}

function capitalize(text) {
  return text.charAt(0).toUpperCase() + text.slice(1);
}
