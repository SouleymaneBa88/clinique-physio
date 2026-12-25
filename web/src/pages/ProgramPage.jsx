/**
 * Programme d'exercices du patient (B-EXE-03). Adresse /compte/programme. Routes : GET /me/program,
 * POST /me/program/logs et sa suppression (api/app/routers/me.py, services/programs.py).
 */

import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';

import { useLogSession, useProgram, useRemoveLog } from '../api/me.js';
import Icon from '../components/Icon.jsx';
import PatientArea from '../components/PatientArea.jsx';
import QueryState from '../components/QueryState.jsx';
import { clinicDay, clinicToday, formatDay } from '../dates.js';

const PAIN_LEVELS = Array.from({ length: 11 }, (_, level) => level);

/** Le programme d'exercices de la semaine : cocher chaque séance faite. */
export default function ProgramPage() {
  const { t } = useTranslation();

  return <PatientArea title={t('portal.program.title')}>{() => <ProgramContent />}</PatientArea>;
}

/** Semaine en cours et thérapeute, puis un exercice par ligne. Sans programme, un message. */
function ProgramContent() {
  const { t, i18n } = useTranslation();
  const program = useProgram();
  // Séances cochées sur cette page : elles peuvent être décochées en cas d'erreur.
  const [logged, setLogged] = useState({});

  return (
    <QueryState query={program}>
      {(data) =>
        data ? (
          <>
            <p className="area-intro">
              {data.week > 0
                ? t('portal.program.week', {
                    week: data.week,
                    weeks: data.weeks,
                    therapist: data.therapist_name,
                  })
                : t('portal.program.starts', {
                    date: formatDay(data.start_date, i18n.language),
                    therapist: data.therapist_name,
                  })}
            </p>
            {data.notes && (
              <div className="area-card program-notes">
                <h2>{t('portal.program.notes')}</h2>
                {/* Texte brut : les consignes ne sont jamais interprétées comme du HTML. */}
                <p>{data.notes}</p>
              </div>
            )}
            <ul className="program-list">
              {data.items.map((item) => (
                <ProgramItem
                  key={item.id}
                  item={item}
                  started={data.week > 0}
                  logId={logged[item.id]}
                  onLogged={(logId) => setLogged((current) => ({ ...current, [item.id]: logId }))}
                />
              ))}
            </ul>
          </>
        ) : (
          <div className="area-card">
            <p>{t('portal.exercises.none')}</p>
            <Link className="button button-dark" to="/compte">
              {t('nav.account')}
            </Link>
          </div>
        )
      }
    </QueryState>
  );
}

/**
 * Un exercice : séries, répétitions, fois cette semaine ; « Fait » avec une douleur facultative de
 * 0 à 10. Une séance cochée sur cette page peut être annulée.
 */
function ProgramItem({ item, started, logId, onLogged }) {
  const { t, i18n } = useTranslation();
  const log = useLogSession();
  const remove = useRemoveLog();
  const [pain, setPain] = useState('');
  const name = item[`name_${i18n.language}`];
  const doneToday = item.last_done_at && clinicDay(item.last_done_at) === clinicToday();
  const painId = `douleur-${item.id}`;

  function markDone(event) {
    event.preventDefault();
    // Seules les valeurs 0 à 10 de la liste partent, comme l'exige l'API.
    const level = pain === '' ? null : Number(pain);
    if (level !== null && !PAIN_LEVELS.includes(level)) return;
    log.mutate({ itemId: item.id, pain: level }, { onSuccess: (saved) => onLogged(saved.id) });
  }

  return (
    <li className={doneToday ? 'program-item done' : 'program-item'}>
      <div>
        <h2>{name}</h2>
        <p className="program-dose">
          {t('portal.program.dose', { sets: item.sets, reps: item.reps })} ·{' '}
          {t('portal.program.weekCount', { done: item.done_this_week, frequency: item.frequency })}
        </p>
        <p className="muted">{item[`description_${i18n.language}`]}</p>
        {item[`instructions_${i18n.language}`] && (
          <p className="program-instructions">{item[`instructions_${i18n.language}`]}</p>
        )}
        {(log.isError || remove.isError) && (
          <p className="field-error" role="alert">
            <Icon name="alert" size={16} />
            {t('errors.network')}
          </p>
        )}
      </div>
      {doneToday ? (
        <div className="program-actions">
          <span className="program-done">
            <Icon name="check" size={16} />
            {t('portal.program.done')}
          </span>
          {logId && (
            <button
              type="button"
              className="link-button"
              disabled={remove.isPending}
              onClick={() => remove.mutate(logId, { onSuccess: () => onLogged(undefined) })}
              aria-label={`${t('portal.program.undo')} : ${name}`}
            >
              {t('portal.program.undo')}
            </button>
          )}
        </div>
      ) : (
        <form className="program-actions" onSubmit={markDone}>
          <label className="pain-field" htmlFor={painId}>
            {t('portal.program.pain')}
            <select
              id={painId}
              value={pain}
              onChange={(event) => setPain(event.target.value)}
              disabled={!started}
            >
              <option value="">{t('portal.program.painSkip')}</option>
              {PAIN_LEVELS.map((level) => (
                <option key={level} value={level}>
                  {t('portal.program.painLevel', { level })}
                </option>
              ))}
            </select>
          </label>
          <button
            type="submit"
            className="button button-outline"
            disabled={log.isPending || !started}
            aria-label={`${t('portal.program.markDone')} : ${name}`}
          >
            {t('portal.program.markDone')}
          </button>
        </form>
      )}
    </li>
  );
}
