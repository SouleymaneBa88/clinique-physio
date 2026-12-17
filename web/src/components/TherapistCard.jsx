import { useTranslation } from 'react-i18next';

const AVATAR_TONES = ['avatar-sage', 'avatar-mint', 'avatar-peach', 'avatar-lime'];

export function initials({ first_name, last_name }) {
  return `${first_name[0] ?? ''}${last_name[0] ?? ''}`.toUpperCase();
}

/** Même couleur pour la même personne à chaque visite. */
function avatarTone(id) {
  let sum = 0;
  for (const char of id) sum += char.charCodeAt(0);
  return AVATAR_TONES[sum % AVATAR_TONES.length];
}

export default function TherapistCard({ therapist, compact = false }) {
  const { t, i18n } = useTranslation();
  const Heading = compact ? 'h3' : 'h2';
  const languages = therapist.languages.map((code) => code.toUpperCase()).join(' · ');
  const specialties = therapist.specialties.map((key) =>
    t(`specialties.${key}`, { defaultValue: key }),
  );
  const bio = therapist[`bio_${i18n.language}`];

  return (
    <article className={compact ? 'therapist-card compact' : 'therapist-card'}>
      <span className={`avatar ${avatarTone(therapist.id)}`} aria-hidden="true">
        {initials(therapist)}
      </span>
      <div>
        <Heading>
          {therapist.first_name} {therapist.last_name}
        </Heading>
        <p className="therapist-meta">
          {t(`professions.${therapist.profession}`)}
          <span aria-hidden="true"> · {languages}</span>
        </p>
        {compact ? (
          <p className="therapist-specialties">{specialties.join(', ')}</p>
        ) : (
          <>
            {bio && <p className="therapist-bio">{bio}</p>}
            <dl className="therapist-details">
              <div>
                <dt>{t('therapists.specialties')}</dt>
                <dd>
                  <ul className="tags">
                    {specialties.map((name) => (
                      <li key={name}>{name}</li>
                    ))}
                  </ul>
                </dd>
              </div>
              <div>
                <dt>{t('therapists.languages')}</dt>
                <dd>
                  <LanguageNames codes={therapist.languages} />
                </dd>
              </div>
            </dl>
          </>
        )}
      </div>
    </article>
  );
}

function LanguageNames({ codes }) {
  const { i18n } = useTranslation();
  const names = new Intl.DisplayNames(i18n.language, { type: 'language' });
  return codes.map((code) => names.of(code)).join(', ');
}
