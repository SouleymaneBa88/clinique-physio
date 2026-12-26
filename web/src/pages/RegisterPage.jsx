/**
 * Inscription d'un patient (B-AUTH-01). Adresse /inscription. Route : POST /auth/register
 * (api/app/routers/auth.py, services/registration.py). Le compte reste inactif jusqu'au clic dans
 * le courriel (VerifyEmailPage).
 */

import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';

import { api } from '../api/client.js';
import AuthLayout from '../components/AuthLayout.jsx';
import Field from '../forms/Field.jsx';
import Form from '../forms/Form.jsx';
import {
  PASSWORD_MIN,
  checkBirthDate,
  checkEmail,
  checkEmergency,
  checkName,
  checkNewPassword,
  checkPhone,
} from '../forms/rules.js';

const MIN_PASSWORD = PASSWORD_MIN;

// Les règles de l'API (RegisterRequest), dans l'ordre de la page.
const RULES = {
  first_name: checkName,
  last_name: checkName,
  date_of_birth: (value) => checkBirthDate(value),
  email: checkEmail,
  phone: checkPhone,
  password: (value, values) => checkNewPassword(value, values.email ?? ''),
  contact_name: (value, values) => checkEmergency(values),
  accept_privacy_policy: (value) => (value === 'on' ? null : 'privacy'),
};

/**
 * Envoie seulement les champs attendus par l'API, puis affiche « Vérifiez vos courriels » ; on peut
 * revenir corriger sans tout retaper.
 */
export default function RegisterPage() {
  const { t } = useTranslation();
  // Ce qui a été envoyé : sert à l'écran suivant et à corriger son courriel sans tout retaper.
  const [sent, setSent] = useState(null);
  const [draft, setDraft] = useState({});

  async function submit({ contact_name, contact_phone, ...values }) {
    // Seuls les champs attendus partent : l'API refuse tout champ inconnu.
    const body = {
      email: values.email.trim().toLowerCase(),
      password: values.password,
      first_name: values.first_name.normalize('NFC').trim(),
      last_name: values.last_name.normalize('NFC').trim(),
      date_of_birth: values.date_of_birth,
      phone: values.phone.trim(),
      language: values.language === 'en' ? 'en' : 'fr',
      accept_privacy_policy: values.accept_privacy_policy === 'on',
      accept_electronic_communications: values.accept_electronic_communications === 'on',
    };
    if (contact_name?.trim() || contact_phone?.trim()) {
      body.emergency_contact = {
        name: contact_name.normalize('NFC').trim(),
        phone: contact_phone.trim(),
      };
    }
    await api('/auth/register', { method: 'POST', body });
    setDraft({ ...values, contact_name, contact_phone });
    setSent({ email: values.email, at: new Date() });
  }

  if (sent) {
    return <SentNotice sent={sent} onEdit={() => setSent(null)} />;
  }
  return (
    <AuthLayout
      key="form"
      tabs
      welcome="signup"
      title={t('register.title')}
      intro={t('register.intro')}
    >
      <Form submitLabel={t('register.submit')} rules={RULES} onSubmit={submit}>
        {(error) => <RegisterFields error={error} draft={draft} />}
      </Form>
    </AuthLayout>
  );
}

/**
 * Les champs : identité, date de naissance, téléphone, langue, mot de passe, contact d'urgence
 * facultatif et consentements (Loi 25).
 */
function RegisterFields({ error, draft }) {
  const { t, i18n } = useTranslation();
  const [email, setEmail] = useState(draft.email ?? '');
  const [password, setPassword] = useState('');
  const field = (name, input) => (
    <Field
      label={t(`fields.${name}`)}
      name={name}
      error={error(name)}
      defaultValue={draft[name]}
      {...input}
    />
  );

  return (
    <>
      <div className="field-row">
        {field('first_name', { autoComplete: 'given-name', maxLength: 100 })}
        {field('last_name', { autoComplete: 'family-name', maxLength: 100 })}
      </div>
      {field('date_of_birth', { type: 'date', autoComplete: 'bday', hint: t('register.whyBirth') })}
      <div className="field-row">
        {field('email', {
          type: 'email',
          autoComplete: 'username',
          inputMode: 'email',
          maxLength: 254,
          onChange: (event) => setEmail(event.target.value),
        })}
        {field('phone', { type: 'tel', autoComplete: 'tel', inputMode: 'tel', maxLength: 30 })}
      </div>
      <p className="hint row-hint">{t('register.contactHint')}</p>
      <Field
        label={t('fields.password')}
        name="password"
        type="password"
        autoComplete="new-password"
        minLength={MIN_PASSWORD}
        maxLength={128}
        error={error('password')}
        onChange={(event) => setPassword(event.target.value)}
      >
        <PasswordMeter password={password} email={email} />
      </Field>

      <fieldset className="segmented-field">
        <legend>{t('register.language')}</legend>
        <div className="language-choice">
          {['fr', 'en'].map((code) => (
            <label key={code} lang={code}>
              <input
                type="radio"
                name="language"
                value={code}
                defaultChecked={(draft.language ?? i18n.language) === code}
              />
              <span>{t(`register.languages.${code}`)}</span>
            </label>
          ))}
        </div>
      </fieldset>

      <details
        className="optional-section"
        open={Boolean(
          error('emergency_contact') ||
          error('contact_name') ||
          error('contact_phone') ||
          draft.contact_name ||
          draft.contact_phone,
        )}
      >
        <summary>
          <strong>{t('register.emergency')}</strong>
          <span className="optional"> · {t('common.optional')}</span>
        </summary>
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
          <input
            type="checkbox"
            name="accept_privacy_policy"
            required
            aria-invalid={error('accept_privacy_policy') ? true : undefined}
            aria-describedby={error('accept_privacy_policy') ? 'consentement-erreur' : undefined}
            defaultChecked={draft.accept_privacy_policy === 'on'}
          />
          <span>
            {t('register.privacy')}{' '}
            <Link to="/confidentialite" target="_blank" rel="noreferrer">
              {t('register.privacyLink')}
              <span className="visually-hidden"> {t('common.newTab')}</span>
            </Link>{' '}
            {t('register.policyVersion', { version: t('privacy.version') })}{' '}
            <small>{t('register.required')}</small>
          </span>
        </label>
        {error('accept_privacy_policy') && (
          <p className="field-error" id="consentement-erreur">
            {error('accept_privacy_policy')}
          </p>
        )}
        <label className="consent">
          <input
            type="checkbox"
            name="accept_electronic_communications"
            defaultChecked={draft.accept_electronic_communications === 'on'}
          />
          <span>
            {t('register.communications')} <small>{t('register.communicationsHint')}</small>
          </span>
        </label>
      </div>
    </>
  );
}

/**
 * Indication de robustesse pendant la saisie. L'API reste seule juge : elle refuse aussi
 * les mots de passe trop courants.
 */
function PasswordMeter({ password, email }) {
  const { t } = useTranslation();
  const local = email.split('@')[0].toLowerCase();
  // Même seuil que l'API : un nom de 1 à 3 lettres se retrouve par hasard partout.
  const containsEmail = local.length >= 4 && password.toLowerCase().includes(local);
  const kinds = [/[a-z]/, /[A-Z]/, /\d/, /[^A-Za-z\d]/].filter((kind) => kind.test(password));

  let score = 0;
  if (password.length >= MIN_PASSWORD) score = 2;
  if (score && (password.length >= 16 || kinds.length >= 3)) score = 3;
  if (score && password.length >= 20 && kinds.length >= 2) score = 4;
  if (password.length > 0 && password.length < MIN_PASSWORD) score = 1;
  if (containsEmail) score = Math.min(score, 1);

  let label = 'empty';
  if (containsEmail) label = 'email';
  else if (password) label = ['short', 'short', 'fair', 'strong', 'veryStrong'][score];

  return (
    <div className="meter" data-score={score}>
      <span className="meter-bars" aria-hidden="true">
        {[1, 2, 3, 4].map((bar) => (
          <span key={bar} className={bar <= score ? 'on' : undefined} />
        ))}
      </span>
      <p className="meter-label" aria-live="polite">
        {label === 'empty'
          ? t('register.meter.minimum')
          : `${t(`register.meter.${label}`)} · ${t('register.meter.minimum')}`}
      </p>
    </div>
  );
}

/** Après l'inscription : vérifier sa boîte, ou corriger une adresse mal tapée. */
function SentNotice({ sent, onEdit }) {
  const { t, i18n } = useTranslation();
  const when = new Intl.DateTimeFormat(`${i18n.language}-CA`, {
    dateStyle: 'medium',
    timeStyle: 'short',
    timeZone: 'America/Toronto',
  }).format(sent.at);

  return (
    <AuthLayout key="sent" welcome="signup" icon="mail" title={t('inbox.title')}>
      <p className="auth-intro">
        {t('register.sentTo')} <strong className="sent-email">{sent.email}</strong>
        {t('register.sentValid')}
      </p>
      <p className="muted small">{t('inbox.body')}</p>
      <div className="stack-buttons">
        <Link className="button button-dark button-block" to="/connexion">
          {t('register.confirmed')}
        </Link>
        <button type="button" className="button button-outline button-block" onClick={onEdit}>
          {t('register.editEmail')}
        </button>
      </div>
      <p className="auth-note">
        {t('register.consentRecorded', { version: t('privacy.version'), when })}
      </p>
    </AuthLayout>
  );
}
