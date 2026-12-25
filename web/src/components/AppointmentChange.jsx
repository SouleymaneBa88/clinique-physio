/**
 * Report et annulation d'un rendez-vous par le patient (B-BKG-05, B-BKG-06). Route : POST
 * /appointments/{id}/cancel via api/me.js (api/app/routers/appointments.py,
 * services/patient_changes.py) ; le report passe par pages/ReschedulePage.jsx. Utilisé par PortalPage
 * et AppointmentsPage.
 */

import { useEffect, useRef } from 'react';
import { useTranslation } from 'react-i18next';
import { Link, useNavigate } from 'react-router-dom';

import { useCancelAppointment } from '../api/me.js';
import { CLINIC } from '../clinic.js';
import { clinicDay, formatAmount, formatDay, formatTime } from '../dates.js';
import Icon from './Icon.jsx';

/** Jusqu'à quand le report et l'annulation sont sans frais : 24 h avant, selon l'API. */
export function freeChange(appointment, now = Date.now()) {
  return now < new Date(appointment.free_change_until).getTime();
}

/**
 * « Reporter ou annuler » (maquette Portail) : la règle des 24 h dite avant toute décision,
 * puis garder, reporter ou annuler quand même. Le résultat s'affiche sur « Mes rendez-vous ».
 */
export default function AppointmentChange({ appointment, onKeep, id = 'reporter' }) {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const cancel = useCancelAppointment();
  const language = i18n.language;
  const keep = useRef(null);
  const early = freeChange(appointment);
  const paid = appointment.deposit_paid_cents > 0;
  const amount = formatAmount(appointment.deposit_paid_cents, language);
  const deadline = appointment.free_change_until;
  const when = `${formatDay(clinicDay(deadline), language)}, ${formatTime(deadline, language)}`;

  useEffect(() => {
    keep.current?.focus();
  }, []);

  let message;
  if (!appointment.can_change) message = t('portal.change.notChangeable');
  else if (early)
    message = t(paid ? 'portal.change.early' : 'portal.change.earlyUnpaid', {
      amount,
      deadline: when,
    });
  else message = t(paid ? 'portal.change.late' : 'portal.change.lateUnpaid', { amount });

  function cancelAnyway() {
    cancel.mutate(appointment.id, {
      onSuccess: (result) =>
        navigate('/compte/rendez-vous', {
          state: {
            cancelled: {
              deposit: result.deposit,
              amount: result.refund_cents || appointment.deposit_paid_cents,
            },
          },
        }),
    });
  }

  return (
    <div id={id} className="change-notice" role="group" aria-labelledby={`${id}-regle`}>
      <p id={`${id}-regle`}>
        <strong>{message}</strong>
        {!early && appointment.can_change && <> {t('portal.change.byPhone')}</>}
      </p>
      {cancel.error && <CancelError error={cancel.error} />}
      <div className="change-actions">
        <button ref={keep} type="button" className="next-pill light" onClick={onKeep}>
          {t('portal.change.keep')}
        </button>
        {appointment.can_change && early && (
          <Link className="next-pill" to={`/compte/rendez-vous/${appointment.id}/reporter`}>
            {t('portal.change.reschedule')}
          </Link>
        )}
        {appointment.can_change && (
          <button
            type="button"
            className="next-pill danger"
            disabled={cancel.isPending}
            onClick={cancelAnyway}
          >
            {t('portal.change.cancel')}
          </button>
        )}
        {!early && (
          <a className="next-pill" href={CLINIC.phoneHref}>
            {t('portal.change.call', { phone: CLINIC.phone })}
          </a>
        )}
      </div>
    </div>
  );
}

/** Refus de l'annulation : le code de l'API traduit, sinon « réseau » ou « inconnu ». */
function CancelError({ error }) {
  const { t } = useTranslation();
  const code = error.code ?? (error.status ? 'unknown' : 'network');
  return (
    <p className="change-error" role="alert">
      <Icon name="alert" size={16} />
      {t([`portal.change.errors.${code}`, `errors.${code}`, 'errors.unknown'])}
    </p>
  );
}

/** Après une annulation : ce que devient le dépôt, en tête de « Mes rendez-vous ». */
export function CancelledNotice({ cancelled }) {
  const { t, i18n } = useTranslation();
  const amount = formatAmount(cancelled.amount, i18n.language);
  return (
    <p className="cancel-result" role="status">
      <Icon name="check" size={18} />
      {t(`portal.change.done.${cancelled.deposit}`, { amount })}
    </p>
  );
}
