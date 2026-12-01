/** QORVEX brand marks: the logo, the animated DNA helix and the molecular motif. */

export function QorvexMark({ size = 34, animated = false }: { size?: number; animated?: boolean }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 48 48"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-label="QORVEX logo"
    >
      <defs>
        <linearGradient id="qorvex-mark-gradient" x1="4" y1="4" x2="44" y2="44" gradientUnits="userSpaceOnUse">
          <stop stopColor="#38BDF8" />
          <stop offset="0.55" stopColor="#2DD4BF" />
          <stop offset="1" stopColor="#A78BFA" />
        </linearGradient>
        <linearGradient id="qorvex-mark-fill" x1="12" y1="12" x2="36" y2="36" gradientUnits="userSpaceOnUse">
          <stop stopColor="#38BDF8" stopOpacity="0.22" />
          <stop offset="1" stopColor="#A78BFA" stopOpacity="0.08" />
        </linearGradient>
      </defs>
      <rect x="1.5" y="1.5" width="45" height="45" rx="11" fill="url(#qorvex-mark-fill)" stroke="url(#qorvex-mark-gradient)" strokeWidth="1.6" />
      {/* Double helix */}
      <path d="M16 11c8 5 8 21 0 26" stroke="url(#qorvex-mark-gradient)" strokeWidth="2.1" strokeLinecap="round" />
      <path d="M32 11c-8 5-8 21 0 26" stroke="url(#qorvex-mark-gradient)" strokeWidth="2.1" strokeLinecap="round" opacity="0.75" />
      {[
        [18.2, 16.5, 29.8, 16.5],
        [15.4, 24, 32.6, 24],
        [18.2, 31.5, 29.8, 31.5],
      ].map(([x1, y1, x2, y2], index) => (
        <line
          key={index}
          x1={x1}
          y1={y1}
          x2={x2}
          y2={y2}
          stroke="#2DD4BF"
          strokeWidth="1.5"
          strokeLinecap="round"
          opacity={0.55}
          className={animated ? 'animate-pulse' : undefined}
          style={animated ? { animationDelay: `${index * 0.3}s` } : undefined}
        />
      ))}
      {[
        [18.2, 16.5],
        [29.8, 16.5],
        [15.4, 24],
        [32.6, 24],
        [18.2, 31.5],
        [29.8, 31.5],
      ].map(([cx, cy], index) => (
        <circle key={index} cx={cx} cy={cy} r="1.85" fill="#38BDF8" opacity={index % 2 ? 0.75 : 1} />
      ))}
    </svg>
  )
}

export function DnaHelixAnimation({ className, opacity = 1 }: { className?: string; opacity?: number }) {
  // A stylised vertical double helix rendered from two phase-shifted sine waves.
  const points = 60
  const height = 520
  const width = 200
  const amplitude = 46
  const left: string[] = []
  const right: string[] = []
  const rungs: { x1: number; y1: number; x2: number; y2: number; t: number }[] = []
  for (let i = 0; i < points; i += 1) {
    const t = i / (points - 1)
    const y = t * height
    const phase = t * Math.PI * 5
    const x1 = width / 2 + Math.sin(phase) * amplitude
    const x2 = width / 2 + Math.sin(phase + Math.PI) * amplitude
    left.push(`${i === 0 ? 'M' : 'L'}${x1.toFixed(1)},${y.toFixed(1)}`)
    right.push(`${i === 0 ? 'M' : 'L'}${x2.toFixed(1)},${y.toFixed(1)}`)
    if (i % 3 === 0) rungs.push({ x1, y1: y, x2, y2: y, t })
  }
  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      className={className}
      style={{ opacity }}
      fill="none"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id="helix-stroke" x1="0" y1="0" x2="0" y2={height} gradientUnits="userSpaceOnUse">
          <stop stopColor="#38BDF8" stopOpacity="0.05" />
          <stop offset="0.35" stopColor="#38BDF8" stopOpacity="0.85" />
          <stop offset="0.7" stopColor="#2DD4BF" stopOpacity="0.8" />
          <stop offset="1" stopColor="#A78BFA" stopOpacity="0.1" />
        </linearGradient>
      </defs>
      <path d={left.join(' ')} stroke="url(#helix-stroke)" strokeWidth="2.4" strokeLinecap="round" />
      <path d={right.join(' ')} stroke="url(#helix-stroke)" strokeWidth="2.4" strokeLinecap="round" opacity="0.7" />
      {rungs.map((rung, index) => (
        <line
          key={index}
          x1={rung.x1}
          y1={rung.y1}
          x2={rung.x2}
          y2={rung.y2}
          stroke="#2DD4BF"
          strokeWidth="1.2"
          opacity={0.16 + 0.34 * (1 - rung.t)}
        />
      ))}
    </svg>
  )
}

export function MoleculeMotif({ className }: { className?: string }) {
  // A hexagonal molecular lattice used as a decorative motif in the hero.
  const size = 46
  const nodes = [
    { x: 30, y: 64 },
    { x: 92, y: 40 },
    { x: 154, y: 64 },
    { x: 92, y: 96 },
  ]
  return (
    <svg viewBox="0 0 190 130" className={className} fill="none" aria-hidden="true">
      <polygon
        points="30,64 92,40 154,64 154,110 92,134 30,110"
        stroke="rgba(56,189,248,0.2)"
        strokeWidth="1"
        fill="rgba(56,189,248,0.03)"
        transform="translate(0,-14)"
      />
      {nodes.map((node, index) => (
        <g key={index}>
          <circle cx={node.x} cy={node.y} r="6.5" fill="rgba(56,189,248,0.09)" stroke="rgba(56,189,248,0.45)" strokeWidth="1.1" />
          <circle cx={node.x} cy={node.y} r="2.3" fill="#38BDF8" opacity="0.9" />
        </g>
      ))}
      {nodes.map((node, index) => {
        const next = nodes[(index + 1) % nodes.length]
        return (
          <line
            key={`edge-${index}`}
            x1={node.x}
            y1={node.y}
            x2={next.x}
            y2={next.y}
            stroke="rgba(45,212,191,0.28)"
            strokeWidth="1.1"
          />
        )
      })}
    </svg>
  )
}

export const BRAND = {
  name: 'QORVEX',
  fullName: 'Quality-aware Open Reading Frame and Variant Exploration Engine',
  tagline: 'Beyond Sequence Translation. Toward Intelligent Molecular Interpretation.',
  category: 'Computational Biology · AI · Molecular Sequence Intelligence',
  github: 'https://github.com/qorvex/QORVEX',
}
