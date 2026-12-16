import { useTranslation } from 'react-i18next';
import { Link, Outlet } from 'react-router-dom';

export default function Layout() {
  const { t, i18n } = useTranslation();
  const otherLanguage = i18n.language === 'fr' ? 'en' : 'fr';

  return (
    <>
      <a className="skip-link" href="#contenu">
        {t('nav.skip')}
      </a>
      <header className="site-header">
        <Link to="/">{t('clinic.name')}</Link>
        <button
          type="button"
          lang={otherLanguage}
          onClick={() => i18n.changeLanguage(otherLanguage)}
        >
          {t('nav.switchLanguage')}
        </button>
      </header>
      <main id="contenu" tabIndex={-1}>
        <Outlet />
      </main>
    </>
  );
}
