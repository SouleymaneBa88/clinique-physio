import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';

import { useLogSession, useProgram } from '../api/me.js';
import Icon from '../components/Icon.jsx';
import PatientArea from '../components/PatientArea.jsx';
import QueryState from '../components/QueryState.jsx';
import { clinicDay, clinicToday, formatDay } from '../dates.js';

/** Le programme d'exercices de la semaine : cocher chaque séance faite. */
export default function ProgramPage() {
  const { t } = useTranslation();

  return <PatientArea title={t('portal.program.title')}>{() => <ProgramContent />}</PatientArea>;
}

function ProgramContent() {
  const { t, i18n } = useTranslation();
  const program = useProgram();
  const log = useLogSession();
  const today = clinicToday();

  return (
    <QueryState query={program}>
      {(data) =>
        data ? (
          <>
            <p className="area-intro">
              {data.week > 0
                ? t('portal.program.week', {
                    week: data.week,
                    weeks: data.weeks,
                    therapist: data.therapist_name,
                  })
                : t('portal.program.starts', {
                    date: formatDay(data.start_date, i18n.language),
                    therapist: data.therapist_name,
                  })}
            </p>
            {log.isError && (
              <p className="alert" role="alert">
                {t('errors.network')}
              </p>
            )}
            <ul className="program-list">
              {data.items.map((item) => {
                const doneToday = item.last_done_at && clinicDay(item.last_done_at) === today;
                const name = item[`name_${i18n.language}`];
                return (
                  <li key={item.id} className={doneToday ? 'program-item done' : 'program-item'}>
                    <div>
                      <h2>{name}</h2>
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
                        disabled={log.isPending || data.week === 0}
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
          </>
        ) : (
          <div className="area-card">
            <p>{t('portal.exercises.none')}</p>
            <Link className="button button-dark" to="/compte">
              {t('nav.account')}
            </Link>
          </div>
        )
      }
    </QueryState>
  );
}
