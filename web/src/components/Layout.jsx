/**
 * Gabarit des pages publiques et de l'espace patient : en-tête, contenu, pied de page et assistant.
 * Les espaces du personnel utilisent TherapistArea.jsx à la place. Routes déclarées dans App.jsx.
 */

import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom';

import { accountHome, useAuth } from '../auth/context.js';
import { CLINIC } from '../clinic.js';
import ChatWidget from './ChatWidget.jsx';
import Icon from './Icon.jsx';
import Logo from './Logo.jsx';
import ServiceStatus from './ServiceStatus.jsx';

/**
 * Gabarit du site. `bare` retire l'en-tête et le pied : les écrans du compte occupent
 * toute la page et portent eux-mêmes le retour au site et le choix de langue.
 */
export default function Layout({ bare = false }) {
  const { t } = useTranslation();
  useScrollOnNavigation();

  return (
    <>
      <a className="skip-link" href="#contenu">
        {t('nav.skip')}
      </a>
      {!bare && <Header />}
      <main id="contenu" tabIndex={-1}>
        <Outlet />
      </main>
      {!bare && <Footer />}
      {!bare && <ChatWidget />}
    </>
  );
}

/**
 * En-tête : logo, menu (repliable sur mobile, Échap ferme), langue FR / EN, et connexion ou accès
 * au compte selon la session.
 */
function Header() {
  const { t, i18n } = useTranslation();
  const { status, account, logOut } = useAuth();
  const [open, setOpen] = useState(false);
  const otherLanguage = i18n.language === 'fr' ? 'en' : 'fr';
  const { pathname } = useLocation();
  const scrolled = useScrolled();
  // Sur l'accueil, l'en-tête est posé sur la vidéo, puis devient foncé dès qu'on défile.
  const overlay = pathname === '/' && !scrolled && !open;

  useEffect(() => {
    if (!open) return undefined;
    const close = (event) => event.key === 'Escape' && setOpen(false);
    window.addEventListener('keydown', close);
    return () => window.removeEventListener('keydown', close);
  }, [open]);

  return (
    <header className={overlay ? 'site-header overlay' : 'site-header'}>
      <div className="container header-bar">
        <Link className="brand" to="/" aria-label={t('nav.home')}>
          <Logo tone="light" />
        </Link>
        <button
          type="button"
          className="menu-toggle"
          aria-expanded={open}
          aria-controls="menu-principal"
          onClick={() => setOpen(!open)}
        >
          <Icon name={open ? 'close' : 'menu'} size={22} />
          <span className="visually-hidden">{t('nav.menu')}</span>
        </button>
        <nav
          id="menu-principal"
          className={open ? 'site-nav open' : 'site-nav'}
          aria-label={t('nav.main')}
          // Le menu mobile se referme dès qu'on suit un lien.
          onClick={(event) => event.target.closest('a') && setOpen(false)}
        >
          <ul className="nav-links">
            <li>
              <NavLink to="/services">{t('nav.services')}</NavLink>
            </li>
            <li>
              <NavLink to="/therapeutes">{t('nav.therapists')}</NavLink>
            </li>
            <li>
              <Link to="/#nous-trouver">{t('nav.findUs')}</Link>
            </li>
          </ul>
          <div className="nav-actions">
            <button
              type="button"
              className="pill pill-ghost pill-small"
              lang={otherLanguage}
              aria-label={t('nav.switchLanguage')}
              onClick={() => i18n.changeLanguage(otherLanguage)}
            >
              {otherLanguage.toUpperCase()}
            </button>
            {status === 'ready' ? (
              <>
                <NavLink className="pill pill-outline account-chip" to={accountHome(account)}>
                  {account.first_name ? (
                    <>
                      <span className="account-avatar" aria-hidden="true">
                        {account.first_name.charAt(0).toUpperCase()}
                      </span>
                      {account.first_name}
                      <span className="visually-hidden"> · {t('nav.account')}</span>
                    </>
                  ) : (
                    t('nav.account')
                  )}
                </NavLink>
                <button type="button" className="pill pill-ghost" onClick={logOut}>
                  {t('nav.logout')}
                </button>
              </>
            ) : (
              <NavLink
                className="pill pill-outline"
                to="/connexion"
                aria-label={t('nav.loginLabel')}
              >
                {t('nav.login')}
              </NavLink>
            )}
            <Link className="pill pill-lime" to="/reserver">
              {t('nav.book')}
            </Link>
          </div>
        </nav>
      </div>
    </header>
  );
}

/**
 * Pied de page : adresse, téléphone, heures d'ouverture, liens et état de l'API (ServiceStatus).
 */
function Footer() {
  const { t } = useTranslation();
  const { pathname } = useLocation();
  const { status, account } = useAuth();

  return (
    <footer className="site-footer">
      <div className="container">
        <div className="footer-grid">
          <div>
            <Logo tone="light" />
            <p className="footer-tagline">{t('footer.tagline')}</p>
          </div>
          <div>
            <h2>{t('footer.clinic')}</h2>
            <address>
              {CLINIC.street}
              <br />
              {CLINIC.city}
              <br />
              <a href={CLINIC.phoneHref}>{CLINIC.phone}</a>
            </address>
          </div>
          <div>
            <h2>{t('footer.hours')}</h2>
            <p>
              {t('footer.weekdays')}
              <br />
              {t('footer.weekend')}
              <br />
              {t('footer.timezone')}
            </p>
          </div>
          <div>
            <h2>{t('footer.links')}</h2>
            <ul>
              <li>
                <Link to="/services">{t('nav.services')}</Link>
              </li>
              <li>
                <Link to="/therapeutes">{t('nav.therapists')}</Link>
              </li>
              <li>
                {status === 'ready' ? (
                  <Link to={accountHome(account)}>{t('nav.account')}</Link>
                ) : (
                  <Link to="/connexion" aria-label={t('nav.loginLabel')}>
                    {t('nav.login')}
                  </Link>
                )}
              </li>
              <li>
                <Link to="/confidentialite">{t('nav.privacy')}</Link>
              </li>
            </ul>
          </div>
        </div>
        <div className="footer-bottom">
          <p>{t('footer.fictional')}</p>
          {/* Sur l'accueil seulement : l'API gratuite se met en veille, autant le dire tout de suite. */}
          {pathname === '/' && <ServiceStatus />}
          <p>
            {t('footer.emergency')} : <a href="tel:911">911</a> · {t('footer.infoSante')} :{' '}
            <a href="tel:811">811</a>
          </p>
        </div>
      </div>
    </footer>
  );
}

/** Vrai dès que la page a défilé de quelques pixels. */
function useScrolled() {
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    const update = () => setScrolled(window.scrollY > 24);
    update();
    window.addEventListener('scroll', update, { passive: true });
    return () => window.removeEventListener('scroll', update);
  }, []);

  return scrolled;
}

/** Amène la section visée par une ancre (#nous-trouver). Le titre de page gère le reste. */
function useScrollOnNavigation() {
  const { pathname, hash } = useLocation();

  useEffect(() => {
    if (hash) document.getElementById(hash.slice(1))?.scrollIntoView?.({ block: 'start' });
  }, [pathname, hash]);
}
