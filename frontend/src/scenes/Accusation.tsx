// Interim accusation + verdict (step 6). Step 7 replaces it with the
// dramatic version and the rewinding-tape reveal.
import { useState } from 'react'
import { api, ApiError, type AccusationResult, type GameView } from '../api'
import { SceneBackground } from '../components/SceneBackground'
import { STRINGS } from '../i18n'

export function Accusation({
  game,
  onBack,
  onDone,
  result,
  onRestart,
}: {
  game: GameView
  onBack: () => void
  onDone: (r: AccusationResult) => void
  result: AccusationResult | null
  onRestart: () => void
}) {
  const t = STRINGS[game.lang]
  const [culprit, setCulprit] = useState(game.suspects[0].id)
  const [motive, setMotive] = useState(game.motives[0].id)
  const [evidence, setEvidence] = useState(game.evidence_found[0]?.id ?? '')
  const [error, setError] = useState('')
  const box = { position: 'relative' as const, zIndex: 2, maxWidth: 760, margin: '60px auto', padding: 32, background: 'rgba(11,13,23,.9)', border: '1px solid var(--magenta)' }

  if (result) {
    return (
      <div style={{ position: 'relative', height: '100%', overflowY: 'auto' }}>
        <SceneBackground dim />
        <div style={box}>
          <h1 style={{ fontFamily: 'var(--font-display)' }}>
            {result.correct ? t.verdictRight : t.verdictWrong} · {t.score} {result.score}
          </h1>
          <p>{result.reveal.summary}</p>
          <ol style={{ fontFamily: 'var(--font-mono)' }}>
            {result.reveal.timeline.map((e) => (
              <li key={e.time + e.event}>
                {e.time} {e.event}
              </li>
            ))}
          </ol>
          <button onClick={onRestart}>{t.playAgain}</button>
        </div>
      </div>
    )
  }

  async function submit() {
    try {
      onDone(await api.accuse(game.game_id, culprit, motive, evidence))
    } catch (e) {
      setError(e instanceof ApiError ? e.message : String(e))
    }
  }

  return (
    <div style={{ position: 'relative', height: '100%' }}>
      <SceneBackground dim />
      <div style={box}>
        <h1 style={{ fontFamily: 'var(--font-display)', color: 'var(--magenta)' }}>{t.accuseTitle}</h1>
        <p>
          {t.culprit}:{' '}
          <select value={culprit} onChange={(e) => setCulprit(e.target.value)}>
            {game.suspects.map((s) => (
              <option key={s.id} value={s.id}>{s.name}</option>
            ))}
          </select>
        </p>
        <p>
          {t.motive}:{' '}
          <select value={motive} onChange={(e) => setMotive(e.target.value)}>
            {game.motives.map((m) => (
              <option key={m.id} value={m.id}>{m.label}</option>
            ))}
          </select>
        </p>
        <p>
          {t.keyEvidence}:{' '}
          <select value={evidence} onChange={(e) => setEvidence(e.target.value)}>
            {game.evidence_found.map((ev) => (
              <option key={ev.id} value={ev.id}>{ev.name}</option>
            ))}
          </select>
        </p>
        {error && <p style={{ color: 'var(--magenta)' }}>{error}</p>}
        <button onClick={submit}>{t.confirmAccuse}</button> <button onClick={onBack}>{t.back}</button>
      </div>
    </div>
  )
}
