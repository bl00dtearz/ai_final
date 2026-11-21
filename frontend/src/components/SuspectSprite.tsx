// Character art. Painted portraits live in /assets/characters/<id>/<emotion>.webp
// (4 emotions). If a file is missing, a stylised SVG bust with 4 expressions is drawn instead.
import { motion, useReducedMotion } from 'framer-motion'
import { useState } from 'react'
import type { Emotion } from '../api'

interface Look {
  skin: string
  hair: string
  rim: string // neon rim light colour
  coat: string
  hairShape: 'bob' | 'short' | 'bun' | 'cap'
  accessory: 'hoops' | 'glasses-headphones' | 'pearls' | 'mustache-badge'
}

const LOOKS: Record<string, Look> = {
  juno: { skin: '#3a2a3f', hair: '#1a0f22', rim: '#ff2e88', coat: '#1c1426', hairShape: 'bob', accessory: 'hoops' },
  silas: { skin: '#2f3540', hair: '#7a8099', rim: '#2de2e6', coat: '#141b24', hairShape: 'short', accessory: 'glasses-headphones' },
  ivy: { skin: '#3d3230', hair: '#2a1712', rim: '#ffb000', coat: '#1f1a20', hairShape: 'bun', accessory: 'pearls' },
  otto: { skin: '#3a302c', hair: '#5a5a66', rim: '#2de2e6', coat: '#16202e', hairShape: 'cap', accessory: 'mustache-badge' },
}
const DEFAULT_LOOK = LOOKS.silas

// ---------- face parts per emotion ----------

function Brows({ emotion }: { emotion: Emotion }) {
  const d = {
    calm: ['M148 158 Q170 150 190 156', 'M210 156 Q230 150 252 158'],
    nervous: ['M148 160 Q168 158 190 148', 'M210 148 Q232 158 252 160'],
    angry: ['M148 148 Q170 154 192 166', 'M208 166 Q230 154 252 148'],
    broken: ['M146 150 Q168 140 190 152', 'M210 162 Q232 164 254 158'],
  }[emotion]
  return (
    <g stroke="#0b0d17" strokeWidth={7} strokeLinecap="round" fill="none">
      <path d={d[0]} />
      <path d={d[1]} />
    </g>
  )
}

function Eyes({ emotion, rim }: { emotion: Emotion; rim: string }) {
  const ry = { calm: 8, nervous: 9, angry: 5, broken: 11 }[emotion]
  const pupil = { calm: 4.5, nervous: 3, angry: 4, broken: 2.5 }[emotion]
  const look = emotion === 'nervous' ? -4 : 0 // nervous eyes dart to the side
  return (
    <g>
      {[170, 230].map((cx) => (
        <g key={cx}>
          <ellipse cx={cx} cy={184} rx={13} ry={ry} fill="#e8e9f3" opacity={0.92} />
          <circle cx={cx + look} cy={184} r={pupil} fill="#0b0d17" />
          {/* eye glint in the suspect's neon colour */}
          <circle cx={cx + look + 3} cy={181} r={1.6} fill={rim} />
          {emotion === 'angry' && (
            <path d={`M${cx - 15} 178 L${cx + 15} 181`} stroke="#0b0d17" strokeWidth={5} />
          )}
        </g>
      ))}
    </g>
  )
}

function Mouth({ emotion }: { emotion: Emotion }) {
  switch (emotion) {
    case 'calm':
      return <path d="M182 240 Q202 246 220 238" stroke="#0b0d17" strokeWidth={5} fill="none" strokeLinecap="round" />
    case 'nervous':
      return (
        <path d="M180 242 Q188 236 196 242 T212 242 T224 240" stroke="#0b0d17" strokeWidth={4.5} fill="none" strokeLinecap="round" />
      )
    case 'angry':
      return (
        <g>
          <path d="M178 236 L222 236 L216 252 L184 252 Z" fill="#0b0d17" />
          <path d="M182 240 L218 240" stroke="#e8e9f3" strokeWidth={3} opacity={0.8} />
        </g>
      )
    case 'broken':
      return <ellipse cx={200} cy={246} rx={13} ry={10} fill="#0b0d17" />
  }
}

function Sweat({ emotion, rim }: { emotion: Emotion; rim: string }) {
  if (emotion === 'calm') return null
  const drops = emotion === 'nervous' ? 1 : 2
  return (
    <g fill={rim} opacity={0.75}>
      <path d="M262 150 Q268 162 262 168 Q256 162 262 150 Z" />
      {drops > 1 && <path d="M140 170 Q145 180 140 185 Q135 180 140 170 Z" />}
    </g>
  )
}

// ---------- hair and accessories ----------

function Hair({ look }: { look: Look }) {
  const { hair, rim } = look
  switch (look.hairShape) {
    case 'bob':
      return (
        <g>
          <path d="M116 200 Q108 100 200 88 Q292 92 290 210 L284 262 Q270 232 270 196 Q250 132 190 128 Q164 150 128 156 Q126 220 122 262 Z" fill={hair} />
          <path d="M116 200 Q108 100 200 88 Q292 92 290 210" stroke={rim} strokeWidth={2} fill="none" opacity={0.8} />
        </g>
      )
    case 'short':
      return (
        <g>
          <path d="M126 170 Q124 104 200 96 Q276 104 274 170 Q262 128 232 120 Q200 132 168 120 Q138 130 126 170 Z" fill={hair} />
          <path d="M126 170 Q124 104 200 96 Q276 104 274 170" stroke={rim} strokeWidth={2} fill="none" opacity={0.7} />
        </g>
      )
    case 'bun':
      return (
        <g>
          <circle cx={200} cy={78} r={30} fill={hair} />
          <path d="M124 186 Q118 100 200 96 Q282 100 276 186 Q264 128 200 122 Q136 128 124 186 Z" fill={hair} />
          <path d="M124 186 Q118 100 200 96 Q282 100 276 186" stroke={rim} strokeWidth={2} fill="none" opacity={0.8} />
        </g>
      )
    case 'cap':
      return (
        <g>
          <path d="M120 150 Q124 84 200 80 Q276 84 280 150 Z" fill="#1b1f3b" />
          <path d="M110 150 L290 150 L300 164 L100 164 Z" fill="#0b0d17" />
          <path d="M120 150 Q124 84 200 80 Q276 84 280 150" stroke={rim} strokeWidth={2} fill="none" opacity={0.8} />
          <path d="M192 104 L200 96 L208 104 L204 118 L196 118 Z" fill="#ffb000" opacity={0.9} />
        </g>
      )
  }
}

function Accessory({ look }: { look: Look }) {
  const { rim } = look
  switch (look.accessory) {
    case 'hoops':
      return (
        <g fill="none" stroke={rim} strokeWidth={3}>
          <circle cx={122} cy={226} r={11} />
          <circle cx={278} cy={226} r={11} />
        </g>
      )
    case 'glasses-headphones':
      return (
        <g>
          <g fill="none" stroke="#9a9db8" strokeWidth={3}>
            <rect x={150} y={170} width={40} height={28} rx={6} />
            <rect x={210} y={170} width={40} height={28} rx={6} />
            <path d="M190 182 L210 182" />
          </g>
          <path d="M156 176 L170 176" stroke={rim} strokeWidth={2} opacity={0.8} />
          <path d="M216 176 L230 176" stroke={rim} strokeWidth={2} opacity={0.8} />
          {/* headphones around the neck */}
          <path d="M137 300 Q200 350 263 300" stroke="#1b1f3b" strokeWidth={10} fill="none" />
          <path d="M137 300 Q200 350 263 300" stroke={rim} strokeWidth={2} fill="none" opacity={0.7} />
          <rect x={124} y={286} width={26} height={36} rx={8} fill="#1b1f3b" stroke={rim} strokeWidth={2} />
          <rect x={250} y={286} width={26} height={36} rx={8} fill="#1b1f3b" stroke={rim} strokeWidth={2} />
        </g>
      )
    case 'pearls':
      return (
        <g fill="#e8e9f3" opacity={0.85}>
          {Array.from({ length: 11 }, (_, i) => {
            const a = Math.PI * (0.15 + (0.7 * i) / 10)
            return <circle key={i} cx={200 - Math.cos(a) * 52} cy={300 + Math.sin(a) * 26} r={4.5} />
          })}
        </g>
      )
    case 'mustache-badge':
      return (
        <g>
          <path d="M172 226 Q186 216 200 224 Q214 216 228 226 Q214 232 200 228 Q186 232 172 226 Z" fill="#5a5a66" />
          <path d="M248 380 L262 372 L276 380 L272 398 L252 398 Z" fill="#ffb000" opacity={0.9} />
        </g>
      )
  }
}

// ---------- the sprite ----------

export function SuspectSvg({ id, emotion }: { id: string; emotion: Emotion }) {
  const look = LOOKS[id] ?? DEFAULT_LOOK
  return (
    <svg viewBox="0 0 400 500" width="100%" height="100%" aria-hidden="true">
      <defs>
        <linearGradient id={`skin-${id}`} x1="0" x2="1">
          <stop offset="0" stopColor={look.skin} />
          <stop offset="0.75" stopColor={look.skin} />
          <stop offset="1" stopColor={look.rim} stopOpacity={0.55} />
        </linearGradient>
      </defs>
      {/* body */}
      <path d="M40 500 Q52 352 160 314 L240 314 Q348 352 360 500 Z" fill={look.coat} />
      <path d="M40 500 Q52 352 160 314 M240 314 Q348 352 360 500" stroke={look.rim} strokeWidth={2.5} fill="none" opacity={0.85} />
      <path d="M170 314 L200 380 L230 314" fill="none" stroke="#0b0d17" strokeWidth={6} />
      {/* neck and head */}
      <rect x={172} y={250} width={56} height={72} fill={`url(#skin-${id})`} />
      <ellipse cx={200} cy={188} rx={78} ry={96} fill={`url(#skin-${id})`} />
      <path d="M278 188 A78 96 0 0 1 200 284" stroke={look.rim} strokeWidth={3} fill="none" opacity={0.9} />
      <path d="M200 196 L194 222 L204 222" stroke="#0b0d17" strokeWidth={3} fill="none" opacity={0.6} />
      <Hair look={look} />
      <Brows emotion={emotion} />
      <Eyes emotion={emotion} rim={look.rim} />
      <Mouth emotion={emotion} />
      <Sweat emotion={emotion} rim={look.rim} />
      <Accessory look={look} />
    </svg>
  )
}

// Which real art files loaded / failed (shared by all sprites).
const artStatus = new Map<string, 'ok' | 'missing'>()

/** Large animated sprite: idle breathing, shakes when angry/broken. */
export function SuspectSprite({ id, emotion }: { id: string; emotion: Emotion }) {
  const reduce = useReducedMotion()
  const artKey = `${id}/${emotion}`
  const [, force] = useState(0)
  const status = artStatus.get(artKey)
  const shaking = !reduce && (emotion === 'angry' || emotion === 'broken')

  return (
    <motion.div
      style={{ width: '100%', height: '100%', transformOrigin: '50% 100%' }}
      animate={reduce ? {} : { scaleY: [1, 1.012, 1], y: [0, -2, 0] }}
      transition={{ duration: 4, repeat: Infinity, ease: 'easeInOut' }}
    >
      <motion.div
        key={emotion}
        style={{ width: '100%', height: '100%' }}
        initial={reduce ? { opacity: 0 } : { opacity: 0.4, scale: 1.03, filter: 'brightness(1.8)' }}
        animate={
          shaking
            ? { opacity: 1, scale: 1, filter: 'brightness(1)', x: [0, -1.5, 1.5, -1, 0] }
            : { opacity: 1, scale: 1, filter: 'brightness(1)' }
        }
        transition={
          shaking
            ? { duration: 0.18, x: { duration: emotion === 'broken' ? 0.25 : 0.5, repeat: Infinity } }
            : { duration: 0.18 }
        }
      >
        {status === 'ok' ? (
          <img src={`/assets/characters/${artKey}.webp`} alt="" style={{ width: '100%', height: '100%', objectFit: 'contain' }} />
        ) : (
          <SuspectSvg id={id} emotion={emotion} />
        )}
        {status === undefined && (
          // invisible probe: switches to real art only if the file loads as an image
          <img
            src={`/assets/characters/${artKey}.webp`}
            alt=""
            style={{ display: 'none' }}
            onLoad={() => {
              artStatus.set(artKey, 'ok')
              force((n) => n + 1)
            }}
            onError={() => artStatus.set(artKey, 'missing')}
          />
        )}
      </motion.div>
    </motion.div>
  )
}

/** Small portrait for the suspect switcher: painted art if present, else the SVG bust. */
export function SuspectFace({ id, emotion }: { id: string; emotion: Emotion }) {
  const [missing, setMissing] = useState(false)
  if (missing) return <SuspectSvg id={id} emotion={emotion} />
  return (
    <img
      src={`/assets/characters/${id}/${emotion}.webp`}
      alt=""
      draggable={false}
      onError={() => setMissing(true)}
      style={{ width: '100%', height: '100%', objectFit: 'cover', objectPosition: '50% 12%' }}
    />
  )
}
