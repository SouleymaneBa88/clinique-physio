import { CLINIC } from './clinic.js';

/** « 20261218T143000Z » : l'heure universelle que tous les agendas comprennent. */
function stamp(instant) {
  return new Date(instant)
    .toISOString()
    .replace(/[-:]/g, '')
    .replace(/\.\d{3}/, '');
}

/** Échappe les caractères réservés du format iCalendar. */
function escape(text) {
  return text.replace(/[\\,;]/g, (match) => `\\${match}`).replace(/\n/g, '\\n');
}

/** Fichier .ics d'un rendez-vous, pour l'ajouter à son agenda. */
export function appointmentIcs({ id, start, end, summary, description }) {
  return [
    'BEGIN:VCALENDAR',
    'VERSION:2.0',
    'PRODID:-//Clinique Physio Mont-Royal//Portail//FR',
    'BEGIN:VEVENT',
    `UID:${id}@clinique-physio`,
    `DTSTAMP:${stamp(new Date())}`,
    `DTSTART:${stamp(start)}`,
    `DTEND:${stamp(end)}`,
    `SUMMARY:${escape(summary)}`,
    `DESCRIPTION:${escape(description)}`,
    `LOCATION:${escape(`${CLINIC.street}, ${CLINIC.city}`)}`,
    'END:VEVENT',
    'END:VCALENDAR',
    '',
  ].join('\r\n');
}

/** Télécharge le fichier : le navigateur propose de l'ouvrir dans l'agenda. */
export function downloadIcs(content, name) {
  const url = URL.createObjectURL(new Blob([content], { type: 'text/calendar' }));
  const link = document.createElement('a');
  link.href = url;
  link.download = name;
  link.click();
  URL.revokeObjectURL(url);
}
