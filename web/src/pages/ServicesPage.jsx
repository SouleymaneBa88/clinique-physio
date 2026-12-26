/** Catalogue public des services (B-AVL-01), adresse /services ; GET /services. */

import { useTranslation } from 'react-i18next';

import Page from '../components/Page.jsx';
import ServiceCards from '../components/ServiceCards.jsx';

/** Catalogue public des services, avec la règle du dépôt à la réservation. */
export default function ServicesPage() {
  const { t } = useTranslation();

  return (
    <Page title={t('services.title')} intro={t('services.intro')} wide>
      <ServiceCards />
      <aside className="note-card">
        <h2>{t('services.depositTitle')}</h2>
        <p>{t('services.depositBody')}</p>
      </aside>
    </Page>
  );
}
