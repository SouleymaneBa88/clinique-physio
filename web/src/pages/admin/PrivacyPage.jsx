/**
 * Demandes Loi 25 des patients (B-ADM-04), adresse /administration/vie-privee. Routes : GET
 * /admin/privacy-requests et POST /admin/privacy-requests/{id}/decision (api/app/routers/admin.py,
 * services/privacy.py), via api/privacy.js.
 */

import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useSearchParams } from 'react-router-dom';

import { usePrivacyDecision, usePrivacyRequests } from '../../api/privacy.js';
import Icon from '../../components/Icon.jsx';
import { StaffPage } from '../../components/TherapistArea.jsx';
import { clinicDay } from '../../dates.js';
import { formatShortDate, GlassCard, Loadable } from './dashboard.jsx';
import { Notice, Problem } from './shared.jsx';

const STATES = ['open', 'closed', 'all'];
const DAY = 86_400_000;

/** Jours restants avant l'échéance de 30 jours ; négatif en retard. */
export function daysLeft(request, now = Date.now()) {
  return Math.ceil((new Date(request.due_at) - now) / DAY);
}

/** Pastille d'échéance ou d'issue d'une demande. */
export function RequestBadge({ request }) {
  const { t } = useTranslation();
  if (request.status === 'completed' || request.status === 'refused') {
    return (
      <span className={`privacy-badge privacy-${request.status}`}>
        {t(`admin.privacy.status.${request.status}`)}
      </span>
    );
  }
  const left = daysLeft(request);
  if (left < 0) {
    return (
      <span className="privacy-badge privacy-late">
        {t('admin.privacy.late', { count: -left })}
      </span>
    );
  }
  return (
    <span className={left <= 7 ? 'privacy-badge privacy-soon' : 'privacy-badge'}>
      {request.status === 'in_progress' && `${t('admin.privacy.status.in_progress')} · `}
      {t('admin.privacy.left', { count: left })}
    </span>
  );
}

/**
 * Demandes liées à la vie privée (B-ADM-04, Loi 25) : accès, suppression ou rectification,
 * à traiter dans les 30 jours. Chaque demande s'ouvre sur place pour être traitée.
 */
export default function PrivacyPage() {
  const { t } = useTranslation();
  const [search, setSearch] = useSearchParams();
  const state = STATES.includes(search.get('etat')) ? search.get('etat') : 'open';
  const requests = usePrivacyRequests(state);
  const [notice, setNotice] = useState(null);

  return (
    <StaffPage
      kicker={t('admin.privacy.kicker')}
      title={t('admin.privacy.title')}
      intro={t('admin.privacy.intro')}
      aside={
        <div className="segmented" role="group" aria-label={t('admin.privacy.filter')}>
          {STATES.map((key) => (
            <button
              key={key}
              type="button"
              aria-pressed={state === key}
              onClick={() => setSearch(key === 'open' ? {} : { etat: key })}
            >
              {t(`admin.privacy.states.${key}`)}
            </button>
          ))}
        </div>
      }
    >
      <Notice text={notice} onClose={() => setNotice(null)} />
      <GlassCard
        id="demandes"
        className="glass-card-wide"
        title={
          requests.data
            ? t(`admin.privacy.count.${state}`, { count: requests.data.length })
            : t('admin.privacy.title')
        }
      >
        <Loadable query={requests} height={240}>
          {(list) =>
            list.length === 0 ? (
              <p className="glass-empty">{t(`admin.privacy.empty.${state}`)}</p>
            ) : (
              <ul className="privacy-list">
                {list.map((request) => (
                  <PrivacyItem key={request.id} request={request} onDone={setNotice} />
                ))}
              </ul>
            )
          }
        </Loadable>
      </GlassCard>
    </StaffPage>
  );
}

/** Une demande : patient, type, échéance ; s'ouvre sur la décision si elle est encore à traiter. */
function PrivacyItem({ request, onDone }) {
  const { t, i18n } = useTranslation();
  const language = i18n.language;
  const [open, setOpen] = useState(false);
  const open_ = request.status === 'received' || request.status === 'in_progress';
  const body = `demande-${request.id}`;

  return (
    <li className={open ? 'privacy-item is-open' : 'privacy-item'}>
      <button
        type="button"
        className="privacy-head"
        aria-expanded={open}
        aria-controls={body}
        onClick={() => setOpen(!open)}
      >
        <span className={`privacy-type privacy-type-${request.type}`} aria-hidden="true">
          <Icon name={TYPE_ICONS[request.type]} size={18} />
        </span>
        <span className="privacy-title">
          <strong>
            {t(`admin.privacy.types.${request.type}`)} · {request.patient_name}
          </strong>
          <span>
            {t('admin.privacy.received', {
              day: formatShortDate(clinicDay(request.requested_at), language),
            })}
            {open_ &&
              ` · ${t('admin.privacy.due', {
                day: formatShortDate(clinicDay(request.due_at), language),
              })}`}
          </span>
        </span>
        <RequestBadge request={request} />
        <Icon name="chevronDown" size={18} />
      </button>
      {open && (
        <div id={body} className="privacy-body">
          <dl className="privacy-facts">
            <div>
              <dt>{t('admin.privacy.patient')}</dt>
              <dd>
                {request.patient_name}
                <span>{request.patient_email}</span>
              </dd>
            </div>
            {request.details && (
              <div>
                <dt>{t('admin.privacy.details')}</dt>
                <dd className="privacy-quote">{request.details}</dd>
              </div>
            )}
            {request.handled_by_email && (
              <div>
                <dt>{t('admin.privacy.handledBy')}</dt>
                <dd>{request.handled_by_email}</dd>
              </div>
            )}
            {request.response && (
              <div>
                <dt>{t('admin.privacy.response')}</dt>
                <dd className="privacy-quote">{request.response}</dd>
              </div>
            )}
          </dl>
          {open_ && <Decision request={request} onDone={onDone} />}
        </div>
      )}
    </li>
  );
}

const TYPE_ICONS = { access: 'download', deletion: 'close', rectification: 'clipboard' };

/**
 * Accepter, refuser ou mettre en cours. Un refus, ou une rectification faite, exige une réponse ;
 * une suppression est bloquée tant que le patient a des rendez-vous à venir.
 */
function Decision({ request, onDone }) {
  const { t } = useTranslation();
  const decision = usePrivacyDecision();
  const [response, setResponse] = useState('');
  const [problem, setProblem] = useState(null);
  const deletion = request.type === 'deletion';
  const blocked = deletion && request.upcoming_appointments > 0;
  const field = `reponse-${request.id}`;

  async function send(status) {
    const text = response.trim();
    if (
      (status === 'refused' || (status === 'completed' && request.type === 'rectification')) &&
      !text
    ) {
      setProblem('admin.privacy.responseRequired');
      return;
    }
    if (status === 'completed' && deletion && !window.confirm(t('admin.privacy.confirmDeletion'))) {
      return;
    }
    setProblem(null);
    try {
      await decision.mutateAsync({
        id: request.id,
        body: { status, ...(text ? { response: text } : {}) },
      });
      onDone(t(`admin.privacy.done.${status}`, { name: request.patient_name }));
    } catch (error) {
      setProblem(error);
    }
  }

  return (
    <div className="privacy-decision">
      {deletion && (
        <div className={blocked ? 'privacy-callout is-blocking' : 'privacy-callout'}>
          <Icon name={blocked ? 'warning' : 'shield'} size={18} />
          <p>
            {blocked
              ? t('admin.privacy.blocked', { count: request.upcoming_appointments })
              : t(
                  request.has_clinical_record
                    ? 'admin.privacy.keepRecord'
                    : 'admin.privacy.eraseAll',
                )}
          </p>
        </div>
      )}
      {request.type === 'access' && (
        <div className="privacy-callout">
          <Icon name="download" size={18} />
          <p>{t('admin.privacy.accessHint')}</p>
        </div>
      )}
      <div className="field">
        <label htmlFor={field}>{t('admin.privacy.responseLabel')}</label>
        <textarea
          id={field}
          rows={3}
          maxLength={4000}
          value={response}
          onChange={(event) => setResponse(event.target.value)}
        />
      </div>
      <Problem problem={problem} />
      <div className="privacy-actions">
        {request.status === 'received' && (
          <button
            type="button"
            className="pager-button"
            disabled={decision.isPending}
            onClick={() => send('in_progress')}
          >
            {t('admin.privacy.start')}
          </button>
        )}
        <button
          type="button"
          className="button button-lime"
          disabled={decision.isPending || blocked}
          onClick={() => send('completed')}
        >
          {t(`admin.privacy.complete.${request.type}`)}
        </button>
        <button
          type="button"
          className="pager-button privacy-refuse"
          disabled={decision.isPending}
          onClick={() => send('refused')}
        >
          {t('admin.privacy.refuse')}
        </button>
      </div>
    </div>
  );
}
