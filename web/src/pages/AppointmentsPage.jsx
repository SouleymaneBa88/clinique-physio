/**
 * Mes rendez-vous (B-BKG-05, B-BKG-06, B-BKG-10). Adresses /compte/rendez-vous et /compte/rendez-
 * vous/:appointmentId. Routes : GET /me/appointments, /me/appointments/{id} et
 * /me/receipts/{id}.pdf (api/app/routers/me.py, services/appointments.py et receipts.py), via
 * api/me.js.
 */

import { useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link, useLocation, useParams } from 'react-router-dom';

import { downloadReceipt, isId, useMyAppointment, useMyAppointments } from '../api/me.js';
import { appointmentIcs, downloadIcs } from '../calendar.js';
import { CLINIC } from '../clinic.js';
import AppointmentChange, { CancelledNotice } from '../components/AppointmentChange.jsx';
import Icon from '../components/Icon.jsx';
import PatientArea from '../components/PatientArea.jsx';
import QueryState from '../components/QueryState.jsx';
import {
  capitalize,
  clinicDay,
  clinicToday,
  dayParts,
  formatAmount,
  formatDay,
  formatShortDay,
  formatTime,
} from '../dates.js';

/** Tous ses rendez-vous : à venir, puis passés. */
export default function AppointmentsPage() {
  const { t } = useTranslation();
  const cancelled = useLocation().state?.cancelled;

  return (
    <PatientArea title={t('portal.appointments.title')}>
      {() => (
        <>
          {cancelled && <CancelledNotice cancelled={cancelled} />}
          <AppointmentList period="upcoming" />
          <AppointmentList period="past" />
        </>
      )}
    </PatientArea>
  );
}

/**
 * Une liste (« à venir » ou « passés ») : date, heure, service, thérapeute et état ; chaque ligne
 * ouvre le détail.
 */
function AppointmentList({ period }) {
  const { t, i18n } = useTranslation();
  const query = useMyAppointments(period, 50);
  const id = `liste-${period}`;

  return (
    <section className="area-card" aria-labelledby={id}>
      <h2 id={id}>{t(`portal.appointments.${period}`)}</h2>
      <QueryState query={query}>
        {(items) =>
          items.length === 0 ? (
            <p className="muted">{t(`portal.appointments.${period}None`)}</p>
          ) : (
            <ul className="appointment-list">
              {items.map((item) => {
                const day = clinicDay(item.start);
                return (
                  <li key={item.id}>
                    <Link to={`/compte/rendez-vous/${item.id}`}>
                      <span className="date-tile" aria-hidden="true">
                        <small>{monthOf(day, i18n.language)}</small>
                        <strong>{dayParts(day, i18n.language).number}</strong>
                      </span>
                      <span className="appointment-text">
                        <strong>
                          {capitalize(formatShortDay(day, i18n.language))} ·{' '}
                          {formatTime(item.start, i18n.language)}
                        </strong>
                        <small>
                          {item[`service_name_${i18n.language}`]} · {item.therapist_name}
                        </small>
                      </span>
                      <span className={`status-badge status-${item.status}`}>
                        {capitalize(t(`portal.status.${item.status}`, item.status))}
                      </span>
                      <Icon name="chevronRight" size={18} />
                    </Link>
                  </li>
                );
              })}
            </ul>
          )
        }
      </QueryState>
    </section>
  );
}

/** Un rendez-vous en détail : quand, avec qui, combien, et quoi faire. */
export function AppointmentPage() {
  const { t } = useTranslation();
  return (
    <PatientArea title={t('portal.appointments.detail')}>{() => <AppointmentDetail />}</PatientArea>
  );
}

/**
 * Contenu du détail : identifiant vérifié avant l'appel, 404 traduit, puis l'état, le dépôt, le
 * reçu et le bouton « Reporter ou annuler » (AppointmentChange).
 */
function AppointmentDetail() {
  const { t, i18n } = useTranslation();
  const { appointmentId } = useParams();
  const query = useMyAppointment(appointmentId);
  const language = i18n.language;
  const rescheduled = useLocation().state?.rescheduled;
  const [changing, setChanging] = useState(false);
  const toggle = useRef(null);

  if (!isId(appointmentId) || query.error?.status === 404) {
    return (
      <div className="area-card" role="alert">
        <p>{t('portal.appointments.notFound')}</p>
        <Link to="/compte/rendez-vous">{t('portal.appointments.back')}</Link>
      </div>
    );
  }
  return (
    <QueryState query={query}>
      {(item) => {
        const service = item[`service_name_${language}`];
        const day = clinicDay(item.start);
        const upcoming = day >= clinicToday();
        return (
          <div className="area-card appointment-detail">
            {rescheduled && (
              <p className="cancel-result" role="status">
                <Icon name="check" size={18} />
                {t('portal.reschedule.done')}
              </p>
            )}
            <p className={`status-badge status-${item.status}`}>
              {capitalize(t(`portal.status.${item.status}`, item.status))}
            </p>
            <p className="appointment-when">
              {capitalize(formatDay(day, language))}, {formatTime(item.start, language)} –{' '}
              {formatTime(item.end, language)}
            </p>
            <dl className="details">
              <dt>{t('portal.appointments.service')}</dt>
              <dd>{service}</dd>
              <dt>{t('portal.appointments.therapist')}</dt>
              <dd>{item.therapist_name}</dd>
              <dt>{t('portal.appointments.place')}</dt>
              <dd>
                {CLINIC.street}, {CLINIC.city}
              </dd>
              <dt>{t('portal.appointments.price')}</dt>
              <dd>{formatAmount(item.price_cents, language)}</dd>
              <dt>{t('portal.appointments.deposit')}</dt>
              <dd>{formatAmount(item.deposit_cents, language)}</dd>
            </dl>
            {upcoming && item.status === 'confirmed' && (
              <div className="appointment-actions">
                <a
                  className="button button-dark"
                  href={CLINIC.directions}
                  target="_blank"
                  rel="noreferrer"
                >
                  <Icon name="pin" size={18} />
                  {t('portal.next.directions')}
                  <span className="visually-hidden"> {t('common.newTab')}</span>
                </a>
                <button
                  type="button"
                  className="button button-outline"
                  onClick={() =>
                    downloadIcs(
                      appointmentIcs({
                        id: item.id,
                        start: item.start,
                        end: item.end,
                        summary: `${service} · ${t('clinic.name')}`,
                        description: `${service} · ${item.therapist_name}`,
                      }),
                      'rendez-vous-clinique.ics',
                    )
                  }
                >
                  <Icon name="calendar" size={18} />
                  {t('portal.next.calendar')}
                </button>
                <button
                  ref={toggle}
                  type="button"
                  className="button button-outline"
                  aria-expanded={changing}
                  aria-controls="changer"
                  onClick={() => setChanging(!changing)}
                >
                  <Icon name="repeat" size={18} />
                  {t('portal.next.change')}
                </button>
              </div>
            )}
            {item.receipt_available && <ReceiptButton id={item.id} />}
            {changing && (
              <AppointmentChange
                id="changer"
                appointment={item}
                onKeep={() => {
                  setChanging(false);
                  toggle.current?.focus();
                }}
              />
            )}
            <p className="muted small">{t('portal.appointments.rule')}</p>
          </div>
        );
      }}
    </QueryState>
  );
}

/** Le reçu officiel, pour l'assurance : un fichier PDF demandé à l'API au moment du clic. */
function ReceiptButton({ id }) {
  const { t } = useTranslation();
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState(null);

  async function download() {
    setBusy(true);
    setProblem(null);
    try {
      await downloadReceipt(id);
    } catch (error) {
      setProblem(error);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="appointment-receipt">
      <div>
        <strong>{t('portal.receipt.title')}</strong>
        <p className="muted small">{t('portal.receipt.intro')}</p>
      </div>
      <button type="button" className="button button-dark" onClick={download} disabled={busy}>
        <Icon name="download" size={18} />
        {busy ? t('portal.receipt.busy') : t('portal.receipt.download')}
      </button>
      {problem && (
        <p role="alert">{t(`portal.receipt.errors.${problem.code}`, t('portal.receipt.failed'))}</p>
      )}
    </div>
  );
}

/** Mois abrégé d'un jour AAAA-MM-JJ, pour la tuile de date (« janv. »). */
function monthOf(day, language) {
  return new Intl.DateTimeFormat(`${language}-CA`, { month: 'short', timeZone: 'UTC' }).format(
    new Date(`${day}T00:00:00Z`),
  );
}
