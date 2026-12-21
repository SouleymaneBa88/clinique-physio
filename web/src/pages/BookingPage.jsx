import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom';

import { useServices, useSlots, useTherapists } from '../api/catalogue.js';
import { api } from '../api/client.js';
import { useAuth } from '../auth/context.js';
import { CLINIC } from '../clinic.js';
import Icon from '../components/Icon.jsx';
import { usePageHeading } from '../components/Page.jsx';
import QueryState from '../components/QueryState.jsx';
import { initials } from '../components/TherapistCard.jsx';
import {
  addDays,
  clinicDay,
  clinicHour,
  clinicToday,
  dayParts,
  formatAmount,
  formatDay,
  formatTime,
  mondayOf,
  weekday,
} from '../dates.js';

// Mêmes limites que l'API : 60 jours à l'avance, 14 jours par recherche.
export const BOOKING_DAYS = 60;
const SEARCH_DAYS = 14;
const AFTERNOON = 12;

/**
 * Assistant de réservation : service, thérapeute, jour, heure, puis retenue de la plage.
 * Les choix sont dans l'adresse : un retour arrière ou une connexion ne les perd pas.
 */
export default function BookingPage() {
  const { t } = useTranslation();
  const heading = usePageHeading(t('booking.title'));
  const services = useServices();
  const [held, setHeld] = useState(null);

  return (
    <div className="page booking-page">
      <div className="container">
        <h1 ref={heading} tabIndex={-1} className="booking-title">
          {t('booking.title')}
        </h1>
        <Stepper step={held ? 2 : 1} />
        <QueryState query={services}>
          {(items) =>
            held ? (
              <HeldStep held={held} services={items} onRestart={() => setHeld(null)} />
            ) : (
              <Wizard services={items} onHeld={setHeld} />
            )
          }
        </QueryState>
      </div>
    </div>
  );
}

function Stepper({ step }) {
  const { t } = useTranslation();
  const steps = ['slot', 'deposit', 'confirmed'];

  return (
    <ol className="stepper" aria-label={t('booking.progress')}>
      {steps.map((key, index) => {
        const number = index + 1;
        const state = number < step ? 'done' : number === step ? 'current' : 'todo';
        return (
          <li key={key} className={state} aria-current={state === 'current' ? 'step' : undefined}>
            <span className="stepper-dot">
              {state === 'done' ? <Icon name="check" size={14} /> : number}
            </span>
            {t(`booking.steps.${key}`)}
          </li>
        );
      })}
    </ol>
  );
}

function Wizard({ services, onHeld }) {
  const { t, i18n } = useTranslation();
  const [search, setSearch] = useSearchParams();
  const today = clinicToday();
  const lastDay = addDays(today, BOOKING_DAYS);

  const service = services.find(({ id }) => id === search.get('service')) ?? services[0];
  const therapists = useTherapists(service.id);
  const therapistId = therapists.data?.some(({ id }) => id === search.get('therapeute'))
    ? search.get('therapeute')
    : '';
  const firstMonday = mondayOf(today);
  const monday = validMonday(search.get('semaine'), firstMonday, lastDay);
  const chosen = search.get('plage');

  /** Change des choix ; un nouveau service ou thérapeute annule l'heure choisie. */
  function update(changes) {
    const next = new URLSearchParams(search);
    for (const [name, value] of Object.entries(changes)) {
      if (value) next.set(name, value);
      else next.delete(name);
    }
    setSearch(next, { replace: true });
  }

  const days = Array.from({ length: 7 }, (_, index) => addDays(monday, index));
  const from = days.find((day) => day >= today) ?? monday;
  const to = days.at(-1) < lastDay ? days.at(-1) : lastDay;
  const slots = useSlots({ service: service.id, therapist: therapistId, from, to });
  const earliest = useSlots({
    service: service.id,
    therapist: therapistId,
    from: today,
    to: addDays(today, SEARCH_DAYS - 1),
  });

  const byDay = groupByDay(slots.data ?? []);
  const chosenSlot = slots.data?.find(({ start }) => start === chosen) ?? null;
  const [openDay, setOpenDay] = useState(null);
  const selectedDay =
    (chosenSlot && clinicDay(chosenSlot.start)) ??
    (days.includes(openDay) ? openDay : days.find((day) => byDay[day]?.length));
  const therapistName = (id) => {
    const found = therapists.data?.find((therapist) => therapist.id === id);
    return found ? `${found.first_name} ${found.last_name}` : '';
  };
  const first = earliest.data?.[0];

  function choose(slot) {
    update({ plage: slot.start, semaine: mondayOf(clinicDay(slot.start)) });
  }

  return (
    <div className="booking-grid">
      <div className="booking-steps">
        {first && first.start !== chosen && (
          <button type="button" className="soonest" onClick={() => choose(first)}>
            <Icon name="zap" size={22} />
            <span>
              <strong>
                {t('booking.soonest', {
                  day: formatDay(clinicDay(first.start), i18n.language),
                  time: formatTime(first.start, i18n.language),
                  name: therapistId ? therapistName(first.therapist_id) : t('booking.anyoneInline'),
                })}
              </strong>
              <small>{t('booking.soonestHint')}</small>
            </span>
          </button>
        )}

        <fieldset className="booking-card">
          <legend>{t('booking.service')}</legend>
          <div className="option-grid">
            {services.map((item) => (
              <label key={item.id} className="option">
                <input
                  type="radio"
                  name="service"
                  checked={item.id === service.id}
                  onChange={() => update({ service: item.id, plage: '' })}
                />
                <span>
                  <strong>{item[`name_${i18n.language}`]}</strong>
                  <small>
                    {t('booking.serviceFacts', {
                      minutes: item.duration_min,
                      price: formatAmount(item.price_cents, i18n.language),
                    })}
                  </small>
                </span>
              </label>
            ))}
          </div>
        </fieldset>

        <fieldset className="booking-card">
          <legend>{t('booking.therapist')}</legend>
          <div className="person-chips">
            <label className="person-chip">
              <input
                type="radio"
                name="therapist"
                checked={therapistId === ''}
                onChange={() => update({ therapeute: '', plage: '' })}
              />
              <span>
                <span className="person-avatar first">{t('booking.firstShort')}</span>
                {t('booking.anyone')}
              </span>
            </label>
            {therapists.data?.map((therapist) => (
              <label key={therapist.id} className="person-chip">
                <input
                  type="radio"
                  name="therapist"
                  checked={therapistId === therapist.id}
                  onChange={() => update({ therapeute: therapist.id, plage: '' })}
                />
                <span>
                  <span className="person-avatar" aria-hidden="true">
                    {initials(therapist)}
                  </span>
                  {therapist.first_name} {therapist.last_name}
                </span>
              </label>
            ))}
          </div>
        </fieldset>

        <section className="booking-card" aria-labelledby="choix-heure">
          <div className="week-head">
            <h2 id="choix-heure">{t('booking.when', { day: formatDay(monday, i18n.language) })}</h2>
            <div className="week-arrows">
              <button
                type="button"
                className="round-button"
                disabled={monday <= firstMonday}
                onClick={() => update({ semaine: addDays(monday, -7), plage: '' })}
                aria-label={t('booking.previousWeek')}
              >
                <Icon name="chevronLeft" />
              </button>
              <button
                type="button"
                className="round-button"
                disabled={addDays(monday, 7) > lastDay}
                onClick={() => update({ semaine: addDays(monday, 7), plage: '' })}
                aria-label={t('booking.nextWeek')}
              >
                <Icon name="chevronRight" />
              </button>
            </div>
          </div>
          <p className="visually-hidden" aria-live="polite">
            {slots.isSuccess &&
              t('booking.weekAnnounce', {
                day: formatDay(monday, i18n.language),
                count: slots.data.length ? Object.keys(byDay).length : 0,
              })}
          </p>
          <DayPicker
            days={days}
            byDay={byDay}
            today={today}
            lastDay={lastDay}
            loading={slots.isPending}
            selected={selectedDay}
            onSelect={(day) => {
              setOpenDay(day);
              update({ plage: '' });
            }}
          />
          {slots.isError && (
            <div role="alert" className="inline-alert">
              <p>{t('errors.network')}</p>
              <button
                type="button"
                className="button button-outline"
                onClick={() => slots.refetch()}
              >
                {t('common.retry')}
              </button>
            </div>
          )}
          {slots.isSuccess && !selectedDay && <p className="empty">{t('booking.noneThisWeek')}</p>}
          {selectedDay && byDay[selectedDay] && (
            <TimePicker
              key={selectedDay}
              slots={byDay[selectedDay]}
              chosen={chosen}
              onChoose={choose}
              day={selectedDay}
            />
          )}
          <p className="small muted">{t('booking.footnote')}</p>
        </section>
      </div>

      <Summary
        service={service}
        slot={chosenSlot}
        therapistLabel={therapistId ? therapistName(therapistId) : t('booking.anyoneSummary')}
        therapistId={therapistId}
        onHeld={onHeld}
        onTaken={() => {
          update({ plage: '' });
          slots.refetch();
          earliest.refetch();
        }}
      />
    </div>
  );
}

export function DayPicker({ days, byDay, today, lastDay, loading, selected, onSelect }) {
  const { t, i18n } = useTranslation();

  return (
    <ul className="day-picker">
      {days.map((day) => {
        const parts = dayParts(day, i18n.language);
        const count = byDay[day]?.length ?? 0;
        const outside = day < today || day > lastDay;
        const weekend = weekday(day) === 0 || weekday(day) === 6;
        let note;
        if (loading) note = '…';
        else if (outside) note = '—';
        else if (count) note = t('booking.free', { count });
        else note = t(weekend ? 'booking.closed' : 'booking.full');

        return (
          <li key={day}>
            <button
              type="button"
              className={day === selected ? 'day selected' : 'day'}
              disabled={loading || outside || count === 0}
              aria-pressed={day === selected}
              aria-label={`${formatDay(day, i18n.language)} : ${note}`}
              onClick={() => onSelect(day)}
            >
              <span className="day-name">{parts.weekday}</span>
              <span className="day-number">{parts.number}</span>
              <span className="day-note">{note}</span>
            </button>
          </li>
        );
      })}
    </ul>
  );
}

export function TimePicker({ slots, chosen, onChoose, day }) {
  const { t, i18n } = useTranslation();
  const groups = [
    ['morning', slots.filter(({ start }) => clinicHour(start) < AFTERNOON)],
    ['afternoon', slots.filter(({ start }) => clinicHour(start) >= AFTERNOON)],
  ];

  return (
    <div className="time-groups">
      {groups.map(
        ([key, items]) =>
          items.length > 0 && (
            <fieldset key={key} className="time-group">
              <legend>{t(`booking.${key}`)}</legend>
              <div className="time-pills">
                {items.map((slot) => (
                  <label key={slot.start} className="time-pill">
                    <input
                      type="radio"
                      name={`heure-${day}`}
                      checked={slot.start === chosen}
                      onChange={() => onChoose(slot)}
                    />
                    <span>{formatTime(slot.start, i18n.language)}</span>
                  </label>
                ))}
              </div>
            </fieldset>
          ),
      )}
    </div>
  );
}

function Summary({ service, slot, therapistLabel, therapistId, onHeld, onTaken }) {
  const { t, i18n } = useTranslation();
  const { status, account } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState(null);
  const language = i18n.language;

  async function hold() {
    setError(null);
    if (status === 'loading') return;
    if (status !== 'ready') {
      navigate('/connexion', { state: { from: location.pathname + location.search } });
      return;
    }
    if (account.role !== 'patient') {
      setError('staff');
      return;
    }
    setPending(true);
    try {
      const held = await api('/appointments/hold', {
        method: 'POST',
        body: { service_id: service.id, therapist_id: therapistId || null, start: slot.start },
      });
      onHeld(held);
    } catch (problem) {
      setError(problem.code ?? (problem.status ? 'unknown' : 'network'));
      if (problem.code === 'slot_unavailable') onTaken();
    } finally {
      setPending(false);
    }
  }

  return (
    <aside className="summary band-dark" aria-labelledby="resume">
      <div className="summary-head">
        <h2 id="resume" className="summary-kicker">
          {service[`name_${language}`]} ·{' '}
          {t('services.duration', { minutes: service.duration_min })}
        </h2>
        {slot ? (
          <p className="summary-when">
            {formatDay(clinicDay(slot.start), language)}
            <br />
            {formatTime(slot.start, language)}
          </p>
        ) : (
          <p className="summary-when muted-when">{t('booking.pickTime')}</p>
        )}
        <p className="summary-where">
          {therapistLabel} · {CLINIC.street}
        </p>
      </div>
      <dl className="summary-money">
        <div>
          <dt>{t('booking.depositToday')}</dt>
          <dd className="big">{formatAmount(service.deposit_cents, language)}</dd>
        </div>
        <div>
          <dt>{t('booking.balance')}</dt>
          <dd>{formatAmount(service.price_cents - service.deposit_cents, language)}</dd>
        </div>
      </dl>
      {error && (
        <p className="summary-error" role="alert">
          {t([`booking.errors.${error}`, `errors.${error}`, 'errors.unknown'])}
          {error === 'initial_evaluation_required' && (
            <>
              {' '}
              <Link to="/reserver">{t('booking.chooseEvaluation')}</Link>
            </>
          )}
        </p>
      )}
      <button
        type="button"
        className="button button-lime button-block"
        disabled={!slot || pending}
        onClick={hold}
      >
        {pending ? t('booking.holding') : t('booking.continue')}
      </button>
      {slot && status !== 'ready' && status !== 'loading' && (
        <p className="summary-note">{t('booking.loginFirst')}</p>
      )}
      <p className="summary-note">{t('booking.rule')}</p>
    </aside>
  );
}

// Seule la page de paiement de Stripe peut recevoir le patient (ADR 0011).
const STRIPE_CHECKOUT = 'https://checkout.stripe.com/';

/** Étape 2 : la plage est retenue 10 minutes, le temps d'ouvrir le paiement Stripe. */
function HeldStep({ held, services, onRestart }) {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const [paying, setPaying] = useState(false);
  const [error, setError] = useState(null);
  const language = i18n.language;
  const service = services.find(({ id }) => id === held.service_id);
  const left = useCountdown(held.hold_expires_at);
  const expired = left <= 0;
  const minutes = Math.floor(left / 60);
  const seconds = String(left % 60).padStart(2, '0');

  async function pay() {
    setError(null);
    setPaying(true);
    try {
      const started = await api(`/appointments/${held.id}/checkout`, { method: 'POST' });
      if (started.status === 'confirmed') {
        navigate('/compte?paiement=confirme');
      } else if (started.checkout_url?.startsWith(STRIPE_CHECKOUT)) {
        // Le bouton reste en attente : la page change.
        window.location.assign(started.checkout_url);
        return;
      } else {
        setError('payment_unavailable');
      }
    } catch (problem) {
      setError(problem.code ?? (problem.status ? 'unknown' : 'network'));
    }
    setPaying(false);
  }

  return (
    <div className="booking-grid">
      <section className="booking-card held-card" aria-labelledby="retenue">
        <span className={expired ? 'held-badge expired' : 'held-badge'}>
          <Icon name={expired ? 'clock' : 'lock'} size={16} />
          {expired ? t('booking.held.expiredBadge') : t('booking.held.badge')}
        </span>
        <h2 id="retenue">{t(expired ? 'booking.held.expiredTitle' : 'booking.held.title')}</h2>
        {!expired && (
          <p className="countdown" role="timer" aria-live="off">
            <span>{t('booking.held.left')}</span>
            <strong>
              {minutes}:{seconds}
            </strong>
          </p>
        )}
        <p className="muted">{t(expired ? 'booking.held.expiredBody' : 'booking.held.body')}</p>
        {expired ? (
          <button type="button" className="button button-lime" onClick={onRestart}>
            {t('booking.held.again')}
          </button>
        ) : (
          <div className="payment-note">
            <Icon name="card" />
            <div>
              <strong>{t('booking.held.paymentTitle')}</strong>
              <p>{t('booking.held.paymentBody')}</p>
            </div>
          </div>
        )}
      </section>
      <aside className="summary band-dark">
        <div className="summary-head">
          <p className="summary-kicker">
            {service?.[`name_${language}`]} ·{' '}
            {t('services.duration', { minutes: service?.duration_min })}
          </p>
          <p className="summary-when">
            {formatDay(clinicDay(held.start), language)}
            <br />
            {formatTime(held.start, language)}
          </p>
          <p className="summary-where">{CLINIC.street}</p>
        </div>
        <dl className="summary-money">
          <div>
            <dt>{t('booking.depositToday')}</dt>
            <dd className="big">{formatAmount(held.deposit_cents, language)}</dd>
          </div>
          <div>
            <dt>{t('booking.balance')}</dt>
            <dd>{formatAmount(held.price_cents - held.deposit_cents, language)}</dd>
          </div>
        </dl>
        {error && (
          <p className="summary-error" role="alert">
            {t([`booking.errors.${error}`, `errors.${error}`, 'errors.unknown'])}
          </p>
        )}
        <button
          type="button"
          className="button button-lime button-block"
          disabled={expired || paying || error === 'hold_expired'}
          onClick={pay}
        >
          {paying ? t('booking.held.paying') : t('booking.held.pay')}
        </button>
        <p className="summary-note">{t('booking.rule')}</p>
      </aside>
    </div>
  );
}

/** Secondes restantes avant l'instant donné, mises à jour chaque seconde. */
function useCountdown(until) {
  const remaining = () => Math.max(0, Math.round((Date.parse(until) - Date.now()) / 1000));
  const [left, setLeft] = useState(remaining);

  useEffect(() => {
    const timer = setInterval(() => setLeft(remaining()), 1000);
    return () => clearInterval(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [until]);

  return left;
}

/** { jour: [une plage par heure] } : plusieurs thérapeutes libres à la même heure = une plage. */
export function groupByDay(slots) {
  const days = {};
  for (const slot of slots) {
    const list = (days[clinicDay(slot.start)] ??= []);
    if (!list.some(({ start }) => start === slot.start)) list.push(slot);
  }
  return days;
}

/** Une adresse modifiée à la main ne doit pas casser la page. */
function validMonday(value, first, lastDay) {
  const real = /^\d{4}-\d{2}-\d{2}$/.test(value ?? '') && !Number.isNaN(Date.parse(value));
  // addDays(…, 0) refuse aussi un 30 février, que Date.parse accepte.
  if (!real || addDays(value, 0) !== value) return first;
  const monday = mondayOf(value);
  return monday < first || monday > lastDay ? first : monday;
}
