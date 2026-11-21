// Settings: text speed and three volumes. Changes apply at once and are remembered.
import { motion } from 'framer-motion'
import { useEffect } from 'react'
import { blip } from '../audio/sound'
import type { Strings } from '../i18n'
import { setSettings, useSettings, type TextSpeed } from '../settings'
import styles from './SettingsPanel.module.css'

const SPEEDS: TextSpeed[] = ['slow', 'normal', 'fast', 'instant']

export function SettingsPanel({ onClose, t }: { onClose: () => void; t: Strings }) {
  const s = useSettings()
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.stopPropagation()
        onClose()
      }
    }
    window.addEventListener('keydown', onKey, true)
    return () => window.removeEventListener('keydown', onKey, true)
  }, [onClose])

  const slider = (label: string, value: number, key: 'music' | 'sfx' | 'ambient') => (
    <label className={styles.row}>
      <span>{label}</span>
      <input
        type="range"
        min={0}
        max={100}
        value={Math.round(value * 100)}
        onChange={(e) => setSettings({ [key]: Number(e.target.value) / 100 })}
        onMouseUp={() => key === 'sfx' && blip(1)}
      />
      <b>{Math.round(value * 100)}</b>
    </label>
  )

  return (
    <motion.div className={styles.backdrop} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onClick={onClose}>
      <motion.div
        className={styles.panel}
        role="dialog"
        aria-label={t.settings}
        initial={{ y: 20, rotate: -1 }}
        animate={{ y: 0, rotate: 0 }}
        onClick={(e) => e.stopPropagation()}
      >
        <button className={styles.close} onClick={onClose} aria-label={t.close}>
          ✕
        </button>
        <h3>{t.settings}</h3>
        <div className={styles.row}>
          <span>{t.textSpeed}</span>
          <div className={styles.speeds} role="radiogroup" aria-label={t.textSpeed}>
            {SPEEDS.map((sp) => (
              <button key={sp} role="radio" aria-checked={s.textSpeed === sp} data-on={s.textSpeed === sp} onClick={() => setSettings({ textSpeed: sp })}>
                {t.speeds[sp]}
              </button>
            ))}
          </div>
        </div>
        {slider(t.musicVolume, s.music, 'music')}
        {slider(t.sfxVolume, s.sfx, 'sfx')}
        {slider(t.ambientVolume, s.ambient, 'ambient')}
      </motion.div>
    </motion.div>
  )
}
