/**
 * Dossier d'un patient (B-CLN-01, B-EXE-04), adresse /espace-therapeute/patients/:patientId.
 * Routes : GET /therapist/patients/{id}, /appointments et /programs (api/app/routers/therapist.py,
 * services/patients.py et programs.py). Sans relation de soins, l'API répond 404 (B-AUTH-05,
 * services/care.py) ; chaque accès est journalisé.
 */

import { useTranslation } from 'react-i18next';
import { Link, useLocation, useParams } from 'react-router-dom';

import { isId } from '../../api/me.js';
import { usePatientHistory, usePatientPrograms, usePatientRecord } from '../../api/therapist.js';
import { THERAPIST_HOME } from '../../auth/context.js';
import Icon from '../../components/Icon.jsx';
import Loading from '../../components/Loading.jsx';
import QueryState from '../../components/QueryState.jsx';
import { StaffPage } from '../../components/TherapistArea.jsx';
import { ageOn, capitalize, clinicDay, formatDate, formatTime } from '../../dates.js';
import AdherenceChart from './AdherenceChart.jsx';

/** Dossier d'un patient suivi : coordonnées, rendez-vous et programmes. */
export default function PatientRecordPage() {
  const { t } = useTranslation();
  const { patientId } = useParams();
  const record = usePatientRecord(patientId);
  const back = { to: `${THERAPIST_HOME}/patients`, label: t('staff.patients.title') };

  // Inconnu ou patient d'un collègue : l'API répond de la même façon, la page aussi.
  if (!isId(patientId) || record.error?.code === 'patient_not_found') {
    return (
      <StaffPage title={t('staff.record.notFound')} back={back}>
        <p className="area-card">{t('staff.record.notFoundHint')}</p>
      </StaffPage>
    );
  }
  if (record.isPending) return <Loading />;
  if (record.isError) {
    return (
      <StaffPage title={t('staff.record.title')} back={back}>
        <QueryState query={record}>{() => null}</QueryState>
      </StaffPage>
    );
  }

  const patient = record.data;
  return (
    <StaffPage
      title={`${patient.first_name} ${patient.last_name}`}
      intro={t('staff.patients.years', { count: ageOn(patient.date_of_birth) })}
      back={back}
      aside={
        <p className="staff-logged">
          <Icon name="shield" size={16} />
          {t('staff.record.logged')}
        </p>
      }
    >
      <div className="staff-grid">
        <div>
          <History patientId={patient.id} />
        </div>
        <div>
          <Contact patient={patient} />
          <Programs patientId={patient.id} />
        </div>
      </div>
    </StaffPage>
  );
}

/** Coordonnées du patient et son contact d'urgence. */
function Contact({ patient }) {
  const { t, i18n } = useTranslation();
  const contact = patient.emergency_contact;

  return (
    <section className="area-card" aria-labelledby="coordonnees">
      <h2 id="coordonnees">{t('staff.record.contact')}</h2>
      <dl className="staff-details">
        <dt>{t('fields.date_of_birth')}</dt>
        <dd>{formatDate(patient.date_of_birth, i18n.language)}</dd>
        <dt>{t('fields.phone')}</dt>
        <dd>
          <a href={`tel:${patient.phone}`}>{patient.phone}</a>
        </dd>
        <dt>{t('staff.record.emergency')}</dt>
        <dd>
          {contact ? (
            <>
              {contact.name} · <a href={`tel:${contact.phone}`}>{contact.phone}</a>
            </>
          ) : (
            t('staff.record.none')
          )}
        </dd>
      </dl>
    </section>
  );
}

/** Ses rendez-vous avec ce thérapeute ; chacun ouvre la séance et sa note. */
function History({ patientId }) {
  const { t, i18n } = useTranslation();
  const history = usePatientHistory(patientId);

  return (
    <section className="area-card" aria-labelledby="historique">
      <h2 id="historique">{t('staff.record.history')}</h2>
      <QueryState query={history}>
        {(page) =>
          page.items.length === 0 ? (
            <p>{t('staff.record.noHistory')}</p>
          ) : (
            <>
              <ol className="staff-history">
                {page.items.map((visit) => (
                  <li key={visit.id}>
                    <p>
                      <Link
                        className="staff-visit-link"
                        to={`${THERAPIST_HOME}/patients/${patientId}/rendez-vous/${visit.id}`}
                      >
                        {formatDate(clinicDay(visit.start), i18n.language)},{' '}
                        {formatTime(visit.start, i18n.language)}
                      </Link>
                      <small>
                        {visit[`service_name_${i18n.language}`]} · {visit.therapist_name}
                      </small>
                    </p>
                    <p className={`status-badge status-${visit.status}`}>
                      {capitalize(t(`portal.status.${visit.status}`, visit.status))}
                    </p>
                  </li>
                ))}
              </ol>
              {page.total > page.items.length && (
                <p className="muted">
                  {t('staff.record.moreHistory', { count: page.items.length })}
                </p>
              )}
            </>
          )
        }
      </QueryState>
    </section>
  );
}

/**
 * Ses programmes d'exercices, l'adhésion du programme en cours (AdherenceChart) et le lien pour en
 * attribuer un nouveau.
 */
function Programs({ patientId }) {
  const { t, i18n } = useTranslation();
  const programs = usePatientPrograms(patientId);
  const assigned = useLocation().state?.programAssigned;
  const formPath = `${THERAPIST_HOME}/patients/${patientId}/programme`;

  return (
    <section className="area-card staff-program" aria-labelledby="programme">
      <div className="staff-card-head">
        <h2 id="programme">{t('staff.record.program')}</h2>
        {programs.data?.length > 0 && (
          <Link
            className="staff-card-action"
            to={formPath}
            aria-label={t('staff.record.editProgramLabel')}
          >
            {t('staff.record.editProgram')}
          </Link>
        )}
      </div>
      {assigned && (
        <p className="staff-assigned" role="status">
          <Icon name="check" size={16} />
          {t('staff.record.assigned')}
        </p>
      )}
      <QueryState query={programs}>
        {(list) => {
          const [program] = list;
          if (!program) {
            return (
              <>
                <p>{t('staff.record.noProgram')}</p>
                <Link className="button button-lime" to={formPath}>
                  <Icon name="plus" size={16} />
                  {t('staff.record.newProgram')}
                </Link>
              </>
            );
          }
          return (
            <>
              <p className="muted">
                {t('staff.record.programDates', {
                  start: formatDate(program.start_date, i18n.language),
                  end: formatDate(program.end_date, i18n.language),
                  therapist: program.therapist_name,
                })}
              </p>
              <ul className="staff-exercises">
                {program.items.map((item) => (
                  <li key={item.id}>
                    <span>{item[`name_${i18n.language}`]}</span>
                    <span>
                      {t('portal.program.dose', { sets: item.sets, reps: item.reps })} ·{' '}
                      {t('staff.record.frequency', { count: item.frequency })}
                    </span>
                  </li>
                ))}
              </ul>
              {/* Texte brut : les consignes ne sont jamais interprétées comme du HTML. */}
              {program.notes && <p className="program-instructions">{program.notes}</p>}
              <AdherenceChart weeks={program.adherence} />
              {list.length > 1 && (
                <p className="muted">
                  {t('staff.record.olderPrograms', { count: list.length - 1 })}
                </p>
              )}
            </>
          );
        }}
      </QueryState>
    </section>
  );
}
