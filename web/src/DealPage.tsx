import { useCallback, useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { api, type Access, type Assessment, type Contract, type Deal, type Evidence, type Page, type Report, type Step, type Terms } from './api'
import { parse, percent, rupees, TERM_NAMES, TERMS } from './units'

type Clause = { contract: string; page: number; quotes: string[] }
type Act = (change: () => Promise<Deal>) => Promise<void>
const RULES: Record<string, string> = {
  annual_cost: 'Yearly budget',
  annual_increase: 'Yearly increase',
  payment_days: 'Time to pay',
  uptime: 'Uptime',
}

export function DealPage({ id }: { id: string }) {
  const [deal, setDeal] = useState<Deal | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [clause, setClause] = useState<Clause | null>(null)
  const load = useCallback(() => api.deal(id).then(setDeal, (e: Error) => setError(e.message)), [id])
  useEffect(() => void load(), [load])

  const reading = [deal?.first, deal?.final].some((c) => c?.status === 'queued' || c?.status === 'running')
  useEffect(() => {
    if (!reading) return
    const timer = setInterval(load, 2000)
    return () => clearInterval(timer)
  }, [reading, load])

  const act: Act = async (change) => {
    setBusy(true)
    setError('')
    try {
      setDeal(await change())
    } catch (e) {
      const message = (e as Error).message
      await load()
      setError(message)
    } finally {
      setBusy(false)
    }
  }

  if (!deal) return error ? <p className="error" role="alert">{error}</p> : <p className="quiet">Opening the deal…</p>
  const { first, final, negotiation, report } = deal
  const show = (contract: Contract) => (e: Evidence[], page: number) =>
    setClause({ contract: contract.id, page, quotes: e.filter((x) => x.page === page).map((x) => x.quote) })

  const bargaining = (negotiation || first?.status === 'done') && (
      <Fold key="negotiation" title="Negotiation" open={negotiation?.status !== 'agreed'} summary={negotiation?.status === 'agreed' ? `Agreed in round ${Math.min(negotiation.round, negotiation.rounds)} of ${negotiation.rounds}` : undefined}>
        <NegotiationView deal={deal} busy={busy} act={act} />
      </Fold>
    )
  const opening = (
    <Fold key="first" title="First contract" open={!negotiation} summary={deal.assessment ? OUTCOME[deal.assessment.outcome] : undefined}>
      {first && deal.assessment && first.terms ? (
        <Check assessment={deal.assessment} budget={deal.policy.max_annual_cost} onPage={show(first)} />
      ) : first ? (
        <Reading contract={first} />
      ) : (
        <p>Add the contract the vendor sent. PactLens finds the terms that cost you money and checks them against your limits.</p>
      )}
      {!negotiation && (!first || first.status === 'done' || first.status === 'failed') && (
        <Upload label={first ? 'Use a different contract' : 'Add the first contract'} busy={busy} quiet={!!first} offerTest={!first} onFile={(file) => act(() => api.upload(id, 'first', file))} />
      )}
    </Fold>
  )

  return (
    <div className={clause ? 'deal with-clause' : 'deal'}>
      <div className="column">
        <div className="deal-head">
          <h1>{deal.name}</h1>
          <button
            className="plain"
            onClick={async () => {
              if (!confirm(`Delete “${deal.name}” with its contracts and history? This cannot be undone.`)) return
              try {
                await api.remove(id)
                location.hash = '#/'
              } catch (e) {
                setError((e as Error).message)
              }
            }}
          >
            Delete deal
          </button>
        </div>
        {error && <p className="error" role="alert">{error}</p>}

        {negotiation?.status === 'agreed' && (
          <section className="sheet">
            <h2>Final contract</h2>
            {report && final ? (
              <FinalReport report={report} agreed={negotiation.agreed!} budget={deal.policy.max_annual_cost} onPage={show(final)} />
            ) : final ? (
              <Reading contract={final} />
            ) : (
              <p>The deal is agreed. Add the contract the vendor sends for signature, and every term is compared with it.</p>
            )}
            {(!final || final.status === 'done' || final.status === 'failed') && (
              <Upload
                label={final ? 'Check a corrected contract' : deal.sample ? 'Upload your own' : 'Add the final contract'}
                busy={busy}
                quiet={!!final}
                onFile={(file) => act(() => api.upload(id, 'final', file))}
                sample={deal.sample && !final ? () => act(() => api.sampleFinal(id)) : undefined}
              />
            )}
          </section>
        )}

        {negotiation ? [bargaining, opening] : [opening, bargaining]}

        <Fold title="History" open={false}>
          <ol className="history">
            {deal.events.map((e, i) => (
              <li key={i}>
                <time dateTime={e.at}>{new Date(e.at).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })}</time>
                <span><b>{e.actor}</b> {e.what}</span>
              </li>
            ))}
          </ol>
        </Fold>
      </div>
      {clause && <ClausePanel deal={id} clause={clause} onClose={() => setClause(null)} />}
    </div>
  )
}

const OUTCOME = { fail: 'Outside your limits', review: 'Needs your review', pass: 'Within your limits' }

function Fold({ title, open, summary, children }: { title: string; open: boolean; summary?: string; children: ReactNode }) {
  return (
    <details className="sheet" open={open} key={String(open)}>
      <summary>
        <h2>{title}</h2>
        {summary && <span>{summary}</span>}
      </summary>
      {children}
    </details>
  )
}

function Reading({ contract }: { contract: Contract }) {
  if (contract.status === 'failed')
    return <p className="error" role="alert">{contract.filename} could not be read. {contract.note}</p>
  return (
    <p className="reading" role="status">
      {contract.note ?? `Reading ${contract.filename}. This usually takes under a minute.`}
    </p>
  )
}

function Upload(props: { label: string; busy: boolean; quiet: boolean; offerTest?: boolean; onFile: (file: File) => void; sample?: () => void }) {
  const input = useRef<HTMLInputElement>(null)
  const [access, setAccess] = useState<Access | null>(null)
  const [asking, setAsking] = useState(false)
  useEffect(() => void (props.busy || api.access().then(setAccess, () => {})), [props.busy])
  const locked = access !== null && !access.unlocked

  return (
    <div className="upload">
      <input
        ref={input}
        type="file"
        accept="application/pdf"
        hidden
        onChange={(e) => {
          const file = e.target.files?.[0]
          e.target.value = ''
          if (file) props.onFile(file)
        }}
      />
      <div className="actions">
        {props.sample && <button className="primary" disabled={props.busy} onClick={props.sample}>Add the sample final contract</button>}
        <button className={props.sample || props.quiet ? '' : 'primary'} disabled={props.busy || access === null || access.uploads === 'closed' || access.left === 0} onClick={() => (locked ? setAsking(true) : input.current?.click())}>{props.label}</button>
      </div>
      {locked && asking && <CodeForm onOpen={(next) => { setAccess(next); setAsking(false) }} />}
      {access?.uploads === 'closed' && <p className="quiet">Uploads are turned off on this server. The sample deal still works.</p>}
      {access?.left === 0 && <p className="quiet">Today’s uploads are used up. Try again tomorrow. The sample deal still works.</p>}
      {access?.uploads === 'limited' && !!access.left && (
        <p className="quiet">You can upload {access.left} more {access.left === 1 ? 'contract' : 'contracts'} today.</p>
      )}
      {props.offerTest && access?.uploads !== 'closed' && access?.left !== 0 && (
        <p>No contract to hand? <a href="/api/test-contract" download>Download a fictional one</a>, then add it here.</p>
      )}
      <p className="quiet">PDF with selectable text, up to {access?.max_pages ?? 100} pages. The text is sent to an outside AI service, so use only fictional or public contracts.</p>
    </div>
  )
}

function CodeForm({ onOpen }: { onOpen: (access: Access) => void }) {
  const [code, setCode] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  async function send(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      onOpen(await api.enterCode(code))
    } catch (e) {
      setError((e as Error).message)
      setBusy(false)
    }
  }
  return (
    <form className="code" onSubmit={send}>
      <p>Uploading needs an access code, because each contract uses a small daily AI limit. The sample deal works without one.</p>
      <div className="approve">
        <label className="field">
          <span>Access code</span>
          <input autoFocus required autoComplete="off" maxLength={200} value={code} onChange={(e) => setCode(e.target.value)} />
        </label>
        <button className="primary" disabled={busy}>Allow uploads</button>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
    </form>
  )
}

function Pages({ evidence, onPage }: { evidence: Evidence[]; onPage: (e: Evidence[], page: number) => void }) {
  const pages = [...new Set(evidence.map((e) => e.page))].sort((a, b) => a - b)
  return <>{pages.map((p) => <button key={p} className="page-link" onClick={() => onPage(evidence, p)}>Page {p}</button>)}</>
}

function Suspicious({ items }: { items: Evidence[] }) {
  if (!items.length) return null
  return (
    <div className="suspicious">
      <h3>This contract contains text that tries to steer a reviewer</h3>
      <p>It was ignored. Ask the vendor why it is there.</p>
      {items.map((s, i) => <blockquote key={i}>{s.quote}<footer>Page {s.page}</footer></blockquote>)}
    </div>
  )
}

function Rules({ assessment, onPage }: { assessment: Assessment; onPage: (e: Evidence[], page: number) => void }) {
  const words = { pass: 'Within limits', fail: 'Breaks a limit', unclear: 'Not clear', not_applicable: 'No limit' }
  return (
    <ul className="rules">
      {Object.entries(assessment.rules).map(([name, rule]) => (
        <li key={name} className={rule.verdict}>
          <b>{RULES[name]}</b>
          <span className="verdict">{words[rule.verdict]}</span>
          <p>{rule.reason.replace(/INR /g, '₹')} <Pages evidence={rule.evidence} onPage={onPage} /></p>
        </li>
      ))}
    </ul>
  )
}

function Costs({ costs, agreed, budget }: { costs: number[]; agreed?: number[]; budget: number }) {
  return (
    <table className="costs">
      <thead>
        <tr><th>Year</th>{agreed && <th>Agreed</th>}<th>{agreed ? 'Final contract' : 'Cost'}</th><th>Against {rupees(budget)}</th></tr>
      </thead>
      <tbody>
        {costs.map((cost, i) => (
          <tr key={i}>
            <td>{i + 1}</td>
            {agreed && <td>{agreed[i] === undefined ? 'Not agreed' : rupees(agreed[i])}</td>}
            <td>{rupees(cost)}</td>
            <td className={cost > budget ? 'over' : ''}>{cost > budget ? `${rupees(cost - budget)} over` : 'Within'}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

function Check({ assessment, budget, onPage }: { assessment: Assessment; budget: number; onPage: (e: Evidence[], page: number) => void }) {
  return (
    <>
      <p className={`lead ${assessment.outcome}`}>{OUTCOME[assessment.outcome]}</p>
      <Suspicious items={assessment.suspicious} />
      <Rules assessment={assessment} onPage={onPage} />
      {assessment.yearly_costs && <Costs costs={assessment.yearly_costs} budget={budget} />}
      <p className="quiet">Costs assume the vendor takes the largest increase allowed every year.</p>
    </>
  )
}

function Stamp({ name, fresh }: { name: string; fresh?: boolean }) {
  return <span className={fresh ? 'stamp fresh' : 'stamp'}>Approved<b>{name}</b></span>
}

function TermList({ terms, before }: { terms: Terms; before?: Terms | null }) {
  return (
    <dl className="terms">
      {TERM_NAMES.map((t) => (
        <div key={t} className={before && before[t] !== terms[t] ? 'moved' : ''}>
          <dt>{TERMS[t].label}</dt>
          <dd>{TERMS[t].show(terms[t])}</dd>
        </div>
      ))}
    </dl>
  )
}

function NegotiationView({ deal, busy, act }: { deal: Deal; busy: boolean; act: Act }) {
  const n = deal.negotiation
  const [name, setName] = useState(() => localStorage.getItem('approver') ?? '')
  const [typing, setTyping] = useState(false)
  if (!n)
    return (
      <>
        <p>PactLens suggests one offer at a time. Every offer stays within your limits, and nothing counts as sent until you approve it.</p>
        <button className="primary" disabled={busy} onClick={() => act(() => api.start(deal.id))}>Suggest the first offer</button>
      </>
    )
  const lastOffer = [...n.history].reverse().find((h) => h.by === 'buyer' && h.action === 'counter')?.terms
  const approve = () => {
    localStorage.setItem('approver', name.trim())
    void act(() => api.approve(deal.id, n.version, name.trim()))
  }
  const title = { counter: `Suggested offer, round ${n.round} of ${n.rounds}`, accept: 'Accept the vendor’s offer?', stop: 'End without a deal?' }
  const button = { counter: 'Approve this offer', accept: 'Accept and agree the deal', stop: 'End the negotiation' }
  return (
    <>
      {n.pending && (
        <div className="pending">
          <h3>{title[n.pending.action]}</h3>
          <p>{n.pending.reason}</p>
          {n.pending.terms && <TermList terms={n.pending.terms} before={n.pending.action === 'counter' ? lastOffer : undefined} />}
          {n.pending.message && (
            <details className="message"><summary>Message to the vendor</summary><pre>{n.pending.message.replace(/INR /g, '₹')}</pre></details>
          )}
          <form className="approve" onSubmit={(e) => { e.preventDefault(); approve() }}>
            <label className="field"><span>Your name</span><input required maxLength={120} value={name} onChange={(e) => setName(e.target.value)} /></label>
            <button className="stamp-button" disabled={busy || !name.trim()}>{button[n.pending.action]}</button>
          </form>
        </div>
      )}
      {n.status === 'waiting_for_vendor' && (
        <div className="pending">
          <h3>Waiting for the vendor</h3>
          <p>{deal.sample ? 'This sample has a practice vendor with its own private limits.' : 'Send the approved message yourself, then record what they say.'}</p>
          <div className="actions">
            {deal.sample && <button className="primary" disabled={busy} onClick={() => act(() => api.practiceReply(deal.id, n.version))}>Get the vendor’s reply</button>}
            {!deal.sample && <button disabled={busy} onClick={() => act(() => api.reply(deal.id, n.version, null))}>They accepted</button>}
            {!deal.sample && <button disabled={busy} onClick={() => setTyping(true)}>They sent new terms</button>}
          </div>
          {typing && lastOffer && (
            <ReplyForm start={lastOffer} busy={busy} onSave={(terms) => { setTyping(false); void act(() => api.reply(deal.id, n.version, terms)) }} />
          )}
        </div>
      )}
      {n.status === 'agreed' && <TermList terms={n.agreed!} />}
      {n.status === 'stopped' && <p className="lead">The negotiation ended without a deal.</p>}
      {n.history.length > 0 && <Rounds history={n.history} />}
    </>
  )
}

function Rounds({ history }: { history: Step[] }) {
  return (
    <ol className="rounds">
      {[...history].reverse().map((h, i) => {
        const older = [...history.slice(0, history.length - 1 - i)].reverse().find((x) => x.by === h.by && x.terms)
        const what = h.by === 'vendor'
          ? h.action === 'accept' ? 'The vendor accepted' : 'The vendor replied'
          : { counter: `You offered, round ${h.round}`, accept: 'You accepted the vendor’s offer', stop: 'You ended the negotiation' }[h.action]
        return (
          <li key={history.length - i} className={h.by}>
            <div className="round-head">
              <h3>{what}</h3>
              {h.approved_by && <Stamp name={h.approved_by} fresh={i === 0} />}
            </div>
            {h.terms && <TermList terms={h.terms} before={older?.terms} />}
          </li>
        )
      })}
    </ol>
  )
}

function ReplyForm({ start, busy, onSave }: { start: Terms; busy: boolean; onSave: (terms: Terms) => void }) {
  const money = new Set(['base', 'extra', 'increase_bp', 'uptime_bp'])
  const units: Record<string, string> = { base: '₹', extra: '₹', increase_bp: '%', payment_days: 'days', uptime_bp: '%', term_months: 'months' }
  const text = (t: keyof Terms) => (t === 'base' || t === 'extra' ? rupees(start[t]).slice(1) : t.endsWith('_bp') ? percent(start[t]).slice(0, -1) : String(start[t]))
  const [values, setValues] = useState(() => Object.fromEntries(TERM_NAMES.map((t) => [t, text(t)])))
  const [error, setError] = useState('')
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault()
        const terms = Object.fromEntries(TERM_NAMES.map((t) => [t, parse(values[t], money.has(t) ? 2 : 0)]))
        const bad = TERM_NAMES.find((t) => terms[t] === null)
        if (bad) setError(`Enter a ${money.has(bad) ? '' : 'whole '}number for “${TERMS[bad].label}”.`)
        else onSave(terms as Terms)
      }}
    >
      <div className="fields">
        {TERM_NAMES.map((t) => (
          <label key={t} className="field">
            <span>{TERMS[t].label}</span>
            <span className="with-unit">
              {units[t] === '₹' && <i>₹</i>}
              <input required inputMode="decimal" value={values[t]} onChange={(e) => setValues({ ...values, [t]: e.target.value })} />
              {units[t] !== '₹' && <i>{units[t]}</i>}
            </span>
          </label>
        ))}
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      <button className="primary" disabled={busy}>Save their terms</button>
    </form>
  )
}

function FinalReport({ report, agreed, budget, onPage }: { report: Report; agreed: Terms; budget: number; onPage: (e: Evidence[], page: number) => void }) {
  const [copied, setCopied] = useState(false)
  const broken = report.commitments.filter((c) => c.status === 'worse' || c.status === 'different').length
  const headline = {
    do_not_approve: broken ? `Do not sign. ${broken === 1 ? 'One agreed term has' : `${broken} agreed terms have`} changed.` : 'Do not sign. The contract breaks your limits.',
    review: 'Check this before you sign.',
    matches: 'The contract matches the deal you agreed.',
  }[report.recommendation]
  const notes = { kept: '', worse: 'Worse than agreed', better: 'Better than agreed', different: 'Changed', unclear: 'Missing or unclear', not_agreed: 'Never agreed' }
  const { impact, message } = report
  return (
    <>
      <p className={`lead ${report.recommendation}`}>{headline}</p>
      {impact && impact.extra_cost !== 0 && (
        <p className="money">
          It costs <b>{rupees(Math.abs(impact.extra_cost))}</b> {impact.extra_cost > 0 ? 'more' : 'less'} than agreed over {impact.shared_months} months.
        </p>
      )}
      {impact && impact.added_months > 0 && <p className="money">It also commits you to {impact.added_months} more months, at {rupees(impact.added_cost)}.</p>}
      <Suspicious items={report.assessment.suspicious} />
      <dl className="redline">
        {report.commitments.map((c) => {
          const show = TERMS[c.term].show
          return (
            <div key={c.term} className={c.status}>
              <dt>{TERMS[c.term].label}</dt>
              <dd>
                {c.status === 'kept' ? show(agreed[c.term]) : (
                  <>
                    {c.agreed !== null && <del><span className="sr">Agreed: </span>{show(c.agreed)}</del>}{' '}
                    <ins><span className="sr">Final contract: </span>{c.final === null ? 'Not stated' : show(c.final)}</ins>
                  </>
                )}
              </dd>
              <dd className="note">{notes[c.status]} <Pages evidence={c.evidence} onPage={onPage} /></dd>
            </div>
          )
        })}
      </dl>
      <h3>Against your limits</h3>
      <Rules assessment={report.assessment} onPage={onPage} />
      {impact && <Costs costs={impact.final_costs} agreed={impact.agreed_costs} budget={budget} />}
      {message && (
        <div className="correction">
          <h3>Ask the vendor to correct it</h3>
          <pre>{message.replace(/INR /g, '₹')}</pre>
          <button onClick={() => navigator.clipboard.writeText(message).then(() => setCopied(true), () => setCopied(false))}>{copied ? 'Copied' : 'Copy message'}</button>
        </div>
      )}
    </>
  )
}

/** Join lines that the PDF wrapped. Short lines are headings and keep their break. */
export function unwrap(text: string): string {
  const lines = text.split('\n')
  return lines.map((line, i) => (i < lines.length - 1 ? line + (line.length > 60 ? ' ' : '\n') : line)).join('')
}

/** Split page text around the quotes, ignoring differences in line breaks. */
export function mark(text: string, quotes: string[]): { text: string; marked: boolean }[] {
  const patterns = quotes.filter(Boolean).map((q) => q.trim().split(/\s+/).map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('\\s+'))
  if (!patterns.length) return [{ text, marked: false }]
  return text.split(new RegExp(`(${patterns.join('|')})`)).map((part, i) => ({ text: part, marked: i % 2 === 1 })).filter((p) => p.text)
}

function ClausePanel({ deal, clause, onClose }: { deal: string; clause: Clause; onClose: () => void }) {
  const [page, setPage] = useState<Page | null>(null)
  const [error, setError] = useState('')
  const found = useRef<HTMLElement>(null)
  const heading = useRef<HTMLHeadingElement>(null)
  useEffect(() => {
    let current = true
    setPage(null)
    setError('')
    api.page(deal, clause.contract, clause.page).then((p) => current && setPage(p), (e: Error) => current && setError(e.message))
    return () => { current = false }
  }, [deal, clause])
  useEffect(() => {
    if (!page) return
    heading.current?.focus({ preventScroll: true })
    found.current?.scrollIntoView({ block: 'center' })
  }, [page])
  let first = true
  return (
    <aside className="clause" aria-label="Contract page" onKeyDown={(e) => e.key === 'Escape' && onClose()}>
      <div className="clause-head">
        <h2 ref={heading} tabIndex={-1}>{page ? `Page ${page.number} of ${page.pages}` : `Page ${clause.page}`}</h2>
        <button className="plain" onClick={onClose}>Close</button>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {page && (
        <div className="page-text">
          {mark(unwrap(page.text), clause.quotes).map((part, i) => {
            if (!part.marked) return part.text
            const ref = first ? found : undefined
            first = false
            return <mark key={i} ref={ref}>{part.text}</mark>
          })}
        </div>
      )}
    </aside>
  )
}
