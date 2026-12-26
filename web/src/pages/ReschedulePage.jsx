/**
 * Report d'un rendez-vous par le patient (B-BKG-06). Adresse /compte/rendez-
 * vous/:appointmentId/reporter. Routes : GET /availability et POST /appointments/{id}/reschedule
 * (api/app/routers/appointments.py, services/patient_changes.py).
 */

import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link, useNavigate, useParams } from 'react-router-dom';

import { useSlots, useTherapists } from '../api/catalogue.js';
import { isId, useMyAppointment, useRescheduleAppointment } from '../api/me.js';
import { freeChange } from '../components/AppointmentChange.jsx';
import Icon from '../components/Icon.jsx';
import PatientArea from '../components/PatientArea.jsx';
import QueryState from '../components/QueryState.jsx';
import {
  addDays,
  capitalize,
  clinicDay,
  clinicToday,
  formatDay,
  formatTime,
  mondayOf,
} from '../dates.js';
import {
  BOOKING_DAYS,
  DayPicker,
  TimePicker,
  firstBookableDay,
  groupByDay,
} from './BookingPage.jsx';

/** Reporter un rendez-vous : même service, une autre plage libre, 24 h avant au plus tard. */
export default function ReschedulePage() {
  const { t } = useTranslation();
  return (
    <PatientArea title={t('portal.reschedule.title')} intro={t('portal.reschedule.intro')}>
      {() => <Reschedule />}
    </PatientArea>
  );
}

/**
 * Charge le rendez-vous ; s'il ne se change plus (moins de 24 h ou état final), le dit au lieu
 * d'offrir des plages.
 */
function Reschedule() {
  const { t } = useTranslation();
  const { appointmentId } = useParams();
  const query = useMyAppointment(appointmentId);
  const back = `/compte/rendez-vous/${appointmentId}`;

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
      {(appointment) =>
        appointment.can_change && freeChange(appointment) ? (
          <SlotChooser appointment={appointment} back={back} />
        ) : (
          <div className="area-card" role="alert">
            <p>{t('portal.reschedule.tooLate')}</p>
            <Link to={back}>{t('portal.reschedule.back')}</Link>
          </div>
        )
      }
    </QueryState>
  );
}

/**
 * Choix de la nouvelle plage : même service, thérapeute modifiable, semaine, jour et heure. Après
 * le report, retour au détail du rendez-vous.
 */
function SlotChooser({ appointment, back }) {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const language = i18n.language;
  const today = clinicToday();
  const firstDay = firstBookableDay(today);
  const lastDay = addDays(today, BOOKING_DAYS);
  const firstMonday = mondayOf(firstDay);
  const [monday, setMonday] = useState(() => mondayOf(clinicDay(appointment.start)));
  const [therapistId, setTherapistId] = useState(appointment.therapist_id);
  const [openDay, setOpenDay] = useState(null);
  const [chosen, setChosen] = useState(null);
  const therapists = useTherapists(appointment.service_id);
  const move = useRescheduleAppointment(appointment.id);

  const days = Array.from({ length: 7 }, (_, index) => addDays(monday, index));
  const from = days.find((day) => day >= firstDay) ?? monday;
  const to = days.at(-1) < lastDay ? days.at(-1) : lastDay;
  const slots = useSlots({ service: appointment.service_id, therapist: therapistId, from, to });
  const byDay = groupByDay(slots.data ?? []);
  const selectedDay = days.includes(openDay) ? openDay : days.find((day) => byDay[day]?.length);
  const therapistName = (id) => {
    const found = therapists.data?.find((therapist) => therapist.id === id);
    return found ? `${found.first_name} ${found.last_name}` : appointment.therapist_name;
  };

  function changeWeek(step) {
    setMonday(addDays(monday, step * 7));
    setOpenDay(null);
    setChosen(null);
  }

  function confirm() {
    move.mutate(
      { start: chosen.start, therapistId: chosen.therapist_id },
      {
        onSuccess: () => navigate(back, { state: { rescheduled: true } }),
        onError: (error) => {
          if (error.code === 'slot_unavailable') {
            setChosen(null);
            slots.refetch();
          }
        },
      },
    );
  }

  const current = `${capitalize(formatDay(clinicDay(appointment.start), language))}, ${formatTime(appointment.start, language)}`;

  return (
    <div className="booking-grid reschedule">
      <div className="booking-steps">
        <p className="area-card reschedule-current">
          <Icon name="calendar" size={18} />
          {t('portal.reschedule.current', {
            when: current,
            service: appointment[`service_name_${language}`],
            name: appointment.therapist_name,
          })}
        </p>

        <fieldset className="booking-card">
          <legend>{t('booking.therapist')}</legend>
          <div className="person-chips">
            {(therapists.data ?? []).map((therapist) => (
              <label key={therapist.id} className="person-chip">
                <input
                  type="radio"
                  name="therapist"
                  checked={therapistId === therapist.id}
                  onChange={() => {
                    setTherapistId(therapist.id);
                    setChosen(null);
                  }}
                />
                <span>
                  {therapist.first_name} {therapist.last_name}
                </span>
              </label>
            ))}
          </div>
        </fieldset>

        <section className="booking-card" aria-labelledby="nouvelle-heure">
          <div className="week-head">
            <h2 id="nouvelle-heure">{t('booking.when', { day: formatDay(monday, language) })}</h2>
            <div className="week-arrows">
              <button
                type="button"
                className="round-button"
                disabled={monday <= firstMonday}
                onClick={() => changeWeek(-1)}
                aria-label={t('booking.previousWeek')}
              >
                <Icon name="chevronLeft" />
              </button>
              <button
                type="button"
                className="round-button"
                disabled={addDays(monday, 7) > lastDay}
                onClick={() => changeWeek(1)}
                aria-label={t('booking.nextWeek')}
              >
                <Icon name="chevronRight" />
              </button>
            </div>
          </div>
          <DayPicker
            days={days}
            byDay={byDay}
            firstDay={firstDay}
            lastDay={lastDay}
            loading={slots.isPending}
            selected={selectedDay}
            onSelect={(day) => {
              setOpenDay(day);
              setChosen(null);
            }}
          />
          {slots.isError && (
            <div role="alert" className="inline-alert">
              <p>{t('errors.network')}</p>
              <button
                type="button"
                className="button button-outline"
                onClick={() => slots.refetch()}
              >
                {t('common.retry')}
              </button>
            </div>
          )}
          {slots.isSuccess && !selectedDay && <p className="empty">{t('booking.noneThisWeek')}</p>}
          {selectedDay && byDay[selectedDay] && (
            <TimePicker
              key={selectedDay}
              slots={byDay[selectedDay]}
              chosen={chosen?.start}
              onChoose={setChosen}
              day={selectedDay}
            />
          )}
        </section>
      </div>

      <aside className="booking-card reschedule-summary" aria-labelledby="nouveau-moment">
        <h2 id="nouveau-moment">{t('portal.reschedule.summary')}</h2>
        {chosen ? (
          <p className="reschedule-new">
            {capitalize(formatDay(clinicDay(chosen.start), language))},{' '}
            {formatTime(chosen.start, language)} · {therapistName(chosen.therapist_id)}
          </p>
        ) : (
          <p className="muted">{t('portal.reschedule.pick')}</p>
        )}
        <p className="small muted">{t('portal.reschedule.deposit')}</p>
        {move.error && (
          <p className="change-error" role="alert">
            <Icon name="alert" size={16} />
            {t([
              `portal.reschedule.errors.${move.error.code}`,
              `errors.${move.error.code ?? 'network'}`,
              'errors.unknown',
            ])}
          </p>
        )}
        <button
          type="button"
          className="button button-dark"
          disabled={!chosen || move.isPending}
          onClick={confirm}
        >
          {t('portal.reschedule.confirm')}
        </button>
        <Link className="button button-outline" to={back}>
          {t('portal.reschedule.cancel')}
        </Link>
      </aside>
    </div>
  );
}
