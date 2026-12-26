/**
 * Carte d'un thérapeute (GET /therapists, via api/catalogue.js). Utilisé par HomePage,
 * TherapistsPage et BookingPage (choix du thérapeute).
 */

import { useTranslation } from 'react-i18next';

// Fond et forme de chaque portrait, dans l'ordre de la maquette.
const TONES = ['tone-1', 'tone-2', 'tone-3', 'tone-4'];

/** Initiales du prénom et du nom, en majuscules, pour le portrait. */
export function initials({ first_name, last_name }) {
  return `${first_name[0] ?? ''}${last_name[0] ?? ''}`.toUpperCase();
}

/**
 * Carte d'un thérapeute : un portrait graphique à ses initiales (pas de vraie photo pour une
 * clinique fictive), ses spécialités et ses langues. `compact` pour l'accueil.
 */
export default function TherapistCard({ therapist, index = 0, compact = false }) {
  const { t, i18n } = useTranslation();
  const Heading = compact ? 'h3' : 'h2';
  const specialties = therapist.specialties
    .map((key) => t(`specialties.${key}`, { defaultValue: key }))
    .join(', ');
  const bio = therapist[`bio_${i18n.language}`];
  const languageNames = new Intl.DisplayNames(i18n.language, { type: 'language' });

  return (
    <article className="team-card reveal">
      <div className={`portrait ${TONES[index % TONES.length]}`} aria-hidden="true">
        <span className="portrait-blob" />
        <span className="portrait-initials">{initials(therapist)}</span>
      </div>
      <div className="team-body">
        <Heading>
          {therapist.first_name} {therapist.last_name}
        </Heading>
        <p className="team-meta">
          {compact ? specialties : t(`professions.${therapist.profession}`)}
        </p>
        {!compact && specialties && <p className="team-specialties">{specialties}</p>}
        {!compact && bio && <p className="team-bio">{bio}</p>}
        <ul className="language-chips" aria-label={t('therapists.languages')}>
          {therapist.languages.map((code) => (
            <li key={code}>
              <abbr title={languageNames.of(code)}>{code.toUpperCase()}</abbr>
            </li>
          ))}
        </ul>
      </div>
    </article>
  );
}
