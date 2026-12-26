/**
 * Tableau de bord de l'administration, adresse /administration. Routes : /admin/reports/activity,
 * /admin/audit*, /admin/privacy-requests et /admin/incidents (api/app/routers/admin.py). Les
 * morceaux graphiques sont dans dashboard.jsx.
 */

import { useQueryClient } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import { Link, useNavigate } from 'react-router-dom';

import { useStaff } from '../../api/admin.js';
import { useIncidents, usePrivacyRequests } from '../../api/privacy.js';
import {
  useActivityReport,
  useAuditActions,
  useAuditAlerts,
  useAuditLog,
} from '../../api/reports.js';
import { ADMIN_HOME } from '../../auth/context.js';
import Icon from '../../components/Icon.jsx';
import { StaffPage } from '../../components/TherapistArea.jsx';
import { addDays, clinicDay, clinicToday, formatTime, mondayOf } from '../../dates.js';
import {
  AuditFilters,
  auditPresets,
  AuditTable,
  formatLongDate,
  formatShortDate,
  GlassCard,
  Kpis,
  KpisSkeleton,
  Loadable,
  Occupation,
  UnusualAlert,
  WeekChart,
} from './dashboard.jsx';
import { IncidentSummary } from './IncidentsPage.jsx';
import { RequestBadge } from './PrivacyPage.jsx';

const RECENT_ROWS = 5;

/**
 * Accueil de l'administration, d'après la maquette : la semaine en cours, les 8 dernières
 * semaines, l'occupation et le journal d'audit avec ses alertes (B-ADM-02, B-ADM-03).
 */
export default function DashboardPage() {
  const { t, i18n } = useTranslation();
  const client = useQueryClient();
  const week = mondayOf(clinicToday());
  const thisWeek = useActivityReport({ from: week, to: addDays(week, 6) });
  const trend = useActivityReport();

  return (
    <StaffPage
      kicker={t('admin.dashboard.week', { day: formatLongDate(week, i18n.language) })}
      title={t('admin.dashboard.title')}
      aside={
        thisWeek.dataUpdatedAt > 0 && (
          <p className="admin-freshness">
            {t('admin.dashboard.updated', {
              time: formatTime(thisWeek.dataUpdatedAt, i18n.language),
            })}
            <button
              type="button"
              className="admin-refresh"
              onClick={() => client.invalidateQueries({ queryKey: ['admin'] })}
              aria-label={t('admin.dashboard.refresh')}
              title={t('admin.dashboard.refresh')}
            >
              <Icon name="repeat" size={16} />
            </button>
          </p>
        )
      }
    >
      {thisWeek.isPending ? (
        <KpisSkeleton />
      ) : (
        <Loadable query={thisWeek}>{(report) => <Kpis report={report} compared="week" />}</Loadable>
      )}

      <div className="glass-grid">
        <GlassCard
          id="semaines"
          title={t('admin.dashboard.weeks')}
          intro={t('admin.dashboard.weeksIntro')}
        >
          <Loadable query={trend} height={200}>
            {(report) => <WeekChart weeks={report.weeks} current={week} />}
          </Loadable>
        </GlassCard>
        <GlassCard
          id="occupation"
          title={t('admin.dashboard.byTherapist')}
          intro={t('admin.dashboard.byTherapistIntro')}
        >
          <Loadable query={thisWeek} height={200}>
            {(report) => <Occupation therapists={report.therapists} />}
          </Loadable>
        </GlassCard>
      </div>

      <RecentAudit />

      <div className="glass-grid">
        <PrivacyCard />
        <IncidentCard />
      </div>
    </StaffPage>
  );
}

/**
 * Dernières lignes du journal et alertes d'accès inhabituels ; « Examiner » ouvre le journal filtré
 * sur la personne et le jour.
 */
function RecentAudit() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const alerts = useAuditAlerts();
  const recent = useAuditLog({ limit: RECENT_ROWS });
  const staff = useStaff();
  const actions = useAuditActions();
  const [, week] = auditPresets();

  function openJournal(filters) {
    const query = new URLSearchParams();
    for (const [key, value] of Object.entries(filters)) if (value) query.set(key, value);
    navigate(`${ADMIN_HOME}/journal?${query}`);
  }

  return (
    <GlassCard
      id="journal"
      className="glass-card-wide"
      title={t('admin.audit.title')}
      aside={
        <AuditFilters
          filters={{ from: week.from, to: week.to }}
          onChange={openJournal}
          staff={staff.data}
          actions={actions.data?.actions}
        />
      }
    >
      {alerts.data?.map((alert) => (
        <UnusualAlert key={`${alert.actor_id}-${alert.started_at}`} alert={alert} />
      ))}
      <Loadable query={recent} height={260}>
        {(page) =>
          page.items.length === 0 ? (
            <p className="glass-empty">{t('admin.audit.empty')}</p>
          ) : (
            <>
              <AuditTable entries={page.items} withDate />
              <Link className="glass-more" to={`${ADMIN_HOME}/journal`}>
                {t('admin.audit.seeAll', { count: page.total })}
                <Icon name="chevronRight" size={16} />
              </Link>
            </>
          )
        }
      </Loadable>
    </GlassCard>
  );
}

const SHOWN_REQUESTS = 3;

/** Les demandes liées à la vie privée à traiter, de l'échéance la plus proche. */
function PrivacyCard() {
  const { t, i18n } = useTranslation();
  const requests = usePrivacyRequests('open');
  return (
    <GlassCard
      id="vie-privee"
      title={t('admin.privacy.cardTitle')}
      aside={
        <Link className="glass-more glass-more-head" to={`${ADMIN_HOME}/vie-privee`}>
          {t('admin.privacy.all')}
          <Icon name="chevronRight" size={16} />
        </Link>
      }
    >
      <Loadable query={requests} height={180}>
        {(list) =>
          list.length === 0 ? (
            <p className="glass-empty">{t('admin.privacy.empty.open')}</p>
          ) : (
            <ul className="privacy-mini">
              {list.slice(0, SHOWN_REQUESTS).map((request) => (
                <li key={request.id}>
                  <div>
                    <p className="privacy-mini-title">
                      {t(`admin.privacy.types.${request.type}`)} · {request.patient_name}
                    </p>
                    <p>
                      {t('admin.privacy.received', {
                        day: formatShortDate(clinicDay(request.requested_at), i18n.language),
                      })}
                    </p>
                  </div>
                  <RequestBadge request={request} />
                </li>
              ))}
            </ul>
          )
        }
      </Loadable>
    </GlassCard>
  );
}

/** Le registre des incidents, en carte foncée comme sur la maquette. */
function IncidentCard() {
  const { t } = useTranslation();
  const incidents = useIncidents();
  return (
    <section className="glass-card glass-card-dark incident-summary" aria-labelledby="incidents">
      <h2 id="incidents">{t('admin.incidents.title')}</h2>
      <Loadable query={incidents} height={180}>
        {(list) => (
          <IncidentSummary
            incidents={list}
            action={
              <Link className="incident-action" to={`${ADMIN_HOME}/incidents?nouveau`}>
                {t('admin.incidents.new')}
              </Link>
            }
          />
        )}
      </Loadable>
    </section>
  );
}
