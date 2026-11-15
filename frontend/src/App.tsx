// Minimal, unstyled UI (checkpoint safety net, plan step 5b).
// It proves the full loop works end to end; the styled scenes replace it later.
import { useState, type FormEvent } from 'react'
import { api, ApiError, type AccusationResult, type GameView } from './api'

interface Line {
  who: 'player' | 'suspect' | 'system'
  suspectId: string
  text: string
}

export default function App() {
  const [game, setGame] = useState<GameView | null>(null)
  const [current, setCurrent] = useState('')
  const [lines, setLines] = useState<Line[]>([])
  const [question, setQuestion] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [accusing, setAccusing] = useState(false)
  const [result, setResult] = useState<AccusationResult | null>(null)

  async function run<T>(fn: () => Promise<T>): Promise<T | undefined> {
    setBusy(true)
    setError('')
    try {
      return await fn()
    } catch (e) {
      setError(e instanceof ApiError ? `${e.status}: ${e.message}` : String(e))
    } finally {
      setBusy(false)
    }
  }

  async function start() {
    const g = await run(() => api.newGame())
    if (!g) return
    setGame(g)
    setCurrent(g.suspects[0].id)
    setLines([])
    setResult(null)
    setAccusing(false)
  }

  function addLines(...ls: Line[]) {
    setLines((prev) => [...prev, ...ls])
  }

  async function ask(e: FormEvent) {
    e.preventDefault()
    if (!game || !question.trim()) return
    const text = question.trim()
    const r = await run(() => api.ask(game.game_id, current, text))
    if (!r) return
    setQuestion('')
    setGame(r.game)
    addLines({ who: 'player', suspectId: current, text }, { who: 'suspect', suspectId: current, text: r.reply })
    for (const ev of r.new_evidence) addLines({ who: 'system', suspectId: current, text: `New evidence: ${ev.name}` })
  }

  async function present(evidenceId: string) {
    if (!game) return
    const r = await run(() => api.present(game.game_id, current, evidenceId))
    if (!r) return
    const ev = game.evidence_found.find((x) => x.id === evidenceId)
    setGame(r.game)
    addLines(
      { who: 'player', suspectId: current, text: `[presents ${ev?.name ?? evidenceId}]` },
      { who: 'suspect', suspectId: current, text: r.reply },
    )
    for (const e of r.new_evidence) addLines({ who: 'system', suspectId: current, text: `New evidence: ${e.name}` })
  }

  async function accuse(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    if (!game) return
    const f = new FormData(e.currentTarget)
    const r = await run(() =>
      api.accuse(game.game_id, String(f.get('culprit')), String(f.get('motive')), String(f.get('evidence'))),
    )
    if (r) setResult(r)
  }

  if (!game) {
    return (
      <main style={{ padding: 24, fontFamily: 'sans-serif' }}>
        <h1>ALIBI</h1>
        <button onClick={start} disabled={busy}>Start case</button>
        {error && <p style={{ color: 'crimson' }}>{error}</p>}
      </main>
    )
  }

  const name = (id: string) => game.suspects.find((s) => s.id === id)?.name ?? id

  if (result) {
    const rv = result.reveal
    return (
      <main style={{ padding: 24, fontFamily: 'sans-serif', maxWidth: 800 }}>
        <h1>{result.correct ? 'Case solved' : 'Wrong call'}: score {result.score}/100</h1>
        <p>
          Culprit {result.culprit_correct ? '✓' : '✗'} · Motive {result.motive_correct ? '✓' : '✗'} · Evidence{' '}
          {result.evidence_correct ? '✓' : '✗'}
        </p>
        <h2>The truth: {rv.culprit.name}</h2>
        <p>{rv.summary}</p>
        <p>Motive: {rv.motive}</p>
        <p>Key evidence: {rv.key_evidence.join(', ')}</p>
        <ol>
          {rv.timeline.map((t) => (
            <li key={t.time + t.event}>
              <b>{t.time}</b> {t.event}
            </li>
          ))}
        </ol>
        <button onClick={start}>Play again</button>
      </main>
    )
  }

  return (
    <main style={{ padding: 24, fontFamily: 'sans-serif', maxWidth: 900 }}>
      <h1>{game.title}</h1>
      <p>{game.intro}</p>
      <p>
        <b>Questions left: {game.questions_left}/{game.max_questions}</b>
      </p>

      <h2>Suspects</h2>
      {game.suspects.map((s) => (
        <label key={s.id} style={{ marginRight: 16 }}>
          <input type="radio" checked={current === s.id} onChange={() => setCurrent(s.id)} /> {s.name} ({s.role}) –
          nerves {s.nerves}, {s.emotion}
        </label>
      ))}

      <h2>Dialogue with {name(current)}</h2>
      <div style={{ border: '1px solid #999', padding: 8, minHeight: 120 }}>
        {lines
          .filter((l) => l.suspectId === current)
          .map((l, i) => (
            <p key={i} style={{ margin: '4px 0', color: l.who === 'system' ? 'darkorange' : undefined }}>
              <b>{l.who === 'player' ? 'You' : l.who === 'suspect' ? name(l.suspectId) : '★'}:</b> {l.text}
            </p>
          ))}
        {busy && <p><i>{name(current)} is thinking…</i></p>}
      </div>
      <form onSubmit={ask} style={{ marginTop: 8 }}>
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask a question…"
          maxLength={500}
          style={{ width: 500 }}
          disabled={busy || game.questions_left <= 0}
        />
        <button disabled={busy || !question.trim() || game.questions_left <= 0}>Ask</button>
      </form>

      <h2>Evidence</h2>
      <ul>
        {game.evidence_found.map((ev) => (
          <li key={ev.id}>
            <b>{ev.name}</b>: {ev.description}{' '}
            <button onClick={() => present(ev.id)} disabled={busy || game.questions_left <= 0}>
              Present to {name(current)}
            </button>
          </li>
        ))}
      </ul>

      {error && <p style={{ color: 'crimson' }}>{error}</p>}

      <h2>Accusation</h2>
      {!accusing ? (
        <button onClick={() => setAccusing(true)}>Make accusation</button>
      ) : (
        <form onSubmit={accuse}>
          <p>
            Culprit:{' '}
            <select name="culprit">
              {game.suspects.map((s) => (
                <option key={s.id} value={s.id}>{s.name}</option>
              ))}
            </select>
          </p>
          <p>
            Motive:{' '}
            <select name="motive">
              {game.motives.map((m) => (
                <option key={m.id} value={m.id}>{m.label}</option>
              ))}
            </select>
          </p>
          <p>
            Key evidence:{' '}
            <select name="evidence">
              {game.evidence_found.map((ev) => (
                <option key={ev.id} value={ev.id}>{ev.name}</option>
              ))}
            </select>
          </p>
          <button disabled={busy}>Accuse</button> <button type="button" onClick={() => setAccusing(false)}>Cancel</button>
        </form>
      )}
    </main>
  )
}
