import { act, fireEvent, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';

import { IDLE_WARNING, STAFF_IDLE_LIMIT } from '../src/auth/AuthProvider.jsx';
import { clinicToday } from '../src/dates.js';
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
const VISIT_ID = '6f1e2d3c-4b5a-4968-8776-5a4b3c2d1e0f';
const NOTE_ID = '1a2b3c4d-5e6f-4a7b-8c9d-0e1f2a3b4c5d';
const ADDENDUM_ID = '9e8d7c6b-5a4f-4e3d-9c2b-1a0f9e8d7c6b';
const today = clinicToday();
const PAGE = `/espace-therapeute/patients/${PATIENT_ID}/rendez-vous/${VISIT_ID}`;

const RECORD = {
  id: PATIENT_ID,
  first_name: 'Maude',
  last_name: 'Lavoie',
  date_of_birth: '1991-03-02',
  phone: '514-555-0101',
  emergency_contact: null,
};

const visit = (fields) => ({
  id: VISIT_ID,
  start: `${today}T10:30:00-05:00`,
  end: `${today}T11:15:00-05:00`,
  status: 'completed',
  mine: true,
  therapist_id: 't1',
  therapist_name: 'Camille Bérubé',
  service_name_fr: 'Suivi de 45 minutes',
  service_name_en: '45-minute follow-up',
  ...fields,
});

const CONTENT = {
  subjective: 'Douleur au genou droit, 4 sur 10.',
  objective: 'Flexion 110°.',
  assessment: 'Progrès constants.',
  plan: 'Renforcement, revoir dans 2 semaines.',
};

const note = (fields) => ({
  id: NOTE_ID,
  appointment_id: VISIT_ID,
  version: 1,
  amends_note_id: null,
  therapist_id: 't1',
  therapist_name: 'Camille Bérubé',
  signed_at: null,
  created_at: `${today}T16:20:00Z`,
  content: CONTENT,
  ...fields,
});
// La liste ne donne que le résumé : jamais le contenu.
const summary = (full) => {
  const { content, ...fields } = full;
  void content;
  return fields;
};

beforeEach(() => {
  i18n.changeLanguage('fr');
  localStorage.setItem('session', '1');
});
afterEach(() => vi.useRealTimers());

/** L'API du thérapeute, avec des notes gardées en mémoire comme le ferait le serveur. */
function stubSession({ status = 'completed', mine = true, notes = [], routes = {} } = {}) {
  const state = { visit: visit({ status, mine }), notes: [...notes] };
  const calls = stubApi({
    'POST /auth/refresh': [200, TOKENS],
    'GET /auth/me': [200, THERAPIST],
    'POST /auth/logout': [204],
    [`GET /therapist/patients/${PATIENT_ID}`]: [200, RECORD],
    [`GET /therapist/patients/${PATIENT_ID}/appointments`]: () => [
      200,
      { items: [state.visit], total: 1, limit: 50, offset: 0 },
    ],
    'GET /therapist/schedule': [200, { date: today, appointments: [] }],
    [`POST /therapist/appointments/${VISIT_ID}/complete`]: () => {
      state.visit = { ...state.visit, status: 'completed' };
      return [200, state.visit];
    },
    [`GET /therapist/appointments/${VISIT_ID}/notes`]: () => [200, state.notes.map(summary)],
    [`POST /therapist/appointments/${VISIT_ID}/notes`]: ({ body }) => {
      const last = state.notes.at(-1);
      const created = note({
        id: last ? ADDENDUM_ID : NOTE_ID,
        version: state.notes.length + 1,
        amends_note_id: last?.id ?? null,
        content: body.content,
        signed_at: body.sign ? `${today}T16:30:00Z` : null,
      });
      state.notes.push(created);
      return [201, created];
    },
    [`GET /therapist/notes/${NOTE_ID}`]: () => [200, state.notes.find((n) => n.id === NOTE_ID)],
    [`GET /therapist/notes/${ADDENDUM_ID}`]: () => [
      200,
      state.notes.find((n) => n.id === ADDENDUM_ID),
    ],
    [`PUT /therapist/notes/${NOTE_ID}`]: ({ body }) => {
      state.notes[0] = { ...state.notes[0], content: body.content };
      return [200, state.notes[0]];
    },
    [`POST /therapist/notes/${NOTE_ID}/sign`]: () => {
      state.notes[0] = { ...state.notes[0], signed_at: `${today}T16:30:00Z` };
      return [200, state.notes[0]];
    },
    ...routes,
  });
  return { calls, state };
}

const routesOf = (calls) => calls.map((call) => call.route);

test('le thérapeute termine le rendez-vous, puis la note s’écrit', async () => {
  const { calls } = stubSession({ status: 'checked_in' });
  renderApp(PAGE);
  const user = userEvent.setup();

  await user.click(await screen.findByRole('button', { name: 'Terminer le rendez-vous' }));

  expect(await screen.findByRole('heading', { name: 'Rédiger la note' })).toBeInTheDocument();
  expect(routesOf(calls)).toContain(`POST /therapist/appointments/${VISIT_ID}/complete`);
});

test('enregistre un brouillon, puis le met à jour', async () => {
  const { calls, state } = stubSession();
  renderApp(PAGE);
  const user = userEvent.setup();

  const subjective = await screen.findByRole('textbox', { name: /Subjectif/ });
  const save = screen.getByRole('button', { name: 'Enregistrer le brouillon' });
  expect(save).toBeDisabled();

  await user.type(subjective, 'Douleur');
  await user.click(save);
  await screen.findByText(/Brouillon enregistré à/);
  const created = calls.find((call) => call.route.startsWith('POST /therapist/appointments'));
  expect(created.body).toEqual({
    content: { subjective: 'Douleur', objective: '', assessment: '', plan: '' },
    sign: false,
  });

  await user.type(subjective, ' au genou');
  await user.click(screen.getByRole('button', { name: 'Enregistrer le brouillon' }));
  await waitFor(() => expect(state.notes[0].content.subjective).toBe('Douleur au genou'));
  expect(routesOf(calls)).toContain(`PUT /therapist/notes/${NOTE_ID}`);
  expect(routesOf(calls).filter((r) => r.startsWith('POST /therapist/appointments'))).toHaveLength(
    1,
  );
});

test('reprend le brouillon enregistré et le signe après confirmation', async () => {
  const { calls } = stubSession({ notes: [note()] });
  renderApp(PAGE);
  const user = userEvent.setup();

  expect(await screen.findByRole('textbox', { name: /Subjectif/ })).toHaveValue(CONTENT.subjective);
  await user.click(screen.getByRole('button', { name: 'Signer la note' }));

  const confirm = screen.getByRole('button', { name: 'Signer' });
  expect(confirm).toHaveFocus();
  expect(routesOf(calls)).not.toContain(`POST /therapist/notes/${NOTE_ID}/sign`);
  await user.click(confirm);

  expect(await screen.findByRole('heading', { name: 'Note signée' })).toBeInTheDocument();
  expect(screen.getByText(/Signée le .* par Camille Bérubé/)).toBeInTheDocument();
  expect(screen.queryByRole('textbox')).not.toBeInTheDocument();
  // Le brouillon n'a pas changé : signé tel quel, sans réécriture.
  expect(routesOf(calls)).not.toContain(`PUT /therapist/notes/${NOTE_ID}`);
  expect(screen.getByRole('button', { name: 'Ajouter un addenda' })).toBeInTheDocument();
});

test('revenir à la note annule la signature', async () => {
  const { calls } = stubSession({ notes: [note()] });
  renderApp(PAGE);
  const user = userEvent.setup();

  await user.click(await screen.findByRole('button', { name: 'Signer la note' }));
  await user.click(screen.getByRole('button', { name: 'Revenir à la note' }));

  expect(screen.getByRole('textbox', { name: /Subjectif/ })).toBeInTheDocument();
  expect(routesOf(calls)).not.toContain(`POST /therapist/notes/${NOTE_ID}/sign`);
});

test('une note signée se lit, et un addenda s’y ajoute', async () => {
  const { calls } = stubSession({ notes: [note({ signed_at: `${today}T16:30:00Z` })] });
  renderApp(PAGE);
  const user = userEvent.setup();

  expect(await screen.findByText(CONTENT.objective)).toBeInTheDocument();
  expect(screen.queryByRole('textbox')).not.toBeInTheDocument();

  await user.click(screen.getByRole('button', { name: 'Ajouter un addenda' }));
  expect(screen.getByRole('heading', { name: 'Rédiger un addenda' })).toBeInTheDocument();
  await user.type(screen.getByRole('textbox', { name: /Plan/ }), 'Ajout : glace le soir.');
  await user.click(screen.getByRole('button', { name: 'Signer la note' }));
  await user.click(screen.getByRole('button', { name: 'Signer' }));

  expect(await screen.findByRole('heading', { name: 'Addenda 1' })).toBeInTheDocument();
  expect(await screen.findByText('Ajout : glace le soir.')).toBeInTheDocument();
  const written = calls.find((call) => call.route.startsWith('POST /therapist/appointments'));
  expect(written.body.sign).toBe(true);
});

test('le texte d’une note reste du texte, jamais du HTML', async () => {
  stubSession({
    notes: [
      note({
        signed_at: `${today}T16:30:00Z`,
        content: { ...CONTENT, plan: '<img src=x onerror=alert(1)>' },
      }),
    ],
  });
  const { container } = renderApp(PAGE);

  expect(await screen.findByText('<img src=x onerror=alert(1)>')).toBeInTheDocument();
  expect(container.querySelector('img[src="x"]')).toBeNull();
});

test('le rendez-vous d’un collègue se lit sans formulaire', async () => {
  const { calls } = stubSession({
    mine: false,
    notes: [note({ signed_at: `${today}T16:30:00Z`, therapist_name: 'Jean Tremblay' })],
  });
  renderApp(PAGE);

  expect(await screen.findByText(CONTENT.subjective)).toBeInTheDocument();
  expect(screen.queryByRole('textbox')).not.toBeInTheDocument();
  expect(screen.queryByRole('button', { name: 'Ajouter un addenda' })).not.toBeInTheDocument();
  expect(routesOf(calls).some((route) => route.startsWith('POST /therapist'))).toBe(false);
});

test('un rendez-vous pas encore commencé attend l’arrivée du patient', async () => {
  stubSession({ status: 'confirmed' });
  renderApp(PAGE);

  expect(await screen.findByText(/une fois le patient arrivé/)).toBeInTheDocument();
  expect(screen.queryByRole('button', { name: 'Terminer le rendez-vous' })).not.toBeInTheDocument();
});

test('un rendez-vous absent de l’historique est introuvable', async () => {
  const { calls } = stubSession();
  renderApp(`/espace-therapeute/patients/${PATIENT_ID}/rendez-vous/${NOTE_ID}`);

  expect(
    await screen.findByRole('heading', { level: 1, name: 'Rendez-vous introuvable' }),
  ).toBeInTheDocument();
  expect(routesOf(calls).some((route) => route.includes('/notes'))).toBe(false);
});

test('affiche l’erreur de l’API sans perdre la saisie', async () => {
  stubSession({
    routes: {
      [`POST /therapist/appointments/${VISIT_ID}/notes`]: [409, failure('note_draft_exists')],
    },
  });
  renderApp(PAGE);
  const user = userEvent.setup();

  const plan = await screen.findByRole('textbox', { name: /Plan/ });
  await user.type(plan, 'Revoir dans 2 semaines.');
  await user.click(screen.getByRole('button', { name: 'Enregistrer le brouillon' }));

  expect(await screen.findByRole('alert')).toHaveTextContent('Un brouillon existe déjà');
  expect(plan).toHaveValue('Revoir dans 2 semaines.');
});

test('avant la déconnexion pour inactivité, prévient et enregistre la saisie', async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  const { calls } = stubSession();
  renderApp(PAGE);

  const subjective = await screen.findByRole('textbox', { name: /Subjectif/ });
  // Saisie sans événement d'activité : seul le délai d'inactivité avance.
  fireEvent.change(subjective, { target: { value: 'Douleur' } });
  await act(() => vi.advanceTimersByTimeAsync(STAFF_IDLE_LIMIT - IDLE_WARNING + 2_000));

  expect(await screen.findByRole('alertdialog')).toHaveTextContent(/déconnexion dans 1 min/);
  await waitFor(() =>
    expect(routesOf(calls)).toContain(`POST /therapist/appointments/${VISIT_ID}/notes`),
  );
  const saved = calls.find((call) => call.route.startsWith('POST /therapist/appointments'));
  expect(saved.body.sign).toBe(false);

  fireEvent.click(screen.getByRole('button', { name: 'Rester connecté' }));
  await waitFor(() => expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument());
  await act(() => vi.advanceTimersByTimeAsync(IDLE_WARNING));
  expect(screen.getByRole('textbox', { name: /Subjectif/ })).toHaveValue('Douleur');
  expect(routesOf(calls)).not.toContain('POST /auth/logout');
});

test('rien de la note ne reste dans le stockage du navigateur', async () => {
  stubSession({ notes: [note()] });
  renderApp(PAGE);
  const user = userEvent.setup();

  const subjective = await screen.findByRole('textbox', { name: /Subjectif/ });
  await user.type(subjective, ' Ajout local.');
  const stored = JSON.stringify({ ...localStorage, ...sessionStorage });
  for (const value of ['Douleur', 'Ajout local', 'Flexion', NOTE_ID, VISIT_ID]) {
    expect(stored).not.toContain(value);
  }
});
