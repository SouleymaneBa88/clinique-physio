import { useTranslation } from 'react-i18next';

import { useTherapists } from '../api/catalogue.js';
import Page from '../components/Page.jsx';
import QueryState from '../components/QueryState.jsx';

export default function TherapistsPage() {
  const { t, i18n } = useTranslation();
  const therapists = useTherapists();
  const languageNames = new Intl.DisplayNames(i18n.language, { type: 'language' });

  return (
    <Page title={t('therapists.title')}>
      <QueryState query={therapists}>
        {(items) => (
          <ul className="rows">
            {items.map((therapist) => (
              <li key={therapist.id}>
                <h2>
                  {therapist.first_name} {therapist.last_name}
                </h2>
                <p>{t(`professions.${therapist.profession}`)}</p>
                {therapist[`bio_${i18n.language}`] && <p>{therapist[`bio_${i18n.language}`]}</p>}
                <dl className="details">
                  <dt>{t('therapists.specialties')}</dt>
                  <dd>
                    {therapist.specialties
                      .map((key) => t(`specialties.${key}`, { defaultValue: key }))
                      .join(', ')}
                  </dd>
                  <dt>{t('therapists.languages')}</dt>
                  <dd>{therapist.languages.map((code) => languageNames.of(code)).join(', ')}</dd>
                </dl>
              </li>
            ))}
          </ul>
        )}
      </QueryState>
    </Page>
  );
}
