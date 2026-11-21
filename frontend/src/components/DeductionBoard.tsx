// Deduction board: everything the detective has found, pinned to a cork board.
// Pick two cards that belong together; the server checks the link against the case file.
// A right link stays as red string with its conclusion; a wrong one is refused (and counted).
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion'
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { api, ApiError, type BoardCard, type GameView } from '../api'
import { ding, paper } from '../audio/sound'
import type { Strings } from '../i18n'
import styles from './DeductionBoard.module.css'

/** Card centre in % of the board area, laid out in rows like pinned notes. */
function layout(n: number) {
  const cols = n <= 8 ? 4 : n <= 15 ? 5 : 6
  const rows = Math.max(1, Math.ceil(n / cols))
  return Array.from({ length: n }, (_, i) => {
    const col = i % cols
    const row = Math.floor(i / cols)
    const jitter = ((i * 37) % 7) - 3 // stable small offsets, so it does not look like a grid
    return {
      x: (100 / cols) * (col + 0.5) + jitter * 0.4,
      y: (100 / rows) * (row + 0.5) + jitter * 0.5,
      rot: jitter * 0.9,
    }
  })
}

export function DeductionBoard({
  open,
  game,
  onGame,
  onPressure,
  onClose,
  t,
}: {
  open: boolean
  game: GameView
  onGame: (g: GameView) => void
  /** a right link: tell the interrogation which suspect felt it */
  onPressure: (suspectId: string, conclusion: string) => void
  onClose: () => void
  t: Strings
}) {
  const reduce = useReducedMotion()
  const { cards, links, total } = game.board
  const pos = useMemo(() => layout(cards.length), [cards.length])
  const index = useMemo(() => Object.fromEntries(cards.map((c, i) => [c.id, i])), [cards])
  const [picked, setPicked] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [refused, setRefused] = useState<[string, string] | null>(null)
  const [note, setNote] = useState<{ ok: boolean; text: string } | null>(null)
  // real pin positions (in % of the board area), measured after layout
  const areaRef = useRef<HTMLDivElement>(null)
  const [pins, setPins] = useState<Record<string, { x: number; y: number }>>({})
  useLayoutEffect(() => {
    if (!open) return
    const measure = () => {
      const area = areaRef.current
      if (!area) return
      const box = area.getBoundingClientRect()
      const out: Record<string, { x: number; y: number }> = {}
      area.querySelectorAll<HTMLElement>('[data-card]').forEach((el) => {
        const pin = el.querySelector<HTMLElement>('[data-pin]')?.getBoundingClientRect()
        if (pin && box.width && box.height) {
          out[el.dataset.card!] = {
            x: ((pin.left + pin.width / 2 - box.left) / box.width) * 100,
            y: ((pin.top + pin.height / 2 - box.top) / box.height) * 100,
          }
        }
      })
      setPins(out)
    }
    const id = window.setTimeout(measure, 450) // after the cards' entry animation
    window.addEventListener('resize', measure)
    return () => {
      window.clearTimeout(id)
      window.removeEventListener('resize', measure)
    }
  }, [open, cards.length])

  useEffect(() => {
    if (!open) {
      setPicked(null)
      setNote(null)
    } else {
      paper()
    }
  }, [open])

  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.stopPropagation()
        if (picked) setPicked(null)
        else onClose()
      }
    }
    window.addEventListener('keydown', onKey, true)
    return () => window.removeEventListener('keydown', onKey, true)
  }, [open, picked, onClose])

  async function pick(card: BoardCard) {
    if (busy) return
    paper()
    if (!picked) {
      setPicked(card.id)
      setNote(null)
      return
    }
    if (picked === card.id) {
      setPicked(null)
      return
    }
    const a = picked
    setBusy(true)
    try {
      const r = await api.deduce(game.game_id, a, card.id)
      onGame(r.game)
      if (r.ok) {
        ding()
        setNote({ ok: true, text: r.text })
        if (r.suspect_id) onPressure(r.suspect_id, r.text)
      } else {
        setRefused([a, card.id])
        setNote({ ok: false, text: r.text || t.boardWrong })
        window.setTimeout(() => setRefused(null), 600)
      }
    } catch (e) {
      setNote({ ok: false, text: e instanceof ApiError ? e.message : String(e) })
    } finally {
      setPicked(null)
      setBusy(false)
    }
  }

  const pin = (id: string) => {
    if (pins[id]) return pins[id]
    const p = pos[index[id]]
    return p ? { x: p.x, y: p.y - 9 } : null
  }

  return (
    <AnimatePresence>
      {open && (
        <motion.div
          className={styles.root}
          role="dialog"
          aria-label={t.boardTitle}
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
        >
          <header className={styles.head}>
            <h2>{t.boardTitle}</h2>
            <span className={styles.count}>{t.boardFound(links.length, total)}</span>
            <p>{t.boardTip}</p>
            <button className={styles.close} onClick={onClose} aria-label={t.close}>
              ✕
            </button>
          </header>

          <div className={styles.area} ref={areaRef}>
            {cards.length === 0 && <p className={styles.empty}>{t.boardEmpty}</p>}

            <svg className={styles.strings} viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
              {links.map((l) => {
                const a = pin(l.cards[0])
                const b = pin(l.cards[1])
                if (!a || !b) return null
                return (
                  <motion.path
                    key={l.id}
                    // arc over the cards between them instead of cutting through them
                    d={`M${a.x} ${a.y} Q${(a.x + b.x) / 2} ${Math.min(a.y, b.y) - 4 - Math.abs(a.x - b.x) * 0.18} ${b.x} ${b.y}`}
                    fill="none"
                    stroke="#a32424"
                    strokeWidth="2.4"
                    vectorEffect="non-scaling-stroke"
                    // fade in: pathLength would turn into dashes with non-scaling-stroke
                    initial={reduce ? false : { opacity: 0 }}
                    animate={{ opacity: 1 }}
                    transition={{ duration: 0.5 }}
                  />
                )
              })}
            </svg>

            {cards.map((c, i) => {
              const p = pos[i]
              const linked = links.some((l) => l.cards.includes(c.id))
              const isRefused = refused?.includes(c.id)
              return (
                <motion.button
                  key={c.id}
                  className={styles.card}
                  data-card={c.id}
                  data-kind={c.kind}
                  data-picked={picked === c.id}
                  data-linked={linked}
                  style={{ left: `${p.x}%`, top: `${p.y}%`, rotate: p.rot, x: '-50%', y: '-50%' }}
                  initial={reduce ? false : { opacity: 0, scale: 0.8 }}
                  animate={isRefused && !reduce ? { opacity: 1, scale: 1, x: ['-50%', '-46%', '-54%', '-50%'] } : { opacity: 1, scale: picked === c.id ? 1.08 : 1 }}
                  transition={{ duration: isRefused ? 0.3 : 0.2, delay: reduce ? 0 : i * 0.02 }}
                  onClick={() => pick(c)}
                  disabled={busy}
                  title={c.text}
                >
                  <span className={styles.pin} data-pin />
                  {c.kind === 'evidence' && (
                    <img className={styles.photo} src={`/assets/evidence/${c.id}.jpg`} alt="" draggable={false} />
                  )}
                  <span className={styles.kind}>{c.kind === 'place' && c.place ? c.place : t.cardKinds[c.kind]}</span>
                  <b className={styles.title}>{c.title}</b>
                  <span className={styles.text}>{c.text}</span>
                </motion.button>
              )
            })}
          </div>

          <footer className={styles.conclusions}>
            <AnimatePresence>
              {note && (
                <motion.div
                  key={note.text}
                  className={styles.note}
                  data-ok={note.ok}
                  initial={{ opacity: 0, y: 20, rotate: -2 }}
                  animate={{ opacity: 1, y: 0, rotate: -1 }}
                  exit={{ opacity: 0 }}
                >
                  {note.ok ? '✓ ' : '✕ '}
                  {note.text}
                </motion.div>
              )}
            </AnimatePresence>
            {links
              .filter((l) => l.conclusion !== note?.text)
              .map((l) => (
                <div key={l.id} className={styles.done}>
                  {l.conclusion}
                </div>
              ))}
          </footer>
        </motion.div>
      )}
    </AnimatePresence>
  )
}
