import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, expect, test } from 'vitest';

import fr from '../src/i18n/fr.json';
import i18n from '../src/i18n/index.js';
import { failure, renderApp, stubApi } from './render.jsx';

const SESSION = '0b3c1f0e-6a1d-4f7e-9c2a-1d5e8f3a7b11';
const BASE = {
  'GET /health': [200, {}],
  'POST /auth/refresh': [401, failure('not_authenticated')],
};

function reply(kind, answer, extra = {}) {
  return {
    session_id: SESSION,
    message_id: `m-${kind}`,
    kind,
    language: 'fr',
    answer,
    sources: [],
    notice: 'Réponse automatisée, sans avis médical.',
    ...extra,
  };
}

beforeEach(() => i18n.changeLanguage('fr'));

async function openChat() {
  await userEvent.click(await screen.findByRole('button', { name: fr.chat.open }));
  return screen.getByRole('dialog', { name: fr.chat.title });
}

async function ask(text) {
  await userEvent.type(screen.getByLabelText(fr.chat.label), text);
  await userEvent.click(screen.getByRole('button', { name: fr.chat.send }));
}

test('répond en texte brut, garde la session et note la réponse', async () => {
  const calls = stubApi({
    ...BASE,
    'POST /chat/messages': [
      200,
      reply('answer', '<b>Ouvert</b> de 8 h à 20 h.', {
        sources: [{ title: 'Heures d’ouverture', document_id: 'd1' }],
      }),
    ],
    'POST /chat/feedback': [204],
  });
  renderApp('/confidentialite');
  const dialog = await openChat();
  expect(screen.getByLabelText(fr.chat.label)).toHaveFocus();

  await ask('Quelles sont vos heures?');
  expect(await within(dialog).findByText('<b>Ouvert</b> de 8 h à 20 h.')).toBeInTheDocument();
  expect(dialog.querySelector('b')).toBeNull();
  expect(within(dialog).getByText(/Heures d’ouverture/)).toBeInTheDocument();

  await ask('Et le samedi?');
  const sent = calls.filter((call) => call.route === 'POST /chat/messages');
  expect(sent[0].body).toEqual({ message: 'Quelles sont vos heures?', language: 'fr' });
  expect(sent[1].body.session_id).toBe(SESSION);

  const [useful] = within(dialog).getAllByRole('button', { name: fr.chat.helpful });
  await userEvent.click(useful);
  expect(useful).toHaveAttribute('aria-pressed', 'true');
  expect(calls.at(-1).body).toEqual({ message_id: 'm-answer', helpful: true });
});

test('une urgence propose d’appeler le 911', async () => {
  stubApi({ ...BASE, 'POST /chat/messages': [200, reply('emergency', 'Douleur à la poitrine.')] });
  renderApp('/confidentialite');
  await openChat();
  await ask('J’ai mal à la poitrine');
  expect(await screen.findByRole('link', { name: fr.chat.call911 })).toHaveAttribute(
    'href',
    'tel:911',
  );
});

test('refuse une question trop longue sans appeler l’API', async () => {
  const calls = stubApi(BASE);
  renderApp('/confidentialite');
  await openChat();
  const field = screen.getByLabelText(fr.chat.label);
  // Le champ coupe à 1 000 caractères : on vérifie la règle avec des caractères invisibles.
  await userEvent.type(field, 'Bonjour\u0007');
  await userEvent.click(screen.getByRole('button', { name: fr.chat.send }));
  expect(await screen.findByRole('alert')).toHaveTextContent(fr.errors.rules.question);
  expect(calls.some((call) => call.route.startsWith('POST /chat'))).toBe(false);
  expect(field).toHaveAttribute('maxLength', '1000');
});

test('explique une panne de l’assistant et garde la question', async () => {
  stubApi({ ...BASE, 'POST /chat/messages': [503, failure('assistant_unavailable')] });
  renderApp('/confidentialite');
  await openChat();
  await ask('Prenez-vous les enfants?');
  expect(await screen.findByRole('alert')).toHaveTextContent('Appelez la clinique');
  expect(screen.getByLabelText(fr.chat.label)).toHaveValue('Prenez-vous les enfants?');
});

test('Échap ferme l’assistant et rend le focus au bouton', async () => {
  stubApi(BASE);
  renderApp('/confidentialite');
  await openChat();
  await userEvent.keyboard('{Escape}');
  expect(screen.queryByRole('dialog')).toBeNull();
  expect(screen.getByRole('button', { name: fr.chat.open })).toHaveFocus();
});
