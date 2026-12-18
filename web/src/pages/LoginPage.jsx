import { useTranslation } from 'react-i18next';
import { Link, Navigate, useLocation } from 'react-router-dom';

import MfaStep from '../auth/MfaStep.jsx';
import { useAuth } from '../auth/context.js';
import AuthLayout from '../components/AuthLayout.jsx';
import Loading from '../components/Loading.jsx';
import Field from '../forms/Field.jsx';
import Form from '../forms/Form.jsx';

export default function LoginPage() {
  const { t } = useTranslation();
  const { status, logIn, logOut } = useAuth();
  const { state } = useLocation();

  if (status === 'loading') return <Loading />;
  if (status === 'ready') return <Navigate to={returnPath(state)} replace />;
  if (status === 'mfa') {
    return (
      <AuthLayout
        key="mfa"
        title={t('mfa.title')}
        icon="key"
        footer={
          <button type="button" className="link-button" onClick={logOut}>
            {t('login.otherAccount')}
          </button>
        }
      >
        <MfaStep />
      </AuthLayout>
    );
  }
  return (
    <AuthLayout
      key="login"
      title={t('login.title')}
      intro={t(state?.from ? 'login.introBooking' : 'login.intro')}
      footer={
        <>
          <p className="auth-divider">
            <span>{t('login.newHere')}</span>
          </p>
          <Link className="button button-outline button-block" to="/inscription">
            {t('login.register')}
          </Link>
          <p className="auth-small">
            <Link to="/renvoyer-le-lien">{t('login.resend')}</Link>
          </p>
        </>
      }
    >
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
              inputMode="email"
              error={error('email')}
            />
            <Field
              label={t('fields.password')}
              name="password"
              type="password"
              autoComplete="current-password"
              error={error('password')}
              aside={
                <Link className="field-aside" to="/mot-de-passe-oublie">
                  {t('login.forgot')}
                </Link>
              }
            />
          </>
        )}
      </Form>
    </AuthLayout>
  );
}

/** Retour à la page qui a demandé la connexion, par exemple la réservation en cours. */
function returnPath(state) {
  const from = state?.from;
  return typeof from === 'string' && from.startsWith('/') && !from.startsWith('//')
    ? from
    : '/compte';
}
