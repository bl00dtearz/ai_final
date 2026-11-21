// Case-file folder with the evidence found so far. Click an item to present it
// to the current suspect (costs 1 question).
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion'
import type { Evidence } from '../api'
import type { Strings } from '../i18n'
import styles from './EvidenceDrawer.module.css'

function EvidenceIcon({ kind }: { kind: Evidence['kind'] }) {
  if (kind === 'tape') {
    return (
      <svg viewBox="0 0 80 52" className={styles.icon} aria-hidden="true">
        <rect x="2" y="2" width="76" height="48" rx="5" fill="#1b1f3b" stroke="#ffb000" strokeWidth="2" />
        <rect x="14" y="10" width="52" height="14" rx="2" fill="#ffb000" opacity="0.85" />
        <circle cx="26" cy="35" r="8" fill="none" stroke="#e8e9f3" strokeWidth="2" />
        <circle cx="54" cy="35" r="8" fill="none" stroke="#e8e9f3" strokeWidth="2" />
        <path d="M26 35h28" stroke="#9a9db8" strokeWidth="2" />
      </svg>
    )
  }
  return (
    <svg viewBox="0 0 64 80" className={styles.icon} aria-hidden="true">
      <path d="M4 4h42l14 14v58H4z" fill="#e8e9f3" opacity="0.92" />
      <path d="M46 4v14h14" fill="#9a9db8" />
      {[26, 34, 42, 50, 58].map((y) => (
        <path key={y} d={`M12 ${y}h${y % 16 === 10 ? 30 : 40}`} stroke="#555a7a" strokeWidth="2.5" />
      ))}
      <path d="M14 0v16a5 5 0 0010 0V4" fill="none" stroke="#ffb000" strokeWidth="3" />
    </svg>
  )
}

export function EvidenceDrawer({
  open,
  items,
  leads = [],
  suspectName,
  disabled,
  newIds,
  onPresent,
  onClose,
  t,
}: {
  open: boolean
  items: Evidence[]
  leads?: string[]
  suspectName: string
  disabled: boolean
  newIds: string[]
  onPresent: (id: string) => void
  onClose: () => void
  t: Strings
}) {
  const reduce = useReducedMotion()
  return (
    <AnimatePresence>
      {open && (
        <>
          <motion.div
            className={styles.backdrop}
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
          />
          <motion.aside
            className={styles.folder}
            role="dialog"
            aria-label={t.evidenceTitle}
            initial={reduce ? { opacity: 0 } : { x: '105%', rotate: 2 }}
            animate={reduce ? { opacity: 1 } : { x: 0, rotate: 0 }}
            exit={reduce ? { opacity: 0 } : { x: '105%', rotate: 2 }}
            transition={{ type: 'spring', stiffness: 260, damping: 30 }}
          >
            <div className={styles.tab}>{t.evidenceTitle}</div>
            <button className={styles.close} onClick={onClose} aria-label={t.close}>
              ✕
            </button>
            <p className={styles.tip}>{t.evidenceTip}</p>
            {leads.length > 0 && (
              <div className={styles.leads}>
                <b>{t.leads}</b>
                {leads.map((l) => (
                  <p key={l}>→ {l}</p>
                ))}
              </div>
            )}
            <ul className={styles.list}>
              {items.map((ev, i) => (
                <motion.li
                  key={ev.id}
                  initial={reduce ? false : { opacity: 0, x: 30 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: 0.08 + i * 0.06 }}
                >
                  <button
                    className={styles.item}
                    data-kind={ev.kind}
                    data-new={newIds.includes(ev.id)}
                    onClick={() => onPresent(ev.id)}
                    disabled={disabled}
                  >
                    <EvidenceIcon kind={ev.kind} />
                    <span className={styles.body}>
                      <span className={styles.meta}>
                        {ev.id} · {t.kinds[ev.kind]}
                        {newIds.includes(ev.id) && <b className={styles.badge}>{t.newEvidence}</b>}
                      </span>
                      <span className={styles.name}>{ev.name}</span>
                      <span className={styles.desc}>{ev.description}</span>
                      <span className={styles.present}>{t.presentTo(suspectName)} →</span>
                    </span>
                  </button>
                </motion.li>
              ))}
            </ul>
          </motion.aside>
        </>
      )}
    </AnimatePresence>
  )
}
