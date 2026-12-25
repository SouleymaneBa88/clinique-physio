/**
 * Séance et note SOAP (B-CLN-02 à B-CLN-04), adresse /espace-therapeute/patients/:patientId/rendez-
 * vous/:appointmentId. Routes : /therapist/appointments/{id}/complete et /notes,
 * /therapist/notes/{id} et /sign (api/app/routers/therapist.py, services/clinical_notes.py). Une
 * note signée ne change plus : on ajoute un addenda, nouvelle version de la note.
 */

import { useEffect, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useParams } from 'react-router-dom';

import { isId } from '../../api/me.js';
import {
  useAppointmentNotes,
  useNote,
  useNoteActions,
  usePatientHistory,
  usePatientRecord,
} from '../../api/therapist.js';
import { THERAPIST_HOME, useAuth } from '../../auth/context.js';
import Icon from '../../components/Icon.jsx';
import Loading from '../../components/Loading.jsx';
import QueryState from '../../components/QueryState.jsx';
import { StaffPage } from '../../components/TherapistArea.jsx';
import { capitalize, clinicDay, formatDate, formatTime } from '../../dates.js';

const PARTS = ['subjective', 'objective', 'assessment', 'plan'];
// Limite de l'API pour chaque partie.
const MAX_PART = 10_000;
const EMPTY = { subjective: '', objective: '', assessment: '', plan: '' };

/** Un rendez-vous d'un patient suivi et sa note SOAP : lire, écrire, signer. */
export default function SessionPage() {
  const { t, i18n } = useTranslation();
  const { patientId, appointmentId } = useParams();
  const record = usePatientRecord(patientId);
  const history = usePatientHistory(patientId);
  const patientName = record.data && `${record.data.first_name} ${record.data.last_name}`;
  const back = {
    to: `${THERAPIST_HOME}/patients/${patientId}`,
    label: patientName ?? t('staff.record.title'),
  };

  const visit = history.data?.items.find(({ id }) => id === appointmentId);
  const unknown =
    !isId(patientId) ||
    !isId(appointmentId) ||
    record.error?.code === 'patient_not_found' ||
    (history.isSuccess && !visit);
  if (unknown) {
    return (
      <StaffPage title={t('staff.session.notFound')} back={back}>
        <p className="area-card">{t('staff.session.notFoundHint')}</p>
      </StaffPage>
    );
  }
  if (record.isPending || history.isPending) return <Loading />;
  if (record.isError || history.isError) {
    return (
      <StaffPage title={t('staff.session.title')} back={back}>
        <QueryState query={record.isError ? record : history}>{() => null}</QueryState>
      </StaffPage>
    );
  }

  const language = i18n.language;
  return (
    <StaffPage
      title={t('staff.session.title')}
      intro={[
        patientName,
        visit[`service_name_${language}`],
        `${formatDate(clinicDay(visit.start), language)}, ${formatTime(visit.start, language)}`,
        visit.therapist_name,
      ].join(' · ')}
      back={back}
      aside={
        <p className="staff-logged">
          <Icon name="shield" size={16} />
          {t('staff.record.logged')}
        </p>
      }
    >
      {visit.status === 'completed' ? (
        <Notes patientId={patientId} visit={visit} />
      ) : (
        <SessionStatus patientId={patientId} visit={visit} />
      )}
    </StaffPage>
  );
}

/** Avant la note : le rendez-vous doit être terminé, par son thérapeute. */
function SessionStatus({ patientId, visit }) {
  const { t } = useTranslation();
  const { complete } = useNoteActions(patientId, visit.id);
  const status = capitalize(t(`portal.status.${visit.status}`, visit.status));

  if (visit.mine && visit.status === 'checked_in') {
    return (
      <section className="area-card session-status" aria-labelledby="terminer">
        <h2 id="terminer">{t('staff.session.arrived')}</h2>
        <p>{t('staff.session.completeHint')}</p>
        <ErrorLine error={complete.error} />
        <button
          type="button"
          className="button button-dark"
          disabled={complete.isPending}
          onClick={() => complete.mutate()}
        >
          {t('staff.session.complete')}
        </button>
      </section>
    );
  }
  const hint =
    visit.status === 'confirmed' ? 'staff.session.waitArrival' : 'staff.session.noNoteStatus';
  return (
    <p className="area-card">
      <span className={`status-badge status-${visit.status}`}>{status}</span>{' '}
      {t(visit.mine ? hint : 'staff.session.colleague', { name: visit.therapist_name })}
    </p>
  );
}

/**
 * Les versions signées de la note, puis l'éditeur : ouvert s'il y a un brouillon, s'il n'y a encore
 * rien, ou pour un addenda.
 */
function Notes({ patientId, visit }) {
  const { t } = useTranslation();
  const notes = useAppointmentNotes(visit.id);
  const [adding, setAdding] = useState(false);

  return (
    <QueryState query={notes}>
      {(versions) => {
        const signed = versions.filter((note) => note.signed_at);
        // L'API ne montre un brouillon qu'à son auteur.
        const draft = versions.find((note) => !note.signed_at);
        const open = Boolean(draft) || signed.length === 0 || adding;
        return (
          <div className="session-notes">
            {signed.map((summary) => (
              <SignedNote key={summary.id} summary={summary} />
            ))}
            {signed.length === 0 && !visit.mine && (
              <p className="area-card">{t('staff.session.noNoteYet')}</p>
            )}
            {visit.mine &&
              (open ? (
                <NoteEditor
                  key={visit.id}
                  patientId={patientId}
                  appointmentId={visit.id}
                  draftId={draft?.id}
                  addendum={signed.length > 0}
                  onSigned={() => setAdding(false)}
                />
              ) : (
                <button
                  type="button"
                  className="button button-outline"
                  onClick={() => setAdding(true)}
                >
                  <Icon name="plus" size={16} />
                  {t('staff.session.addAddendum')}
                </button>
              ))}
          </div>
        );
      }}
    </QueryState>
  );
}

/** Une version signée, lue à l'ouverture (chaque lecture est tracée par l'API). */
function SignedNote({ summary }) {
  const { t, i18n } = useTranslation();
  const note = useNote(summary.id);
  const language = i18n.language;
  const signedAt = `${formatDate(clinicDay(summary.signed_at), language)}, ${formatTime(summary.signed_at, language)}`;

  return (
    <article className="area-card soap-card" aria-labelledby={`note-${summary.id}`}>
      <h2 id={`note-${summary.id}`}>
        {summary.amends_note_id
          ? t('staff.session.addendum', { version: summary.version - 1 })
          : t('staff.session.signedNote')}
      </h2>
      <p className="muted">
        {t('staff.session.signedBy', { date: signedAt, name: summary.therapist_name })}
      </p>
      <QueryState query={note}>
        {(data) => (
          <dl className="soap-read">
            {PARTS.map((part) => (
              <div key={part}>
                <dt>
                  <span className="soap-letter" aria-hidden="true">
                    {t(`staff.soap.${part}.letter`)}
                  </span>
                  {t(`staff.soap.${part}.label`)}
                </dt>
                {/* Texte brut : rien n'est interprété comme du HTML. */}
                <dd>{data.content[part] || '—'}</dd>
              </div>
            ))}
          </dl>
        )}
      </QueryState>
    </article>
  );
}

/** Rédaction : brouillon enregistré dans l'API seulement, jamais dans le navigateur. */
function NoteEditor({ patientId, appointmentId, draftId, addendum, onSigned }) {
  const { t, i18n } = useTranslation();
  const { idleDeadline } = useAuth();
  const actions = useNoteActions(patientId, appointmentId);
  const draft = useNote(draftId);
  const [noteId, setNoteId] = useState(draftId ?? null);
  const [content, setContent] = useState(EMPTY);
  const [loaded, setLoaded] = useState(!draftId);
  const [dirty, setDirty] = useState(false);
  const [savedAt, setSavedAt] = useState(null);
  const [confirming, setConfirming] = useState(false);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const confirmButton = useRef(null);

  // Le brouillon arrive de l'API une seule fois ; la saisie n'est jamais écrasée.
  if (!loaded && draft.data) {
    setLoaded(true);
    setContent({ ...EMPTY, ...draft.data.content });
  }

  const empty = PARTS.every((part) => !content[part].trim());

  async function run(task) {
    setError(null);
    setBusy(true);
    try {
      await task();
      return true;
    } catch (problem) {
      setError(problem);
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function saveDraft() {
    if (empty) return true;
    const sent = content;
    return run(async () => {
      if (noteId) {
        await actions.update.mutateAsync({ noteId, content: sent });
      } else {
        const note = await actions.write.mutateAsync({ content: sent, sign: false });
        setNoteId(note.id);
      }
      setSavedAt(new Date().toISOString());
      setDirty(false);
    });
  }

  async function sign() {
    const done = await run(async () => {
      if (noteId) {
        if (dirty) await actions.update.mutateAsync({ noteId, content });
        await actions.sign.mutateAsync(noteId);
      } else {
        await actions.write.mutateAsync({ content, sign: true });
      }
    });
    setConfirming(false);
    if (done) {
      setDirty(false);
      onSigned();
    }
  }

  // Avant la déconnexion pour inactivité, la saisie part en brouillon.
  const latestSave = useRef(saveDraft);
  useEffect(() => {
    latestSave.current = saveDraft;
  });
  const warned = idleDeadline !== null;
  useEffect(() => {
    if (warned && dirty) latestSave.current();
  }, [warned, dirty]);

  // Fermer l'onglet avec une saisie non enregistrée : le navigateur demande confirmation.
  useEffect(() => {
    if (!dirty) return undefined;
    const warn = (event) => event.preventDefault();
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, [dirty]);

  useEffect(() => {
    if (confirming) confirmButton.current?.focus();
  }, [confirming]);

  if (!loaded) {
    return <QueryState query={draft}>{() => null}</QueryState>;
  }

  return (
    <section className="area-card soap-card" aria-labelledby="redaction">
      <h2 id="redaction">{t(addendum ? 'staff.session.newAddendum' : 'staff.session.newNote')}</h2>
      <p className="muted" aria-live="polite">
        {savedAt
          ? t('staff.session.savedAt', { time: formatTime(savedAt, i18n.language) })
          : t(noteId ? 'staff.session.draft' : 'staff.session.notSaved')}
      </p>
      {addendum && <p>{t('staff.session.addendumHint')}</p>}
      <div className="soap-fields">
        {PARTS.map((part) => {
          const id = `soap-${part}`;
          return (
            <div key={part} className="soap-field">
              <label htmlFor={id}>
                <span className="soap-letter" aria-hidden="true">
                  {t(`staff.soap.${part}.letter`)}
                </span>
                {t(`staff.soap.${part}.label`)}
              </label>
              <p className="soap-hint" id={`${id}-aide`}>
                {t(`staff.soap.${part}.hint`)}
              </p>
              <textarea
                id={id}
                rows={4}
                maxLength={MAX_PART}
                aria-describedby={`${id}-aide`}
                value={content[part]}
                disabled={busy}
                onChange={(event) => {
                  setContent({ ...content, [part]: event.target.value });
                  setDirty(true);
                }}
              />
            </div>
          );
        })}
      </div>
      <ErrorLine error={error} />
      {confirming ? (
        <div className="soap-confirm" role="group" aria-labelledby="confirmer-signature">
          <p id="confirmer-signature">{t('staff.session.confirmSign')}</p>
          <div className="soap-actions">
            <button
              ref={confirmButton}
              type="button"
              className="button button-dark"
              disabled={busy}
              onClick={sign}
            >
              {t('staff.session.confirm')}
            </button>
            <button
              type="button"
              className="button button-outline"
              disabled={busy}
              onClick={() => setConfirming(false)}
            >
              {t('staff.session.cancel')}
            </button>
          </div>
        </div>
      ) : (
        <div className="soap-actions">
          <button
            type="button"
            className="button button-dark"
            disabled={empty || busy}
            onClick={() => setConfirming(true)}
          >
            {t('staff.session.sign')}
          </button>
          <button
            type="button"
            className="button button-outline"
            disabled={empty || busy || (!dirty && Boolean(noteId))}
            onClick={saveDraft}
          >
            {t('staff.session.saveDraft')}
          </button>
        </div>
      )}
      <p className="soap-note">{t('staff.session.signedRule')}</p>
    </section>
  );
}

/** Refus de l'API traduit, sous la note. */
function ErrorLine({ error }) {
  const { t } = useTranslation();
  if (!error) return null;
  const code = error.code ?? (error.status ? 'unknown' : 'network');
  return (
    <p className="field-error" role="alert">
      <Icon name="alert" size={16} />
      {t([`staff.session.errors.${code}`, `errors.${code}`, 'errors.unknown'])}
    </p>
  );
}
