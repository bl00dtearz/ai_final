// Voice blips generated with Web Audio (no sound files needed yet).
// Each suspect has a pitch from the case file (voice_blip_pitch).

let ctx: AudioContext | null = null
let muted = readMuted()

function readMuted(): boolean {
  try {
    return localStorage.getItem('alibi.muted') === '1'
  } catch {
    return false
  }
}

export function isMuted() {
  return muted
}

const muteListeners: ((m: boolean) => void)[] = []

/** Music and other players subscribe so the mute toggle silences everything. */
export function onMuteChange(fn: (m: boolean) => void) {
  muteListeners.push(fn)
}

export function setMuted(value: boolean) {
  muted = value
  muteListeners.forEach((fn) => fn(value))
  try {
    localStorage.setItem('alibi.muted', value ? '1' : '0')
  } catch {
    /* storage blocked: keep it in memory only */
  }
}

function audio(): AudioContext | null {
  if (typeof window === 'undefined' || !('AudioContext' in window)) return null
  if (!ctx) ctx = new AudioContext()
  if (ctx.state === 'suspended') void ctx.resume()
  return ctx
}

/** One short "talking" blip. pitch 1.0 ≈ 220 Hz; small random wobble so it sounds like speech. */
export function blip(pitch: number) {
  if (muted) return
  const ac = audio()
  if (!ac) return
  const t = ac.currentTime
  const osc = ac.createOscillator()
  const gain = ac.createGain()
  osc.type = 'square'
  osc.frequency.value = 220 * pitch * (0.92 + Math.random() * 0.16)
  gain.gain.setValueAtTime(0.0001, t)
  gain.gain.exponentialRampToValueAtTime(0.035, t + 0.005)
  gain.gain.exponentialRampToValueAtTime(0.0001, t + 0.05)
  osc.connect(gain).connect(ac.destination)
  osc.start(t)
  osc.stop(t + 0.06)
}

/** A short low "thunk" for presenting evidence and a bright chime for new evidence. */
export function cue(kind: 'present' | 'found') {
  if (muted) return
  const ac = audio()
  if (!ac) return
  const t = ac.currentTime
  const notes = kind === 'present' ? [110, 82] : [523, 784]
  notes.forEach((f, i) => {
    const osc = ac.createOscillator()
    const gain = ac.createGain()
    osc.type = kind === 'present' ? 'triangle' : 'sine'
    osc.frequency.value = f
    const start = t + i * 0.09
    gain.gain.setValueAtTime(0.0001, start)
    gain.gain.exponentialRampToValueAtTime(0.08, start + 0.01)
    gain.gain.exponentialRampToValueAtTime(0.0001, start + 0.25)
    osc.connect(gain).connect(ac.destination)
    osc.start(start)
    osc.stop(start + 0.3)
  })
}

/** Contradiction hit: a low thump plus a bright metallic stab. */
export function hit() {
  if (muted) return
  const ac = audio()
  if (!ac) return
  const t = ac.currentTime
  const thump = ac.createOscillator()
  const tg = ac.createGain()
  thump.type = 'sine'
  thump.frequency.setValueAtTime(140, t)
  thump.frequency.exponentialRampToValueAtTime(40, t + 0.25)
  tg.gain.setValueAtTime(0.35, t)
  tg.gain.exponentialRampToValueAtTime(0.0001, t + 0.35)
  thump.connect(tg).connect(ac.destination)
  thump.start(t)
  thump.stop(t + 0.4)
  for (const f of [880, 1244.5]) {
    const o = ac.createOscillator()
    const g = ac.createGain()
    o.type = 'square'
    o.frequency.value = f
    g.gain.setValueAtTime(0.06, t + 0.02)
    g.gain.exponentialRampToValueAtTime(0.0001, t + 0.5)
    o.connect(g).connect(ac.destination)
    o.start(t + 0.02)
    o.stop(t + 0.55)
  }
}

/** Short noise burst for the "suspect breaks" glitch. */
export function glitch() {
  if (muted) return
  const ac = audio()
  if (!ac) return
  const len = Math.floor(ac.sampleRate * 0.3)
  const buf = ac.createBuffer(1, len, ac.sampleRate)
  const data = buf.getChannelData(0)
  for (let i = 0; i < len; i++) data[i] = (Math.random() * 2 - 1) * (i % 900 < 450 ? 1 : 0.2)
  const src = ac.createBufferSource()
  const g = ac.createGain()
  g.gain.value = 0.08
  src.buffer = buf
  src.connect(g).connect(ac.destination)
  src.start()
}
