import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';

import { api } from '../api/client.js';
import { useLinkToken } from '../auth/useLinkToken.js';
import Page from '../components/Page.jsx';
import Field from '../forms/Field.jsx';
import Form from '../forms/Form.jsx';

export default function NewPasswordPage() {
  const { t } = useTranslation();
  const token = useLinkToken();
  const [done, setDone] = useState(false);

  if (done) {
    return (
      <Page key="done" title={t('newPassword.doneTitle')}>
        <p>{t('newPassword.doneBody')}</p>
        <p>
          <Link to="/connexion">{t('login.title')}</Link>
        </p>
      </Page>
    );
  }
  return (
    <Page key="form" title={t('newPassword.title')}>
      {token ? (
        <Form
          submitLabel={t('newPassword.submit')}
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
              hint={t('register.passwordHint')}
              error={error('password')}
            />
          )}
        </Form>
      ) : (
        <p className="alert">{t('errors.invalid_link')}</p>
      )}
      <p>
        <Link to="/mot-de-passe-oublie">{t('newPassword.again')}</Link>
      </p>
    </Page>
  );
}
