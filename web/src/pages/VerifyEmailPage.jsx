/**
 * Confirmation de l'adresse courriel (B-AUTH-01). Adresse /verifier-courriel?token=… ; route POST
 * /auth/verify-email (api/app/routers/auth.py).
 */

import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';

import { api } from '../api/client.js';
import { useLinkToken } from '../auth/useLinkToken.js';
import AuthLayout from '../components/AuthLayout.jsx';
import Form from '../forms/Form.jsx';

/** Un bouton confirme l'adresse : les logiciels qui ouvrent les liens seuls n'utilisent pas le jeton. */
export default function VerifyEmailPage() {
  const { t } = useTranslation();
  const token = useLinkToken();
  const [done, setDone] = useState(false);

  if (done) {
    return (
      <AuthLayout key="done" icon="check" title={t('verify.doneTitle')}>
        <Link className="button button-dark button-block" to="/connexion">
          {t('inbox.toLogin')}
        </Link>
      </AuthLayout>
    );
  }
  return (
    <AuthLayout key="form" icon="mail" title={t('verify.title')}>
      {token ? (
        <Form
          submitLabel={t('verify.submit')}
          onSubmit={async () => {
            await api('/auth/verify-email', { method: 'POST', body: { token } });
            setDone(true);
          }}
        >
          {() => null}
        </Form>
      ) : (
        <p className="alert">{t('errors.invalid_link')}</p>
      )}
      <p className="auth-small">
        <Link to="/renvoyer-le-lien">{t('login.resend')}</Link>
      </p>
    </AuthLayout>
  );
}
