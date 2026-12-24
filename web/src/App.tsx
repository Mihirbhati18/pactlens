import { useEffect, useState } from 'react'
import { api, type Access, type DealRow } from './api'
import { DealPage } from './DealPage'
import { NewDeal } from './NewDeal'

function useHash(): string {
  const [hash, setHash] = useState(location.hash)
  useEffect(() => {
    const update = () => {
      setHash(location.hash)
      scrollTo(0, 0)
    }
    addEventListener('hashchange', update)
    return () => removeEventListener('hashchange', update)
  }, [])
  return hash
}

export function App() {
  const hash = useHash()
  const id = /^#\/deals\/([\w-]+)$/.exec(hash)?.[1]
  return (
    <>
      <header className="top">
        <a href="#/" className="brand">PactLens</a>
      </header>
      <main>{id === 'new' ? <NewDeal /> : id ? <DealPage key={id} id={id} /> : <Home />}</main>
    </>
  )
}

function stage(deal: DealRow): string {
  if (deal.final) return 'Final contract added'
  if (deal.negotiation === 'agreed') return 'Agreed, waiting for the final contract'
  if (deal.negotiation === 'stopped') return 'Ended without a deal'
  if (deal.negotiation) return 'Negotiating'
  return 'Checking the first contract'
}

function Home() {
  const [deals, setDeals] = useState<DealRow[] | null>(null)
  const [access, setAccess] = useState<Access | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  useEffect(() => {
    api.deals().then(setDeals, (e: Error) => setError(e.message))
    api.access().then(setAccess, () => {})
  }, [])

  async function openSample() {
    setBusy(true)
    try {
      location.hash = `#/deals/${(await api.sample()).id}`
    } catch (e) {
      setError((e as Error).message)
      setBusy(false)
    }
  }

  return (
    <div className="home">
      <section className="intro">
        <h1>You agreed one thing. Check that the contract says the same.</h1>
        <p>
          PactLens reads a software contract, checks it against your limits, helps you negotiate, then compares the
          final contract with the deal you agreed.
        </p>
        <div className="actions">
          <button className="primary" onClick={openSample} disabled={busy}>Open the sample deal</button>
          <a className="button" href="#/deals/new">Check your own contract</a>
        </div>
      </section>
      <figure className="sheet specimen" aria-label="Example of a changed term">
        <dl>
          <div>
            <dt>Subscription price</dt>
            <dd>₹9,00,000 a year</dd>
          </div>
          <div className="broken">
            <dt>Compulsory extra charges</dt>
            <dd><del>None</del> <ins>₹75,000 a year</ins></dd>
          </div>
          <div>
            <dt>Largest yearly increase</dt>
            <dd>5%</dd>
          </div>
        </dl>
        <figcaption>A fee you were told was included comes back on page 6. Over three years it costs ₹2,25,000.</figcaption>
      </figure>
      {error && <p className="error" role="alert">{error}</p>}
      {deals && deals.length > 0 && (
        <section className="deals">
          <h2>Your deals</h2>
          <ul>
            {deals.map((d) => (
              <li key={d.id}>
                <a href={`#/deals/${d.id}`}>{d.name}</a>
                <span>{stage(d)}</span>
                <time dateTime={d.created_at}>
                  {new Date(d.created_at).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })}
                </time>
              </li>
            ))}
          </ul>
          {access?.keep_days && (
            <p className="quiet">Only this browser can open these deals. They are deleted after {access.keep_days} days.</p>
          )}
        </section>
      )}
    </div>
  )
}
