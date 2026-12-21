import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, expect, test } from 'vitest';

import { addDays, clinicInstant, clinicToday } from '../src/dates.js';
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
const ABSENCE_ID = '5c4b3a29-1817-4615-9413-121110090807';
const PAGE = '/espace-therapeute/disponibilites';
const today = clinicToday();

const PERIODS = [
  { weekday: 1, start_time: '09:00', end_time: '12:00' },
  { weekday: 1, start_time: '13:00', end_time: '17:00' },
  { weekday: 3, start_time: '08:00', end_time: '16:00' },
];
const VACATION = {
  id: ABSENCE_ID,
  start: clinicInstant(addDays(today, 10), '00:00'),
  end: clinicInstant(addDays(today, 13), '00:00'),
  reason: 'Congrès',
};

beforeEach(() => {
  i18n.changeLanguage('fr');
  localStorage.setItem('session', '1');
});

function stubAvailability({ periods = PERIODS, absences = [VACATION], routes = {} } = {}) {
  const state = { periods, absences: [...absences] };
  const calls = stubApi({
    'POST /auth/refresh': [200, TOKENS],
    'GET /auth/me': [200, THERAPIST],
    'GET /therapist/schedule': [200, { date: today, appointments: [] }],
    'GET /therapist/availability': () => [
      200,
      { periods: state.periods, absences: state.absences },
    ],
    'PUT /therapist/availability': ({ body }) => {
      state.periods = body.periods;
      return [204];
    },
    'POST /therapist/availability/absences': ({ body }) => {
      const created = { id: '7d6c5b4a-3928-4716-8514-131211100908', ...body };
      state.absences.push(created);
      return [201, { ...created, appointments_to_move: 2 }];
    },
    [`DELETE /therapist/availability/absences/${ABSENCE_ID}`]: () => {
      state.absences = state.absences.filter((absence) => absence.id !== ABSENCE_ID);
      return [204];
    },
    ...routes,
  });
  return { calls, state };
}

const find = (calls, route) => calls.find((call) => call.route === route);
const dayRow = (name) => screen.getByRole('heading', { level: 3, name }).closest('li');

test('le menu mène aux disponibilités, qui montrent l’horaire et les absences', async () => {
  stubAvailability();
  renderApp('/espace-therapeute');
  const user = userEvent.setup();

  await user.click(await screen.findByRole('link', { name: 'Disponibilités' }));

  expect(
    await screen.findByRole('heading', { level: 1, name: 'Disponibilités' }),
  ).toBeInTheDocument();
  const monday = dayRow('Lundi');
  expect(within(monday).getByRole('combobox', { name: 'Début de la période 1, Lundi' }).value).toBe(
    '09:00',
  );
  expect(within(monday).getAllByRole('combobox')).toHaveLength(4);
  expect(within(dayRow('Mardi')).getByText('Non travaillé')).toBeInTheDocument();
  expect(screen.getByText(/Du .* au .* \(journées entières\)/)).toBeInTheDocument();
  expect(screen.getByText('Congrès')).toBeInTheDocument();
});

test('ajoute une période, modifie l’horaire et l’enregistre en entier', async () => {
  const { calls } = stubAvailability();
  renderApp(PAGE);
  const user = userEvent.setup();

  const save = await screen.findByRole('button', { name: 'Enregistrer l’horaire' });
  expect(save).toBeDisabled();

  await user.click(screen.getByRole('button', { name: 'Ajouter une période le Mardi' }));
  const tuesday = dayRow('Mardi');
  expect(within(tuesday).getByRole('combobox', { name: /Début/ })).toHaveValue('09:00');
  await user.selectOptions(within(tuesday).getByRole('combobox', { name: /Fin/ }), '15:30');
  await user.click(
    screen.getByRole('button', { name: /Retirer la période du Mercredi, de 8 h 00 à 16 h 00/ }),
  );
  expect(screen.getByText('Modifications non enregistrées.')).toBeInTheDocument();
  await user.click(save);

  expect(await screen.findByText('Horaire enregistré.')).toBeInTheDocument();
  expect(find(calls, 'PUT /therapist/availability').body).toEqual({
    periods: [
      { weekday: 1, start_time: '09:00', end_time: '12:00' },
      { weekday: 1, start_time: '13:00', end_time: '17:00' },
      { weekday: 2, start_time: '09:00', end_time: '15:30' },
    ],
  });
});

test('une période qui en chevauche une autre bloque l’enregistrement', async () => {
  const { calls } = stubAvailability();
  renderApp(PAGE);
  const user = userEvent.setup();

  await screen.findByRole('heading', { level: 3, name: 'Lundi' });
  const [, afternoon] = within(dayRow('Lundi')).getAllByRole('combobox', { name: /Début/ });
  await user.selectOptions(afternoon, '11:00');

  expect(screen.getByText('Cette période chevauche la précédente.')).toBeInTheDocument();
  expect(afternoon).toHaveAttribute('aria-invalid', 'true');
  expect(screen.getByRole('button', { name: 'Enregistrer l’horaire' })).toBeDisabled();

  await user.selectOptions(afternoon, '12:00');
  await user.selectOptions(
    within(dayRow('Lundi')).getAllByRole('combobox', { name: /Fin/ })[1],
    '11:45',
  );
  expect(screen.getByText('La fin doit suivre le début.')).toBeInTheDocument();
  expect(find(calls, 'PUT /therapist/availability')).toBeUndefined();
});

test('ajoute une absence de journées entières, en heure de Montréal', async () => {
  const { calls } = stubAvailability({ absences: [] });
  renderApp(PAGE);
  const user = userEvent.setup();

  expect(await screen.findByText('Aucune absence prévue.')).toBeInTheDocument();
  const first = addDays(today, 3);
  const last = addDays(today, 4);
  await user.clear(screen.getByLabelText('Premier jour'));
  await user.type(screen.getByLabelText('Premier jour'), first);
  await user.clear(screen.getByLabelText('Dernier jour'));
  await user.type(screen.getByLabelText('Dernier jour'), last);
  await user.type(screen.getByLabelText('Motif (facultatif)'), '  Formation  ');
  await user.click(screen.getByRole('button', { name: 'Ajouter l’absence' }));

  expect(
    await screen.findByText(/2 rendez-vous déjà pris tombent pendant cette absence/),
  ).toBeInTheDocument();
  const sent = find(calls, 'POST /therapist/availability/absences').body;
  expect(sent).toEqual({
    start: clinicInstant(first, '00:00'),
    end: clinicInstant(addDays(last, 1), '00:00'),
    reason: 'Formation',
  });
  expect(sent.start).toMatch(/T00:00:00-0[45]:00$/);
  expect(await screen.findByText('Formation')).toBeInTheDocument();
});

test('une absence de quelques heures envoie les heures choisies', async () => {
  const { calls } = stubAvailability({ absences: [] });
  renderApp(PAGE);
  const user = userEvent.setup();

  const tomorrow = addDays(today, 1);
  await user.click(await screen.findByLabelText('Journées entières'));
  await user.clear(screen.getByLabelText('Premier jour'));
  await user.type(screen.getByLabelText('Premier jour'), tomorrow);
  await user.selectOptions(screen.getByLabelText('Heure de début'), '13:00');
  await user.selectOptions(screen.getByLabelText('Heure de fin'), '16:30');
  await user.click(screen.getByRole('button', { name: 'Ajouter l’absence' }));

  await screen.findByText(/tombent pendant cette absence/);
  expect(await screen.findByText(/, de 13 h 00 à 16 h 30$/)).toBeInTheDocument();
  expect(find(calls, 'POST /therapist/availability/absences').body).toEqual({
    start: clinicInstant(tomorrow, '13:00'),
    end: clinicInstant(tomorrow, '16:30'),
    reason: null,
  });
});

test('une absence qui finit avant de commencer ne part pas', async () => {
  const { calls } = stubAvailability({ absences: [] });
  renderApp(PAGE);
  const user = userEvent.setup();

  await user.click(await screen.findByLabelText('Journées entières'));
  await user.selectOptions(screen.getByLabelText('Heure de début'), '15:00');
  await user.selectOptions(screen.getByLabelText('Heure de fin'), '10:00');
  await user.click(screen.getByRole('button', { name: 'Ajouter l’absence' }));

  expect(screen.getByRole('alert')).toHaveTextContent('La fin de l’absence doit suivre son début.');
  expect(find(calls, 'POST /therapist/availability/absences')).toBeUndefined();
});

test('supprime une absence après confirmation', async () => {
  const { calls } = stubAvailability();
  renderApp(PAGE);
  const user = userEvent.setup();

  await user.click(await screen.findByRole('button', { name: /Supprimer l’absence/ }));
  expect(screen.getByRole('button', { name: 'Garder' })).toHaveFocus();
  expect(find(calls, `DELETE /therapist/availability/absences/${ABSENCE_ID}`)).toBeUndefined();
  await user.click(
    within(screen.getByRole('group', { name: 'Confirmer la suppression' })).getByRole('button', {
      name: 'Supprimer',
    }),
  );

  expect(await screen.findByText('Aucune absence prévue.')).toBeInTheDocument();
  expect(find(calls, `DELETE /therapist/availability/absences/${ABSENCE_ID}`)).toBeDefined();
});

test('affiche le refus de l’API pour trop d’absences', async () => {
  stubAvailability({
    absences: [],
    routes: { 'POST /therapist/availability/absences': [409, failure('too_many_absences')] },
  });
  renderApp(PAGE);
  const user = userEvent.setup();

  await user.click(await screen.findByRole('button', { name: 'Ajouter l’absence' }));

  expect(await screen.findByRole('alert')).toHaveTextContent('déjà 100 absences à venir');
});

test('le motif d’une absence reste du texte', async () => {
  stubAvailability({ absences: [{ ...VACATION, reason: '<b>gras</b>' }] });
  const { container } = renderApp(PAGE);

  expect(await screen.findByText('<b>gras</b>')).toBeInTheDocument();
  expect(container.querySelector('.absence-list b')).toBeNull();
});
