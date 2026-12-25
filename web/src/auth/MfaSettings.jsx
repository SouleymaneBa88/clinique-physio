/**
 * Réglage de la vérification en deux étapes dans les paramètres du compte (B-AUTH-04). Route : POST
 * /auth/mfa/disable pour la retirer.
 */

import { useState } from 'react';
import { useTranslation } from 'react-i18next';

import MfaStep, { CodeForm } from './MfaStep.jsx';

/** Activer ou désactiver la double authentification ; obligatoire pour le personnel. */
export default function MfaSettings({ account }) {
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
      <button type="button" className="button button-outline" onClick={() => setOpen(true)}>
        {t(account.mfa_configured ? 'account.mfaDisable' : 'account.mfaEnable')}
      </button>
    </>
  );
}
