import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest';

import { addDays, clinicToday, formatTime, mondayOf } from '../src/dates.js';
import fr from '../src/i18n/fr.json';
import i18n from '../src/i18n/index.js';
import { failure, renderApp, stubApi } from './render.jsx';

// Stripe simulé : le vrai champ carte est un cadre servi par Stripe.
const stripe = vi.hoisted(() => ({ confirmPayment: null, loaded: [], options: null }));
vi.mock('@stripe/stripe-js', () => ({
  loadStripe: async (key) => {
    stripe.loaded.push(key);
    return { confirmPayment: (...args) => stripe.confirmPayment(...args) };
  },
}));
vi.mock('@stripe/react-stripe-js', async () => {
  const { createContext, useContext } = await import('react');
  const Context = createContext(null);
  return {
    Elements: ({ stripe: instance, options, children }) => {
      stripe.options = options;
      return <Context.Provider value={instance}>{children}</Context.Provider>;
    },
    PaymentElement: () => <div data-testid="champ-carte" />,
    useStripe: () => useContext(Context),
    useElements: () => ({}),
  };
});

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
// Au moins 48 h d'avance : le surlendemain peut être trop tôt selon l'heure du test.
const day = addDays(clinicToday(), 3);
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
      expect(availability(calls)[0]).toContain(`from=${addDays(clinicToday(), 2)}`);
    },
  );

  test('48 h d’avance : aujourd’hui et demain ne sont pas offerts, une plage trop proche non plus', async () => {
    const soon = new Date(Date.now() + 47 * 3600 * 1000).toISOString();
    const calls = stubApi({
      ...ROUTES,
      'GET /availability': [200, { slots: [{ start: soon, therapist_id: 't1' }] }],
    });
    renderApp('/reserver?service=s1');
    await vi.waitFor(() => expect(availability(calls).length).toBeGreaterThan(0));

    expect(availability(calls)[0]).toContain(`from=${addDays(clinicToday(), 2)}`);
    expect(screen.getByText(/au moins 48 h d’avance/)).toBeInTheDocument();
    expect(screen.queryByRole('radio', { name: formatTime(soon, 'fr') })).not.toBeInTheDocument();
  });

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

describe('payer le dépôt par carte', () => {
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
  const STARTED = {
    status: 'pending_payment',
    client_secret: 'pi_1_secret_x',
    publishable_key: 'pk_test_public',
    pay_until: new Date(Date.now() + 600_000).toISOString(),
  };
  const CONFIRMED = { status: 'confirmed', client_secret: null, publishable_key: null };
  const PORTAL = {
    'GET /me/appointments': [200, { items: [] }],
    'GET /me/program': [404, failure('no_program')],
  };

  beforeEach(() => {
    localStorage.setItem('session', '1');
    stripe.loaded = [];
    stripe.confirmPayment = vi.fn(async () => ({ paymentIntent: { status: 'succeeded' } }));
  });
  afterEach(() => vi.unstubAllGlobals());

  async function hold(pay, extra = {}, held = HELD) {
    const calls = stubApi({
      ...ROUTES,
      ...PORTAL,
      'POST /auth/refresh': [200, { access_token: 'a', expires_in: 600 }],
      'GET /auth/me': [200, PATIENT],
      'POST /appointments/hold': [
        201,
        { ...held, hold_expires_at: new Date(Date.now() + 600_000).toISOString() },
      ],
      'POST /appointments/r1/pay': pay,
      ...extra,
    });
    renderApp(`/reserver?service=s1&semaine=${week}&plage=${encodeURIComponent(MORNING)}`);
    await screen.findByRole('radio', { name: formatTime(MORNING, 'fr') });
    await userEvent.click(button(fr.booking.continue));
    return calls;
  }

  const pays = (calls) => calls.filter(({ route }) => route === 'POST /appointments/r1/pay');

  test('le champ carte s’ouvre dans la page, avec la clé de test', async () => {
    await hold([200, STARTED]);

    expect(await screen.findByTestId('champ-carte')).toBeInTheDocument();
    expect(screen.getByText(fr.booking.held.card)).toBeInTheDocument();
    expect(stripe.loaded).toContain('pk_test_public');
    expect(stripe.options).toMatchObject({ clientSecret: 'pi_1_secret_x', locale: 'fr-CA' });
    expect(screen.getByRole('timer')).toHaveTextContent(/[0-9]:[0-5][0-9]/);
  });

  test('carte acceptée : l’API confirme et le patient arrive dans son espace', async () => {
    let answer = STARTED;
    const calls = await hold(() => [200, answer]);
    const pay = await screen.findByRole('button', { name: fr.booking.held.pay });
    await vi.waitFor(() => expect(pay).toBeEnabled());
    answer = CONFIRMED;

    await userEvent.click(pay);

    expect(await screen.findByText(fr.portal.payment.paye)).toBeInTheDocument();
    expect(stripe.confirmPayment).toHaveBeenCalledWith(
      expect.objectContaining({ redirect: 'if_required' }),
    );
    // Une demande pour ouvrir le champ, une après la carte : c'est l'API qui confirme.
    expect(pays(calls).length).toBeGreaterThanOrEqual(2);
  });

  test('délai écoulé pendant que Stripe vérifie la carte : la page attend sa réponse', async () => {
    let accept;
    stripe.confirmPayment = vi.fn(
      () => new Promise((resolve) => (accept = () => resolve({ paymentIntent: {} }))),
    );
    let answer = [200, { ...STARTED, pay_until: new Date(Date.now() + 3000).toISOString() }];
    await hold(() => answer);
    const pay = await screen.findByRole('button', { name: fr.booking.held.pay });
    await vi.waitFor(() => expect(pay).toBeEnabled());

    await userEvent.click(pay);
    await vi.waitFor(() => expect(screen.getByRole('timer')).toHaveTextContent(/(^|\D)0:00$/), {
      timeout: 5000,
    });

    // Le compte à rebours est fini, mais la carte est en cours : rien n'est retiré.
    expect(screen.queryByText(fr.booking.held.expiredTitle)).not.toBeInTheDocument();
    expect(screen.getByTestId('champ-carte')).toBeInTheDocument();
    expect(button(fr.booking.held.paying)).toBeDisabled();

    answer = [200, CONFIRMED];
    accept();
    expect(await screen.findByText(fr.portal.payment.paye)).toBeInTheDocument();
  }, 10_000);

  test('carte refusée après la fin du délai : la plage est perdue', async () => {
    let refuse;
    stripe.confirmPayment = vi.fn(
      () =>
        new Promise(
          (resolve) =>
            (refuse = () => resolve({ error: { type: 'card_error', message: 'Refusée.' } })),
        ),
    );
    await hold([200, { ...STARTED, pay_until: new Date(Date.now() + 3000).toISOString() }]);
    const pay = await screen.findByRole('button', { name: fr.booking.held.pay });
    await vi.waitFor(() => expect(pay).toBeEnabled());

    await userEvent.click(pay);
    await vi.waitFor(() => expect(screen.getByRole('timer')).toHaveTextContent(/(^|\D)0:00$/), {
      timeout: 5000,
    });
    refuse();

    expect(await screen.findByText(fr.booking.held.expiredTitle)).toBeInTheDocument();
    expect(screen.queryByTestId('champ-carte')).not.toBeInTheDocument();
  }, 10_000);

  test('carte refusée : le message de Stripe, et la plage reste retenue', async () => {
    stripe.confirmPayment = vi.fn(async () => ({
      error: { type: 'card_error', message: 'Votre carte a été refusée.' },
    }));
    await hold([200, STARTED]);
    const pay = await screen.findByRole('button', { name: fr.booking.held.pay });
    await vi.waitFor(() => expect(pay).toBeEnabled());

    await userEvent.click(pay);

    expect(await screen.findByRole('alert')).toHaveTextContent('Votre carte a été refusée.');
    expect(screen.getByTestId('champ-carte')).toBeInTheDocument();
    expect(pay).toBeEnabled();
  });

  test('après les 10 minutes, la carte n’est plus proposée', async () => {
    await hold([409, failure('hold_expired')]);

    expect(await screen.findByRole('alert')).toHaveTextContent(fr.booking.errors.hold_expired);
    expect(screen.getByText(fr.booking.held.expiredTitle)).toBeInTheDocument();
    expect(screen.queryByTestId('champ-carte')).not.toBeInTheDocument();
    expect(button(fr.booking.held.pay)).toBeDisabled();
  });

  test('Stripe injoignable : on peut réessayer, la plage reste retenue', async () => {
    let answer = [503, failure('payment_unavailable')];
    await hold(() => answer);
    expect(await screen.findByRole('alert')).toHaveTextContent(
      fr.booking.errors.payment_unavailable,
    );

    answer = [200, STARTED];
    await userEvent.click(button(fr.booking.held.retry));

    expect(await screen.findByTestId('champ-carte')).toBeInTheDocument();
  });

  test('sans dépôt, le patient confirme sans carte', async () => {
    await hold([200, CONFIRMED], {}, { ...HELD, deposit_cents: 0 });

    await userEvent.click(await screen.findByRole('button', { name: fr.booking.held.confirmFree }));

    expect(await screen.findByText(fr.portal.payment.confirme)).toBeInTheDocument();
    expect(stripe.loaded).toEqual([]);
  });
});
