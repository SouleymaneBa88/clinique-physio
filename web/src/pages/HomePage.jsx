/**
 * Page d'accueil, adresse /. Lit le catalogue public : GET /services, /therapists et /availability
 * (api/catalogue.js). Aucune connexion requise.
 */

import { useEffect, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';

import { useServices, useSlots, useTherapists } from '../api/catalogue.js';
import { CLINIC } from '../clinic.js';
import Icon from '../components/Icon.jsx';
import { LogoMark } from '../components/Logo.jsx';
import { usePageHeading } from '../components/Page.jsx';
import ServiceCards from '../components/ServiceCards.jsx';
import TherapistCard from '../components/TherapistCard.jsx';
import { addDays, clinicDay, clinicToday, formatShortDay, formatTime, mondayOf } from '../dates.js';

// L'API accepte 14 jours au plus, aujourd'hui compris.
const SEARCH_DAYS = 14;
const SLOTS_SHOWN = 3;
const TEAM_SHOWN = 4;

/** Les sections de l'accueil, dans l'ordre de la maquette. */
export default function HomePage() {
  return (
    <>
      <Hero />
      <Care />
      <Steps />
      <Team />
      <AppPromo />
      <FindUs />
    </>
  );
}

/** Bandeau du haut : vidéo, titre de la page et réservation rapide. */
function Hero() {
  const { t } = useTranslation();
  const heading = usePageHeading(t('home.title'));

  return (
    <section className="hero">
      <HeroVideo />
      <div className="container hero-content">
        <h1 ref={heading} tabIndex={-1} className="display">
          {t('home.title')}
        </h1>
        <p className="hero-lead">{t('home.intro')}</p>
        <QuickBooking />
      </div>
      <div className="angle-badge" aria-hidden="true">
        <strong>72°</strong>
        <span>
          {t('home.badgeMotion')}
          <br />
          {t('home.badgeWeek')}
        </span>
      </div>
    </section>
  );
}

/**
 * Vidéo d'ambiance, sans son. Elle ne démarre pas seule si la personne a demandé moins
 * de mouvement, et un bouton l'arrête en tout temps (WCAG 2.2.2).
 */
function HeroVideo() {
  const { t } = useTranslation();
  const video = useRef(null);
  const [playing, setPlaying] = useState(false);

  useEffect(() => {
    const element = video.current;
    const calm = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    if (!element?.play || calm) return;
    // Certains navigateurs ne renvoient pas de promesse, ou refusent la lecture automatique.
    Promise.resolve(element.play()).then(
      () => setPlaying(true),
      () => setPlaying(false),
    );
  }, []);

  function toggle() {
    const element = video.current;
    if (playing) {
      element.pause();
      setPlaying(false);
    } else {
      Promise.resolve(element.play()).then(
        () => setPlaying(true),
        () => setPlaying(false),
      );
    }
  }

  return (
    <>
      <div className="hero-media" aria-hidden="true">
        <video ref={video} muted loop playsInline preload="metadata" poster="/media/hero.jpg">
          <source src="/media/hero.mp4" type="video/mp4" />
        </video>
      </div>
      <button type="button" className="video-toggle" onClick={toggle} aria-pressed={!playing}>
        <Icon name={playing ? 'pause' : 'play'} size={14} />
        {t(playing ? 'home.video.pause' : 'home.video.play')}
      </button>
    </>
  );
}

/** Choisir un service et voir tout de suite les trois prochaines plages libres. */
function QuickBooking() {
  const { t, i18n } = useTranslation();
  const services = useServices();
  const [chosen, setChosen] = useState(null);
  const service = services.data?.find(({ id }) => id === chosen) ?? services.data?.[0];

  return (
    <div className="quick-booking">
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

/**
 * Les trois prochaines plages libres du service choisi, sur 14 jours ; chacune ouvre /reserver déjà
 * remplie.
 */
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
        {t('home.nextSlots', { service: name.toLowerCase(), minutes: service.duration_min })}
      </p>
      <ul className="slot-cards" aria-busy={slots.isPending}>
        {slots.isPending &&
          Array.from({ length: SLOTS_SHOWN }, (_, index) => (
            <li key={index} className="slot-card skeleton" />
          ))}
        {next.map(({ start, therapist_id }) => {
          const therapist = therapists.data?.find(({ id }) => id === therapist_id);
          const search = new URLSearchParams({
            service: service.id,
            semaine: mondayOf(clinicDay(start)),
            plage: start,
          });
          return (
            <li key={start}>
              <Link className="slot-card" to={`/reserver?${search}`}>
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

/** Section « Nos soins » : les cartes des services (ServiceCards). */
function Care() {
  const { t } = useTranslation();

  return (
    <section className="section care" aria-labelledby="soins">
      <span className="blob blob-lime care-blob-1" aria-hidden="true" />
      <span className="blob blob-coral care-blob-2" aria-hidden="true" />
      <span className="blob blob-green care-blob-3" aria-hidden="true" />
      <div className="container">
        <header className="section-head centered">
          <p className="eyebrow">{t('home.careEyebrow')}</p>
          <h2 id="soins" className="title">
            {t('home.careTitle')}
          </h2>
          <p className="muted">{t('home.careNote')}</p>
        </header>
        <ServiceCards />
      </div>
    </section>
  );
}

const STEPS = ['choose', 'pay', 'confirmed'];

/** Les trois étapes d'une réservation : choisir, payer le dépôt, c'est confirmé. */
function Steps() {
  const { t } = useTranslation();

  return (
    <section className="section" aria-labelledby="etapes">
      <div className="container">
        <h2 id="etapes" className="title centered">
          {t('home.stepsTitle')}
        </h2>
        <ol className="steps">
          {STEPS.map((key, index) => (
            <li key={key} className={`step step-${index + 1} reveal`}>
              <span className="step-number" aria-hidden="true">
                {index + 1}
              </span>
              <h3>{t(`home.steps.${key}.title`)}</h3>
              <p>{t(`home.steps.${key}.body`)}</p>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}

/** Aperçu de l'équipe : les quatre premiers thérapeutes et un lien vers /therapeutes. */
function Team() {
  const { t } = useTranslation();
  const therapists = useTherapists();
  const count = therapists.data?.length ?? 0;

  return (
    <section className="section section-tight-top" aria-labelledby="equipe">
      <div className="container">
        <div className="section-head split">
          <h2 id="equipe" className="title">
            {count ? t('home.teamTitle', { count }) : t('home.teamTitleShort')}
          </h2>
          <Link className="button button-outline" to="/therapeutes">
            {t('home.teamLink')} <Icon name="arrowRight" size={16} />
          </Link>
        </div>
        <ul className="team-grid">
          {therapists.isPending &&
            Array.from({ length: TEAM_SHOWN }, (_, index) => (
              <li key={index} className="team-card skeleton" />
            ))}
          {therapists.data?.slice(0, TEAM_SHOWN).map((therapist, index) => (
            <li key={therapist.id}>
              <TherapistCard therapist={therapist} index={index} compact />
            </li>
          ))}
        </ul>
        {therapists.isError && <p className="muted">{t('errors.network')}</p>}
      </div>
    </section>
  );
}

const EXERCISES = [
  ['bridge', true],
  ['wallSquat', true],
  ['kneeExtension', false],
];

/** Présentation de l'application mobile, avec une maquette de téléphone. */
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
              <h3>{t('home.reminders.title')}</h3>
              <p>{t('home.reminders.body')}</p>
            </li>
            <li>
              <h3>{t('home.biometrics.title')}</h3>
              <p>{t('home.biometrics.body')}</p>
            </li>
          </ul>
        </div>
      </div>
    </section>
  );
}

/** Adresse, heures, accès et téléphone de la clinique, avec un plan dessiné. */
function FindUs() {
  const { t } = useTranslation();
  const rows = [
    ['pin', `${CLINIC.street}, ${CLINIC.city}`],
    ['clock', t('home.findUs.hoursValue')],
    ['access', t('home.findUs.accessValue')],
    ['phone', <a href={CLINIC.phoneHref}>{CLINIC.phone}</a>],
  ];

  return (
    <section id="nous-trouver" className="section" aria-labelledby="acces">
      <div className="container find-grid">
        <div className="find-card">
          <h2 id="acces" className="title title-small">
            {t('home.findUs.title')}
          </h2>
          <ul className="find-facts">
            {rows.map(([icon, value]) => (
              <li key={icon}>
                <span className="find-icon">
                  <Icon name={icon} size={18} />
                </span>
                <span>{value}</span>
              </li>
            ))}
          </ul>
          <a
            className="button button-dark"
            href={CLINIC.directions}
            target="_blank"
            rel="noreferrer"
          >
            {t('home.findUs.directions')}
            <span className="visually-hidden"> {t('common.newTab')}</span>
          </a>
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
    <div className="map-card" role="img" aria-label={t('home.findUs.mapLabel')}>
      <svg viewBox="0 0 660 440" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
        <rect x="38" y="34" width="174" height="132" rx="26" fill="#d3e4db" />
        <g stroke="#ffffff" strokeWidth="24" fill="none">
          <path d="M-20 262 L700 170" />
          <path d="M318 -20 L210 460" />
          <path d="M548 -20 L450 460" />
        </g>
        <circle cx="540" cy="360" r="80" fill="#d9eae1" />
      </svg>
      <span className="map-metro" aria-hidden="true">
        M
      </span>
      <div className="map-pin" aria-hidden="true">
        <span className="map-pin-mark">
          <LogoMark tone="light" />
        </span>
        <span>
          <strong>Clinique Physio</strong>
          <small>{t('home.findUs.metroShort')}</small>
        </span>
      </div>
    </div>
  );
}
