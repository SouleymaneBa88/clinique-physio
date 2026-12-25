/**
 * Toutes les routes du site, regroupées par espace : public, identité (gabarit sans menu), patient
 * (/compte), thérapeute (/espace-therapeute) et administration (/administration). L'accès réel est
 * vérifié par l'API ; les espaces du personnel redirigent seulement un rôle qui ne convient pas.
 */

import { Navigate, Route, Routes, useParams } from 'react-router-dom';

import Layout from './components/Layout.jsx';
import TherapistArea, { AdminArea } from './components/TherapistArea.jsx';
import AdminAuditPage from './pages/admin/AuditPage.jsx';
import AdminDashboardPage from './pages/admin/DashboardPage.jsx';
import AdminIncidentsPage from './pages/admin/IncidentsPage.jsx';
import AdminKnowledgePage from './pages/admin/KnowledgePage.jsx';
import AdminPrivacyPage from './pages/admin/PrivacyPage.jsx';
import AdminReportsPage from './pages/admin/ReportsPage.jsx';
import AdminRoomsPage from './pages/admin/RoomsPage.jsx';
import AdminServicesPage from './pages/admin/ServicesPage.jsx';
import StaffListPage from './pages/admin/StaffListPage.jsx';
import AccountPage from './pages/AccountPage.jsx';
import AppointmentsPage, { AppointmentPage } from './pages/AppointmentsPage.jsx';
import BookingPage from './pages/BookingPage.jsx';
import EmailRequestPage from './pages/EmailRequestPage.jsx';
import HomePage from './pages/HomePage.jsx';
import LoginPage from './pages/LoginPage.jsx';
import NewPasswordPage from './pages/NewPasswordPage.jsx';
import NotFoundPage from './pages/NotFoundPage.jsx';
import PrivacyPage from './pages/PrivacyPage.jsx';
import ProgramPage from './pages/ProgramPage.jsx';
import RegisterPage from './pages/RegisterPage.jsx';
import ReschedulePage from './pages/ReschedulePage.jsx';
import ServicesPage from './pages/ServicesPage.jsx';
import SettingsPage from './pages/SettingsPage.jsx';
import TherapistsPage from './pages/TherapistsPage.jsx';
import AvailabilityPage from './pages/therapist/AvailabilityPage.jsx';
import ExercisesPage from './pages/therapist/ExercisesPage.jsx';
import PatientRecordPage from './pages/therapist/PatientRecordPage.jsx';
import PatientsPage from './pages/therapist/PatientsPage.jsx';
import ProgramFormPage from './pages/therapist/ProgramFormPage.jsx';
import SchedulePage from './pages/therapist/SchedulePage.jsx';
import SessionPage from './pages/therapist/SessionPage.jsx';
import VerifyEmailPage from './pages/VerifyEmailPage.jsx';

/** Table des routes. Les adresses sont en français. */
export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<HomePage />} />
        <Route path="services" element={<ServicesPage />} />
        <Route path="therapeutes" element={<TherapistsPage />} />
        <Route path="reserver" element={<BookingPage />} />
        <Route path="plages/:serviceId" element={<OldSlotsLink />} />
        <Route path="compte" element={<AccountPage />} />
        <Route path="compte/rendez-vous" element={<AppointmentsPage />} />
        <Route path="compte/rendez-vous/:appointmentId" element={<AppointmentPage />} />
        <Route path="compte/rendez-vous/:appointmentId/reporter" element={<ReschedulePage />} />
        <Route path="compte/programme" element={<ProgramPage />} />
        <Route path="compte/parametres" element={<SettingsPage />} />
        <Route path="confidentialite" element={<PrivacyPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
      <Route element={<Layout bare />}>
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
      </Route>
      <Route path="espace-therapeute" element={<TherapistArea />}>
        <Route index element={<SchedulePage />} />
        <Route path="patients" element={<PatientsPage />} />
        <Route path="disponibilites" element={<AvailabilityPage />} />
        <Route path="exercices" element={<ExercisesPage />} />
        <Route path="patients/:patientId" element={<PatientRecordPage />} />
        <Route path="patients/:patientId/programme" element={<ProgramFormPage />} />
        <Route path="patients/:patientId/rendez-vous/:appointmentId" element={<SessionPage />} />
      </Route>
      <Route path="administration" element={<AdminArea />}>
        <Route index element={<AdminDashboardPage />} />
        <Route path="services" element={<AdminServicesPage />} />
        <Route path="personnel" element={<StaffListPage />} />
        <Route path="salles" element={<AdminRoomsPage />} />
        <Route path="rapports" element={<AdminReportsPage />} />
        <Route path="journal" element={<AdminAuditPage />} />
        <Route path="vie-privee" element={<AdminPrivacyPage />} />
        <Route path="incidents" element={<AdminIncidentsPage />} />
        <Route path="connaissances" element={<AdminKnowledgePage />} />
      </Route>
    </Routes>
  );
}

/** Les anciens liens de la version 0.1 mènent à l'assistant de réservation. */
function OldSlotsLink() {
  const { serviceId } = useParams();
  return <Navigate to={`/reserver?service=${encodeURIComponent(serviceId)}`} replace />;
}
