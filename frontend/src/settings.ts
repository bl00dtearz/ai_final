// Player settings: text speed and volumes. Kept in this browser (localStorage);
// modules subscribe so a change applies at once.
import { useEffect, useState } from 'react'

export type TextSpeed = 'slow' | 'normal' | 'fast' | 'instant'

export interface Settings {
  textSpeed: TextSpeed
  music: number // 0..1
  sfx: number // 0..1
  ambient: number // 0..1 (rain, room hum)
}

export const MS_PER_CHAR: Record<TextSpeed, number> = { slow: 45, normal: 28, fast: 12, instant: 0 }

const KEY = 'alibi.settings'
const DEFAULTS: Settings = { textSpeed: 'normal', music: 0.8, sfx: 0.9, ambient: 0.6 }

function load(): Settings {
  try {
    const raw = localStorage.getItem(KEY)
    if (raw) return { ...DEFAULTS, ...(JSON.parse(raw) as Partial<Settings>) }
  } catch {
    /* blocked or broken storage: defaults */
  }
  return { ...DEFAULTS }
}

let current = load()
const listeners = new Set<(s: Settings) => void>()

export function getSettings(): Settings {
  return current
}

export function setSettings(patch: Partial<Settings>) {
  current = { ...current, ...patch }
  try {
    localStorage.setItem(KEY, JSON.stringify(current))
  } catch {
    /* keep in memory only */
  }
  listeners.forEach((fn) => fn(current))
}

export function onSettings(fn: (s: Settings) => void): () => void {
  listeners.add(fn)
  return () => listeners.delete(fn)
}

/** React hook: the current settings, re-rendering on change. */
export function useSettings(): Settings {
  const [s, setS] = useState(current)
  useEffect(() => onSettings(setS), [])
  return s
}
