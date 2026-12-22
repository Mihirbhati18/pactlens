/** Money is whole paise and percentages are basis points everywhere. Text is converted without floating point. */

/** "10,00,000.50" with 2 places becomes 100000050. Returns null if it is not a plain number. */
export function parse(text: string, places: 0 | 2): number | null {
  const clean = text.replace(/[\s,₹%]/g, '')
  const match = /^(\d+)(?:\.(\d*))?$/.exec(clean)
  if (!match) return null
  const decimals = match[2] ?? ''
  if (decimals.replace(/0+$/, '').length > places) return null
  const value = Number(match[1] + decimals.slice(0, places).padEnd(places, '0'))
  return Number.isSafeInteger(value) && value <= 1e15 ? value : null
}

export function rupees(paise: number): string {
  const whole = Math.floor(Math.abs(paise) / 100).toLocaleString('en-IN')
  const part = Math.abs(paise) % 100
  return `${paise < 0 ? '−' : ''}₹${whole}${part ? '.' + String(part).padStart(2, '0') : ''}`
}

export function percent(bp: number): string {
  const part = String(bp % 100).padStart(2, '0').replace(/0+$/, '')
  return `${Math.floor(bp / 100)}${part ? '.' + part : ''}%`
}

export type TermName = 'base' | 'extra' | 'increase_bp' | 'payment_days' | 'uptime_bp' | 'term_months'

export const TERMS: Record<TermName, { label: string; show: (value: number) => string }> = {
  base: { label: 'Subscription price', show: (v) => `${rupees(v)} a year` },
  extra: { label: 'Compulsory extra charges', show: (v) => (v ? `${rupees(v)} a year` : 'None') },
  increase_bp: { label: 'Largest yearly increase', show: percent },
  payment_days: { label: 'Time to pay', show: (v) => `${v} days` },
  uptime_bp: { label: 'Uptime promise', show: percent },
  term_months: { label: 'Contract length', show: (v) => `${v} months` },
}
export const TERM_NAMES = Object.keys(TERMS) as TermName[]
