import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest';

import fr from '../src/i18n/fr.json';
import i18n from '../src/i18n/index.js';
import { guessTitle } from '../src/pages/admin/KnowledgePage.jsx';
import { failure, renderApp, stubApi } from './render.jsx';

const AUTH = {
  'POST /auth/refresh': [200, { access_token: 'acces-1', expires_in: 600 }],
  'GET /auth/me': [
    200,
    {
      email: 'admin@example.com',
      role: 'admin',
      language: 'fr',
      mfa_required: false,
      mfa_configured: true,
    },
  ],
  'GET /admin/privacy-requests': [200, []],
};
const id = (n) => `00000000-0000-4000-8000-00000000000${n}`;
const doc = (n, fields) => ({
  id: id(n),
  source_id: `doc-${n}`,
  title: 'Politique d’annulation',
  language: 'fr',
  category: 'politiques',
  version: '1.0',
  published_on: '2026-12-17',
  updated_at: '2026-12-17T10:00:00Z',
  origin: 'repository',
  filename: null,
  uploaded_by_email: null,
  chunks: 2,
  words: 640,
  citations: 12,
  helpful: 9,
  unhelpful: 3,
  ...fields,
});
const OVERVIEW = {
  documents: [
    doc(1),
    doc(2, {
      title: 'Stationnement des vélos',
      origin: 'admin',
      filename: 'velos.md',
      uploaded_by_email: 'admin@example.com',
      category: 'information-generale',
      version: '2',
      citations: 0,
      helpful: 0,
      unhelpful: 0,
    }),
    doc(3, { title: 'Accessibility', language: 'en', category: 'policies' }),
  ],
  feedback: { days: 30, answers: 120, unknown: 7, helpful: 40, unhelpful: 10 },
};
const BODY = `# Stationnement des vélos\n\n${'Un support couvert accueille douze vélos. '.repeat(10)}`;

beforeEach(() => {
  i18n.changeLanguage('fr');
  localStorage.setItem('session', '1');
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const user = () => userEvent.setup();
const file = (text, name = 'velos.md') => new File([text], name, { type: 'text/markdown' });

describe('base de connaissances', () => {
  test('les avis, les documents et le filtre par origine', async () => {
    stubApi({ ...AUTH, 'GET /admin/knowledge': [200, OVERVIEW] });

    renderApp('/administration/connaissances');

    expect(await screen.findByRole('heading', { name: '3 documents' })).toBeVisible();
    expect(screen.getByText('2 en français · 1 en anglais')).toBeInTheDocument();
    expect(screen.getByText('7 questions restées sans réponse')).toBeInTheDocument();
    expect(screen.getByText(/80\s?%/)).toBeInTheDocument();
    expect(screen.getAllByRole('img', { name: '9 utiles, 3 inutiles' })).toHaveLength(2);
    expect(screen.getAllByText(fr.admin.knowledge.readOnly)).toHaveLength(2);
    expect(screen.getByText('velos.md · admin@example.com')).toBeInTheDocument();

    await user().click(screen.getByRole('button', { name: fr.admin.knowledge.origins.admin }));
    const rows = screen.getAllByRole('row').filter((row) => row.closest('tbody'));
    expect(rows).toHaveLength(1);
    expect(within(rows[0]).getByText('Stationnement des vélos')).toBeInTheDocument();
    const menu = screen.getByRole('navigation', { name: fr.staff.nav });
    expect(within(menu).getByRole('link', { name: fr.admin.knowledge.title })).toHaveAttribute(
      'aria-current',
      'page',
    );
  });

  test('téléverser : fichier vérifié, attestation, puis envoi', async () => {
    const calls = stubApi({
      ...AUTH,
      'GET /admin/knowledge': [200, OVERVIEW],
      'POST /admin/knowledge': [201, OVERVIEW.documents[1]],
    });

    renderApp('/administration/connaissances');
    await user().click(await screen.findByRole('button', { name: fr.admin.knowledge.upload }));
    const input = screen.getByLabelText(new RegExp(fr.admin.knowledge.chooseFile));

    await user().upload(input, file('Trop court.'));
    expect(await screen.findByRole('alert')).toHaveTextContent(fr.admin.knowledge.tooShort);

    await user().upload(input, file(BODY));
    expect(await screen.findByText(/mots, prêts à indexer/)).toBeInTheDocument();
    expect(screen.getByLabelText(fr.admin.knowledge.titleLabel)).toHaveValue(
      'Stationnement des vélos',
    );

    await user().click(screen.getByRole('button', { name: fr.admin.knowledge.submit }));
    expect(screen.getByRole('alert')).toHaveTextContent(fr.admin.knowledge.attest);

    await user().selectOptions(screen.getByLabelText(fr.admin.knowledge.category), 'faq');
    await user().click(screen.getByLabelText(fr.admin.knowledge.attestLabel));
    await user().click(screen.getByRole('button', { name: fr.admin.knowledge.submit }));

    expect(
      await screen.findByText(
        "« Stationnement des vélos » est indexé ; l'assistant s'en sert dès maintenant.",
      ),
    ).toBeInTheDocument();
    expect(calls.find((call) => call.route === 'POST /admin/knowledge').body).toEqual({
      title: 'Stationnement des vélos',
      language: 'fr',
      category: 'faq',
      filename: 'velos.md',
      content: BODY,
      no_patient_data: true,
    });
  });

  test('un type de fichier refusé et une erreur de l’API sont expliqués', async () => {
    stubApi({
      ...AUTH,
      'GET /admin/knowledge': [200, OVERVIEW],
      'POST /admin/knowledge': [422, failure('patient_data_in_document')],
    });

    renderApp('/administration/connaissances');
    await user().click(await screen.findByRole('button', { name: fr.admin.knowledge.upload }));
    const input = screen.getByLabelText(new RegExp(fr.admin.knowledge.chooseFile));
    await user().upload(input, file(BODY, 'velos.pdf'), { applyAccept: false });
    expect(await screen.findByRole('alert')).toHaveTextContent(fr.admin.knowledge.badType);

    await user().upload(input, file(BODY));
    await screen.findByText(/prêts à indexer/);
    await user().click(screen.getByLabelText(fr.admin.knowledge.attestLabel));
    await user().click(screen.getByRole('button', { name: fr.admin.knowledge.submit }));
    expect(await screen.findByRole('alert')).toHaveTextContent(fr.errors.patient_data_in_document);
  });

  test('remplacer reprend le titre, la langue et la rubrique', async () => {
    const calls = stubApi({
      ...AUTH,
      'GET /admin/knowledge': [200, OVERVIEW],
      [`PUT /admin/knowledge/${id(2)}`]: [200, OVERVIEW.documents[1]],
    });

    renderApp('/administration/connaissances');
    await user().click(
      await screen.findByRole('button', { name: 'Remplacer « Stationnement des vélos »' }),
    );
    expect(screen.getByLabelText(fr.admin.knowledge.titleLabel)).toHaveValue(
      'Stationnement des vélos',
    );
    await user().upload(
      screen.getByLabelText(new RegExp(fr.admin.knowledge.chooseFile)),
      file(BODY, 'velos-v2.txt'),
    );
    await screen.findByText(/prêts à indexer/);
    await user().click(screen.getByLabelText(fr.admin.knowledge.attestLabel));
    await user().click(screen.getByRole('button', { name: fr.admin.knowledge.submit }));

    expect(
      await screen.findByText('La nouvelle version de « Stationnement des vélos » est indexée.'),
    ).toBeInTheDocument();
    expect(calls.find((call) => call.route.startsWith('PUT')).body).toMatchObject({
      category: 'general',
      filename: 'velos-v2.txt',
    });
  });

  test('retirer demande une confirmation', async () => {
    vi.spyOn(window, 'confirm').mockReturnValue(true);
    const calls = stubApi({
      ...AUTH,
      'GET /admin/knowledge': [200, OVERVIEW],
      [`DELETE /admin/knowledge/${id(2)}`]: [204],
    });

    renderApp('/administration/connaissances');
    await user().click(
      await screen.findByRole('button', { name: 'Retirer « Stationnement des vélos »' }),
    );

    expect(window.confirm).toHaveBeenCalled();
    expect(
      await screen.findByText(
        "« Stationnement des vélos » est retiré ; l'assistant ne s'en sert plus.",
      ),
    ).toBeInTheDocument();
    expect(calls.some((call) => call.route === `DELETE /admin/knowledge/${id(2)}`)).toBe(true);
  });

  test('le titre proposé vient du premier titre, sinon du nom du fichier', () => {
    expect(guessTitle('Texte\n# Horaires des fêtes\n', 'a.md')).toBe('Horaires des fêtes');
    expect(guessTitle('Texte sans titre', 'horaires_des-fetes.txt')).toBe('horaires des fetes');
  });
});
