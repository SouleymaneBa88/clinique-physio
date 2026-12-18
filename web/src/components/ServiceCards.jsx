import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';

import { useServices } from '../api/catalogue.js';
import { formatAmount } from '../dates.js';
import Icon from './Icon.jsx';

// Une teinte par carte, l'évaluation initiale en premier et en foncé, comme sur la maquette.
const TONES = ['tone-dark', 'tone-sage', 'tone-mint', 'tone-peach', 'tone-lime'];

/** Les services, prix et dépôts lus dans l'API : jamais de prix écrit en dur. */
export default function ServiceCards({ detailed = false }) {
  const { t, i18n } = useTranslation();
  const language = i18n.language;
  const services = useServices();

  if (services.isError) {
    return (
      <div role="alert" className="card card-soft">
        <p>{t('errors.network')}</p>
        <button type="button" className="button button-outline" onClick={() => services.refetch()}>
          {t('common.retry')}
        </button>
      </div>
    );
  }

  const items = [...(services.data ?? [])].sort(
    (a, b) => b.is_initial_evaluation - a.is_initial_evaluation,
  );

  return (
    <ul className={detailed ? 'service-grid detailed' : 'service-grid'}>
      {services.isPending &&
        TONES.slice(0, 4).map((tone) => <li key={tone} className="service-card skeleton" />)}
      {items.map((service, index) => {
        const name = service[`name_${language}`];
        return (
          <li key={service.id} className={`service-card ${TONES[index % TONES.length]}`}>
            <span className="duration-pill">
              {t('services.duration', { minutes: service.duration_min })}
            </span>
            <h3>{name}</h3>
            <p className="service-description">{service[`description_${language}`]}</p>
            {service.is_initial_evaluation && (
              <p className="service-flag">{t('services.required')}</p>
            )}
            <p className="service-price">
              <strong>{formatAmount(service.price_cents, language)}</strong>
              <span>
                {t('services.deposit', { amount: formatAmount(service.deposit_cents, language) })}
              </span>
            </p>
            {detailed && (
              <Link
                className="service-link"
                to={`/reserver?service=${service.id}`}
                aria-label={`${t('services.slots')} : ${name}`}
              >
                {t('services.slots')} <Icon name="arrowRight" size={16} />
              </Link>
            )}
          </li>
        );
      })}
    </ul>
  );
}
