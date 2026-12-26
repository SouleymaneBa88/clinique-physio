/**
 * Attribuer un programme d'exercices (B-EXE-02), adresse /espace-
 * therapeute/patients/:patientId/programme. Routes : GET /therapist/exercises, GET et POST
 * /therapist/patients/{id}/programs (api/app/routers/therapist.py, services/programs.py).
 */

import { useId, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useNavigate, useParams } from 'react-router-dom';

import { isId } from '../../api/me.js';
import {
  useAssignProgram,
  useExerciseLibrary,
  usePatientPrograms,
  usePatientRecord,
} from '../../api/therapist.js';
import { THERAPIST_HOME } from '../../auth/context.js';
import Icon from '../../components/Icon.jsx';
import Loading from '../../components/Loading.jsx';
import QueryState from '../../components/QueryState.jsx';
import { StaffPage } from '../../components/TherapistArea.jsx';
import { addDays, clinicToday, formatDate } from '../../dates.js';
import { matches } from '../../search.js';

// Limites de l'API (schemas/programs.py).
export const LIMITS = {
  items: 20,
  startDays: 60,
  weeks: [1, 52],
  sets: [1, 10],
  reps: [1, 100],
  frequency: [1, 14],
  notes: 2000,
};
const DEFAULT_WEEKS = 6;
const DEFAULT_FREQUENCY = 7;

/** Nouveau programme d'exercices pour un patient suivi, prérempli avec le précédent. */
export default function ProgramFormPage() {
  const { t } = useTranslation();
  const { patientId } = useParams();
  const record = usePatientRecord(patientId);
  const programs = usePatientPrograms(patientId);
  const library = useExerciseLibrary();
  const recordPath = `${THERAPIST_HOME}/patients/${patientId}`;
  const patientName = record.data && `${record.data.first_name} ${record.data.last_name}`;
  const back = { to: recordPath, label: patientName ?? t('staff.record.title') };

  if (!isId(patientId) || record.error?.code === 'patient_not_found') {
    return (
      <StaffPage title={t('staff.record.notFound')} back={back}>
        <p className="area-card">{t('staff.record.notFoundHint')}</p>
      </StaffPage>
    );
  }
  const queries = [record, programs, library];
  if (queries.some((query) => query.isPending)) return <Loading />;
  const failed = queries.find((query) => query.isError);
  if (failed) {
    return (
      <StaffPage title={t('staff.program.title')} back={back}>
        <QueryState query={failed}>{() => null}</QueryState>
      </StaffPage>
    );
  }

  return (
    <StaffPage title={t('staff.program.title')} intro={patientName} back={back}>
      <ProgramForm
        patientId={patientId}
        previous={programs.data[0]}
        library={library.data}
        recordPath={recordPath}
      />
    </StaffPage>
  );
}

/** Valeurs de départ : le programme précédent, sans les exercices retirés de la bibliothèque. */
function startingValues(previous, library) {
  const known = new Set(library.map((exercise) => exercise.id));
  const items = (previous?.items ?? [])
    .filter((item) => known.has(item.exercise_id))
    .map((item) => ({
      exerciseId: item.exercise_id,
      sets: String(item.sets),
      reps: String(item.reps),
      frequency: String(item.frequency),
    }));
  return {
    startDate: clinicToday(),
    weeks: String(previous?.weeks ?? DEFAULT_WEEKS),
    notes: previous?.notes ?? '',
    items,
    dropped: (previous?.items.length ?? 0) - items.length,
  };
}

/** Texte d'un champ vers un entier ; NaN s'il ne contient pas que des chiffres. */
const whole = (text) => (/^\d+$/.test(text) ? Number(text) : NaN);
/** Vrai si le texte est un entier entre les deux bornes comprises. */
const within = (text, [low, high]) => {
  const value = whole(text);
  return value >= low && value <= high;
};

/**
 * Le formulaire : dates, fréquence, exercices choisis et leur dose. Tout est vérifié avant l'envoi
 * avec les limites de l'API ; ensuite, retour au dossier.
 */
function ProgramForm({ patientId, previous, library, recordPath }) {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const assign = useAssignProgram(patientId);
  const [start] = useState(() => startingValues(previous, library));
  const [startDate, setStartDate] = useState(start.startDate);
  const [weeks, setWeeks] = useState(start.weeks);
  const [notes, setNotes] = useState(start.notes);
  const [items, setItems] = useState(start.items);
  const [submitted, setSubmitted] = useState(false);
  const language = i18n.language;
  const byId = new Map(library.map((exercise) => [exercise.id, exercise]));
  const today = clinicToday();
  const lastStart = addDays(today, LIMITS.startDays);

  const problems = {
    items: items.length === 0 ? t('staff.program.errors.noItem') : null,
    startDate:
      /^\d{4}-\d{2}-\d{2}$/.test(startDate) && startDate >= today && startDate <= lastStart
        ? null
        : t('staff.program.errors.startDate', { date: formatDate(lastStart, language) }),
    weeks: within(weeks, LIMITS.weeks) ? null : t('staff.program.errors.weeks'),
  };
  const itemProblem = (item) =>
    within(item.sets, LIMITS.sets) &&
    within(item.reps, LIMITS.reps) &&
    within(item.frequency, LIMITS.frequency)
      ? null
      : t('staff.program.errors.dose');
  const valid = !Object.values(problems).some(Boolean) && !items.some(itemProblem);
  const shown = (problem) => (submitted ? problem : null);

  const change = (index, field, value) =>
    setItems(items.map((item, at) => (at === index ? { ...item, [field]: value } : item)));
  const move = (index, step) => {
    const next = [...items];
    [next[index], next[index + step]] = [next[index + step], next[index]];
    setItems(next);
  };
  const add = (exercise) =>
    setItems([
      ...items,
      {
        exerciseId: exercise.id,
        sets: String(exercise.default_sets),
        reps: String(exercise.default_reps),
        frequency: String(DEFAULT_FREQUENCY),
      },
    ]);

  function submit(event) {
    event.preventDefault();
    setSubmitted(true);
    if (!valid) return;
    assign.mutate(
      {
        start_date: startDate,
        weeks: whole(weeks),
        notes: notes.trim() || null,
        items: items.map((item) => ({
          exercise_id: item.exerciseId,
          sets: whole(item.sets),
          reps: whole(item.reps),
          frequency: whole(item.frequency),
        })),
      },
      { onSuccess: () => navigate(recordPath, { state: { programAssigned: true } }) },
    );
  }

  // Seulement pour une date et une durée valides : une date vide ou partielle ne se calcule pas.
  const endDate =
    problems.startDate || problems.weeks ? null : addDays(startDate, whole(weeks) * 7 - 1);
  const chosen = new Set(items.map((item) => item.exerciseId));

  return (
    <form className="assign-form" noValidate onSubmit={submit}>
      {previous && <p className="assign-replace">{t('staff.program.replaces')}</p>}
      {start.dropped > 0 && (
        <p className="muted">{t('staff.program.dropped', { count: start.dropped })}</p>
      )}
      <div className="staff-grid">
        <section className="area-card" aria-labelledby="exercices-choisis">
          <h2 id="exercices-choisis">
            {t('staff.program.chosen', { count: items.length, max: LIMITS.items })}
          </h2>
          {items.length === 0 ? (
            <p>{t('staff.program.empty')}</p>
          ) : (
            <ol className="assign-items">
              {items.map((item, index) => (
                <ChosenItem
                  key={item.exerciseId}
                  item={item}
                  name={byId.get(item.exerciseId)[`name_${language}`]}
                  first={index === 0}
                  last={index === items.length - 1}
                  problem={shown(itemProblem(item))}
                  onChange={(field, value) => change(index, field, value)}
                  onMove={(step) => move(index, step)}
                  onRemove={() => setItems(items.filter((_, at) => at !== index))}
                />
              ))}
            </ol>
          )}
          <FieldProblem problem={shown(problems.items)} />
        </section>
        <Library
          library={library}
          chosen={chosen}
          full={items.length >= LIMITS.items}
          onAdd={add}
        />
      </div>

      <section className="area-card" aria-labelledby="periode">
        <h2 id="periode">{t('staff.program.period')}</h2>
        <div className="field-row">
          <div className="field">
            <label htmlFor="debut">{t('staff.program.startDate')}</label>
            <input
              id="debut"
              type="date"
              min={today}
              max={lastStart}
              value={startDate}
              aria-invalid={shown(problems.startDate) ? true : undefined}
              aria-describedby="debut-erreur"
              onChange={(event) => setStartDate(event.target.value)}
            />
            <FieldProblem id="debut-erreur" problem={shown(problems.startDate)} />
          </div>
          <div className="field">
            <label htmlFor="semaines">{t('staff.program.weeks')}</label>
            <input
              id="semaines"
              type="number"
              inputMode="numeric"
              min={LIMITS.weeks[0]}
              max={LIMITS.weeks[1]}
              value={weeks}
              aria-invalid={shown(problems.weeks) ? true : undefined}
              aria-describedby="semaines-aide"
              onChange={(event) => setWeeks(event.target.value)}
            />
            <p className="hint" id="semaines-aide">
              {endDate
                ? t('staff.program.until', { date: formatDate(endDate, language) })
                : t('staff.program.weeksHint')}
            </p>
            <FieldProblem problem={shown(problems.weeks)} />
          </div>
        </div>
        <div className="field">
          <label htmlFor="consignes">{t('staff.program.notes')}</label>
          <textarea
            id="consignes"
            className="assign-notes-input"
            rows={4}
            maxLength={LIMITS.notes}
            aria-describedby="consignes-aide"
            value={notes}
            onChange={(event) => setNotes(event.target.value)}
          />
          <p className="hint" id="consignes-aide">
            {t('staff.program.notesHint', { count: notes.length, max: LIMITS.notes })}
          </p>
        </div>
      </section>

      {assign.error && <SubmitError error={assign.error} />}
      {submitted && !valid && (
        <p className="field-error" role="alert">
          <Icon name="alert" size={16} />
          {t('staff.program.errors.fix')}
        </p>
      )}
      <div className="soap-actions">
        <button type="submit" className="button button-dark" disabled={assign.isPending}>
          {t('staff.program.submit')}
        </button>
        <button
          type="button"
          className="button button-outline"
          onClick={() => navigate(recordPath)}
        >
          {t('staff.program.cancel')}
        </button>
      </div>
    </form>
  );
}

/** Un exercice choisi : séries, répétitions et fois par semaine ; monter, descendre ou retirer. */
function ChosenItem({ item, name, first, last, problem, onChange, onMove, onRemove }) {
  const { t } = useTranslation();
  const id = useId();
  const field = (key, limits) => (
    <div className="assign-dose">
      <label htmlFor={`${id}-${key}`}>{t(`staff.program.${key}`)}</label>
      <input
        id={`${id}-${key}`}
        type="number"
        inputMode="numeric"
        min={limits[0]}
        max={limits[1]}
        value={item[key]}
        aria-invalid={problem && !within(item[key], limits) ? true : undefined}
        onChange={(event) => onChange(key, event.target.value)}
      />
    </div>
  );

  return (
    <li className="assign-item">
      <div className="assign-item-head">
        <strong>{name}</strong>
        <div className="assign-item-tools">
          <button
            type="button"
            className="assign-tool"
            disabled={first}
            aria-label={t('staff.program.up', { name })}
            onClick={() => onMove(-1)}
          >
            ↑
          </button>
          <button
            type="button"
            className="assign-tool"
            disabled={last}
            aria-label={t('staff.program.down', { name })}
            onClick={() => onMove(1)}
          >
            ↓
          </button>
          <button
            type="button"
            className="assign-tool"
            aria-label={t('staff.program.remove', { name })}
            onClick={onRemove}
          >
            <Icon name="close" size={16} />
          </button>
        </div>
      </div>
      <div className="assign-doses">
        {field('sets', LIMITS.sets)}
        {field('reps', LIMITS.reps)}
        {field('frequency', LIMITS.frequency)}
      </div>
      <FieldProblem problem={problem} />
    </li>
  );
}

/** Recherche dans la bibliothèque (noms FR et EN) et ajout au programme. */
function Library({ library, chosen, full, onAdd }) {
  const { t, i18n } = useTranslation();
  const [search, setSearch] = useState('');
  const language = i18n.language;
  const found = library.filter((exercise) => matches(search, exercise.name_fr, exercise.name_en));

  return (
    <section className="area-card" aria-labelledby="bibliotheque">
      <h2 id="bibliotheque">{t('staff.program.library')}</h2>
      <div className="field">
        <label htmlFor="recherche-exercice">{t('staff.program.search')}</label>
        <input
          id="recherche-exercice"
          type="search"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
      </div>
      {full && <p className="muted">{t('staff.program.full', { max: LIMITS.items })}</p>}
      {found.length === 0 ? (
        <p>{t('staff.program.noMatch')}</p>
      ) : (
        <ul className="assign-library">
          {found.map((exercise) => {
            const name = exercise[`name_${language}`];
            const added = chosen.has(exercise.id);
            return (
              <li key={exercise.id}>
                <span>
                  {name}
                  <small>
                    {t('portal.program.dose', {
                      sets: exercise.default_sets,
                      reps: exercise.default_reps,
                    })}
                  </small>
                </span>
                <button
                  type="button"
                  className="button button-outline"
                  disabled={added || full}
                  aria-label={t(added ? 'staff.program.added' : 'staff.program.addLabel', {
                    name,
                  })}
                  onClick={() => onAdd(exercise)}
                >
                  {added ? <Icon name="check" size={16} /> : <Icon name="plus" size={16} />}
                  {t(added ? 'staff.program.addedShort' : 'staff.program.add')}
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}

/** Message d'erreur d'un champ ; reste dans la page vide pour garder le lien aria-describedby. */
function FieldProblem({ id, problem }) {
  if (!problem) return <span id={id} hidden />;
  return (
    <p className="field-error" id={id}>
      <Icon name="alert" size={16} />
      {problem}
    </p>
  );
}

/** Refus de l'API traduit ; un 422 sans code devient « saisie invalide ». */
function SubmitError({ error }) {
  const { t } = useTranslation();
  let code = error.code ?? (error.status ? 'unknown' : 'network');
  // Refus de validation de l'API : pas de code, la liste des champs.
  if (!error.code && error.status === 422) code = 'invalid_input';
  return (
    <p className="field-error" role="alert">
      <Icon name="alert" size={16} />
      {t([`staff.program.errors.${code}`, `errors.${code}`, 'errors.unknown'])}
    </p>
  );
}
