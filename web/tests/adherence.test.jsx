import { render, screen, within } from '@testing-library/react';
import { beforeEach, expect, test } from 'vitest';

import { addDays } from '../src/dates.js';
import i18n from '../src/i18n/index.js';
import AdherenceChart from '../src/pages/therapist/AdherenceChart.jsx';

const START = '2026-11-30';

function weeks(count, done, pains = []) {
  return Array.from({ length: count }, (_, n) => ({
    week: n + 1,
    start: addDays(START, n * 7),
    planned: 8,
    done: done[n] ?? 0,
    pain_average: pains[n] ?? null,
  }));
}

beforeEach(() => i18n.changeLanguage('fr'));

test('compare les séances faites et prévues, semaine par semaine', () => {
  // Le 22 décembre : 4e semaine du programme.
  render(<AdherenceChart weeks={weeks(6, [7, 5, 8, 3], [5, 4.5])} today="2026-12-22" />);

  expect(
    screen.getByText(
      '3 semaines terminées : 20 séances sur 24 prévues (83 %). Cette semaine : 3 sur 8.',
    ),
  ).toBeInTheDocument();
  expect(
    screen.getByRole('img', { name: /Séances faites et prévues, semaine par semaine, sur 6/ }),
  ).toBeInTheDocument();
  expect(
    screen.getByTitle('Semaine 1 : 7 séances sur 8 prévues · douleur moyenne 5 / 10'),
  ).toBeInTheDocument();

  const table = screen.getByRole('table', { name: 'Adhésion' });
  const rows = within(table)
    .getAllByRole('row')
    .map((row) => row.textContent);
  expect(rows[1]).toBe('Semaine 1, du 30 nov. 2026785');
  expect(rows[2]).toBe('Semaine 2, du 7 déc. 2026584,5');
  expect(rows[5]).toBe('Semaine 5, du 28 déc. 2026À venir8—');
});

test('pendant la première semaine, puis avant le début', () => {
  const { rerender } = render(<AdherenceChart weeks={weeks(4, [2])} today="2026-12-02" />);
  expect(
    screen.getByText('Première semaine en cours : 2 séances sur 8 prévues.'),
  ).toBeInTheDocument();

  rerender(<AdherenceChart weeks={weeks(4, [])} today="2026-11-20" />);
  expect(screen.getByText(/Le programme n’a pas encore commencé/)).toBeInTheDocument();
});

test('sur un long programme, la semaine en cours est nommée sans voisin collé', () => {
  const { container } = render(
    <AdherenceChart weeks={weeks(20, [8, 8, 8, 2])} today="2026-12-22" />,
  );

  const labels = [...container.querySelectorAll('.adherence-label')].map((l) => l.textContent);
  expect(labels.filter(Boolean)).toEqual(['S1', 'S4', 'S9', 'S13', 'S17']);
  expect(container.querySelector('.is-current .adherence-label')).toHaveTextContent('S4');
});
