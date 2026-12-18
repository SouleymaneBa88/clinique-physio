import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';

import { useServices, useSlots, useTherapists } from '../api/catalogue.js';
import { CLINIC } from '../clinic.js';
import Icon from '../components/Icon.jsx';
import { usePageHeading } from '../components/Page.jsx';
import ServiceCards from '../components/ServiceCards.jsx';
import TherapistCard from '../components/TherapistCard.jsx';
import { addDays, clinicDay, clinicToday, formatShortDay, formatTime, mondayOf } from '../dates.js';

// L'API accepte 14 jours au plus, aujourd'hui compris.
const SEARCH_DAYS = 14;
const SLOTS_SHOWN = 3;

export default function HomePage() {
  return (
    <>
      <Hero />
      <Pricing />
      <Steps />
      <Therapists />
      <AppPromo />
      <CancellationRule />
      <FindUs />
      <Privacy />
    </>
  );
}

function Hero() {
  const { t } = useTranslation();
  const heading = usePageHeading(t('home.title'));

  return (
    <section className="hero band-dark">
      <div className="container hero-grid">
        <div className="hero-copy">
          <h1 ref={heading} tabIndex={-1} className="display">
            {t('home.title')}
          </h1>
          <p className="lead">{t('home.intro')}</p>
          <QuickBooking />
        </div>
        <HeroArt />
      </div>
    </section>
  );
}

/** Choisir un service et voir tout de suite les trois prochaines plages libres. */
function QuickBooking() {
  const { t, i18n } = useTranslation();
  const services = useServices();
  const [chosen, setChosen] = useState(null);
  const service = services.data?.find(({ id }) => id === chosen) ?? services.data?.[0];

  return (
    <div className="quick-booking glass">
      <fieldset className="chips">
        <legend>{t('home.comingFor')}</legend>
        {services.isPending && <span className="skeleton chip-skeleton" />}
        {services.data?.map(({ id, ...names }) => (
          <label key={id} className="chip">
            <input
              type="radio"
              name="service"
              value={id}
              checked={service?.id === id}
              onChange={() => setChosen(id)}
            />
            <span>{names[`name_${i18n.language}`]}</span>
          </label>
        ))}
      </fieldset>
      {services.isError && <p className="on-dark-muted">{t('errors.network')}</p>}
      {service && <NextSlots service={service} />}
    </div>
  );
}

function NextSlots({ service }) {
  const { t, i18n } = useTranslation();
  const today = clinicToday();
  const slots = useSlots({ service: service.id, from: today, to: addDays(today, SEARCH_DAYS - 1) });
  const therapists = useTherapists(service.id);
  const name = service[`name_${i18n.language}`];

  const next = [];
  for (const slot of slots.data ?? []) {
    if (!next.some(({ start }) => start === slot.start)) next.push(slot);
    if (next.length === SLOTS_SHOWN) break;
  }

  return (
    <>
      <p className="quick-caption">
        {t('home.nextSlots', { service: name, minutes: service.duration_min })}
      </p>
      <ul className="slot-cards" aria-busy={slots.isPending}>
        {slots.isPending &&
          Array.from({ length: SLOTS_SHOWN }, (_, index) => (
            <li key={index} className="slot-card skeleton" />
          ))}
        {next.map(({ start, therapist_id }) => {
          const therapist = therapists.data?.find(({ id }) => id === therapist_id);
          return (
            <li key={start}>
              <Link
                className="slot-card"
                to={`/reserver?${new URLSearchParams({ service: service.id, semaine: mondayOf(clinicDay(start)), plage: start })}`}
              >
                <span className="slot-day">{formatShortDay(clinicDay(start), i18n.language)}</span>
                <time dateTime={start}>{formatTime(start, i18n.language)}</time>
                <span className="slot-who">
                  {therapist ? `${therapist.first_name} ${therapist.last_name}` : ' '}
                </span>
              </Link>
            </li>
          );
        })}
      </ul>
      {slots.isSuccess && next.length === 0 && <p className="on-dark-muted">{t('home.noSlots')}</p>}
      {slots.isError && <p className="on-dark-muted">{t('errors.network')}</p>}
      <Link className="button button-lime button-block" to={`/reserver?service=${service.id}`}>
        {t('home.allSlots')} <Icon name="arrowRight" size={18} />
      </Link>
    </>
  );
}

/** Le goniomètre du logo en grand, qui s'ouvre jusqu'à 72°. Purement décoratif. */
function HeroArt() {
  const { t } = useTranslation();

  return (
    <div className="hero-art" aria-hidden="true">
      <svg viewBox="0 0 440 400" className="hero-svg">
        <circle cx="300" cy="130" r="120" fill="var(--lime)" />
        <circle cx="120" cy="118" r="62" fill="var(--coral)" className="float" />
        <path d="M70 330 L330 330 A260 260 0 0 0 150.3 82.7 Z" fill="#ffffff" opacity=".07" />
        <path
          d="M70 330 m140 0 A140 140 0 0 0 113.3 197"
          fill="none"
          stroke="var(--lime)"
          strokeWidth="6"
          strokeLinecap="round"
          strokeDasharray="4 12"
        />
        <g className="arm">
          <path d="M70 330 L150 83" stroke="#ffffff" strokeWidth="26" strokeLinecap="round" />
        </g>
        <path d="M70 330 H330" stroke="#ffffff" strokeWidth="26" strokeLinecap="round" />
        <circle cx="70" cy="330" r="26" fill="var(--coral)" />
        <circle cx="70" cy="330" r="10" fill="#ffffff" />
      </svg>
      <div className="angle-badge">
        <strong>72°</strong>
        <span>
          {t('home.badgeMotion')}
          <br />
          {t('home.badgeWeek')}
        </span>
      </div>
    </div>
  );
}

function Pricing() {
  const { t } = useTranslation();

  return (
    <section className="section" aria-labelledby="tarifs">
      <div className="container">
        <div className="section-head split">
          <h2 id="tarifs" className="title">
            {t('home.pricingTitle')}
          </h2>
          <p className="muted">{t('home.pricingNote')}</p>
        </div>
        <ServiceCards />
      </div>
    </section>
  );
}

const STEPS = [
  ['service', 'list', 'step-dark'],
  ['therapist', 'user', 'step-sage'],
  ['slot', 'clock', 'step-lime'],
  ['deposit', 'card', 'step-peach'],
];

function Steps() {
  const { t } = useTranslation();

  return (
    <section className="section section-tight" aria-labelledby="etapes">
      <div className="container">
        <div className="panel-sage">
          <h2 id="etapes" className="title title-small">
            {t('home.stepsTitle')}
          </h2>
          <ol className="steps">
            {STEPS.map(([key, icon, tone]) => (
              <li key={key} className="step">
                <span className={`step-icon ${tone}`}>
                  <Icon name={icon} size={18} />
                </span>
                <h3>{t(`home.steps.${key}.title`)}</h3>
                <p>{t(`home.steps.${key}.body`)}</p>
              </li>
            ))}
          </ol>
        </div>
      </div>
    </section>
  );
}

function Therapists() {
  const { t } = useTranslation();
  const therapists = useTherapists();

  return (
    <section className="section" aria-labelledby="equipe">
      <div className="container">
        <div className="section-head">
          <h2 id="equipe" className="title">
            {t('home.teamTitle')}
          </h2>
          <p className="muted">{t('home.teamNote')}</p>
        </div>
        <ul className="therapist-grid compact">
          {therapists.isPending &&
            Array.from({ length: 4 }, (_, index) => (
              <li key={index} className="therapist-card skeleton" />
            ))}
          {therapists.data?.map((therapist) => (
            <li key={therapist.id}>
              <TherapistCard therapist={therapist} compact />
            </li>
          ))}
        </ul>
        {therapists.isError && <p className="muted">{t('errors.network')}</p>}
        <Link className="text-link" to="/therapeutes">
          {t('home.teamLink')} <Icon name="arrowRight" size={16} />
        </Link>
      </div>
    </section>
  );
}

const EXERCISES = [
  ['bridge', true],
  ['wallSquat', true],
  ['kneeExtension', false],
];

function AppPromo() {
  const { t } = useTranslation();

  return (
    <section className="section band-dark app-promo" aria-labelledby="application">
      <div className="container app-grid">
        <div className="phone-stage" aria-hidden="true">
          <span className="phone-halo" />
          <span className="phone-dot" />
          <div className="phone">
            <p className="phone-date">{t('home.phone.date')}</p>
            <p className="phone-title">{t('home.phone.title')}</p>
            <span className="phone-progress">
              <span />
            </span>
            <ul>
              {EXERCISES.map(([key, done]) => (
                <li key={key} className={done ? 'done' : undefined}>
                  <span className="tick">{done && <Icon name="check" size={14} />}</span>
                  <span>
                    <strong>{t(`home.phone.${key}`)}</strong>
                    <small>{t(`home.phone.${key}Dose`)}</small>
                  </span>
                </li>
              ))}
            </ul>
            <div className="phone-next">
              <small>{t('home.phone.next')}</small>
              <strong>{t('home.phone.nextWhen')}</strong>
            </div>
          </div>
        </div>
        <div>
          <h2 id="application" className="title on-dark">
            {t('home.appTitle')}
          </h2>
          <p className="lead">{t('home.appBody')}</p>
          <ul className="feature-tiles">
            <li>
              <Icon name="bell" />
              <h3>{t('home.reminders.title')}</h3>
              <p>{t('home.reminders.body')}</p>
            </li>
            <li>
              <Icon name="scan" />
              <h3>{t('home.biometrics.title')}</h3>
              <p>{t('home.biometrics.body')}</p>
            </li>
          </ul>
        </div>
      </div>
    </section>
  );
}

function CancellationRule() {
  const { t } = useTranslation();

  return (
    <section className="section" aria-labelledby="regle">
      <div className="container">
        <h2 id="regle" className="title">
          {t('home.ruleTitle')}
        </h2>
        <ol className="rule-timeline">
          <li className="rule-refund">
            <span className="rule-when">{t('home.rule.earlyWhen')}</span>
            <strong>{t('home.rule.early')}</strong>
            <Icon name="refund" className="rule-icon" />
          </li>
          <li className="rule-kept">
            <span className="rule-when">{t('home.rule.lateWhen')}</span>
            <strong>{t('home.rule.late')}</strong>
            <Icon name="wallet" className="rule-icon" />
          </li>
          <li className="rule-appointment">
            <Icon name="calendar" />
            <strong>{t('home.rule.appointment')}</strong>
          </li>
        </ol>
        <p className="muted small">{t('home.rule.timezone')}</p>
      </div>
    </section>
  );
}

function FindUs() {
  const { t } = useTranslation();
  const rows = [
    ['address', `${CLINIC.street}, ${CLINIC.city}`],
    ['metro', t('home.findUs.metroValue')],
    ['parking', t('home.findUs.parkingValue')],
    ['access', t('home.findUs.accessValue')],
    ['phone', <a href={CLINIC.phoneHref}>{CLINIC.phone}</a>],
    ['hours', t('home.findUs.hoursValue')],
  ];

  return (
    <section id="nous-trouver" className="section" aria-labelledby="acces">
      <div className="container find-grid">
        <div className="card card-sage find-card">
          <h2 id="acces" className="title title-small">
            {t('home.findUs.title')}
          </h2>
          <dl className="facts">
            {rows.map(([key, value]) => (
              <div key={key}>
                <dt>{t(`home.findUs.${key}`)}</dt>
                <dd>{value}</dd>
              </div>
            ))}
          </dl>
        </div>
        <MapArt />
      </div>
    </section>
  );
}

/** Plan stylisé du quartier : la clinique est fictive, une vraie carte serait trompeuse. */
function MapArt() {
  const { t } = useTranslation();

  return (
    <div className="map-card band-dark" role="img" aria-label={t('home.findUs.mapLabel')}>
      <svg viewBox="0 0 400 300" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
        <g stroke="#ffffff" strokeOpacity=".09" strokeWidth="14" fill="none">
          <path d="M-20 70 L420 40" />
          <path d="M-20 190 L420 160" />
          <path d="M80 -20 L120 320" />
          <path d="M260 -20 L300 320" />
        </g>
        <path
          d="M-20 250 Q120 210 200 140 T420 90"
          stroke="var(--coral)"
          strokeWidth="6"
          fill="none"
          strokeLinecap="round"
          strokeDasharray="1 14"
        />
        <circle cx="200" cy="140" r="58" fill="var(--lime)" opacity=".18" />
        <circle cx="200" cy="140" r="30" fill="var(--lime)" opacity=".35" />
        <circle cx="200" cy="140" r="12" fill="var(--lime)" />
        <circle cx="340" cy="100" r="9" fill="var(--coral)" />
      </svg>
      <div className="map-legend">
        <span>
          <Icon name="pin" size={16} /> {t('clinic.name')}
        </span>
        <span>
          <Icon name="train" size={16} /> {t('home.findUs.metroShort')}
        </span>
      </div>
    </div>
  );
}

function Privacy() {
  const { t } = useTranslation();

  return (
    <section className="section section-rule" aria-labelledby="protection">
      <div className="container privacy-grid">
        <h2 id="protection" className="title title-small">
          {t('home.privacyTitle')}
        </h2>
        {['encrypted', 'law25', 'mfa'].map((key) => (
          <p key={key}>
            <strong>{t(`home.privacy.${key}.title`)}</strong> {t(`home.privacy.${key}.body`)}
          </p>
        ))}
        <Link className="text-link" to="/confidentialite">
          {t('home.privacyLink')} <Icon name="arrowRight" size={16} />
        </Link>
      </div>
    </section>
  );
}
