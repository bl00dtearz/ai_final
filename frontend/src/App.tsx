// Scene router: title → interrogation ⇄ accusation → verdict.
import { useState } from 'react'
import { api, ApiError, type AccusationResult, type GameView, type Lang } from './api'
import { Accusation } from './scenes/Accusation'
import { Interrogation } from './scenes/Interrogation'
import { Title } from './scenes/Title'

type Scene = 'title' | 'interrogation' | 'accusation'

function savedLang(): Lang {
  try {
    return localStorage.getItem('alibi.lang') === 'ru' ? 'ru' : 'en'
  } catch {
    return 'en'
  }
}

export default function App() {
  const [scene, setScene] = useState<Scene>('title')
  const [lang, setLang] = useState<Lang>(savedLang)
  const [game, setGame] = useState<GameView | null>(null)
  const [result, setResult] = useState<AccusationResult | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  function chooseLang(l: Lang) {
    setLang(l)
    try {
      localStorage.setItem('alibi.lang', l)
    } catch {
      /* ignore */
    }
  }

  async function openCase() {
    setBusy(true)
    setError('')
    try {
      setGame(await api.newGame(lang))
    } catch (e) {
      setError(e instanceof ApiError ? `${e.status}: ${e.message}` : 'Backend is not reachable (is uvicorn running?)')
    } finally {
      setBusy(false)
    }
  }

  function restart() {
    setGame(null)
    setResult(null)
    setScene('title')
  }

  if (scene === 'title' || !game) {
    return (
      <Title
        lang={lang}
        onLang={chooseLang}
        game={game}
        busy={busy}
        error={error}
        onOpen={openCase}
        onBegin={() => setScene('interrogation')}
      />
    )
  }

  if (scene === 'accusation') {
    return (
      <Accusation
        game={game}
        result={result}
        onBack={() => setScene('interrogation')}
        onDone={setResult}
        onRestart={restart}
      />
    )
  }

  return <Interrogation game={game} onGame={setGame} onAccuse={() => setScene('accusation')} />
}
