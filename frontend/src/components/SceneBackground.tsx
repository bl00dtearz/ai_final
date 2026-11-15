// The studio control room at night: window with rain and a neon sign,
// mixing desk with blinking LEDs, plus rain and CRT scanline overlays.
import styles from './SceneBackground.module.css'

const LEDS = Array.from({ length: 34 }, (_, i) => ({
  x: 40 + i * 35 + (i % 3) * 4,
  y: 600 + (i % 4) * 14,
  color: i % 7 === 0 ? 'var(--magenta)' : i % 3 === 0 ? 'var(--amber)' : 'var(--cyan)',
  delay: (i * 0.37) % 3,
}))

export function SceneBackground({ dim = false }: { dim?: boolean }) {
  return (
    <div className={styles.root} data-dim={dim}>
      <svg className={styles.room} viewBox="0 0 1280 720" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
        <defs>
          <linearGradient id="wall" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="#12152a" />
            <stop offset="1" stopColor="#0b0d17" />
          </linearGradient>
          <linearGradient id="glass" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0" stopColor="#1b1f3b" />
            <stop offset="1" stopColor="#0b0d17" />
          </linearGradient>
          <radialGradient id="neonGlow" cx="0.5" cy="0.5" r="0.5">
            <stop offset="0" stopColor="#ff2e88" stopOpacity="0.35" />
            <stop offset="1" stopColor="#ff2e88" stopOpacity="0" />
          </radialGradient>
        </defs>
        <rect width="1280" height="720" fill="url(#wall)" />
        {/* big window into the rainy street */}
        <rect x="560" y="70" width="640" height="330" fill="url(#glass)" stroke="#1b1f3b" strokeWidth="10" />
        <line x1="880" y1="70" x2="880" y2="400" stroke="#1b1f3b" strokeWidth="8" />
        <ellipse cx="900" cy="200" rx="300" ry="140" fill="url(#neonGlow)" className={styles.neonFlicker} />
        <text x="900" y="215" textAnchor="middle" className={styles.neonSign}>
          LUMEN SOUND
        </text>
        {/* far city lights */}
        {[620, 700, 760, 1010, 1080, 1150].map((x, i) => (
          <rect key={x} x={x} y={300 + (i % 3) * 18} width="6" height="40" fill={i % 2 ? '#2de2e6' : '#ffb000'} opacity="0.25" />
        ))}
        {/* acoustic panels on the left wall */}
        {[0, 1, 2].map((r) =>
          [0, 1, 2, 3].map((c) => (
            <rect key={`${r}-${c}`} x={40 + c * 110} y={80 + r * 110} width="96" height="96" fill="#12152a" stroke="#1b1f3b" strokeWidth="3" />
          )),
        )}
        {/* mixing desk */}
        <path d="M0 560 L1280 520 L1280 720 L0 720 Z" fill="#0d1020" />
        <path d="M0 560 L1280 520" stroke="#2de2e6" strokeOpacity="0.35" strokeWidth="2" />
        {Array.from({ length: 30 }, (_, i) => (
          <rect key={i} x={30 + i * 41} y={640 - i * 1.2} width="5" height="46" rx="2" fill="#1b1f3b" />
        ))}
        {LEDS.map((l, i) => (
          <circle key={i} cx={l.x} cy={l.y - i * 1.1} r="2.6" fill={l.color} className={styles.led} style={{ animationDelay: `${l.delay}s` }} />
        ))}
        {/* tape machine reels on the right */}
        <g transform="translate(1130 470)" opacity="0.7">
          <circle r="38" fill="#12152a" stroke="#9a9db8" strokeWidth="3" />
          <g className={styles.reel}>
            <path d="M0 -30 L6 -6 L-6 -6 Z M26 15 L3 6 L9 -3 Z M-26 15 L-9 -3 L-3 6 Z" fill="#9a9db8" />
          </g>
        </g>
      </svg>
      <div className={styles.rain} />
      <div className={styles.scanlines} />
      <div className={styles.vignette} />
    </div>
  )
}
