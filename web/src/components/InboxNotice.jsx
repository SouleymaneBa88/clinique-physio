/**
 * Écran « Vérifiez vos courriels », après l'inscription (B-AUTH-01) ou une demande de lien (mot de
 * passe oublié, B-AUTH-03).
 */

import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';

import AuthLayout from './AuthLayout.jsx';

/** Après l'inscription ou une demande de lien : vérifier sa boîte de courriel. */
export default function InboxNotice() {
  const { t } = useTranslation();

  return (
    <AuthLayout
      key="sent"
      title={t('inbox.title')}
      icon="mail"
      intro={t('inbox.body')}
      footer={
        <p className="auth-small">
          <Link to="/renvoyer-le-lien">{t('login.resend')}</Link>
        </p>
      }
    >
      <Link className="button button-dark button-block" to="/connexion">
        {t('inbox.toLogin')}
      </Link>
    </AuthLayout>
  );
}
