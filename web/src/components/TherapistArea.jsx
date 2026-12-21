import { useEffect, useState } from 'react';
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
      <IdleWarning />
    </div>
  );
}

/** Deux minutes avant la déconnexion pour inactivité : le temps restant, et « Rester ». */
function IdleWarning() {
  const { idleDeadline } = useAuth();
  // Monté à l'apparition de l'avertissement : le décompte part de l'heure exacte.
  return idleDeadline === null ? null : <IdleCountdown deadline={idleDeadline} />;
}

function IdleCountdown({ deadline }) {
  const { t } = useTranslation();
  const { stayActive } = useAuth();
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);

  const left = Math.max(0, Math.round((deadline - now) / 1000));
  return (
    <div className="idle-warning" role="alertdialog" aria-labelledby="inactivite">
      <p id="inactivite">
        {t('staff.idle.message', {
          minutes: Math.floor(left / 60),
          seconds: String(left % 60).padStart(2, '0'),
        })}
      </p>
      <button type="button" className="button button-lime" onClick={stayActive}>
        {t('staff.idle.stay')}
      </button>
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
          <li>
            <NavLink to={`${THERAPIST_HOME}/disponibilites`}>
              <Icon name="clock" size={18} />
              {t('staff.availability.title')}
            </NavLink>
          </li>
          <li>
            <NavLink to={`${THERAPIST_HOME}/exercices`}>
              <Icon name="run" size={18} />
              {t('staff.exercises.title')}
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
