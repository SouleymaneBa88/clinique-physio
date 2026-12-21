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
