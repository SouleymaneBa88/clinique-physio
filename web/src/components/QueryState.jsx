/**
 * Affiche l'attente ou l'erreur d'une requête TanStack Query, puis le contenu une fois les données
 * reçues.
 */

import { useTranslation } from 'react-i18next';

import Loading from './Loading.jsx';

/** Attente et erreur d'une lecture. `children` reçoit les données. */
export default function QueryState({ query, children }) {
  const { t } = useTranslation();

  if (query.isPending) return <Loading />;
  if (query.isError) {
    return (
      <div role="alert">
        <p className="alert">{t('errors.network')}</p>
        <button type="button" onClick={() => query.refetch()}>
          {t('common.retry')}
        </button>
      </div>
    );
  }
  return children(query.data);
}
