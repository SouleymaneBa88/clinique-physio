// Les heures affichées sont toujours celles de la clinique, où que soit le téléphone.
const timeZone = 'America/Toronto';

export function formatDay(instant: string, language: string): string {
  return new Intl.DateTimeFormat(`${language}-CA`, {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
    year: 'numeric',
    timeZone,
  }).format(new Date(instant));
}

export function formatTime(instant: string, language: string): string {
  return new Intl.DateTimeFormat(`${language}-CA`, {
    hour: 'numeric',
    minute: '2-digit',
    timeZone,
  }).format(new Date(instant));
}

export function formatPrice(cents: number, language: string): string {
  return new Intl.NumberFormat(`${language}-CA`, { style: 'currency', currency: 'CAD' }).format(
    cents / 100,
  );
}
