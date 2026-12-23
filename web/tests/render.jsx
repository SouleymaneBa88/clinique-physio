import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { vi } from 'vitest';

import App from '../src/App.jsx';
import AuthProvider from '../src/auth/AuthProvider.jsx';

export function renderApp(path = '/') {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

/**
 * Remplace l'API. `routes` associe « POST /auth/login » à [statut, corps] ou à une fonction
 * qui reçoit le corps et les en-têtes ; le corps peut être une Response. Renvoie la liste des
 * appels reçus.
 */
export function stubApi(routes) {
  const calls = [];
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url, { method, headers, body }) => {
      const path = url.replace('/api/v1', '');
      const call = { route: `${method} ${path}`, headers, body: body && JSON.parse(body) };
      calls.push(call);
      const route = routes[call.route] ?? routes[call.route.split('?')[0]];
      if (!route) throw new Error(`Appel inattendu : ${call.route}`);
      const [status, answer] = typeof route === 'function' ? route(call) : route;
      // Une réponse toute faite (un fichier, par exemple) passe telle quelle.
      if (answer instanceof Response) return answer;
      return new Response(status === 204 ? null : JSON.stringify(answer ?? {}), { status });
    }),
  );
  return calls;
}

export const failure = (code) => ({ detail: { code, message: code } });
