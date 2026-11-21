// Scene router: title → city map → case file → interrogation (+ places) → accusation
// → verdict → back to the map, where newly opened incidents are marked.
import { useState } from 'react'
import { api, ApiError, type AccusationResult, type GameView, type Lang } from './api'
import { music } from './audio/music'
import { Accusation } from './scenes/Accusation'
import { CityMap } from './scenes/CityMap'
import { Interrogation } from './scenes/Interrogation'
import { Title } from './scenes/Title'

type Scene = 'title' | 'map' | 'intro' | 'game' | 'accusation'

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
  // map statuses before the current case, to highlight what the case opened
  const [before, setBefore] = useState<Record<string, string> | null>(null)
  const [previous, setPrevious] = useState<Record<string, string> | null>(null)

  function chooseLang(l: Lang) {
    setLang(l)
    try {
      localStorage.setItem('alibi.lang', l)
    } catch {
      /* ignore */
    }
  }

  function enterCity() {
    music.start()       // browsers allow audio only after a click
    music.play('calm')
    setScene('map')
  }

  async function openCase(caseId: string) {
    setBusy(true)
    setError('')
    try {
      const map = await api.campaign(lang)
      setBefore(Object.fromEntries(map.incidents.map((i) => [i.id, i.status])))
      setGame(await api.newGame(lang, caseId))
      setResult(null)
      setScene('intro')
    } catch (e) {
      setError(e instanceof ApiError ? `${e.status}: ${e.message}` : 'Backend is not reachable (is uvicorn running?)')
    } finally {
      setBusy(false)
    }
  }

  function backToMap() {
    setPrevious(before)
    setGame(null)
    setResult(null)
    music.play('calm')
    setScene('map')
  }

  if (scene === 'map') {
    return <CityMap lang={lang} previous={previous} onOpenCase={openCase} onBack={() => setScene('title')} />
  }

  if (scene === 'title' || !game) {
    return (
      <Title lang={lang} onLang={chooseLang} game={null} busy={busy} error={error} onOpen={enterCity} onBegin={() => {}} />
    )
  }

  if (scene === 'intro') {
    return (
      <Title lang={lang} onLang={chooseLang} game={game} busy={busy} error={error} onOpen={() => {}} onBegin={() => setScene('game')} />
    )
  }

  if (scene === 'accusation') {
    return (
      <Accusation game={game} result={result} onBack={() => setScene('game')} onDone={setResult} onRestart={backToMap} />
    )
  }

  return <Interrogation game={game} onGame={setGame} onAccuse={() => setScene('accusation')} />
}
