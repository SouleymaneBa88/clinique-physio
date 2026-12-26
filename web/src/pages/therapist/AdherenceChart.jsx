/**
 * Graphique d'adhésion affiché dans le dossier du patient (PatientRecordPage, section Programmes).
 * Les semaines viennent de GET /therapist/patients/{id}/programs (champ adherence, calculé par
 * api/app/services/programs.py).
 */

import { useTranslation } from 'react-i18next';

import { addDays, clinicToday, formatDate } from '../../dates.js';

// Au-delà, un libellé de semaine sur quatre, plus la semaine en cours.
const LABEL_ALL = 12;

/**
 * Adhésion au programme (B-EXE-04) : par semaine, les séances faites devant les séances
 * prévues. Les semaines à venir restent en pointillé ; le tableau caché les lit à voix haute.
 */
export default function AdherenceChart({ weeks, today = clinicToday() }) {
  const { t, i18n } = useTranslation();
  const language = i18n.language;
  const rows = weeks.map((week) => ({
    ...week,
    current: week.start <= today && today < addDays(week.start, 7),
    upcoming: week.start > today,
  }));
  const highest = Math.max(1, ...rows.map((week) => Math.max(week.planned, week.done)));
  const pain = new Intl.NumberFormat(`${language}-CA`, { maximumFractionDigits: 1 });
  const currentWeek = rows.find((week) => week.current)?.week;

  return (
    <section className="adherence" aria-labelledby="adhesion">
      <h3 id="adhesion">{t('staff.adherence.title')}</h3>
      <p className="adherence-summary">{summary(rows, t)}</p>
      <div
        className="adherence-chart"
        role="img"
        aria-label={t('staff.adherence.chartLabel', { count: rows.length })}
        style={{ '--weeks': rows.length }}
      >
        {rows.map((week) => {
          // Les repères ne touchent jamais la semaine en cours, toujours nommée.
          const labelled =
            rows.length <= LABEL_ALL ||
            week.current ||
            (week.week % 4 === 1 && Math.abs(week.week - (currentWeek ?? -9)) > 1);
          const className = [
            'adherence-week',
            week.current && 'is-current',
            week.upcoming && 'is-upcoming',
          ]
            .filter(Boolean)
            .join(' ');
          return (
            <div
              key={week.week}
              className={className}
              title={[
                t('staff.adherence.tooltip', {
                  week: week.week,
                  done: week.done,
                  planned: week.planned,
                }),
                week.pain_average !== null &&
                  t('staff.adherence.painTooltip', { pain: pain.format(week.pain_average) }),
              ]
                .filter(Boolean)
                .join(' · ')}
            >
              <span className="adherence-value">{week.upcoming ? '' : week.done}</span>
              <span className="adherence-track">
                <span
                  className="adherence-planned"
                  style={{ height: `${(week.planned / highest) * 100}%` }}
                />
                {!week.upcoming && (
                  <span
                    className="adherence-done"
                    style={{ height: `${Math.max(2, (week.done / highest) * 100)}%` }}
                  />
                )}
              </span>
              <span className="adherence-label">
                {labelled ? t('staff.adherence.weekShort', { week: week.week }) : ''}
              </span>
            </div>
          );
        })}
      </div>
      <ul className="adherence-legend">
        <li className="is-done">{t('staff.adherence.done')}</li>
        <li className="is-planned">{t('staff.adherence.planned')}</li>
      </ul>
      <table className="visually-hidden">
        <caption>{t('staff.adherence.title')}</caption>
        <thead>
          <tr>
            <th scope="col">{t('staff.adherence.week')}</th>
            <th scope="col">{t('staff.adherence.done')}</th>
            <th scope="col">{t('staff.adherence.planned')}</th>
            <th scope="col">{t('staff.adherence.pain')}</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((week) => (
            <tr key={week.week}>
              <th scope="row">
                {t('staff.adherence.weekOf', {
                  week: week.week,
                  date: formatDate(week.start, language),
                })}
              </th>
              <td>{week.upcoming ? t('staff.adherence.upcoming') : week.done}</td>
              <td>{week.planned}</td>
              <td>{week.pain_average === null ? '—' : pain.format(week.pain_average)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

/** Une phrase : les semaines terminées, sinon la semaine en cours, sinon le début à venir. */
function summary(rows, t) {
  const finished = rows.filter((week) => !week.upcoming && !week.current);
  const current = rows.find((week) => week.current);
  if (finished.length > 0) {
    const done = finished.reduce((sum, week) => sum + week.done, 0);
    const planned = finished.reduce((sum, week) => sum + week.planned, 0);
    const text = t('staff.adherence.finished', {
      count: finished.length,
      done,
      planned,
      rate: planned ? Math.round((done / planned) * 100) : 0,
    });
    if (!current) return text;
    return `${text} ${t('staff.adherence.thisWeek', { done: current.done, planned: current.planned })}`;
  }
  if (current) {
    return t('staff.adherence.firstWeek', { done: current.done, planned: current.planned });
  }
  return t('staff.adherence.notStarted');
}
