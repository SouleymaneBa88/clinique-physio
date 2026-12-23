import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { api } from './client.js';

/**
 * Demandes liées à la vie privée (B-ADM-04) et registre des incidents (B-ADM-05), Loi 25.
 * Côté patient : ses demandes et l'export de ses données. Côté administrateur : le traitement.
 */

// Patient

export function useMyPrivacyRequests() {
  return useQuery({
    queryKey: ['me', 'privacy'],
    queryFn: ({ signal }) => api('/me/privacy-requests', { signal }),
  });
}

export function useAskPrivacy() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body) => api('/me/privacy-requests', { method: 'POST', body }),
    onSuccess: () => client.invalidateQueries({ queryKey: ['me', 'privacy'] }),
  });
}

/** Télécharge l'export JSON : le fichier est créé dans la page, rien n'est gardé ensuite. */
export async function downloadExport(id) {
  const data = await api(`/me/privacy-requests/${id}/export`);
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = 'mes-renseignements.json';
  document.body.append(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

// Administrateur

export function usePrivacyRequests(state = 'open', options = {}) {
  return useQuery({
    queryKey: ['admin', 'privacy', state],
    queryFn: ({ signal }) => api(`/admin/privacy-requests?state=${state}`, { signal }),
    ...options,
  });
}

export function usePrivacyDecision() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ id, body }) =>
      api(`/admin/privacy-requests/${id}/decision`, { method: 'POST', body }),
    onSuccess: () => client.invalidateQueries({ queryKey: ['admin', 'privacy'] }),
  });
}

export function useIncidents() {
  return useQuery({
    queryKey: ['admin', 'incidents'],
    queryFn: ({ signal }) => api('/admin/incidents', { signal }),
  });
}

export function useIncidentChanges() {
  const client = useQueryClient();
  const refresh = () => client.invalidateQueries({ queryKey: ['admin', 'incidents'] });
  return {
    create: useMutation({
      mutationFn: (body) => api('/admin/incidents', { method: 'POST', body }),
      onSuccess: refresh,
    }),
    update: useMutation({
      mutationFn: ({ id, body }) => api(`/admin/incidents/${id}`, { method: 'PUT', body }),
      onSuccess: refresh,
    }),
  };
}
