import { useTranslation } from 'react-i18next';

import Icon from './Icon.jsx';
import { LogoMark } from './Logo.jsx';
import { usePageHeading } from './Page.jsx';

const PROMISES = [
  ['shield', 'encrypted'],
  ['calendar', 'booking'],
  ['bell', 'reminders'],
];

/**
 * Écrans du compte (connexion, inscription, liens reçus par courriel) : un volet de marque
 * à gauche, le formulaire à droite. Sur téléphone, seul le formulaire reste, sous un bandeau.
 */
export default function AuthLayout({ title, intro, icon, children, footer }) {
  const { t } = useTranslation();
  const heading = usePageHeading(title);

  return (
    <div className="auth">
      <aside className="auth-brand band-dark">
        <div className="auth-brand-inner">
          <LogoMark tone="light" className="auth-mark" />
          <p className="auth-brand-title">{t('auth.brandTitle')}</p>
          <ul className="auth-promises">
            {PROMISES.map(([name, key]) => (
              <li key={key}>
                <span className="auth-promise-icon">
                  <Icon name={name} size={18} />
                </span>
                <span>
                  <strong>{t(`auth.promises.${key}.title`)}</strong>
                  {t(`auth.promises.${key}.body`)}
                </span>
              </li>
            ))}
          </ul>
          <p className="auth-brand-foot">
            {t('footer.emergency')} : 911 · {t('footer.infoSante')} : 811
          </p>
        </div>
      </aside>
      <div className="auth-main">
        <div className="auth-panel">
          {icon && (
            <span className="auth-icon" aria-hidden="true">
              <Icon name={icon} size={26} />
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
