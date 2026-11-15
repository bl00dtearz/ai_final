// Main screen: the suspect large on the left, VN dialogue box at the bottom,
// suspect switcher and tape counter on top, evidence folder on the right.
import { AnimatePresence, motion } from 'framer-motion'
import { useCallback, useEffect, useState } from 'react'
import { api, ApiError, type GameView, type TurnResponse } from '../api'
import { cue } from '../audio/sound'
import { DialogueBox, type DialogueLine } from '../components/DialogueBox'
import { EvidenceDrawer } from '../components/EvidenceDrawer'
import { MuteToggle, SuspectSwitcher, TapeCounter } from '../components/Hud'
import { SceneBackground } from '../components/SceneBackground'
import { SuspectSprite } from '../components/SuspectSprite'
import { STRINGS } from '../i18n'
import styles from './Interrogation.module.css'

export function Interrogation({
  game,
  onGame,
  onAccuse,
}: {
  game: GameView
  onGame: (g: GameView) => void
  onAccuse: () => void
}) {
  const t = STRINGS[game.lang]
  const [current, setCurrent] = useState(game.suspects[0].id)
  // last line shown for each suspect, so switching back keeps the conversation context
  const [lines, setLines] = useState<Record<string, DialogueLine>>({})
  const [busy, setBusy] = useState(false)
  const [typing, setTyping] = useState(false)
  const [drawer, setDrawer] = useState(false)
  const [toast, setToast] = useState<string | null>(null)
  const [newIds, setNewIds] = useState<string[]>([])

  const suspect = game.suspects.find((s) => s.id === current)!
  const canAsk = game.questions_left > 0 && !game.accusation
  const line: DialogueLine = lines[current] ?? {
    speaker: suspect.name,
    kind: 'system',
    text: suspect.role,
    pitch: suspect.voice_blip_pitch,
  }

  const setLine = (id: string, l: DialogueLine) => setLines((prev) => ({ ...prev, [id]: l }))

  function handleTurn(r: TurnResponse, prompt: string) {
    onGame(r.game)
    setLine(current, {
      speaker: suspect.name,
      kind: r.error ? 'system' : 'suspect',
      text: r.reply,
      pitch: suspect.voice_blip_pitch,
      prompt,
    })
    if (r.new_evidence.length) {
      cue('found')
      setNewIds((ids) => [...ids, ...r.new_evidence.map((e) => e.id)])
      setToast(r.new_evidence.map((e) => e.name).join(', '))
      window.setTimeout(() => setToast(null), 3800)
    }
    if (r.questions_left === 0) {
      window.setTimeout(
        () => setLine(current, { speaker: 'ALIBI', kind: 'system', text: t.noQuestions, pitch: 1 }),
        5000,
      )
    }
  }

  function handleError(e: unknown, prompt: string) {
    const msg = e instanceof ApiError ? e.message : String(e)
    setLine(current, { speaker: t.errorPrefix, kind: 'system', text: msg, pitch: 1, prompt })
  }

  async function ask(text: string) {
    setBusy(true)
    try {
      handleTurn(await api.ask(game.game_id, current, text), text)
    } catch (e) {
      handleError(e, text)
    } finally {
      setBusy(false)
    }
  }

  async function present(evidenceId: string) {
    const ev = game.evidence_found.find((x) => x.id === evidenceId)
    const prompt = t.presented(ev?.name ?? evidenceId)
    setDrawer(false)
    setNewIds((ids) => ids.filter((x) => x !== evidenceId))
    cue('present')
    setBusy(true)
    try {
      handleTurn(await api.present(game.game_id, current, evidenceId), prompt)
    } catch (e) {
      handleError(e, prompt)
    } finally {
      setBusy(false)
    }
  }

  // Keyboard: E opens/closes evidence (not while typing in the input), Esc closes.
  const onKey = useCallback(
    (e: KeyboardEvent) => {
      const inInput = (e.target as HTMLElement)?.tagName === 'INPUT'
      if (e.key === 'Escape') setDrawer(false)
      if (!inInput && (e.key === 'e' || e.key === 'E' || e.key === 'у' || e.key === 'У')) {
        e.preventDefault()
        setDrawer((d) => !d)
      }
    },
    [],
  )
  useEffect(() => {
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onKey])

  return (
    <div className={styles.root}>
      <SceneBackground />

      <header className={styles.top}>
        <SuspectSwitcher suspects={game.suspects} current={current} onSelect={setCurrent} disabled={busy} t={t} />
        <div className={styles.topRight}>
          <TapeCounter left={game.questions_left} max={game.max_questions} t={t} />
          <MuteToggle t={t} />
        </div>
      </header>

      <div className={styles.sprite} data-emotion={suspect.emotion}>
        <AnimatePresence mode="wait">
          <motion.div
            key={current}
            style={{ width: '100%', height: '100%' }}
            initial={{ opacity: 0, x: -40 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, x: 40 }}
            transition={{ duration: 0.25 }}
          >
            <SuspectSprite id={current} emotion={suspect.emotion} />
          </motion.div>
        </AnimatePresence>
      </div>

      <div className={styles.sideButtons}>
        <button className={styles.evidenceBtn} onClick={() => setDrawer(true)} disabled={busy}>
          <span className={styles.key}>E</span> {t.evidence}
          {newIds.length > 0 && <span className={styles.dot} />}
        </button>
        <button className={styles.accuseBtn} data-urgent={!canAsk} onClick={onAccuse} disabled={busy || typing}>
          {t.accuse}
        </button>
      </div>

      <AnimatePresence>
        {toast && (
          <motion.div
            className={styles.toast}
            initial={{ y: -40, opacity: 0, skewX: -12 }}
            animate={{ y: 0, opacity: 1, skewX: -12 }}
            exit={{ opacity: 0 }}
          >
            <span>{t.newEvidence}</span> {toast}
          </motion.div>
        )}
      </AnimatePresence>

      <div className={styles.dialogue}>
        <DialogueBox
          line={line}
          busy={busy}
          canAsk={canAsk}
          placeholder={t.askPlaceholder(suspect.name)}
          onSend={ask}
          onTypingChange={setTyping}
          t={t}
        />
      </div>

      <EvidenceDrawer
        open={drawer}
        items={game.evidence_found}
        suspectName={suspect.name}
        disabled={busy || !canAsk}
        newIds={newIds}
        onPresent={present}
        onClose={() => setDrawer(false)}
        t={t}
      />
    </div>
  )
}
