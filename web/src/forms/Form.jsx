/**
 * Formulaire commun du site : vérifie les règles de forms/rules.js, envoie, affiche l'attente et
 * traduit les erreurs de l'API.
 */

import { useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';

import { validate } from './rules.js';

/**
 * Formulaire commun : vérification, envoi, état d'attente et erreurs.
 * `rules` applique les règles de l'API avant l'envoi (forms/rules.js) : une saisie refusée
 * n'atteint pas le serveur, et le premier champ à corriger reçoit le focus.
 * `children` reçoit une fonction qui donne le message d'erreur d'un champ.
 */
export default function Form({ submitLabel, onSubmit, rules = {}, children }) {
  const { t, i18n } = useTranslation();
  const [error, setError] = useState(null);
  const [pending, setPending] = useState(false);
  const form = useRef(null);

  async function handleSubmit(event) {
    event.preventDefault();
    if (pending) return;
    const values = Object.fromEntries(new FormData(event.currentTarget));
    const problems = validate(values, rules);
    if (Object.keys(problems).length) {
      setError({ fields: Object.keys(problems), messages: problems });
      focusFirst(Object.keys(problems));
      return;
    }
    setPending(true);
    setError(null);
    try {
      await onSubmit(values);
    } catch (problem) {
      setError(problem);
      if (problem.fields?.length) focusFirst(problem.fields);
    } finally {
      setPending(false);
    }
  }

  /** Le premier champ fautif dans l'ordre de la page. */
  function focusFirst(names) {
    const field = [...(form.current?.elements ?? [])].find((element) =>
      names.includes(element.name),
    );
    // Après le rendu des messages, pour que le lecteur d'écran lise aussi l'erreur.
    requestAnimationFrame(() => field?.focus());
  }

  const fieldError = (name) => {
    const rule = error?.messages?.[name];
    if (rule) return t(`errors.rules.${rule}`);
    return error?.fields?.includes(name)
      ? t([`errors.fields.${name}`, 'errors.invalid_input'])
      : null;
  };

  function message() {
    if (error.fields?.length) return t('errors.invalid_input');
    const key = `errors.${error.code}`;
    if (error.code && i18n.exists(key)) return t(key);
    return t(error.status ? 'errors.unknown' : 'errors.network');
  }

  return (
    // noValidate : nos messages, dans la langue choisie, remplacent les bulles du navigateur.
    <form ref={form} onSubmit={handleSubmit} noValidate>
      {error && (
        <p className="alert" role="alert">
          {message()}
        </p>
      )}
      {children(fieldError)}
      <button type="submit" className="primary" disabled={pending} aria-busy={pending}>
        {pending ? t('common.sending') : submitLabel}
      </button>
    </form>
  );
}
