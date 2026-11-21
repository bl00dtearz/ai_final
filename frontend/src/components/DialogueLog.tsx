// Interrogation log: a small panel on the right with everything said in this game,
// so the player can go back and re-read. Filter by suspect; caught contradictions marked.
import { AnimatePresence, motion } from 'framer-motion'
import { useEffect, useRef, useState } from 'react'
import type { Evidence, SuspectView, Turn } from '../api'
import type { Strings } from '../i18n'
import styles from './DialogueLog.module.css'

export function DialogueLog({
  open,
  turns,
  suspects,
  evidence,
  current,
  onClose,
  t,
}: {
  open: boolean
  turns: Turn[]
  suspects: SuspectView[]
  evidence: Evidence[]
  current: string
  onClose: () => void
  t: Strings
}) {
  const [filter, setFilter] = useState<'all' | string>('all')
  const listRef = useRef<HTMLOListElement>(null)
  const name = (id: string) => suspects.find((s) => s.id === id)?.name ?? id
  const shown = filter === 'all' ? turns : turns.filter((x) => x.suspect_id === filter)

  useEffect(() => {
    if (open) listRef.current?.scrollTo({ top: listRef.current.scrollHeight })
  }, [open, shown.length])

  return (
    <AnimatePresence>
      {open && (
        <motion.aside
          className={styles.panel}
          initial={{ x: '105%' }}
          animate={{ x: 0 }}
          exit={{ x: '105%' }}
          transition={{ type: 'spring', stiffness: 300, damping: 32 }}
          aria-label={t.logTitle}
        >
          <header className={styles.head}>
            <span>{t.logTitle}</span>
            <button onClick={onClose} aria-label={t.close}>
              ✕
            </button>
          </header>
          <div className={styles.filters}>
            {[{ id: 'all', name: t.allSuspects }, ...suspects].map((s) => (
              <button key={s.id} data-on={filter === s.id} data-current={s.id === current} onClick={() => setFilter(s.id)}>
                {s.name.split(' ')[0]}
              </button>
            ))}
          </div>
          <ol className={styles.list} ref={listRef}>
            {shown.length === 0 && <li className={styles.empty}>{t.logEmpty}</li>}
            {shown.map((turn, i) => {
              const ev = turn.kind !== 'ask' ? evidence.find((e) => e.id === turn.player_text) : undefined
              const c = turn.extra?.contradiction
              return (
                <li key={i} className={styles.turn} data-caught={!!c}>
                  <div className={styles.who}>{name(turn.suspect_id)}</div>
                  <p className={styles.player}>
                    <b>{t.you}:</b> {ev ? (turn.kind === 'callout' ? t.calledOut(ev.name) : t.presented(ev.name)) : turn.player_text}
                  </p>
                  <p className={styles.reply}>{turn.reply}</p>
                  {c && (
                    <p className={styles.caught}>
                      {t.contradiction} «{c.earlier}» ≠ «{c.now}»
                    </p>
                  )}
                </li>
              )
            })}
          </ol>
        </motion.aside>
      )}
    </AnimatePresence>
  )
}
