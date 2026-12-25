/**
 * Bibliothèque d'exercices (B-EXE-01), adresse /espace-therapeute/exercices. Route : GET
 * /therapist/exercises (api/app/routers/therapist.py, services/programs.py), via api/therapist.js.
 */

import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';

import { useExerciseLibrary } from '../../api/therapist.js';
import { THERAPIST_HOME } from '../../auth/context.js';
import QueryState from '../../components/QueryState.jsx';
import { StaffPage } from '../../components/TherapistArea.jsx';
import { matches } from '../../search.js';

/** Bibliothèque d'exercices de la clinique, telle que les patients la lisent dans leur programme. */
export default function ExercisesPage() {
  const { t } = useTranslation();
  const library = useExerciseLibrary();
  const [search, setSearch] = useState('');

  return (
    <StaffPage title={t('staff.exercises.title')} intro={t('staff.exercises.intro')}>
      <QueryState query={library}>
        {(exercises) => {
          const found = exercises.filter((exercise) =>
            matches(
              search,
              exercise.name_fr,
              exercise.name_en,
              exercise.description_fr,
              exercise.description_en,
            ),
          );
          return (
            <>
              <div className="exercise-tools">
                <div className="field">
                  <label htmlFor="recherche">{t('staff.exercises.search')}</label>
                  <input
                    id="recherche"
                    type="search"
                    value={search}
                    aria-describedby="nombre-exercices"
                    onChange={(event) => setSearch(event.target.value)}
                  />
                </div>
                <p className="muted" id="nombre-exercices" role="status">
                  {t('staff.exercises.count', { count: found.length, total: exercises.length })}
                </p>
              </div>
              <p className="exercise-assign">
                {t('staff.exercises.assignHint')}{' '}
                <Link to={`${THERAPIST_HOME}/patients`}>{t('staff.exercises.assignLink')}</Link>
              </p>
              {found.length === 0 ? (
                <p className="area-card">
                  {t(exercises.length ? 'staff.exercises.noMatch' : 'staff.exercises.empty')}
                </p>
              ) : (
                <ul className="exercise-grid">
                  {found.map((exercise) => (
                    <ExerciseCard key={exercise.id} exercise={exercise} />
                  ))}
                </ul>
              )}
            </>
          );
        }}
      </QueryState>
    </StaffPage>
  );
}

/** Un exercice : nom et consignes dans la langue de l'interface, et son nom dans l'autre langue. */
function ExerciseCard({ exercise }) {
  const { t, i18n } = useTranslation();
  const language = i18n.language;
  const other = language === 'fr' ? 'en' : 'fr';
  const headingId = `exercice-${exercise.id}`;
  const instructions = exercise[`instructions_${language}`];

  return (
    <li className="area-card exercise-card" aria-labelledby={headingId}>
      <h2 id={headingId}>{exercise[`name_${language}`]}</h2>
      <p className="exercise-other" lang={other}>
        {exercise[`name_${other}`]}
      </p>
      <p className="exercise-dose">
        {t('staff.exercises.dose', {
          dose: t('portal.program.dose', {
            sets: exercise.default_sets,
            reps: exercise.default_reps,
          }),
        })}
      </p>
      {/* Texte brut : rien n'est interprété comme du HTML. */}
      <p>{exercise[`description_${language}`]}</p>
      {instructions && (
        <details className="exercise-details">
          <summary>{t('staff.exercises.instructions')}</summary>
          <p className="program-instructions">{instructions}</p>
        </details>
      )}
    </li>
  );
}
