import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';

import MfaSettings from '../auth/MfaSettings.jsx';
import PatientArea from '../components/PatientArea.jsx';

/** Vie privée et sécurité : courriel, double authentification, politique. */
export default function SettingsPage() {
  const { t } = useTranslation();

  return (
    <PatientArea title={t('portal.settings.title')} intro={t('portal.settings.intro')}>
      {(account) => (
        <>
          <section className="area-card" aria-labelledby="compte">
            <h2 id="compte">{t('account.title')}</h2>
            <dl className="details">
              <dt>{t('fields.email')}</dt>
              <dd>{account.email}</dd>
            </dl>
          </section>
          <section className="area-card" aria-labelledby="deux-etapes">
            <h2 id="deux-etapes">{t('mfa.title')}</h2>
            {/* La clé remet la section dans son état de départ après un changement. */}
            <MfaSettings key={String(account.mfa_configured)} account={account} />
          </section>
          <section className="area-card" aria-labelledby="vie-privee">
            <h2 id="vie-privee">{t('portal.settings.privacyTitle')}</h2>
            <p>{t('portal.settings.privacyBody')}</p>
            <Link to="/confidentialite">{t('portal.settings.policy')}</Link>
          </section>
        </>
      )}
    </PatientArea>
  );
}
