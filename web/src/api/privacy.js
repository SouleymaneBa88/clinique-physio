/**
 * Vie privée (Loi 25, B-ADM-04) et registre des incidents (B-ADM-05). Côté patient : /me/privacy-
 * requests (SettingsPage.jsx). Côté administration : /admin/privacy-requests et /admin/incidents
 * (pages/admin/PrivacyPage.jsx, IncidentsPage.jsx et le tableau de bord).
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { saveFile } from '../download.js';
import { api } from './client.js';

/**
 * Demandes liées à la vie privée (B-ADM-04) et registre des incidents (B-ADM-05), Loi 25.
 * Côté patient : ses demandes et l'export de ses données. Côté administrateur : le traitement.
 */

// Patient

/** Demandes du patient connecté et leurs réponses. */
export function useMyPrivacyRequests() {
  return useQuery({
    queryKey: ['me', 'privacy'],
    queryFn: ({ signal }) => api('/me/privacy-requests', { signal }),
  });
}

/** Envoie une demande d'accès, de rectification ou de suppression. */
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
  saveFile(blob, 'mes-renseignements.json');
}

// Administrateur

/** Demandes reçues par l'administration, ouvertes (open) ou fermées. */
export function usePrivacyRequests(state = 'open', options = {}) {
  return useQuery({
    queryKey: ['admin', 'privacy', state],
    queryFn: ({ signal }) => api(`/admin/privacy-requests?state=${state}`, { signal }),
    ...options,
  });
}

/** Répond à une demande : statut et message au patient. */
export function usePrivacyDecision() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ id, body }) =>
      api(`/admin/privacy-requests/${id}/decision`, { method: 'POST', body }),
    onSuccess: () => client.invalidateQueries({ queryKey: ['admin', 'privacy'] }),
  });
}

/** Registre des incidents de confidentialité. */
export function useIncidents() {
  return useQuery({
    queryKey: ['admin', 'incidents'],
    queryFn: ({ signal }) => api('/admin/incidents', { signal }),
  });
}

/** Consigner un incident ou compléter une entrée ; le registre ne se vide jamais. */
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
