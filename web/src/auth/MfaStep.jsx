/**
 * Étape de vérification en deux étapes après le mot de passe (B-AUTH-04). Routes : POST
 * /auth/mfa/setup (première fois : code QR) et /auth/mfa/verify (api/app/routers/mfa.py).
 */

import { QRCodeSVG } from 'qrcode.react';
import { useEffect, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';

import { api } from '../api/client.js';
import Field from '../forms/Field.jsx';
import Form from '../forms/Form.jsx';
import { checkCode } from '../forms/rules.js';
import { useAuth } from './context.js';

/** Demande le code, après avoir aidé à configurer l'application la première fois. */
export default function MfaStep() {
  const { account } = useAuth();
  return account.mfa_configured ? <CodeForm /> : <Setup />;
}

/**
 * Première configuration : demande un secret à l'API et affiche le code QR à lire avec
 * l'application d'authentification.
 */
function Setup() {
  const { t } = useTranslation();
  const [setup, setSetup] = useState(null);
  const [failed, setFailed] = useState(null);
  const [attempt, setAttempt] = useState(0);
  // Une seule demande par essai : chaque appel crée une nouvelle clé, et le code QR
  // affiché doit correspondre à la dernière clé enregistrée par l'API.
  const request = useRef({ attempt: -1, promise: null });

  useEffect(() => {
    let active = true;
    if (request.current.attempt !== attempt) {
      request.current = { attempt, promise: api('/auth/mfa/setup', { method: 'POST' }) };
    }
    request.current.promise.then(
      (data) => active && setSetup(data),
      (problem) => active && setFailed(problem),
    );
    return () => {
      active = false;
    };
  }, [attempt]);

  if (failed) {
    return (
      <>
        <p className="alert" role="alert">
          {t([`errors.${failed.code}`, 'errors.unknown'])}
        </p>
        <button
          type="button"
          onClick={() => {
            setFailed(null);
            setAttempt((value) => value + 1);
          }}
        >
          {t('common.retry')}
        </button>
      </>
    );
  }
  if (!setup) return <p role="status">{t('common.loading')}</p>;
  return (
    <>
      <p>{t('mfa.setupIntro')}</p>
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

/**
 * Formulaire du code à 6 chiffres ; action vaut verify (connexion) ou disable (retrait). Recharge
 * le compte après un code accepté.
 */
export function CodeForm({ action = 'verify', submitLabel }) {
  const { t } = useTranslation();
  const { reload } = useAuth();

  async function submit({ code }) {
    await api(`/auth/mfa/${action}`, { method: 'POST', body: { code: code.replace(/\s/g, '') } });
    await reload();
  }

  return (
    <Form
      submitLabel={submitLabel ?? t('mfa.submit')}
      rules={{ code: checkCode }}
      onSubmit={submit}
    >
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
