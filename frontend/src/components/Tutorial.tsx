// First-time guide: five short cards on top of the interrogation. Shown once per browser.
import { AnimatePresence, motion } from 'framer-motion'
import { useState } from 'react'
import type { Strings } from '../i18n'
import styles from './Tutorial.module.css'

const KEY = 'alibi.tutorialDone'

export function tutorialDone(): boolean {
  try {
    return localStorage.getItem(KEY) === '1'
  } catch {
    return false
  }
}

function markDone() {
  try {
    localStorage.setItem(KEY, '1')
  } catch {
    /* ignore */
  }
}

export function Tutorial({ onClose, t }: { onClose: () => void; t: Strings }) {
  const [step, setStep] = useState(0)
  const steps = t.tutorial
  const last = step === steps.length - 1
  const close = () => {
    markDone()
    onClose()
  }
  return (
    <motion.div className={styles.root} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
      <AnimatePresence mode="wait">
        <motion.div
          key={step}
          className={styles.card}
          role="dialog"
          aria-label={steps[step].title}
          initial={{ opacity: 0, y: 16, rotate: -1.5 }}
          animate={{ opacity: 1, y: 0, rotate: -0.5 }}
          exit={{ opacity: 0, y: -10 }}
        >
          <span className={styles.step}>
            {step + 1} / {steps.length}
          </span>
          <h3>{steps[step].title}</h3>
          <p>{steps[step].text}</p>
          <div className={styles.buttons}>
            <button className={styles.skip} onClick={close}>
              {t.skipTutorial}
            </button>
            <button className={styles.next} onClick={() => (last ? close() : setStep(step + 1))} autoFocus>
              {last ? t.gotIt : t.next}
            </button>
          </div>
        </motion.div>
      </AnimatePresence>
    </motion.div>
  )
}
