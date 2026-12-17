import { useState } from 'react';
import { useTranslation } from 'react-i18next';

/**
 * Formulaire commun : envoi, état d'attente et erreurs.
 * `children` reçoit une fonction qui donne le message d'erreur d'un champ.
 */
export default function Form({ submitLabel, onSubmit, children }) {
  const { t, i18n } = useTranslation();
  const [error, setError] = useState(null);
  const [pending, setPending] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    setPending(true);
    setError(null);
    try {
      await onSubmit(Object.fromEntries(new FormData(event.currentTarget)));
    } catch (problem) {
      setError(problem);
    } finally {
      setPending(false);
    }
  }

  const fieldError = (name) =>
    error?.fields?.includes(name) ? t([`errors.fields.${name}`, 'errors.invalid_input']) : null;

  function message() {
    if (error.fields?.length) return t('errors.invalid_input');
    const key = `errors.${error.code}`;
    if (error.code && i18n.exists(key)) return t(key);
    return t(error.status ? 'errors.unknown' : 'errors.network');
  }

  return (
    <form onSubmit={handleSubmit}>
      {error && (
        <p className="alert" role="alert">
          {message()}
        </p>
      )}
      {children(fieldError)}
      <button type="submit" className="primary" disabled={pending}>
        {pending ? t('common.sending') : submitLabel}
      </button>
    </form>
  );
}
