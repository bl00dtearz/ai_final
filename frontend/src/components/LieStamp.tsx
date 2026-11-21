// "Lie!" result: a rubber stamp slams onto the scene. Red "CAUGHT LYING!" when the
// evidence really disproves the suspect's claim, a grey "Proves nothing" when it doesn't.
import { motion, useReducedMotion } from 'framer-motion'
import { useEffect } from 'react'
import type { Strings } from '../i18n'
import styles from './LieStamp.module.css'

export function LieStamp({ correct, onDone, t }: { correct: boolean; onDone: () => void; t: Strings }) {
  const reduce = useReducedMotion()
  useEffect(() => {
    const id = window.setTimeout(onDone, correct ? 1700 : 1300)
    return () => window.clearTimeout(id)
  }, [correct, onDone])
  return (
    <motion.div
      className={styles.root}
      data-correct={correct}
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      onClick={onDone}
    >
      <motion.div
        className={styles.stamp}
        initial={reduce ? { opacity: 0 } : { scale: 3, rotate: -18, opacity: 0 }}
        animate={reduce ? { opacity: 1 } : { scale: 1, rotate: -8, opacity: 1 }}
        transition={{ type: 'spring', stiffness: 520, damping: 22 }}
      >
        {correct ? t.lieCaught : t.lieMissed}
      </motion.div>
    </motion.div>
  )
}
