/**
 * Registre des incidents (B-ADM-05), adresse /administration/incidents. Routes : GET, POST et PUT
 * /admin/incidents (api/app/routers/admin.py, services/incidents.py), via api/privacy.js.
 */

import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useSearchParams } from 'react-router-dom';

import { useIncidentChanges, useIncidents } from '../../api/privacy.js';
import Icon from '../../components/Icon.jsx';
import { StaffPage } from '../../components/TherapistArea.jsx';
import { clinicDay, clinicToday, formatTime } from '../../dates.js';
import { formatShortDate, GlassCard, Loadable } from './dashboard.jsx';
import { Notice, Problem } from './shared.jsx';

const CATEGORIES = ['identity', 'contact', 'health', 'payment', 'account'];
const RISKS = ['low', 'medium', 'high'];

/** Instant de l'API vers un champ « date et heure » du navigateur, et retour. */
function toInput(iso) {
  if (!iso) return '';
  const date = new Date(iso);
  const pad = (n) => String(n).padStart(2, '0');
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

/** Valeur d'un champ « date et heure » vers un instant ISO ; null si le champ est vide. */
function fromInput(value) {
  return value ? new Date(value).toISOString() : null;
}

/** « 3 nov., 10 h 41 » */
export function formatInstant(iso, language) {
  return `${formatShortDate(clinicDay(iso), language)}, ${formatTime(iso, language)}`;
}

/** Résumé du registre : incidents de l'année, risque le plus haut et avis en attente. */
export function IncidentSummary({ incidents, action }) {
  const { t, i18n } = useTranslation();
  const year = clinicToday().slice(0, 4);
  const thisYear = incidents.filter((incident) =>
    clinicDay(incident.discovered_at).startsWith(year),
  );
  const highest = RISKS.findLast((risk) =>
    thisYear.some((incident) => incident.risk_level === risk),
  );
  const pending = incidents.filter((incident) => incident.notice_pending).length;
  const latest = incidents[0];

  return (
    <>
      <p className="incident-count">{thisYear.length}</p>
      <p className="incident-count-label">
        {t('admin.incidents.thisYear', { count: thisYear.length, year })}
        {highest && `, ${t(`admin.incidents.riskSummary.${highest}`)}`}
      </p>
      {pending > 0 && (
        <p className="incident-pending">
          <Icon name="warning" size={16} />
          {t('admin.incidents.pending', { count: pending })}
        </p>
      )}
      {latest && (
        <div className="incident-latest">
          {formatShortDate(clinicDay(latest.discovered_at), i18n.language)} · {latest.description}
          {latest.measures && (
            <>
              {' '}
              {t('admin.incidents.measureShort')} {latest.measures}
            </>
          )}
        </div>
      )}
      {action}
    </>
  );
}

/**
 * Registre des incidents de confidentialité (B-ADM-05, Loi 25). Chaque incident est consigné,
 * même bénin ; le registre ne se vide jamais. Un risque élevé rappelle les avis obligatoires.
 */
export default function IncidentsPage() {
  const { t } = useTranslation();
  const incidents = useIncidents();
  const [search, setSearch] = useSearchParams();
  // null : aucun formulaire ; {} : nouvel incident ; sinon l'incident complété.
  const [editing, setEditing] = useState(search.has('nouveau') ? {} : null);
  const [notice, setNotice] = useState(null);

  function startNew() {
    setEditing({});
    setSearch({});
  }

  return (
    <StaffPage
      kicker={t('admin.incidents.kicker')}
      title={t('admin.incidents.title')}
      intro={t('admin.incidents.intro')}
      aside={
        editing === null && (
          <button type="button" className="button button-lime" onClick={startNew}>
            {t('admin.incidents.new')}
          </button>
        )
      }
    >
      <Notice text={notice} onClose={() => setNotice(null)} />
      {editing !== null && (
        <IncidentForm
          key={editing.id ?? 'nouveau'}
          incident={editing}
          onCancel={() => setEditing(null)}
          onSaved={(created) => {
            setEditing(null);
            setNotice(t(created ? 'admin.incidents.recorded' : 'admin.incidents.updated'));
          }}
        />
      )}
      <Loadable query={incidents} height={260}>
        {(list) => (
          <div className="glass-grid incident-layout">
            <section
              className="glass-card glass-card-dark incident-summary"
              aria-labelledby="resume"
            >
              <h2 id="resume">{t('admin.incidents.summary')}</h2>
              <IncidentSummary incidents={list} />
            </section>
            <GlassCard id="registre" title={t('admin.incidents.register')}>
              {list.length === 0 ? (
                <p className="glass-empty">{t('admin.incidents.empty')}</p>
              ) : (
                <ol className="incident-list">
                  {list.map((incident) => (
                    <IncidentItem
                      key={incident.id}
                      incident={incident}
                      onEdit={() => setEditing(incident)}
                    />
                  ))}
                </ol>
              )}
            </GlassCard>
          </div>
        )}
      </Loadable>
    </StaffPage>
  );
}

/**
 * Un incident : risque, dates, catégories touchées, mesures et avis envoyés ; « Compléter » ouvre
 * le formulaire.
 */
function IncidentItem({ incident, onEdit }) {
  const { t, i18n } = useTranslation();
  const language = i18n.language;
  return (
    <li className="incident-item">
      <div className="incident-item-head">
        <span className={`risk-badge risk-${incident.risk_level}`}>
          {t(`admin.incidents.risks.${incident.risk_level}`)}
        </span>
        <span className="incident-dates">
          {t('admin.incidents.occurredShort', {
            when: formatInstant(incident.occurred_at, language),
          })}
          {' · '}
          {t('admin.incidents.discoveredShort', {
            when: formatInstant(incident.discovered_at, language),
          })}
        </span>
        <button
          type="button"
          className="link-button"
          onClick={onEdit}
          aria-label={t('admin.incidents.editNamed', {
            day: formatShortDate(clinicDay(incident.discovered_at), language),
          })}
        >
          {t('admin.incidents.edit')}
        </button>
      </div>
      <p className="incident-description">{incident.description}</p>
      <ul className="incident-chips" aria-label={t('admin.incidents.categories')}>
        {incident.data_categories.map((category) => (
          <li key={category}>{t(`admin.incidents.data.${category}`)}</li>
        ))}
        {incident.people_affected !== null && (
          <li>{t('admin.incidents.people', { count: incident.people_affected })}</li>
        )}
      </ul>
      <p className="incident-measures">
        <strong>{t('admin.incidents.measures')}</strong> {incident.measures}
      </p>
      {incident.notice_pending ? (
        <p className="incident-notice is-pending">
          <Icon name="warning" size={16} />
          {t('admin.incidents.noticeRequired')}
        </p>
      ) : (
        (incident.cai_notified_at || incident.people_notified_at) && (
          <p className="incident-notice">
            <Icon name="check" size={16} />
            {[
              incident.cai_notified_at &&
                t('admin.incidents.caiOn', {
                  when: formatInstant(incident.cai_notified_at, language),
                }),
              incident.people_notified_at &&
                t('admin.incidents.peopleOn', {
                  when: formatInstant(incident.people_notified_at, language),
                }),
            ]
              .filter(Boolean)
              .join(' · ')}
          </p>
        )
      )}
    </li>
  );
}

/**
 * Consigner un incident ou le compléter (avis à la Commission et aux personnes, mesures prises).
 */
function IncidentForm({ incident, onCancel, onSaved }) {
  const { t } = useTranslation();
  const changes = useIncidentChanges();
  const isNew = !incident.id;
  const now = toInput(new Date().toISOString());
  const [values, setValues] = useState({
    occurred_at: toInput(incident.occurred_at) || now,
    discovered_at: toInput(incident.discovered_at) || now,
    description: incident.description ?? '',
    data_categories: incident.data_categories ?? [],
    people_affected: incident.people_affected ?? '',
    risk_level: incident.risk_level ?? 'low',
    measures: incident.measures ?? '',
    cai_notified_at: toInput(incident.cai_notified_at),
    people_notified_at: toInput(incident.people_notified_at),
  });
  const [problem, setProblem] = useState(null);
  const set = (key) => (event) => setValues({ ...values, [key]: event.target.value });
  const pending = changes.create.isPending || changes.update.isPending;

  function toggle(category) {
    const list = values.data_categories;
    setValues({
      ...values,
      data_categories: list.includes(category)
        ? list.filter((item) => item !== category)
        : [...list, category],
    });
  }

  async function submit(event) {
    event.preventDefault();
    if (values.description.trim().length < 10 || !values.measures.trim()) {
      return setProblem('admin.incidents.required');
    }
    if (values.data_categories.length === 0) return setProblem('admin.incidents.noCategory');
    if (values.discovered_at < values.occurred_at) return setProblem('admin.incidents.badDates');
    setProblem(null);
    const body = {
      occurred_at: fromInput(values.occurred_at),
      discovered_at: fromInput(values.discovered_at),
      description: values.description.trim(),
      data_categories: values.data_categories,
      people_affected: values.people_affected === '' ? null : Number(values.people_affected),
      risk_level: values.risk_level,
      measures: values.measures.trim(),
      cai_notified_at: fromInput(values.cai_notified_at),
      people_notified_at: fromInput(values.people_notified_at),
    };
    try {
      if (isNew) await changes.create.mutateAsync(body);
      else await changes.update.mutateAsync({ id: incident.id, body });
      onSaved(isNew);
    } catch (error) {
      setProblem(error);
    }
  }

  return (
    <form className="glass-card incident-form" onSubmit={submit} noValidate>
      <div className="glass-card-head">
        <div>
          <h2>{t(isNew ? 'admin.incidents.new' : 'admin.incidents.complete')}</h2>
          <p>{t('admin.incidents.formHint')}</p>
        </div>
      </div>
      <div className="incident-grid">
        <div className="field">
          <label htmlFor="incident-survenu">{t('admin.incidents.occurred')}</label>
          <input
            id="incident-survenu"
            type="datetime-local"
            max={now}
            value={values.occurred_at}
            onChange={set('occurred_at')}
          />
        </div>
        <div className="field">
          <label htmlFor="incident-decouvert">{t('admin.incidents.discovered')}</label>
          <input
            id="incident-decouvert"
            type="datetime-local"
            max={now}
            value={values.discovered_at}
            onChange={set('discovered_at')}
          />
        </div>
        <div className="field incident-wide">
          <label htmlFor="incident-description">{t('admin.incidents.description')}</label>
          <textarea
            id="incident-description"
            rows={3}
            maxLength={4000}
            value={values.description}
            onChange={set('description')}
            aria-describedby="incident-description-aide"
          />
          <p id="incident-description-aide" className="field-hint">
            {t('admin.incidents.descriptionHint')}
          </p>
        </div>
        <fieldset className="incident-wide incident-categories">
          <legend>{t('admin.incidents.categories')}</legend>
          {CATEGORIES.map((category) => (
            <label
              key={category}
              className={
                values.data_categories.includes(category) ? 'incident-chip is-set' : 'incident-chip'
              }
            >
              <input
                type="checkbox"
                checked={values.data_categories.includes(category)}
                onChange={() => toggle(category)}
              />
              {t(`admin.incidents.data.${category}`)}
            </label>
          ))}
        </fieldset>
        <div className="field">
          <label htmlFor="incident-personnes">{t('admin.incidents.peopleLabel')}</label>
          <input
            id="incident-personnes"
            type="number"
            min={0}
            inputMode="numeric"
            value={values.people_affected}
            onChange={set('people_affected')}
          />
        </div>
        <fieldset className="incident-risk">
          <legend>{t('admin.incidents.risk')}</legend>
          <div className="segmented">
            {RISKS.map((risk) => (
              <button
                key={risk}
                type="button"
                aria-pressed={values.risk_level === risk}
                onClick={() => setValues({ ...values, risk_level: risk })}
              >
                {t(`admin.incidents.risks.${risk}`)}
              </button>
            ))}
          </div>
        </fieldset>
        {values.risk_level === 'high' && (
          <div className="privacy-callout is-blocking incident-wide" role="note">
            <Icon name="warning" size={18} />
            <p>{t('admin.incidents.highRisk')}</p>
          </div>
        )}
        <div className="field incident-wide">
          <label htmlFor="incident-mesures">{t('admin.incidents.measures')}</label>
          <textarea
            id="incident-mesures"
            rows={3}
            maxLength={4000}
            value={values.measures}
            onChange={set('measures')}
          />
        </div>
        <div className="field">
          <label htmlFor="incident-cai">{t('admin.incidents.cai')}</label>
          <input
            id="incident-cai"
            type="datetime-local"
            max={now}
            value={values.cai_notified_at}
            onChange={set('cai_notified_at')}
          />
        </div>
        <div className="field">
          <label htmlFor="incident-avis">{t('admin.incidents.peopleNotified')}</label>
          <input
            id="incident-avis"
            type="datetime-local"
            max={now}
            value={values.people_notified_at}
            onChange={set('people_notified_at')}
          />
        </div>
      </div>
      <Problem problem={problem} />
      <div className="admin-form-buttons">
        <button type="submit" className="button button-lime" disabled={pending} aria-busy={pending}>
          {pending ? t('common.sending') : t('admin.save')}
        </button>
        <button type="button" className="button button-outline" onClick={onCancel}>
          {t('admin.cancel')}
        </button>
      </div>
    </form>
  );
}
