import { useId } from 'react';
import { useTranslation } from 'react-i18next';
import { Link, useParams, useSearchParams } from 'react-router-dom';

import { useServices, useSlots, useTherapists } from '../api/catalogue.js';
import Page from '../components/Page.jsx';
import QueryState from '../components/QueryState.jsx';
import { addDays, clinicDay, clinicToday, formatDay, formatTime } from '../dates.js';

const DAYS_SHOWN = 7;
const BOOKING_DAYS = 60;

/** Plages libres d'un service. Les filtres sont dans l'adresse : elle peut être partagée. */
export default function SlotsPage() {
  const { t, i18n } = useTranslation();
  const { serviceId } = useParams();
  const services = useServices();

  return (
    <QueryState query={services}>
      {(items) => {
        const service = items.find(({ id }) => id === serviceId);
        if (!service) {
          return (
            <Page title={t('notFound.title')}>
              <Link to="/services">{t('services.title')}</Link>
            </Page>
          );
        }
        return (
          <Page title={t('slots.title', { service: service[`name_${i18n.language}`] })}>
            <p>{t('slots.timezone')}</p>
            <SlotSearch service={service} />
          </Page>
        );
      }}
    </QueryState>
  );
}

function SlotSearch({ service }) {
  const { t, i18n } = useTranslation();
  const filterId = useId();
  const [search, setSearch] = useSearchParams();
  const therapists = useTherapists(service.id);

  const today = clinicToday();
  const lastDay = addDays(today, BOOKING_DAYS);
  const from = validDay(search.get('du'), today, lastDay);
  const to = addDays(from, DAYS_SHOWN - 1);
  const therapist = search.get('therapeute') ?? '';
  const slots = useSlots({ service: service.id, therapist, from, to });

  function update(name, value) {
    const next = new URLSearchParams(search);
    if (value) next.set(name, value);
    else next.delete(name);
    setSearch(next, { replace: true });
  }

  const previous = addDays(from, -DAYS_SHOWN);
  const next = addDays(from, DAYS_SHOWN);

  return (
    <>
      <div className="field filter">
        <label htmlFor={filterId}>{t('slots.therapist')}</label>
        <select
          id={filterId}
          value={therapist}
          onChange={(event) => update('therapeute', event.target.value)}
        >
          <option value="">{t('slots.firstAvailable')}</option>
          {therapists.data?.map(({ id, first_name, last_name }) => (
            <option key={id} value={id}>
              {first_name} {last_name}
            </option>
          ))}
        </select>
      </div>
      <div className="week">
        <button
          type="button"
          disabled={from <= today}
          onClick={() => update('du', previous > today ? previous : '')}
        >
          {t('slots.previous')}
        </button>
        <h2 aria-live="polite">
          {t('slots.period', {
            from: formatDay(from, i18n.language),
            to: formatDay(to, i18n.language),
          })}
        </h2>
        <button type="button" disabled={next > lastDay} onClick={() => update('du', next)}>
          {t('slots.next')}
        </button>
      </div>
      <QueryState query={slots}>
        {(items) => <SlotList slots={items} therapists={therapists.data ?? []} />}
      </QueryState>
      <p>{t('slots.soon')}</p>
    </>
  );
}

function SlotList({ slots, therapists }) {
  const { t, i18n } = useTranslation();

  if (slots.length === 0) return <p>{t('slots.none')}</p>;
  return Object.entries(groupByDay(slots)).map(([day, times]) => (
    <section key={day}>
      <h3>{formatDay(day, i18n.language)}</h3>
      <ul className="times">
        {Object.entries(times).map(([start, ids]) => (
          <li key={start}>
            <time dateTime={start}>{formatTime(start, i18n.language)}</time>
            <span>{names(ids, therapists)}</span>
          </li>
        ))}
      </ul>
    </section>
  ));
}

/** { jour: { début: [thérapeutes libres] } }, dans l'ordre reçu de l'API. */
function groupByDay(slots) {
  const days = {};
  for (const { start, therapist_id } of slots) {
    const times = (days[clinicDay(start)] ??= {});
    (times[start] ??= []).push(therapist_id);
  }
  return days;
}

function names(ids, therapists) {
  return therapists
    .filter(({ id }) => ids.includes(id))
    .map(({ first_name, last_name }) => `${first_name} ${last_name}`)
    .join(', ');
}

/** Une adresse modifiée à la main ne doit pas casser la page. */
function validDay(value, first, last) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value ?? '') || !isRealDay(value)) return first;
  return value < first || value > last ? first : value;
}

/** Refuse par exemple le 30 février. */
function isRealDay(value) {
  return !Number.isNaN(Date.parse(value)) && addDays(value, 0) === value;
}
