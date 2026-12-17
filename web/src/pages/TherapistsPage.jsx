import { useTranslation } from 'react-i18next';

import { useTherapists } from '../api/catalogue.js';
import Page from '../components/Page.jsx';
import QueryState from '../components/QueryState.jsx';
import TherapistCard from '../components/TherapistCard.jsx';

export default function TherapistsPage() {
  const { t } = useTranslation();
  const therapists = useTherapists();

  return (
    <Page title={t('therapists.title')} intro={t('therapists.intro')} wide>
      <QueryState query={therapists}>
        {(items) => (
          <ul className="therapist-grid">
            {items.map((therapist) => (
              <li key={therapist.id}>
                <TherapistCard therapist={therapist} />
              </li>
            ))}
          </ul>
        )}
      </QueryState>
    </Page>
  );
}
