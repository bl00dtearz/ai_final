import { useCallback, useEffect, useRef, useState } from 'react'
import { MS_PER_CHAR, useSettings } from '../settings'

/**
 * Reveals `text` letter by letter. Calls `onTick` every couple of letters
 * (used for voice blips). `skip()` shows the whole text at once.
 */
export function useTypewriter(text: string, onTick?: () => void) {
  const msPerChar = MS_PER_CHAR[useSettings().textSpeed]
  const [count, setCount] = useState(0)
  const tickRef = useRef(onTick)
  tickRef.current = onTick

  useEffect(() => {
    setCount(0)
    if (!text) return
    if (msPerChar === 0) {
      setCount(text.length) // "instant" text speed
      return
    }
    let i = 0
    const id = window.setInterval(() => {
      i += 1
      setCount(i)
      const ch = text[i - 1]
      if (i % 2 === 0 && ch && ch.trim()) tickRef.current?.()
      if (i >= text.length) window.clearInterval(id)
    }, msPerChar)
    return () => window.clearInterval(id)
  }, [text, msPerChar])

  const done = count >= text.length
  const skip = useCallback(() => setCount(Number.MAX_SAFE_INTEGER), [])
  return { shown: text.slice(0, count), done, skip }
}
