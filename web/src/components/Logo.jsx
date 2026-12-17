/**
 * Emblème de la clinique : un goniomètre, l'outil qui mesure l'amplitude d'une articulation.
 * `tone="light"` le dessine en blanc et lime pour les fonds foncés.
 */
export function LogoMark({ tone = 'color', className }) {
  const arm = tone === 'light' ? '#ffffff' : '#0b5aa8';
  const accent = tone === 'light' ? 'var(--lime)' : '#1f9e6e';
  const hole = tone === 'light' ? 'var(--green-950)' : '#ffffff';
  return (
    <svg className={className} viewBox="0 0 240 200" aria-hidden="true" focusable="false">
      <path
        d="M145 170 A105 105 0 0 0 98.7 83"
        fill="none"
        stroke={accent}
        strokeWidth="11"
        strokeLinecap="round"
      />
      <path
        d="M40 170 H222 M40 170 L134 29"
        fill="none"
        stroke={arm}
        strokeWidth="26"
        strokeLinecap="round"
      />
      <circle cx="40" cy="170" r="25" fill={accent} />
      <circle cx="40" cy="170" r="10" fill={hole} />
    </svg>
  );
}

export default function Logo({ tone = 'color' }) {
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
