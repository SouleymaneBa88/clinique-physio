/** Petits morceaux communs aux formulaires de l'administration. */

import { useTranslation } from 'react-i18next';

/** Montant saisi en dollars (« 95 », « 95,50 ») vers des cents ; null s'il est illisible. */
export function toCents(text) {
  const value = Number(String(text).trim().replace(',', '.'));
  if (String(text).trim() === '' || !Number.isFinite(value) || value < 0) return null;
  return Math.round(value * 100);
}

/** Cents vers le texte d'un champ en dollars. */
export function toDollars(cents) {
  return cents % 100 === 0 ? String(cents / 100) : (cents / 100).toFixed(2);
}

/** Message d'une erreur de l'API, ou d'une vérification faite avant l'envoi. */
export function Problem({ problem }) {
  const { t, i18n } = useTranslation();
  if (!problem) return null;
  let text;
  if (typeof problem === 'string') text = t(problem);
  else if (problem.fields?.length) text = t('errors.invalid_input');
  else if (problem.code && i18n.exists(`errors.${problem.code}`))
    text = t(`errors.${problem.code}`);
  else text = t(problem.status ? 'errors.unknown' : 'errors.network');
  return (
    <p className="alert" role="alert">
      {text}
    </p>
  );
}

/** Actif ou désactivé, en texte et en couleur. */
export function ActiveBadge({ active }) {
  const { t } = useTranslation();
  return (
    <span className={active ? 'status-badge' : 'status-badge status-expired'}>
      {t(active ? 'admin.active' : 'admin.inactive')}
    </span>
  );
}

/** Confirmation d'une action faite, fermable. */
export function Notice({ text, onClose }) {
  const { t } = useTranslation();
  if (!text) return null;
  return (
    <div className="portal-notice admin-notice" role="status">
      <p>{text}</p>
      <button type="button" className="link-button" onClick={onClose}>
        {t('portal.payment.close')}
      </button>
    </div>
  );
}

/** Champ texte avec son étiquette ; `multiline` pour une zone de texte. */
export function TextField({ id, label, multiline, ...props }) {
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      {multiline ? (
        <textarea id={id} rows={3} {...props} />
      ) : (
        <input id={id} type="text" {...props} />
      )}
    </div>
  );
}

/** Boutons « Enregistrer » et « Annuler » d'un formulaire. */
export function FormButtons({ pending, onCancel }) {
  const { t } = useTranslation();
  return (
    <div className="admin-form-buttons">
      <button type="submit" className="button button-lime" disabled={pending} aria-busy={pending}>
        {pending ? t('common.sending') : t('admin.save')}
      </button>
      <button type="button" className="button button-outline" onClick={onCancel}>
        {t('admin.cancel')}
      </button>
    </div>
  );
}
