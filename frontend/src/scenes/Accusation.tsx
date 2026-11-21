// Accusation: pick culprit / motive / key evidence from the case file, a dramatic
// pause, the verdict, then the true timeline played back like a rewinding tape.
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion'
import { useEffect, useState } from 'react'
import { api, ApiError, type AccusationResult, type GameView } from '../api'
import { music } from '../audio/music'
import { cue } from '../audio/sound'
import { MuteToggle } from '../components/Hud'
import { SceneBackground } from '../components/SceneBackground'
import { SuspectFace } from '../components/SuspectSprite'
import { STRINGS } from '../i18n'
import styles from './Accusation.module.css'

type Phase = 'choose' | 'suspense' | 'verdict'

export function Accusation({
  game,
  result,
  onBack,
  onDone,
  onRestart,
}: {
  game: GameView
  result: AccusationResult | null
  onBack: () => void
  onDone: (r: AccusationResult) => void
  onRestart: () => void
}) {
  const t = STRINGS[game.lang]
  const reduce = useReducedMotion()
  const [culprit, setCulprit] = useState<string | null>(null)
  const [motive, setMotive] = useState<string | null>(null)
  const [evidence, setEvidence] = useState<string | null>(null)
  const [phase, setPhase] = useState<Phase>(result ? 'verdict' : 'choose')
  const [error, setError] = useState('')

  useEffect(() => {
    music.play(result ? 'reveal' : 'tension')
  }, [result])

  async function accuse() {
    if (!culprit || !motive || !evidence) return
    setError('')
    setPhase('suspense')
    const started = Date.now()
    try {
      const r = await api.accuse(game.game_id, culprit, motive, evidence)
      // keep the dramatic pause at least ~2 s, even if the server is instant
      const wait = reduce ? 300 : Math.max(0, 2200 - (Date.now() - started))
      window.setTimeout(() => {
        onDone(r)
        setPhase('verdict')
        music.play('reveal')
        cue(r.correct ? 'found' : 'present')
      }, wait)
    } catch (e) {
      setError(e instanceof ApiError ? e.message : String(e))
      setPhase('choose')
    }
  }

  return (
    <div className={styles.root}>
      <SceneBackground dim image="/assets/ui/alley.jpg" />
      <div className={styles.darken} />
      <div className={styles.corner}>
        <MuteToggle t={t} />
      </div>

      <AnimatePresence mode="wait">
        {phase === 'choose' && (
          <motion.div
            key="choose"
            className={styles.choose}
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0, scale: 0.98 }}
          >
            <h1 className={styles.title}>{t.accuseTitle}</h1>

            <section className={styles.section}>
              <h2 className={styles.label}>{t.culprit}</h2>
              <div className={styles.suspects}>
                {game.suspects.map((s) => (
                  <button
                    key={s.id}
                    className={styles.suspectCard}
                    data-on={culprit === s.id}
                    onClick={() => setCulprit(s.id)}
                  >
                    <span className={styles.mugshot}>
                      <SuspectFace id={s.id} emotion={culprit === s.id ? 'angry' : 'calm'} />
                    </span>
                    <span className={styles.cardName}>{s.name}</span>
                  </button>
                ))}
              </div>
            </section>

            <section className={styles.section}>
              <h2 className={styles.label}>{t.motive}</h2>
              <div className={styles.cards}>
                {game.motives.map((m) => (
                  <button key={m.id} className={styles.motiveCard} data-on={motive === m.id} onClick={() => setMotive(m.id)}>
                    {m.label}
                  </button>
                ))}
              </div>
            </section>

            <section className={styles.section}>
              <h2 className={styles.label}>{t.keyEvidence}</h2>
              <div className={styles.cards}>
                {game.evidence_found.map((ev) => (
                  <button
                    key={ev.id}
                    className={styles.evidenceCard}
                    data-on={evidence === ev.id}
                    onClick={() => setEvidence(ev.id)}
                  >
                    <span className={styles.evId}>{ev.id}</span> {ev.name}
                  </button>
                ))}
              </div>
            </section>

            {error && <p className={styles.error}>{error}</p>}
            <div className={styles.actions}>
              <button className={styles.back} onClick={onBack}>
                ← {t.back}
              </button>
              <button className={styles.confirm} onClick={accuse} disabled={!culprit || !motive || !evidence}>
                {t.confirmAccuse}
              </button>
            </div>
          </motion.div>
        )}

        {phase === 'suspense' && (
          <motion.div key="suspense" className={styles.suspense} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
            <span className={styles.rec} />
            <span className={styles.recText}>REC</span>
          </motion.div>
        )}

        {phase === 'verdict' && result && (
          <Verdict key="verdict" result={result} game={game} onRestart={onRestart} />
        )}
      </AnimatePresence>
    </div>
  )
}

function Verdict({ result, game, onRestart }: { result: AccusationResult; game: GameView; onRestart: () => void }) {
  const t = STRINGS[game.lang]
  const reduce = useReducedMotion()
  const rv = result.reveal
  const [rewound, setRewound] = useState(!!reduce)
  const first = rv.timeline[0]?.time ?? ''
  const last = rv.timeline[rv.timeline.length - 1]?.time ?? ''
  const [clock, setClock] = useState(last)

  // "Rewind": the clock runs backwards through the timeline, then the tape plays forward.
  useEffect(() => {
    if (reduce) return
    const times = [...rv.timeline].reverse().map((e) => e.time)
    let i = 0
    const id = window.setInterval(() => {
      i += 1
      if (i >= times.length) {
        window.clearInterval(id)
        setClock(first)
        setRewound(true)
      } else setClock(times[i])
    }, 120)
    return () => window.clearInterval(id)
  }, [reduce, rv.timeline, first])

  const culpritFirstName = rv.culprit.name.split(' ')[0]

  return (
    <motion.div className={styles.verdict} initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
      <motion.div
        className={styles.banner}
        data-correct={result.correct}
        initial={reduce ? { opacity: 0 } : { x: '-120%', skewX: -14 }}
        animate={reduce ? { opacity: 1 } : { x: 0, skewX: -14 }}
        transition={{ type: 'spring', stiffness: 400, damping: 26 }}
      >
        {result.correct ? t.verdictRight : t.verdictWrong}
      </motion.div>

      {result.rank && (
        <motion.div
          className={styles.rank}
          data-rank={result.rank}
          initial={reduce ? { opacity: 0 } : { scale: 3, rotate: 20, opacity: 0 }}
          animate={reduce ? { opacity: 1 } : { scale: 1, rotate: 8, opacity: 1 }}
          transition={{ delay: 0.6, type: 'spring', stiffness: 420, damping: 20 }}
          aria-label={`${t.rank}: ${result.rank}`}
        >
          <small>{t.rank}</small>
          <b>{result.rank}</b>
        </motion.div>
      )}

      <div className={styles.scoreRow}>
        <span className={styles.score}>
          {t.score} <b>{result.score}</b>/100
        </span>
        {[
          [t.checkCulprit, result.culprit_correct],
          [t.checkMotive, result.motive_correct],
          [t.checkEvidence, result.evidence_correct],
        ].map(([label, ok]) => (
          <span key={String(label)} className={styles.check} data-ok={ok}>
            {ok ? '✓' : '✗'} {label}
          </span>
        ))}
      </div>

      <div className={styles.revealGrid}>
        <div className={styles.culprit}>
          <div className={styles.culpritArt}>
            <SuspectFace id={rv.culprit.id} emotion="broken" />
          </div>
          <div className={styles.culpritName}>{rv.culprit.name}</div>
          {result.stats && (
            <dl className={styles.stats}>
              <dt>{t.statQuestions}</dt>
              <dd>{result.stats.questions_used}</dd>
              <dt>{t.statLies}</dt>
              <dd>{result.stats.lies_exposed}</dd>
              <dt>{t.statDeductions}</dt>
              <dd>
                {result.stats.deductions}/{result.stats.deductions_total}
              </dd>
              <dt>{t.statWrong}</dt>
              <dd>{result.stats.wrong_links}</dd>
              <dt>{t.statHints}</dt>
              <dd>{result.stats.hints_used}</dd>
            </dl>
          )}
        </div>

        <div className={styles.tape}>
          <div className={styles.deck}>
            <span className={styles.reel} data-rewind={!rewound} />
            <span className={styles.clock}>{clock}</span>
            <span className={styles.reel} data-rewind={!rewound} />
          </div>
          {!rewound && <p className={styles.rewinding}>{t.rewinding}</p>}
          {rewound && (
            <>
              <h3 className={styles.truthTitle}>{t.theTruth}</h3>
              <ol className={styles.timeline}>
                {rv.timeline.map((e, i) => (
                  <motion.li
                    key={e.time + i}
                    data-culprit={e.event.includes(culpritFirstName)}
                    initial={reduce ? false : { opacity: 0, x: -16 }}
                    animate={{ opacity: 1, x: 0 }}
                    transition={{ delay: i * 0.18 }}
                  >
                    <time>{e.time}</time> {e.event}
                  </motion.li>
                ))}
              </ol>
              <motion.p
                className={styles.summary}
                initial={reduce ? false : { opacity: 0 }}
                animate={{ opacity: 1 }}
                transition={{ delay: rv.timeline.length * 0.18 + 0.2 }}
              >
                {rv.summary}
              </motion.p>
              {result.epilogue && (
                <motion.div
                  className={styles.epilogue}
                  initial={reduce ? false : { opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: rv.timeline.length * 0.18 + 0.35 }}
                >
                  <h4>{t.epilogue}</h4>
                  <p>{result.epilogue}</p>
                </motion.div>
              )}
              <motion.button
                className={styles.confirm}
                onClick={onRestart}
                initial={reduce ? false : { opacity: 0 }}
                animate={{ opacity: 1 }}
                transition={{ delay: rv.timeline.length * 0.18 + 0.5 }}
              >
                {t.backToMap}
              </motion.button>
            </>
          )}
        </div>
      </div>
    </motion.div>
  )
}
