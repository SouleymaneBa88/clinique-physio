import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, expect, test } from 'vitest';

import { addDays, clinicToday, formatTime } from '../src/dates.js';
import fr from '../src/i18n/fr.json';
import i18n from '../src/i18n/index.js';
import { failure, renderApp, stubApi } from './render.jsx';

const TOKENS = { access_token: 'acces-1', expires_in: 600 };
const PATIENT = {
  email: 'anne@example.com',
  first_name: 'Anne',
  role: 'patient',
  language: 'fr',
  mfa_required: false,
  mfa_configured: false,
};
const ID = '3f2e1d0c-9b8a-4776-8554-433221100fed';
const SERVICE = '5a4b3c2d-1e0f-4a9b-8c7d-6e5f4a3b2c1d';
const PAUL = '1b2c3d4e-5f60-4718-9a2b-3c4d5e6f7a8b';
const LEA = '2c3d4e5f-6071-4829-8b3c-4d5e6f7a8b9c';
const HOUR = 3600 * 1000;
const DETAIL = `/compte/rendez-vous/${ID}`;

/** Rendez-vous confirmé qui commence dans `hours` heures. */
function appointment(hours, fields = {}) {
  const start = new Date(Date.now() + hours * HOUR);
  return {
    id: ID,
    start: start.toISOString(),
    end: new Date(start.getTime() + HOUR).toISOString(),
    status: 'confirmed',
    therapist_id: PAUL,
    therapist_name: 'Paul Fictif',
    service_id: SERVICE,
    service_name_fr: 'Suivi de 45 minutes',
    service_name_en: '45-minute follow-up',
    price_cents: 9500,
    deposit_cents: 2500,
    deposit_paid_cents: 2500,
    free_change_until: new Date(start.getTime() - 24 * HOUR).toISOString(),
    can_change: true,
    ...fields,
  };
}

// Une plage libre dans 10 jours, avec Lea.
const NEW_DAY = addDays(clinicToday(), 10);
// 19 h UTC : 14 h ou 15 h à Montréal selon la saison, le même jour.
const NEW_START = `${NEW_DAY}T19:00:00.000Z`;

beforeEach(() => {
  i18n.changeLanguage('fr');
  localStorage.setItem('session', '1');
});

function stub(current, routes = {}) {
  return stubApi({
    'POST /auth/refresh': [200, TOKENS],
    'GET /auth/me': [200, PATIENT],
    [`GET /me/appointments/${ID}`]: [200, current],
    'GET /me/appointments': [200, { items: [], total: 0, limit: 50, offset: 0 }],
    'GET /therapists': [
      200,
      {
        items: [
          { id: PAUL, first_name: 'Paul', last_name: 'Fictif' },
          { id: LEA, first_name: 'Lea', last_name: 'Fictive' },
        ],
      },
    ],
    'GET /availability': [
      200,
      { slots: [{ start: NEW_START, end: NEW_START, therapist_id: LEA }] },
    ],
    ...routes,
  });
}

const sent = (calls, route) => calls.find((call) => call.route === route);

async function openPanel(user) {
  await user.click(await screen.findByRole('button', { name: fr.portal.next.change }));
  return screen.getByRole('group', { name: /dépôt|Sans frais|Moins de 24 h/ });
}

test('plus de 24 h avant : annule et rembourse le dépôt', async () => {
  const calls = stub(appointment(72), {
    [`POST /appointments/${ID}/cancel`]: [
      200,
      { status: 'cancelled_by_patient', deposit: 'refunded', refund_cents: 2500 },
    ],
  });
  renderApp(DETAIL);
  const user = userEvent.setup();

  const panel = await openPanel(user);
  expect(panel).toHaveTextContent(/Sans frais jusqu’au .* dépôt de 25\s\$ vous est remboursé/);
  expect(within(panel).getByRole('button', { name: fr.portal.change.keep })).toHaveFocus();
  expect(within(panel).getByRole('link', { name: fr.portal.change.reschedule })).toHaveAttribute(
    'href',
    `${DETAIL}/reporter`,
  );
  await user.click(within(panel).getByRole('button', { name: fr.portal.change.cancel }));

  expect(await screen.findByRole('status')).toHaveTextContent(
    /Rendez-vous annulé\. Votre dépôt de 25\s\$ vous est remboursé/,
  );
  expect(
    screen.getByRole('heading', { level: 1, name: fr.portal.appointments.title }),
  ).toBeVisible();
  expect(sent(calls, `POST /appointments/${ID}/cancel`)).toBeDefined();
});

test('moins de 24 h avant : pas de report en ligne, le dépôt est gardé', async () => {
  stub(appointment(3), {
    [`POST /appointments/${ID}/cancel`]: [
      200,
      { status: 'cancelled_by_patient', deposit: 'kept', refund_cents: 0 },
    ],
  });
  renderApp(DETAIL);
  const user = userEvent.setup();

  const panel = await openPanel(user);
  expect(panel).toHaveTextContent(/garde votre dépôt de 25\s\$ comme frais/);
  expect(within(panel).queryByRole('link', { name: fr.portal.change.reschedule })).toBeNull();
  expect(within(panel).getByRole('link', { name: /Appeler le/ })).toBeInTheDocument();
  await user.click(within(panel).getByRole('button', { name: fr.portal.change.cancel }));

  expect(await screen.findByRole('status')).toHaveTextContent(
    /Le dépôt de 25\s\$ est conservé comme frais d’annulation/,
  );
});

test('sans dépôt payé en ligne, l’annulation est sans frais', async () => {
  stub(appointment(72, { deposit_paid_cents: 0 }), {
    [`POST /appointments/${ID}/cancel`]: [
      200,
      { status: 'cancelled_by_patient', deposit: 'none', refund_cents: 0 },
    ],
  });
  renderApp(DETAIL);
  const user = userEvent.setup();

  const panel = await openPanel(user);
  expect(panel).toHaveTextContent('aucun dépôt n’a été payé en ligne');
  await user.click(within(panel).getByRole('button', { name: fr.portal.change.cancel }));

  expect(await screen.findByRole('status')).toHaveTextContent('Rendez-vous annulé. Aucuns frais.');
});

test('Stripe indisponible : rien n’est annulé, le patient peut réessayer', async () => {
  stub(appointment(72), {
    [`POST /appointments/${ID}/cancel`]: [503, failure('payment_unavailable')],
  });
  renderApp(DETAIL);
  const user = userEvent.setup();

  const panel = await openPanel(user);
  await user.click(within(panel).getByRole('button', { name: fr.portal.change.cancel }));

  expect(await screen.findByRole('alert')).toHaveTextContent('rien n’a été annulé');
  expect(within(panel).getByRole('button', { name: fr.portal.change.cancel })).toBeEnabled();
});

test('reporte vers une autre plage, avec un autre thérapeute', async () => {
  const calls = stub(appointment(72), {
    [`POST /appointments/${ID}/reschedule`]: [200, appointment(240)],
  });
  renderApp(`${DETAIL}/reporter`);
  const user = userEvent.setup();

  expect(
    await screen.findByRole('heading', { level: 1, name: fr.portal.reschedule.title }),
  ).toBeInTheDocument();
  expect(await screen.findByText(/Actuellement : .* Paul Fictif/)).toBeInTheDocument();
  expect(await screen.findByRole('radio', { name: 'Paul Fictif' })).toBeChecked();
  await user.click(screen.getByRole('radio', { name: 'Lea Fictive' }));
  // Semaine de la nouvelle plage.
  while (!screen.queryByRole('radio', { name: formatTime(NEW_START, 'fr') })) {
    const next = screen.getByRole('button', { name: fr.booking.nextWeek });
    if (next.disabled) break;
    await user.click(next);
  }
  await user.click(await screen.findByRole('radio', { name: formatTime(NEW_START, 'fr') }));
  expect(screen.getByText(/· Lea Fictive$/)).toBeInTheDocument();
  await user.click(screen.getByRole('button', { name: fr.portal.reschedule.confirm }));

  expect(await screen.findByRole('status')).toHaveTextContent(fr.portal.reschedule.done);
  expect(sent(calls, `POST /appointments/${ID}/reschedule`).body).toEqual({
    start: NEW_START,
    therapist_id: LEA,
  });
  const asked = calls.filter((call) => call.route.startsWith('GET /availability'));
  expect(asked.some((call) => call.route.includes(`therapist=${LEA}`))).toBe(true);
  expect(asked.some((call) => call.route.includes(`service=${SERVICE}`))).toBe(true);
});

test('une plage prise entre-temps : message clair, rien ne change', async () => {
  stub(appointment(72), {
    [`POST /appointments/${ID}/reschedule`]: [409, failure('slot_unavailable')],
  });
  renderApp(`${DETAIL}/reporter`);
  const user = userEvent.setup();

  await screen.findByText(/Actuellement/);
  while (!screen.queryByRole('radio', { name: formatTime(NEW_START, 'fr') })) {
    const next = screen.getByRole('button', { name: fr.booking.nextWeek });
    if (next.disabled) break;
    await user.click(next);
  }
  // La plage est avec Lea : la liste des plages filtre sur Paul, mais le stub renvoie tout.
  await user.click(await screen.findByRole('radio', { name: formatTime(NEW_START, 'fr') }));
  await user.click(screen.getByRole('button', { name: fr.portal.reschedule.confirm }));

  expect(await screen.findByRole('alert')).toHaveTextContent('Cette plage vient d’être prise');
  expect(screen.getByRole('button', { name: fr.portal.reschedule.confirm })).toBeDisabled();
});

test('moins de 24 h avant, la page de report renvoie à la clinique', async () => {
  const calls = stub(appointment(5));
  renderApp(`${DETAIL}/reporter`);

  expect(await screen.findByText(/ne peut plus être reporté en ligne/)).toBeInTheDocument();
  expect(calls.some((call) => call.route.startsWith('GET /availability'))).toBe(false);
});
