import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, test } from 'vitest';

import { addDays, clinicDay, clinicToday, formatTime } from '../src/dates.js';
import en from '../src/i18n/en.json';
import fr from '../src/i18n/fr.json';
import i18n from '../src/i18n/index.js';
import { renderApp, stubApi } from './render.jsx';

const SERVICE = {
  id: 's1',
  name_fr: 'Évaluation initiale',
  name_en: 'Initial assessment',
  description_fr: 'Bilan',
  description_en: 'Assessment',
  duration_min: 60,
  price_cents: 11000,
  deposit_cents: 3000,
};
const therapist = (id, first_name) => ({
  id,
  first_name,
  last_name: 'Fictif',
  profession: 'physiotherapist',
  specialties: ['Dos et cou'],
  languages: ['fr', 'en'],
  bio_fr: null,
  bio_en: null,
});
const page = (items) => [200, { items, total: items.length, limit: 50, offset: 0 }];
const day = addDays(clinicToday(), 2);
const slot = (time, therapist_id) => ({ start: `${day}T${time}:00-05:00`, therapist_id });

const ROUTES = {
  'GET /services': page([SERVICE]),
  'GET /therapists': page([therapist('t1', 'Paul'), therapist('t2', 'Lea')]),
  'GET /availability': [
    200,
    { slots: [slot('12:00', 't1'), slot('12:00', 't2'), slot('12:15', 't1')] },
  ],
};

beforeEach(() => i18n.changeLanguage('fr'));

describe('dates', () => {
  test('affiche l’heure de Montréal en hiver et en été', () => {
    expect(formatTime('2027-03-13T14:00:00Z', 'fr')).toMatch(/^9\sh/);
    expect(formatTime('2027-03-15T14:00:00Z', 'fr')).toMatch(/^10\sh/);
  });

  test('change de jour à minuit à Montréal, pas en temps universel', () => {
    expect(clinicDay('2027-03-02T04:30:00Z')).toBe('2027-03-01');
  });

  test('ne saute aucun jour aux changements d’heure', () => {
    expect(addDays('2027-03-13', 2)).toBe('2027-03-15');
    expect(addDays('2027-11-06', 2)).toBe('2027-11-08');
  });
});

test('présente les services dans la langue choisie', async () => {
  stubApi(ROUTES);
  renderApp('/services');
  expect(await screen.findByRole('heading', { name: 'Évaluation initiale' })).toBeInTheDocument();
  expect(screen.getByText('60 min')).toBeInTheDocument();
  expect(screen.getByText(/^110\s\$$/)).toBeInTheDocument();
  expect(screen.getByText(/^dépôt 30\s\$$/)).toBeInTheDocument();

  await userEvent.click(screen.getByRole('button', { name: 'English' }));
  expect(screen.getByRole('heading', { name: 'Initial assessment' })).toBeInTheDocument();
  expect(
    screen.getByRole('link', { name: `${en.services.slots} : Initial assessment` }),
  ).toHaveAttribute('href', '/plages/s1');
});

test('présente les thérapeutes', async () => {
  stubApi(ROUTES);
  renderApp('/therapeutes');
  expect(await screen.findByRole('heading', { name: 'Paul Fictif' })).toBeInTheDocument();
  expect(screen.getAllByText('français, anglais')).toHaveLength(2);
});

describe('plages libres', () => {
  test('regroupe les thérapeutes libres à la même heure', async () => {
    stubApi(ROUTES);
    renderApp('/plages/s1');
    expect(await screen.findByText('Paul Fictif, Lea Fictif')).toBeInTheDocument();
    expect(document.querySelectorAll('.times li')).toHaveLength(2);
  });

  test('filtre et change de semaine au clavier', async () => {
    const calls = stubApi(ROUTES);
    renderApp('/plages/s1');
    const select = await screen.findByLabelText(fr.slots.therapist);
    await screen.findByRole('option', { name: 'Lea Fictif' });
    await userEvent.selectOptions(select, 't2');
    expect(calls.at(-1).route).toContain('therapist=t2');

    expect(screen.getByRole('button', { name: fr.slots.previous })).toBeDisabled();
    screen.getByRole('button', { name: fr.slots.next }).focus();
    await userEvent.keyboard('{Enter}');
    expect(calls.at(-1).route).toContain(`from=${addDays(clinicToday(), 7)}`);
    expect(calls.at(-1).route).toContain('therapist=t2');
  });

  test.each(['du=hier', 'du=2027-02-30', 'du=1999-01-01', 'du=9999-01-01'])(
    'ignore une date impossible dans l’adresse (%s)',
    async (query) => {
      const calls = stubApi(ROUTES);
      renderApp(`/plages/s1?${query}`);
      await screen.findByText('Paul Fictif, Lea Fictif');
      expect(calls.at(-1).route).toContain(`from=${clinicToday()}`);
    },
  );

  test('dit quand il n’y a rien, ou quand l’API ne répond pas', async () => {
    let answer = [503];
    stubApi({ ...ROUTES, 'GET /availability': () => answer });
    renderApp('/plages/s1');
    expect(await screen.findByText(fr.errors.network)).toBeInTheDocument();

    answer = [200, { slots: [] }];
    await userEvent.click(screen.getByRole('button', { name: fr.common.retry }));
    expect(await screen.findByText(fr.slots.none)).toBeInTheDocument();
  });

  test('signale un service inconnu', async () => {
    stubApi(ROUTES);
    renderApp('/plages/inconnu');
    expect(await screen.findByRole('heading', { name: fr.notFound.title })).toBeInTheDocument();
  });
});

test('l’accueil propose les prochaines plages du service choisi', async () => {
  const calls = stubApi({ ...ROUTES, 'GET /health': [200, {}] });
  renderApp('/');

  const links = await screen.findAllByRole('link', { name: /Paul Fictif|Lea Fictif/ });
  // Deux thérapeutes libres à 12 h : une seule carte pour cette heure.
  expect(links).toHaveLength(2);
  expect(links[0]).toHaveAttribute('href', `/plages/s1?du=${day}`);
  expect(screen.getByRole('radio', { name: 'Évaluation initiale' })).toBeChecked();

  const search = calls.find(({ route }) => route.startsWith('GET /availability'));
  const params = new URLSearchParams(search.route.split('?')[1]);
  // L'API refuse plus de 14 jours, aujourd'hui compris.
  expect(params.get('to')).toBe(addDays(params.get('from'), 13));
});
