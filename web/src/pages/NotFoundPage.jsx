import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';

import Page from '../components/Page.jsx';

export default function NotFoundPage() {
  const { t } = useTranslation();

  return (
    <Page title={t('notFound.title')}>
      <Link to="/">{t('notFound.back')}</Link>
    </Page>
  );
}
