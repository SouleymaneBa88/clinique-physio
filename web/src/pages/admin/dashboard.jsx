import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';

import Icon from '../../components/Icon.jsx';
import { ADMIN_HOME } from '../../auth/context.js';
import { clinicDay, formatTime } from '../../dates.js';

/**
 * Morceaux communs au tableau de bord, aux rapports et au journal d'audit : chiffres clés,
 * rendez-vous par semaine, occupation, alerte d'accès inhabituel et lignes du journal.
 */

const locale = (language) => `${language}-CA`;

export function formatRate(rate, language) {
  if (rate === null || rate === undefined) return '—';
  return new Intl.NumberFormat(locale(language), {
    style: 'percent',
    maximumFractionDigits: rate < 0.1 && rate > 0 ? 1 : 0,
  }).format(rate);
}

/** « 14 déc. » */
export function formatShortDate(day, language) {
  return new Intl.DateTimeFormat(locale(language), {
    day: 'numeric',
    month: 'short',
    timeZone: 'UTC',
  }).format(new Date(`${day}T00:00:00Z`));
}

/** « 14 décembre » */
export function formatLongDate(day, language) {
  return new Intl.DateTimeFormat(locale(language), {
    day: 'numeric',
    month: 'long',
    timeZone: 'UTC',
  }).format(new Date(`${day}T00:00:00Z`));
}

/** Les quatre chiffres clés de la période ; `compared` nomme la période précédente. */
export function Kpis({ report, compared }) {
  const { t, i18n } = useTranslation();
  const language = i18n.language;
  const change = report.appointments - report.previous_appointments;
  const taken = report.appointments + report.cancellations;
  const tiles = [
    {
      label: t('admin.dashboard.appointments'),
      value: report.appointments,
      detail: t(`admin.dashboard.change.${compared}`, {
        change: `${change > 0 ? '+' : change < 0 ? '−' : '±'}${Math.abs(change)}`,
      }),
      dark: true,
    },
    {
      label: t('admin.dashboard.occupation'),
      value: formatRate(report.occupation_rate, language),
      detail: t('admin.dashboard.occupationDetail'),
    },
    {
      label: t('admin.dashboard.lateCancellations'),
      value: formatRate(taken ? report.late_cancellations / taken : null, language),
      detail: t('admin.dashboard.lateDetail', { count: report.late_cancellations }),
    },
    {
      label: t('admin.dashboard.noShows'),
      value: formatRate(report.no_show_rate, language),
      detail: t('admin.dashboard.noShowDetail', { count: report.no_shows }),
    },
  ];
  return (
    <ul className="admin-kpis">
      {tiles.map((tile) => (
        <li key={tile.label} className={tile.dark ? 'admin-kpi admin-kpi-dark' : 'admin-kpi'}>
          <p>{tile.label}</p>
          <p className="admin-kpi-value">{tile.value}</p>
          <p>{tile.detail}</p>
        </li>
      ))}
    </ul>
  );
}

/** Barres des rendez-vous par semaine ; la semaine en cours est foncée. */
export function WeekChart({ weeks, current }) {
  const { t, i18n } = useTranslation();
  const highest = Math.max(1, ...weeks.map((week) => week.appointments));
  const values = weeks.map((week) => week.appointments);
  const summary = t('admin.dashboard.weeksSummary', {
    count: weeks.length,
    low: Math.min(...values),
    high: Math.max(...values),
  });

  return (
    <div
      className="admin-weeks"
      role="img"
      aria-label={summary}
      style={{ gridTemplateColumns: `repeat(${weeks.length}, minmax(0, 1fr))` }}
    >
      {weeks.map((week) => (
        <div key={week.week_start} className="admin-week">
          <span className="admin-week-value">{week.appointments}</span>
          <span
            className={week.week_start === current ? 'admin-bar admin-bar-current' : 'admin-bar'}
            style={{ height: `${Math.max(2, Math.round((week.appointments / highest) * 100))}%` }}
          />
          <span className="admin-week-label">
            {formatShortDate(week.week_start, i18n.language)}
          </span>
        </div>
      ))}
    </div>
  );
}

/** Occupation de chaque thérapeute : barre et pourcentage. */
export function Occupation({ therapists }) {
  const { t, i18n } = useTranslation();
  if (therapists.length === 0)
    return <p className="area-intro">{t('admin.dashboard.noTherapist')}</p>;
  return (
    <ul className="admin-occupation">
      {therapists.map((row) => {
        const name = `${row.first_name.charAt(0)}. ${row.last_name}`;
        const rate = row.rate ?? 0;
        return (
          <li key={row.therapist_id}>
            <span>{name}</span>
            <span className="admin-meter" aria-hidden="true">
              <span style={{ width: `${Math.round(rate * 100)}%` }} />
            </span>
            <span className="admin-meter-value">
              {row.rate === null ? (
                <span title={t('admin.dashboard.noAvailability')}>—</span>
              ) : (
                formatRate(row.rate, i18n.language)
              )}
            </span>
          </li>
        );
      })}
    </ul>
  );
}

/** Lien vers le journal, filtré sur la personne et le jour de l'alerte. */
export function examineLink(alert) {
  const day = clinicDay(alert.started_at);
  const query = new URLSearchParams({ actor_id: alert.actor_id, from: day, to: day });
  return `${ADMIN_HOME}/journal?${query}`;
}

/** Bandeau d'un accès inhabituel : qui, combien de dossiers, quand. */
export function UnusualAlert({ alert, onExamine }) {
  const { t, i18n } = useTranslation();
  const language = i18n.language;
  const minutes = Math.max(
    1,
    Math.round((new Date(alert.ended_at) - new Date(alert.started_at)) / 60_000),
  );
  const day = clinicDay(alert.started_at);
  return (
    <div className="admin-alert" role="alert">
      <Icon name="alert" size={22} />
      <p>
        <strong>{t('admin.audit.unusualTitle')}</strong>{' '}
        {t('admin.audit.unusualText', {
          email: alert.actor_email,
          count: alert.records,
          minutes,
          day: formatLongDate(day, language),
          start: formatTime(alert.started_at, language),
          end: formatTime(alert.ended_at, language),
        })}
      </p>
      {onExamine ? (
        <button type="button" className="admin-alert-button" onClick={() => onExamine(alert)}>
          {t('admin.audit.examine')}
        </button>
      ) : (
        <Link className="admin-alert-button" to={examineLink(alert)}>
          {t('admin.audit.examine')}
        </Link>
      )}
    </div>
  );
}

/** Nom lisible d'une action du journal ; le code brut si elle n'est pas traduite. */
export function useActionLabel() {
  const { t, i18n } = useTranslation();
  return (code) => {
    const key = `admin.audit.actionNames.${code}`;
    const label = i18n.exists(key) ? t(key, { returnObjects: true }) : null;
    return typeof label === 'string' ? label : code;
  };
}

/** Lignes du journal, les accès inhabituels sur fond orangé. */
export function AuditTable({ entries, withDate }) {
  const { t, i18n } = useTranslation();
  const language = i18n.language;
  const actionLabel = useActionLabel();
  return (
    <div className="staff-table-wrap admin-audit-wrap">
      <table className="staff-table admin-audit">
        <caption className="visually-hidden">{t('admin.audit.title')}</caption>
        <thead>
          <tr>
            <th scope="col">{t('admin.audit.time')}</th>
            <th scope="col">{t('admin.audit.user')}</th>
            <th scope="col">{t('admin.staff.role')}</th>
            <th scope="col">{t('admin.audit.action')}</th>
            <th scope="col">{t('admin.audit.patient')}</th>
            <th scope="col">{t('admin.audit.origin')}</th>
          </tr>
        </thead>
        <tbody>
          {entries.map((entry) => (
            <tr key={entry.id} className={entry.unusual ? 'admin-unusual' : undefined}>
              <td>
                {withDate && `${formatShortDate(clinicDay(entry.created_at), language)} · `}
                {formatTime(entry.created_at, language)}
                {entry.unusual && (
                  <span className="visually-hidden"> · {t('admin.audit.unusualTitle')}</span>
                )}
              </td>
              <td className="admin-audit-user">{entry.actor_email ?? t('admin.audit.system')}</td>
              <td>{entry.actor_role ? t(`roles.${entry.actor_role}`) : '—'}</td>
              <td>{actionLabel(entry.action)}</td>
              <td>
                {entry.patient_id ? (
                  <code title={entry.patient_id}>{entry.patient_id.slice(0, 8)}</code>
                ) : (
                  '—'
                )}
              </td>
              <td className="admin-audit-origin">
                {[entry.client_app && t(`admin.audit.apps.${entry.client_app}`), entry.ip]
                  .filter(Boolean)
                  .join(' · ') || '—'}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
