/**
 * Champ de formulaire accessible (étiquette, aide, erreur reliées à la saisie), utilisé par tous
 * les formulaires du site.
 */

import { useId, useState } from 'react';
import { useTranslation } from 'react-i18next';

import Icon from '../components/Icon.jsx';

/**
 * Champ avec étiquette, aide et erreur reliées à la saisie. Un mot de passe peut être
 * affiché en clair, pour vérifier ce qu'on tape sur un téléphone. `aside` se place à droite
 * de l'étiquette (par exemple « Mot de passe oublié? ») ; `children` sous la saisie.
 */
export default function Field({ label, name, hint, error, optional, aside, children, ...input }) {
  const { t } = useTranslation();
  const id = useId();
  const [visible, setVisible] = useState(false);
  const described = [hint && `${id}-aide`, error && `${id}-erreur`].filter(Boolean).join(' ');
  const secret = input.type === 'password';

  return (
    <div className="field">
      <div className="field-label">
        <label htmlFor={id}>
          {label}
          {optional && <span className="optional"> · {t('common.optional')}</span>}
        </label>
        {aside}
      </div>
      <div className={secret ? 'input-wrap with-toggle' : 'input-wrap'}>
        <input
          id={id}
          name={name}
          required={!optional}
          aria-invalid={error ? true : undefined}
          aria-describedby={described || undefined}
          {...input}
          type={secret && visible ? 'text' : input.type}
        />
        {secret && (
          <button
            type="button"
            className="password-toggle"
            aria-pressed={visible}
            aria-controls={id}
            aria-label={t('common.showPassword')}
            onClick={() => setVisible(!visible)}
          >
            {t(visible ? 'common.hide' : 'common.show')}
          </button>
        )}
      </div>
      {children}
      {hint && (
        <p className="hint" id={`${id}-aide`}>
          {hint}
        </p>
      )}
      {error && (
        <p className="field-error" id={`${id}-erreur`}>
          <Icon name="alert" size={16} />
          {error}
        </p>
      )}
    </div>
  );
}
