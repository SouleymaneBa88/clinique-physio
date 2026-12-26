/**
 * Adresse /compte : aiguille selon le rôle. Le patient voit PortalPage ; le personnel voit ses
 * réglages et un lien vers son espace. Sans session, renvoie à /connexion.
 */

import { useTranslation } from 'react-i18next';
import { Link, Navigate } from 'react-router-dom';

import MfaSettings from '../auth/MfaSettings.jsx';
import { accountHome, useAuth } from '../auth/context.js';
import Loading from '../components/Loading.jsx';
import Page from '../components/Page.jsx';
import PortalPage from './PortalPage.jsx';

/**
 * Le patient arrive sur son portail ; le personnel, sur ses réglages de compte, avec un
 * lien vers son espace web quand il en a un (thérapeute, administration).
 */
export default function AccountPage() {
  const { t } = useTranslation();
  const { status, account } = useAuth();

  if (status === 'loading') return <Loading />;
  if (status !== 'ready') return <Navigate to="/connexion" replace />;
  if (account.role === 'patient') return <PortalPage account={account} />;
  const home = accountHome(account);
  return (
    <Page title={t('account.title')}>
      {home !== '/compte' && (
        <Link className="button button-lime account-space" to={home}>
          {t(`account.space.${account.role}`)}
        </Link>
      )}
      <dl className="details">
        <dt>{t('fields.email')}</dt>
        <dd>{account.email}</dd>
        <dt>{t('account.role')}</dt>
        <dd>{t(`roles.${account.role}`)}</dd>
      </dl>
      <h2>{t('mfa.title')}</h2>
      {/* La clé remet la section dans son état de départ après un changement. */}
      <MfaSettings key={String(account.mfa_configured)} account={account} />
    </Page>
  );
}
