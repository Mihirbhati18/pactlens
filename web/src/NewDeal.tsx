import { useState, type FormEvent } from 'react'
import { api } from './api'
import { parse } from './units'

type Field = { name: string; label: string; unit: string; start: string; places: 0 | 2 }
const LIMITS: Field[] = [
  { name: 'max_annual_cost', label: 'Most you can spend in any year', unit: '₹', start: '10,00,000', places: 2 },
  { name: 'max_increase_bp', label: 'Largest yearly increase', unit: '%', start: '5', places: 2 },
  { name: 'min_payment_days', label: 'Least time to pay', unit: 'days', start: '30', places: 0 },
  { name: 'min_uptime_bp', label: 'Lowest uptime', unit: '%', start: '99.9', places: 2 },
]
const HOPES: Field[] = [
  { name: 'base', label: 'Price for the first year', unit: '₹', start: '8,00,000', places: 2 },
  { name: 'increase_bp', label: 'Yearly increase', unit: '%', start: '0', places: 2 },
  { name: 'payment_days', label: 'Time to pay', unit: 'days', start: '60', places: 0 },
  { name: 'uptime_bp', label: 'Uptime', unit: '%', start: '99.95', places: 2 },
]
const ISSUES = ['Total cost', 'Time to pay', 'Uptime', 'Contract length']
const LENGTHS = [12, 24, 36]

export function NewDeal() {
  const [values, setValues] = useState(() => Object.fromEntries([...LIMITS, ...HOPES].map((f) => [f.name, f.start])))
  const [name, setName] = useState('')
  const [lengths, setLengths] = useState([12, 24])
  const [hoped, setHoped] = useState(12)
  const [weights, setWeights] = useState([5, 2, 2, 1])
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function save(event: FormEvent) {
    event.preventDefault()
    const read = (fields: Field[]) =>
      Object.fromEntries(
        fields.map((f) => {
          const value = parse(values[f.name], f.places)
          if (value === null) throw new Error(`Enter a number for “${f.label}”, such as ${f.start}.`)
          return [f.name, value]
        }),
      )
    setBusy(true)
    try {
      const policy = read(LIMITS) as never
      const target = { ...read(HOPES), extra: 0, term_months: hoped } as never
      const deal = await api.create({ name, policy, goals: { target, lengths, weights, minimum_score: 0 } })
      location.hash = `#/deals/${deal.id}`
    } catch (e) {
      setError((e as Error).message)
      setBusy(false)
    }
  }

  const inputs = (fields: Field[]) =>
    fields.map((f) => (
      <label key={f.name} className="field">
        <span>{f.label}</span>
        <span className="with-unit">
          {f.unit === '₹' && <i>₹</i>}
          <input
            inputMode="decimal"
            required
            value={values[f.name]}
            onChange={(e) => setValues({ ...values, [f.name]: e.target.value })}
          />
          {f.unit !== '₹' && <i>{f.unit}</i>}
        </span>
      </label>
    ))

  return (
    <form className="sheet new-deal" onSubmit={save}>
      <h1>New deal</h1>
      <label className="field wide">
        <span>What are you buying?</span>
        <input required maxLength={120} value={name} onChange={(e) => setName(e.target.value)} placeholder="Support desk software" />
      </label>
      <fieldset>
        <legend>Your limits</legend>
        <p>No offer will ever go past these.</p>
        <div className="fields">{inputs(LIMITS)}</div>
      </fieldset>
      <fieldset>
        <legend>What you hope for</legend>
        <p>The first offer asks for this. Later offers move towards your limits.</p>
        <div className="fields">{inputs(HOPES)}</div>
        <div className="lengths">
          <span>Contract lengths you can accept</span>
          {LENGTHS.map((m) => (
            <label key={m}>
              <input
                type="checkbox"
                checked={lengths.includes(m)}
                onChange={(e) => {
                  const next = e.target.checked ? [...lengths, m].sort((a, b) => a - b) : lengths.filter((x) => x !== m)
                  if (!next.length) return
                  setLengths(next)
                  if (!next.includes(hoped)) setHoped(next[0])
                }}
              />
              {m} months
            </label>
          ))}
          <label>
            Preferred
            <select value={hoped} onChange={(e) => setHoped(Number(e.target.value))}>
              {lengths.map((m) => <option key={m} value={m}>{m} months</option>)}
            </select>
          </label>
        </div>
      </fieldset>
      <fieldset>
        <legend>What matters most</legend>
        <div className="fields">
          {ISSUES.map((issue, i) => (
            <label key={issue} className="field">
              <span>{issue}</span>
              <select value={weights[i]} onChange={(e) => setWeights(weights.map((w, j) => (i === j ? Number(e.target.value) : w)))}>
                <option value={1}>A little</option>
                <option value={2}>Somewhat</option>
                <option value={5}>A lot</option>
              </select>
            </label>
          ))}
        </div>
      </fieldset>
      {error && <p className="error" role="alert">{error}</p>}
      <button className="primary" disabled={busy}>Create deal</button>
    </form>
  )
}
