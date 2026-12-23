import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';

import fr from '../src/i18n/fr.json';
import i18n from '../src/i18n/index.js';
import { failure, renderApp, stubApi } from './render.jsx';

const ID = '7d3f5c2a-1b4e-4c8f-9a6d-2e1f0b9c8d7e';
const PATIENT = {
  email: 'anne@example.com',
  first_name: 'Anne',
  role: 'patient',
  language: 'fr',
  mfa_required: false,
  mfa_configured: false,
};
const PDF = new Uint8Array([0x25, 0x50, 0x44, 0x46]);

function visit(status, receipt) {
  return {
    id: ID,
    start: '2026-12-14T10:00:00-05:00',
    end: '2026-12-14T11:00:00-05:00',
    free_change_until: '2026-12-13T10:00:00-05:00',
    status,
    can_change: false,
    therapist_id: 't1',
    service_id: 's1',
    therapist_name: 'Paul Fictif',
    service_name_fr: 'Évaluation initiale',
    service_name_en: 'Initial assessment',
    price_cents: 9000,
    deposit_cents: 2500,
    deposit_paid_cents: 2500,
    receipt_available: receipt,
  };
}

function stubVisit(appointment, receipt) {
  return stubApi({
    'POST /auth/refresh': [200, { access_token: 'acces-1', expires_in: 600 }],
    'GET /auth/me': [200, PATIENT],
    [`GET /me/appointments/${ID}`]: [200, appointment],
    [`GET /me/receipts/${ID}.pdf`]: receipt,
  });
}

const user = () => userEvent.setup();

beforeEach(async () => {
  await i18n.changeLanguage('fr');
  localStorage.setItem('session', '1');
  URL.createObjectURL = vi.fn(() => 'blob:recu');
  URL.revokeObjectURL = vi.fn();
});

afterEach(() => {
  vi.restoreAllMocks();
});

test('un rendez-vous terminé propose le reçu, enregistré sous le nom donné par l’API', async () => {
  const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});
  const file = new Response(PDF, {
    status: 200,
    headers: {
      'Content-Type': 'application/pdf',
      'Content-Disposition': 'attachment; filename="recu-R-20261214-7D3F5C2A.pdf"',
    },
  });
  const calls = stubVisit(visit('completed', true), [200, file]);
  renderApp(`/compte/rendez-vous/${ID}`);

  await user().click(await screen.findByRole('button', { name: fr.portal.receipt.download }));

  await vi.waitFor(() => expect(click).toHaveBeenCalled());
  expect(click.mock.contexts[0].download).toBe('recu-R-20261214-7D3F5C2A.pdf');
  const blob = URL.createObjectURL.mock.calls[0][0];
  expect(blob.size).toBe(PDF.length);
  const asked = calls.find((call) => call.route === `GET /me/receipts/${ID}.pdf`);
  expect(asked.headers.Authorization).toBe('Bearer acces-1');
});

test('pas de reçu avant la fin du rendez-vous', async () => {
  stubVisit(visit('confirmed', false), [409, failure('receipt_not_available')]);
  renderApp(`/compte/rendez-vous/${ID}`);

  expect(await screen.findByText('Évaluation initiale')).toBeVisible();
  expect(screen.queryByRole('button', { name: fr.portal.receipt.download })).toBeNull();
});

test('un refus de l’API s’affiche sans rien enregistrer', async () => {
  stubVisit(visit('completed', true), [409, failure('receipt_not_available')]);
  renderApp(`/compte/rendez-vous/${ID}`);

  await user().click(await screen.findByRole('button', { name: fr.portal.receipt.download }));

  expect(await screen.findByRole('alert')).toHaveTextContent(
    fr.portal.receipt.errors.receipt_not_available,
  );
  expect(URL.createObjectURL).not.toHaveBeenCalled();
});

test('le journal d’audit nomme le téléchargement d’un reçu', () => {
  expect(fr.admin.audit.actionNames.receipt.download).toBe('Téléchargement d’un reçu');
});
