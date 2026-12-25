/**
 * Horaire du jour du thérapeute, adresse /espace-therapeute (page d'accueil de l'espace).
 * Route : GET /therapist/schedule?date= (api/app/routers/therapist.py, services/schedule.py).
 */

import { useTranslation } from 'react-i18next';
import { Link, useSearchParams } from 'react-router-dom';

import { useTherapistSchedule } from '../../api/therapist.js';
import { THERAPIST_HOME } from '../../auth/context.js';
import Icon from '../../components/Icon.jsx';
import QueryState from '../../components/QueryState.jsx';
import { StaffPage } from '../../components/TherapistArea.jsx';
import { addDays, capitalize, clinicToday, formatDay, formatTime } from '../../dates.js';

const DAY = /^\d{4}-\d{2}-\d{2}$/;

/** Ses rendez-vous d'une journée, du premier au dernier. Le jour est dans l'adresse. */
export default function SchedulePage() {
  const { t, i18n } = useTranslation();
  const [params] = useSearchParams();
  const today = clinicToday();
  const asked = params.get('date');
  const day = asked && DAY.test(asked) ? asked : today;
  const schedule = useTherapistSchedule(day);
  const link = (target) => (target === today ? THERAPIST_HOME : `${THERAPIST_HOME}?date=${target}`);

  return (
    <StaffPage
      title={t('staff.schedule.title')}
      intro={`${capitalize(formatDay(day, i18n.language))} · ${t('staff.schedule.timezone')}`}
      aside={
        <nav className="staff-day-nav" aria-label={t('staff.schedule.days')}>
          <Link className="button button-outline" to={link(addDays(day, -1))}>
            <Icon name="chevronLeft" size={16} />
            {t('staff.schedule.previous')}
          </Link>
          {day !== today && (
            <Link className="button button-outline" to={link(today)}>
              {t('staff.schedule.today')}
            </Link>
          )}
          <Link className="button button-outline" to={link(addDays(day, 1))}>
            {t('staff.schedule.next')}
            <Icon name="chevronRight" size={16} />
          </Link>
        </nav>
      }
    >
      <QueryState query={schedule}>
        {(appointments) =>
          appointments.length === 0 ? (
            <p className="area-card">{t('staff.schedule.empty')}</p>
          ) : (
            <ol className="staff-list">
              {appointments.map((item) => (
                <li key={item.id} className="staff-row">
                  <p className="staff-time">
                    {formatTime(item.start, i18n.language)}
                    <small>{formatTime(item.end, i18n.language)}</small>
                  </p>
                  <div className="staff-row-text">
                    <Link to={`${THERAPIST_HOME}/patients/${item.patient_id}`}>
                      {item.patient_name}
                    </Link>
                    <small>
                      {item[`service_name_${i18n.language}`]}
                      {item.room && ` · ${t('staff.schedule.room', { room: item.room })}`}
                    </small>
                  </div>
                  <p className={`status-badge status-${item.status}`}>
                    {capitalize(t(`portal.status.${item.status}`, item.status))}
                  </p>
                  <Link
                    className="button button-outline staff-open"
                    to={`${THERAPIST_HOME}/patients/${item.patient_id}/rendez-vous/${item.id}`}
                    aria-label={t('staff.schedule.openLabel', { name: item.patient_name })}
                  >
                    {t('staff.schedule.open')}
                  </Link>
                </li>
              ))}
            </ol>
          )
        }
      </QueryState>
    </StaffPage>
  );
}
