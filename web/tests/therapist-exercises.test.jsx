import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, expect, test } from 'vitest';

import { clinicToday } from '../src/dates.js';
import i18n from '../src/i18n/index.js';
import { matches, plain } from '../src/search.js';
import { renderApp, stubApi } from './render.jsx';

const THERAPIST = {
  email: 'therapeute1@example.com',
  first_name: 'Camille',
  role: 'therapist',
  language: 'fr',
  mfa_required: false,
  mfa_configured: true,
};
const PAGE = '/espace-therapeute/exercices';

const exercise = (id, fields) => ({
  id: `00000000-0000-4000-8000-00000000000${id}`,
  description_fr: '',
  description_en: '',
  instructions_fr: '',
  instructions_en: '',
  image_url: null,
  default_sets: 3,
  default_reps: 10,
  ...fields,
});
const LIBRARY = [
  exercise(1, {
    name_fr: 'Étirement des ischio-jambiers',
    name_en: 'Hamstring stretch',
    description_fr: 'Assouplit l’arrière de la cuisse.',
    description_en: 'Loosens the back of the thigh.',
    instructions_fr: 'Tenez 30 secondes.\nNe forcez pas.',
    instructions_en: 'Hold for 30 seconds.',
    default_sets: 2,
    default_reps: 3,
  }),
  exercise(2, {
    name_fr: 'Pont fessier',
    name_en: 'Glute bridge',
    description_fr: 'Renforce les fessiers et le tronc.',
    description_en: 'Strengthens glutes and core.',
  }),
  exercise(3, {
    name_fr: 'Squat assisté',
    name_en: 'Assisted squat',
    description_fr: '<script>alert(1)</script>',
  }),
];

beforeEach(() => {
  i18n.changeLanguage('fr');
  localStorage.setItem('session', '1');
});

function stubLibrary(items = LIBRARY) {
  return stubApi({
    'POST /auth/refresh': [200, { access_token: 'acces-1', expires_in: 600 }],
    'GET /auth/me': [200, THERAPIST],
    'GET /therapist/schedule': [200, { date: clinicToday(), appointments: [] }],
    'GET /therapist/exercises': [200, { items, total: items.length, limit: 50, offset: 0 }],
  });
}

test('le menu mène à la bibliothèque, avec dose et consignes', async () => {
  stubLibrary();
  renderApp('/espace-therapeute');
  const user = userEvent.setup();

  await user.click(await screen.findByRole('link', { name: 'Exercices' }));

  const card = (await screen.findByRole('heading', { name: 'Étirement des ischio-jambiers' }))
    .parentElement;
  expect(within(card).getByText('Hamstring stretch')).toHaveAttribute('lang', 'en');
  expect(within(card).getByText('Dose par défaut : 2 × 3')).toBeInTheDocument();
  expect(within(card).getByText('Assouplit l’arrière de la cuisse.')).toBeInTheDocument();
  expect(within(card).getByText(/Tenez 30 secondes/)).not.toBeVisible();

  await user.click(within(card).getByText('Consignes au patient'));
  expect(within(card).getByText(/Tenez 30 secondes/)).toBeVisible();
  expect(screen.getByText('3 exercices sur 3')).toBeInTheDocument();
});

test('la recherche ignore accents et majuscules, et couvre la description', async () => {
  stubLibrary();
  renderApp(PAGE);
  const user = userEvent.setup();

  const search = await screen.findByRole('searchbox', { name: /Rechercher/ });
  await user.type(search, 'ETIREMENT');
  expect(
    screen.getByRole('heading', { name: 'Étirement des ischio-jambiers' }),
  ).toBeInTheDocument();
  expect(screen.queryByRole('heading', { name: 'Pont fessier' })).not.toBeInTheDocument();
  expect(screen.getByText('1 exercice sur 3')).toBeInTheDocument();

  await user.clear(search);
  await user.type(search, 'tronc');
  expect(screen.getByRole('heading', { name: 'Pont fessier' })).toBeInTheDocument();

  await user.clear(search);
  await user.type(search, 'natation');
  expect(screen.getByText('Aucun exercice ne correspond à cette recherche.')).toBeInTheDocument();
});

test('en anglais, les noms anglais passent en premier', async () => {
  i18n.changeLanguage('en');
  stubLibrary();
  renderApp(PAGE);

  expect(await screen.findByRole('heading', { name: 'Glute bridge' })).toBeInTheDocument();
  expect(screen.getByText('Pont fessier')).toHaveAttribute('lang', 'fr');
});

test('une description reste du texte, jamais du HTML', async () => {
  stubLibrary();
  const { container } = renderApp(PAGE);

  expect(await screen.findByText('<script>alert(1)</script>')).toBeInTheDocument();
  expect(container.querySelector('.exercise-grid script')).toBeNull();
});

test('une bibliothèque vide le dit', async () => {
  stubLibrary([]);
  renderApp(PAGE);

  expect(await screen.findByText('La bibliothèque est vide pour l’instant.')).toBeInTheDocument();
});

test('plain et matches comparent sans accents', () => {
  expect(plain('Épaule ÇA')).toBe('epaule ca');
  expect(matches('  ', 'x')).toBe(true);
  expect(matches('epau', 'Rotation de l’épaule')).toBe(true);
  expect(matches('genou', 'Pont', null)).toBe(false);
});
