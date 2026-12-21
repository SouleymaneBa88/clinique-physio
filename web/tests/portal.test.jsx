import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, expect, test } from 'vitest';

import { addDays, clinicToday } from '../src/dates.js';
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

const tomorrow = addDays(clinicToday(), 1);
const later = addDays(clinicToday(), 9);

function appointment(id, day, time, status) {
  const start = `${day}T${time}:00-05:00`;
  return {
    id,
    start,
    free_change_until: new Date(new Date(start).getTime() - 24 * 3600 * 1000).toISOString(),
    deposit_paid_cents: status === 'confirmed' ? 2500 : 0,
    can_change: status === 'confirmed',
    therapist_id: 't1',
    service_id: 's1',
    end: `${day}T${time.replace(/^(\d\d)/, (hour) => String(Number(hour) + 1).padStart(2, '0'))}:00-05:00`,
    status,
    therapist_name: 'Paul Fictif',
    service_name_fr: 'Suivi de 45 minutes',
    service_name_en: '45-minute follow-up',
    price_cents: 9500,
    deposit_cents: 2500,
  };
}

const PROGRAM = {
  id: 'p1',
  therapist_name: 'Paul Fictif',
  start_date: clinicToday(),
  end_date: addDays(clinicToday(), 27),
  weeks: 4,
  week: 1,
  notes: null,
  items: [
    item('i1', 'Pont fessier', new Date().toISOString()),
    item('i2', 'Extension du genou', null),
  ],
};

function item(id, name, lastDone) {
  return {
    id,
    exercise_id: `e-${id}`,
    name_fr: name,
    name_en: name,
    description_fr: 'Lentement.',
    description_en: 'Slowly.',
    instructions_fr: '',
    instructions_en: '',
    image_url: null,
    sets: 3,
    reps: 10,
    frequency: 5,
    position: 1,
    done_this_week: lastDone ? 1 : 0,
    last_done_at: lastDone,
  };
}

beforeEach(() => {
  i18n.changeLanguage('fr');
  localStorage.setItem('session', '1');
});

function stubPortal(routes = {}) {
  return stubApi({
    'POST /auth/refresh': [200, TOKENS],
    'GET /auth/me': [200, PATIENT],
    'GET /me/appointments': [
      200,
      {
        items: [
          appointment('a1', tomorrow, '10:30', 'confirmed'),
          appointment('a2', later, '09:15', 'pending_payment'),
        ],
      },
    ],
    'GET /me/program': [200, PROGRAM],
    ...routes,
  });
}

test('accueille le patient avec son prochain rendez-vous et la suite', async () => {
  stubPortal();
  renderApp('/compte');

  expect(
    await screen.findByRole('heading', { level: 1, name: 'Bonjour Anne' }),
  ).toBeInTheDocument();
  const next = await screen.findByRole('region', { name: /Prochain rendez-vous/ });
  expect(within(next).getByText(/^Demain, 10 h 30$/)).toBeInTheDocument();
  expect(
    within(next).getByText('Suivi de 45 minutes · 60 min avec Paul Fictif'),
  ).toBeInTheDocument();
  expect(within(next).getByRole('link', { name: /Itinéraire/ })).toHaveAttribute(
    'target',
    '_blank',
  );

  const coming = screen.getByRole('region', { name: fr.portal.later.title });
  expect(within(coming).getByText(/^Dépôt de 25\s\$ à payer$/)).toBeInTheDocument();
  expect(screen.getByRole('link', { name: /Anne/ })).toHaveAttribute('href', '/compte');
});

test('montre les exercices du jour, puis coche une séance dans le programme', async () => {
  const calls = stubPortal({ 'POST /me/program/logs': [201, {}] });
  renderApp('/compte');

  expect(
    await screen.findByRole('img', { name: '1 exercices sur 2 faits aujourd’hui' }),
  ).toBeInTheDocument();
  await userEvent.click(screen.getByRole('link', { name: /extension du genou/ }));

  await screen.findByRole('heading', { level: 1, name: fr.portal.program.title });
  await userEvent.click(
    await screen.findByRole('button', {
      name: `${fr.portal.program.markDone} : Extension du genou`,
    }),
  );
  const log = calls.find(({ route }) => route === 'POST /me/program/logs');
  expect(log.body.program_item_id).toBe('i2');
  expect(log.body.id).toMatch(/^[0-9a-f-]{36}$/);
});

test('rappelle la règle des 24 h avant de reporter ou d’annuler', async () => {
  stubPortal();
  renderApp('/compte');

  const change = await screen.findByRole('button', { name: fr.portal.next.change });
  await userEvent.click(change);
  expect(change).toHaveAttribute('aria-expanded', 'true');
  // Demain 10 h 30 : la limite des 24 h est peut-être déjà passée selon l'heure du test.
  const panel = screen.getByRole('group', { name: /dépôt de 25\s\$/ });
  expect(within(panel).getByRole('button', { name: fr.portal.change.cancel })).toBeEnabled();
  expect(within(panel).getByRole('button', { name: fr.portal.change.keep })).toHaveFocus();

  await userEvent.click(screen.getByRole('button', { name: fr.portal.change.keep }));
  expect(screen.queryByRole('group', { name: /dépôt/ })).not.toBeInTheDocument();
  expect(change).toHaveFocus();
});

test('sans rendez-vous ni programme, le portail propose de réserver', async () => {
  stubPortal({
    'GET /me/appointments': [200, { items: [] }],
    'GET /me/program': [404, failure('no_program')],
  });
  renderApp('/compte');

  expect(await screen.findByText(fr.portal.next.none)).toBeInTheDocument();
  expect(await screen.findByText(fr.portal.exercises.none)).toBeInTheDocument();
  expect(screen.getByText(fr.portal.later.none)).toBeInTheDocument();
});
