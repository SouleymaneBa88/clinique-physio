import { readFileSync } from 'node:fs';
import { cwd } from 'node:process';
import { resolve } from 'node:path';

import { act, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';

import { IDLE_LIMIT } from '../src/auth/AuthProvider.jsx';
import { checkBirthDate, checkName, checkNewPassword, checkPhone } from '../src/forms/rules.js';
import fr from '../src/i18n/fr.json';
import i18n from '../src/i18n/index.js';
import { failure, renderApp, stubApi } from './render.jsx';

const read = (name) => JSON.parse(readFileSync(resolve(cwd(), name), 'utf8'));

beforeEach(() => i18n.changeLanguage('fr'));
afterEach(() => vi.useRealTimers());

test('Vercel envoie les mêmes en-têtes de sécurité que l’aperçu local', () => {
  const headers = read('security-headers.json');
  const all = read('vercel.json').headers.find((rule) => rule.source === '/(.*)').headers;
  expect(Object.fromEntries(all.map(({ key, value }) => [key, value]))).toMatchObject(headers);
  expect(headers['Content-Security-Policy']).toContain("script-src 'self'");
  expect(headers['Content-Security-Policy']).toContain("frame-ancestors 'none'");
});

test('la CSP n’ouvre la page qu’à Stripe, pour le champ carte', () => {
  const policy = read('security-headers.json')['Content-Security-Policy'];
  const outside = policy.match(/https:\/\/[^\s;]+/g);
  expect(outside.every((origin) => /^https:\/\/([a-z*]+\.)*stripe\.com$/.test(origin))).toBe(true);
  expect(policy).not.toContain('unsafe-inline');
  expect(policy).not.toContain('unsafe-eval');
  expect(policy).toContain("frame-ancestors 'none'");
});

test.each([
  ['Anne-Marie O’Neil', null],
  ['<script>', 'name'],
  ['1234', 'name'],
])('nom %s', (value, error) => expect(checkName(value)).toBe(error));

test.each([
  ['514 555-0123', null],
  ['+1 (514) 555-0123', null],
  ['555-0123', 'phone'],
  ['514-555-0123 poste 2', 'phone'],
])('téléphone %s', (value, error) => expect(checkPhone(value)).toBe(error));

test('date de naissance : 14 à 120 ans', () => {
  expect(checkBirthDate('2000-01-01', '2026-12-18')).toBeNull();
  expect(checkBirthDate('2015-01-01', '2026-12-18')).toBe('date_of_birth');
  expect(checkBirthDate('2000-02-31', '2026-12-18')).not.toBeNull();
});

test('mot de passe : mêmes règles que l’API', () => {
  expect(checkNewPassword('court')).toBe('password');
  expect(checkNewPassword('aaaaaaaaaaaaaaaa')).toBe('password');
  expect(checkNewPassword('nadia-canot-violet', 'nadia@example.com')).toBe('password_email');
  expect(checkNewPassword('canot-violet-sur-la-riviere', 'nadia@example.com')).toBeNull();
});

test('l’inscription refuse les champs invalides sans appeler l’API', async () => {
  const calls = stubApi({});
  renderApp('/inscription');
  const type = (name, value) => userEvent.type(screen.getByLabelText(fr.fields[name]), value);
  await type('first_name', 'Nadia');
  await type('last_name', '<b>');
  await type('date_of_birth', '1988-04-12');
  await type('phone', '12');
  await type('email', 'nadia@');
  await type('password', 'court');
  await userEvent.click(screen.getByRole('button', { name: fr.register.submit }));

  const lastName = screen.getByLabelText(fr.fields.last_name);
  expect(lastName).toBeInvalid();
  expect(lastName).toHaveFocus();
  expect(lastName).toHaveAccessibleDescription(expect.stringContaining(fr.errors.rules.name));
  expect(screen.getByLabelText(fr.fields.phone)).toBeInvalid();
  expect(screen.getByLabelText(fr.fields.email)).toBeInvalid();
  expect(calls.filter((call) => call.route === 'POST /auth/register')).toEqual([]);
});

test('ferme la session après 30 minutes sans activité', async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  const calls = stubApi({
    'POST /auth/login': [200, { access_token: 'acces-1', expires_in: 600 }],
    'GET /auth/me': [
      200,
      { email: 'anne@example.com', first_name: 'Anne', role: 'patient', language: 'fr' },
    ],
    'GET /me/appointments': [200, { items: [] }],
    'GET /me/program': [404, failure('no_program')],
    'POST /auth/logout': [204],
  });
  renderApp('/connexion');
  await userEvent.type(screen.getByLabelText(fr.fields.email), 'anne@example.com');
  await userEvent.type(screen.getByLabelText(fr.fields.password), 'canot-violet');
  await userEvent.click(screen.getByRole('button', { name: fr.login.submit }));
  await screen.findByRole('heading', { level: 1, name: 'Bonjour Anne' });

  await act(() => vi.advanceTimersByTimeAsync(IDLE_LIMIT + 60_000));
  expect(
    await screen.findByRole('heading', { level: 1, name: fr.login.title }),
  ).toBeInTheDocument();
  expect(calls.some((call) => call.route === 'POST /auth/logout')).toBe(true);
});
