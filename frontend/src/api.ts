// All HTTP calls to the backend (PLAN.md section 3 + locations + city map).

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

export interface HotspotView {
  id: string
  label: string
  x: number
  y: number
  status: 'locked' | 'open' | 'done'
}

export interface LocationView {
  id: string
  kind: 'interrogation' | 'scene'
  name: string
  description: string
  hotspots: HotspotView[]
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
  rank?: 'S' | 'A' | 'B' | 'C' | 'D' | ''
  stats?: {
    questions_used: number
    lies_exposed: number
    deductions: number
    deductions_total: number
    wrong_links: number
    hints_used: number
  }
  epilogue?: string
}

export interface BoardCard {
  id: string
  kind: 'evidence' | 'place' | 'testimony'
  title: string
  text: string
  place?: string
}

export interface BoardLink {
  id: string
  cards: [string, string]
  suspect_id: string
  conclusion: string
}

export interface Board {
  cards: BoardCard[]
  links: BoardLink[]
  total: number
  wrong_links: number
}

export interface Contradiction {
  earlier: string
  now: string
  speaker: string
}

export interface Turn {
  suspect_id: string
  kind: 'ask' | 'present' | 'callout'
  player_text: string
  reply: string
  claims: string[]
  extra: { contradiction?: Contradiction | null }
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
  locations: LocationView[]
  leads: string[]
  board: Board
  questions: string[]
  exposed: Record<string, string[]>
  hints_used: number
  turns?: Turn[]
}

export interface TurnResponse {
  reply: string
  emotion: Emotion
  nerves: number
  questions_left: number
  contradiction: Contradiction | null
  unlocked: string[]
  new_evidence: Evidence[]
  new_leads: string[]
  error: null | 'rate_limited' | 'provider_error'
  callout: { correct: boolean } | null
  game: GameView
}

export interface DeduceResponse {
  ok: boolean
  id: string | null
  text: string
  suspect_id: string | null
  game: GameView
}

export interface InspectResponse {
  text: string
  locked: boolean
  new_evidence: Evidence[]
  game: GameView
}

export interface Incident {
  id: string
  x: number
  y: number
  status: 'open' | 'solved' | 'coming_soon' | 'locked'
  case_id: string | null
  name: string
  district: string
  teaser: string
  hint: string
}

export interface CampaignView {
  city: string
  incidents: Incident[]
}

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

/** Anonymous player id for the city map (kept in this browser only). */
export function playerId(): string {
  const key = 'alibi.player'
  try {
    let id = localStorage.getItem(key)
    if (!id) {
      id = crypto.randomUUID()
      localStorage.setItem(key, id)
    }
    return id
  } catch {
    return (window as unknown as { __alibiPid?: string }).__alibiPid ??= crypto.randomUUID()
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
  campaign: (lang: Lang) => request<CampaignView>(`/campaign?player_id=${playerId()}&lang=${lang}`),
  newGame: (lang: Lang, caseId = 'case_01_last_take') =>
    request<GameView>('/games', { case_id: caseId, lang, player_id: playerId() }),
  getGame: (id: string) => request<GameView>(`/games/${id}`),
  ask: (id: string, suspectId: string, text: string) =>
    request<TurnResponse>(`/games/${id}/ask`, { suspect_id: suspectId, text }),
  present: (id: string, suspectId: string, evidenceId: string) =>
    request<TurnResponse>(`/games/${id}/present`, { suspect_id: suspectId, evidence_id: evidenceId }),
  callout: (id: string, suspectId: string, evidenceId: string) =>
    request<TurnResponse>(`/games/${id}/callout`, { suspect_id: suspectId, evidence_id: evidenceId }),
  deduce: (id: string, a: string, b: string) => request<DeduceResponse>(`/games/${id}/deduce`, { a, b }),
  hint: (id: string) => request<{ text: string; game: GameView }>(`/games/${id}/hint`, {}),
  inspect: (id: string, locationId: string, hotspotId: string) =>
    request<InspectResponse>(`/games/${id}/inspect`, { location_id: locationId, hotspot_id: hotspotId }),
  accuse: (id: string, culpritId: string, motiveId: string, evidenceId: string) =>
    request<AccusationResult>(`/games/${id}/accuse`, {
      culprit_id: culpritId,
      motive_id: motiveId,
      evidence_id: evidenceId,
    }),
}
