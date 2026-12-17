import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';

import { api } from '../api/client.js';
import Page from '../components/Page.jsx';
import Field from '../forms/Field.jsx';
import Form from '../forms/Form.jsx';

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

  if (sent) {
    return (
      <Page key="sent" title={t('inbox.title')}>
        <p>{t('inbox.body')}</p>
      </Page>
    );
  }
  return (
    <Page key="form" title={t('register.title')}>
      <p>{t('register.intro')}</p>
      <Form submitLabel={t('register.submit')} onSubmit={submit}>
        {(error) => {
          const field = (name, input) => (
            <Field label={t(`fields.${name}`)} name={name} error={error(name)} {...input} />
          );
          return (
            <>
              {field('first_name', { autoComplete: 'given-name', maxLength: 100 })}
              {field('last_name', { autoComplete: 'family-name', maxLength: 100 })}
              {field('date_of_birth', {
                type: 'date',
                autoComplete: 'bday',
                hint: t('register.whyBirth'),
              })}
              {field('phone', { type: 'tel', autoComplete: 'tel', maxLength: 30 })}
              {field('email', { type: 'email', autoComplete: 'username' })}
              {field('password', {
                type: 'password',
                autoComplete: 'new-password',
                minLength: 12,
                maxLength: 128,
                hint: t('register.passwordHint'),
              })}
              <fieldset>
                <legend>{t('register.emergency')}</legend>
                {error('emergency_contact') && (
                  <p className="field-error">{error('emergency_contact')}</p>
                )}
                {field('contact_name', { optional: true, autoComplete: 'off', maxLength: 100 })}
                {field('contact_phone', {
                  optional: true,
                  type: 'tel',
                  autoComplete: 'off',
                  maxLength: 30,
                })}
              </fieldset>
              <label className="check">
                <input type="checkbox" name="accept_privacy_policy" required />
                <span>
                  {t('register.privacy')}{' '}
                  <Link to="/confidentialite" target="_blank">
                    {t('register.privacyLink')}
                  </Link>
                </span>
              </label>
              <label className="check">
                <input type="checkbox" name="accept_electronic_communications" />
                <span>{t('register.communications')}</span>
              </label>
            </>
          );
        }}
      </Form>
    </Page>
  );
}
