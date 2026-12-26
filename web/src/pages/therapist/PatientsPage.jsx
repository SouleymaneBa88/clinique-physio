/**
 * Patients suivis (B-CLN-01), adresse /espace-therapeute/patients. Route : GET /therapist/patients,
 * paginée (api/app/routers/therapist.py, services/patients.py).
 */

import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';

import { PAGE_SIZE, useCarePatients } from '../../api/therapist.js';
import { THERAPIST_HOME } from '../../auth/context.js';
import QueryState from '../../components/QueryState.jsx';
import { StaffPage } from '../../components/TherapistArea.jsx';
import { ageOn, clinicDay, formatDate } from '../../dates.js';

/** Les patients liés par une relation de soins, par nom. */
export default function PatientsPage() {
  const { t } = useTranslation();
  const [page, setPage] = useState(0);
  const patients = useCarePatients(page);

  return (
    <StaffPage title={t('staff.patients.title')} intro={t('staff.patients.intro')}>
      <QueryState query={patients}>
        {(data) =>
          data.total === 0 ? (
            <p className="area-card">{t('staff.patients.empty')}</p>
          ) : (
            <>
              <PatientTable patients={data.items} />
              {data.total > PAGE_SIZE && (
                <nav className="staff-pages" aria-label={t('staff.patients.pages')}>
                  <button
                    type="button"
                    className="button button-outline"
                    disabled={page === 0}
                    onClick={() => setPage(page - 1)}
                  >
                    {t('staff.patients.previous')}
                  </button>
                  <p aria-live="polite">
                    {t('staff.patients.range', {
                      from: page * PAGE_SIZE + 1,
                      to: page * PAGE_SIZE + data.items.length,
                      total: data.total,
                    })}
                  </p>
                  <button
                    type="button"
                    className="button button-outline"
                    disabled={(page + 1) * PAGE_SIZE >= data.total}
                    onClick={() => setPage(page + 1)}
                  >
                    {t('staff.patients.next')}
                  </button>
                </nav>
              )}
            </>
          )
        }
      </QueryState>
    </StaffPage>
  );
}

/** Tableau des patients : nom, âge, dernière et prochaine visite ; chaque nom ouvre le dossier. */
function PatientTable({ patients }) {
  const { t, i18n } = useTranslation();
  const visit = (instant) => (instant ? formatDate(clinicDay(instant), i18n.language) : '—');

  return (
    <div className="staff-table-wrap">
      <table className="staff-table">
        <caption className="visually-hidden">{t('staff.patients.title')}</caption>
        <thead>
          <tr>
            <th scope="col">{t('staff.patients.name')}</th>
            <th scope="col">{t('staff.patients.age')}</th>
            <th scope="col">{t('staff.patients.lastVisit')}</th>
            <th scope="col">{t('staff.patients.nextVisit')}</th>
          </tr>
        </thead>
        <tbody>
          {patients.map((patient) => (
            <tr key={patient.id}>
              <th scope="row">
                <Link to={`${THERAPIST_HOME}/patients/${patient.id}`}>
                  {patient.last_name}, {patient.first_name}
                </Link>
              </th>
              <td>{t('staff.patients.years', { count: ageOn(patient.date_of_birth) })}</td>
              <td>{visit(patient.last_visit)}</td>
              <td>{visit(patient.next_visit)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
