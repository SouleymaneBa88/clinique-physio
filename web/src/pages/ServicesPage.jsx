import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';

import { useServices } from '../api/catalogue.js';
import Page from '../components/Page.jsx';
import QueryState from '../components/QueryState.jsx';
import { formatPrice } from '../dates.js';

export default function ServicesPage() {
  const { t, i18n } = useTranslation();
  const language = i18n.language;
  const services = useServices();

  return (
    <Page title={t('services.title')}>
      <p>{t('services.intro')}</p>
      <QueryState query={services}>
        {(items) => (
          <ul className="rows">
            {items.map((service) => {
              const name = service[`name_${language}`];
              return (
                <li key={service.id}>
                  <h2>{name}</h2>
                  <p>{service[`description_${language}`]}</p>
                  <p>
                    {t('services.facts', {
                      minutes: service.duration_min,
                      price: formatPrice(service.price_cents, language),
                      deposit: formatPrice(service.deposit_cents, language),
                    })}
                  </p>
                  <Link
                    to={`/plages/${service.id}`}
                    aria-label={`${t('services.slots')} : ${name}`}
                  >
                    {t('services.slots')}
                  </Link>
                </li>
              );
            })}
          </ul>
        )}
      </QueryState>
    </Page>
  );
}
