/**
 * Gabarit des écrans du compte (connexion, inscription, liens par courriel). Utilisé par LoginPage,
 * RegisterPage, EmailRequestPage, NewPasswordPage, VerifyEmailPage et InboxNotice.
 */

import { useTranslation } from 'react-i18next';
import { Link, NavLink } from 'react-router-dom';

import { CLINIC } from '../clinic.js';
import Icon from './Icon.jsx';
import Logo from './Logo.jsx';
import { usePageHeading } from './Page.jsx';

const CHECKS = ['together', 'reminders', 'protected'];
const LANGUAGES = ['fr', 'en'];

/**
 * Écrans du compte, en pleine page : un panneau foncé à gauche, le formulaire à droite
 * avec le retour au site et le choix de langue. `tabs` affiche « Se connecter / Créer un
 * compte » ; `welcome` choisit le texte de gauche (« login » ou « signup »).
 */
export default function AuthLayout({
  title,
  intro,
  icon,
  tabs,
  welcome = 'login',
  children,
  footer,
}) {
  const { t } = useTranslation();
  const heading = usePageHeading(title);

  return (
    <div className="auth">
      <aside className="auth-aside" aria-label={t('auth.asideLabel')}>
        <Link className="auth-brand" to="/" aria-label={t('nav.home')}>
          <Logo tone="light" />
        </Link>
        <AsideArt />

        <div className="auth-aside-body">
          <p className="auth-aside-title">{t(`auth.${welcome}.title`)}</p>
          <p className="auth-aside-text">{t(`auth.${welcome}.text`)}</p>
          <div className="auth-perks">
            <p className="auth-perks-title">{t('auth.perksTitle')}</p>
            <ul className="auth-checks">
              {CHECKS.map((key) => (
                <li key={key}>
                  <Icon name="check" size={16} />
                  {t(`auth.checks.${key}`)}
                </li>
              ))}
            </ul>
            <p className="auth-perks-note">{t('auth.note')}</p>
          </div>
        </div>

        <p className="auth-aside-foot">
          {CLINIC.street}, {CLINIC.city} · {t('home.findUs.metroShort')}
        </p>
      </aside>

      <div className="auth-main">
        <div className="auth-top">
          <Link className="auth-back" to="/">
            <Icon name="chevronLeft" size={16} />
            {t('auth.back')}
          </Link>
          <LanguageSwitch />
        </div>

        <div className="auth-card">
          {icon && (
            <span className="auth-icon" aria-hidden="true">
              <Icon name={icon} size={24} />
            </span>
          )}
          <h1 ref={heading} tabIndex={-1}>
            {title}
          </h1>
          {intro && <p className="auth-intro">{intro}</p>}
          {tabs && (
            <nav className="auth-tabs" aria-label={t('auth.tabsLabel')}>
              <NavLink to="/connexion" replace>
                {t('auth.tabs.login')}
              </NavLink>
              <NavLink to="/inscription" replace>
                {t('auth.tabs.signup')}
              </NavLink>
            </nav>
          )}
          {children}
          {footer && <div className="auth-footer">{footer}</div>}
        </div>

        <div className="auth-bottom">
          <p>{t('auth.copyright')}</p>
          <Link to="/confidentialite">{t('nav.privacy')}</Link>
        </div>
      </div>
    </div>
  );
}

/** FR / EN : la langue en cours est marquée, l'autre se choisit d'un clic. */
function LanguageSwitch() {
  const { t, i18n } = useTranslation();
  const names = { fr: 'Français', en: 'English' };

  return (
    <div className="language-switch" role="group" aria-label={t('auth.language')}>
      {LANGUAGES.map((code) => (
        <button
          key={code}
          type="button"
          className="language-option"
          lang={code}
          aria-label={names[code]}
          aria-pressed={i18n.language === code}
          onClick={() => i18n.changeLanguage(code)}
        >
          {code.toUpperCase()}
        </button>
      ))}
    </div>
  );
}

/** Le goniomètre du logo, agrandi en traits fins, comme un relief derrière le texte. */
function AsideArt() {
  return (
    <svg className="auth-art" viewBox="0 0 600 600" aria-hidden="true" focusable="false">
      <g fill="none" stroke="currentColor" strokeLinecap="round">
        <path d="M80 520 L300 168" strokeWidth="2" />
        <path d="M80 520 L560 520" strokeWidth="2" />
        <path d="M374 520 A294 294 0 0 0 236 270" strokeWidth="1.5" />
        <path d="M470 520 A390 390 0 0 0 286 190" strokeWidth="1" />
        <path d="M278 520 A198 198 0 0 0 185 352" strokeWidth="1" />
        <circle cx="80" cy="520" r="34" strokeWidth="2" />
      </g>
    </svg>
  );
}
