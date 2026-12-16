import { useTranslation } from 'react-i18next';

import ServiceStatus from '../components/ServiceStatus.jsx';

export default function HomePage() {
  const { t } = useTranslation();

  return (
    <>
      <h1>{t('home.title')}</h1>
      <p>{t('home.intro')}</p>
      <ServiceStatus />
    </>
  );
}
