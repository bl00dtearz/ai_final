// Top-of-screen HUD: suspect portraits with nerves bars, the tape counter
// (20 questions as cassette ticks) and the always-visible mute toggle.
import { motion } from 'framer-motion'
import { useState } from 'react'
import type { SuspectView } from '../api'
import { isMuted, setMuted } from '../audio/sound'
import type { Strings } from '../i18n'
import styles from './Hud.module.css'
import { SuspectFace } from './SuspectSprite'

export function SuspectSwitcher({
  suspects,
  current,
  onSelect,
  disabled,
  t,
}: {
  suspects: SuspectView[]
  current: string
  onSelect: (id: string) => void
  disabled: boolean
  t: Strings
}) {
  return (
    <nav className={styles.switcher}>
      {suspects.map((s) => (
        <button
          key={s.id}
          className={styles.portrait}
          data-active={s.id === current}
          data-emotion={s.emotion}
          onClick={() => onSelect(s.id)}
          disabled={disabled}
          title={s.name}
        >
          <span className={styles.face}>
            <SuspectFace id={s.id} emotion={s.emotion} />
          </span>
          <span className={styles.portraitName}>{s.name}</span>
          <span className={styles.nervesTrack} aria-label={`${t.nerves} ${s.nerves}`}>
            <motion.span
              className={styles.nervesFill}
              animate={{ width: `${s.nerves}%` }}
              transition={{ type: 'spring', stiffness: 120, damping: 18 }}
            />
          </span>
        </button>
      ))}
    </nav>
  )
}

export function TapeCounter({ left, max, t }: { left: number; max: number; t: Strings }) {
  const used = max - left
  return (
    <div className={styles.tape} aria-label={`${left} ${t.questionsLeft}`} title={`${left} ${t.questionsLeft}`}>
      <span className={styles.reelIcon} data-low={left <= 5} />
      <span className={styles.ticks}>
        {Array.from({ length: max }, (_, i) => (
          <motion.span
            key={i}
            className={styles.tick}
            data-used={i < used}
            data-low={left <= 5}
            animate={i === used - 1 ? { scaleY: [1.8, 1] } : {}}
            transition={{ duration: 0.3 }}
          />
        ))}
      </span>
      <span className={styles.tapeLabel}>
        {String(left).padStart(2, '0')} <small>{t.questionsLeft}</small>
      </span>
      <span className={styles.reelIcon} data-low={left <= 5} />
    </div>
  )
}

export function MuteToggle({ t }: { t: Strings }) {
  const [muted, set] = useState(isMuted())
  return (
    <button
      className={styles.mute}
      onClick={() => {
        setMuted(!muted)
        set(!muted)
      }}
      aria-pressed={muted}
      title={muted ? t.unmute : t.mute}
    >
      <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true">
        <path d="M4 9h4l5-4v14l-5-4H4z" fill="currentColor" />
        {muted ? (
          <path d="M16 9l5 6M21 9l-5 6" stroke="currentColor" strokeWidth="2" />
        ) : (
          <path d="M16 8.5a5 5 0 010 7M18.5 6a8.5 8.5 0 010 12" stroke="currentColor" strokeWidth="2" fill="none" />
        )}
      </svg>
    </button>
  )
}
