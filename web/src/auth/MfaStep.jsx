import { QRCodeSVG } from 'qrcode.react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';

import { api } from '../api/client.js';
import Field from '../forms/Field.jsx';
import Form from '../forms/Form.jsx';
import { useAuth } from './context.js';

/** Demande le code, après avoir aidé à configurer l'application la première fois. */
export default function MfaStep() {
  const { account } = useAuth();
  return account.mfa_configured ? <CodeForm /> : <Setup />;
}

function Setup() {
  const { t } = useTranslation();
  const [setup, setSetup] = useState(null);

  if (!setup) {
    return (
      <>
        <p>{t('mfa.setupIntro')}</p>
        <Form
          submitLabel={t('mfa.start')}
          onSubmit={async () => setSetup(await api('/auth/mfa/setup', { method: 'POST' }))}
        >
          {() => null}
        </Form>
      </>
    );
  }
  return (
    <>
      <ol>
        <li>{t('mfa.stepInstall')}</li>
        <li>{t('mfa.stepScan')}</li>
        <li>{t('mfa.stepCode')}</li>
      </ol>
      <QRCodeSVG value={setup.otpauth_uri} size={192} marginSize={4} title={t('mfa.qrTitle')} />
      <p>
        {t('mfa.manual')} <code className="secret">{setup.secret.match(/.{1,4}/g).join(' ')}</code>
      </p>
      <CodeForm />
    </>
  );
}

export function CodeForm({ action = 'verify', submitLabel }) {
  const { t } = useTranslation();
  const { reload } = useAuth();

  async function submit({ code }) {
    await api(`/auth/mfa/${action}`, { method: 'POST', body: { code: code.replace(/\s/g, '') } });
    await reload();
  }

  return (
    <Form submitLabel={submitLabel ?? t('mfa.submit')} onSubmit={submit}>
      {(error) => (
        <Field
          label={t('mfa.code')}
          name="code"
          hint={t('mfa.codeHint')}
          error={error('code')}
          inputMode="numeric"
          autoComplete="one-time-code"
          maxLength={7}
        />
      )}
    </Form>
  );
}
