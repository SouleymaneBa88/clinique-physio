/**
 * Étape 2 de la réservation : paiement du dépôt par Stripe Elements (B-BKG-03, B-BKG-04). Route :
 * POST /appointments/{id}/pay (api/app/routers/appointments.py, services/payments.py) ; le webhook
 * Stripe (routers/payments.py) confirme aussi le paiement. Sans STRIPE_SECRET_KEY côté API, la
 * route répond 503.
 */

import { Elements, PaymentElement, useElements, useStripe } from '@stripe/react-stripe-js';
import { loadStripe } from '@stripe/stripe-js';
import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router-dom';

import { api } from '../api/client.js';
import { CLINIC } from '../clinic.js';
import Icon from '../components/Icon.jsx';
import { clinicDay, formatAmount, formatDay, formatTime } from '../dates.js';

// Le champ carte reprend les couleurs du site ; il vit dans un cadre servi par Stripe.
const APPEARANCE = {
  theme: 'stripe',
  variables: {
    colorPrimary: '#2f7a62',
    colorText: '#0c2e27',
    colorDanger: '#a93a12',
    borderRadius: '14px',
    fontFamily: 'system-ui, -apple-system, "Segoe UI", sans-serif',
  },
};

/**
 * Étape 2 : la plage est retenue 10 minutes et le dépôt se paie par carte, dans la page
 * (B-BKG-03, B-BKG-04). La carte va directement chez Stripe ; l'API confirme le rendez-vous
 * après avoir relu le paiement chez Stripe, jamais sur la seule foi du navigateur.
 */
export default function HeldStep({ held, services, onRestart }) {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const [payment, setPayment] = useState(null);
  const [stripe, setStripe] = useState(null);
  const [error, setError] = useState(null);
  const [attempt, setAttempt] = useState(0);
  // Carte envoyée à Stripe : la page attend sa réponse, même si les 10 minutes s'achèvent
  // entre-temps. L'API accepte encore le paiement pendant le court délai de confirmation.
  const [paying, setPaying] = useState(false);
  const language = i18n.language;
  const free = held.deposit_cents === 0;
  const service = services.find(({ id }) => id === held.service_id);
  const left = useCountdown(payment?.pay_until ?? held.hold_expires_at);
  const expired = (left <= 0 && !paying) || error === 'hold_expired';
  const minutes = Math.floor(left / 60);
  const seconds = String(left % 60).padStart(2, '0');

  // Le champ carte s'ouvre dès l'arrivée : les 10 minutes servent à payer, pas à attendre.
  useEffect(() => {
    if (free) return undefined;
    let active = true;
    (async () => {
      let started;
      try {
        started = await api(`/appointments/${held.id}/pay`, { method: 'POST' });
      } catch (problem) {
        if (active) setError(problem.code ?? (problem.status ? 'unknown' : 'network'));
        return;
      }
      if (!active) return;
      if (started.status === 'confirmed') {
        navigate('/compte?paiement=paye');
        return;
      }
      let instance = null;
      try {
        instance = started.publishable_key ? await loadStripe(started.publishable_key) : null;
      } catch {
        // Script de Stripe bloqué ou injoignable : traité plus bas.
      }
      if (!active) return;
      if (!instance || !started.client_secret) {
        setError('payment_unavailable');
        return;
      }
      setPayment(started);
      setStripe(instance);
    })();
    return () => {
      active = false;
    };
  }, [held.id, free, navigate, attempt]);

  function retry() {
    setError(null);
    setAttempt((count) => count + 1);
  }

  const ready = Boolean(stripe && payment) && !expired;
  const page = (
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
        {expired && (
          <button type="button" className="button button-lime" onClick={onRestart}>
            {t('booking.held.again')}
          </button>
        )}
        {!expired && !free && (
          <div className="card-field">
            <h3>
              <Icon name="card" size={18} />
              {t('booking.held.card')}
            </h3>
            {ready ? (
              <PaymentElement options={{ layout: 'tabs' }} />
            ) : (
              !error && <p className="muted">{t('booking.held.cardLoading')}</p>
            )}
            {/* <p className="card-note">{t('booking.held.cardNote')}</p> */}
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
            {error.message ?? t([`booking.errors.${error}`, `errors.${error}`, 'errors.unknown'])}
          </p>
        )}
        {free ? (
          <ConfirmFree held={held} expired={expired} onError={setError} />
        ) : ready ? (
          <PayButton held={held} paying={paying} onPaying={setPaying} onError={setError} />
        ) : (
          <button type="button" className="button button-lime button-block" disabled>
            {t('booking.held.pay')}
          </button>
        )}
        {!expired && ['payment_unavailable', 'network', 'unknown'].includes(error) && (
          <button type="button" className="button button-retry button-block" onClick={retry}>
            {t('booking.held.retry')}
          </button>
        )}
        <p className="summary-note">{t('booking.rule')}</p>
      </aside>
    </div>
  );

  if (!ready) return page;
  return (
    <Elements
      stripe={stripe}
      options={{
        clientSecret: payment.client_secret,
        locale: language === 'fr' ? 'fr-CA' : 'en',
        appearance: APPEARANCE,
      }}
    >
      {page}
    </Elements>
  );
}

/** Envoie la carte à Stripe, puis demande à l'API de confirmer le rendez-vous. */
function PayButton({ held, paying, onPaying, onError }) {
  const { t } = useTranslation();
  const stripe = useStripe();
  const elements = useElements();
  const navigate = useNavigate();

  async function pay() {
    if (!stripe || !elements) return;
    onError(null);
    onPaying(true);
    const result = await stripe.confirmPayment({
      elements,
      // Une carte se paie dans la page ; seule une vérification de la banque peut en sortir.
      redirect: 'if_required',
      confirmParams: { return_url: `${window.location.origin}/compte?paiement=recu` },
    });
    if (result.error) {
      // Les messages de Stripe sur la carte sont clairs et traduits ; les autres, non.
      const shown = ['card_error', 'validation_error'].includes(result.error.type);
      onError(shown && result.error.message ? { message: result.error.message } : 'card');
      onPaying(false);
      return;
    }
    try {
      const done = await api(`/appointments/${held.id}/pay`, { method: 'POST' });
      navigate(done.status === 'confirmed' ? '/compte?paiement=paye' : '/compte?paiement=recu');
    } catch (problem) {
      // Carte acceptée mais plage déjà libérée : l'API rembourse le dépôt.
      onError(problem.code ?? 'unknown');
      onPaying(false);
    }
  }

  return (
    <button
      type="button"
      className="button button-lime button-block"
      disabled={!stripe || !elements || paying}
      onClick={pay}
    >
      {paying ? t('booking.held.paying') : t('booking.held.pay')}
    </button>
  );
}

/** Aucun dépôt demandé : le patient confirme, sans carte. */
function ConfirmFree({ held, expired, onError }) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const [pending, setPending] = useState(false);

  async function confirm() {
    onError(null);
    setPending(true);
    try {
      await api(`/appointments/${held.id}/pay`, { method: 'POST' });
      navigate('/compte?paiement=confirme');
    } catch (problem) {
      onError(problem.code ?? (problem.status ? 'unknown' : 'network'));
      setPending(false);
    }
  }

  return (
    <button
      type="button"
      className="button button-lime button-block"
      disabled={expired || pending}
      onClick={confirm}
    >
      {t('booking.held.confirmFree')}
    </button>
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
