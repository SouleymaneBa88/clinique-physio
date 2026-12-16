import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, expect, test, vi } from 'vitest';

import App from '../src/App.jsx';
import en from '../src/i18n/en.json';
import fr from '../src/i18n/fr.json';
import i18n from '../src/i18n/index.js';

function renderApp(path = '/') {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

function stubHealth(status) {
  vi.stubGlobal(
    'fetch',
    vi.fn(async () => new Response('{}', { status })),
  );
}

beforeEach(async () => {
  await i18n.changeLanguage('fr');
});

test('affiche le français par défaut et passe à l’anglais', async () => {
  stubHealth(200);
  renderApp();
  expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent(fr.home.title);

  await userEvent.click(screen.getByRole('button', { name: 'English' }));

  expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent(en.home.title);
  expect(document.documentElement.lang).toBe('en');
});

test.each([
  [200, fr.status.ok],
  [503, fr.status.error],
])('affiche l’état du service quand l’API répond %i', async (status, label) => {
  stubHealth(status);
  renderApp();
  expect(await screen.findByText(label)).toBeInTheDocument();
});

test('affiche une page 404', () => {
  renderApp('/inconnue');
  expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent(fr.notFound.title);
});

test('les deux langues ont les mêmes clés', () => {
  const keys = (node, prefix = '') =>
    Object.entries(node).flatMap(([key, value]) =>
      typeof value === 'object' ? keys(value, `${prefix}${key}.`) : `${prefix}${key}`,
    );
  expect(keys(en).sort()).toEqual(keys(fr).sort());
});
