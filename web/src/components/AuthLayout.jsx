import { useTranslation } from 'react-i18next';
import { NavLink } from 'react-router-dom';

import Icon from './Icon.jsx';
import { LogoMark } from './Logo.jsx';
import { usePageHeading } from './Page.jsx';

const CHECKS = ['together', 'reminders', 'protected'];

/**
 * Écrans du compte : une carte d'accueil foncée à gauche, le formulaire à droite.
 * `tabs` affiche « Se connecter / Créer un compte » ; `welcome` choisit le texte de gauche
 * (« login » pour revenir, « signup » pour découvrir).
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
      <span className="blob blob-lime auth-blob-1" aria-hidden="true" />
      <span className="blob blob-green auth-blob-2" aria-hidden="true" />
      <div className="container auth-grid">
        <aside className="auth-aside band-dark" aria-label={t('auth.asideLabel')}>
          <span className="auth-corner" aria-hidden="true">
            <LogoMark tone="dark" />
          </span>
          <p className="auth-aside-title">{t(`auth.${welcome}.title`)}</p>
          <p className="auth-aside-text">{t(`auth.${welcome}.text`)}</p>
          <ul className="auth-checks">
            {CHECKS.map((key) => (
              <li key={key}>
                <span className="auth-check" aria-hidden="true">
                  <Icon name="check" size={13} />
                </span>
                {t(`auth.checks.${key}`)}
              </li>
            ))}
          </ul>
          <p className="auth-aside-note">{t('auth.note')}</p>
        </aside>

        <div className="auth-card">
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
          {icon && (
            <span className="auth-icon" aria-hidden="true">
              <Icon name={icon} size={24} />
            </span>
          )}
          <h1 ref={heading} tabIndex={-1}>
            {title}
          </h1>
          {intro && <p className="auth-intro">{intro}</p>}
          {children}
          {footer && <div className="auth-footer">{footer}</div>}
        </div>
      </div>
    </div>
  );
}
