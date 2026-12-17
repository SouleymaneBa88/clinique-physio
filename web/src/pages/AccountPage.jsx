import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Navigate } from 'react-router-dom';

import MfaStep, { CodeForm } from '../auth/MfaStep.jsx';
import { useAuth } from '../auth/context.js';
import Loading from '../components/Loading.jsx';
import Page from '../components/Page.jsx';

export default function AccountPage() {
  const { t } = useTranslation();
  const { status, account } = useAuth();

  if (status === 'loading') return <Loading />;
  if (status !== 'ready') return <Navigate to="/connexion" replace />;
  return (
    <Page title={t('account.title')}>
      <dl className="details">
        <dt>{t('fields.email')}</dt>
        <dd>{account.email}</dd>
        <dt>{t('account.role')}</dt>
        <dd>{t(`roles.${account.role}`)}</dd>
      </dl>
      <h2>{t('mfa.title')}</h2>
      {/* La clé remet la section dans son état de départ après un changement. */}
      <MfaSettings key={String(account.mfa_configured)} account={account} />
    </Page>
  );
}

function MfaSettings({ account }) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);

  if (account.role !== 'patient') return <p>{t('account.mfaMandatory')}</p>;
  if (open) {
    return account.mfa_configured ? (
      <CodeForm action="disable" submitLabel={t('account.mfaDisable')} />
    ) : (
      <MfaStep />
    );
  }
  return (
    <>
      <p>{t(account.mfa_configured ? 'account.mfaOn' : 'account.mfaOff')}</p>
      <button type="button" onClick={() => setOpen(true)}>
        {t(account.mfa_configured ? 'account.mfaDisable' : 'account.mfaEnable')}
      </button>
    </>
  );
}
