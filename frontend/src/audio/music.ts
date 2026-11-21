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

class SynthPad {
  private ctx: AudioContext
  private out: GainNode
  private voices = new Map<Slot, GainNode>()

  constructor() {
    this.ctx = new AudioContext()
    this.out = this.ctx.createGain()
    this.out.gain.value = isMuted() ? 0 : getSettings().music
    this.out.connect(this.ctx.destination)
    onSettings((s) => this.out.gain.setTargetAtTime(isMuted() ? 0 : s.music, this.ctx.currentTime, 0.1))
    for (const slot of SLOTS) this.voices.set(slot, this.makeVoice(CHORDS[slot], slot === 'tension'))
  }

  private makeVoice(freqs: number[], pulse: boolean): GainNode {
    const ctx = this.ctx
    const bus = ctx.createGain()
    bus.gain.value = 0
    const filter = ctx.createBiquadFilter()
    filter.type = 'lowpass'
    filter.frequency.value = pulse ? 520 : 900
    filter.Q.value = 4
    // slow filter sweep, faster "heartbeat" for tension
    const lfo = ctx.createOscillator()
    const lfoGain = ctx.createGain()
    lfo.frequency.value = pulse ? 1.1 : 0.07
    lfoGain.gain.value = pulse ? 260 : 380
    lfo.connect(lfoGain).connect(filter.frequency)
    lfo.start()
    for (const f of freqs) {
      for (const detune of [-7, 7]) {
        const osc = ctx.createOscillator()
        osc.type = 'sawtooth'
        osc.frequency.value = f
        osc.detune.value = detune
        const g = ctx.createGain()
        g.gain.value = 0.018
        osc.connect(g).connect(filter)
        osc.start()
      }
    }
    filter.connect(bus).connect(this.out)
    return bus
  }

  play(slot: Slot | null) {
    if (this.ctx.state === 'suspended') void this.ctx.resume()
    const t = this.ctx.currentTime
    for (const [s, g] of this.voices) {
      g.gain.cancelScheduledValues(t)
      g.gain.setValueAtTime(g.gain.value, t)
      g.gain.linearRampToValueAtTime(s === slot ? 0.5 : 0, t + FADE_MS / 1000)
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
