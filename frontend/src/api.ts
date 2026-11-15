// All HTTP calls to the backend (PLAN.md section 3). Styled scenes reuse this file.

const BASE = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'

export type Emotion = 'calm' | 'nervous' | 'angry' | 'broken'
export type Lang = 'en' | 'ru'

export interface Evidence {
  id: string
  name: string
  kind: 'document' | 'tape' | 'photo' | 'object'
  description: string
  found_at_start: boolean
}

export interface SuspectView {
  id: string
  name: string
  role: string
  nerves: number
  emotion: Emotion
  voice_blip_pitch: number
}

export interface Motive {
  id: string
  label: string
}

export interface Reveal {
  culprit: { id: string; name: string }
  motive: string
  key_evidence: string[]
  summary: string
  timeline: { time: string; event: string }[]
}

export interface AccusationResult {
  correct: boolean
  culprit_correct: boolean
  motive_correct: boolean
  evidence_correct: boolean
  score: number
  reveal: Reveal
}

export interface GameView {
  game_id: string
  case_id: string
  lang: Lang
  title: string
  intro: string
  questions_left: number
  max_questions: number
  suspects: SuspectView[]
  evidence_found: Evidence[]
  motives: Motive[]
  accusation: AccusationResult | null
  cost_usd: number
}

export interface TurnResponse {
  reply: string
  emotion: Emotion
  nerves: number
  questions_left: number
  contradiction: null | { a: string; b: string }
  unlocked: string[]
  new_evidence: Evidence[]
  error: null | 'rate_limited' | 'provider_error'
  game: GameView
}

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function request<T>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(BASE + path, {
    method: body === undefined ? 'GET' : 'POST',
    headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  if (!res.ok) {
    let detail = res.statusText
    try {
      const data = await res.json()
      if (typeof data.detail === 'string') detail = data.detail
    } catch {
      /* not JSON */
    }
    throw new ApiError(res.status, detail)
  }
  return res.json() as Promise<T>
}

export const api = {
  newGame: (lang: Lang, caseId = 'case_01_last_take') => request<GameView>('/games', { case_id: caseId, lang }),
  getGame: (id: string) => request<GameView>(`/games/${id}`),
  ask: (id: string, suspectId: string, text: string) =>
    request<TurnResponse>(`/games/${id}/ask`, { suspect_id: suspectId, text }),
  present: (id: string, suspectId: string, evidenceId: string) =>
    request<TurnResponse>(`/games/${id}/present`, { suspect_id: suspectId, evidence_id: evidenceId }),
  accuse: (id: string, culpritId: string, motiveId: string, evidenceId: string) =>
    request<AccusationResult>(`/games/${id}/accuse`, {
      culprit_id: culpritId,
      motive_id: motiveId,
      evidence_id: evidenceId,
    }),
}
