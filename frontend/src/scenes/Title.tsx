// Title screen: logo, language choice, then the case intro as a typed case file.
import { AnimatePresence, motion } from 'framer-motion'
import type { GameView, Lang } from '../api'
import { SceneBackground } from '../components/SceneBackground'
import { MuteToggle } from '../components/Hud'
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
}: {
  lang: Lang
  onLang: (l: Lang) => void
  game: GameView | null
  busy: boolean
  error: string
  onOpen: () => void
  onBegin: () => void
}) {
  const t = STRINGS[lang]
  return (
    <div className={styles.root}>
      <SceneBackground image="/assets/ui/title.jpg" />
      <div className={styles.corner}>
        <MuteToggle t={t} />
      </div>
      <div className={styles.center} data-intro={game !== null}>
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
              <button className={styles.cta} onClick={onOpen} disabled={busy}>
                {busy ? t.loading : t.enterCity}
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
