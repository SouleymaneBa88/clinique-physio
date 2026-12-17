import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';

import { api } from '../api/client.js';
import { useLinkToken } from '../auth/useLinkToken.js';
import Page from '../components/Page.jsx';
import Form from '../forms/Form.jsx';

/** Un bouton confirme l'adresse : les logiciels qui ouvrent les liens seuls n'utilisent pas le jeton. */
export default function VerifyEmailPage() {
  const { t } = useTranslation();
  const token = useLinkToken();
  const [done, setDone] = useState(false);

  if (done) {
    return (
      <Page key="done" title={t('verify.doneTitle')}>
        <p>
          <Link to="/connexion">{t('login.title')}</Link>
        </p>
      </Page>
    );
  }
  return (
    <Page key="form" title={t('verify.title')}>
      {token ? (
        <Form
          submitLabel={t('verify.submit')}
          onSubmit={async () => {
            await api('/auth/verify-email', { method: 'POST', body: { token } });
            setDone(true);
          }}
        >
          {() => null}
        </Form>
      ) : (
        <p className="alert">{t('errors.invalid_link')}</p>
      )}
      <p>
        <Link to="/renvoyer-le-lien">{t('login.resend')}</Link>
      </p>
    </Page>
  );
}
