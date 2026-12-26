import { act, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';

import { STAFF_IDLE_LIMIT } from '../src/auth/AuthProvider.jsx';
import { addDays, clinicToday } from '../src/dates.js';
import fr from '../src/i18n/fr.json';
import i18n from '../src/i18n/index.js';
import { failure, renderApp, stubApi } from './render.jsx';

const TOKENS = { access_token: 'acces-1', expires_in: 600 };
const THERAPIST = {
  email: 'therapeute1@example.com',
  first_name: 'Camille',
  role: 'therapist',
  language: 'fr',
  mfa_required: false,
  mfa_configured: true,
};
const PATIENT_ID = '0b9f1c52-8d4e-4b7a-9c1d-2e3f4a5b6c7d';
const today = clinicToday();

const SCHEDULE = {
  date: today,
  appointments: [
    {
      id: 'a1',
      start: `${today}T10:30:00-05:00`,
      end: `${today}T11:15:00-05:00`,
      status: 'checked_in',
      patient_id: PATIENT_ID,
      patient_name: 'Maude Lavoie',
      service_name_fr: 'Suivi de 45 minutes',
      service_name_en: '45-minute follow-up',
      room: '2',
    },
  ],
};

const RECORD = {
  id: PATIENT_ID,
  first_name: 'Maude',
  last_name: 'Lavoie',
  date_of_birth: '1991-03-02',
  phone: '514-555-0101',
  emergency_contact: { name: 'Luc Lavoie', phone: '514-555-0102' },
};

const HISTORY = {
  items: [
    {
      id: 'a1',
      start: `${today}T10:30:00-05:00`,
      end: `${today}T11:15:00-05:00`,
      status: 'checked_in',
      therapist_id: 't1',
      therapist_name: 'Camille Bérubé',
      service_name_fr: 'Suivi de 45 minutes',
      service_name_en: '45-minute follow-up',
    },
  ],
  total: 1,
  limit: 50,
  offset: 0,
};

const PROGRAMS = [
  {
    id: 'p1',
    patient_id: PATIENT_ID,
    therapist_id: 't1',
    therapist_name: 'Camille Bérubé',
    start_date: '2026-11-20',
    end_date: '2027-01-01',
    weeks: 6,
    notes: 'Deux fois par jour.',
    created_at: '2026-11-20T15:00:00Z',
    adherence: [1, 2, 3, 4, 5, 6].map((week) => ({
      week,
      start: addDays('2026-11-20', (week - 1) * 7),
      planned: 5,
      done: week < 4 ? 4 : 0,
      pain_average: null,
    })),
    items: [
      {
        id: 'i1',
        exercise_id: 'e1',
        name_fr: 'Pont fessier',
        name_en: 'Glute bridge',
        sets: 3,
        reps: 12,
        frequency: 7,
        position: 1,
      },
    ],
  },
];

beforeEach(() => {
  i18n.changeLanguage('fr');
  localStorage.setItem('session', '1');
});
afterEach(() => vi.useRealTimers());

function stubTherapist(routes = {}, account = THERAPIST) {
  return stubApi({
    'POST /auth/refresh': [200, TOKENS],
    'GET /auth/me': [200, account],
    'GET /therapist/schedule': [200, SCHEDULE],
    'GET /therapist/patients': [
      200,
      {
        items: [
          {
            id: PATIENT_ID,
            first_name: 'Maude',
            last_name: 'Lavoie',
            date_of_birth: '1991-03-02',
            last_visit: `${today}T10:30:00-05:00`,
            next_visit: null,
          },
        ],
        total: 1,
        limit: 50,
        offset: 0,
      },
    ],
    [`GET /therapist/patients/${PATIENT_ID}`]: [200, RECORD],
    [`GET /therapist/patients/${PATIENT_ID}/appointments`]: [200, HISTORY],
    [`GET /therapist/patients/${PATIENT_ID}/programs`]: [200, PROGRAMS],
    ...routes,
  });
}

test('le thérapeute connecté arrive sur son horaire du jour', async () => {
  const calls = stubTherapist();
  renderApp('/connexion');

  expect(await screen.findByRole('heading', { level: 1, name: 'Horaire' })).toBeInTheDocument();
  expect(await screen.findByRole('link', { name: 'Maude Lavoie' })).toHaveAttribute(
    'href',
    `/espace-therapeute/patients/${PATIENT_ID}`,
  );
  expect(screen.getByText(/salle 2/)).toBeInTheDocument();
  expect(screen.getByText('Arrivé')).toBeInTheDocument();
  expect(calls.map((call) => call.route)).toContain(`GET /therapist/schedule?date=${today}`);
});

test("passe au lendemain et revient à aujourd'hui", async () => {
  const calls = stubTherapist();
  renderApp('/espace-therapeute');
  const user = userEvent.setup();

  await user.click(await screen.findByRole('link', { name: /Lendemain/ }));
  expect(await screen.findByRole('link', { name: 'Aujourd’hui' })).toBeInTheDocument();
  expect(calls.map((call) => call.route)).toContain(
    `GET /therapist/schedule?date=${addDays(today, 1)}`,
  );
});

test('une date invalide dans l’adresse affiche le jour même', async () => {
  const calls = stubTherapist();
  renderApp('/espace-therapeute?date=demain');

  await screen.findByRole('link', { name: 'Maude Lavoie' });
  expect(calls.map((call) => call.route)).toContain(`GET /therapist/schedule?date=${today}`);
});

test('liste ses patients et ouvre un dossier', async () => {
  stubTherapist();
  renderApp('/espace-therapeute/patients');
  const user = userEvent.setup();

  const table = await screen.findByRole('table', { name: 'Mes patients' });
  await user.click(within(table).getByRole('link', { name: 'Lavoie, Maude' }));

  expect(
    await screen.findByRole('heading', { level: 1, name: 'Maude Lavoie' }),
  ).toBeInTheDocument();
  expect(screen.getByText('Consultation journalisée · contenu chiffré')).toBeInTheDocument();
  expect(screen.getByRole('link', { name: '514-555-0101' })).toHaveAttribute(
    'href',
    'tel:514-555-0101',
  );
  expect(screen.getByText(/Luc Lavoie/)).toBeInTheDocument();
  expect(await screen.findByText(/Suivi de 45 minutes · Camille Bérubé/)).toBeInTheDocument();
  expect(await screen.findByText('Pont fessier')).toBeInTheDocument();
  expect(screen.getByText('3 × 12 · 7 fois par semaine')).toBeInTheDocument();
});

test("le dossier d'un patient non suivi n'est pas affiché", async () => {
  stubTherapist({
    [`GET /therapist/patients/${PATIENT_ID}`]: [404, failure('patient_not_found')],
  });
  renderApp(`/espace-therapeute/patients/${PATIENT_ID}`);

  expect(
    await screen.findByRole('heading', { level: 1, name: 'Dossier introuvable' }),
  ).toBeInTheDocument();
  expect(screen.queryByText('514-555-0101')).not.toBeInTheDocument();
});

test("un identifiant qui n'en est pas un ne part pas vers l'API", async () => {
  const calls = stubTherapist();
  renderApp('/espace-therapeute/patients/..%2F..%2Fadmin');

  await screen.findByRole('heading', { level: 1, name: 'Dossier introuvable' });
  expect(calls.some((call) => call.route.includes('admin'))).toBe(false);
});

test("un patient n'entre pas dans l'espace thérapeute", async () => {
  const calls = stubTherapist({}, { ...THERAPIST, role: 'patient', first_name: 'Anne' });
  renderApp('/espace-therapeute/patients');

  await screen.findByRole('link', { name: /Anne/ });
  expect(screen.queryByRole('heading', { name: 'Mes patients' })).not.toBeInTheDocument();
  expect(calls.some((call) => call.route.startsWith('GET /therapist'))).toBe(false);
});

test('sans session, la page de connexion s’affiche', async () => {
  localStorage.clear();
  stubApi({});
  renderApp('/espace-therapeute');

  expect(
    await screen.findByRole('heading', { level: 1, name: fr.login.title }),
  ).toBeInTheDocument();
});

test('rien du dossier ne reste dans le stockage du navigateur', async () => {
  stubTherapist();
  renderApp(`/espace-therapeute/patients/${PATIENT_ID}`);

  await screen.findByText('Pont fessier');
  const stored = JSON.stringify({ ...localStorage, ...sessionStorage });
  for (const value of ['Lavoie', '514-555', PATIENT_ID, 'Pont fessier']) {
    expect(stored).not.toContain(value);
  }
});

test('la déconnexion efface le dossier de la page', async () => {
  stubTherapist({ 'POST /auth/logout': [204] });
  renderApp(`/espace-therapeute/patients/${PATIENT_ID}`);
  const user = userEvent.setup();

  await screen.findByText('Pont fessier');
  await user.click(screen.getByRole('button', { name: 'Se déconnecter' }));

  expect(
    await screen.findByRole('heading', { level: 1, name: fr.login.title }),
  ).toBeInTheDocument();
  expect(screen.queryByText('Maude Lavoie')).not.toBeInTheDocument();
  expect(localStorage.getItem('session')).toBeNull();
});

test('ferme la session du thérapeute après 15 minutes sans activité, comme l’API', async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  const calls = stubTherapist({ 'POST /auth/logout': [204] });
  renderApp('/espace-therapeute');
  await screen.findByRole('link', { name: 'Maude Lavoie' });

  await act(() => vi.advanceTimersByTimeAsync(STAFF_IDLE_LIMIT + 60_000));
  expect(
    await screen.findByRole('heading', { level: 1, name: fr.login.title }),
  ).toBeInTheDocument();
  expect(calls.some((call) => call.route === 'POST /auth/logout')).toBe(true);
});
