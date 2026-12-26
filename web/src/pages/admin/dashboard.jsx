import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';

import { ADMIN_HOME } from '../../auth/context.js';
import Icon from '../../components/Icon.jsx';
import { addDays, clinicDay, clinicToday, formatTime } from '../../dates.js';
import { Problem } from './shared.jsx';

/**
 * Morceaux communs au tableau de bord, aux rapports et au journal d'audit (B-ADM-02, B-ADM-03) :
 * chiffres clés, semaines, occupation, alerte, lignes du journal, périodes et filtres.
 */

/** Code de langue des formats Intl (« fr-CA », « en-CA »). */
const locale = (language) => `${language}-CA`;
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/** Taux (0 à 1) en pourcentage ; une décimale sous 10 %, « — » sans valeur. */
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

/** « accueil-02 » pour accueil-02@example.com : le nom court de la maquette. */
export const shortName = (email) => email.split('@')[0];

/** Carte en verre dépoli, titre et contenu. */
export function GlassCard({ id, title, intro, aside, className = '', children }) {
  return (
    <section className={`glass-card ${className}`} aria-labelledby={id}>
      <div className="glass-card-head">
        <div>
          <h2 id={id}>{title}</h2>
          {intro && <p>{intro}</p>}
        </div>
        {aside}
      </div>
      {children}
    </section>
  );
}

/** Forme grise pendant la lecture, message et « Réessayer » en cas d'échec. */
export function Loadable({ query, height = 160, children }) {
  const { t } = useTranslation();
  if (query.isPending) {
    return <div className="glass-skeleton" style={{ height }} aria-busy="true" />;
  }
  if (query.isError && !query.data) {
    return (
      <div>
        <Problem problem={query.error} />
        <button type="button" className="button button-outline" onClick={() => query.refetch()}>
          {t('common.retry')}
        </button>
      </div>
    );
  }
  return children(query.data);
}

/** Écart signé pour un chiffre clé : « +3 », « −2 » ou « ±0 ». */
function signed(change) {
  if (change > 0) return `+${change}`;
  if (change < 0) return `−${Math.abs(change)}`;
  return '±0';
}

/** Les quatre chiffres clés ; `compared` nomme la période précédente. */
export function Kpis({ report, compared }) {
  const { t, i18n } = useTranslation();
  const language = i18n.language;
  const change = report.appointments - report.previous_appointments;
  const taken = report.appointments + report.cancellations;
  const tiles = [
    {
      key: 'appointments',
      label: t('admin.dashboard.appointments'),
      value: new Intl.NumberFormat(locale(language)).format(report.appointments),
      detail: t(`admin.dashboard.change.${compared}`, { change: signed(change) }),
    },
    {
      key: 'occupation',
      label: t('admin.dashboard.occupation'),
      value: formatRate(report.occupation_rate, language),
      detail: t('admin.dashboard.occupationDetail'),
    },
    {
      key: 'late',
      label: t('admin.dashboard.lateCancellations'),
      value: formatRate(taken ? report.late_cancellations / taken : null, language),
      detail: t('admin.dashboard.lateDetail', { count: report.late_cancellations }),
    },
    {
      key: 'noShows',
      label: t('admin.dashboard.noShows'),
      value: formatRate(report.no_show_rate, language),
      detail: t('admin.dashboard.noShowDetail', { count: report.no_shows }),
    },
  ];
  return (
    <ul className="admin-kpis">
      {tiles.map((tile) => (
        <li key={tile.key} className={`admin-kpi admin-kpi-${tile.key}`}>
          <p className="admin-kpi-label">{tile.label}</p>
          <p className="admin-kpi-value">{tile.value}</p>
          <p className="admin-kpi-detail">{tile.detail}</p>
        </li>
      ))}
    </ul>
  );
}

/** Quatre cases grises pendant la lecture des chiffres clés. */
export function KpisSkeleton() {
  return (
    <ul className="admin-kpis" aria-busy="true">
      {[0, 1, 2, 3].map((n) => (
        <li key={n} className="admin-kpi glass-skeleton" />
      ))}
    </ul>
  );
}

/** Au-delà de 13 semaines (un trimestre), les barres seraient trop étroites : on passe au mois. */
export const MAX_WEEK_BARS = 13;

/** Vrai quand la période compte trop de semaines pour une barre chacune. */
export function byMonth(weeks) {
  return weeks.length > MAX_WEEK_BARS;
}

/**
 * Barres du graphique : une par semaine, ou une par mois sur une longue période. Une semaine
 * compte dans le mois de son jeudi, comme les semaines ISO : celle du 29 décembre au 4 janvier
 * va en janvier, et aucun mois n'apparaît pour quelques jours seulement.
 */
export function chartBars(weeks, current, language) {
  if (!byMonth(weeks)) {
    return withMinorLabels(
      weeks.map((week) => {
        const day = formatShortDate(week.week_start, language);
        return {
          key: week.week_start,
          day,
          year: null,
          label: day,
          appointments: week.appointments,
          current: week.week_start === current,
        };
      }),
    );
  }
  const months = new Map();
  for (const week of weeks) {
    const month = addDays(week.week_start, 3).slice(0, 7);
    const bar = months.get(month) ?? { key: month, appointments: 0, current: false };
    bar.appointments += week.appointments;
    bar.current ||= week.week_start === current;
    months.set(month, bar);
  }
  const bars = [...months.values()];
  // Sur deux années, l'année s'écrit sous la première barre et sous janvier, pas sous chaque mois :
  // les libellés restent courts et tiennent dans leur colonne.
  const years = new Set(bars.map((bar) => bar.key.slice(0, 4)));
  const month = new Intl.DateTimeFormat(locale(language), { month: 'short', timeZone: 'UTC' });
  const full = new Intl.DateTimeFormat(locale(language), {
    month: 'long',
    year: 'numeric',
    timeZone: 'UTC',
  });
  return withMinorLabels(
    bars.map((bar, index) => {
      const middle = new Date(`${bar.key}-15T00:00:00Z`);
      const marked = years.size > 1 && (index === 0 || bar.key.endsWith('-01'));
      return {
        ...bar,
        day: month.format(middle),
        year: marked ? bar.key.slice(0, 4) : null,
        label: full.format(middle),
      };
    }),
  );
}

/**
 * Quand le graphique est étroit, un libellé sur deux s'efface (`minor`). Restent toujours la
 * dernière barre, la plus récente, et celles qui portent l'année ; leurs voisines s'effacent.
 */
function withMinorLabels(bars) {
  const kept = new Set([bars.length - 1]);
  bars.forEach((bar, index) => bar.year && kept.add(index));
  for (let index = bars.length - 1; index >= 0; index -= 1) {
    if (!kept.has(index - 1) && !kept.has(index + 1)) kept.add(index);
  }
  return bars.map((bar, index) => ({ ...bar, minor: !kept.has(index) }));
}

/** Rendez-vous par semaine, ou par mois sur une longue période ; la période en cours en foncé. */
export function WeekChart({ weeks, current }) {
  const { t, i18n } = useTranslation();
  const monthly = byMonth(weeks);
  const bars = chartBars(weeks, current, i18n.language);
  const values = bars.map((bar) => bar.appointments);
  const highest = Math.max(1, ...values);
  const summary = t(monthly ? 'admin.dashboard.monthsSummary' : 'admin.dashboard.weeksSummary', {
    count: bars.length,
    low: Math.min(...values),
    high: Math.max(...values),
  });

  // L'enveloppe mesure la largeur du graphique : les règles @container s'y réfèrent.
  return (
    <div className="admin-chart">
      <div
        className={bars.length > 8 ? 'admin-weeks is-dense' : 'admin-weeks'}
        role="img"
        aria-label={summary}
        style={{ '--weeks': bars.length }}
      >
        {bars.map((bar) => (
          <div
            key={bar.key}
            className={bar.current ? 'admin-week is-current' : 'admin-week'}
            title={t(monthly ? 'admin.dashboard.monthTooltip' : 'admin.dashboard.weekTooltip', {
              count: bar.appointments,
              day: bar.label,
            })}
          >
            <span className="admin-week-value">{bar.appointments}</span>
            <span className="admin-bar-track">
              <span
                className="admin-bar"
                style={{ height: `${Math.max(3, (bar.appointments / highest) * 100)}%` }}
              />
            </span>
            <span className={bar.minor ? 'admin-week-label is-minor' : 'admin-week-label'}>
              {bar.day}
              {bar.year && <small>{bar.year}</small>}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}

/** Occupation de chaque thérapeute, du plus occupé au moins occupé ; `hours` ajoute les heures. */
export function Occupation({ therapists, hours }) {
  const { t, i18n } = useTranslation();
  if (therapists.length === 0)
    return <p className="glass-empty">{t('admin.dashboard.noTherapist')}</p>;
  const sorted = [...therapists].sort((a, b) => (b.rate ?? -1) - (a.rate ?? -1));
  return (
    <ul className={hours ? 'admin-occupation admin-occupation-hours' : 'admin-occupation'}>
      {sorted.map((row) => (
        <li key={row.therapist_id} title={`${row.first_name} ${row.last_name}`}>
          <span className="admin-occupation-name">
            {row.first_name.charAt(0)}. {row.last_name}
          </span>
          <span className="admin-meter" aria-hidden="true">
            <span style={{ width: `${Math.round((row.rate ?? 0) * 100)}%` }} />
          </span>
          <span className="admin-meter-value">
            {row.rate === null ? (
              <abbr title={t('admin.dashboard.noAvailability')}>—</abbr>
            ) : (
              formatRate(row.rate, i18n.language)
            )}
          </span>
          {hours && (
            <span className="admin-occupation-detail">
              {t('admin.reports.hoursOf', {
                booked: hours(row.booked_minutes),
                offered: hours(row.offered_minutes),
              })}
            </span>
          )}
        </li>
      ))}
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
  const when =
    day === clinicToday()
      ? t('admin.audit.today')
      : t('admin.audit.onDay', { day: formatLongDate(day, language) });
  return (
    <div className="admin-alert" role="alert">
      <Icon name="warning" size={22} />
      <p>
        <strong>{t('admin.audit.unusualTitle')}</strong>{' '}
        {t('admin.audit.unusualText', {
          name: shortName(alert.actor_email),
          count: alert.records,
          minutes,
          when,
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

/** Lignes du journal ; un accès inhabituel est teinté. Sur mobile, chaque ligne devient une fiche. */
export function AuditTable({ entries, withDate }) {
  const { t, i18n } = useTranslation();
  const language = i18n.language;
  const actionLabel = useActionLabel();
  const columns = {
    time: t('admin.audit.time'),
    user: t('admin.audit.user'),
    role: t('admin.staff.role'),
    action: t('admin.audit.action'),
    patient: t('admin.audit.patient'),
    origin: t('admin.audit.origin'),
  };
  return (
    <div className="admin-audit-scroll">
      <table className="admin-audit">
        <caption className="visually-hidden">{t('admin.audit.title')}</caption>
        <thead>
          <tr>
            {Object.entries(columns).map(([key, label]) => (
              <th key={key} scope="col">
                {label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {entries.map((entry) => (
            <tr key={entry.id} className={entry.unusual ? 'admin-unusual' : undefined}>
              <td data-label={columns.time} className="admin-audit-time">
                {withDate && clinicDay(entry.created_at) !== clinicToday() && (
                  <>{formatShortDate(clinicDay(entry.created_at), language)}, </>
                )}
                {formatTime(entry.created_at, language)}
                {entry.unusual && (
                  <span className="visually-hidden"> ({t('admin.audit.unusualRow')})</span>
                )}
              </td>
              <td data-label={columns.user} className="admin-audit-user">
                {entry.actor_email ? (
                  <span title={entry.actor_email}>{shortName(entry.actor_email)}</span>
                ) : (
                  t('admin.audit.system')
                )}
              </td>
              <td data-label={columns.role} className="admin-audit-role">
                {entry.actor_role ? t(`roles.${entry.actor_role}`) : '—'}
              </td>
              <td data-label={columns.action} className="admin-audit-action">
                {actionLabel(entry.action)}
              </td>
              <td
                data-label={columns.patient}
                className={entry.patient_id ? 'admin-audit-record' : 'admin-audit-none'}
              >
                {entry.patient_id ? (
                  <span className="admin-audit-patient" title={entry.patient_id}>
                    {entry.patient_id.slice(0, 8)}
                  </span>
                ) : (
                  '—'
                )}
              </td>
              <td data-label={columns.origin} className="admin-audit-origin">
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

/** Période en un clic, ou deux dates au choix. `presets` : [{ key, from, to }]. */
export function PeriodPicker({ presets, value, onChange, labelKey }) {
  const { t } = useTranslation();
  const match = presets.find((preset) => preset.from === value.from && preset.to === value.to);
  const [custom, setCustom] = useState(!match);
  const [draft, setDraft] = useState(value);
  const [problem, setProblem] = useState(null);

  function change(key, day) {
    const next = { ...draft, [key]: day };
    setDraft(next);
    if (!next.from || !next.to) return;
    if (next.to < next.from) return setProblem('admin.reports.badPeriod');
    setProblem(null);
    onChange(next);
  }

  return (
    <div className="period-picker">
      <div className="segmented" role="group" aria-label={t('admin.reports.periodLabel')}>
        {presets.map((preset) => (
          <button
            key={preset.key}
            type="button"
            aria-pressed={!custom && match?.key === preset.key}
            onClick={() => {
              setCustom(false);
              setProblem(null);
              setDraft(preset);
              onChange({ from: preset.from, to: preset.to });
            }}
          >
            {t(`${labelKey}.${preset.key}`)}
          </button>
        ))}
        <button type="button" aria-pressed={custom} onClick={() => setCustom(true)}>
          {t('admin.reports.presets.custom')}
        </button>
      </div>
      {custom && (
        <div className="period-dates">
          <label>
            <span>{t('admin.reports.from')}</span>
            <input
              type="date"
              value={draft.from}
              onChange={(e) => change('from', e.target.value)}
            />
          </label>
          <label>
            <span>{t('admin.reports.to')}</span>
            <input type="date" value={draft.to} onChange={(e) => change('to', e.target.value)} />
          </label>
        </div>
      )}
      <Problem problem={problem} />
    </div>
  );
}

/** Périodes du journal, du jour même aux 90 derniers jours. */
export function auditPresets(today = clinicToday()) {
  return [
    { key: 'today', from: today, to: today },
    { key: 'week', from: addDays(today, -6), to: today },
    { key: 'month', from: addDays(today, -29), to: today },
    { key: 'quarter', from: addDays(today, -89), to: today },
  ];
}

/**
 * Filtres du journal en pastilles, comme sur la maquette : personne, dossier patient, action
 * et période. Chaque choix s'applique aussitôt ; une pastille remplie est un filtre actif.
 */
export function AuditFilters({ filters, onChange, staff = [], actions = [] }) {
  const { t, i18n } = useTranslation();
  const actionLabel = useActionLabel();
  const [patient, setPatient] = useState(filters.patient_id ?? '');
  const [problem, setProblem] = useState(null);
  const presets = auditPresets();
  const period = presets.find((p) => p.from === filters.from && p.to === filters.to);
  const set = (key, value) => onChange({ ...filters, [key]: value || undefined });

  function searchPatient() {
    const value = patient.trim();
    if (value && !UUID.test(value)) return setProblem('admin.audit.badPatient');
    setProblem(null);
    set('patient_id', value);
  }

  return (
    <div className="filter-pills">
      <label className={filters.actor_id ? 'filter-pill is-set' : 'filter-pill'}>
        <span className="visually-hidden">{t('admin.audit.user')}</span>
        <select value={filters.actor_id ?? ''} onChange={(e) => set('actor_id', e.target.value)}>
          <option value="">{t('admin.audit.user')}</option>
          {staff.map((member) => (
            <option key={member.id} value={member.id}>
              {member.email}
            </option>
          ))}
        </select>
        <Icon name="chevronDown" size={14} />
      </label>
      <div
        className={
          filters.patient_id
            ? 'filter-pill filter-pill-search is-set'
            : 'filter-pill filter-pill-search'
        }
      >
        <label htmlFor="filtre-patient" className="visually-hidden">
          {t('admin.audit.patientId')}
        </label>
        <input
          id="filtre-patient"
          type="search"
          spellCheck={false}
          placeholder={t('admin.audit.patient')}
          value={patient}
          aria-invalid={problem ? true : undefined}
          onChange={(e) => {
            setPatient(e.target.value);
            if (!e.target.value && filters.patient_id) set('patient_id', '');
          }}
          onKeyDown={(e) => e.key === 'Enter' && searchPatient()}
        />
        <button type="button" onClick={searchPatient} aria-label={t('admin.audit.searchPatient')}>
          <Icon name="search" size={15} />
        </button>
      </div>
      <label className={filters.action ? 'filter-pill is-set' : 'filter-pill'}>
        <span className="visually-hidden">{t('admin.audit.action')}</span>
        <select value={filters.action ?? ''} onChange={(e) => set('action', e.target.value)}>
          <option value="">{t('admin.audit.action')}</option>
          {actions.map((code) => (
            <option key={code} value={code}>
              {actionLabel(code)}
            </option>
          ))}
        </select>
        <Icon name="chevronDown" size={14} />
      </label>
      <label className="filter-pill">
        <span className="visually-hidden">{t('admin.reports.periodLabel')}</span>
        <select
          value={period?.key ?? 'custom'}
          onChange={(e) => {
            const preset = presets.find((p) => p.key === e.target.value);
            if (preset) onChange({ ...filters, from: preset.from, to: preset.to });
          }}
        >
          {presets.map((preset) => (
            <option key={preset.key} value={preset.key}>
              {t(`admin.audit.presets.${preset.key}`)}
            </option>
          ))}
          {!period && (
            <option value="custom">
              {t('admin.audit.customPeriod', {
                from: formatShortDate(filters.from, i18n.language),
                to: formatShortDate(filters.to, i18n.language),
              })}
            </option>
          )}
        </select>
        <Icon name="chevronDown" size={14} />
      </label>
      {problem && (
        <div className="filter-pills-problem">
          <Problem problem={problem} />
        </div>
      )}
    </div>
  );
}
