/**
 * Appels de l'espace thérapeute : horaire, patients suivis, dossier, notes SOAP, disponibilités,
 * bibliothèque d'exercices et programmes. Routes : /therapist/* (api/app/routers/therapist.py).
 * Utilisé par les pages de pages/therapist/.
 */

import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { api } from './client.js';
import { isId } from './me.js';

// Plafond de l'API pour une page.
export const PAGE_SIZE = 50;

/** Ses rendez-vous d'une journée à la clinique (AAAA-MM-JJ). */
export function useTherapistSchedule(day) {
  return useQuery({
    queryKey: ['therapist', 'schedule', day],
    queryFn: ({ signal }) => api(`/therapist/schedule?date=${day}`, { signal }),
    select: (data) => data.appointments,
    // Une arrivée ou une annulation peut survenir à tout moment.
    staleTime: 0,
  });
}

/** Ses patients, triés par nom, une page à la fois. */
export function useCarePatients(page) {
  return useQuery({
    queryKey: ['therapist', 'patients', page],
    queryFn: ({ signal }) =>
      api(`/therapist/patients?limit=${PAGE_SIZE}&offset=${page * PAGE_SIZE}`, { signal }),
    placeholderData: keepPreviousData,
  });
}

/** Dossier d'un patient suivi ; 404 sans relation de soins. Chaque ouverture est journalisée. */
export function usePatientRecord(id) {
  return useQuery({
    queryKey: ['therapist', 'patient', id],
    queryFn: ({ signal }) => api(`/therapist/patients/${id}`, { signal }),
    enabled: isId(id),
  });
}

/** Ses rendez-vous avec tous les thérapeutes, le plus récent d'abord. */
export function usePatientHistory(id) {
  return useQuery({
    queryKey: ['therapist', 'patient', id, 'appointments'],
    queryFn: ({ signal }) =>
      api(`/therapist/patients/${id}/appointments?limit=${PAGE_SIZE}`, { signal }),
    enabled: isId(id),
  });
}

/** Ses programmes d'exercices, le plus récent d'abord. */
export function usePatientPrograms(id) {
  return useQuery({
    queryKey: ['therapist', 'patient', id, 'programs'],
    queryFn: ({ signal }) => api(`/therapist/patients/${id}/programs`, { signal }),
    enabled: isId(id),
  });
}

/** Versions de la note d'un rendez-vous, sans contenu ; un brouillon seulement pour son auteur. */
export function useAppointmentNotes(appointmentId, enabled = true) {
  return useQuery({
    queryKey: ['therapist', 'notes', appointmentId],
    queryFn: ({ signal }) => api(`/therapist/appointments/${appointmentId}/notes`, { signal }),
    enabled: enabled && isId(appointmentId),
  });
}

/** Contenu d'une note, déchiffré par l'API. Chaque lecture est journalisée. */
export function useNote(noteId) {
  return useQuery({
    queryKey: ['therapist', 'note', noteId],
    queryFn: ({ signal }) => api(`/therapist/notes/${noteId}`, { signal }),
    enabled: isId(noteId),
    // Le contenu ne change qu'à l'enregistrement : pas de relecture (journalisée) à chaque focus.
    staleTime: Infinity,
  });
}

/** Actions sur un rendez-vous et sa note ; chacune rafraîchit ce qu'elle change. */
export function useNoteActions(patientId, appointmentId) {
  const client = useQueryClient();
  const refresh = () =>
    Promise.all([
      client.invalidateQueries({ queryKey: ['therapist', 'notes', appointmentId] }),
      client.invalidateQueries({ queryKey: ['therapist', 'patient', patientId, 'appointments'] }),
      client.invalidateQueries({ queryKey: ['therapist', 'schedule'] }),
    ]);
  const keep = (note) => client.setQueryData(['therapist', 'note', note.id], note);
  const checked = (id) => {
    if (!isId(id)) throw new Error('identifiant invalide');
    return id;
  };

  return {
    complete: useMutation({
      mutationFn: () =>
        api(`/therapist/appointments/${checked(appointmentId)}/complete`, { method: 'POST' }),
      onSuccess: refresh,
    }),
    /** Première note ou addenda ; `sign` la fige tout de suite. */
    write: useMutation({
      mutationFn: ({ content, sign }) =>
        api(`/therapist/appointments/${checked(appointmentId)}/notes`, {
          method: 'POST',
          body: { content, sign },
        }),
      onSuccess: (note) => {
        keep(note);
        return refresh();
      },
    }),
    update: useMutation({
      mutationFn: ({ noteId, content }) =>
        api(`/therapist/notes/${checked(noteId)}`, { method: 'PUT', body: { content } }),
      onSuccess: keep,
    }),
    sign: useMutation({
      mutationFn: (noteId) => api(`/therapist/notes/${checked(noteId)}/sign`, { method: 'POST' }),
      onSuccess: (note) => {
        keep(note);
        return refresh();
      },
    }),
  };
}

// Au-delà, la bibliothèque n'est pas chargée en entier : 10 pages de 50 exercices.
const MAX_LIBRARY_PAGES = 10;

/** Bibliothèque d'exercices proposés, toutes les pages, par nom. */
export function useExerciseLibrary() {
  return useQuery({
    queryKey: ['therapist', 'exercises'],
    queryFn: async ({ signal }) => {
      const items = [];
      for (let page = 0; page < MAX_LIBRARY_PAGES; page += 1) {
        const data = await api(
          `/therapist/exercises?limit=${PAGE_SIZE}&offset=${page * PAGE_SIZE}`,
          { signal },
        );
        items.push(...data.items);
        if (data.items.length === 0 || items.length >= data.total) break;
      }
      return items;
    },
    staleTime: 10 * 60 * 1000,
  });
}

/** Nouveau programme pour un patient suivi ; il remplace le programme en cours pour le patient. */
export function useAssignProgram(patientId) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (program) => {
      if (!isId(patientId)) throw new Error('identifiant invalide');
      return api(`/therapist/patients/${patientId}/programs`, { method: 'POST', body: program });
    },
    onSuccess: () =>
      client.invalidateQueries({ queryKey: ['therapist', 'patient', patientId, 'programs'] }),
  });
}

/** Son horaire hebdomadaire et ses absences à venir. */
export function useAvailability() {
  return useQuery({
    queryKey: ['therapist', 'availability'],
    queryFn: ({ signal }) => api('/therapist/availability', { signal }),
  });
}

/** Remplacer l'horaire, ajouter ou supprimer une absence ; chaque action relit les disponibilités. */
export function useAvailabilityActions() {
  const client = useQueryClient();
  const refresh = () => client.invalidateQueries({ queryKey: ['therapist', 'availability'] });
  return {
    replace: useMutation({
      mutationFn: (periods) => api('/therapist/availability', { method: 'PUT', body: { periods } }),
      onSuccess: refresh,
    }),
    addAbsence: useMutation({
      mutationFn: (absence) =>
        api('/therapist/availability/absences', { method: 'POST', body: absence }),
      onSuccess: refresh,
    }),
    removeAbsence: useMutation({
      mutationFn: (absenceId) => {
        if (!isId(absenceId)) throw new Error('identifiant invalide');
        return api(`/therapist/availability/absences/${absenceId}`, { method: 'DELETE' });
      },
      onSuccess: refresh,
    }),
  };
}
