import { useTranslation } from 'react-i18next';
import { Link, Navigate } from 'react-router-dom';

import MfaStep from '../auth/MfaStep.jsx';
import { useAuth } from '../auth/context.js';
import Loading from '../components/Loading.jsx';
import Page from '../components/Page.jsx';
import Field from '../forms/Field.jsx';
import Form from '../forms/Form.jsx';

export default function LoginPage() {
  const { t } = useTranslation();
  const { status, logIn, logOut } = useAuth();

  if (status === 'loading') return <Loading />;
  if (status === 'ready') return <Navigate to="/compte" replace />;
  if (status === 'mfa') {
    return (
      <Page key="mfa" title={t('mfa.title')}>
        <MfaStep />
        <button type="button" onClick={logOut}>
          {t('nav.logout')}
        </button>
      </Page>
    );
  }
  return (
    <Page key="login" title={t('login.title')}>
      <Form
        submitLabel={t('login.submit')}
        onSubmit={({ email, password }) => logIn(email, password)}
      >
        {(error) => (
          <>
            <Field
              label={t('fields.email')}
              name="email"
              type="email"
              autoComplete="username"
              error={error('email')}
            />
            <Field
              label={t('fields.password')}
              name="password"
              type="password"
              autoComplete="current-password"
              error={error('password')}
            />
          </>
        )}
      </Form>
      <ul className="links">
        <li>
          <Link to="/mot-de-passe-oublie">{t('login.forgot')}</Link>
        </li>
        <li>
          <Link to="/inscription">{t('login.register')}</Link>
        </li>
        <li>
          <Link to="/renvoyer-le-lien">{t('login.resend')}</Link>
        </li>
      </ul>
    </Page>
  );
}
