// Visual-novel dialogue box: name plate, typewriter text with voice blips,
// and the player's input built into the box (Enter sends, Space skips).
import { AnimatePresence, motion } from 'framer-motion'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { blip } from '../audio/sound'
import { useTypewriter } from '../hooks/useTypewriter'
import type { Strings } from '../i18n'
import styles from './DialogueBox.module.css'

export interface DialogueLine {
  speaker: string
  kind: 'suspect' | 'system' | 'thought'
  text: string
  pitch: number
  /** what the player said/did just before this line (shown above the box) */
  prompt?: string
}

export function DialogueBox({
  line,
  busy,
  canAsk,
  placeholder,
  onSend,
  onTypingChange,
  chips = [],
  onLie,
  t,
}: {
  line: DialogueLine | null
  busy: boolean
  canAsk: boolean
  placeholder: string
  onSend: (text: string) => void
  onTypingChange?: (typing: boolean) => void
  /** quick questions: one click asks them */
  chips?: string[]
  /** "Lie!" on the suspect's last line */
  onLie?: () => void
  t: Strings
}) {
  const text = busy ? '' : (line?.text ?? '')
  const { shown, done, skip } = useTypewriter(text, () => {
    if (line?.kind === 'suspect') blip(line.pitch)
  })
  const [draft, setDraft] = useState('')
  const inputRef = useRef<HTMLInputElement>(null)
  const typing = !busy && !done

  useEffect(() => onTypingChange?.(typing), [typing, onTypingChange])

  // Space (outside the input) or Enter skips the typewriter.
  // The input stays usable, so the player can start typing the next question.
  useEffect(() => {
    if (!typing) return
    const onKey = (e: KeyboardEvent) => {
      const inInput = (e.target as HTMLElement)?.tagName === 'INPUT'
      // inside the input, Enter is handled by the form (skip + send)
      if ((e.code === 'Space' || e.code === 'Enter') && !inInput) {
        e.preventDefault()
        skip()
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [typing, skip])

  // When the line finishes, give focus back to the input.
  useEffect(() => {
    if (!typing && !busy && canAsk) inputRef.current?.focus()
  }, [typing, busy, canAsk])

  function submit(e: FormEvent) {
    e.preventDefault()
    const q = draft.trim()
    if (typing) skip() // the player already typed a question: finish the line and send
    if (!q || busy || !canAsk) return
    onSend(q)
    setDraft('')
  }

  return (
    <div className={styles.wrap}>
      <AnimatePresence mode="wait">
        {line?.prompt && (
          <motion.div
            key={line.prompt}
            className={styles.prompt}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0 }}
          >
            {line.prompt}
          </motion.div>
        )}
      </AnimatePresence>

      {chips.length > 0 && !busy && canAsk && !draft && (
        <div className={styles.chips}>
          {chips.map((c) => (
            <button key={c} className={styles.chip} onClick={() => onSend(c)} type="button">
              {c}
            </button>
          ))}
        </div>
      )}

      <div className={styles.box} data-kind={line?.kind ?? 'suspect'} onClick={() => typing && skip()}>
        {line && <div className={styles.namePlate}>{line.speaker}</div>}
        {onLie && line?.kind === 'suspect' && !busy && canAsk && (
          <button
            type="button"
            className={styles.lie}
            onClick={(e) => {
              e.stopPropagation()
              onLie()
            }}
            title="X"
          >
            {t.lie}
          </button>
        )}

        <p className={styles.text} aria-live="polite">
          {busy ? (
            <span className={styles.thinking}>
              {t.thinking}
              <span>.</span>
              <span>.</span>
              <span>.</span>
            </span>
          ) : (
            <>
              {shown}
              {typing && <span className={styles.caret}>▌</span>}
            </>
          )}
        </p>

        <form className={styles.inputRow} onSubmit={submit}>
          <span className={styles.chevron}>›</span>
          <input
            ref={inputRef}
            className={styles.input}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            placeholder={placeholder}
            maxLength={500}
            disabled={busy || !canAsk}
            aria-label={placeholder}
          />
          <button className={styles.send} disabled={busy || !canAsk || !draft.trim()}>
            {t.send}
          </button>
        </form>
        <div className={styles.hints}>
          <span>{t.sendHint}</span>
          <span>{t.skipHint}</span>
          <span>E: {t.evidence}</span>
          <span>X: {t.lie}</span>
          <span>B: {t.board}</span>
          <span>T: {t.think}</span>
        </div>
      </div>
    </div>
  )
}
