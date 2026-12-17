// Music: three slots (calm, tension, reveal) that crossfade by the current suspect's
// nerves (CLAUDE.md "Audio"). Files are optional: /audio/<slot>.mp3 (or .ogg) in
// frontend/public/audio/. If a file is missing, an original synth pad made with
// Web Audio plays instead, so the game is never silent and needs no third-party music.
import { Howl, Howler } from 'howler'
import { getSettings, onSettings } from '../settings'
import { isMuted, onMuteChange } from './sound'

export type Slot = 'calm' | 'tension' | 'reveal'
const SLOTS: Slot[] = ['calm', 'tension', 'reveal']
const VOLUME = 0.35
const FADE_MS = 1400

/** calm below 45 nerves, tension above. The reveal slot is chosen by the verdict screen. */
export function slotForNerves(nerves: number): Slot {
  return nerves < 45 ? 'calm' : 'tension'
}

// ---------- synth fallback ----------

const CHORDS: Record<Slot, number[]> = {
  calm: [110, 164.81, 196, 246.94, 261.63],       // A minor 9: rainy, slow
  tension: [73.42, 77.78, 110, 155.56, 207.65],   // low cluster with a minor second
  reveal: [87.31, 130.81, 174.61, 220, 329.63],   // F major 7: release
}

// Notes the "late-night piano" may pick in each mood (Hz): A minor pentatonic for calm,
// a darker set for tension, F major for the reveal.
const BELLS: Record<Slot, number[]> = {
  calm: [220, 261.63, 293.66, 329.63, 392, 440, 523.25],
  tension: [146.83, 155.56, 220, 233.08, 293.66],
  reveal: [174.61, 220, 261.63, 329.63, 349.23, 440],
}

/** Soft noir ambient: a warm, very quiet chord, sparse piano-like notes with a long tail,
 *  and a slow heartbeat when the suspect is under pressure. All generated, no files. */
class SynthPad {
  private ctx: AudioContext
  private out: GainNode
  private voices = new Map<Slot, GainNode>()
  private slot: Slot | null = null
  private timer = 0
  private beatTimer = 0

  constructor() {
    this.ctx = new AudioContext()
    this.out = this.ctx.createGain()
    this.out.gain.value = isMuted() ? 0 : getSettings().music
    this.out.connect(this.ctx.destination)
    onSettings((s) => this.out.gain.setTargetAtTime(isMuted() ? 0 : s.music, this.ctx.currentTime, 0.1))
    for (const slot of SLOTS) this.voices.set(slot, this.makePad(CHORDS[slot]))
  }

  /** A warm pad: sine + triangle (no buzzy sawtooth), low-passed, breathing slowly. */
  private makePad(freqs: number[]): GainNode {
    const ctx = this.ctx
    const bus = ctx.createGain()
    bus.gain.value = 0
    const filter = ctx.createBiquadFilter()
    filter.type = 'lowpass'
    filter.frequency.value = 650
    const lfo = ctx.createOscillator()
    const lfoGain = ctx.createGain()
    lfo.frequency.value = 0.05
    lfoGain.gain.value = 180
    lfo.connect(lfoGain).connect(filter.frequency)
    lfo.start()
    freqs.forEach((f, i) => {
      for (const [type, detune] of [['sine', -4], ['triangle', 5]] as const) {
        const osc = ctx.createOscillator()
        osc.type = type
        osc.frequency.value = f
        osc.detune.value = detune
        const g = ctx.createGain()
        g.gain.value = i === 0 ? 0.03 : 0.012 // the root a little louder, the rest a haze
        osc.connect(g).connect(filter)
        osc.start()
      }
    })
    filter.connect(bus).connect(this.out)
    return bus
  }

  /** One soft piano-like note: quick attack, long fading tail, a quiet octave above. */
  private bell(freq: number, gain: number) {
    const ctx = this.ctx
    const t = ctx.currentTime
    const g = ctx.createGain()
    g.gain.setValueAtTime(0.0001, t)
    g.gain.exponentialRampToValueAtTime(gain, t + 0.01)
    g.gain.exponentialRampToValueAtTime(0.0001, t + 3.2)
    const lp = ctx.createBiquadFilter()
    lp.type = 'lowpass'
    lp.frequency.value = 1800
    g.connect(lp).connect(this.out)
    for (const [mult, level] of [[1, 1], [2, 0.25], [3, 0.08]]) {
      const o = ctx.createOscillator()
      const og = ctx.createGain()
      o.type = 'sine'
      o.frequency.value = freq * mult
      og.gain.value = level
      o.connect(og).connect(g)
      o.start(t)
      o.stop(t + 3.3)
    }
  }

  /** Heartbeat for tension: lub-dub, a low thump that drops in pitch. */
  private beat() {
    const ctx = this.ctx
    for (const [delay, level] of [[0, 0.22], [0.22, 0.14]]) {
      const t = ctx.currentTime + delay
      const o = ctx.createOscillator()
      const g = ctx.createGain()
      o.type = 'sine'
      o.frequency.setValueAtTime(70, t)
      o.frequency.exponentialRampToValueAtTime(38, t + 0.18)
      g.gain.setValueAtTime(level, t)
      g.gain.exponentialRampToValueAtTime(0.0001, t + 0.25)
      o.connect(g).connect(this.out)
      o.start(t)
      o.stop(t + 0.3)
    }
  }

  private schedule() {
    window.clearTimeout(this.timer)
    window.clearTimeout(this.beatTimer)
    const slot = this.slot
    if (!slot) return
    const notes = BELLS[slot]
    const next = () => {
      if (this.slot !== slot) return
      this.bell(notes[Math.floor(Math.random() * notes.length)], slot === 'tension' ? 0.035 : 0.05)
      this.timer = window.setTimeout(next, 2600 + Math.random() * 4200)
    }
    this.timer = window.setTimeout(next, 1200)
    if (slot === 'tension') {
      const pulse = () => {
        if (this.slot !== 'tension') return
        this.beat()
        this.beatTimer = window.setTimeout(pulse, 1300)
      }
      pulse()
    }
  }

  play(slot: Slot | null) {
    if (this.ctx.state === 'suspended') void this.ctx.resume()
    const t = this.ctx.currentTime
    for (const [s, g] of this.voices) {
      g.gain.cancelScheduledValues(t)
      g.gain.setValueAtTime(g.gain.value, t)
      g.gain.linearRampToValueAtTime(s === slot ? 0.6 : 0, t + FADE_MS / 1000)
    }
    if (slot !== this.slot) {
      this.slot = slot
      this.schedule()
    }
  }

  mute(m: boolean) {
    this.out.gain.setTargetAtTime(m ? 0 : getSettings().music, this.ctx.currentTime, 0.1)
  }
}

// ---------- director ----------

class Music {
  private howls = new Map<Slot, Howl>()
  private missing = new Set<Slot>()
  private synth: SynthPad | null = null
  private current: Slot | null = null
  private started = false

  /** Call from a click (browsers only allow audio after a user gesture). */
  start() {
    if (this.started) return
    this.started = true
    Howler.mute(isMuted())
    Howler.volume(getSettings().music)
    onSettings((s) => Howler.volume(s.music))
    onMuteChange((m) => {
      Howler.mute(m)
      this.synth?.mute(m)
    })
    for (const slot of SLOTS) {
      const howl = new Howl({
        src: [`/audio/${slot}.mp3`, `/audio/${slot}.ogg`],
        loop: true,
        volume: 0,
        html5: false,
        onloaderror: () => {
          this.missing.add(slot)
          if (this.current === slot) this.play(slot, true)
        },
      })
      this.howls.set(slot, howl)
    }
  }

  play(slot: Slot | null, force = false) {
    if (!this.started || (slot === this.current && !force)) return
    this.current = slot
    for (const [s, h] of this.howls) {
      if (s === slot && !this.missing.has(s)) {
        if (!h.playing()) h.play()
        h.fade(h.volume(), VOLUME, FADE_MS)
      } else if (h.playing()) {
        h.fade(h.volume(), 0, FADE_MS)
      }
    }
    const useSynth = slot !== null && this.missing.has(slot)
    if (useSynth && !this.synth) {
      try {
        this.synth = new SynthPad()
      } catch {
        return
      }
    }
    this.synth?.play(useSynth ? slot : null)
  }
}

export const music = new Music()
