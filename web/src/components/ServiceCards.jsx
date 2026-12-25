/**
 * Cartes des services de la clinique (GET /services, via api/catalogue.js). Utilisé par HomePage et
 * ServicesPage.
 */

import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';

import { useServices } from '../api/catalogue.js';
import { formatAmount } from '../dates.js';
import Icon from './Icon.jsx';

// Icône et couleur de tuile selon le genre de soin, comme sur la maquette.
const KINDS = {
  evaluation: 'clipboard',
  followup: 'pulse',
  sport: 'run',
  surgery: 'shieldPlus',
};

/** Le genre d'un service, d'après son nom anglais : l'API ne le donne pas autrement. */
export function serviceKind(service) {
  if (service.is_initial_evaluation) return 'evaluation';
  const name = service.name_en.toLowerCase();
  if (name.includes('sport')) return 'sport';
  if (name.includes('surg')) return 'surgery';
  return 'followup';
}

/** Les services, prix et dépôts lus dans l'API : jamais de prix écrit en dur. */
export default function ServiceCards() {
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
    <ul className="care-grid">
      {services.isPending &&
        Array.from({ length: 4 }, (_, index) => <li key={index} className="care-card skeleton" />)}
      {items.map((service) => {
        const name = service[`name_${language}`];
        const kind = serviceKind(service);
        return (
          <li key={service.id} className="care-card reveal">
            <span className={`care-icon care-${kind}`} aria-hidden="true">
              <Icon name={KINDS[kind]} size={24} />
            </span>
            <h3>{name}</h3>
            <p className="care-description">{service[`description_${language}`]}</p>
            <div className="care-foot">
              <p className="care-price">
                <small>
                  {t('services.facts', {
                    minutes: service.duration_min,
                    deposit: formatAmount(service.deposit_cents, language),
                  })}
                </small>
                <strong>{formatAmount(service.price_cents, language)}</strong>
              </p>
              <Link
                className="round-link"
                to={`/reserver?service=${service.id}`}
                aria-label={`${t('services.slots')} : ${name}`}
              >
                <Icon name="arrowRight" size={18} />
              </Link>
            </div>
          </li>
        );
      })}
    </ul>
  );
}
