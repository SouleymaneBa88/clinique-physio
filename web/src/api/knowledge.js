import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { api } from './client.js';

/** Base de connaissances de l'assistant (B-ADM-06) : documents et avis des utilisateurs. */
export function useKnowledge() {
  return useQuery({
    queryKey: ['admin', 'knowledge'],
    queryFn: ({ signal }) => api('/admin/knowledge', { signal }),
  });
}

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
