import { useTranslation } from 'react-i18next';

import Page from '../components/Page.jsx';
import ServiceCards from '../components/ServiceCards.jsx';

export default function ServicesPage() {
  const { t } = useTranslation();

  return (
    <Page title={t('services.title')} intro={t('services.intro')} wide>
      <ServiceCards detailed />
      <aside className="card card-soft note">
        <h2>{t('services.depositTitle')}</h2>
        <p>{t('services.depositBody')}</p>
      </aside>
    </Page>
  );
}
