/**
 * Appels du patient sur ses propres données : rendez-vous, reçus, programme d'exercices, report et
 * annulation. Routes : /me/* et /appointments/{id}/cancel|reschedule (api/app/routers/me.py et
 * appointments.py). Utilisé par PortalPage, AppointmentsPage, ProgramPage, ReschedulePage et
 * components/AppointmentChange.jsx.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { saveFile } from '../download.js';
import { api } from './client.js';

// Identifiants de l'API : rien d'autre ne part dans une adresse.
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/** Vrai pour un identifiant UUID : seule forme acceptée dans une adresse de l'API. */
export function isId(value) {
  return typeof value === 'string' && UUID.test(value);
}

/** Rendez-vous du patient connecté, à venir ou passés. */
export function useMyAppointments(period = 'upcoming', limit = 10) {
  return useQuery({
    queryKey: ['me', 'appointments', period, limit],
    queryFn: ({ signal }) => api(`/me/appointments?period=${period}&limit=${limit}`, { signal }),
    select: (page) => page.items,
  });
}

/** Un rendez-vous ; 404 pour celui d'un autre patient comme pour un inconnu. */
export function useMyAppointment(id) {
  return useQuery({
    queryKey: ['me', 'appointment', id],
    queryFn: ({ signal }) => api(`/me/appointments/${id}`, { signal }),
    enabled: isId(id),
  });
}

/** Le reçu officiel d'un rendez-vous terminé, enregistré sous le nom donné par l'API. */
export async function downloadReceipt(id) {
  const response = await api(`/me/receipts/${id}.pdf`, { raw: true });
  const name = /filename="([^"]+)"/.exec(response.headers.get('Content-Disposition') ?? '')?.[1];
  saveFile(await response.blob(), name ?? 'recu.pdf');
}

/** Le programme en cours, ou null s'il n'y en a pas encore. */
export function useProgram() {
  return useQuery({
    queryKey: ['me', 'program'],
    queryFn: async ({ signal }) => {
      try {
        return await api('/me/program', { signal });
      } catch (error) {
        if (error.code === 'no_program') return null;
        throw error;
      }
    },
  });
}

/** Coche une séance. L'identifiant vient du navigateur : un second envoi ne crée rien. */
export function useLogSession() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ itemId, pain }) =>
      api('/me/program/logs', {
        method: 'POST',
        body: {
          id: crypto.randomUUID(),
          program_item_id: itemId,
          ...(pain === null || pain === undefined ? {} : { pain_level: pain }),
        },
      }),
    onSuccess: () => client.invalidateQueries({ queryKey: ['me', 'program'] }),
  });
}

/** Décoche une séance cochée par erreur. */
export function useRemoveLog() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (logId) => {
      if (!isId(logId)) throw new Error('identifiant invalide');
      return api(`/me/program/logs/${logId}`, { method: 'DELETE' });
    },
    onSuccess: () => client.invalidateQueries({ queryKey: ['me', 'program'] }),
  });
}

/** Rafraîchit ce qui montre ses rendez-vous, après un report ou une annulation. */
function refreshAppointments(client) {
  return Promise.all([
    client.invalidateQueries({ queryKey: ['me', 'appointments'] }),
    client.invalidateQueries({ queryKey: ['me', 'appointment'] }),
    // Une plage libérée ou prise change les disponibilités.
    client.invalidateQueries({ queryKey: ['slots'] }),
  ]);
}

/** Annule un de ses rendez-vous ; la réponse dit si le dépôt est remboursé ou gardé. */
export function useCancelAppointment() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (id) => {
      if (!isId(id)) throw new Error('identifiant invalide');
      return api(`/appointments/${id}/cancel`, { method: 'POST' });
    },
    onSuccess: () => refreshAppointments(client),
  });
}

/** Déplace un de ses rendez-vous vers une plage libre, au moins 24 h avant. */
export function useRescheduleAppointment(id) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ start, therapistId }) => {
      if (!isId(id)) throw new Error('identifiant invalide');
      return api(`/appointments/${id}/reschedule`, {
        method: 'POST',
        body: { start, ...(therapistId ? { therapist_id: therapistId } : {}) },
      });
    },
    onSuccess: () => refreshAppointments(client),
  });
}
