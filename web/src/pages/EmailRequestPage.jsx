import { useState } from 'react';
import { useTranslation } from 'react-i18next';

import { api } from '../api/client.js';
import Page from '../components/Page.jsx';
import Field from '../forms/Field.jsx';
import Form from '../forms/Form.jsx';

/** Demande d'un lien par courriel : mot de passe oublié ou confirmation de l'adresse. */
export default function EmailRequestPage({ path, text }) {
  const { t } = useTranslation();
  const [sent, setSent] = useState(false);

  if (sent) {
    return (
      <Page key="sent" title={t('inbox.title')}>
        <p>{t('inbox.body')}</p>
      </Page>
    );
  }
  return (
    <Page key="form" title={t(`${text}.title`)}>
      <p>{t(`${text}.intro`)}</p>
      <Form
        submitLabel={t('common.sendLink')}
        onSubmit={async ({ email }) => {
          await api(path, { method: 'POST', body: { email } });
          setSent(true);
        }}
      >
        {(error) => (
          <Field
            label={t('fields.email')}
            name="email"
            type="email"
            autoComplete="username"
            error={error('email')}
          />
        )}
      </Form>
    </Page>
  );
}
