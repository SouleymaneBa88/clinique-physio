import { useEffect, useRef } from 'react';
import { useTranslation } from 'react-i18next';

// Au premier chargement, le navigateur commence déjà en haut de la page.
let firstLoad = true;

/** Titre de l'onglet et titre de la page, annoncé aux lecteurs d'écran à chaque navigation. */
export default function Page({ title, children }) {
  const { t } = useTranslation();
  const heading = useRef(null);

  useEffect(() => {
    document.title = `${title} | ${t('clinic.name')}`;
  }, [title, t]);

  useEffect(() => {
    if (!firstLoad) heading.current.focus();
    firstLoad = false;
  }, []);

  return (
    <>
      <h1 ref={heading} tabIndex={-1}>
        {title}
      </h1>
      {children}
    </>
  );
}
