/**
 * Rapports d'activité (B-ADM-02), adresse /administration/rapports. Route : GET
 * /admin/reports/activity (api/app/routers/admin.py, services/reports.py), via api/reports.js.
 */

import { useTranslation } from 'react-i18next';
import { useSearchParams } from 'react-router-dom';

import { useActivityReport } from '../../api/reports.js';
import { StaffPage } from '../../components/TherapistArea.jsx';
import { addDays, clinicToday, formatPrice, mondayOf } from '../../dates.js';
import {
  formatLongDate,
  formatRate,
  GlassCard,
  Kpis,
  KpisSkeleton,
  Loadable,
  Occupation,
  PeriodPicker,
  byMonth,
  WeekChart,
} from './dashboard.jsx';

/** Périodes en un clic ; « 8 semaines » est celle de l'API sans période. */
function presets() {
  const today = clinicToday();
  const week = mondayOf(today);
  const year = today.slice(0, 4);
  return [
    { key: 'week', from: week, to: addDays(week, 6) },
    { key: 'weeks4', from: addDays(week, -21), to: addDays(week, 6) },
    { key: 'weeks8', from: addDays(week, -49), to: addDays(week, 6) },
    { key: 'weeks13', from: addDays(week, -84), to: addDays(week, 6) },
    { key: 'year', from: `${year}-01-01`, to: `${year}-12-31` },
  ];
}

/**
 * Rapports d'activité (B-ADM-02) : rendez-vous, annulations, absences, occupation et revenus,
 * sur une période choisie. Données agrégées, sans nom de patient.
 */
export default function ReportsPage() {
  const { t, i18n } = useTranslation();
  const [search, setSearch] = useSearchParams();
  const options = presets();
  const fallback = options[2];
  const period = { from: search.get('from') ?? fallback.from, to: search.get('to') ?? fallback.to };
  const report = useActivityReport(period);

  return (
    <StaffPage
      kicker={t('admin.reports.period', {
        from: formatLongDate(period.from, i18n.language),
        to: formatLongDate(period.to, i18n.language),
      })}
      title={t('admin.reports.title')}
      aside={
        <PeriodPicker
          presets={options}
          value={period}
          labelKey="admin.reports.presets"
          onChange={(next) => setSearch({ from: next.from, to: next.to })}
        />
      }
    >
      {report.isPending ? (
        <KpisSkeleton />
      ) : (
        <Loadable query={report}>
          {(data) => <Report report={data} current={mondayOf(clinicToday())} />}
        </Loadable>
      )}
    </StaffPage>
  );
}

/**
 * Le rapport d'une période : chiffres clés (dont annulations et revenus), graphique par semaine et
 * occupation par thérapeute.
 */
function Report({ report, current }) {
  const { t, i18n } = useTranslation();
  const language = i18n.language;
  const money = (cents) => formatPrice(cents, language);
  const hours = (minutes) => {
    const count = Math.round(minutes / 6) / 10;
    return t('admin.reports.hours', {
      count,
      value: new Intl.NumberFormat(`${language}-CA`).format(count),
    });
  };
  const lines = [
    ['deposits', report.revenue.deposits_cents],
    ['clinic', report.revenue.clinic_payments_cents],
    ['refunds', -report.revenue.refunds_cents],
  ];

  return (
    <>
      <Kpis report={report} compared="period" />
      <div className="glass-grid">
        <GlassCard
          id="rapport-semaines"
          title={t(byMonth(report.weeks) ? 'admin.dashboard.months' : 'admin.dashboard.weeks')}
          intro={t('admin.reports.cancellations', {
            count: report.cancellations,
            rate: formatRate(report.cancellation_rate, language),
          })}
        >
          <WeekChart weeks={report.weeks} current={current} />
        </GlassCard>
        <GlassCard
          id="rapport-revenus"
          className="glass-card-dark"
          title={t('admin.reports.revenue')}
          intro={t('admin.reports.revenueNote')}
        >
          <p className="admin-revenue-net">
            {money(report.revenue.net_cents)}
            <span>{t('admin.reports.revenueLines.net')}</span>
          </p>
          <dl className="admin-revenue">
            {lines.map(([key, cents]) => (
              <div key={key}>
                <dt>{t(`admin.reports.revenueLines.${key}`)}</dt>
                <dd>{money(cents)}</dd>
              </div>
            ))}
          </dl>
        </GlassCard>
      </div>

      <GlassCard
        id="rapport-occupation"
        className="glass-card-wide"
        title={t('admin.dashboard.byTherapist')}
        intro={t('admin.reports.occupationIntro')}
      >
        <Occupation therapists={report.therapists} hours={hours} />
      </GlassCard>
    </>
  );
}
