/** Gabarit d'une page de contenu et hook du titre (onglet et focus pour les lecteurs d'écran). */

import { useEffect, useRef } from 'react';
import { useTranslation } from 'react-i18next';

// Au premier chargement, le navigateur commence déjà en haut de la page.
let firstLoad = true;

/**
 * Titre de l'onglet, et focus sur le titre de la page à chaque navigation pour l'annoncer
 * aux lecteurs d'écran. Renvoie la référence à poser sur le h1.
 */
export function usePageHeading(title) {
  const { t } = useTranslation();
  const heading = useRef(null);

  useEffect(() => {
    document.title = `${title} | ${t('clinic.name')}`;
  }, [title, t]);

  useEffect(() => {
    if (firstLoad) {
      firstLoad = false;
      return;
    }
    heading.current?.focus();
    window.scrollTo?.(0, 0);
  }, []);

  return heading;
}

/** Page ordinaire : un en-tête sauge, puis le contenu dans la largeur du site. */
export default function Page({ title, intro, eyebrow, wide, children }) {
  const heading = usePageHeading(title);

  return (
    <div className="page">
      <div className={wide ? 'container' : 'container narrow'}>
        <header className="page-header">
          {eyebrow && <p className="eyebrow">{eyebrow}</p>}
          <h1 ref={heading} tabIndex={-1}>
            {title}
          </h1>
          {intro && <p className="lead">{intro}</p>}
        </header>
        {children}
      </div>
    </div>
  );
}
