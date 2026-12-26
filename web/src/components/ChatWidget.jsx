/**
 * Assistant virtuel du site (RAG-02, RAG-03 et RAG-05). Routes : POST /chat/messages et
 * /chat/feedback (api/app/routers/chat.py, services/assistant.py). Monté par Layout.jsx.
 */

import { useEffect, useId, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';

import { api } from '../api/client.js';
import { CLINIC } from '../clinic.js';
import { QUESTION_MAX, checkQuestion } from '../forms/rules.js';
import Icon from './Icon.jsx';
import { LogoMark } from './Logo.jsx';

/**
 * L'assistant de la clinique : il répond à partir des documents de la clinique et n'a
 * aucun accès aux dossiers. La conversation reste dans cette page (rien n'est rangé dans
 * le navigateur) ; les réponses sont affichées en texte brut, jamais comme du HTML.
 */
export default function ChatWidget() {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const launcher = useRef(null);

  function close() {
    setOpen(false);
    launcher.current?.focus();
  }

  return (
    <>
      {open && <ChatPanel onClose={close} />}
      <button
        ref={launcher}
        type="button"
        className="chat-launcher"
        aria-expanded={open}
        aria-controls="assistant"
        onClick={() => (open ? close() : setOpen(true))}
      >
        <span className="chat-launcher-icon" aria-hidden="true">
          <Icon name={open ? 'close' : 'chat'} size={20} />
        </span>
        {t(open ? 'chat.close' : 'chat.open')}
      </button>
    </>
  );
}

/**
 * Fenêtre de conversation : envoie la question avec la langue et la session reçue à la première
 * réponse. Sur une erreur, la question revient dans le champ. Échap ferme.
 */
function ChatPanel({ onClose }) {
  const { t, i18n } = useTranslation();
  const titleId = useId();
  const [session, setSession] = useState(null);
  const [turns, setTurns] = useState([]);
  const [text, setText] = useState('');
  const [problem, setProblem] = useState(null);
  const [pending, setPending] = useState(false);
  const input = useRef(null);
  const end = useRef(null);

  useEffect(() => {
    input.current?.focus();
    const escape = (event) => event.key === 'Escape' && onClose();
    window.addEventListener('keydown', escape);
    return () => window.removeEventListener('keydown', escape);
  }, [onClose]);

  useEffect(() => {
    end.current?.scrollIntoView?.({ block: 'end' });
  }, [turns, pending]);

  async function send(event) {
    event.preventDefault();
    if (pending) return;
    const rule = checkQuestion(text);
    if (rule) {
      setProblem(t(`errors.rules.${rule}`));
      input.current?.focus();
      return;
    }
    const question = text.trim();
    setProblem(null);
    setPending(true);
    setTurns((current) => [...current, { role: 'user', text: question, key: crypto.randomUUID() }]);
    setText('');
    try {
      const reply = await api('/chat/messages', {
        method: 'POST',
        body: {
          message: question,
          language: i18n.language === 'en' ? 'en' : 'fr',
          ...(session ? { session_id: session } : {}),
        },
      });
      setSession(reply.session_id);
      setTurns((current) => [...current, { role: 'assistant', key: reply.message_id, reply }]);
    } catch (error) {
      setProblem(errorText(error, t));
      // La question revient dans le champ : rien n'est perdu.
      setText(question);
      setTurns((current) => current.slice(0, -1));
    } finally {
      setPending(false);
      input.current?.focus();
    }
  }

  function restart() {
    setSession(null);
    setTurns([]);
    setProblem(null);
    input.current?.focus();
  }

  return (
    <section id="assistant" className="chat-panel" role="dialog" aria-labelledby={titleId}>
      <header className="chat-head">
        <span className="chat-avatar" aria-hidden="true">
          <LogoMark tone="dark" />
        </span>
        <div>
          <h2 id={titleId}>{t('chat.title')}</h2>
          <p>{t('chat.subtitle')}</p>
        </div>
        <button type="button" className="chat-icon-button" onClick={onClose}>
          <Icon name="close" size={18} />
          <span className="visually-hidden">{t('chat.close')}</span>
        </button>
      </header>

      <div className="chat-log" aria-live="polite" aria-busy={pending}>
        {turns.length === 0 && (
          <div className="chat-welcome">
            <p>{t('chat.welcome')}</p>
            <p className="chat-privacy">{t('chat.privacy')}</p>
          </div>
        )}
        {turns.map((turn) =>
          turn.role === 'user' ? (
            <p key={turn.key} className="chat-bubble chat-user">
              <span className="visually-hidden">{t('chat.you')} : </span>
              {turn.text}
            </p>
          ) : (
            <AssistantTurn key={turn.key} reply={turn.reply} />
          ),
        )}
        {pending && (
          <p className="chat-bubble chat-typing">
            <span className="visually-hidden">{t('chat.thinking')}</span>
            <span aria-hidden="true">
              <i />
              <i />
              <i />
            </span>
          </p>
        )}
        <span ref={end} />
      </div>

      <form className="chat-form" onSubmit={send} noValidate>
        {problem && (
          <p className="chat-problem" role="alert">
            {problem}
          </p>
        )}
        <div className="chat-input">
          <label htmlFor="chat-message" className="visually-hidden">
            {t('chat.label')}
          </label>
          <textarea
            id="chat-message"
            ref={input}
            rows={1}
            value={text}
            maxLength={QUESTION_MAX}
            placeholder={t('chat.placeholder')}
            aria-describedby="chat-count"
            onChange={(event) => setText(event.target.value)}
            onKeyDown={(event) => {
              // Entrée envoie, Maj + Entrée passe à la ligne.
              if (event.key === 'Enter' && !event.shiftKey) send(event);
            }}
          />
          <button type="submit" className="chat-send" disabled={pending}>
            <Icon name="arrowRight" size={18} />
            <span className="visually-hidden">{t('chat.send')}</span>
          </button>
        </div>
        <div className="chat-meta">
          <span id="chat-count">{t('chat.count', { count: text.length, max: QUESTION_MAX })}</span>
          {turns.length > 0 && (
            <button type="button" className="link-button" onClick={restart}>
              {t('chat.restart')}
            </button>
          )}
        </div>
      </form>
    </section>
  );
}

/**
 * Une réponse : urgence (appeler le 911), réponse avec ses sources, ou « je ne sais pas » avec le
 * téléphone de la clinique ; puis l'avis et les boutons utile / pas utile.
 */
function AssistantTurn({ reply }) {
  const { t } = useTranslation();

  if (reply.kind === 'emergency') {
    return (
      <div className="chat-bubble chat-emergency" role="alert">
        <p className="chat-emergency-title">{t('chat.emergencyTitle')}</p>
        <p>{reply.answer}</p>
        <a className="chat-emergency-call" href="tel:911">
          {t('chat.call911')}
        </a>
      </div>
    );
  }
  return (
    <div className="chat-bubble chat-assistant">
      <span className="visually-hidden">{t('chat.assistant')} : </span>
      <p className="chat-answer">{reply.answer}</p>
      {reply.sources.length > 0 && (
        <p className="chat-sources">
          {t('chat.sources')} {reply.sources.map((source) => source.title).join(' · ')}
        </p>
      )}
      {reply.kind === 'unknown' && (
        <p className="chat-sources">
          {t('chat.callClinic')} <a href={CLINIC.phoneHref}>{CLINIC.phone}</a>
        </p>
      )}
      <p className="chat-notice">{reply.notice}</p>
      <Feedback messageId={reply.message_id} />
    </div>
  );
}

/** Utile ou pas utile : un second avis remplace le premier. */
function Feedback({ messageId }) {
  const { t } = useTranslation();
  const [choice, setChoice] = useState(null);
  const [failed, setFailed] = useState(false);

  async function rate(helpful) {
    const previous = choice;
    setChoice(helpful);
    setFailed(false);
    try {
      await api('/chat/feedback', { method: 'POST', body: { message_id: messageId, helpful } });
    } catch {
      setChoice(previous);
      setFailed(true);
    }
  }

  return (
    <div className="chat-feedback" role="group" aria-label={t('chat.feedback')}>
      <button type="button" aria-pressed={choice === true} onClick={() => rate(true)}>
        {t('chat.helpful')}
      </button>
      <button type="button" aria-pressed={choice === false} onClick={() => rate(false)}>
        {t('chat.notHelpful')}
      </button>
      {choice !== null && <span className="chat-thanks">{t('chat.thanks')}</span>}
      {failed && <span className="chat-thanks">{t('errors.network')}</span>}
    </div>
  );
}

/**
 * Message à afficher pour une erreur de l'assistant (indisponible, trop de questions, question
 * refusée, réseau).
 */
function errorText(error, t) {
  if (error.code === 'assistant_unavailable') {
    return t('chat.unavailable', { phone: CLINIC.phone });
  }
  if (error.status === 429) return t('errors.too_many_requests');
  if (error.fields?.length || error.status === 422) return t('errors.rules.question');
  return t(error.status ? 'errors.unknown' : 'errors.network');
}
