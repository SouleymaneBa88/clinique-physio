/**
 * Paramètres du patient, adresse /compte/parametres : courriel, vérification en deux étapes
 * (MfaSettings) et demandes Loi 25 (B-ADM-04). Routes : /auth/mfa/* et /me/privacy-requests
 * (api/privacy.js).
 */

import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';

import { downloadExport, useAskPrivacy, useMyPrivacyRequests } from '../api/privacy.js';
import MfaSettings from '../auth/MfaSettings.jsx';
import PatientArea from '../components/PatientArea.jsx';
import { clinicDay, formatDay } from '../dates.js';
import { Problem } from './admin/shared.jsx';

/** Vie privée et sécurité : courriel, double authentification, politique. */
export default function SettingsPage() {
  const { t } = useTranslation();

  return (
    <PatientArea title={t('portal.settings.title')} intro={t('portal.settings.intro')}>
      {(account) => (
        <>
          <section className="area-card" aria-labelledby="compte">
            <h2 id="compte">{t('account.title')}</h2>
            <dl className="details">
              <dt>{t('fields.email')}</dt>
              <dd>{account.email}</dd>
            </dl>
          </section>
          <section className="area-card" aria-labelledby="deux-etapes">
            <h2 id="deux-etapes">{t('mfa.title')}</h2>
            {/* La clé remet la section dans son état de départ après un changement. */}
            <MfaSettings key={String(account.mfa_configured)} account={account} />
          </section>
          <section className="area-card" aria-labelledby="vie-privee">
            <h2 id="vie-privee">{t('portal.settings.privacyTitle')}</h2>
            <p>{t('portal.settings.privacyBody')}</p>
            <Link to="/confidentialite">{t('portal.settings.policy')}</Link>
            <MyRequests />
          </section>
        </>
      )}
    </PatientArea>
  );
}

const TYPES = ['access', 'rectification', 'deletion'];
const OPEN = ['received', 'in_progress'];

/**
 * Les droits de la Loi 25 exercés depuis le compte : recevoir ses renseignements, les faire
 * corriger ou les faire supprimer. La clinique répond dans les 30 jours.
 */
function MyRequests() {
  const { t, i18n } = useTranslation();
  const requests = useMyPrivacyRequests();
  const ask = useAskPrivacy();
  const [type, setType] = useState(null);
  const [details, setDetails] = useState('');
  const [problem, setProblem] = useState(null);
  const [sent, setSent] = useState(null);
  const list = requests.data ?? [];
  const openTypes = new Set(
    list.filter((item) => OPEN.includes(item.status)).map((item) => item.type),
  );
  const day = (instant) => formatDay(clinicDay(instant), i18n.language);

  function choose(next) {
    setType(next === type ? null : next);
    setProblem(null);
    setSent(null);
  }

  async function submit(event) {
    event.preventDefault();
    const text = details.trim();
    if (type === 'rectification' && !text) return setProblem('portal.requests.detailsRequired');
    if (type === 'deletion' && !window.confirm(t('portal.requests.confirmDeletion'))) return;
    setProblem(null);
    try {
      await ask.mutateAsync({ type, ...(text ? { details: text } : {}) });
      setSent(t(`portal.requests.sent.${type}`));
      setType(null);
      setDetails('');
    } catch (error) {
      setProblem(error);
    }
  }

  async function download(id) {
    setProblem(null);
    try {
      await downloadExport(id);
    } catch (error) {
      setProblem(error);
    }
  }

  return (
    <div className="my-privacy">
      <h3>{t('portal.requests.title')}</h3>
      <p>{t('portal.requests.intro')}</p>
      {list.length > 0 && (
        <ul className="my-privacy-list">
          {list.map((item) => (
            <li key={item.id}>
              <div>
                <strong>{t(`portal.requests.types.${item.type}`)}</strong>
                <span>
                  {OPEN.includes(item.status)
                    ? t('portal.requests.pending', {
                        sent: day(item.requested_at),
                        due: day(item.due_at),
                      })
                    : t(`portal.requests.closed.${item.status}`, {
                        day: day(item.completed_at ?? item.requested_at),
                      })}
                </span>
                {item.response && <p className="my-privacy-response">{item.response}</p>}
              </div>
              {item.export_available && (
                <button
                  type="button"
                  className="button button-outline"
                  onClick={() => download(item.id)}
                >
                  {t('portal.requests.download')}
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
      {sent && (
        <p className="portal-notice" role="status">
          {sent}
        </p>
      )}
      <div className="my-privacy-choices" role="group" aria-label={t('portal.requests.ask')}>
        {TYPES.map((key) => (
          <button
            key={key}
            type="button"
            className="button button-outline"
            aria-expanded={type === key}
            disabled={openTypes.has(key)}
            title={openTypes.has(key) ? t('portal.requests.alreadyOpen') : undefined}
            onClick={() => choose(key)}
          >
            {t(`portal.requests.ask_${key}`)}
          </button>
        ))}
      </div>
      {type && (
        <form className="my-privacy-form" onSubmit={submit} noValidate>
          <p>{t(`portal.requests.explain.${type}`)}</p>
          {type !== 'access' && (
            <div className="field">
              <label htmlFor="precisions">
                {t(type === 'rectification' ? 'portal.requests.whatToFix' : 'portal.requests.why')}
              </label>
              <textarea
                id="precisions"
                rows={3}
                maxLength={2000}
                value={details}
                onChange={(event) => setDetails(event.target.value)}
              />
            </div>
          )}
          <Problem problem={problem} />
          <div className="admin-form-buttons">
            <button
              type="submit"
              className="button"
              disabled={ask.isPending}
              aria-busy={ask.isPending}
            >
              {ask.isPending ? t('common.sending') : t('portal.requests.send')}
            </button>
            <button type="button" className="link-button" onClick={() => choose(type)}>
              {t('admin.cancel')}
            </button>
          </div>
        </form>
      )}
      {!type && <Problem problem={problem} />}
    </div>
  );
}
