// Main screen: the suspect large on the left in the interrogation room, VN dialogue box
// at the bottom, suspect switcher and tape counter on top, evidence folder, places and the
// log on the right. Big moments: contradiction (shake + banner) and a suspect breaking.
import { AnimatePresence, motion, useAnimationControls, useReducedMotion } from 'framer-motion'
import { useCallback, useEffect, useRef, useState } from 'react'
import { api, ApiError, type Contradiction, type GameView, type Turn, type TurnResponse } from '../api'
import { music, slotForNerves } from '../audio/music'
import { cue, glitch, hit } from '../audio/sound'
import { ContradictionAlert } from '../components/ContradictionAlert'
import { DialogueBox, type DialogueLine } from '../components/DialogueBox'
import { DialogueLog } from '../components/DialogueLog'
import { EvidenceDrawer } from '../components/EvidenceDrawer'
import { MuteToggle, SuspectSwitcher, TapeCounter } from '../components/Hud'
import { SceneBackground } from '../components/SceneBackground'
import { SuspectSprite } from '../components/SuspectSprite'
import { STRINGS } from '../i18n'
import styles from './Interrogation.module.css'
import { LocationScene } from './LocationScene'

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
  const reduce = useReducedMotion()
  const shake = useAnimationControls()
  const [current, setCurrent] = useState(game.suspects[0].id)
  // last line shown for each suspect, so switching back keeps the conversation context
  const [lines, setLines] = useState<Record<string, DialogueLine>>({})
  const [turns, setTurns] = useState<Turn[]>([])
  const [busy, setBusy] = useState(false)
  const [typing, setTyping] = useState(false)
  const [drawer, setDrawer] = useState(false)
  const [logOpen, setLogOpen] = useState(false)
  const [place, setPlace] = useState<string | null>(null)
  const [toast, setToast] = useState<{ kind: 'evidence' | 'lead'; text: string } | null>(null)
  const [newIds, setNewIds] = useState<string[]>([])
  const [contradiction, setContradiction] = useState<Contradiction | null>(null)
  const [breaking, setBreaking] = useState(false)
  const toastTimer = useRef<number>(0)

  const suspect = game.suspects.find((s) => s.id === current)!
  const canAsk = game.questions_left > 0 && !game.accusation
  const scenes = game.locations.filter((l) => l.kind === 'scene')
  const placesToCheck = scenes.some((l) => l.hotspots.some((h) => h.status === 'open'))
  const line: DialogueLine = lines[current] ?? {
    speaker: suspect.name,
    kind: 'system',
    text: suspect.role,
    pitch: suspect.voice_blip_pitch,
  }

  // the log survives a page reload: load what was already said in this game
  useEffect(() => {
    api.getGame(game.game_id).then((g) => setTurns(g.turns ?? []), () => {})
  }, [game.game_id])

  // music follows the current suspect's nerves
  useEffect(() => {
    if (!place) music.play(slotForNerves(suspect.nerves))
  }, [suspect.nerves, place])

  const setLine = (id: string, l: DialogueLine) => setLines((prev) => ({ ...prev, [id]: l }))

  function showToast(kind: 'evidence' | 'lead', text: string) {
    window.clearTimeout(toastTimer.current)
    setToast({ kind, text })
    toastTimer.current = window.setTimeout(() => setToast(null), kind === 'lead' ? 6000 : 3800)
  }

  function handleTurn(r: TurnResponse, prompt: string, turn: Omit<Turn, 'reply' | 'claims' | 'extra'>) {
    const before = suspect.emotion
    onGame(r.game)
    setLine(current, {
      speaker: suspect.name,
      kind: r.error ? 'system' : 'suspect',
      text: r.reply,
      pitch: suspect.voice_blip_pitch,
      prompt,
    })
    if (!r.error) setTurns((ts) => [...ts, { ...turn, reply: r.reply, claims: [], extra: { contradiction: r.contradiction } }])
    if (r.new_evidence.length) {
      cue('found')
      setNewIds((ids) => [...ids, ...r.new_evidence.map((e) => e.id)])
      showToast('evidence', r.new_evidence.map((e) => e.name).join(', '))
    }
    if (r.new_leads.length) {
      cue('found')
      showToast('lead', r.new_leads.join(' '))
    }
    if (r.contradiction) {
      hit()
      setContradiction(r.contradiction)
      if (!reduce) void shake.start({ x: [0, -14, 12, -8, 6, 0], transition: { duration: 0.2 } })
    }
    if (r.emotion === 'broken' && before !== 'broken') {
      glitch()
      setBreaking(true)
      window.setTimeout(() => setBreaking(false), 1500)
    }
    if (r.questions_left === 0) {
      window.setTimeout(() => setLine(current, { speaker: 'ALIBI', kind: 'system', text: t.noQuestions, pitch: 1 }), 5000)
    }
  }

  function handleError(e: unknown, prompt: string) {
    const msg = e instanceof ApiError ? e.message : String(e)
    setLine(current, { speaker: t.errorPrefix, kind: 'system', text: msg, pitch: 1, prompt })
  }

  async function ask(text: string) {
    setBusy(true)
    try {
      handleTurn(await api.ask(game.game_id, current, text), text, { suspect_id: current, kind: 'ask', player_text: text })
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
      handleTurn(await api.present(game.game_id, current, evidenceId), prompt, {
        suspect_id: current,
        kind: 'present',
        player_text: evidenceId,
      })
    } catch (e) {
      handleError(e, prompt)
    } finally {
      setBusy(false)
    }
  }

  // Keyboard: E evidence, L log, M places (not while typing in the input); Esc closes.
  const onKey = useCallback(
    (e: KeyboardEvent) => {
      if (place || contradiction) return
      const inInput = (e.target as HTMLElement)?.tagName === 'INPUT'
      if (e.key === 'Escape') {
        setDrawer(false)
        setLogOpen(false)
      }
      if (inInput) return
      const k = e.key.toLowerCase()
      if (k === 'e' || k === 'у') {
        e.preventDefault()
        setLogOpen(false)
        setDrawer((d) => !d)
      } else if (k === 'l' || k === 'д') {
        e.preventDefault()
        setDrawer(false)
        setLogOpen((o) => !o)
      } else if ((k === 'm' || k === 'ь') && scenes.length) {
        e.preventDefault()
        setPlace(scenes[0].id)
      }
    },
    [place, contradiction, scenes],
  )
  useEffect(() => {
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onKey])

  return (
    <motion.div className={styles.root} animate={shake}>
      <SceneBackground place="interrogation" />

      <header className={styles.top}>
        <SuspectSwitcher suspects={game.suspects} current={current} onSelect={setCurrent} disabled={busy} t={t} />
        <div className={styles.topRight}>
          <TapeCounter left={game.questions_left} max={game.max_questions} t={t} />
          <MuteToggle t={t} />
        </div>
      </header>

      <motion.div
        className={styles.sprite}
        data-emotion={suspect.emotion}
        data-breaking={breaking}
        animate={breaking && !reduce ? { scale: [1, 1.18, 1.12] } : { scale: 1 }}
        transition={{ duration: 0.6 }}
      >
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
        {(suspect.emotion === 'broken' || breaking) && <div className={styles.glitch} />}
        <AnimatePresence>
          {breaking && (
            <motion.div className={styles.breakTag} initial={{ opacity: 0, scale: 1.6 }} animate={{ opacity: 1, scale: 1 }} exit={{ opacity: 0 }}>
              {t.broken}
            </motion.div>
          )}
        </AnimatePresence>
      </motion.div>

      <div className={styles.sideButtons} data-shift={logOpen}>
        <button className={styles.evidenceBtn} onClick={() => { setLogOpen(false); setDrawer(true) }} disabled={busy}>
          <span className={styles.key}>E</span> {t.evidence}
          {newIds.length > 0 && <span className={styles.dot} />}
        </button>
        <button className={styles.placesBtn} onClick={() => setPlace(scenes[0]?.id ?? null)} disabled={busy || !scenes.length}>
          <span className={styles.key}>M</span> {t.places}
          {placesToCheck && <span className={styles.dot} />}
        </button>
        <button className={styles.logBtn} onClick={() => { setDrawer(false); setLogOpen((o) => !o) }} data-on={logOpen}>
          <span className={styles.key}>L</span> {t.log}
        </button>
        <button className={styles.accuseBtn} data-urgent={!canAsk} onClick={onAccuse} disabled={busy || typing}>
          {t.accuse}
        </button>
      </div>

      <AnimatePresence>
        {toast && (
          <motion.div
            className={styles.toast}
            data-kind={toast.kind}
            initial={{ y: -40, opacity: 0, skewX: -12 }}
            animate={{ y: 0, opacity: 1, skewX: -12 }}
            exit={{ opacity: 0 }}
            onClick={() => toast.kind === 'lead' && scenes.length && setPlace(scenes[0].id)}
          >
            <span>{toast.kind === 'lead' ? t.newLead : t.newEvidence}</span> {toast.text}
          </motion.div>
        )}
      </AnimatePresence>

      <div className={styles.dialogue}>
        <DialogueBox
          line={line}
          busy={busy}
          canAsk={canAsk && !place && !contradiction}
          placeholder={t.askPlaceholder(suspect.name)}
          onSend={ask}
          onTypingChange={setTyping}
          t={t}
        />
      </div>

      <DialogueLog
        open={logOpen}
        turns={turns}
        suspects={game.suspects}
        evidence={game.evidence_found}
        current={current}
        onClose={() => setLogOpen(false)}
        t={t}
      />

      <EvidenceDrawer
        open={drawer}
        items={game.evidence_found}
        leads={game.leads}
        suspectName={suspect.name}
        disabled={busy || !canAsk}
        newIds={newIds}
        onPresent={present}
        onClose={() => setDrawer(false)}
        t={t}
      />

      <AnimatePresence>
        {contradiction && <ContradictionAlert c={contradiction} onDone={() => setContradiction(null)} t={t} />}
      </AnimatePresence>

      {place && (
        <div className={styles.placeLayer}>
          <LocationScene game={game} locationId={place} onGame={onGame} onGo={setPlace} onBack={() => setPlace(null)} />
        </div>
      )}
    </motion.div>
  )
}
