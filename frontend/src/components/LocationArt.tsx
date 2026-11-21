// Hand-made SVG scenes for the five locations of Case 1 (1280×720, palette only).
// Objects sit where the hotspots of the case file point (x/y in percent).
import styles from './SceneBackground.module.css'

export type Place = 'interrogation' | 'control_room' | 'vale_office' | 'tape_archive' | 'front_desk'

const Defs = () => (
  <defs>
    <linearGradient id="wall" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stopColor="#12152a" />
      <stop offset="1" stopColor="#0b0d17" />
    </linearGradient>
    <linearGradient id="floor" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stopColor="#0d1020" />
      <stop offset="1" stopColor="#07080f" />
    </linearGradient>
    <linearGradient id="glass" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stopColor="#1b1f3b" />
      <stop offset="1" stopColor="#0b0d17" />
    </linearGradient>
    <radialGradient id="lamp" cx="0.5" cy="0" r="1">
      <stop offset="0" stopColor="#e8e9f3" stopOpacity="0.28" />
      <stop offset="1" stopColor="#e8e9f3" stopOpacity="0" />
    </radialGradient>
    <radialGradient id="amberGlow" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0" stopColor="#ffb000" stopOpacity="0.35" />
      <stop offset="1" stopColor="#ffb000" stopOpacity="0" />
    </radialGradient>
    <radialGradient id="neonGlow" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0" stopColor="#ff2e88" stopOpacity="0.35" />
      <stop offset="1" stopColor="#ff2e88" stopOpacity="0" />
    </radialGradient>
  </defs>
)

function Room({ floorY = 520 }: { floorY?: number }) {
  return (
    <>
      <rect width="1280" height="720" fill="url(#wall)" />
      <rect y={floorY} width="1280" height={720 - floorY} fill="url(#floor)" />
      <line x1="0" y1={floorY} x2="1280" y2={floorY} stroke="#1b1f3b" strokeWidth="3" />
    </>
  )
}

function RainWindow({ x, y, w, h, sign }: { x: number; y: number; w: number; h: number; sign?: string }) {
  return (
    <g>
      <rect x={x} y={y} width={w} height={h} fill="url(#glass)" stroke="#1b1f3b" strokeWidth="10" />
      <line x1={x + w / 2} y1={y} x2={x + w / 2} y2={y + h} stroke="#1b1f3b" strokeWidth="6" />
      {[0.15, 0.3, 0.62, 0.8].map((f, i) => (
        <rect key={f} x={x + w * f} y={y + h * 0.6 + (i % 2) * 14} width="5" height={h * 0.3}
          fill={i % 2 ? '#2de2e6' : '#ffb000'} opacity="0.22" />
      ))}
      {sign && (
        <>
          <ellipse cx={x + w / 2} cy={y + h * 0.42} rx={w * 0.45} ry={h * 0.4} fill="url(#neonGlow)" className={styles.neonFlicker} />
          <text x={x + w / 2} y={y + h * 0.47} textAnchor="middle" className={styles.neonSign} style={{ fontSize: Math.min(64, w / 7) }}>
            {sign}
          </text>
        </>
      )}
    </g>
  )
}

function Reel({ cx, cy, r, spin = true }: { cx: number; cy: number; r: number; spin?: boolean }) {
  return (
    <g transform={`translate(${cx} ${cy})`}>
      <circle r={r} fill="#12152a" stroke="#9a9db8" strokeWidth="3" />
      <g className={spin ? styles.reel : undefined}>
        <path d={`M0 ${-r * 0.8} L${r * 0.16} ${-r * 0.16} L${-r * 0.16} ${-r * 0.16} Z M${r * 0.7} ${r * 0.4} L${r * 0.08} ${r * 0.16} L${r * 0.24} ${-r * 0.08} Z M${-r * 0.7} ${r * 0.4} L${-r * 0.24} ${-r * 0.08} L${-r * 0.08} ${r * 0.16} Z`} fill="#9a9db8" />
      </g>
    </g>
  )
}

const LEDS = Array.from({ length: 26 }, (_, i) => ({
  x: 320 + i * 18, y: 420 + (i % 3) * 10,
  c: i % 7 === 0 ? '#ff2e88' : i % 3 === 0 ? '#ffb000' : '#2de2e6', d: (i * 0.37) % 3,
}))

function Interrogation() {
  return (
    <>
      <Room floorY={560} />
      {/* blinds shadow */}
      {Array.from({ length: 9 }, (_, i) => (
        <rect key={i} x="0" y={60 + i * 44} width="1280" height="14" fill="#05060c" opacity="0.35" />
      ))}
      {/* case board */}
      <rect x="150" y="160" width="270" height="240" fill="#1a160f" stroke="#ffb000" strokeOpacity="0.4" strokeWidth="3" />
      {[[175, 185], [295, 190], [185, 300], [320, 300], [245, 245]].map(([x, y], i) => (
        <rect key={i} x={x} y={y} width="70" height="80" fill="#e8e9f3" opacity={i === 4 ? 0.9 : 0.55} transform={`rotate(${(i % 2 ? 3 : -4)} ${x} ${y})`} />
      ))}
      <path d="M210 225 L280 285 L355 230 M280 285 L220 340 M280 285 L355 340" stroke="#ff2e88" strokeWidth="2" fill="none" />
      {/* one-way mirror */}
      <rect x="820" y="130" width="320" height="230" fill="url(#glass)" stroke="#555a7a" strokeWidth="8" />
      <path d="M850 330 L960 160 M900 340 L1010 170" stroke="#e8e9f3" strokeOpacity="0.07" strokeWidth="18" />
      <text x="980" y="110" textAnchor="middle" className={styles.neonSign} style={{ fontSize: 26, letterSpacing: 6, stroke: '#2de2e6' }}>
        3RD PRECINCT
      </text>
      {/* lamp and table */}
      <line x1="640" y1="0" x2="640" y2="140" stroke="#555a7a" strokeWidth="3" />
      <path d="M600 140 L680 140 L700 170 L580 170 Z" fill="#1b1f3b" stroke="#9a9db8" strokeWidth="2" />
      <path d="M585 170 L695 170 L980 720 L300 720 Z" fill="url(#lamp)" />
      <path d="M380 560 L900 560 L960 620 L320 620 Z" fill="#12152a" stroke="#555a7a" strokeWidth="2" />
      <rect x="350" y="620" width="16" height="100" fill="#12152a" />
      <rect x="914" y="620" width="16" height="100" fill="#12152a" />
    </>
  )
}

function ControlRoom() {
  return (
    <>
      <Room floorY={500} />
      <RainWindow x={840} y={70} w={390} h={260} sign="LUMEN SOUND" />
      {/* acoustic panels */}
      {[0, 1].map((r) => [0, 1, 2].map((c) => (
        <rect key={`${r}${c}`} x={40 + c * 110} y={90 + r * 110} width="96" height="96" fill="#12152a" stroke="#1b1f3b" strokeWidth="3" />
      )))}
      {/* gold record plaque (the weapon was taken from here) */}
      <rect x="650" y="150" width="110" height="140" fill="#12152a" stroke="#ffb000" strokeWidth="3" />
      <circle cx="705" cy="210" r="38" fill="#ffb000" opacity="0.85" />
      <circle cx="705" cy="210" r="8" fill="#12152a" />
      <circle cx="705" cy="216" r="60" fill="url(#amberGlow)" />
      {/* mixing desk */}
      <path d="M290 390 L800 390 L840 470 L250 470 Z" fill="#0d1020" stroke="#2de2e6" strokeOpacity="0.35" strokeWidth="2" />
      {Array.from({ length: 22 }, (_, i) => (
        <rect key={i} x={300 + i * 22} y="440" width="5" height="22" rx="2" fill="#1b1f3b" />
      ))}
      {LEDS.map((l, i) => (
        <circle key={i} cx={l.x} cy={l.y} r="2.6" fill={l.c} className={styles.led} style={{ animationDelay: `${l.d}s` }} />
      ))}
      {/* chalk outline */}
      <path d="M300 560 q20 -30 60 -20 q30 -25 60 0 l40 10 q20 10 0 25 l-50 5 q-10 30 -40 25 q-30 10 -45 -15 q-40 -5 -25 -30 Z"
        fill="none" stroke="#e8e9f3" strokeOpacity="0.75" strokeWidth="3" strokeDasharray="10 6" />
      {/* tape machine */}
      <rect x="960" y="250" width="140" height="230" fill="#12152a" stroke="#9a9db8" strokeWidth="3" />
      <Reel cx={995} cy={305} r={26} />
      <Reel cx={1065} cy={305} r={26} />
      <rect x="980" y="360" width="100" height="10" fill="#2de2e6" opacity="0.5" />
      <circle cx="1030" cy="420" r="6" fill="#ff2e88" className={styles.led} />
    </>
  )
}

function ValeOffice() {
  return (
    <>
      <Room floorY={560} />
      <RainWindow x={60} y={90} w={240} h={230} />
      {/* wall of gold records, one empty hook */}
      {Array.from({ length: 12 }, (_, i) => {
        const x = 900 + (i % 4) * 62
        const y = 100 + Math.floor(i / 4) * 70
        return i === 6 ? (
          <g key={i}>
            <line x1={x} y1={y - 26} x2={x} y2={y - 18} stroke="#9a9db8" strokeWidth="3" />
            <rect x={x - 24} y={y - 18} width="48" height="56" fill="none" stroke="#555a7a" strokeDasharray="4 4" />
          </g>
        ) : (
          <g key={i}>
            <rect x={x - 24} y={y - 18} width="48" height="56" fill="#12152a" stroke="#ffb000" strokeOpacity="0.6" />
            <circle cx={x} cy={y + 8} r="16" fill="#ffb000" opacity="0.75" />
          </g>
        )
      })}
      {/* desk lamp glow */}
      <circle cx="380" cy="320" r="140" fill="url(#amberGlow)" />
      <path d="M360 330 L400 330 L390 300 L370 300 Z" fill="#ffb000" opacity="0.8" />
      {/* desk */}
      <path d="M300 340 L880 340 L900 390 L280 390 Z" fill="#2a2216" stroke="#ffb000" strokeOpacity="0.35" strokeWidth="2" />
      <rect x="300" y="390" width="580" height="170" fill="#1a160f" stroke="#ffb000" strokeOpacity="0.25" />
      {/* papers */}
      <rect x="420" y="352" width="90" height="30" fill="#e8e9f3" opacity="0.85" transform="rotate(-4 465 367)" />
      <rect x="440" y="348" width="90" height="30" fill="#e8e9f3" opacity="0.6" transform="rotate(6 485 363)" />
      {/* the drawer */}
      <rect x="690" y="450" width="120" height="50" fill="#12152a" stroke="#ffb000" strokeWidth="2" />
      <circle cx="750" cy="475" r="5" fill="#ffb000" />
    </>
  )
}

function TapeArchive() {
  return (
    <>
      <Room floorY={540} />
      {/* shelves of reels */}
      {[0, 1, 2, 3].map((row) => (
        <g key={row}>
          <rect x="380" y={70 + row * 110} width="860" height="8" fill="#1b1f3b" />
          {Array.from({ length: 14 }, (_, i) => (
            <circle key={i} cx={410 + i * 60} cy={46 + row * 110 + 70 - 36} r="24" fill="#12152a"
              stroke={(i + row) % 5 === 0 ? '#ffb000' : '#555a7a'} strokeWidth="3" />
          ))}
        </g>
      ))}
      {/* thin wall (left) with a vent */}
      <rect x="0" y="0" width="360" height="540" fill="#0d1020" />
      <rect x="180" y="220" width="110" height="70" fill="#07080f" stroke="#555a7a" strokeWidth="3" />
      {[232, 246, 260, 274].map((y) => <line key={y} x1="186" y1={y} x2="284" y2={y} stroke="#555a7a" strokeWidth="3" />)}
      {/* bare bulb */}
      <line x1="640" y1="0" x2="640" y2="80" stroke="#555a7a" strokeWidth="2" />
      <circle cx="640" cy="92" r="12" fill="#ffb000" />
      <circle cx="640" cy="92" r="160" fill="url(#amberGlow)" />
      {/* work table, chair, ashtray, open reels */}
      <rect x="420" y="420" width="260" height="16" fill="#1b1f3b" stroke="#9a9db8" strokeWidth="2" />
      <rect x="440" y="436" width="10" height="104" fill="#1b1f3b" />
      <rect x="650" y="436" width="10" height="104" fill="#1b1f3b" />
      <ellipse cx="610" cy="414" rx="24" ry="7" fill="#555a7a" />
      <Reel cx={480} cy={404} r={16} spin={false} />
      <Reel cx={530} cy={404} r={16} spin={false} />
      <path d="M700 380 L760 380 L760 470 M700 380 L700 540 M760 470 L700 470" stroke="#555a7a" strokeWidth="6" fill="none" />
      {/* archive log on a clipboard */}
      <rect x="820" y="270" width="64" height="86" fill="#e8e9f3" opacity="0.85" />
      <rect x="840" y="262" width="24" height="12" fill="#9a9db8" />
    </>
  )
}

function FrontDesk() {
  return (
    <>
      <Room floorY={540} />
      {/* four monitors */}
      {[0, 1, 2, 3].map((i) => {
        const x = 470 + (i % 2) * 180
        const y = 130 + Math.floor(i / 2) * 120
        return (
          <g key={i}>
            <rect x={x} y={y} width="160" height="105" rx="8" fill="#12152a" stroke="#9a9db8" strokeWidth="3" />
            <rect x={x + 10} y={y + 10} width="140" height="85" fill="#2de2e6" opacity="0.18" className={styles.led} style={{ animationDelay: `${i * 0.6}s` }} />
          </g>
        )
      })}
      {/* desk */}
      <path d="M180 430 L960 430 L1000 470 L140 470 Z" fill="#1b1f3b" stroke="#2de2e6" strokeOpacity="0.3" strokeWidth="2" />
      <rect x="160" y="470" width="820" height="70" fill="#12152a" />
      {/* sign-in book and coffee */}
      <rect x="520" y="440" width="110" height="20" fill="#e8e9f3" opacity="0.8" />
      <ellipse cx="384" cy="452" rx="34" ry="8" fill="#555a7a" />
      <rect x="368" y="420" width="32" height="32" rx="4" fill="#e8e9f3" opacity="0.85" />
      <path d="M376 412 q6 -10 0 -18 M390 412 q6 -10 0 -18" stroke="#9a9db8" strokeWidth="2" fill="none" opacity="0.5" />
      {/* loading dock door */}
      <rect x="1000" y="180" width="130" height="360" fill="#0d1020" stroke="#555a7a" strokeWidth="4" />
      <rect x="1100" y="360" width="16" height="6" fill="#9a9db8" />
      <rect x="990" y="140" width="150" height="28" fill="#12152a" stroke="#ff2e88" strokeWidth="2" />
      <text x="1065" y="160" textAnchor="middle" fill="#ff2e88" style={{ fontFamily: 'var(--font-mono)', fontSize: 13, letterSpacing: 2 }}>
        LOADING DOCK
      </text>
    </>
  )
}

export function LocationArt({ place }: { place: Place }) {
  return (
    <svg viewBox="0 0 1280 720" preserveAspectRatio="xMidYMid slice" width="100%" height="100%" aria-hidden="true">
      <Defs />
      {place === 'interrogation' && <Interrogation />}
      {place === 'control_room' && <ControlRoom />}
      {place === 'vale_office' && <ValeOffice />}
      {place === 'tape_archive' && <TapeArchive />}
      {place === 'front_desk' && <FrontDesk />}
    </svg>
  )
}
