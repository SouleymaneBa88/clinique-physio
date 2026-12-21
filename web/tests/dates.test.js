// Défi B-D2 : l'heure affichée est celle de Montréal, quel que soit le fuseau du visiteur.
import { describe, expect, test } from 'vitest';

import { addDays, clinicDay, clinicHour, formatTime } from '../src/dates.js';

describe('heures autour des changements d’heure', () => {
  // L'API rend 10 h à Montréal ; l'instant UTC change avec le décalage du jour.
  test.each([
    ['lundi avant novembre (UTC−4)', '2027-11-01T14:00:00Z'],
    ['lundi après novembre (UTC−5)', '2027-11-08T15:00:00Z'],
    ['lundi après mars (UTC−4)', '2027-03-15T14:00:00Z'],
  ])('%s : 10 h reste 10 h', (_, instant) => {
    expect(formatTime(instant, 'fr')).toBe('10 h 00');
    expect(formatTime(instant, 'en')).toBe('10:00 a.m.');
    expect(clinicHour(instant)).toBe(10);
  });

  test('un rendez-vous de 21 h à Montréal reste sur son jour, même si UTC est le lendemain', () => {
    expect(clinicDay('2027-11-09T02:00:00Z')).toBe('2027-11-08');
  });

  test('ajouter des jours ignore le changement d’heure', () => {
    expect(addDays('2027-11-06', 2)).toBe('2027-11-08');
    expect(addDays('2027-03-13', 2)).toBe('2027-03-15');
  });
});
