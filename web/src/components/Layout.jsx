import { useTranslation } from 'react-i18next';
import { Link, NavLink, Outlet } from 'react-router-dom';

import { useAuth } from '../auth/context.js';

export default function Layout() {
  const { t, i18n } = useTranslation();
  const { status, logOut } = useAuth();
  const otherLanguage = i18n.language === 'fr' ? 'en' : 'fr';

  return (
    <>
      <a className="skip-link" href="#contenu">
        {t('nav.skip')}
      </a>
      <header className="site-header">
        <Link className="brand" to="/">
          {t('clinic.name')}
        </Link>
        <nav aria-label={t('nav.main')}>
          <NavLink to="/services">{t('nav.services')}</NavLink>
          <NavLink to="/therapeutes">{t('nav.therapists')}</NavLink>
          {status === 'ready' ? (
            <>
              <NavLink to="/compte">{t('nav.account')}</NavLink>
              <button type="button" onClick={logOut}>
                {t('nav.logout')}
              </button>
            </>
          ) : (
            <NavLink to="/connexion">{t('nav.login')}</NavLink>
          )}
          <button
            type="button"
            lang={otherLanguage}
            onClick={() => i18n.changeLanguage(otherLanguage)}
          >
            {t('nav.switchLanguage')}
          </button>
        </nav>
      </header>
      <main id="contenu" tabIndex={-1}>
        <Outlet />
      </main>
      <footer className="site-footer">
        <Link to="/confidentialite">{t('nav.privacy')}</Link>
      </footer>
    </>
  );
}
