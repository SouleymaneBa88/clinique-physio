/** Liste publique des thérapeutes (B-AVL-05), adresse /therapeutes ; GET /therapists. */

import { useTranslation } from 'react-i18next';

import { useTherapists } from '../api/catalogue.js';
import Page from '../components/Page.jsx';
import QueryState from '../components/QueryState.jsx';
import TherapistCard from '../components/TherapistCard.jsx';

/** Liste publique des thérapeutes, avec leurs spécialités. */
export default function TherapistsPage() {
  const { t } = useTranslation();
  const therapists = useTherapists();

  return (
    <Page title={t('therapists.title')} intro={t('therapists.intro')} wide>
      <QueryState query={therapists}>
        {(items) => (
          <ul className="team-grid">
            {items.map((therapist, index) => (
              <li key={therapist.id}>
                <TherapistCard therapist={therapist} index={index} />
              </li>
            ))}
          </ul>
        )}
      </QueryState>
    </Page>
  );
}
