/** Formats de dates, d'heures et de prix, toujours à l'heure de la clinique (America/Toronto). */

// Les heures affichées sont toujours celles de la clinique, où que soit le téléphone.
const timeZone = 'America/Toronto';

/** « mardi 12 janvier 2027 » : jour complet d'un instant ISO. */
export function formatDay(instant: string, language: string): string {
  return new Intl.DateTimeFormat(`${language}-CA`, {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
    year: 'numeric',
    timeZone,
  }).format(new Date(instant));
}

/** Heure d'un instant ISO, à l'heure de la clinique. */
export function formatTime(instant: string, language: string): string {
  return new Intl.DateTimeFormat(`${language}-CA`, {
    hour: 'numeric',
    minute: '2-digit',
    timeZone,
  }).format(new Date(instant));
}

/** Cents vers un prix en dollars canadiens. */
export function formatPrice(cents: number, language: string): string {
  return new Intl.NumberFormat(`${language}-CA`, { style: 'currency', currency: 'CAD' }).format(
    cents / 100,
  );
}
