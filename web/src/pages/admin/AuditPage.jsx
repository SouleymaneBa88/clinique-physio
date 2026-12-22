import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useSearchParams } from 'react-router-dom';

import { useStaff } from '../../api/admin.js';
import { useAuditActions, useAuditAlerts, useAuditLog } from '../../api/reports.js';
import Loading from '../../components/Loading.jsx';
import { StaffPage } from '../../components/TherapistArea.jsx';
import { addDays, clinicDay, clinicToday } from '../../dates.js';
import { AuditTable, UnusualAlert, useActionLabel } from './dashboard.jsx';
import { Problem } from './shared.jsx';

const PAGE_SIZE = 25;
const FILTERS = ['from', 'to', 'actor_id', 'patient_id', 'action'];
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/** Les 7 derniers jours, comme l'API sans période. */
function defaultPeriod() {
  const today = clinicToday();
  return { from: addDays(today, -6), to: today };
}

function readFilters(search) {
  const fallback = defaultPeriod();
  const filters = { from: fallback.from, to: fallback.to };
  for (const key of FILTERS) if (search.get(key)) filters[key] = search.get(key);
  return filters;
}

/**
 * Journal d'audit en lecture seule (B-ADM-03) : qui a fait quoi, sur quel dossier, et quand.
 * Les filtres sont dans l'adresse ; un accès inhabituel est signalé en tête et dans les lignes.
 */
export default function AuditPage() {
  const { t } = useTranslation();
  const [search, setSearch] = useSearchParams();
  const filters = readFilters(search);
  const offset = Number(search.get('offset')) || 0;
  const log = useAuditLog({ ...filters, limit: PAGE_SIZE, offset });
  const alerts = useAuditAlerts({ from: filters.from, to: filters.to });

  function apply(next) {
    const params = {};
    for (const key of FILTERS) if (next[key]) params[key] = next[key];
    setSearch(params);
  }

  return (
    <StaffPage title={t('admin.audit.title')} intro={t('admin.audit.intro')}>
      <AuditFilters key={search.toString()} filters={filters} onApply={apply} />
      {alerts.data?.map((alert) => (
        <UnusualAlert
          key={`${alert.actor_id}-${alert.started_at}`}
          alert={alert}
          onExamine={() => {
            const day = clinicDay(alert.started_at);
            apply({ ...filters, actor_id: alert.actor_id, from: day, to: day });
          }}
        />
      ))}
      {log.isError && <Problem problem={log.error} />}
      {log.isPending ? (
        <Loading />
      ) : (
        log.data && (
          <Results
            page={log.data}
            onPage={(next) => {
              const params = new URLSearchParams(search);
              params.set('offset', next);
              setSearch(params);
            }}
          />
        )
      )}
    </StaffPage>
  );
}

function AuditFilters({ filters, onApply }) {
  const { t } = useTranslation();
  const staff = useStaff();
  const actions = useAuditActions();
  const actionLabel = useActionLabel();
  const [draft, setDraft] = useState(filters);
  const [problem, setProblem] = useState(null);
  const set = (key) => (event) => setDraft({ ...draft, [key]: event.target.value });

  function submit(event) {
    event.preventDefault();
    if (!draft.from || !draft.to || draft.to < draft.from)
      return setProblem('admin.reports.badPeriod');
    if (draft.patient_id && !UUID.test(draft.patient_id.trim()))
      return setProblem('admin.audit.badPatient');
    setProblem(null);
    onApply({ ...draft, patient_id: draft.patient_id?.trim() });
  }

  return (
    <form className="admin-filters" onSubmit={submit} noValidate>
      <div className="field">
        <label htmlFor="journal-debut">{t('admin.reports.from')}</label>
        <input id="journal-debut" type="date" value={draft.from} onChange={set('from')} />
      </div>
      <div className="field">
        <label htmlFor="journal-fin">{t('admin.reports.to')}</label>
        <input id="journal-fin" type="date" value={draft.to} onChange={set('to')} />
      </div>
      <div className="field">
        <label htmlFor="journal-auteur">{t('admin.audit.user')}</label>
        <select id="journal-auteur" value={draft.actor_id ?? ''} onChange={set('actor_id')}>
          <option value="">{t('admin.audit.everyone')}</option>
          {staff.data?.map((member) => (
            <option key={member.id} value={member.id}>
              {member.email}
            </option>
          ))}
        </select>
      </div>
      <div className="field">
        <label htmlFor="journal-action">{t('admin.audit.action')}</label>
        <select id="journal-action" value={draft.action ?? ''} onChange={set('action')}>
          <option value="">{t('admin.audit.allActions')}</option>
          {actions.data?.actions.map((code) => (
            <option key={code} value={code}>
              {actionLabel(code)}
            </option>
          ))}
        </select>
      </div>
      <div className="field admin-filter-wide">
        <label htmlFor="journal-patient">{t('admin.audit.patientId')}</label>
        <input
          id="journal-patient"
          type="text"
          spellCheck={false}
          value={draft.patient_id ?? ''}
          onChange={set('patient_id')}
        />
      </div>
      <div className="admin-filter-buttons">
        <button type="submit" className="button button-lime">
          {t('admin.reports.show')}
        </button>
        <button type="button" className="button button-outline" onClick={() => onApply({})}>
          {t('admin.audit.reset')}
        </button>
      </div>
      {problem && (
        <div className="admin-filter-wide">
          <Problem problem={problem} />
        </div>
      )}
    </form>
  );
}

function Results({ page, onPage }) {
  const { t } = useTranslation();
  if (page.total === 0) return <p className="area-card">{t('admin.audit.empty')}</p>;
  const first = page.offset + 1;
  const last = page.offset + page.items.length;
  return (
    <>
      <AuditTable entries={page.items} withDate />
      <nav className="admin-pager" aria-label={t('admin.audit.pages')}>
        <button
          type="button"
          className="button button-outline"
          disabled={page.offset === 0}
          onClick={() => onPage(Math.max(0, page.offset - page.limit))}
        >
          {t('admin.audit.previous')}
        </button>
        <p role="status">{t('admin.audit.range', { first, last, total: page.total })}</p>
        <button
          type="button"
          className="button button-outline"
          disabled={last >= page.total}
          onClick={() => onPage(page.offset + page.limit)}
        >
          {t('admin.audit.next')}
        </button>
      </nav>
    </>
  );
}
