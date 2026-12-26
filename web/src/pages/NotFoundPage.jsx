/** Page 404 du site public. */

import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';

import Page from '../components/Page.jsx';

/** Page 404 : l'adresse ne correspond à aucune page du site. */
export default function NotFoundPage() {
  const { t } = useTranslation();

  return (
    <Page title={t('notFound.title')}>
      <Link to="/">{t('notFound.back')}</Link>
    </Page>
  );
}
