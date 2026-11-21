// Title screen (main menu): logo, language, enter the city / continue the case / settings,
// then the case intro as a typed case file. The background is shown in black and white with
// one red accent (the logo and the main button).
import { AnimatePresence, motion } from 'framer-motion'
import { useEffect, useState } from 'react'
import type { GameView, Lang } from '../api'
import { SceneBackground } from '../components/SceneBackground'
import { MuteToggle } from '../components/Hud'
import { SettingsPanel } from '../components/SettingsPanel'
import { STRINGS } from '../i18n'
import styles from './Title.module.css'

export function Title({
  lang,
  onLang,
  game,
  busy,
  error,
  onOpen,
  onBegin,
  onContinue,
}: {
  /** set when an unfinished case can be resumed */
  onContinue?: () => void
  lang: Lang
  onLang: (l: Lang) => void
  game: GameView | null
  busy: boolean
  error: string
  onOpen: () => void
  onBegin: () => void
}) {
  const t = STRINGS[lang]
  const [settings, setSettings] = useState(false)
  // the main menu picture is optional: use it when it exists, else the precinct lobby
  const [bg, setBg] = useState('/assets/ui/title.jpg')
  useEffect(() => {
    const img = new Image()
    img.onload = () => setBg('/assets/ui/menu.jpg')
    img.src = '/assets/ui/menu.jpg'
  }, [])
  return (
    <div className={styles.root}>
      {/* main menu: the studio street (already black and white with the red sign);
          case file: the detective's board; fallback: the precinct lobby made black and white */}
      <div className={styles.bw} data-mode={game ? 'board' : bg.endsWith('menu.jpg') ? 'menu' : 'fallback'}>
        <SceneBackground image={game ? '/assets/ui/board.jpg' : bg} />
      </div>
      <div className={styles.corner}>
        <button className={styles.gear} onClick={() => setSettings(true)} aria-label={t.settings} title={t.settings}>
          ⚙
        </button>
        <MuteToggle t={t} />
      </div>
      <AnimatePresence>{settings && <SettingsPanel onClose={() => setSettings(false)} t={t} />}</AnimatePresence>
      <div className={styles.center} data-intro={game !== null} data-left={!game && bg.endsWith('menu.jpg')}>
        <motion.h1
          className={styles.logo}
          initial={{ opacity: 0, letterSpacing: '0.6em' }}
          animate={{ opacity: 1, letterSpacing: '0.18em' }}
          transition={{ duration: 1.1, ease: 'easeOut' }}
          data-text="ALIBI"
        >
          ALIBI
        </motion.h1>
        <p className={styles.tagline}>{t.tagline}</p>

        <AnimatePresence mode="wait">
          {!game ? (
            <motion.div
              key="menu"
              className={styles.menu}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -10 }}
            >
              <div className={styles.langRow} role="radiogroup" aria-label={t.language}>
                {(['en', 'ru'] as Lang[]).map((l) => (
                  <button
                    key={l}
                    role="radio"
                    aria-checked={lang === l}
                    className={styles.lang}
                    data-on={lang === l}
                    onClick={() => onLang(l)}
                  >
                    {l === 'en' ? 'English' : 'Русский'}
                  </button>
                ))}
              </div>
              {onContinue && (
                <button className={styles.cta} onClick={onContinue} disabled={busy}>
                  {t.continueCase}
                </button>
              )}
              <button className={onContinue ? styles.secondary : styles.cta} onClick={onOpen} disabled={busy}>
                {busy ? t.loading : t.enterCity}
              </button>
              <button className={styles.textBtn} onClick={() => setSettings(true)}>
                {t.settings}
              </button>
              {error && <p className={styles.error}>{error}</p>}
            </motion.div>
          ) : (
            <motion.div
              key="intro"
              className={styles.caseFile}
              initial={{ opacity: 0, y: 20, rotate: -1 }}
              animate={{ opacity: 1, y: 0, rotate: 0 }}
            >
              <div className={styles.stamp}>{t.caseFile}</div>
              <figure className={styles.victim}>
                <img src="/assets/characters/vale/portrait.webp" alt="" />
                <figcaption>{t.victim}</figcaption>
              </figure>
              <h2 className={styles.caseTitle}>{game.title}</h2>
              <p className={styles.intro}>{game.intro}</p>
              <button className={styles.cta} onClick={onBegin} autoFocus>
                {t.begin}
              </button>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  )
}
