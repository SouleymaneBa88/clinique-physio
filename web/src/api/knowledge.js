/**
 * Appels de la page Base de connaissances de l'administration (B-ADM-06). Routes : /admin/knowledge
 * (api/app/routers/admin.py, services/knowledge_admin.py). Utilisé par
 * pages/admin/KnowledgePage.jsx.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { api } from './client.js';

/** Base de connaissances de l'assistant (B-ADM-06) : documents et avis des utilisateurs. */
export function useKnowledge() {
  return useQuery({
    queryKey: ['admin', 'knowledge'],
    queryFn: ({ signal }) => api('/admin/knowledge', { signal }),
  });
}

/** Téléverser, remplacer ou retirer un document ; la liste est rafraîchie ensuite. */
export function useKnowledgeChanges() {
  const client = useQueryClient();
  const refresh = () => client.invalidateQueries({ queryKey: ['admin', 'knowledge'] });
  return {
    add: useMutation({
      mutationFn: (body) => api('/admin/knowledge', { method: 'POST', body }),
      onSuccess: refresh,
    }),
    replace: useMutation({
      mutationFn: ({ id, body }) => api(`/admin/knowledge/${id}`, { method: 'PUT', body }),
      onSuccess: refresh,
    }),
    remove: useMutation({
      mutationFn: (id) => api(`/admin/knowledge/${id}`, { method: 'DELETE' }),
      onSuccess: refresh,
    }),
  };
}
