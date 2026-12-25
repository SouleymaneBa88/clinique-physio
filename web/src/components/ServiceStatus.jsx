/** Pastille d'état de l'API dans le pied de page (GET /health, api/app/routers/health.py). */

import { useQuery } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';

import { api } from '../api/client.js';

/** État de l'API (route /health) : en chargement, disponible ou injoignable. */
export default function ServiceStatus() {
  const { t } = useTranslation();
  const { status } = useQuery({
    queryKey: ['health'],
    queryFn: ({ signal }) => api('/health', { signal }),
  });
  const state = { pending: 'loading', success: 'ok', error: 'error' }[status];

  return (
    <p role="status">
      {t('status.label')} : <strong className={`status-${state}`}>{t(`status.${state}`)}</strong>
    </p>
  );
}
