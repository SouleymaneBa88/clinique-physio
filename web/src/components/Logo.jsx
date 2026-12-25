/**
 * Emblème de la clinique : un goniomètre, l'outil qui mesure l'amplitude d'une articulation.
 * Tracé repris de la maquette. `tone="light"` le dessine en blanc pour les fonds foncés,
 * `tone="dark"` en vert foncé pour les fonds clairs.
 */
export function LogoMark({ tone = 'light', className }) {
  const ink = tone === 'light' ? '#ffffff' : 'var(--ink)';
  const hole = tone === 'light' ? 'var(--green-950)' : 'var(--lime)';
  return (
    <svg className={className} viewBox="0 0 100 100" aria-hidden="true" focusable="false">
      <path
        d="M59 76 A38 38 0 0 0 41.14 43.77"
        fill="none"
        stroke={ink}
        strokeWidth="5"
        strokeLinecap="round"
      />
      <path
        d="M53.85 23.42 L21 76 L85 76"
        fill="none"
        stroke={ink}
        strokeWidth="11"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <circle cx="21" cy="76" r="10" fill={ink} />
      <circle cx="21" cy="76" r="4" fill={hole} />
    </svg>
  );
}

/**
 * Le logo complet : emblème et nom de la clinique ; `tone` « light » (blanc) pour les fonds foncés.
 */
export default function Logo({ tone = 'light' }) {
  return (
    <span className={`logo logo-${tone}`}>
      <LogoMark tone={tone} className="logo-mark" />
      <span className="logo-text">
        <span className="logo-name">Clinique Physio</span>
        <span className="logo-place">Mont-Royal</span>
      </span>
    </span>
  );
}
