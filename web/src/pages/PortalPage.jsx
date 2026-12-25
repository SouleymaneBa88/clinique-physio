/**
 * Portail du patient, affiché par AccountPage à l'adresse /compte. Routes : GET /me/appointments et
 * /me/program (api/me.js). Les rendez-vous retenus ou à payer sont signalés ; le paiement lui-même
 * se fait dans la réservation.
 */

import { useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link, useSearchParams } from 'react-router-dom';

import { useMyAppointments, useProgram } from '../api/me.js';
import { appointmentIcs, downloadIcs } from '../calendar.js';
import { CLINIC } from '../clinic.js';
import AppointmentChange from '../components/AppointmentChange.jsx';
import Icon from '../components/Icon.jsx';
import { usePageHeading } from '../components/Page.jsx';
import {
  addDays,
  capitalize,
  clinicDay,
  clinicToday,
  dayParts,
  formatAmount,
  formatDay,
  formatShortDay,
  formatTime,
} from '../dates.js';

// Le dépôt reste à payer tant que la plage n'est pas confirmée.
export const UNPAID = ['held', 'pending_payment'];

/** Espace du patient : prochain rendez-vous, exercices du jour, suite et dernier reçu. */
export default function PortalPage({ account }) {
  const { t, i18n } = useTranslation();
  const name = account.first_name;
  const greeting = name ? t('portal.greeting', { name }) : t('portal.greetingAnonymous');
  const heading = usePageHeading(greeting);
  const appointments = useMyAppointments();
  const program = useProgram();
  const [next, ...later] = appointments.data ?? [];

  return (
    <div className="portal">
      <span className="blob blob-lime portal-blob-1 drift" aria-hidden="true" />
      <span className="blob blob-coral portal-blob-2 drift-2" aria-hidden="true" />
      <div className="container portal-container">
        <header className="portal-head reveal">
          <div>
            <p className="portal-date">{capitalize(formatDay(clinicToday(), i18n.language))}</p>
            <h1 ref={heading} tabIndex={-1}>
              {greeting}
            </h1>
          </div>
          <Link className="portal-new" to="/reserver">
            <span aria-hidden="true">+</span>
            {t('portal.newAppointment')}
          </Link>
        </header>

        <PaymentNotice />
        <NextAppointment query={appointments} appointment={next} />

        <div className="portal-grid">
          <TodayExercises query={program} />
          <Later query={appointments} appointments={later.slice(0, 3)} />
          <LastReceipt />
        </div>

        <p className="portal-privacy reveal">
          <Icon name="shield" size={18} />
          {t('portal.privacy')} <Link to="/compte/parametres">{t('portal.privacyLink')}</Link>
        </p>
      </div>
    </div>
  );
}

const PAYMENT_RESULTS = ['paye', 'recu', 'annule', 'confirme'];

/** Retour du paiement : informe seulement ; Stripe confirme le rendez-vous, pas le navigateur. */
function PaymentNotice() {
  const { t } = useTranslation();
  const [params, setParams] = useSearchParams();
  const result = params.get('paiement');
  if (!PAYMENT_RESULTS.includes(result)) return null;

  return (
    <div className={`portal-notice portal-notice-${result}`} role="status">
      <Icon name={result === 'annule' ? 'alert' : 'check'} size={18} />
      <p>{t(`portal.payment.${result}`)}</p>
      <button
        type="button"
        className="link-button"
        onClick={() => setParams({}, { replace: true })}
      >
        {t('portal.payment.close')}
      </button>
    </div>
  );
}

/**
 * Carte du prochain rendez-vous : quand, avec qui, et « Reporter ou annuler » (AppointmentChange) ;
 * sans rendez-vous, un lien vers /reserver.
 */
function NextAppointment({ query, appointment }) {
  const { t, i18n } = useTranslation();
  // L'heure du clic : à moins de 24 h, le dépôt est conservé.
  const [openedAt, setOpenedAt] = useState(null);
  const open = openedAt !== null;
  const toggle = useRef(null);

  if (query.isPending) return <div className="next-card skeleton" />;
  if (query.isError) {
    return (
      <div className="next-card next-empty" role="alert">
        <p className="next-what">{t('errors.network')}</p>
        <button type="button" className="next-pill light" onClick={() => query.refetch()}>
          {t('common.retry')}
        </button>
      </div>
    );
  }
  if (!appointment) {
    return (
      <section className="next-card next-empty pop" aria-labelledby="prochain">
        <span className="next-blob-lime" aria-hidden="true" />
        <span className="next-blob-coral" aria-hidden="true" />
        <div className="next-body">
          <h2 className="next-eyebrow" id="prochain">
            <span className="next-dot" aria-hidden="true" />
            {t('portal.next.label')}
          </h2>
          <p className="next-when">{t('portal.next.none')}</p>
          <p className="next-what">{t('portal.next.noneHint')}</p>
          <Link className="next-pill light" to="/reserver">
            {t('nav.book')}
          </Link>
        </div>
      </section>
    );
  }

  const language = i18n.language;
  const service = appointment[`service_name_${language}`];
  const minutes = Math.round((new Date(appointment.end) - new Date(appointment.start)) / 60000);
  // « Suivi de 45 minutes » dit déjà sa durée : on ne la répète pas.
  const what = service.includes(String(minutes))
    ? t('portal.next.withoutDuration', { service, therapist: appointment.therapist_name })
    : t('portal.next.with', { service, minutes, therapist: appointment.therapist_name });

  function addToCalendar() {
    const ics = appointmentIcs({
      id: appointment.id,
      start: appointment.start,
      end: appointment.end,
      summary: `${service} · ${t('clinic.name')}`,
      description: what,
    });
    downloadIcs(ics, 'rendez-vous-clinique.ics');
  }

  function close() {
    setOpenedAt(null);
    toggle.current?.focus();
  }

  return (
    <section className="next-card pop" aria-labelledby="prochain">
      <span className="next-blob-lime" aria-hidden="true" />
      <span className="next-blob-coral" aria-hidden="true" />
      <div className="next-layout">
        <div className="next-body">
          <h2 className="next-eyebrow" id="prochain">
            <span className="next-dot" aria-hidden="true" />
            {t('portal.next.label')} ·{' '}
            {t(`portal.status.${appointment.status}`, appointment.status)}
          </h2>
          <p className="next-when">
            {relativeDay(clinicDay(appointment.start), language, t)},{' '}
            {formatTime(appointment.start, language)}
          </p>
          <p className="next-what">{what}</p>
        </div>
        <div className="next-actions">
          <a
            className="next-action primary"
            href={CLINIC.directions}
            target="_blank"
            rel="noreferrer"
          >
            <Icon name="pin" size={20} />
            {t('portal.next.directions')}
            <span className="visually-hidden"> {t('common.newTab')}</span>
          </a>
          <button type="button" className="next-action" onClick={addToCalendar}>
            <Icon name="calendar" size={20} />
            {t('portal.next.calendar')}
          </button>
          <button
            ref={toggle}
            type="button"
            className="next-action"
            aria-expanded={open}
            aria-controls="reporter"
            onClick={() => setOpenedAt(open ? null : Date.now())}
          >
            <Icon name="repeat" size={20} />
            {t('portal.next.change')}
          </button>
        </div>
      </div>
      {open && <AppointmentChange appointment={appointment} onKeep={close} />}
    </section>
  );
}

/**
 * Carte des exercices du jour : anneau de progression et prochain exercice à faire ; ouvre
 * /compte/programme.
 */
function TodayExercises({ query }) {
  const { t, i18n } = useTranslation();
  const today = clinicToday();
  const label = <p className="portal-card-label">{t('portal.exercises.title')}</p>;

  if (query.isPending) {
    return (
      <div className="portal-card pop">
        {label}
        <span className="skeleton portal-skeleton" />
      </div>
    );
  }
  if (query.isError || !query.data || query.data.items.length === 0) {
    return (
      <div className="portal-card pop">
        {label}
        <p className="portal-card-text muted">
          {t(query.isError ? 'errors.network' : 'portal.exercises.none')}
        </p>
      </div>
    );
  }

  const items = query.data.items;
  const done = items.filter((item) => item.last_done_at && clinicDay(item.last_done_at) === today);
  const remaining = items.find((item) => !done.includes(item));

  return (
    <Link className="portal-card card-link pop" to="/compte/programme">
      {label}
      <div className="exercise-today">
        <ProgressRing done={done.length} total={items.length} />
        <p>
          {remaining ? (
            <>
              {t('portal.exercises.next')}{' '}
              <strong>{lowerFirst(remaining[`name_${i18n.language}`])}</strong>.
            </>
          ) : (
            t('portal.exercises.allDone')
          )}
        </p>
      </div>
      <span className="next-pill dark">
        {t(remaining ? 'portal.exercises.continue' : 'portal.exercises.see')}
      </span>
    </Link>
  );
}

/**
 * Anneau SVG : exercices faits aujourd'hui sur le total, avec un texte pour les lecteurs d'écran.
 */
function ProgressRing({ done, total }) {
  const { t } = useTranslation();
  const radius = 40;
  const length = 2 * Math.PI * radius;

  return (
    <svg
      className="progress-ring"
      viewBox="0 0 96 96"
      role="img"
      aria-label={t('portal.exercises.progress', { done, total })}
    >
      <circle cx="48" cy="48" r={radius} className="ring-track" />
      <circle
        cx="48"
        cy="48"
        r={radius}
        className="ring-value"
        strokeDasharray={length}
        strokeDashoffset={length * (1 - done / total)}
        transform="rotate(-90 48 48)"
      />
      <text x="48" y="56" textAnchor="middle">
        {done}/{total}
      </text>
    </svg>
  );
}

/** Les rendez-vous suivants, après le prochain. */
function Later({ query, appointments }) {
  const { t, i18n } = useTranslation();
  const language = i18n.language;

  let body;
  if (query.isPending) body = <span className="skeleton portal-skeleton" />;
  else if (query.isError) body = <p className="portal-card-text muted">{t('errors.network')}</p>;
  else if (appointments.length === 0) {
    body = <p className="portal-card-text muted">{t('portal.later.none')}</p>;
  } else {
    body = (
      <ul className="later-list">
        {appointments.map((item) => {
          const day = clinicDay(item.start);
          const unpaid = UNPAID.includes(item.status);
          const weekdayName = new Intl.DateTimeFormat(`${language}-CA`, {
            weekday: 'short',
            timeZone: 'UTC',
          }).format(new Date(`${day}T00:00:00Z`));
          return (
            <li key={item.id}>
              <span className="date-tile">
                <span className="visually-hidden">{formatShortDay(day, language)}</span>
                <small aria-hidden="true">{monthOf(day, language)}</small>
                <strong aria-hidden="true">{dayParts(day, language).number}</strong>
              </span>
              <span>
                <strong>
                  {capitalize(weekdayName)} · {formatTime(item.start, language)}
                </strong>
                <small className={unpaid ? 'later-unpaid' : 'later-status'}>
                  {unpaid
                    ? t('portal.later.deposit', {
                        amount: formatAmount(item.deposit_cents, language),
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
    <section className="portal-card pop" aria-labelledby="ensuite">
      <h2 className="portal-card-label" id="ensuite">
        {t('portal.later.title')}
      </h2>
      {body}
      <Link className="portal-card-link" to="/compte/rendez-vous">
        {t('portal.appointments.all')}
      </Link>
    </section>
  );
}

/** Les reçus arrivent avec le paiement en ligne : la carte l'annonce sans rien inventer. */
function LastReceipt() {
  const { t } = useTranslation();

  return (
    <section className="portal-card pop" aria-labelledby="dernier-recu">
      <h2 className="portal-card-label" id="dernier-recu">
        {t('portal.receipt.title')}
      </h2>
      <p className="receipt-amount">{t('portal.receipt.empty')}</p>
      <p className="portal-card-text muted">{t('portal.receipt.none')}</p>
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

/** Mois abrégé d'un jour AAAA-MM-JJ, pour la tuile de date. */
function monthOf(day, language) {
  return new Intl.DateTimeFormat(`${language}-CA`, { month: 'short', timeZone: 'UTC' }).format(
    new Date(`${day}T00:00:00Z`),
  );
}

/** « Extension du genou » se lit « Il reste : extension du genou. » */
function lowerFirst(text) {
  return text.charAt(0).toLowerCase() + text.slice(1);
}
