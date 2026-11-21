// City map of Port Lumen: incidents as pins. Open cases can be played; other
// incidents open depending on how earlier cases were finished (rules on the server).
import { AnimatePresence, motion } from 'framer-motion'
import { useEffect, useState } from 'react'
import { api, type CampaignView, type Incident, type Lang } from '../api'
import { MuteToggle } from '../components/Hud'
import { STRINGS } from '../i18n'
import styles from './CityMap.module.css'

/** Photo pinned next to a playable case on the map. */
const CASE_PHOTO: Record<string, string> = {
  case_01_last_take: '/assets/locations/control_room.jpg',
}

/** Hand-drawn paper street map of Port Lumen, pinned to the detective's cork board. */
function MapArt() {
  const inkSoft = 'rgba(42, 33, 24, 0.35)'
  return (
    <svg viewBox="0 0 1280 720" preserveAspectRatio="none" className={styles.art} aria-hidden="true">
      <defs>
        <pattern id="hatch" width="9" height="9" patternUnits="userSpaceOnUse" patternTransform="rotate(35)">
          <line x1="0" y1="0" x2="0" y2="9" stroke="#3b4a55" strokeOpacity="0.35" strokeWidth="1.4" />
        </pattern>
        <filter id="rough">
          <feTurbulence type="fractalNoise" baseFrequency="0.04" numOctaves="2" seed="3" />
          <feDisplacementMap in="SourceGraphic" scale="5" />
        </filter>
        <radialGradient id="stain" cx="0.5" cy="0.5" r="0.5">
          <stop offset="0.75" stopColor="#7a5230" stopOpacity="0" />
          <stop offset="0.9" stopColor="#7a5230" stopOpacity="0.35" />
          <stop offset="1" stopColor="#7a5230" stopOpacity="0" />
        </radialGradient>
      </defs>
      {/* the sheet of paper, slightly uneven edge */}
      <path filter="url(#rough)" d="M38 34 L1242 26 L1250 690 L30 698 Z" fill="#e4d6b6" />
      <path filter="url(#rough)" d="M38 34 L1242 26 L1250 690 L30 698 Z" fill="none" stroke="rgba(60,40,20,0.35)" strokeWidth="2" />
      {/* the sea in the south-west, hatched in pencil */}
      <g filter="url(#rough)">
        <path d="M34 380 C140 400 180 470 270 500 C340 525 390 600 480 640 C560 675 600 694 610 696 L34 696 Z" fill="url(#hatch)" />
        <path d="M34 380 C140 400 180 470 270 500 C340 525 390 600 480 640 C560 675 600 694 610 696"
          fill="none" stroke="#2a2118" strokeWidth="2.6" />
        {/* harbor piers */}
        {[180, 215, 250].map((x, i) => (
          <rect key={x} x={x} y={470 + i * 14} width="70" height="8" fill="#e4d6b6" stroke="#2a2118" strokeWidth="1.5"
            transform={`rotate(28 ${x} ${470 + i * 14})`} />
        ))}
        {/* the river Lume */}
        <path d="M1246 140 C1100 170 980 260 900 330 C820 400 760 470 700 560 C660 620 620 680 610 696"
          fill="none" stroke="#3b4a55" strokeOpacity="0.3" strokeWidth="22" />
        <path d="M1246 140 C1100 170 980 260 900 330 C820 400 760 470 700 560 C660 620 620 680 610 696"
          fill="none" stroke="#2a2118" strokeWidth="1.6" />
      </g>
      {/* street grid: thin ink, a few avenues heavier */}
      <g stroke={inkSoft} strokeWidth="1.2" fill="none">
        {Array.from({ length: 22 }, (_, i) => (
          <line key={'v' + i} x1={300 + i * 44} y1={40} x2={260 + i * 44} y2={690} />
        ))}
        {Array.from({ length: 13 }, (_, i) => (
          <line key={'h' + i} x1={260} y1={60 + i * 46} x2={1240} y2={50 + i * 46} />
        ))}
      </g>
      <path d="M260 40 L620 690 M40 300 L1240 260 M640 40 L560 690 M1240 480 L300 420 M900 40 L1060 690"
        stroke="#2a2118" strokeOpacity="0.55" strokeWidth="3.5" fill="none" />
      {/* parks and blocks shaded with pencil */}
      {[
        [520, 230, 160, 110], [780, 150, 180, 120], [700, 400, 150, 100], [1000, 420, 180, 160], [300, 90, 140, 90],
      ].map(([x, y, w, h], i) => (
        <rect key={i} x={x} y={y} width={w} height={h} fill="url(#hatch)" opacity="0.45" />
      ))}
      {/* radio tower on the hill */}
      <path d="M330 170 L384 60 L438 170 Z M350 130 L418 130 M360 110 L408 110" fill="none" stroke="#2a2118" strokeWidth="1.6" />
      {/* coffee ring and a pencil compass rose */}
      <circle cx="1120" cy="600" r="58" fill="url(#stain)" />
      <g transform="translate(1150 110)" stroke="#2a2118" strokeWidth="1.4" fill="none">
        <circle r="30" />
        <path d="M0 -44 L7 0 L0 44 L-7 0 Z M-44 0 L0 7 L44 0 L0 -7 Z" />
        <text y="-50" textAnchor="middle" fontFamily="IBM Plex Mono, monospace" fontSize="14" fill="#2a2118" stroke="none">N</text>
      </g>
    </svg>
  )
}

/** Red string from the case to each incident it opened, sagging a little. */
function Strings({ incidents }: { incidents: Incident[] }) {
  const hub = incidents.find((i) => i.case_id && (i.status === 'open' || i.status === 'solved'))
  if (!hub) return null
  const shown = incidents.filter((i) => i !== hub && i.status !== 'locked')
  return (
    <svg viewBox="0 0 100 100" preserveAspectRatio="none" className={styles.strings} aria-hidden="true">
      {shown.map((i) => {
        const mx = (hub.x + i.x) / 2
        const my = (hub.y + i.y) / 2 + 4
        return (
          <path key={i.id} d={`M${hub.x} ${hub.y} Q${mx} ${my} ${i.x} ${i.y}`} fill="none"
            stroke="#a32424" strokeWidth="2.2" vectorEffect="non-scaling-stroke" />
        )
      })}
    </svg>
  )
}

export function CityMap({
  lang,
  onOpenCase,
  onBack,
  previous,
}: {
  lang: Lang
  onOpenCase: (caseId: string) => void
  onBack: () => void
  /** statuses before the last game, to mark what just opened */
  previous: Record<string, string> | null
}) {
  const t = STRINGS[lang]
  const [view, setView] = useState<CampaignView | null>(null)
  const [selected, setSelected] = useState<Incident | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    api.campaign(lang).then((v) => {
      setView(v)
      setSelected(v.incidents.find((i) => i.status === 'open') ?? v.incidents[0])
    }, () => setError('Backend is not reachable (is uvicorn running?)'))
  }, [lang])

  const isNew = (i: Incident) =>
    previous !== null && i.status !== 'locked' && (previous[i.id] === undefined || previous[i.id] === 'locked')

  return (
    <div className={styles.root}>
      <div className={styles.frame}>
        <MapArt />
        {view && <Strings incidents={view.incidents} />}
        {view?.incidents.map((inc, n) => (
          <motion.button
            key={inc.id}
            className={styles.pin}
            data-status={inc.status}
            data-selected={selected?.id === inc.id}
            style={{ left: `${inc.x}%`, top: `${inc.y}%`, x: '-50%', y: -14 }}
            onClick={() => setSelected(inc)}
            initial={{ opacity: 0, scale: 0.4 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ delay: 0.1 + n * 0.08 }}
          >
            <span className={styles.marker} />
            {inc.case_id && CASE_PHOTO[inc.case_id] && inc.status !== 'locked' && (
              <span className={styles.polaroid}>
                <img src={CASE_PHOTO[inc.case_id]} alt="" draggable={false} />
              </span>
            )}
            <span className={styles.pinLabel}>
              {inc.name}
              {isNew(inc) && <b className={styles.newBadge}>{t.newOnMap}</b>}
            </span>
          </motion.button>
        ))}
      </div>

      <header className={styles.top}>
        <button className={styles.back} onClick={onBack}>
          ← ALIBI
        </button>
        <h1>{view?.city ?? ''} · {t.cityMap}</h1>
        <MuteToggle t={t} />
      </header>

      {error && <p className={styles.error}>{error}</p>}

      <AnimatePresence mode="wait">
        {selected && (
          <motion.aside
            key={selected.id}
            className={styles.card}
            data-status={selected.status}
            initial={{ opacity: 0, x: 30, rotate: 1 }}
            animate={{ opacity: 1, x: 0, rotate: 0 }}
            exit={{ opacity: 0, x: 30 }}
          >
            <div className={styles.stamp}>{t.status[selected.status]}</div>
            <p className={styles.district}>{selected.district}</p>
            <h2>{selected.name}</h2>
            {selected.status === 'locked' ? (
              <p className={styles.hint}>🔒 {selected.hint}</p>
            ) : (
              <p className={styles.teaser}>{selected.teaser}</p>
            )}
            {selected.status === 'coming_soon' && <p className={styles.hint}>{t.comingSoon}</p>}
            {selected.case_id && (selected.status === 'open' || selected.status === 'solved') && (
              <button className={styles.cta} onClick={() => onOpenCase(selected.case_id!)} autoFocus>
                {selected.status === 'solved' ? t.replayCase : t.openCase}
              </button>
            )}
          </motion.aside>
        )}
      </AnimatePresence>
    </div>
  )
}
