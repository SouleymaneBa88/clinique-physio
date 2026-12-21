import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, test } from 'vitest';

import { api, setAccessToken } from '../src/api/client.js';
import en from '../src/i18n/en.json';
import fr from '../src/i18n/fr.json';
import i18n from '../src/i18n/index.js';
import { failure, renderApp, stubApi } from './render.jsx';

const TOKENS = { access_token: 'acces-1', expires_in: 600 };
const PATIENT = {
  email: 'anne@example.com',
  role: 'patient',
  language: 'fr',
  mfa_required: false,
  mfa_configured: false,
};
const THERAPIST = { ...PATIENT, role: 'therapist', mfa_required: true };
const SETUP = { secret: 'ABCDEFGH', otpauth_uri: 'otpauth://totp/Clinique:anne?secret=ABCDEFGH' };
const ok = [204];

beforeEach(() => i18n.changeLanguage('fr'));

const button = (name) => screen.getByRole('button', { name });
const title = (name) => screen.findByRole('heading', { level: 1, name });

async function logIn() {
  await userEvent.type(screen.getByLabelText(fr.fields.email), 'anne@example.com');
  await userEvent.type(screen.getByLabelText(fr.fields.password), 'canot-violet');
  await userEvent.click(button(fr.login.submit));
}

async function enterCode(code) {
  await userEvent.type(screen.getByLabelText(fr.mfa.code), code);
  await userEvent.click(button(fr.mfa.submit));
}

describe('connexion', () => {
  test('ouvre le compte, sans ranger de jeton dans le navigateur', async () => {
    const calls = stubApi({
      'POST /auth/login': [200, TOKENS],
      'GET /auth/me': [200, { ...PATIENT, first_name: 'Anne' }],
      'GET /me/appointments': [200, { items: [] }],
      'GET /me/program': [404, failure('no_program')],
    });
    renderApp('/connexion');
    await logIn();

    expect(await title('Bonjour Anne')).toHaveFocus();
    expect(calls[0].body.client_app).toBe('web');
    expect(calls[1].headers.Authorization).toBe('Bearer acces-1');
    expect(JSON.stringify({ ...localStorage, ...sessionStorage })).not.toContain('acces-1');
  });

  test('explique un refus dans la langue choisie', async () => {
    stubApi({ 'POST /auth/login': [401, failure('invalid_credentials')] });
    renderApp('/connexion');
    await logIn();
    expect(await screen.findByRole('alert')).toHaveTextContent(fr.errors.invalid_credentials);

    await userEvent.click(button('English'));
    expect(screen.getByRole('alert')).toHaveTextContent(en.errors.invalid_credentials);
  });

  test('le personnel voit le code QR dès la connexion, avant tout accès', async () => {
    let account = THERAPIST;
    const calls = stubApi({
      'POST /auth/login': [200, TOKENS],
      'GET /auth/me': () => [200, account],
      'POST /auth/mfa/setup': [200, SETUP],
      'POST /auth/mfa/verify': ({ body }) => {
        if (body.code !== '123456') return [400, failure('invalid_code')];
        account = { ...THERAPIST, mfa_required: false, mfa_configured: true };
        return ok;
      },
      'GET /therapist/schedule': [200, { date: '2026-12-21', appointments: [] }],
    });
    renderApp('/connexion');
    await logIn();

    await title(fr.mfa.title);
    expect(screen.queryByRole('link', { name: fr.nav.account })).not.toBeInTheDocument();
    expect(await screen.findByText('ABCD EFGH')).toBeInTheDocument();
    expect(screen.getByTitle(fr.mfa.qrTitle)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Configurer' })).not.toBeInTheDocument();
    // Une seule clé : le code QR affiché est celui que l'API attend.
    expect(calls.filter((call) => call.route === 'POST /auth/mfa/setup')).toHaveLength(1);
    await enterCode('000000');
    expect(await screen.findByRole('alert')).toHaveTextContent(fr.errors.invalid_code);
    await userEvent.clear(screen.getByLabelText(fr.mfa.code));
    await enterCode('123 456');

    // Une fois vérifié, le thérapeute arrive sur son horaire.
    await title(fr.staff.schedule.title);
    expect(calls.some((call) => call.route.startsWith('GET /therapist/schedule'))).toBe(true);
  });
});

test('une clé de chiffrement absente est expliquée', async () => {
  localStorage.setItem('session', '1');
  stubApi({
    'POST /auth/refresh': [200, { ...TOKENS, mfa_required: true }],
    'GET /auth/me': [200, THERAPIST],
    'POST /auth/mfa/setup': [503, failure('encryption_unavailable')],
  });
  renderApp('/connexion');
  expect(await screen.findByRole('alert')).toHaveTextContent(fr.errors.encryption_unavailable);
});

test('la configuration se relance après une panne', async () => {
  let fail = true;
  localStorage.setItem('session', '1');
  stubApi({
    'POST /auth/refresh': [200, { ...TOKENS, mfa_required: true }],
    'GET /auth/me': [200, THERAPIST],
    'POST /auth/mfa/setup': () => (fail ? [503, failure('unavailable')] : [200, SETUP]),
  });
  renderApp('/connexion');
  expect(await screen.findByRole('alert')).toHaveTextContent(fr.errors.unknown);

  fail = false;
  await userEvent.click(button(fr.common.retry));
  expect(await screen.findByText('ABCD EFGH')).toBeInTheDocument();
});

describe('session', () => {
  test('revient après un rechargement grâce au témoin', async () => {
    localStorage.setItem('session', '1');
    stubApi({ 'POST /auth/refresh': [200, TOKENS], 'GET /auth/me': [200, PATIENT] });
    renderApp('/compte/parametres');
    expect(await screen.findByText('anne@example.com')).toBeInTheDocument();
  });

  test('terminée, elle ramène à la connexion', async () => {
    localStorage.setItem('session', '1');
    stubApi({ 'POST /auth/refresh': [401, failure('not_authenticated')] });
    renderApp('/compte');
    await title(fr.login.title);
    expect(localStorage.getItem('session')).toBeNull();
  });

  test('plusieurs demandes expirées ne renouvellent le jeton qu’une fois', async () => {
    setAccessToken('ancien');
    const calls = stubApi({
      'POST /auth/refresh': [200, TOKENS],
      'GET /auth/me': ({ headers }) =>
        headers.Authorization === 'Bearer acces-1'
          ? [200, PATIENT]
          : [401, failure('not_authenticated')],
    });
    const answers = await Promise.all([api('/auth/me'), api('/auth/me'), api('/auth/me')]);

    expect(answers).toEqual([PATIENT, PATIENT, PATIENT]);
    expect(calls.filter((call) => call.route === 'POST /auth/refresh')).toHaveLength(1);
  });

  test('la déconnexion oublie tout, même si l’API ne répond pas', async () => {
    localStorage.setItem('session', '1');
    stubApi({
      'POST /auth/refresh': [200, TOKENS],
      'GET /auth/me': [200, PATIENT],
      'POST /auth/logout': [503],
    });
    renderApp('/compte/parametres');
    await screen.findByText('anne@example.com');
    await userEvent.click(button(fr.nav.logout));
    await title(fr.login.title);
    expect(localStorage.getItem('session')).toBeNull();
  });
});

describe('inscription', () => {
  async function fill() {
    const type = (name, value) => userEvent.type(screen.getByLabelText(fr.fields[name]), value);
    await type('first_name', 'Nadia');
    await type('last_name', 'Fictive');
    await type('date_of_birth', '1988-04-12');
    await type('phone', '514 555-0142');
    await type('email', 'nadia@example.com');
    await type('password', 'canot-violet-sur-la-riviere');
    await userEvent.click(screen.getByRole('checkbox', { name: new RegExp(fr.register.privacy) }));
  }

  test('envoie le formulaire et invite à lire ses courriels', async () => {
    const calls = stubApi({ 'POST /auth/register': [202, { message: '' }] });
    renderApp('/inscription');
    await fill();
    await userEvent.click(button(fr.register.submit));

    await title(fr.inbox.title);
    expect(calls[0].body).toEqual({
      first_name: 'Nadia',
      last_name: 'Fictive',
      date_of_birth: '1988-04-12',
      phone: '514 555-0142',
      email: 'nadia@example.com',
      password: 'canot-violet-sur-la-riviere',
      language: 'fr',
      accept_privacy_policy: true,
      accept_electronic_communications: false,
    });
  });

  test('relie chaque erreur à son champ', async () => {
    const detail = [{ loc: ['body', 'phone'] }, { loc: ['body'] }];
    stubApi({ 'POST /auth/register': [422, { detail }] });
    renderApp('/inscription');
    await fill();
    await userEvent.click(button(fr.register.submit));

    expect(await screen.findByRole('alert')).toHaveTextContent(fr.errors.invalid_input);
    const phone = screen.getByLabelText(fr.fields.phone);
    expect(phone).toBeInvalid();
    expect(phone).toHaveAccessibleDescription(expect.stringContaining(fr.errors.fields.phone));
    expect(screen.getByLabelText(fr.fields.password)).toBeInvalid();
    expect(screen.getByLabelText(fr.fields.email)).not.toHaveAttribute('aria-invalid');
  });
});

// Les jetons de l'API ont toujours 43 caractères.
const TOKEN = 'abc_-123'.padEnd(43, 'x');

describe('liens reçus par courriel', () => {
  test('confirme l’adresse après un clic, pas à l’ouverture', async () => {
    const calls = stubApi({ 'POST /auth/verify-email': ok });
    renderApp(`/verifier-courriel#jeton=${TOKEN}`);
    expect(calls).toHaveLength(0);

    await userEvent.click(button(fr.verify.submit));
    await title(fr.verify.doneTitle);
    expect(calls[0].body).toEqual({ token: TOKEN });
  });

  test('remplace un mot de passe oublié', async () => {
    const calls = stubApi({
      'POST /auth/forgot-password': [202, {}],
      'POST /auth/reset-password': ({ body }) =>
        body.password.includes('facile') ? [422, failure('weak_password')] : ok,
    });
    const { unmount } = renderApp('/mot-de-passe-oublie');
    await userEvent.type(screen.getByLabelText(fr.fields.email), 'anne@example.com');
    await userEvent.click(button(fr.common.sendLink));
    await title(fr.inbox.title);
    unmount();

    renderApp(`/nouveau-mot-de-passe#jeton=${TOKEN}`);
    const input = screen.getByLabelText(fr.newPassword.title);
    await userEvent.type(input, 'trop-facile-a-deviner');
    await userEvent.click(button(fr.newPassword.submit));
    expect(await screen.findByRole('alert')).toHaveTextContent(fr.errors.weak_password);

    await userEvent.clear(input);
    await userEvent.type(input, 'montagne-orange-en-hiver');
    await userEvent.click(button(fr.newPassword.submit));
    await title(fr.newPassword.doneTitle);
    expect(calls.at(-1).body.token).toBe(TOKEN);
  });

  test('refuse un lien abîmé sans appeler l’API', () => {
    const calls = stubApi({});
    renderApp('/verifier-courriel#jeton=abc<script>');
    expect(screen.getByText(fr.errors.invalid_link)).toBeInTheDocument();
    expect(calls).toHaveLength(0);
  });

  test('signale un lien incomplet', () => {
    stubApi({});
    renderApp('/nouveau-mot-de-passe');
    expect(screen.getByText(fr.errors.invalid_link)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: fr.newPassword.submit })).not.toBeInTheDocument();
  });
});

test('un patient active puis désactive la vérification en deux étapes', async () => {
  let account = PATIENT;
  localStorage.setItem('session', '1');
  stubApi({
    'POST /auth/refresh': [200, TOKENS],
    'GET /auth/me': () => [200, account],
    'POST /auth/mfa/setup': [200, SETUP],
    'POST /auth/mfa/verify': () => {
      account = { ...PATIENT, mfa_configured: true };
      return ok;
    },
    'POST /auth/mfa/disable': () => {
      account = PATIENT;
      return ok;
    },
  });
  renderApp('/compte/parametres');
  await userEvent.click(await screen.findByRole('button', { name: fr.account.mfaEnable }));
  await screen.findByText('ABCD EFGH');
  await enterCode('123456');

  await userEvent.click(await screen.findByRole('button', { name: fr.account.mfaDisable }));
  await userEvent.type(screen.getByLabelText(fr.mfa.code), '654321');
  await userEvent.click(button(fr.account.mfaDisable));
  await waitFor(() => expect(screen.getByText(fr.account.mfaOff)).toBeInTheDocument());
});

describe('confort de saisie', () => {
  test('affiche le mot de passe en clair sur demande', async () => {
    renderApp('/connexion');
    const password = screen.getByLabelText(fr.fields.password);
    expect(password).toHaveAttribute('type', 'password');

    await userEvent.click(button(fr.common.showPassword));
    expect(password).toHaveAttribute('type', 'text');
    expect(button(fr.common.showPassword)).toHaveAttribute('aria-pressed', 'true');
  });

  test('juge la force du mot de passe pendant la saisie', async () => {
    renderApp('/inscription');
    await userEvent.type(screen.getByLabelText(fr.fields.email), 'anne.fictive@example.com');
    const password = screen.getByLabelText(fr.fields.password);
    const meter = () => screen.getByText(new RegExp(fr.register.meter.minimum)).closest('.meter');

    await userEvent.type(password, 'court');
    expect(meter()).toHaveAttribute('data-score', '1');

    await userEvent.clear(password);
    await userEvent.type(password, 'anne.fictive-velo');
    expect(screen.getByText(new RegExp(fr.register.meter.email))).toBeInTheDocument();
    expect(meter()).toHaveAttribute('data-score', '1');

    await userEvent.clear(password);
    await userEvent.type(password, 'canot violet du lac');
    expect(screen.getByText(new RegExp(fr.register.meter.strong))).toBeInTheDocument();
    expect(meter()).toHaveAttribute('data-score', '3');
  });
});
