/** Indicateur d'attente partagé ; après 4 s, explique que le serveur se réveille. */

import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';

const SLOW_AFTER_MS = 4000;

/** L'hébergement gratuit met l'API en veille : le premier appel peut prendre une minute. */
export default function Loading() {
  const { t } = useTranslation();
  const [slow, setSlow] = useState(false);

  useEffect(() => {
    const timer = setTimeout(() => setSlow(true), SLOW_AFTER_MS);
    return () => clearTimeout(timer);
  }, []);

  return <p role="status">{t(slow ? 'common.waking' : 'common.loading')}</p>;
}
