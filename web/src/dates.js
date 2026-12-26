// Les heures affichées sont toujours celles de la clinique, où que soit le visiteur.
const TIMEZONE = 'America/Toronto';

/** Code de langue des formats Intl (« fr-CA », « en-CA ») : dates et prix à la canadienne. */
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

/** Jour en toutes lettres (« jeudi 18 décembre ») pour une date AAAA-MM-JJ. */
export function formatDay(day, language) {
  return new Intl.DateTimeFormat(locale(language), {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
    timeZone: 'UTC',
  }).format(new Date(`${day}T00:00:00Z`));
}

/** Heure d'un instant, à l'heure de la clinique. */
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

/** Montant en cents affiché en dollars canadiens, selon la langue. */
export function formatPrice(cents, language) {
  return new Intl.NumberFormat(locale(language), { style: 'currency', currency: 'CAD' }).format(
    cents / 100,
  );
}

/** « lun. 21 déc. » : pour les cartes de plages. */
export function formatShortDay(day, language) {
  return new Intl.DateTimeFormat(locale(language), {
    weekday: 'short',
    day: 'numeric',
    month: 'short',
    timeZone: 'UTC',
  }).format(new Date(`${day}T00:00:00Z`));
}

/** « 110 $ » sans décimales quand le montant est rond, comme sur une affiche de prix. */
export function formatAmount(cents, language) {
  return new Intl.NumberFormat(locale(language), {
    style: 'currency',
    currency: 'CAD',
    currencyDisplay: 'narrowSymbol',
    minimumFractionDigits: cents % 100 === 0 ? 0 : 2,
  }).format(cents / 100);
}

/** 0 = dimanche … 6 = samedi, pour une date AAAA-MM-JJ. */
export function weekday(day) {
  return new Date(`${day}T00:00:00Z`).getUTCDay();
}

/** Lundi de la semaine qui contient ce jour. */
export function mondayOf(day) {
  return addDays(day, -((weekday(day) + 6) % 7));
}

/** Heure (0 à 23) à la clinique : sépare le matin de l'après-midi. */
export function clinicHour(instant) {
  return Number(
    new Intl.DateTimeFormat('en-CA', {
      hour: 'numeric',
      hourCycle: 'h23',
      timeZone: TIMEZONE,
    }).format(new Date(instant)),
  );
}

/** Morceaux d'une date pour les tuiles du sélecteur : « lun. » et « 21 ». */
export function dayParts(day, language) {
  const date = new Date(`${day}T00:00:00Z`);
  const part = (options) =>
    new Intl.DateTimeFormat(locale(language), { ...options, timeZone: 'UTC' }).format(date);
  return { weekday: part({ weekday: 'short' }), number: part({ day: 'numeric' }) };
}

/** « vendredi 18 décembre » devient « Vendredi 18 décembre » en tête de phrase. */
export function capitalize(text) {
  return text.charAt(0).toUpperCase() + text.slice(1);
}

/** « 18 déc. 2026 » : pour un historique qui couvre plusieurs années. */
export function formatDate(day, language) {
  return new Intl.DateTimeFormat(locale(language), {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    timeZone: 'UTC',
  }).format(new Date(`${day}T00:00:00Z`));
}

/** Âge en années révolues, à la date du jour de la clinique. */
export function ageOn(birthDate, today = clinicToday()) {
  const [year, month, day] = birthDate.split('-').map(Number);
  const [nowYear, nowMonth, nowDay] = today.split('-').map(Number);
  const birthdayPassed = nowMonth > month || (nowMonth === month && nowDay >= day);
  return nowYear - year - (birthdayPassed ? 0 : 1);
}

/** Décalage de la clinique à cet instant, par exemple « -05:00 » l'hiver et « -04:00 » l'été. */
function clinicOffset(date) {
  const name = new Intl.DateTimeFormat('en-US', { timeZone: TIMEZONE, timeZoneName: 'longOffset' })
    .formatToParts(date)
    .find((part) => part.type === 'timeZoneName').value;
  return name === 'GMT' ? '+00:00' : name.slice(3);
}

/** Décalage « -05:00 » en minutes. */
const offsetMinutes = (offset) => {
  const [hours, minutes] = offset.slice(1).split(':').map(Number);
  return (offset[0] === '-' ? -1 : 1) * (hours * 60 + minutes);
};

/** Date AAAA-MM-JJ et heure HH:MM de la clinique, en instant ISO 8601 avec son décalage. */
export function clinicInstant(day, time) {
  const asUtc = new Date(`${day}T${time}:00Z`).getTime();
  // Le décalage dépend de l'instant lui-même : une seconde estimation suit le changement d'heure.
  const first = clinicOffset(new Date(asUtc));
  const offset = clinicOffset(new Date(asUtc - offsetMinutes(first) * 60_000));
  return `${day}T${time}:00${offset}`;
}

/** Heure HH:MM de la clinique pour un instant. */
export function clinicClock(instant) {
  return new Intl.DateTimeFormat('en-CA', {
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
    timeZone: TIMEZONE,
  }).format(new Date(instant));
}
