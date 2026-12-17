import { useQuery } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';

import { api } from '../api/client.js';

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
