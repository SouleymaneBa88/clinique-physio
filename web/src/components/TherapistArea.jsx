/**
 * Cadres des espaces du personnel : thérapeute (B-AVL-02, B-CLN-*, B-EXE-*) et administration
 * (B-ADM-01 à B-ADM-06). Chacun vérifie la session et le rôle, affiche la barre latérale et
 * l'avertissement d'inactivité (déconnexion automatique, AuthProvider). Les pages s'affichent
 * dans l'Outlet ; routes déclarées dans App.jsx.
 */

import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link, Navigate, NavLink, Outlet, useLocation } from 'react-router-dom';

import { usePrivacyRequests } from '../api/privacy.js';
import { useAuditAlerts } from '../api/reports.js';
import { ADMIN_HOME, THERAPIST_HOME, useAuth } from '../auth/context.js';
import Icon from './Icon.jsx';
import Loading from './Loading.jsx';
import Logo from './Logo.jsx';
import { usePageHeading } from './Page.jsx';

// Menu de chaque espace du personnel : adresse, icône et titre de la page.
const THERAPIST_LINKS = [
  { to: THERAPIST_HOME, icon: 'calendar', label: 'staff.schedule.title', end: true },
  { to: `${THERAPIST_HOME}/patients`, icon: 'user', label: 'staff.patients.title' },
  { to: `${THERAPIST_HOME}/disponibilites`, icon: 'clock', label: 'staff.availability.title' },
  { to: `${THERAPIST_HOME}/exercices`, icon: 'run', label: 'staff.exercises.title' },
];
const ADMIN_LINKS = [
  { to: ADMIN_HOME, icon: 'grid', label: 'admin.dashboard.title', end: true },
  { to: `${ADMIN_HOME}/services`, icon: 'tag', label: 'admin.services.title' },
  { to: `${ADMIN_HOME}/personnel`, icon: 'users', label: 'admin.staff.title' },
  { to: `${ADMIN_HOME}/salles`, icon: 'door', label: 'admin.rooms.title' },
  { to: `${ADMIN_HOME}/rapports`, icon: 'chart', label: 'admin.reports.title' },
  { to: `${ADMIN_HOME}/journal`, icon: 'list', label: 'admin.audit.title', alerts: true },
  { to: `${ADMIN_HOME}/vie-privee`, icon: 'shield', label: 'admin.privacy.title', requests: true },
  { to: `${ADMIN_HOME}/incidents`, icon: 'warning', label: 'admin.incidents.title' },
  { to: `${ADMIN_HOME}/connaissances`, icon: 'book', label: 'admin.knowledge.title' },
];

/**
 * Cadre de l'espace thérapeute : barre latérale et contenu. Rien n'est gardé dans le
 * navigateur : les dossiers restent en mémoire et partent à la déconnexion.
 */
export default function TherapistArea() {
  return <StaffArea role="therapist" links={THERAPIST_LINKS} />;
}

/** Cadre de l'administration de la clinique (B-ADM-01 à B-ADM-03). */
export function AdminArea() {
  const { status, account } = useAuth();
  // Le nombre d'accès inhabituels des 7 derniers jours, en pastille sur « Journal d'audit ».
  const enabled = status === 'ready' && account?.role === 'admin';
  const alerts = useAuditAlerts({}, { enabled });
  // Et le nombre de demandes liées à la vie privée à traiter, sur « Vie privée ».
  const requests = usePrivacyRequests('open', { enabled });
  const badges = { alerts: alerts.data?.length ?? 0, requests: requests.data?.length ?? 0 };
  const links = ADMIN_LINKS.map((link) => {
    if (link.alerts) return { ...link, badge: badges.alerts, badgeKey: 'admin.audit.badge' };
    if (link.requests) return { ...link, badge: badges.requests, badgeKey: 'admin.privacy.badge' };
    return link;
  });
  return <StaffArea role="admin" links={links} glass />;
}

/**
 * Garde et mise en page communes : sans session, renvoie à /connexion ; si le rôle ne correspond
 * pas, à /compte.
 */
function StaffArea({ role, links, glass = false }) {
  const { t } = useTranslation();
  const { status, account } = useAuth();
  const location = useLocation();

  if (status === 'loading') return <Loading />;
  if (status !== 'ready')
    return <Navigate to="/connexion" replace state={{ from: location.pathname }} />;
  if (account.role !== role) return <Navigate to="/compte" replace />;
  return (
    <div className="staff">
      <a className="skip-link" href="#contenu">
        {t('nav.skip')}
      </a>
      <Sidebar account={account} links={links} />
      <main id="contenu" className={glass ? 'staff-main staff-glass' : 'staff-main'} tabIndex={-1}>
        {glass && (
          <>
            <span className="glass-orb glass-orb-lime" aria-hidden="true" />
            <span className="glass-orb glass-orb-green" aria-hidden="true" />
          </>
        )}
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

/** Décompte en secondes jusqu'à la déconnexion ; « Rester » relance la session (stayActive). */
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

/** Barre latérale : logo, liens de l'espace, nom et rôle du compte, langue et déconnexion. */
function Sidebar({ account, links }) {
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
          {links.map((link) => (
            <li key={link.to}>
              <NavLink to={link.to} end={link.end}>
                <Icon name={link.icon} size={18} />
                {t(link.label)}
                {link.badge > 0 && (
                  <span className="staff-nav-badge">
                    {link.badge}
                    <span className="visually-hidden">
                      {' '}
                      {t(link.badgeKey, { count: link.badge })}
                    </span>
                  </span>
                )}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>
      <div className="staff-account">
        <p className="staff-person">
          <span className="account-avatar" aria-hidden="true">
            {name.charAt(0).toUpperCase()}
          </span>
          <span>
            {name}
            <small>{t(`roles.${account.role}`)}</small>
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
export function StaffPage({ title, kicker, intro, back, aside, children }) {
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
          {kicker && <p className="staff-kicker">{kicker}</p>}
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
