// Mêmes règles que l'API (api/app/schemas/fields.py, auth.py, chat.py) : le navigateur
// refuse d'abord, avec un message clair ; l'API reste juge et vérifie tout de nouveau.
import { clinicToday } from '../dates.js';

export const PASSWORD_MIN = 12;
export const PASSWORD_MAX = 128;
export const NAME_MAX = 100;
export const PHONE_MAX = 30;
export const EMAIL_MAX = 254;
export const QUESTION_MAX = 1000;
const MIN_AGE = 14;
const MAX_AGE = 120;

// Lettres de toutes les langues et leurs accents, espace, apostrophes, tiret et point.
const NAME = /^[\p{L}\p{M} '’.-]+$/u;
// Une adresse simple : pas d'espace, un seul @, un domaine avec un point.
const EMAIL = /^[^\s@]+@[^\s@.]+(\.[^\s@.]+)+$/;
const ISO_DATE = /^\d{4}-\d{2}-\d{2}$/;
// Caractères de contrôle et invisibles, sauf le saut de ligne et la tabulation.
const CONTROL = /[\p{Cc}\p{Cf}\p{Co}\p{Cn}]/u;

/** Code d'erreur de l'adresse courriel (required, email), ou null. */
export function checkEmail(value) {
  const email = value.trim();
  if (!email) return 'required';
  if (email.length > EMAIL_MAX || !EMAIL.test(email)) return 'email';
  return null;
}

/** Code d'erreur d'un nom (required, name), ou null. */
export function checkName(value) {
  const name = value.normalize('NFC').trim();
  if (!name) return 'required';
  if (name.length > NAME_MAX || !NAME.test(name) || !/\p{L}/u.test(name)) return 'name';
  return null;
}

/** Comme l'API : on retire espaces, parenthèses, points et tirets, puis 10 à 15 chiffres. */
export function checkPhone(value) {
  if (!value.trim()) return 'required';
  const digits = value.replace(/[ ().-]/g, '');
  if (value.length > PHONE_MAX || !/^\+?\d{10,15}$/.test(digits)) return 'phone';
  return null;
}

/**
 * Code d'erreur d'une date de naissance : vide, mal formée, inexistante, ou âge hors de 14 à 120
 * ans.
 */
export function checkBirthDate(value, today = clinicToday()) {
  if (!value) return 'required';
  if (!ISO_DATE.test(value)) return 'date';
  const [year, month, day] = value.split('-').map(Number);
  // Le 31 février n'existe pas : Date le reporterait en mars, l'API le refuse.
  const parsed = new Date(Date.UTC(year, month - 1, day));
  if (parsed.getUTCMonth() !== month - 1 || parsed.getUTCDate() !== day) return 'date';
  const [y, m, d] = today.split('-').map(Number);
  const age = y - year - (m < month || (m === month && d < day) ? 1 : 0);
  return age >= MIN_AGE && age <= MAX_AGE ? null : 'date_of_birth';
}

/** La politique de l'API, sauf la liste des mots de passe courants qu'elle seule connaît. */
export function checkNewPassword(value, email = '') {
  if (!value) return 'required';
  if (value.length < PASSWORD_MIN || value.length > PASSWORD_MAX) return 'password';
  const lowered = value.normalize('NFKC').toLowerCase();
  if (new Set(lowered).size < 5) return 'password';
  const name = email.split('@')[0].toLowerCase();
  if (name.length >= 4 && lowered.includes(name)) return 'password_email';
  return null;
}

/** À la connexion, seule la taille est bornée : la politique s'applique au choix. */
export function checkPassword(value) {
  if (!value) return 'required';
  return value.length > 256 ? 'password' : null;
}

/** Code d'erreur d'un code de vérification : six chiffres, espaces permis. */
export function checkCode(value) {
  const code = value.replace(/\s/g, '');
  if (!code) return 'required';
  return /^\d{6}$/.test(code) ? null : 'code';
}

/**
 * Code d'erreur d'une question à l'assistant : vide, trop longue ou avec des caractères de
 * contrôle.
 */
export function checkQuestion(value) {
  const text = value.trim();
  if (!text) return 'required';
  if (text.length > QUESTION_MAX) return 'question';
  // Saut de ligne et tabulation permis, comme dans l'API.
  return CONTROL.test(text.replace(/[\n\t]/g, '')) ? 'question' : null;
}

/** Contact d'urgence : les deux champs, ou aucun. */
export function checkEmergency(values) {
  const name = values.contact_name?.trim() ?? '';
  const phone = values.contact_phone?.trim() ?? '';
  if (!name && !phone) return {};
  const errors = {};
  const nameError = checkName(name);
  const phoneError = checkPhone(phone);
  if (nameError) errors.contact_name = nameError === 'required' ? 'emergency_pair' : nameError;
  if (phoneError) errors.contact_phone = phoneError === 'required' ? 'emergency_pair' : phoneError;
  return errors;
}

/**
 * Applique `rules` ({ champ: (valeur, valeurs) => clé | null }) et renvoie les erreurs,
 * par exemple { email: 'email' }. Une règle peut aussi renvoyer un objet de plusieurs champs.
 */
export function validate(values, rules) {
  const errors = {};
  for (const [name, rule] of Object.entries(rules)) {
    const result = rule(values[name] ?? '', values);
    if (result && typeof result === 'object') Object.assign(errors, result);
    else if (result) errors[name] = result;
  }
  return errors;
}
