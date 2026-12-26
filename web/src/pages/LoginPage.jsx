/**
 * Connexion (B-AUTH-02, B-AUTH-04, B-AUTH-06). Adresse /connexion. Routes : POST /auth/login, puis
 * /auth/mfa/* pour le personnel (via auth/AuthProvider.jsx).
 */

import { useTranslation } from 'react-i18next';
import { Link, Navigate, useLocation } from 'react-router-dom';

import MfaStep from '../auth/MfaStep.jsx';
import { accountHome, useAuth } from '../auth/context.js';
import AuthLayout from '../components/AuthLayout.jsx';
import Loading from '../components/Loading.jsx';
import Field from '../forms/Field.jsx';
import Form from '../forms/Form.jsx';
import { checkEmail, checkPassword } from '../forms/rules.js';

/**
 * Formulaire courriel et mot de passe ; ensuite, l'étape du code (MfaStep) si le compte l'exige.
 * Une fois connecté, retour à la page d'origine.
 */
export default function LoginPage() {
  const { t } = useTranslation();
  const { status, account, logIn, logOut } = useAuth();
  const { state } = useLocation();

  if (status === 'loading') return <Loading />;
  if (status === 'ready') return <Navigate to={returnPath(state, account)} replace />;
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
      tabs
      title={t('login.title')}
      intro={t(state?.from ? 'login.introBooking' : 'login.intro')}
      footer={
        <>
          <p className="auth-note">{t('login.lockout')}</p>
          <p className="auth-small">
            <Link to="/renvoyer-le-lien">{t('login.resend')}</Link>
          </p>
        </>
      }
    >
      <Form
        submitLabel={t('login.submit')}
        rules={{ email: checkEmail, password: checkPassword }}
        onSubmit={({ email, password }) => logIn(email.trim().toLowerCase(), password)}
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
function returnPath(state, account) {
  const from = state?.from;
  return typeof from === 'string' && from.startsWith('/') && !from.startsWith('//')
    ? from
    : accountHome(account);
}
