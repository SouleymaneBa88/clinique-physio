import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, expect, test } from 'vitest';

import { addDays, clinicToday } from '../src/dates.js';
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
const BRIDGE = '11111111-1111-4111-8111-111111111111';
const SQUAT = '22222222-2222-4222-8222-222222222222';
const PLANK = '33333333-3333-4333-8333-333333333333';
const RETIRED = '44444444-4444-4444-8444-444444444444';
const today = clinicToday();
const RECORD_PAGE = `/espace-therapeute/patients/${PATIENT_ID}`;
const FORM_PAGE = `${RECORD_PAGE}/programme`;

const exercise = (id, name_fr, name_en, default_sets, default_reps) => ({
  id,
  name_fr,
  name_en,
  description_fr: '',
  description_en: '',
  instructions_fr: '',
  instructions_en: '',
  image_url: null,
  default_sets,
  default_reps,
});
const LIBRARY = [
  exercise(PLANK, 'Gainage', 'Plank', 3, 1),
  exercise(BRIDGE, 'Pont fessier', 'Glute bridge', 3, 12),
  exercise(SQUAT, 'Squat assisté', 'Assisted squat', 2, 10),
];

const PROGRAM = {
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
      exercise_id: BRIDGE,
      name_fr: 'Pont fessier',
      name_en: 'Glute bridge',
      sets: 3,
      reps: 15,
      frequency: 5,
      position: 1,
    },
    {
      id: 'i2',
      exercise_id: RETIRED,
      name_fr: 'Ancien exercice',
      name_en: 'Old exercise',
      sets: 2,
      reps: 8,
      frequency: 3,
      position: 2,
    },
  ],
};

beforeEach(() => {
  i18n.changeLanguage('fr');
  localStorage.setItem('session', '1');
});

function stubPrograms({ programs = [PROGRAM], routes = {} } = {}) {
  const state = { programs: [...programs] };
  const calls = stubApi({
    'POST /auth/refresh': [200, TOKENS],
    'GET /auth/me': [200, THERAPIST],
    [`GET /therapist/patients/${PATIENT_ID}`]: [
      200,
      {
        id: PATIENT_ID,
        first_name: 'Maude',
        last_name: 'Lavoie',
        date_of_birth: '1991-03-02',
        phone: '514-555-0101',
        emergency_contact: null,
      },
    ],
    [`GET /therapist/patients/${PATIENT_ID}/appointments`]: [
      200,
      { items: [], total: 0, limit: 50, offset: 0 },
    ],
    [`GET /therapist/patients/${PATIENT_ID}/programs`]: () => [200, state.programs],
    'GET /therapist/exercises': [200, { items: LIBRARY, total: 3, limit: 50, offset: 0 }],
    [`POST /therapist/patients/${PATIENT_ID}/programs`]: ({ body }) => {
      const created = {
        ...PROGRAM,
        id: 'p2',
        start_date: body.start_date,
        end_date: addDays(body.start_date, body.weeks * 7 - 1),
        weeks: body.weeks,
        notes: body.notes,
        items: body.items.map((item, index) => {
          const known = LIBRARY.find(({ id }) => id === item.exercise_id);
          return {
            id: `n${index}`,
            exercise_id: item.exercise_id,
            name_fr: known.name_fr,
            name_en: known.name_en,
            sets: item.sets,
            reps: item.reps,
            frequency: item.frequency,
            position: index + 1,
          };
        }),
      };
      state.programs.unshift(created);
      return [201, created];
    },
    ...routes,
  });
  return { calls, state };
}

const posted = (calls) =>
  calls.find((call) => call.route === `POST /therapist/patients/${PATIENT_ID}/programs`);

test('depuis le dossier, modifie le programme : prérempli avec le précédent', async () => {
  stubPrograms();
  renderApp(RECORD_PAGE);
  const user = userEvent.setup();

  await user.click(await screen.findByRole('link', { name: /Modifier le programme/ }));

  expect(
    await screen.findByRole('heading', { level: 1, name: 'Nouveau programme' }),
  ).toBeInTheDocument();
  expect(screen.getByText(/remplacera celui en cours/)).toBeInTheDocument();
  expect(screen.getByText(/1 exercice retiré de la bibliothèque/)).toBeInTheDocument();
  const chosen = screen.getByRole('region', { name: /Exercices \(1 sur 20\)/ });
  expect(within(chosen).getByText('Pont fessier')).toBeInTheDocument();
  expect(within(chosen).getByLabelText('Répétitions')).toHaveValue(15);
  expect(screen.getByLabelText('Début')).toHaveValue(today);
  expect(screen.getByLabelText('Durée en semaines')).toHaveValue(6);
  expect(screen.getByLabelText(/Consignes au patient/)).toHaveValue('Deux fois par jour.');
});

test('compose un programme, l’attribue et revient au dossier', async () => {
  const { calls } = stubPrograms({ programs: [] });
  renderApp(RECORD_PAGE);
  const user = userEvent.setup();

  await user.click(await screen.findByRole('link', { name: 'Nouveau programme' }));
  await screen.findByRole('heading', { level: 1, name: 'Nouveau programme' });
  expect(screen.queryByText(/remplacera/)).not.toBeInTheDocument();

  await user.type(screen.getByRole('searchbox', { name: 'Rechercher un exercice' }), 'squat');
  expect(screen.queryByRole('button', { name: 'Ajouter Gainage' })).not.toBeInTheDocument();
  await user.click(screen.getByRole('button', { name: 'Ajouter Squat assisté' }));
  await user.clear(screen.getByRole('searchbox', { name: 'Rechercher un exercice' }));
  await user.click(screen.getByRole('button', { name: 'Ajouter Pont fessier' }));
  expect(
    screen.getByRole('button', { name: 'Pont fessier est déjà dans le programme' }),
  ).toBeDisabled();

  // Le pont fessier passe en premier ; trois séances par semaine.
  await user.click(screen.getByRole('button', { name: 'Monter Pont fessier' }));
  const frequency = screen.getAllByLabelText('Fois par semaine')[0];
  await user.clear(frequency);
  await user.type(frequency, '3');
  await user.clear(screen.getByLabelText('Durée en semaines'));
  await user.type(screen.getByLabelText('Durée en semaines'), '4');
  expect(screen.getByText(`Jusqu’au`, { exact: false })).toBeInTheDocument();
  await user.type(screen.getByLabelText(/Consignes au patient/), '  Le matin.  ');

  await user.click(screen.getByRole('button', { name: 'Attribuer le programme' }));

  expect(await screen.findByRole('status')).toHaveTextContent('Programme attribué.');
  expect(screen.getByRole('heading', { level: 1, name: 'Maude Lavoie' })).toBeInTheDocument();
  expect(posted(calls).body).toEqual({
    start_date: today,
    weeks: 4,
    notes: 'Le matin.',
    items: [
      { exercise_id: BRIDGE, sets: 3, reps: 12, frequency: 3 },
      { exercise_id: SQUAT, sets: 2, reps: 10, frequency: 7 },
    ],
  });
  expect(await screen.findByText('Squat assisté')).toBeInTheDocument();
});

test('signale les valeurs hors limites sans rien envoyer', async () => {
  const { calls } = stubPrograms();
  renderApp(FORM_PAGE);
  const user = userEvent.setup();

  await screen.findByRole('heading', { level: 1, name: 'Nouveau programme' });
  const sets = screen.getByLabelText('Séries');
  await user.clear(sets);
  await user.type(sets, '25');
  await user.clear(screen.getByLabelText('Durée en semaines'));
  await user.type(screen.getByLabelText('Durée en semaines'), '60');
  await user.click(screen.getByRole('button', { name: 'Attribuer le programme' }));

  expect(screen.getByRole('alert')).toHaveTextContent('Corrigez les champs signalés.');
  expect(screen.getByText(/Séries de 1 à 10/)).toBeInTheDocument();
  expect(screen.getByText('Indiquez une durée de 1 à 52 semaines.')).toBeInTheDocument();
  expect(sets).toHaveAttribute('aria-invalid', 'true');
  expect(posted(calls)).toBeUndefined();
});

test('un programme sans exercice ne part pas', async () => {
  const { calls } = stubPrograms();
  renderApp(FORM_PAGE);
  const user = userEvent.setup();

  await user.click(await screen.findByRole('button', { name: 'Retirer Pont fessier' }));
  expect(screen.getByText(/Aucun exercice\. Ajoutez-en/)).toBeInTheDocument();
  await user.click(screen.getByRole('button', { name: 'Attribuer le programme' }));

  expect(screen.getByText('Ajoutez au moins un exercice.')).toBeInTheDocument();
  expect(posted(calls)).toBeUndefined();
});

test('une date de début trop lointaine est refusée', async () => {
  const { calls } = stubPrograms();
  renderApp(FORM_PAGE);
  const user = userEvent.setup();

  const start = await screen.findByLabelText('Début');
  expect(start).toHaveAttribute('max', addDays(today, 60));
  await user.clear(start);
  await user.type(start, addDays(today, 90));
  await user.click(screen.getByRole('button', { name: 'Attribuer le programme' }));

  expect(screen.getByText(/Choisissez une date entre aujourd’hui et le/)).toBeInTheDocument();
  expect(posted(calls)).toBeUndefined();
});

test('affiche le refus de l’API et garde le formulaire', async () => {
  stubPrograms({
    routes: {
      [`POST /therapist/patients/${PATIENT_ID}/programs`]: [422, failure('unknown_exercise')],
    },
  });
  renderApp(FORM_PAGE);
  const user = userEvent.setup();

  await user.click(await screen.findByRole('button', { name: 'Attribuer le programme' }));

  expect(await screen.findByRole('alert')).toHaveTextContent('vient d’être retiré');
  expect(screen.getByText('Pont fessier', { selector: 'strong' })).toBeInTheDocument();
});

test('le programme d’un patient non suivi n’est pas proposé', async () => {
  const { calls } = stubPrograms({
    routes: { [`GET /therapist/patients/${PATIENT_ID}`]: [404, failure('patient_not_found')] },
  });
  renderApp(FORM_PAGE);

  expect(
    await screen.findByRole('heading', { level: 1, name: 'Dossier introuvable' }),
  ).toBeInTheDocument();
  expect(screen.queryByRole('button', { name: 'Attribuer le programme' })).not.toBeInTheDocument();
  expect(posted(calls)).toBeUndefined();
});

test('charge toute la bibliothèque, page par page', async () => {
  const many = Array.from({ length: 60 }, (_, index) =>
    exercise(
      `00000000-0000-4000-8000-${String(index).padStart(12, '0')}`,
      `Exercice ${String(index).padStart(2, '0')}`,
      `Exercise ${index}`,
      2,
      10,
    ),
  );
  const calls = stubPrograms({
    programs: [],
    routes: {
      'GET /therapist/exercises': ({ route }) => {
        const offset = Number(new URL(route.split(' ')[1], 'http://x').searchParams.get('offset'));
        return [200, { items: many.slice(offset, offset + 50), total: 60, limit: 50, offset }];
      },
    },
  }).calls;
  renderApp(FORM_PAGE);

  expect(await screen.findByRole('button', { name: 'Ajouter Exercice 59' })).toBeInTheDocument();
  expect(calls.filter((call) => call.route.startsWith('GET /therapist/exercises'))).toHaveLength(2);
});
