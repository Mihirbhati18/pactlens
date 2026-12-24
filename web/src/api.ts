import type { TermName } from './units'

export type Terms = Record<TermName, number>
export type Evidence = { page: number; quote: string }
export type Rule = { verdict: 'pass' | 'fail' | 'unclear' | 'not_applicable'; reason: string; evidence: Evidence[] }
export type Assessment = {
  outcome: 'pass' | 'fail' | 'review'
  rules: Record<string, Rule>
  yearly_costs: number[] | null
  suspicious: Evidence[]
}
export type Contract = {
  id: string
  filename: string
  pages: number | null
  status: 'queued' | 'running' | 'done' | 'failed'
  note: string | null
  terms: (Record<TermName, number | null> & { evidence: Partial<Record<TermName, Evidence[]>> }) | null
}
export type Step = {
  by: 'buyer' | 'vendor'
  round: number
  action: 'counter' | 'accept' | 'stop'
  approved_by?: string
  terms: Terms | null
  score: number | null
}
export type Negotiation = {
  version: number
  status: 'waiting_for_approval' | 'waiting_for_vendor' | 'agreed' | 'stopped'
  round: number
  rounds: number
  pending: { action: Step['action']; reason: string; terms: Terms | null; message: string | null } | null
  history: Step[]
  agreed: Terms | null
}
export type Commitment = {
  term: TermName
  status: 'kept' | 'worse' | 'better' | 'different' | 'unclear' | 'not_agreed'
  agreed: number | null
  final: number | null
  evidence: Evidence[]
}
export type Report = {
  recommendation: 'do_not_approve' | 'review' | 'matches'
  commitments: Commitment[]
  assessment: Assessment
  impact: {
    agreed_costs: number[]
    final_costs: number[]
    shared_months: number
    extra_cost: number
    added_months: number
    added_cost: number
  } | null
  message: string | null
}
export type Policy = {
  max_annual_cost: number
  max_increase_bp: number
  min_payment_days: number
  min_uptime_bp: number
}
export type Goals = { target: Terms; lengths: number[]; weights: number[]; minimum_score: number }
export type Deal = {
  id: string
  name: string
  sample: boolean
  policy: Policy
  goals: Goals
  first: Contract | null
  final: Contract | null
  assessment: Assessment | null
  negotiation: Negotiation | null
  report: Report | null
  events: { at: string; actor: string; what: string }[]
}
export type DealRow = {
  id: string
  name: string
  sample: boolean
  created_at: string
  negotiation: Negotiation['status'] | null
  final: boolean
}
export type Access = { uploads: 'open' | 'code' | 'limited' | 'closed'; unlocked: boolean; left: number | null; max_pages: number; keep_days: number | null }
export type Page = { text: string; pages: number; filename: string; number: number }

async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
  const form = body instanceof FormData
  let response: Response
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: body === undefined || form ? undefined : { 'Content-Type': 'application/json' },
      body: form ? body : body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new Error('PactLens is not responding. Check that the server is running, then try again.')
  }
  if (response.status === 204) return undefined as T
  const data = await response.json().catch(() => null)
  if (!response.ok) {
    const detail = data?.detail
    throw new Error(typeof detail === 'string' ? detail : 'Some values were not accepted. Check them and try again.')
  }
  return data as T
}

const deal = (id: string) => `/deals/${id}`
export const api = {
  access: () => call<Access>('GET', '/access'),
  enterCode: (code: string) => call<Access>('POST', '/access', { code }),
  deals: () => call<DealRow[]>('GET', '/deals'),
  deal: (id: string) => call<Deal>('GET', deal(id)),
  create: (body: { name: string; policy: Policy; goals: Goals }) => call<Deal>('POST', '/deals', body),
  sample: () => call<Deal>('POST', '/deals/sample'),
  remove: (id: string) => call<void>('DELETE', deal(id)),
  upload: (id: string, kind: 'first' | 'final', file: File) => {
    const form = new FormData()
    form.append('file', file)
    return call<Deal>('POST', `${deal(id)}/contracts/${kind}`, form)
  },
  sampleFinal: (id: string) => call<Deal>('POST', `${deal(id)}/sample-final`),
  start: (id: string) => call<Deal>('POST', `${deal(id)}/negotiation`, {}),
  approve: (id: string, version: number, name: string) =>
    call<Deal>('POST', `${deal(id)}/negotiation/approve`, { version, name }),
  reply: (id: string, version: number, terms: Terms | null) =>
    call<Deal>('POST', `${deal(id)}/negotiation/reply`, terms ? { version, terms } : { version, accepted: true }),
  practiceReply: (id: string, version: number) =>
    call<Deal>('POST', `${deal(id)}/negotiation/practice-reply`, { version }),
  page: (id: string, contract: string, page: number) =>
    call<Page>('GET', `${deal(id)}/contracts/${contract}/pages/${page}`),
}
