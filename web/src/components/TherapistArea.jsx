import { useTranslation } from 'react-i18next';
import { Link, Navigate, NavLink, Outlet, useLocation } from 'react-router-dom';

import { THERAPIST_HOME, useAuth } from '../auth/context.js';
import Icon from './Icon.jsx';
import Loading from './Loading.jsx';
import Logo from './Logo.jsx';
import { usePageHeading } from './Page.jsx';

/**
 * Cadre de l'espace thérapeute : barre latérale et contenu. Rien n'est gardé dans le
 * navigateur : les dossiers restent en mémoire et partent à la déconnexion.
 */
export default function TherapistArea() {
  const { t } = useTranslation();
  const { status, account } = useAuth();
  const location = useLocation();

  if (status === 'loading') return <Loading />;
  if (status !== 'ready')
    return <Navigate to="/connexion" replace state={{ from: location.pathname }} />;
  if (account.role !== 'therapist') return <Navigate to="/compte" replace />;
  return (
    <div className="staff">
      <a className="skip-link" href="#contenu">
        {t('nav.skip')}
      </a>
      <Sidebar account={account} />
      <main id="contenu" className="staff-main" tabIndex={-1}>
        <Outlet />
      </main>
    </div>
  );
}

function Sidebar({ account }) {
  const { t, i18n } = useTranslation();
  const { logOut } = useAuth();
  const otherLanguage = i18n.language === 'fr' ? 'en' : 'fr';
  const name = account.first_name ?? account.email;

  return (
    <aside className="staff-sidebar">
      <Link className="staff-brand" to="/" aria-label={t('nav.home')}>
        <Logo tone="light" />
      </Link>
      <nav aria-label={t('staff.nav')}>
        <ul className="staff-nav">
          <li>
            <NavLink to={THERAPIST_HOME} end>
              <Icon name="calendar" size={18} />
              {t('staff.schedule.title')}
            </NavLink>
          </li>
          <li>
            <NavLink to={`${THERAPIST_HOME}/patients`}>
              <Icon name="user" size={18} />
              {t('staff.patients.title')}
            </NavLink>
          </li>
        </ul>
      </nav>
      <div className="staff-account">
        <p className="staff-person">
          <span className="account-avatar" aria-hidden="true">
            {name.charAt(0).toUpperCase()}
          </span>
          <span>
            {name}
            <small>{t('roles.therapist')}</small>
          </span>
        </p>
        <div className="staff-actions">
          <Link to="/compte">{t('staff.settings')}</Link>
          <button
            type="button"
            className="link-button"
            lang={otherLanguage}
            onClick={() => i18n.changeLanguage(otherLanguage)}
          >
            {t('nav.switchLanguage')}
          </button>
          <button type="button" className="link-button" onClick={logOut}>
            {t('nav.logout')}
          </button>
        </div>
      </div>
    </aside>
  );
}

/** Une page de l'espace : retour éventuel, titre annoncé, puis le contenu. */
export function StaffPage({ title, intro, back, aside, children }) {
  const heading = usePageHeading(title);

  return (
    <div className="staff-page">
      {back && (
        <Link className="area-back" to={back.to}>
          <Icon name="chevronLeft" size={16} />
          {back.label}
        </Link>
      )}
      <div className="staff-head">
        <div>
          <h1 ref={heading} tabIndex={-1}>
            {title}
          </h1>
          {intro && <p className="area-intro">{intro}</p>}
        </div>
        {aside}
      </div>
      {children}
    </div>
  );
}
