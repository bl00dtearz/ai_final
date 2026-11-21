// "CONTRADICTION!" moment (CLAUDE.md big moments): magenta flash, a slanted banner
// slams in, then the two conflicting lines side by side. The screen shake is done by the
// scene. With prefers-reduced-motion everything simply fades.
import { motion, useReducedMotion } from 'framer-motion'
import { useEffect } from 'react'
import type { Contradiction } from '../api'
import type { Strings } from '../i18n'
import styles from './ContradictionAlert.module.css'

export function ContradictionAlert({ c, onDone, t }: { c: Contradiction; onDone: () => void; t: Strings }) {
  const reduce = useReducedMotion()

  useEffect(() => {
    const timer = window.setTimeout(onDone, 9000)
    const onKey = (e: KeyboardEvent) => {
      if (['Space', 'Enter', 'Escape'].includes(e.code)) {
        e.preventDefault()
        onDone()
      }
    }
    window.addEventListener('keydown', onKey)
    return () => {
      window.clearTimeout(timer)
      window.removeEventListener('keydown', onKey)
    }
  }, [onDone])

  return (
    <motion.div
      className={styles.root}
      onClick={onDone}
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      role="alertdialog"
      aria-label={t.contradiction}
    >
      {!reduce && (
        <motion.div className={styles.flash} initial={{ opacity: 0.85 }} animate={{ opacity: 0 }} transition={{ duration: 0.45 }} />
      )}
      <motion.div
        className={styles.banner}
        initial={reduce ? { opacity: 0 } : { x: '-110%', skewX: -18, scale: 1.3 }}
        animate={reduce ? { opacity: 1 } : { x: 0, skewX: -18, scale: 1 }}
        transition={{ type: 'spring', stiffness: 520, damping: 22 }}
      >
        {t.contradiction}
      </motion.div>
      <div className={styles.lines}>
        <motion.blockquote
          className={styles.earlier}
          initial={{ opacity: 0, y: 24 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: reduce ? 0 : 0.45 }}
        >
          <span className={styles.label}>{t.earlierSaid(c.speaker)}</span>«{c.earlier}»
        </motion.blockquote>
        <motion.span className={styles.vs} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: reduce ? 0 : 0.6 }}>
          ≠
        </motion.span>
        <motion.blockquote
          className={styles.now}
          initial={{ opacity: 0, y: 24 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: reduce ? 0 : 0.7 }}
        >
          <span className={styles.label}>{t.nowSays}</span>«{c.now}»
        </motion.blockquote>
      </div>
      <p className={styles.hint}>{t.continueHint}</p>
    </motion.div>
  )
}
