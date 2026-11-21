// Inspect a place: the location art with hotspot markers. Clicking a marker shows its
// description in a case-file card; some (opened by leads) hand you evidence. Free.
import { AnimatePresence, motion } from 'framer-motion'
import { useEffect, useState } from 'react'
import { api, ApiError, type GameView } from '../api'
import { cue } from '../audio/sound'
import { MuteToggle, TapeCounter } from '../components/Hud'
import type { Place } from '../components/LocationArt'
import { CoverFrame, SceneBackground } from '../components/SceneBackground'
import { STRINGS } from '../i18n'
import styles from './LocationScene.module.css'

export function LocationScene({
  game,
  locationId,
  onGame,
  onGo,
  onBack,
}: {
  game: GameView
  locationId: string
  onGame: (g: GameView) => void
  onGo: (locationId: string) => void
  onBack: () => void
}) {
  const t = STRINGS[game.lang]
  const loc = game.locations.find((l) => l.id === locationId)!
  const places = game.locations.filter((l) => l.kind === 'scene')
  const [note, setNote] = useState<{ label: string; text: string; locked: boolean } | null>(null)
  const [found, setFound] = useState<string | null>(null)

  useEffect(() => setNote(null), [locationId])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') (note ? setNote(null) : onBack())
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [note, onBack])

  async function inspect(hotspotId: string, label: string) {
    try {
      const r = await api.inspect(game.game_id, loc.id, hotspotId)
      onGame(r.game)
      setNote({ label, text: r.text, locked: r.locked })
      if (r.new_evidence.length) {
        cue('found')
        setFound(r.new_evidence.map((e) => e.name).join(', '))
        window.setTimeout(() => setFound(null), 3800)
      } else if (!r.locked) {
        cue('present')
      }
    } catch (e) {
      setNote({ label, text: e instanceof ApiError ? e.message : String(e), locked: true })
    }
  }

  return (
    <div className={styles.root}>
      <SceneBackground place={loc.id as Place} />

      <header className={styles.top}>
        <nav className={styles.tabs}>
          <button className={styles.back} onClick={onBack}>
            ← {t.interrogate}
          </button>
          {places.map((p) => (
            <button key={p.id} data-on={p.id === loc.id} onClick={() => onGo(p.id)}>
              {p.name}
              {p.hotspots.some((h) => h.status === 'open') && <span className={styles.dot} />}
            </button>
          ))}
        </nav>
        <div className={styles.topRight}>
          <TapeCounter left={game.questions_left} max={game.max_questions} t={t} />
          <MuteToggle t={t} />
        </div>
      </header>

      <CoverFrame className={styles.spots}>
      {loc.hotspots.map((h) => (
        <button
          key={h.id}
          className={styles.hotspot}
          data-status={h.status}
          data-up={h.y > 80}
          style={{ left: `${h.x}%`, top: `${h.y}%` }}
          onClick={() => inspect(h.id, h.label)}
          aria-label={h.label}
        >
          <span className={styles.ring} />
          <span className={styles.label}>
            {h.status === 'locked' ? '🔒 ' : h.status === 'done' ? '✓ ' : ''}
            {h.label}
          </span>
        </button>
      ))}
      </CoverFrame>

      <section className={styles.caption}>
        <h2>{loc.name}</h2>
        <p>{loc.description}</p>
        <small>{t.inspectHint}</small>
      </section>

      <AnimatePresence>
        {note && (
          <motion.aside
            key={note.label + note.text}
            className={styles.note}
            data-locked={note.locked}
            initial={{ opacity: 0, x: 40, rotate: 1.5 }}
            animate={{ opacity: 1, x: 0, rotate: 0 }}
            exit={{ opacity: 0, x: 40 }}
          >
            <button className={styles.close} onClick={() => setNote(null)} aria-label={t.close}>
              ✕
            </button>
            <h3>{note.label}</h3>
            <p>{note.text}</p>
          </motion.aside>
        )}
      </AnimatePresence>

      <AnimatePresence>
        {found && (
          <motion.div className={styles.toast} initial={{ y: -40, opacity: 0, skewX: -12 }} animate={{ y: 0, opacity: 1, skewX: -12 }} exit={{ opacity: 0 }}>
            <span>{t.newEvidence}</span> {found}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}
