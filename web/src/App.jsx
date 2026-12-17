import { Route, Routes } from 'react-router-dom';

import Layout from './components/Layout.jsx';
import AccountPage from './pages/AccountPage.jsx';
import EmailRequestPage from './pages/EmailRequestPage.jsx';
import HomePage from './pages/HomePage.jsx';
import LoginPage from './pages/LoginPage.jsx';
import NewPasswordPage from './pages/NewPasswordPage.jsx';
import NotFoundPage from './pages/NotFoundPage.jsx';
import PrivacyPage from './pages/PrivacyPage.jsx';
import RegisterPage from './pages/RegisterPage.jsx';
import ServicesPage from './pages/ServicesPage.jsx';
import SlotsPage from './pages/SlotsPage.jsx';
import TherapistsPage from './pages/TherapistsPage.jsx';
import VerifyEmailPage from './pages/VerifyEmailPage.jsx';

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<HomePage />} />
        <Route path="services" element={<ServicesPage />} />
        <Route path="therapeutes" element={<TherapistsPage />} />
        <Route path="plages/:serviceId" element={<SlotsPage />} />
        <Route path="connexion" element={<LoginPage />} />
        <Route path="inscription" element={<RegisterPage />} />
        <Route path="verifier-courriel" element={<VerifyEmailPage />} />
        <Route
          path="renvoyer-le-lien"
          element={<EmailRequestPage key="resend" path="/auth/resend-verification" text="resend" />}
        />
        <Route
          path="mot-de-passe-oublie"
          element={<EmailRequestPage key="forgot" path="/auth/forgot-password" text="forgot" />}
        />
        <Route path="nouveau-mot-de-passe" element={<NewPasswordPage />} />
        <Route path="compte" element={<AccountPage />} />
        <Route path="confidentialite" element={<PrivacyPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}
