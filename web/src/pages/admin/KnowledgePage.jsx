/**
 * Base de connaissances de l'assistant (B-ADM-06, RAG-01), adresse /administration/connaissances.
 * Routes : /admin/knowledge (api/app/routers/admin.py, services/knowledge_admin.py), via
 * api/knowledge.js.
 */

import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useSearchParams } from 'react-router-dom';

import { useKnowledge, useKnowledgeChanges } from '../../api/knowledge.js';
import Icon from '../../components/Icon.jsx';
import { StaffPage } from '../../components/TherapistArea.jsx';
import { formatRate, formatShortDate, GlassCard, Loadable } from './dashboard.jsx';
import { Notice, Problem } from './shared.jsx';

const ORIGINS = ['all', 'admin', 'repository'];
const CATEGORIES = ['general', 'policies', 'services', 'faq', 'insurance'];
// Libellés des rubriques telles qu'enregistrées, dans les deux langues.
const CATEGORY_KEYS = {
  'information-generale': 'general',
  'general-information': 'general',
  politiques: 'policies',
  policies: 'policies',
  services: 'services',
  faq: 'faq',
  assurances: 'insurance',
  insurance: 'insurance',
};
const MIN_CHARACTERS = 200;
const MAX_CHARACTERS = 100_000;
const EXTENSION = /\.(md|markdown|txt)$/i;

/** Le premier titre « # … » du fichier, sinon son nom sans extension. */
export function guessTitle(text, filename) {
  const heading = text.match(/^#\s+(.+)$/m);
  if (heading) return heading[1].trim().slice(0, 200);
  return filename.replace(EXTENSION, '').replace(/[-_]+/g, ' ').trim();
}

/**
 * Base de connaissances de l'assistant (B-ADM-06). Les documents du dépôt sont gérés dans
 * Git ; ceux téléversés ici sont indexés tout de suite. Les avis des patients disent quels
 * documents aident vraiment.
 */
export default function KnowledgePage() {
  const { t } = useTranslation();
  const knowledge = useKnowledge();
  const [search, setSearch] = useSearchParams();
  const origin = ORIGINS.includes(search.get('origine')) ? search.get('origine') : 'all';
  // null : aucun formulaire ; {} : nouveau document ; sinon le document à remplacer.
  const [editing, setEditing] = useState(null);
  const [notice, setNotice] = useState(null);

  return (
    <StaffPage
      kicker={t('admin.knowledge.kicker')}
      title={t('admin.knowledge.title')}
      intro={t('admin.knowledge.intro')}
      aside={
        editing === null && (
          <button type="button" className="button button-lime" onClick={() => setEditing({})}>
            <Icon name="upload" size={18} />
            {t('admin.knowledge.upload')}
          </button>
        )
      }
    >
      <Notice text={notice} onClose={() => setNotice(null)} />
      {editing !== null && (
        <UploadForm
          key={editing.id ?? 'nouveau'}
          document={editing}
          onCancel={() => setEditing(null)}
          onSaved={(text) => {
            setEditing(null);
            setNotice(text);
          }}
        />
      )}
      <Loadable query={knowledge} height={320}>
        {({ documents, feedback }) => (
          <>
            <FeedbackKpis documents={documents} feedback={feedback} />
            <GlassCard
              id="documents"
              className="glass-card-wide"
              title={t('admin.knowledge.documents', { count: documents.length })}
              intro={t('admin.knowledge.documentsIntro', { days: feedback.days })}
              aside={
                <div
                  className="segmented"
                  role="group"
                  aria-label={t('admin.knowledge.originFilter')}
                >
                  {ORIGINS.map((key) => (
                    <button
                      key={key}
                      type="button"
                      aria-pressed={origin === key}
                      onClick={() => setSearch(key === 'all' ? {} : { origine: key })}
                    >
                      {t(`admin.knowledge.origins.${key}`)}
                    </button>
                  ))}
                </div>
              }
            >
              <DocumentTable
                documents={documents.filter((doc) => origin === 'all' || doc.origin === origin)}
                origin={origin}
                onReplace={setEditing}
                onRemoved={setNotice}
              />
            </GlassCard>
          </>
        )}
      </Loadable>
    </StaffPage>
  );
}

/** Chiffres clés : documents par langue et avis reçus sur les réponses de l'assistant. */
function FeedbackKpis({ documents, feedback }) {
  const { t, i18n } = useTranslation();
  const language = i18n.language;
  const rated = feedback.helpful + feedback.unhelpful;
  const number = (value) => new Intl.NumberFormat(language).format(value);
  const french = documents.filter((doc) => doc.language === 'fr').length;
  const tiles = [
    {
      key: 'appointments',
      label: t('admin.knowledge.kpi.documents'),
      value: number(documents.length),
      detail: t('admin.knowledge.kpi.languages', {
        fr: french,
        en: documents.length - french,
      }),
    },
    {
      key: 'answers',
      label: t('admin.knowledge.kpi.answers', { days: feedback.days }),
      value: number(feedback.answers),
      detail: t('admin.knowledge.kpi.unknown', { count: feedback.unknown }),
    },
    {
      key: 'helpful',
      label: t('admin.knowledge.kpi.helpful'),
      value: rated ? formatRate(feedback.helpful / rated, language) : '—',
      detail: t('admin.knowledge.kpi.helpfulDetail', { count: feedback.helpful }),
    },
    {
      key: 'unhelpful',
      label: t('admin.knowledge.kpi.unhelpful'),
      value: number(feedback.unhelpful),
      detail: t('admin.knowledge.kpi.rated', { count: rated }),
    },
  ];
  return (
    <ul className="admin-kpis">
      {tiles.map((tile) => (
        <li key={tile.key} className={`admin-kpi admin-kpi-${tile.key}`}>
          <p className="admin-kpi-label">{tile.label}</p>
          <p className="admin-kpi-value">{tile.value}</p>
          <p className="admin-kpi-detail">{tile.detail}</p>
        </li>
      ))}
    </ul>
  );
}

/**
 * Tableau des documents d'une origine (dépôt Git ou téléversés) ; seuls les téléversés se
 * remplacent ou se retirent.
 */
function DocumentTable({ documents, origin, onReplace, onRemoved }) {
  const { t, i18n } = useTranslation();
  const { remove } = useKnowledgeChanges();
  const [problem, setProblem] = useState(null);

  if (documents.length === 0) {
    return <p className="glass-empty">{t(`admin.knowledge.empty.${origin}`)}</p>;
  }

  async function removeDocument(doc) {
    if (!window.confirm(t('admin.knowledge.confirmRemove', { title: doc.title }))) return;
    setProblem(null);
    try {
      await remove.mutateAsync(doc.id);
      onRemoved(t('admin.knowledge.removed', { title: doc.title }));
    } catch (error) {
      setProblem(error);
    }
  }

  return (
    <>
      <Problem problem={problem} />
      <div className="admin-audit-scroll">
        <table className="admin-audit kb-table">
          <caption className="visually-hidden">{t('admin.knowledge.title')}</caption>
          <thead>
            <tr>
              <th scope="col">{t('admin.knowledge.document')}</th>
              <th scope="col">{t('admin.knowledge.category')}</th>
              <th scope="col">{t('admin.knowledge.size')}</th>
              <th scope="col">{t('admin.knowledge.citations')}</th>
              <th scope="col">{t('admin.knowledge.feedback')}</th>
              <th scope="col">{t('admin.knowledge.updated')}</th>
              <th scope="col">
                <span className="visually-hidden">{t('admin.actions')}</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {documents.map((doc) => (
              <tr key={doc.id}>
                <th scope="row" data-label={t('admin.knowledge.document')}>
                  <span className="kb-title">
                    <span className="kb-language" lang={doc.language}>
                      {doc.language.toUpperCase()}
                    </span>
                    {doc.title}
                  </span>
                  <small className="kb-origin">
                    {doc.origin === 'admin'
                      ? t('admin.knowledge.uploadedBy', {
                          file: doc.filename,
                          email: doc.uploaded_by_email ?? '—',
                        })
                      : t('admin.knowledge.fromRepository', { id: doc.source_id })}
                  </small>
                </th>
                <td data-label={t('admin.knowledge.category')}>
                  {t(`admin.knowledge.categories.${CATEGORY_KEYS[doc.category] ?? 'general'}`)}
                </td>
                <td data-label={t('admin.knowledge.size')}>
                  {t('admin.knowledge.words', { count: doc.words })}
                  <small className="kb-origin">
                    {t('admin.knowledge.chunks', { count: doc.chunks })}
                  </small>
                </td>
                <td data-label={t('admin.knowledge.citations')}>{doc.citations}</td>
                <td data-label={t('admin.knowledge.feedback')}>
                  <Votes helpful={doc.helpful} unhelpful={doc.unhelpful} />
                </td>
                <td data-label={t('admin.knowledge.updated')}>
                  {t('admin.knowledge.version', {
                    version: doc.version,
                    day: formatShortDate(doc.published_on, i18n.language),
                  })}
                </td>
                <td className="admin-row-actions">
                  {doc.origin === 'admin' ? (
                    <span className="kb-actions">
                      <button
                        type="button"
                        className="link-button"
                        onClick={() => onReplace(doc)}
                        aria-label={t('admin.knowledge.replaceNamed', { title: doc.title })}
                      >
                        {t('admin.knowledge.replace')}
                      </button>
                      <button
                        type="button"
                        className="link-button admin-danger"
                        disabled={remove.isPending}
                        onClick={() => removeDocument(doc)}
                        aria-label={t('admin.knowledge.removeNamed', { title: doc.title })}
                      >
                        {t('admin.knowledge.remove')}
                      </button>
                    </span>
                  ) : (
                    <span className="kb-repo" title={t('admin.knowledge.repositoryHint')}>
                      {t('admin.knowledge.readOnly')}
                    </span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

/** Avis utiles et inutiles, en chiffres et en barre. */
function Votes({ helpful, unhelpful }) {
  const { t } = useTranslation();
  const total = helpful + unhelpful;
  if (total === 0) return <span className="kb-none">{t('admin.knowledge.noFeedback')}</span>;
  return (
    <span
      className="kb-votes"
      role="img"
      aria-label={t('admin.knowledge.votes', { helpful, unhelpful })}
    >
      <span className="kb-votes-bar" style={{ '--helpful': helpful / total }} aria-hidden="true" />
      <span aria-hidden="true">
        <span className="kb-up">{helpful}</span> · <span className="kb-down">{unhelpful}</span>
      </span>
    </span>
  );
}

/**
 * Téléverser un document ou en remplacer un : fichier Markdown ou texte, titre, langue et rubrique.
 */
function UploadForm({ document, onCancel, onSaved }) {
  const { t } = useTranslation();
  const changes = useKnowledgeChanges();
  const isNew = !document.id;
  const [file, setFile] = useState(null);
  const [values, setValues] = useState({
    title: document.title ?? '',
    language: document.language ?? 'fr',
    category: CATEGORY_KEYS[document.category] ?? 'general',
    no_patient_data: false,
  });
  const [problem, setProblem] = useState(null);
  const pending = changes.add.isPending || changes.replace.isPending;
  const set = (key) => (event) => setValues({ ...values, [key]: event.target.value });

  async function choose(event) {
    const picked = event.target.files?.[0];
    setProblem(null);
    setFile(null);
    if (!picked) return;
    if (!EXTENSION.test(picked.name)) return setProblem('admin.knowledge.badType');
    const content = await picked.text();
    if (content.includes('\u0000') || content.includes('\uFFFD')) {
      return setProblem('admin.knowledge.notText');
    }
    if (content.trim().length < MIN_CHARACTERS) return setProblem('admin.knowledge.tooShort');
    if (content.length > MAX_CHARACTERS) return setProblem('admin.knowledge.tooLong');
    setFile({ name: picked.name, content, words: content.split(/\s+/).filter(Boolean).length });
    if (!values.title.trim()) setValues({ ...values, title: guessTitle(content, picked.name) });
  }

  async function submit(event) {
    event.preventDefault();
    if (!file) return setProblem('admin.knowledge.noFile');
    if (values.title.trim().length < 3) return setProblem('admin.knowledge.noTitle');
    if (!values.no_patient_data) return setProblem('admin.knowledge.attest');
    setProblem(null);
    const body = {
      title: values.title.trim(),
      language: values.language,
      category: values.category,
      filename: file.name,
      content: file.content,
      no_patient_data: true,
    };
    try {
      if (isNew) await changes.add.mutateAsync(body);
      else await changes.replace.mutateAsync({ id: document.id, body });
      onSaved(t(isNew ? 'admin.knowledge.added' : 'admin.knowledge.replaced', body));
    } catch (error) {
      setProblem(error);
    }
  }

  return (
    <form className="glass-card kb-form" onSubmit={submit} noValidate>
      <div className="glass-card-head">
        <div>
          <h2>
            {isNew
              ? t('admin.knowledge.upload')
              : t('admin.knowledge.replaceNamed', { title: document.title })}
          </h2>
          <p>{t('admin.knowledge.formHint')}</p>
        </div>
      </div>
      <div className="kb-form-grid">
        <label className={file ? 'kb-drop has-file' : 'kb-drop'}>
          <input
            type="file"
            accept=".md,.markdown,.txt,text/markdown,text/plain"
            onChange={choose}
            aria-describedby="kb-fichier-aide"
          />
          <Icon name={file ? 'check' : 'upload'} size={24} />
          <strong>{file ? file.name : t('admin.knowledge.chooseFile')}</strong>
          <span id="kb-fichier-aide">
            {file
              ? t('admin.knowledge.fileReady', { count: file.words })
              : t('admin.knowledge.fileHint')}
          </span>
        </label>
        <div className="kb-fields">
          <div className="field">
            <label htmlFor="kb-titre">{t('admin.knowledge.titleLabel')}</label>
            <input id="kb-titre" maxLength={200} value={values.title} onChange={set('title')} />
          </div>
          <fieldset className="kb-language-choice">
            <legend>{t('admin.knowledge.language')}</legend>
            <div className="segmented">
              {['fr', 'en'].map((language) => (
                <button
                  key={language}
                  type="button"
                  aria-pressed={values.language === language}
                  onClick={() => setValues({ ...values, language })}
                >
                  {t(`admin.knowledge.languages.${language}`)}
                </button>
              ))}
            </div>
          </fieldset>
          <div className="field">
            <label htmlFor="kb-rubrique">{t('admin.knowledge.category')}</label>
            <select id="kb-rubrique" value={values.category} onChange={set('category')}>
              {CATEGORIES.map((key) => (
                <option key={key} value={key}>
                  {t(`admin.knowledge.categories.${key}`)}
                </option>
              ))}
            </select>
          </div>
        </div>
        <label className="kb-attest">
          <input
            type="checkbox"
            checked={values.no_patient_data}
            onChange={(event) => setValues({ ...values, no_patient_data: event.target.checked })}
          />
          <span>{t('admin.knowledge.attestLabel')}</span>
        </label>
      </div>
      <Problem problem={problem} />
      <div className="admin-form-buttons">
        <button type="submit" className="button button-lime" disabled={pending} aria-busy={pending}>
          {pending ? t('admin.knowledge.indexing') : t('admin.knowledge.submit')}
        </button>
        <button type="button" className="button button-outline" onClick={onCancel}>
          {t('admin.cancel')}
        </button>
      </div>
    </form>
  );
}
