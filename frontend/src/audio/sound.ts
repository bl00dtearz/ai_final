// Voice blips, effects and ambience generated with Web Audio (no sound files needed).
// Each suspect has a pitch from the case file (voice_blip_pitch).
import { getSettings, onSettings } from '../settings'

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

// All effects go through one gain node, so the "Effects" volume setting applies.
let sfxBus: GainNode | null = null
function out(ac: AudioContext): GainNode {
  if (!sfxBus) {
    sfxBus = ac.createGain()
    sfxBus.gain.value = getSettings().sfx
    sfxBus.connect(ac.destination)
    onSettings((s) => sfxBus && sfxBus.gain.setTargetAtTime(s.sfx, ac.currentTime, 0.05))
  }
  return sfxBus
}

// ---------- ambience: rain on the windows and the hum of a room ----------

let ambBus: GainNode | null = null
let rainGain: GainNode | null = null
let humGain: GainNode | null = null

function ambienceLevel() {
  return muted ? 0 : getSettings().ambient
}

function buildAmbience(ac: AudioContext) {
  ambBus = ac.createGain()
  ambBus.gain.value = ambienceLevel()
  ambBus.connect(ac.destination)
  onSettings(() => ambBus?.gain.setTargetAtTime(ambienceLevel(), ac.currentTime, 0.2))
  onMuteChange(() => ambBus?.gain.setTargetAtTime(ambienceLevel(), ac.currentTime, 0.1))
  // rain: 4 s of noise, band-limited, with slow random swells
  const len = ac.sampleRate * 4
  const buf = ac.createBuffer(2, len, ac.sampleRate)
  for (let ch = 0; ch < 2; ch++) {
    const d = buf.getChannelData(ch)
    let last = 0
    for (let i = 0; i < len; i++) {
      const white = Math.random() * 2 - 1
      last = (last + 0.02 * white) / 1.02 // brown-ish base
      d[i] = white * 0.35 + last * 3 + (Math.random() < 0.0008 ? (Math.random() - 0.5) * 2 : 0) // drops
    }
  }
  const rain = ac.createBufferSource()
  rain.buffer = buf
  rain.loop = true
  const hp = ac.createBiquadFilter()
  hp.type = 'highpass'
  hp.frequency.value = 300
  const lp = ac.createBiquadFilter()
  lp.type = 'lowpass'
  lp.frequency.value = 2600
  rainGain = ac.createGain()
  rainGain.gain.value = 0
  rain.connect(hp).connect(lp).connect(rainGain).connect(ambBus)
  rain.start()
  // room: a low mains hum of an old lamp
  const hum = ac.createOscillator()
  hum.frequency.value = 50
  const hum2 = ac.createOscillator()
  hum2.frequency.value = 100
  humGain = ac.createGain()
  humGain.gain.value = 0
  const h2 = ac.createGain()
  h2.gain.value = 0.4
  hum.connect(humGain)
  hum2.connect(h2).connect(humGain)
  humGain.connect(ambBus)
  hum.start()
  hum2.start()
}

/** 'street' = rain only, 'room' = muffled rain + lamp hum, 'off' = silence. */
export function setAmbience(kind: 'street' | 'room' | 'off') {
  const ac = audio()
  if (!ac) return
  if (!ambBus) buildAmbience(ac)
  const t = ac.currentTime
  const rain = kind === 'street' ? 0.09 : kind === 'room' ? 0.035 : 0
  const hum = kind === 'room' ? 0.012 : 0
  rainGain?.gain.setTargetAtTime(rain, t, 0.8)
  humGain?.gain.setTargetAtTime(hum, t, 0.8)
}

/** Paper rustle for pinning a card or opening the board. */
export function paper() {
  if (muted) return
  const ac = audio()
  if (!ac) return
  const len = Math.floor(ac.sampleRate * 0.18)
  const buf = ac.createBuffer(1, len, ac.sampleRate)
  const d = buf.getChannelData(0)
  for (let i = 0; i < len; i++) d[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / len, 2)
  const src = ac.createBufferSource()
  src.buffer = buf
  const bp = ac.createBiquadFilter()
  bp.type = 'bandpass'
  bp.frequency.value = 3200
  const g = ac.createGain()
  g.gain.value = 0.25
  src.connect(bp).connect(g).connect(out(ac))
  src.start()
}

/** Typewriter "ding" for a deduction or an exposed lie. */
export function ding() {
  if (muted) return
  const ac = audio()
  if (!ac) return
  const t = ac.currentTime
  for (const [f, v] of [[1568, 0.07], [2093, 0.04]] as const) {
    const o = ac.createOscillator()
    const g = ac.createGain()
    o.type = 'sine'
    o.frequency.value = f
    g.gain.setValueAtTime(v, t)
    g.gain.exponentialRampToValueAtTime(0.0001, t + 1.2)
    o.connect(g).connect(out(ac))
    o.start(t)
    o.stop(t + 1.25)
  }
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
  osc.connect(gain).connect(out(ac))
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
    osc.connect(gain).connect(out(ac))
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
  thump.connect(tg).connect(out(ac))
  thump.start(t)
  thump.stop(t + 0.4)
  for (const f of [880, 1244.5]) {
    const o = ac.createOscillator()
    const g = ac.createGain()
    o.type = 'square'
    o.frequency.value = f
    g.gain.setValueAtTime(0.06, t + 0.02)
    g.gain.exponentialRampToValueAtTime(0.0001, t + 0.5)
    o.connect(g).connect(out(ac))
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
  src.connect(g).connect(out(ac))
  src.start()
}
