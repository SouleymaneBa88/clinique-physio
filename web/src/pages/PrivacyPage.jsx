import { useTranslation } from 'react-i18next';

import Page from '../components/Page.jsx';

const SECTIONS = ['collected', 'use', 'access', 'retention', 'rights'];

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
