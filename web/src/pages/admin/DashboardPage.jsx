import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';

import { ADMIN_HOME } from '../../auth/context.js';
import { useActivityReport, useAuditAlerts, useAuditLog } from '../../api/reports.js';
import QueryState from '../../components/QueryState.jsx';
import { StaffPage } from '../../components/TherapistArea.jsx';
import { addDays, clinicToday, mondayOf } from '../../dates.js';
import {
  AuditTable,
  formatLongDate,
  Kpis,
  Occupation,
  UnusualAlert,
  WeekChart,
} from './dashboard.jsx';

const RECENT_ROWS = 6;

/**
 * Accueil de l'administration : la semaine en cours, les 8 dernières semaines, l'occupation
 * et les dernières lignes du journal d'audit (B-ADM-02, B-ADM-03). Aucune donnée de patient.
 */
export default function DashboardPage() {
  const { t, i18n } = useTranslation();
  const week = mondayOf(clinicToday());
  const thisWeek = useActivityReport({ from: week, to: addDays(week, 6) });
  const trend = useActivityReport();

  return (
    <StaffPage
      title={t('admin.dashboard.title')}
      intro={t('admin.dashboard.week', { day: formatLongDate(week, i18n.language) })}
    >
      <QueryState query={thisWeek}>
        {(report) => <Kpis report={report} compared="week" />}
      </QueryState>

      <div className="admin-dashboard-grid">
        <section className="area-card admin-card" aria-labelledby="semaines">
          <h2 id="semaines">{t('admin.dashboard.weeks')}</h2>
          <p className="area-intro">{t('admin.dashboard.weeksIntro')}</p>
          <QueryState query={trend}>
            {(report) => <WeekChart weeks={report.weeks} current={week} />}
          </QueryState>
        </section>
        <section className="area-card admin-card" aria-labelledby="occupation">
          <h2 id="occupation">{t('admin.dashboard.byTherapist')}</h2>
          <p className="area-intro">{t('admin.dashboard.byTherapistIntro')}</p>
          <QueryState query={thisWeek}>
            {(report) => <Occupation therapists={report.therapists} />}
          </QueryState>
        </section>
      </div>

      <RecentAudit />
    </StaffPage>
  );
}

function RecentAudit() {
  const { t } = useTranslation();
  const alerts = useAuditAlerts();
  const recent = useAuditLog({ limit: RECENT_ROWS });

  return (
    <section className="area-card admin-card" aria-labelledby="journal">
      <div className="admin-card-head">
        <h2 id="journal">{t('admin.audit.title')}</h2>
        <Link className="button button-outline" to={`${ADMIN_HOME}/journal`}>
          {t('admin.audit.all')}
        </Link>
      </div>
      {alerts.data?.map((alert) => (
        <UnusualAlert key={`${alert.actor_id}-${alert.started_at}`} alert={alert} />
      ))}
      <QueryState query={recent}>
        {(page) =>
          page.items.length === 0 ? (
            <p className="area-intro">{t('admin.audit.empty')}</p>
          ) : (
            <AuditTable entries={page.items} withDate />
          )
        }
      </QueryState>
    </section>
  );
}
