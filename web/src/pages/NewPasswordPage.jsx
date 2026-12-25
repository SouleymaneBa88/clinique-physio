/**
 * Nouveau mot de passe (B-AUTH-03). Adresse /nouveau-mot-de-passe?token=… ; route POST /auth/reset-
 * password (api/app/routers/auth.py).
 */

import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';

import { api } from '../api/client.js';
import { useLinkToken } from '../auth/useLinkToken.js';
import AuthLayout from '../components/AuthLayout.jsx';
import Field from '../forms/Field.jsx';
import Form from '../forms/Form.jsx';
import { checkNewPassword } from '../forms/rules.js';

/**
 * Nouveau mot de passe, depuis le lien reçu par courriel (« Mot de passe oublié »).
 * Sans jeton valide dans l'adresse, la page invite à refaire la demande.
 */
export default function NewPasswordPage() {
  const { t } = useTranslation();
  const token = useLinkToken();
  const [done, setDone] = useState(false);

  if (done) {
    return (
      <AuthLayout key="done" icon="check" title={t('newPassword.doneTitle')}>
        <p>{t('newPassword.doneBody')}</p>
        <Link className="button button-dark button-block" to="/connexion">
          {t('inbox.toLogin')}
        </Link>
      </AuthLayout>
    );
  }
  return (
    <AuthLayout key="form" icon="key" title={t('newPassword.title')}>
      {token ? (
        <Form
          submitLabel={t('newPassword.submit')}
          rules={{ password: (value) => checkNewPassword(value) }}
          onSubmit={async ({ password }) => {
            await api('/auth/reset-password', { method: 'POST', body: { token, password } });
            setDone(true);
          }}
        >
          {(error) => (
            <Field
              label={t('newPassword.title')}
              name="password"
              type="password"
              autoComplete="new-password"
              minLength={12}
              maxLength={128}
              hint={t('errors.rules.password')}
              error={error('password')}
            />
          )}
        </Form>
      ) : (
        <p className="alert">{t('errors.invalid_link')}</p>
      )}
      <p className="auth-small">
        <Link to="/mot-de-passe-oublie">{t('newPassword.again')}</Link>
      </p>
    </AuthLayout>
  );
}
