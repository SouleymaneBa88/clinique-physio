/**
 * Journal d'audit (B-ADM-03), adresse /administration/journal. Routes : GET /admin/audit,
 * /admin/audit/alerts et /admin/audit/actions (api/app/routers/admin.py, services/reports.py), via
 * api/reports.js.
 */

import { useTranslation } from 'react-i18next';
import { useSearchParams } from 'react-router-dom';

import { useStaff } from '../../api/admin.js';
import { useAuditActions, useAuditAlerts, useAuditLog } from '../../api/reports.js';
import Icon from '../../components/Icon.jsx';
import { StaffPage } from '../../components/TherapistArea.jsx';
import { clinicDay } from '../../dates.js';
import {
  AuditFilters,
  auditPresets,
  AuditTable,
  formatLongDate,
  GlassCard,
  Loadable,
  UnusualAlert,
} from './dashboard.jsx';

const PAGE_SIZE = 25;
const FILTERS = ['from', 'to', 'actor_id', 'patient_id', 'action'];

/** Filtres lus dans l'adresse ; sans période, les 7 derniers jours. */
function readFilters(search) {
  const [, week] = auditPresets();
  const filters = { from: week.from, to: week.to };
  for (const key of FILTERS) if (search.get(key)) filters[key] = search.get(key);
  return filters;
}

/**
 * Journal d'audit en lecture seule (B-ADM-03) : qui a fait quoi, sur quel dossier, et quand.
 * Les filtres sont dans l'adresse, donc on peut partager ou recharger une recherche.
 */
export default function AuditPage() {
  const { t, i18n } = useTranslation();
  const [search, setSearch] = useSearchParams();
  const filters = readFilters(search);
  const offset = Number(search.get('offset')) || 0;
  const log = useAuditLog({ ...filters, limit: PAGE_SIZE, offset });
  const alerts = useAuditAlerts({ from: filters.from, to: filters.to });
  const staff = useStaff();
  const actions = useAuditActions();
  const narrowed = ['actor_id', 'patient_id', 'action'].some((key) => filters[key]);

  function apply(next) {
    const params = {};
    for (const key of FILTERS) if (next[key]) params[key] = next[key];
    setSearch(params);
  }

  return (
    <StaffPage
      kicker={t('admin.reports.period', {
        from: formatLongDate(filters.from, i18n.language),
        to: formatLongDate(filters.to, i18n.language),
      })}
      title={t('admin.audit.title')}
      intro={t('admin.audit.intro')}
    >
      <GlassCard
        id="journal-lignes"
        className="glass-card-wide"
        title={
          log.data ? t('admin.audit.count', { count: log.data.total }) : t('admin.audit.title')
        }
        aside={
          <AuditFilters
            key={search.toString()}
            filters={filters}
            onChange={apply}
            staff={staff.data}
            actions={actions.data?.actions}
          />
        }
      >
        {narrowed && (
          <button
            type="button"
            className="glass-clear"
            onClick={() => apply({ from: filters.from, to: filters.to })}
          >
            <Icon name="close" size={14} />
            {t('admin.audit.reset')}
          </button>
        )}
        {alerts.data?.map((alert) => (
          <UnusualAlert
            key={`${alert.actor_id}-${alert.started_at}`}
            alert={alert}
            onExamine={() => {
              const day = clinicDay(alert.started_at);
              apply({ actor_id: alert.actor_id, from: day, to: day });
            }}
          />
        ))}
        <Loadable query={log} height={420}>
          {(page) => (
            <Results
              page={page}
              onPage={(next) => {
                const params = new URLSearchParams(search);
                params.set('offset', next);
                setSearch(params);
              }}
            />
          )}
        </Loadable>
      </GlassCard>
    </StaffPage>
  );
}

/**
 * Les lignes trouvées, avec « x à y sur z » et la pagination quand tout ne tient pas sur une page.
 */
function Results({ page, onPage }) {
  const { t } = useTranslation();
  if (page.total === 0) return <p className="glass-empty">{t('admin.audit.empty')}</p>;
  const first = page.offset + 1;
  const last = page.offset + page.items.length;
  return (
    <>
      <AuditTable entries={page.items} withDate />
      {page.total > page.limit && (
        <nav className="admin-pager" aria-label={t('admin.audit.pages')}>
          <button
            type="button"
            className="pager-button"
            disabled={page.offset === 0}
            onClick={() => onPage(Math.max(0, page.offset - page.limit))}
          >
            <Icon name="chevronLeft" size={16} />
            {t('admin.audit.previous')}
          </button>
          <p role="status">{t('admin.audit.range', { first, last, total: page.total })}</p>
          <button
            type="button"
            className="pager-button"
            disabled={last >= page.total}
            onClick={() => onPage(page.offset + page.limit)}
          >
            {t('admin.audit.next')}
            <Icon name="chevronRight" size={16} />
          </button>
        </nav>
      )}
    </>
  );
}
