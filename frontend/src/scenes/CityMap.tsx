// City map of Port Lumen: incidents as pins. Open cases can be played; other
// incidents open depending on how earlier cases were finished (rules on the server).
import { AnimatePresence, motion } from 'framer-motion'
import { useEffect, useState } from 'react'
import { api, type CampaignView, type Incident, type Lang } from '../api'
import { MuteToggle } from '../components/Hud'
import { STRINGS } from '../i18n'
import styles from './CityMap.module.css'

function MapArt() {
  return (
    <svg viewBox="0 0 1280 720" preserveAspectRatio="none" className={styles.art} aria-hidden="true">
      <defs>
        <pattern id="grid" width="40" height="40" patternUnits="userSpaceOnUse">
          <path d="M40 0H0V40" fill="none" stroke="#2de2e6" strokeOpacity="0.06" />
        </pattern>
        <linearGradient id="sea" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#0b1530" />
          <stop offset="1" stopColor="#060a18" />
        </linearGradient>
      </defs>
      <rect width="1280" height="720" fill="#0b0d17" />
      <rect width="1280" height="720" fill="url(#grid)" />
      {/* the sea in the south-west, with wave lines */}
      <path d="M0 380 C120 400 170 470 260 500 C330 525 380 600 470 640 C560 680 600 720 600 720 L0 720 Z" fill="url(#sea)" />
      <path d="M0 380 C120 400 170 470 260 500 C330 525 380 600 470 640 C560 680 600 720 600 720"
        fill="none" stroke="#2de2e6" strokeOpacity="0.55" strokeWidth="2.5" />
      {[430, 480, 540, 600, 660].map((y, i) => (
        <path key={y} d={`M${10 + i * 20} ${y} q20 -8 40 0 t40 0 t40 0`} fill="none" stroke="#2de2e6" strokeOpacity="0.15" />
      ))}
      {/* harbor piers */}
      {[180, 215, 250].map((x, i) => (
        <rect key={x} x={x} y={470 + i * 14} width="70" height="8" fill="#1b1f3b" stroke="#ffb000" strokeOpacity="0.4"
          transform={`rotate(28 ${x} ${470 + i * 14})`} />
      ))}
      {/* the river Lume */}
      <path d="M1280 140 C1100 170 980 260 900 330 C820 400 760 470 700 560 C660 620 620 690 600 720"
        fill="none" stroke="#0b1530" strokeWidth="26" />
      <path d="M1280 140 C1100 170 980 260 900 330 C820 400 760 470 700 560 C660 620 620 690 600 720"
        fill="none" stroke="#2de2e6" strokeOpacity="0.35" strokeWidth="2" />
      {/* main roads */}
      <path d="M260 0 L620 720 M0 300 L1280 260 M640 0 L560 720 M1280 480 L300 420 M900 0 L1060 720"
        stroke="#e8e9f3" strokeOpacity="0.08" strokeWidth="6" fill="none" />
      {/* districts */}
      {[
        [520, 230, 160, 110, '#ff2e88'], [780, 150, 180, 120, '#2de2e6'], [700, 400, 150, 100, '#ffb000'],
        [1000, 420, 180, 160, '#555a7a'], [420, 540, 160, 90, '#ffb000'], [300, 90, 140, 90, '#2de2e6'],
      ].map(([x, y, w, h, c], i) => (
        <rect key={i} x={x as number} y={y as number} width={w as number} height={h as number}
          fill={c as string} fillOpacity="0.05" stroke={c as string} strokeOpacity="0.25" />
      ))}
      {/* radio tower on the hill */}
      <path d="M330 170 L384 60 L438 170 Z" fill="none" stroke="#2de2e6" strokeOpacity="0.4" />
      <circle cx="384" cy="58" r="4" fill="#ff2e88" />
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
        <div className={styles.rain} />
        {view?.incidents.map((inc, n) => (
          <motion.button
            key={inc.id}
            className={styles.pin}
            data-status={inc.status}
            data-selected={selected?.id === inc.id}
            style={{ left: `${inc.x}%`, top: `${inc.y}%` }}
            onClick={() => setSelected(inc)}
            initial={{ opacity: 0, scale: 0.4 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ delay: 0.1 + n * 0.08 }}
          >
            <span className={styles.marker} />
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
