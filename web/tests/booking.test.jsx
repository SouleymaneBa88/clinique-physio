import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest';

import { addDays, clinicToday, formatTime, mondayOf } from '../src/dates.js';
import fr from '../src/i18n/fr.json';
import i18n from '../src/i18n/index.js';
import { failure, renderApp, stubApi } from './render.jsx';

const service = (id, name, extra = {}) => ({
  id,
  name_fr: name,
  name_en: name,
  description_fr: '',
  description_en: '',
  duration_min: 60,
  price_cents: 11000,
  deposit_cents: 3000,
  is_initial_evaluation: false,
  ...extra,
});
const therapist = (id, first_name) => ({
  id,
  first_name,
  last_name: 'Fictif',
  profession: 'physiotherapist',
  specialties: [],
  languages: ['fr'],
  bio_fr: null,
  bio_en: null,
});
const page = (items) => [200, { items, total: items.length, limit: 50, offset: 0 }];
const day = addDays(clinicToday(), 2);
const week = mondayOf(day);
const slot = (time, therapist_id) => ({ start: `${day}T${time}:00-05:00`, therapist_id });
const MORNING = slot('09:30', 't1').start;
const PATIENT = { email: 'anne@example.com', role: 'patient', mfa_required: false };

const ROUTES = {
  'GET /services': page([
    service('s1', 'Évaluation initiale', { is_initial_evaluation: true }),
    service('s2', 'Suivi', { duration_min: 30, price_cents: 7500, deposit_cents: 2000 }),
  ]),
  'GET /therapists': page([therapist('t1', 'Paul'), therapist('t2', 'Lea')]),
  'GET /availability': [
    200,
    { slots: [slot('09:30', 't1'), slot('09:30', 't2'), slot('15:15', 't1')] },
  ],
};

const button = (name) => screen.getByRole('button', { name });
const availability = (calls) =>
  calls.filter(({ route }) => route.startsWith('GET /availability')).map(({ route }) => route);

beforeEach(() => i18n.changeLanguage('fr'));

describe('choisir une plage', () => {
  test('une seule heure quand plusieurs thérapeutes sont libres, matin et après-midi séparés', async () => {
    stubApi(ROUTES);
    renderApp(`/reserver?service=s1&semaine=${week}`);

    const morning = await screen.findByRole('radio', { name: formatTime(MORNING, 'fr') });
    expect(screen.getAllByRole('radio', { name: /h/ })).toHaveLength(2);
    expect(screen.getByRole('group', { name: fr.booking.morning })).toContainElement(morning);
    expect(screen.getByRole('group', { name: fr.booking.afternoon })).toBeInTheDocument();
  });

  test('montre le dépôt, puis l’heure choisie dans le résumé', async () => {
    stubApi(ROUTES);
    renderApp(`/reserver?service=s2&semaine=${week}`);

    await userEvent.click(await screen.findByRole('radio', { name: formatTime(MORNING, 'fr') }));
    const summary = screen.getByRole('complementary', { name: /Suivi/ });
    expect(summary).toHaveTextContent(/20\s\$/);
    expect(summary).toHaveTextContent(/55\s\$/);
    expect(summary).toHaveTextContent(formatTime(MORNING, 'fr'));
    expect(button(fr.booking.continue)).toBeEnabled();
  });

  test('filtre par thérapeute et change de semaine', async () => {
    const calls = stubApi(ROUTES);
    renderApp('/reserver?service=s1');

    await userEvent.click(await screen.findByRole('radio', { name: /Lea Fictif/ }));
    expect(availability(calls).at(-1)).toContain('therapist=t2');

    expect(button(fr.booking.previousWeek)).toBeDisabled();
    await userEvent.click(button(fr.booking.nextWeek));
    expect(availability(calls).at(-1)).toContain(`from=${addDays(mondayOf(clinicToday()), 7)}`);
    expect(availability(calls).at(-1)).toContain('therapist=t2');
  });

  test('« le plus tôt possible » prend la première plage en un clic', async () => {
    stubApi(ROUTES);
    renderApp('/reserver?service=s1');

    await userEvent.click(await screen.findByRole('button', { name: /Le plus tôt possible/ }));
    expect(screen.getByRole('radio', { name: formatTime(MORNING, 'fr') })).toBeChecked();
  });

  test.each(['semaine=hier', 'semaine=2027-02-30', 'semaine=2027-13-45', 'semaine=9999-01-01'])(
    'ignore une date impossible dans l’adresse (%s)',
    async (query) => {
      const calls = stubApi(ROUTES);
      renderApp(`/reserver?service=s1&${query}`);
      await screen.findByRole('radio', { name: /Paul Fictif/ });
      expect(availability(calls)[0]).toContain(`from=${clinicToday()}`);
    },
  );

  test('propose de réessayer quand l’API ne répond pas', async () => {
    let answer = [503];
    stubApi({ ...ROUTES, 'GET /availability': () => answer });
    renderApp('/reserver?service=s1');
    expect(await screen.findByText(fr.errors.network)).toBeInTheDocument();

    answer = [200, { slots: [] }];
    await userEvent.click(button(fr.common.retry));
    expect(await screen.findByText(fr.booking.noneThisWeek)).toBeInTheDocument();
  });

  test('les anciens liens de plages mènent à la réservation', async () => {
    stubApi(ROUTES);
    renderApp('/plages/s2');
    expect(await screen.findByRole('radio', { name: /Suivi/ })).toBeChecked();
  });
});

describe('retenir la plage', () => {
  test('demande la connexion, garde les choix, puis retient la plage', async () => {
    const calls = stubApi({
      ...ROUTES,
      'POST /auth/login': [200, { access_token: 'a', expires_in: 600 }],
      'GET /auth/me': [200, PATIENT],
      'POST /appointments/hold': ({ body }) => [
        201,
        {
          id: 'r1',
          start: body.start,
          end: body.start,
          status: 'held',
          hold_expires_at: new Date(Date.now() + 600_000).toISOString(),
          therapist_id: 't1',
          service_id: 's1',
          price_cents: 11000,
          deposit_cents: 3000,
        },
      ],
    });
    renderApp(`/reserver?service=s1&semaine=${week}&plage=${encodeURIComponent(MORNING)}`);

    await userEvent.click(await screen.findByRole('button', { name: fr.booking.continue }));
    await userEvent.type(await screen.findByLabelText(fr.fields.email), 'anne@example.com');
    await userEvent.type(screen.getByLabelText(fr.fields.password), 'canot-violet');
    await userEvent.click(button(fr.login.submit));

    // De retour sur la réservation, avec la même heure choisie.
    const morning = await screen.findByRole('radio', { name: formatTime(MORNING, 'fr') });
    expect(morning).toBeChecked();
    await userEvent.click(button(fr.booking.continue));

    expect(await screen.findByRole('heading', { name: fr.booking.held.title })).toBeInTheDocument();
    expect(screen.getByRole('timer')).toHaveTextContent(/^.*(10:00|9:5\d)$/);
    expect(calls.find(({ route }) => route === 'POST /appointments/hold').body).toEqual({
      service_id: 's1',
      therapist_id: null,
      start: MORNING,
    });
  });

  test.each([
    ['slot_unavailable', fr.booking.errors.slot_unavailable],
    ['initial_evaluation_required', fr.booking.errors.initial_evaluation_required],
    ['too_many_appointments', fr.booking.errors.too_many_appointments],
  ])('explique un refus (%s)', async (code, message) => {
    localStorage.setItem('session', '1');
    stubApi({
      ...ROUTES,
      'POST /auth/refresh': [200, { access_token: 'a', expires_in: 600 }],
      'GET /auth/me': [200, PATIENT],
      'POST /appointments/hold': [409, failure(code)],
    });
    renderApp(`/reserver?service=s1&semaine=${week}&plage=${encodeURIComponent(MORNING)}`);

    await screen.findByRole('radio', { name: formatTime(MORNING, 'fr') });
    await userEvent.click(button(fr.booking.continue));
    expect(await screen.findByRole('alert')).toHaveTextContent(message);
  });

  test('le personnel ne réserve pas en ligne', async () => {
    localStorage.setItem('session', '1');
    const calls = stubApi({
      ...ROUTES,
      'POST /auth/refresh': [200, { access_token: 'a', expires_in: 600 }],
      'GET /auth/me': [200, { ...PATIENT, role: 'receptionist' }],
    });
    renderApp(`/reserver?service=s1&semaine=${week}&plage=${encodeURIComponent(MORNING)}`);

    await screen.findByRole('radio', { name: formatTime(MORNING, 'fr') });
    await userEvent.click(button(fr.booking.continue));
    expect(await screen.findByRole('alert')).toHaveTextContent(fr.booking.errors.staff);
    expect(calls.some(({ route }) => route === 'POST /appointments/hold')).toBe(false);
  });
});

describe('payer le dépôt', () => {
  const HELD = {
    id: 'r1',
    start: MORNING,
    end: MORNING,
    status: 'held',
    hold_expires_at: new Date(Date.now() + 600_000).toISOString(),
    therapist_id: 't1',
    service_id: 's1',
    price_cents: 11000,
    deposit_cents: 3000,
  };
  let assign;

  beforeEach(() => {
    localStorage.setItem('session', '1');
    assign = vi.fn();
    // jsdom ne change pas de page : on note seulement l'adresse demandée.
    vi.stubGlobal('location', { ...window.location, assign });
  });
  afterEach(() => vi.unstubAllGlobals());

  async function holdThenPay(checkout, extra = {}) {
    const calls = stubApi({
      ...ROUTES,
      'POST /auth/refresh': [200, { access_token: 'a', expires_in: 600 }],
      'GET /auth/me': [200, PATIENT],
      'POST /appointments/hold': [
        201,
        { ...HELD, hold_expires_at: new Date(Date.now() + 600_000).toISOString() },
      ],
      'POST /appointments/r1/checkout': checkout,
      ...extra,
    });
    renderApp(`/reserver?service=s1&semaine=${week}&plage=${encodeURIComponent(MORNING)}`);
    await screen.findByRole('radio', { name: formatTime(MORNING, 'fr') });
    await userEvent.click(button(fr.booking.continue));
    await userEvent.click(await screen.findByRole('button', { name: fr.booking.held.pay }));
    return calls;
  }

  test('envoie le patient sur la page de paiement de Stripe', async () => {
    const url = 'https://checkout.stripe.com/c/pay/cs_test_1';
    await holdThenPay([200, { status: 'pending_payment', checkout_url: url }]);

    await vi.waitFor(() => expect(assign).toHaveBeenCalledWith(url));
  });

  test('refuse une adresse de paiement qui ne vient pas de Stripe', async () => {
    await holdThenPay([
      200,
      { status: 'pending_payment', checkout_url: 'https://pirate.example/' },
    ]);

    expect(await screen.findByRole('alert')).toHaveTextContent(
      fr.booking.errors.payment_unavailable,
    );
    expect(assign).not.toHaveBeenCalled();
  });

  test('explique une retenue expirée', async () => {
    await holdThenPay([409, failure('hold_expired')]);

    expect(await screen.findByRole('alert')).toHaveTextContent(fr.booking.errors.hold_expired);
    expect(button(fr.booking.held.pay)).toBeDisabled();
  });

  test('sans dépôt, le rendez-vous est confirmé tout de suite', async () => {
    await holdThenPay([200, { status: 'confirmed', checkout_url: null }], {
      'GET /me/appointments': [200, { items: [] }],
      'GET /me/program': [404, failure('no_program')],
    });

    expect(await screen.findByText(fr.portal.payment.confirme)).toBeInTheDocument();
  });
});
