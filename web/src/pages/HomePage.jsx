import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';

import Page from '../components/Page.jsx';
import ServiceStatus from '../components/ServiceStatus.jsx';

export default function HomePage() {
  const { t } = useTranslation();

  return (
    <Page title={t('home.title')}>
      <p>{t('home.intro')}</p>
      <p>
        <Link to="/services">{t('home.start')}</Link>
      </p>
      <ServiceStatus />
    </Page>
  );
}
