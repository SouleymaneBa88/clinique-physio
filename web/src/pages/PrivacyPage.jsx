/**
 * Politique de confidentialité publique (Loi 25), adresse /confidentialite. Le texte vient des
 * fichiers de traduction (privacy.*).
 */

import { useTranslation } from 'react-i18next';

import Page from '../components/Page.jsx';

const SECTIONS = ['collected', 'use', 'access', 'retention', 'rights'];

/** Politique de confidentialité publique : ce qui est recueilli, pourquoi, qui y a accès et les droits du patient. */
export default function PrivacyPage() {
  const { t } = useTranslation();

  return (
    <Page title={t('privacy.title')}>
      <p>{t('privacy.version')}</p>
      <p>{t('privacy.notice')}</p>
      {SECTIONS.map((section) => (
        <section key={section}>
          <h2>{t(`privacy.${section}.title`)}</h2>
          <p>{t(`privacy.${section}.body`)}</p>
        </section>
      ))}
    </Page>
  );
}
