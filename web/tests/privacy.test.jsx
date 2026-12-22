import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest';

import fr from '../src/i18n/fr.json';
import i18n from '../src/i18n/index.js';
import { failure, renderApp, stubApi } from './render.jsx';

const account = (role) => ({
  email: `${role}@example.com`,
  role,
  language: 'fr',
  mfa_required: false,
  mfa_configured: true,
});
const auth = (role) => ({
  'POST /auth/refresh': [200, { access_token: 'acces-1', expires_in: 600 }],
  'GET /auth/me': [200, account(role)],
});
const id = (n) => `00000000-0000-4000-8000-00000000000${n}`;
const DAY = 86_400_000;
const inDays = (days) => new Date(Date.now() + days * DAY).toISOString();

const request = (n, fields) => ({
  id: id(n),
  type: 'access',
  status: 'received',
  details: null,
  requested_at: inDays(-5),
  due_at: inDays(25),
  completed_at: null,
  response: null,
  export_available: false,
  patient_id: id(9),
  patient_name: 'Anne Tremblay',
  patient_email: 'anne@example.com',
  overdue: false,
  handled_by_email: null,
  upcoming_appointments: 0,
  has_clinical_record: true,
  ...fields,
});

const incident = (n, fields) => ({
  id: id(n),
  occurred_at: '2026-11-03T15:41:00Z',
  discovered_at: '2026-11-03T16:00:00Z',
  description: 'Courriel envoyé au mauvais destinataire.',
  data_categories: ['contact', 'identity'],
  people_affected: 1,
  risk_level: 'low',
  measures: 'Message rappelé, destinataire avisé.',
  cai_notified_at: null,
  people_notified_at: null,
  notice_pending: false,
  recorded_by: id(8),
  created_at: '2026-11-03T16:10:00Z',
  updated_at: '2026-11-03T16:10:00Z',
  ...fields,
});

beforeEach(() => {
  i18n.changeLanguage('fr');
  localStorage.setItem('session', '1');
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const user = () => userEvent.setup();

describe('vie privée, côté administration', () => {
  test('les demandes à traiter, avec leur échéance, et le compte au menu', async () => {
    stubApi({
      ...auth('admin'),
      'GET /admin/privacy-requests': [
        200,
        [
          request(1, { due_at: inDays(-2), overdue: true }),
          request(2, { type: 'deletion', due_at: inDays(4) }),
        ],
      ],
    });

    renderApp('/administration/vie-privee');

    expect(await screen.findByRole('heading', { name: '2 demandes à traiter' })).toBeVisible();
    expect(screen.getByText('En retard de 2 jours')).toBeInTheDocument();
    expect(screen.getByText('4 jours restants')).toHaveClass('privacy-soon');
    const menu = screen.getByRole('navigation', { name: fr.staff.nav });
    expect(within(menu).getByText(fr.admin.privacy.badge_other)).toBeInTheDocument();
  });

  test('un refus demande une réponse, puis la décision est envoyée', async () => {
    const calls = stubApi({
      ...auth('admin'),
      'GET /admin/privacy-requests': [
        200,
        [request(1, { type: 'rectification', details: 'Mon nom' })],
      ],
      [`POST /admin/privacy-requests/${id(1)}/decision`]: [200, request(1, { status: 'refused' })],
    });

    renderApp('/administration/vie-privee');
    const head = await screen.findByRole('button', { name: /Rectification · Anne Tremblay/ });
    await user().click(head);
    expect(head).toHaveAttribute('aria-expanded', 'true');
    expect(screen.getByText('Mon nom')).toBeInTheDocument();

    await user().click(screen.getByRole('button', { name: fr.admin.privacy.refuse }));
    expect(screen.getByRole('alert')).toHaveTextContent(fr.admin.privacy.responseRequired);

    await user().type(screen.getByLabelText(fr.admin.privacy.responseLabel), 'Déjà exact.');
    await user().click(screen.getByRole('button', { name: fr.admin.privacy.refuse }));

    expect(
      await screen.findByText('La demande de Anne Tremblay est refusée ; le patient en est avisé.'),
    ).toBeInTheDocument();
    expect(calls.find((call) => call.route.endsWith('/decision')).body).toEqual({
      status: 'refused',
      response: 'Déjà exact.',
    });
  });

  test('une suppression attend que les rendez-vous à venir soient annulés', async () => {
    stubApi({
      ...auth('admin'),
      'GET /admin/privacy-requests': [
        200,
        [request(1, { type: 'deletion', upcoming_appointments: 2 })],
      ],
    });

    renderApp('/administration/vie-privee');
    await user().click(await screen.findByRole('button', { name: /Suppression/ }));

    expect(screen.getByText(/a 2 rendez-vous à venir/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: fr.admin.privacy.complete.deletion })).toBeDisabled();
  });

  test('confirmée, la suppression part ; une erreur de l’API est expliquée', async () => {
    vi.spyOn(window, 'confirm').mockReturnValue(true);
    stubApi({
      ...auth('admin'),
      'GET /admin/privacy-requests': [200, [request(1, { type: 'deletion' })]],
      [`POST /admin/privacy-requests/${id(1)}/decision`]: [409, failure('upcoming_appointments')],
    });

    renderApp('/administration/vie-privee');
    await user().click(await screen.findByRole('button', { name: /Suppression/ }));
    expect(screen.getByText(fr.admin.privacy.keepRecord)).toBeInTheDocument();
    await user().click(screen.getByRole('button', { name: fr.admin.privacy.complete.deletion }));

    expect(window.confirm).toHaveBeenCalledWith(fr.admin.privacy.confirmDeletion);
    expect(await screen.findByRole('alert')).toHaveTextContent(fr.errors.upcoming_appointments);
  });

  test('le filtre « Traitées » passe dans l’adresse et dans la requête', async () => {
    const calls = stubApi({ ...auth('admin'), 'GET /admin/privacy-requests': [200, []] });

    renderApp('/administration/vie-privee');
    await screen.findByText(fr.admin.privacy.empty.open);
    await user().click(screen.getByRole('button', { name: fr.admin.privacy.states.closed }));

    expect(await screen.findByText(fr.admin.privacy.empty.closed)).toBeInTheDocument();
    expect(calls.some((call) => call.route === 'GET /admin/privacy-requests?state=closed')).toBe(
      true,
    );
  });
});

describe('registre des incidents', () => {
  test('le résumé de l’année et le registre', async () => {
    stubApi({
      ...auth('admin'),
      'GET /admin/privacy-requests': [200, []],
      'GET /admin/incidents': [
        200,
        [
          incident(1, {
            risk_level: 'high',
            notice_pending: true,
            discovered_at: new Date().toISOString(),
            occurred_at: new Date(Date.now() - 60_000).toISOString(),
          }),
          incident(2, { cai_notified_at: '2026-11-04T14:00:00Z' }),
        ],
      ],
    });

    renderApp('/administration/incidents');

    const register = await screen.findByRole('region', { name: fr.admin.incidents.register });
    expect(within(register).getAllByText(/Courriel envoyé/)).toHaveLength(2);
    expect(within(register).getByText(fr.admin.incidents.risks.high)).toHaveClass('risk-high');
    expect(within(register).getByText(fr.admin.incidents.noticeRequired)).toBeInTheDocument();
    expect(within(register).getByText(/Commission avisée le/)).toBeInTheDocument();
    expect(screen.getByText('1 avis obligatoire à envoyer')).toBeInTheDocument();
  });

  test('consigner un incident : vérifications, puis envoi', async () => {
    const calls = stubApi({
      ...auth('admin'),
      'GET /admin/privacy-requests': [200, []],
      'GET /admin/incidents': [200, []],
      'POST /admin/incidents': [201, incident(1)],
    });

    renderApp('/administration/incidents?nouveau');
    const form = await screen.findByRole('heading', { name: fr.admin.incidents.new, level: 2 });
    expect(form).toBeVisible();

    await user().type(screen.getByLabelText(fr.admin.incidents.description), 'Courriel égaré.');
    await user().type(screen.getByLabelText(fr.admin.incidents.measures), 'Rappelé.');
    await user().click(screen.getByRole('button', { name: fr.admin.save }));
    expect(screen.getByRole('alert')).toHaveTextContent(fr.admin.incidents.noCategory);

    await user().click(screen.getByLabelText(fr.admin.incidents.data.contact));
    await user().click(screen.getByRole('button', { name: fr.admin.incidents.risks.high }));
    expect(screen.getByText(fr.admin.incidents.highRisk)).toBeInTheDocument();
    await user().type(screen.getByLabelText(fr.admin.incidents.peopleLabel), '3');
    await user().click(screen.getByRole('button', { name: fr.admin.save }));

    expect(await screen.findByText(fr.admin.incidents.recorded)).toBeInTheDocument();
    const body = calls.find((call) => call.route === 'POST /admin/incidents').body;
    expect(body).toMatchObject({
      description: 'Courriel égaré.',
      data_categories: ['contact'],
      people_affected: 3,
      risk_level: 'high',
      measures: 'Rappelé.',
      cai_notified_at: null,
    });
    expect(Date.parse(body.occurred_at)).not.toBeNaN();
  });

  test('compléter un incident le met à jour', async () => {
    const calls = stubApi({
      ...auth('admin'),
      'GET /admin/privacy-requests': [200, []],
      'GET /admin/incidents': [200, [incident(1)]],
      [`PUT /admin/incidents/${id(1)}`]: [200, incident(1)],
    });

    renderApp('/administration/incidents');
    await user().click(await screen.findByRole('button', { name: /Compléter l'incident du/ }));
    expect(screen.getByLabelText(fr.admin.incidents.description)).toHaveValue(
      'Courriel envoyé au mauvais destinataire.',
    );
    expect(screen.getByLabelText(fr.admin.incidents.data.identity)).toBeChecked();
    await user().click(screen.getByRole('button', { name: fr.admin.save }));

    expect(await screen.findByText(fr.admin.incidents.updated)).toBeInTheDocument();
    expect(calls.some((call) => call.route === `PUT /admin/incidents/${id(1)}`)).toBe(true);
  });
});

describe('vie privée, côté patient', () => {
  test('ses demandes, le téléchargement et une nouvelle demande de correction', async () => {
    URL.createObjectURL = vi.fn(() => 'blob:x');
    URL.revokeObjectURL = vi.fn();
    const calls = stubApi({
      ...auth('patient'),
      'GET /me/privacy-requests': [
        200,
        [request(1, { status: 'completed', completed_at: inDays(-1), export_available: true })],
      ],
      [`GET /me/privacy-requests/${id(1)}/export`]: [200, { account: {} }],
      'POST /me/privacy-requests': [201, request(2, { type: 'rectification' })],
    });

    renderApp('/compte/parametres');

    expect(await screen.findByText(fr.portal.requests.types.access)).toBeInTheDocument();
    await user().click(screen.getByRole('button', { name: fr.portal.requests.download }));
    expect(URL.createObjectURL).toHaveBeenCalled();

    await user().click(screen.getByRole('button', { name: fr.portal.requests.ask_rectification }));
    await user().click(screen.getByRole('button', { name: fr.portal.requests.send }));
    expect(screen.getByRole('alert')).toHaveTextContent(fr.portal.requests.detailsRequired);

    await user().type(screen.getByLabelText(fr.portal.requests.whatToFix), 'Mon téléphone');
    await user().click(screen.getByRole('button', { name: fr.portal.requests.send }));

    expect(await screen.findByText(fr.portal.requests.sent.rectification)).toBeInTheDocument();
    expect(calls.find((call) => call.route === 'POST /me/privacy-requests').body).toEqual({
      type: 'rectification',
      details: 'Mon téléphone',
    });
  });

  test('une demande déjà ouverte ne peut pas être refaite', async () => {
    stubApi({
      ...auth('patient'),
      'GET /me/privacy-requests': [200, [request(1, { type: 'deletion' })]],
    });

    renderApp('/compte/parametres');

    expect(await screen.findByText(/réponse au plus tard le/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: fr.portal.requests.ask_deletion })).toBeDisabled();
    expect(screen.getByRole('button', { name: fr.portal.requests.ask_access })).toBeEnabled();
  });
});

describe('tableau de bord', () => {
  test('la rangée du bas : demandes et registre des incidents', async () => {
    stubApi({
      ...auth('admin'),
      'GET /admin/reports/activity': [422, failure('invalid_period')],
      'GET /admin/audit/alerts': [200, []],
      'GET /admin/audit': [200, { items: [], total: 0, limit: 5, offset: 0 }],
      'GET /admin/staff': [200, []],
      'GET /admin/audit/actions': [200, { actions: [] }],
      'GET /admin/privacy-requests': [200, [request(1, { type: 'deletion' })]],
      'GET /admin/incidents': [
        200,
        [
          incident(1, {
            discovered_at: new Date().toISOString(),
            occurred_at: new Date(Date.now() - 60_000).toISOString(),
          }),
        ],
      ],
    });

    renderApp('/administration');

    const card = await screen.findByRole('region', { name: fr.admin.privacy.cardTitle });
    expect(await within(card).findByText(/Suppression · Anne Tremblay/)).toBeInTheDocument();
    const register = screen.getByRole('region', { name: fr.admin.incidents.title });
    expect(await within(register).findByText('1')).toHaveClass('incident-count');
    expect(within(register).getByRole('link', { name: fr.admin.incidents.new })).toHaveAttribute(
      'href',
      '/administration/incidents?nouveau',
    );
  });
});
