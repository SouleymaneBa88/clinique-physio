/**
 * Garde de l'espace patient : sans session, renvoie à /connexion ; pour un autre rôle, à /compte.
 * Utilisé par AppointmentsPage, ProgramPage, ReschedulePage et SettingsPage.
 */

import { useTranslation } from 'react-i18next';
import { Link, Navigate, useLocation } from 'react-router-dom';

import { useAuth } from '../auth/context.js';
import Icon from './Icon.jsx';
import Loading from './Loading.jsx';
import { usePageHeading } from './Page.jsx';

/**
 * Page de l'espace patient : connexion exigée, retour à « Mon espace » en tête.
 * `children` reçoit le compte.
 */
export default function PatientArea({ title, intro, children }) {
  const { status, account } = useAuth();
  const location = useLocation();

  if (status === 'loading') return <Loading />;
  if (status !== 'ready') return <Navigate to="/connexion" replace state={{ from: location }} />;
  if (account.role !== 'patient') return <Navigate to="/compte" replace />;
  return (
    <AreaPage title={title} intro={intro}>
      {children(account)}
    </AreaPage>
  );
}

/** Mise en page commune : lien de retour vers « Mon espace », titre, introduction, contenu. */
function AreaPage({ title, intro, children }) {
  const { t } = useTranslation();
  const heading = usePageHeading(title);

  return (
    <div className="portal area">
      <div className="container portal-container">
        <Link className="area-back" to="/compte">
          <Icon name="chevronLeft" size={16} />
          {t('nav.account')}
        </Link>
        <h1 ref={heading} tabIndex={-1}>
          {title}
        </h1>
        {intro && <p className="area-intro">{intro}</p>}
        {children}
      </div>
    </div>
  );
}
