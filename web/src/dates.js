// Les heures affichées sont toujours celles de la clinique, où que soit le visiteur.
const TIMEZONE = 'America/Toronto';

const locale = (language) => `${language}-CA`;

/** Date du jour à la clinique, au format AAAA-MM-JJ. */
export function clinicToday(now = new Date()) {
  return new Intl.DateTimeFormat('en-CA', { timeZone: TIMEZONE }).format(now);
}

/** Ajoute des jours à une date AAAA-MM-JJ. Calcul en UTC : aucun changement d'heure n'intervient. */
export function addDays(day, count) {
  const date = new Date(`${day}T00:00:00Z`);
  date.setUTCDate(date.getUTCDate() + count);
  return date.toISOString().slice(0, 10);
}

export function formatDay(day, language) {
  return new Intl.DateTimeFormat(locale(language), {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
    timeZone: 'UTC',
  }).format(new Date(`${day}T00:00:00Z`));
}

export function formatTime(instant, language) {
  return new Intl.DateTimeFormat(locale(language), {
    hour: 'numeric',
    minute: '2-digit',
    timeZone: TIMEZONE,
  }).format(new Date(instant));
}

/** Jour de la clinique auquel appartient un instant renvoyé par l'API. */
export function clinicDay(instant) {
  return clinicToday(new Date(instant));
}

export function formatPrice(cents, language) {
  return new Intl.NumberFormat(locale(language), { style: 'currency', currency: 'CAD' }).format(
    cents / 100,
  );
}
