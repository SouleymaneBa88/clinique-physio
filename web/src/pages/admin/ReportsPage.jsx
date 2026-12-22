import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useSearchParams } from 'react-router-dom';

import { useActivityReport } from '../../api/reports.js';
import Loading from '../../components/Loading.jsx';
import { StaffPage } from '../../components/TherapistArea.jsx';
import { addDays, clinicToday, formatPrice, mondayOf } from '../../dates.js';
import { formatLongDate, formatRate, Kpis, WeekChart } from './dashboard.jsx';
import { Problem } from './shared.jsx';

/** Les 8 dernières semaines, celle-ci comprise : comme l'API sans période. */
function defaultPeriod() {
  const week = mondayOf(clinicToday());
  return { from: addDays(week, -49), to: addDays(week, 6) };
}

/**
 * Rapports d'activité sur une période choisie (B-ADM-02) : rendez-vous, annulations,
 * absences, occupation par thérapeute et revenus. Données agrégées, sans patient.
 */
export default function ReportsPage() {
  const { t, i18n } = useTranslation();
  const [search, setSearch] = useSearchParams();
  const fallback = defaultPeriod();
  const period = { from: search.get('from') ?? fallback.from, to: search.get('to') ?? fallback.to };
  const report = useActivityReport(period);
  const [draft, setDraft] = useState(period);
  const [problem, setProblem] = useState(null);

  function submit(event) {
    event.preventDefault();
    if (!draft.from || !draft.to || draft.to < draft.from) {
      setProblem('admin.reports.badPeriod');
      return;
    }
    setProblem(null);
    setSearch({ from: draft.from, to: draft.to });
  }

  return (
    <StaffPage
      title={t('admin.reports.title')}
      intro={t('admin.reports.period', {
        from: formatLongDate(period.from, i18n.language),
        to: formatLongDate(period.to, i18n.language),
      })}
    >
      <form className="admin-filters" onSubmit={submit} noValidate>
        <div className="field">
          <label htmlFor="rapport-debut">{t('admin.reports.from')}</label>
          <input
            id="rapport-debut"
            type="date"
            value={draft.from}
            onChange={(event) => setDraft({ ...draft, from: event.target.value })}
          />
        </div>
        <div className="field">
          <label htmlFor="rapport-fin">{t('admin.reports.to')}</label>
          <input
            id="rapport-fin"
            type="date"
            value={draft.to}
            onChange={(event) => setDraft({ ...draft, to: event.target.value })}
          />
        </div>
        <button type="submit" className="button button-lime">
          {t('admin.reports.show')}
        </button>
      </form>
      <Problem problem={problem ?? (report.isError ? report.error : null)} />

      {report.isPending ? (
        <Loading />
      ) : (
        report.data && <Report report={report.data} current={mondayOf(clinicToday())} />
      )}
    </StaffPage>
  );
}

function Report({ report, current }) {
  const { t, i18n } = useTranslation();
  const language = i18n.language;
  const money = (cents) => formatPrice(cents, language);
  const hours = (minutes) => {
    const count = Math.round(minutes / 6) / 10;
    const value = new Intl.NumberFormat(`${language}-CA`).format(count);
    return t('admin.reports.hours', { count, value });
  };
  const revenue = [
    ['deposits', report.revenue.deposits_cents],
    ['clinic', report.revenue.clinic_payments_cents],
    ['refunds', -report.revenue.refunds_cents],
  ];

  return (
    <>
      <Kpis report={report} compared="period" />
      <div className="admin-dashboard-grid">
        <section className="area-card admin-card" aria-labelledby="rapport-semaines">
          <h2 id="rapport-semaines">{t('admin.dashboard.weeks')}</h2>
          <p className="area-intro">
            {t('admin.reports.cancellations', {
              count: report.cancellations,
              rate: formatRate(report.cancellation_rate, language),
            })}
          </p>
          <WeekChart weeks={report.weeks} current={current} />
        </section>
        <section className="area-card admin-card" aria-labelledby="rapport-revenus">
          <h2 id="rapport-revenus">{t('admin.reports.revenue')}</h2>
          <dl className="admin-revenue">
            {revenue.map(([key, cents]) => (
              <div key={key}>
                <dt>{t(`admin.reports.revenueLines.${key}`)}</dt>
                <dd>{money(cents)}</dd>
              </div>
            ))}
            <div className="admin-revenue-total">
              <dt>{t('admin.reports.revenueLines.net')}</dt>
              <dd>{money(report.revenue.net_cents)}</dd>
            </div>
          </dl>
          <p className="area-intro">{t('admin.reports.revenueNote')}</p>
        </section>
      </div>

      <section className="admin-section" aria-labelledby="rapport-occupation">
        <h2 id="rapport-occupation">{t('admin.dashboard.byTherapist')}</h2>
        {report.therapists.length === 0 ? (
          <p className="area-card">{t('admin.dashboard.noTherapist')}</p>
        ) : (
          <div className="staff-table-wrap">
            <table className="staff-table">
              <thead>
                <tr>
                  <th scope="col">{t('admin.reports.therapist')}</th>
                  <th scope="col">{t('admin.reports.booked')}</th>
                  <th scope="col">{t('admin.reports.offered')}</th>
                  <th scope="col">{t('admin.dashboard.occupation')}</th>
                </tr>
              </thead>
              <tbody>
                {report.therapists.map((row) => (
                  <tr key={row.therapist_id}>
                    <th scope="row">
                      {row.first_name} {row.last_name}
                    </th>
                    <td>{hours(row.booked_minutes)}</td>
                    <td>{hours(row.offered_minutes)}</td>
                    <td>{formatRate(row.rate, language)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}
