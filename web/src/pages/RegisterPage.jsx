import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';

import { api } from '../api/client.js';
import AuthLayout from '../components/AuthLayout.jsx';
import InboxNotice from '../components/InboxNotice.jsx';
import Icon from '../components/Icon.jsx';
import Field from '../forms/Field.jsx';
import Form from '../forms/Form.jsx';

const MIN_PASSWORD = 12;

export default function RegisterPage() {
  const { t, i18n } = useTranslation();
  const [sent, setSent] = useState(false);

  async function submit({ contact_name, contact_phone, ...values }) {
    const body = {
      ...values,
      language: i18n.language,
      accept_privacy_policy: values.accept_privacy_policy === 'on',
      accept_electronic_communications: values.accept_electronic_communications === 'on',
    };
    if (contact_name || contact_phone) {
      body.emergency_contact = { name: contact_name, phone: contact_phone };
    }
    await api('/auth/register', { method: 'POST', body });
    setSent(true);
  }

  if (sent) return <InboxNotice />;
  return (
    <AuthLayout
      key="form"
      title={t('register.title')}
      intro={t('register.intro')}
      footer={
        <p className="auth-small">
          {t('register.haveAccount')} <Link to="/connexion">{t('login.submit')}</Link>
        </p>
      }
    >
      <Form submitLabel={t('register.submit')} onSubmit={submit}>
        {(error) => <RegisterFields error={error} />}
      </Form>
    </AuthLayout>
  );
}

function RegisterFields({ error }) {
  const { t } = useTranslation();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const field = (name, input) => (
    <Field label={t(`fields.${name}`)} name={name} error={error(name)} {...input} />
  );

  return (
    <>
      <fieldset className="form-section">
        <legend>{t('register.aboutYou')}</legend>
        <div className="field-row">
          {field('first_name', { autoComplete: 'given-name', maxLength: 100 })}
          {field('last_name', { autoComplete: 'family-name', maxLength: 100 })}
        </div>
        <div className="field-row">
          {field('date_of_birth', {
            type: 'date',
            autoComplete: 'bday',
            hint: t('register.whyBirth'),
          })}
          {field('phone', {
            type: 'tel',
            autoComplete: 'tel',
            inputMode: 'tel',
            maxLength: 30,
            hint: t('register.phoneHint'),
          })}
        </div>
      </fieldset>

      <fieldset className="form-section">
        <legend>{t('register.yourLogin')}</legend>
        {field('email', {
          type: 'email',
          autoComplete: 'username',
          inputMode: 'email',
          hint: t('register.emailHint'),
          onChange: (event) => setEmail(event.target.value),
        })}
        <Field
          label={t('fields.password')}
          name="password"
          type="password"
          autoComplete="new-password"
          minLength={MIN_PASSWORD}
          maxLength={128}
          hint={t('register.passwordHint')}
          error={error('password')}
          onChange={(event) => setPassword(event.target.value)}
        >
          <PasswordRules password={password} email={email} />
        </Field>
      </fieldset>

      <details className="form-section optional-section" open={Boolean(error('emergency_contact'))}>
        <summary>
          <Icon name="user" size={18} />
          {t('register.emergency')}
        </summary>
        <p className="hint">{t('register.emergencyHint')}</p>
        {error('emergency_contact') && <p className="field-error">{error('emergency_contact')}</p>}
        <div className="field-row">
          {field('contact_name', { optional: true, autoComplete: 'off', maxLength: 100 })}
          {field('contact_phone', {
            optional: true,
            type: 'tel',
            inputMode: 'tel',
            autoComplete: 'off',
            maxLength: 30,
          })}
        </div>
      </details>

      <div className="consents">
        <label className="consent">
          <input type="checkbox" name="accept_privacy_policy" required />
          <span>
            {t('register.privacy')}{' '}
            <Link to="/confidentialite" target="_blank">
              {t('register.privacyLink')}
            </Link>
            <small>{t('register.required')}</small>
          </span>
        </label>
        <label className="consent">
          <input type="checkbox" name="accept_electronic_communications" />
          <span>
            {t('register.communications')}
            <small>{t('register.communicationsHint')}</small>
          </span>
        </label>
      </div>
    </>
  );
}

/** Ce que l'API vérifie, montré pendant la saisie plutôt qu'après un refus. */
function PasswordRules({ password, email }) {
  const { t } = useTranslation();
  const local = email.split('@')[0].toLowerCase();
  const rules = [
    ['length', password.length >= MIN_PASSWORD],
    [
      'email',
      password.length > 0 && !(local.length >= 3 && password.toLowerCase().includes(local)),
    ],
  ];

  return (
    <ul className="password-rules" aria-live="polite">
      {rules.map(([key, met]) => (
        <li key={key} className={met ? 'met' : undefined}>
          <Icon name={met ? 'check' : 'clock'} size={14} />
          {t(`register.rules.${key}`)}
          <span className="visually-hidden">
            {' : '}
            {t(met ? 'register.rules.met' : 'register.rules.notMet')}
          </span>
        </li>
      ))}
    </ul>
  );
}
