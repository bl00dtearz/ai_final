// Scene router: title → city map → case file → interrogation (+ places) → accusation
// → verdict → back to the map, where newly opened incidents are marked.
import { useEffect, useState } from 'react'
import { api, ApiError, type AccusationResult, type GameView, type Lang } from './api'
import { music } from './audio/music'
import { setAmbience, uiClick, uiHover } from './audio/sound'
import { Accusation } from './scenes/Accusation'
import { CityMap } from './scenes/CityMap'
import { Interrogation } from './scenes/Interrogation'
import { Title } from './scenes/Title'

type Scene = 'title' | 'map' | 'intro' | 'game' | 'accusation'

const LAST_GAME = 'alibi.lastGame'

function remember(id: string | null) {
  try {
    if (id) localStorage.setItem(LAST_GAME, id)
    else localStorage.removeItem(LAST_GAME)
  } catch {
    /* ignore */
  }
}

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
  // an unfinished case from an earlier visit ("Continue the case")
  const [resumable, setResumable] = useState<GameView | null>(null)

  // Browsers allow sound only after the first click or key press, so music and rain
  // start on the very first one, wherever it is (the language buttons included).
  useEffect(() => {
    const startAudio = () => {
      music.start()
      music.play('calm')
      setAmbience('street')
    }
    window.addEventListener('pointerdown', startAudio, { once: true })
    window.addEventListener('keydown', startAudio, { once: true })
    // one click sound for every button in the game (and a faint tick on hover)
    const enabledButton = (e: Event) => {
      const b = (e.target as HTMLElement | null)?.closest?.('button')
      return b && !b.disabled ? b : null
    }
    let hovered: Element | null = null
    const onDown = (e: PointerEvent) => {
      if (enabledButton(e)) uiClick()
    }
    const onOver = (e: PointerEvent) => {
      const b = enabledButton(e)
      if (b && b !== hovered) uiHover()
      hovered = b
    }
    window.addEventListener('pointerdown', onDown)
    window.addEventListener('pointerover', onOver)
    return () => {
      window.removeEventListener('pointerdown', startAudio)
      window.removeEventListener('keydown', startAudio)
      window.removeEventListener('pointerdown', onDown)
      window.removeEventListener('pointerover', onOver)
    }
  }, [])

  useEffect(() => {
    let id: string | null = null
    try {
      id = localStorage.getItem(LAST_GAME)
    } catch {
      /* ignore */
    }
    if (!id) return
    api.getGame(id).then(
      (g) => (g.accusation ? remember(null) : setResumable(g)),
      () => remember(null),
    )
  }, [])

  function continueCase() {
    if (!resumable) return
    music.start()
    music.play('calm')
    chooseLang(resumable.lang)
    setGame(resumable)
    setResult(null)
    setResumable(null)
    setScene('game')
  }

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
    setAmbience('street')
    setScene('map')
  }

  async function openCase(caseId: string) {
    setBusy(true)
    setError('')
    try {
      const map = await api.campaign(lang)
      setBefore(Object.fromEntries(map.incidents.map((i) => [i.id, i.status])))
      const g = await api.newGame(lang, caseId)
      remember(g.game_id)
      setResumable(null)
      setGame(g)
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
    remember(null)
    music.play('calm')
    setAmbience('street')
    setScene('map')
  }

  if (scene === 'map') {
    return <CityMap lang={lang} previous={previous} onOpenCase={openCase} onBack={() => setScene('title')} />
  }

  if (scene === 'title' || !game) {
    return (
      <Title
        lang={lang}
        onLang={chooseLang}
        game={null}
        busy={busy}
        error={error}
        onOpen={enterCity}
        onBegin={() => {}}
        onContinue={resumable ? continueCase : undefined}
      />
    )
  }

  if (scene === 'intro') {
    return (
      <Title lang={lang} onLang={chooseLang} game={game} busy={busy} error={error} onOpen={() => {}} onBegin={() => setScene('game')} />
    )
  }

  if (scene === 'accusation') {
    return (
      <Accusation
        game={game}
        result={result}
        onBack={() => setScene('game')}
        onDone={(r) => {
          remember(null)
          setResult(r)
        }}
        onRestart={backToMap}
      />
    )
  }

  return <Interrogation game={game} onGame={setGame} onAccuse={() => setScene('accusation')} />
}
