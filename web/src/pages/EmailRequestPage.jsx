/**
 * Demande d'un lien par courriel (B-AUTH-01, B-AUTH-03). Adresses /renvoyer-le-lien (POST
 * /auth/resend-verification) et /mot-de-passe-oublie (POST /auth/forgot-password), dans
 * api/app/routers/auth.py. La réponse est la même que l'adresse existe ou non.
 */

import { useState } from 'react';
import { useTranslation } from 'react-i18next';

import { Link } from 'react-router-dom';

import { api } from '../api/client.js';
import AuthLayout from '../components/AuthLayout.jsx';
import InboxNotice from '../components/InboxNotice.jsx';
import Field from '../forms/Field.jsx';
import Form from '../forms/Form.jsx';
import { checkEmail } from '../forms/rules.js';

/** Demande d'un lien par courriel : mot de passe oublié ou confirmation de l'adresse. */
export default function EmailRequestPage({ path, text }) {
  const { t } = useTranslation();
  const [sent, setSent] = useState(false);

  if (sent) return <InboxNotice />;
  return (
    <AuthLayout
      key="form"
      title={t(`${text}.title`)}
      intro={t(`${text}.intro`)}
      icon="mail"
      footer={
        <p className="auth-small">
          <Link to="/connexion">{t('inbox.toLogin')}</Link>
        </p>
      }
    >
      <Form
        submitLabel={t('common.sendLink')}
        rules={{ email: checkEmail }}
        onSubmit={async ({ email }) => {
          await api(path, { method: 'POST', body: { email: email.trim().toLowerCase() } });
          setSent(true);
        }}
      >
        {(error) => (
          <Field
            label={t('fields.email')}
            name="email"
            type="email"
            autoComplete="username"
            inputMode="email"
            maxLength={254}
            error={error('email')}
          />
        )}
      </Form>
    </AuthLayout>
  );
}
