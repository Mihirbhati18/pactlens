"""HTTP API. Money is whole paise and percentages are basis points, as in the rest of the code.

Run: python -m uvicorn --factory pactlens.web.api:create_app
There are no user accounts yet, so it must only listen on this computer.
"""
import json
import os
from collections.abc import Callable
from contextlib import asynccontextmanager
from dataclasses import asdict
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from psycopg import Connection
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, ConfigDict, Field, StrictInt, StringConstraints
from starlette.middleware.trustedhost import TrustedHostMiddleware

from pactlens.extraction import TERMS, Terms
from pactlens.final_check import correction_request, final_check
from pactlens.negotiation import FULL, Goals, Negotiation, Offer, Scorer, offer_message
from pactlens.policy import Policy, assess
from pactlens.web import queue, sample
from pactlens.web.db import connect

MAX_BYTES = 10 * 1024 * 1024
SITE = Path(__file__).resolve().parents[3] / 'web' / 'dist'

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Money = Annotated[StrictInt, Field(ge=0, le=10**15)]
Percent = Annotated[StrictInt, Field(ge=0, le=100_000)]
Uptime = Annotated[StrictInt, Field(ge=0, le=10_000)]
Days = Annotated[StrictInt, Field(ge=0, le=3650)]
Months = Annotated[StrictInt, Field(ge=1, le=120)]
Weight = Annotated[StrictInt, Field(ge=0, le=10)]


class Body(BaseModel):
    model_config = ConfigDict(extra='forbid')


class PolicyIn(Body):
    max_annual_cost: Money
    max_increase_bp: Percent
    min_payment_days: Days
    min_uptime_bp: Uptime


class OfferIn(Body):
    base: Money
    extra: Money
    increase_bp: Percent
    payment_days: Days
    uptime_bp: Uptime
    term_months: Months


class GoalsIn(Body):
    target: OfferIn
    lengths: Annotated[list[Months], Field(min_length=1, max_length=6)]
    weights: tuple[Weight, Weight, Weight, Weight] = (5, 2, 2, 1)
    minimum_score: Annotated[StrictInt, Field(ge=0, le=FULL)] = 0


class DealIn(Body):
    name: Name
    policy: PolicyIn
    goals: GoalsIn


class StartIn(Body):
    rounds: Annotated[StrictInt, Field(ge=1, le=10)] = 5


class ApprovalIn(Body):
    version: StrictInt
    name: Name


class ReplyIn(Body):
    """The vendor's reply: accepted, or new terms."""
    version: StrictInt
    terms: OfferIn | None = None
    accepted: bool = False


class VersionIn(Body):
    version: StrictInt


def _goals(data: dict) -> Goals:
    return Goals(Offer(**data['target']), tuple(data['lengths']), tuple(data['weights']),
                 data['minimum_score'])


def _log(db: Connection, deal: UUID, actor: str, what: str) -> None:
    db.execute('insert into events (deal_id, actor, what) values (%s, %s, %s)', (deal, actor, what))


def _deal(db: Connection, deal_id: UUID) -> dict:
    row = db.execute('select * from deals where id = %s', (deal_id,)).fetchone()
    if row is None:
        raise HTTPException(404, 'This deal does not exist.')
    return row


def _latest(db: Connection, deal_id: UUID, kind: str) -> dict | None:
    return db.execute(
        """select c.id, c.filename, c.terms, jsonb_array_length(c.pages) as pages, j.status, j.note
           from contracts c join jobs j on j.contract_id = c.id
           where c.deal_id = %s and c.kind = %s order by c.created_at desc, c.id limit 1""",
        (deal_id, kind)).fetchone()


def _create(db: Connection, name: str, policy: Policy, goals: Goals, is_sample: bool = False) -> UUID:
    Scorer(policy, goals)  # raises if they do not fit together
    deal = db.execute(
        'insert into deals (name, policy, goals, sample) values (%s, %s, %s, %s) returning id',
        (name, json.dumps(asdict(policy)), json.dumps(asdict(goals)), is_sample)).fetchone()['id']
    _log(db, deal, 'You', 'Created the deal')
    return deal


def _add_contract(db: Connection, deal: UUID, kind: str, filename: str, pdf: bytes) -> None:
    contract = db.execute(
        'insert into contracts (deal_id, kind, filename, pdf) values (%s, %s, %s, %s) returning id',
        (deal, kind, filename, pdf)).fetchone()['id']
    queue.add(db, contract)
    _log(db, deal, 'You', f'Added the {kind} contract, {filename}')


def _change_negotiation(db: Connection, deal_id: UUID, version: int,
                        change: Callable[[Negotiation], None]) -> None:
    """Apply a change if nobody else changed it first. The row stays locked until the request ends."""
    row = db.execute('select state, version from negotiations where deal_id = %s for update',
                     (deal_id,)).fetchone()
    if row is None:
        raise HTTPException(409, 'The negotiation has not started.')
    if row['version'] != version:
        raise HTTPException(409, 'This negotiation changed since you opened it. Check the latest state.')
    negotiation = Negotiation.restore(json.dumps(row['state']))
    change(negotiation)
    if negotiation.status == 'deciding':
        negotiation.decide()
    db.execute('update negotiations set state = %s::jsonb, version = version + 1 where deal_id = %s',
               (negotiation.save(), deal_id))


def _view(db: Connection, deal_id: UUID) -> dict:
    """Everything the page shows. Reports are worked out again from saved terms, so they never go stale."""
    deal = _deal(db, deal_id)
    policy, goals = Policy(**deal['policy']), _goals(deal['goals'])
    result = dict(id=deal['id'], name=deal['name'], sample=deal['sample'], policy=deal['policy'],
                  goals=deal['goals'], negotiation=None, report=None, assessment=None)
    contracts = {kind: _latest(db, deal_id, kind) for kind in ('first', 'final')}
    result |= contracts
    if contracts['first'] and contracts['first']['terms']:
        result['assessment'] = assess(Terms(**contracts['first']['terms']), policy).as_dict()

    row = db.execute('select state, version from negotiations where deal_id = %s', (deal_id,)).fetchone()
    if row:
        n = Negotiation.restore(json.dumps(row['state']))
        scorer = Scorer(policy, goals)

        def score(terms: dict | None) -> int | None:
            return scorer.score(Terms(**terms)) if terms and None not in terms.values() else None

        pending = n.pending and dict(
            action=n.pending.action, reason=n.pending.reason,
            terms={t: getattr(n.pending.offer, t) for t in TERMS} if n.pending.offer else None,
            message=offer_message(n.pending.offer) if n.pending.action == 'counter' else None)
        result['negotiation'] = dict(
            version=row['version'], status=n.status, round=n.round, rounds=n.rounds, pending=pending,
            history=[{**h, 'score': score(h['terms'])} for h in n.history],
            agreed={t: getattr(n.agreed, t) for t in TERMS} if n.agreed else None)
        if n.agreed and contracts['final'] and contracts['final']['terms']:
            report = final_check(n.agreed, Terms(**contracts['final']['terms']), policy)
            result['report'] = report.as_dict() | {'message': correction_request(report)}
    result['events'] = db.execute('select at, actor, what from events where deal_id = %s order by id',
                                  (deal_id,)).fetchall()
    return result


def create_app(pool: ConnectionPool | None = None) -> FastAPI:
    own_pool = pool is None
    pool = pool or connect()

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        yield
        if own_pool:
            pool.close()

    app = FastAPI(title='PactLens', lifespan=lifespan)
    hosts = os.environ.get('PACTLENS_HOSTS', 'localhost,127.0.0.1').split(',')
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts)

    @app.middleware('http')
    async def protect(request: Request, call_next):
        """Refuse changes sent by other websites, and set safe headers."""
        origin = request.headers.get('origin')
        if request.method not in ('GET', 'HEAD') and origin and (
                urlsplit(origin).netloc != request.headers.get('host')):
            return JSONResponse({'detail': 'Requests from other sites are not allowed.'}, 403)
        response = await call_next(request)
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Referrer-Policy'] = 'no-referrer'
        if not request.url.path.startswith(('/docs', '/openapi')):
            response.headers['Content-Security-Policy'] = (
                "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
                "font-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        return response

    @app.exception_handler(ValueError)
    async def bad_value(_: Request, error: ValueError):
        return JSONResponse({'detail': str(error)}, 422)

    @app.get('/api/health')
    def health() -> dict:
        with pool.connection() as db:
            db.execute('select 1')
        return {'ok': True}

    @app.get('/api/deals')
    def list_deals() -> list[dict]:
        with pool.connection() as db:
            return db.execute(
                """select d.id, d.name, d.sample, d.created_at, n.state->>'status' as negotiation,
                          exists(select 1 from contracts c
                                 where c.deal_id = d.id and c.kind = 'final') as final
                   from deals d left join negotiations n on n.deal_id = d.id
                   order by d.created_at desc limit 100""").fetchall()

    @app.post('/api/deals', status_code=201)
    def create_deal(body: DealIn) -> dict:
        with pool.connection() as db:
            deal = _create(db, body.name, Policy(**body.policy.model_dump()),
                           _goals(body.goals.model_dump()))
            return _view(db, deal)

    @app.post('/api/deals/sample', status_code=201)
    def create_sample() -> dict:
        with pool.connection() as db:
            deal = _create(db, sample.NAME, sample.POLICY, sample.GOALS, is_sample=True)
            _add_contract(db, deal, 'first', sample.FIRST.name, sample.FIRST.read_bytes())
            return _view(db, deal)

    @app.get('/api/deals/{deal_id}')
    def get_deal(deal_id: UUID) -> dict:
        with pool.connection() as db:
            return _view(db, deal_id)

    @app.delete('/api/deals/{deal_id}', status_code=204)
    def delete_deal(deal_id: UUID) -> None:
        """Delete a deal with its contracts and history."""
        with pool.connection() as db:
            _deal(db, deal_id)
            db.execute('delete from deals where id = %s', (deal_id,))

    def check_can_add(db: Connection, deal_id: UUID, kind: str) -> dict:
        deal = db.execute('select * from deals where id = %s for update', (deal_id,)).fetchone()
        if deal is None:
            raise HTTPException(404, 'This deal does not exist.')
        row = db.execute("select state->>'status' as status from negotiations where deal_id = %s",
                         (deal_id,)).fetchone()
        if kind == 'first' and row:
            raise HTTPException(409, 'The negotiation has started, so the first contract cannot change.')
        if kind == 'final' and (row is None or row['status'] != 'agreed'):
            raise HTTPException(409, 'Agree the deal before adding the final contract.')
        return deal

    @app.post('/api/deals/{deal_id}/contracts/{kind}', status_code=201)
    def add_contract(deal_id: UUID, kind: Literal['first', 'final'],
                     file: Annotated[UploadFile, File()]) -> dict:
        pdf = file.file.read(MAX_BYTES + 1)
        if len(pdf) > MAX_BYTES:
            raise HTTPException(413, 'The file is larger than 10 MB.')
        if not pdf.startswith(b'%PDF-'):
            raise HTTPException(415, 'Choose a PDF file.')
        name = ''.join(c for c in Path(file.filename or '').name if c.isprintable())[:120] or 'contract.pdf'
        with pool.connection() as db:
            check_can_add(db, deal_id, kind)
            _add_contract(db, deal_id, kind, name, pdf)
            return _view(db, deal_id)

    @app.post('/api/deals/{deal_id}/sample-final', status_code=201)
    def add_sample_final(deal_id: UUID) -> dict:
        with pool.connection() as db:
            if not check_can_add(db, deal_id, 'final')['sample']:
                raise HTTPException(409, 'Only the sample deal has a sample contract.')
            _add_contract(db, deal_id, 'final', sample.FINAL.name, sample.FINAL.read_bytes())
            return _view(db, deal_id)

    @app.get('/api/deals/{deal_id}/contracts/{contract_id}/pages/{number}')
    def get_page(deal_id: UUID, contract_id: UUID, number: int) -> dict:
        if not 1 <= number <= 10_000:
            raise HTTPException(404, 'This page does not exist.')
        with pool.connection() as db:
            row = db.execute("""select pages->>%s as text, jsonb_array_length(pages) as pages, filename
                                from contracts where id = %s and deal_id = %s""",
                             (number - 1, contract_id, deal_id)).fetchone()
        if row is None or row['text'] is None:
            raise HTTPException(404, 'This page does not exist.')
        return row | {'number': number}

    @app.post('/api/deals/{deal_id}/negotiation', status_code=201)
    def start_negotiation(deal_id: UUID, body: StartIn) -> dict:
        with pool.connection() as db:
            deal = db.execute('select * from deals where id = %s for update', (deal_id,)).fetchone()
            if deal is None:
                raise HTTPException(404, 'This deal does not exist.')
            first = _latest(db, deal_id, 'first')
            if not first or not first['terms']:
                raise HTTPException(409, 'Wait until the first contract has been read.')
            rounds = sample.ROUNDS if deal['sample'] else body.rounds
            n = Negotiation(Policy(**deal['policy']), _goals(deal['goals']), Terms(**first['terms']), rounds)
            n.decide()
            added = db.execute("""insert into negotiations (deal_id, state) values (%s, %s::jsonb)
                                  on conflict do nothing""", (deal_id, n.save())).rowcount
            if not added:
                raise HTTPException(409, 'The negotiation has already started.')
            _log(db, deal_id, 'You', 'Started the negotiation')
            return _view(db, deal_id)

    @app.post('/api/deals/{deal_id}/negotiation/approve')
    def approve(deal_id: UUID, body: ApprovalIn) -> dict:
        def change(n: Negotiation) -> None:
            if n.status != 'waiting_for_approval':
                raise HTTPException(409, 'There is nothing to approve now.')
            number, action = n.round, n.approve(body.name).action
            _log(db, deal_id, body.name, {
                'counter': f'Approved offer {number}',
                'accept': 'Approved the vendor’s offer. The deal is agreed',
                'stop': 'Approved ending the negotiation without a deal'}[action])

        with pool.connection() as db:
            _change_negotiation(db, deal_id, body.version, change)
            return _view(db, deal_id)

    def record_reply(db: Connection, deal_id: UUID, n: Negotiation, reply: Terms | None) -> None:
        if n.status != 'waiting_for_vendor':
            raise HTTPException(409, 'No offer is waiting for a reply.')
        n.receive(reply)
        _log(db, deal_id, 'Vendor', 'Sent new terms' if reply else 'Accepted the offer. The deal is agreed')

    @app.post('/api/deals/{deal_id}/negotiation/reply')
    def reply(deal_id: UUID, body: ReplyIn) -> dict:
        if body.accepted == (body.terms is not None):
            raise HTTPException(422, 'Say either that the vendor accepted, or which terms they sent.')
        terms = Terms(**body.terms.model_dump()) if body.terms else None
        with pool.connection() as db:
            _change_negotiation(db, deal_id, body.version, lambda n: record_reply(db, deal_id, n, terms))
            return _view(db, deal_id)

    @app.post('/api/deals/{deal_id}/negotiation/practice-reply')
    def practice_reply(deal_id: UUID, body: VersionIn) -> dict:
        """The sample deal's vendor is simulated, so the flow can be tried without a real one."""
        def change(n: Negotiation) -> None:
            if n.status != 'waiting_for_vendor':
                raise HTTPException(409, 'No offer is waiting for a reply.')
            offer = Terms(**n.history[-1]['terms'])
            record_reply(db, deal_id, n, sample.VENDOR.reply(offer, min(n.round, sample.VENDOR.rounds)))

        with pool.connection() as db:
            if not _deal(db, deal_id)['sample']:
                raise HTTPException(409, 'Only the sample deal has a practice vendor.')
            _change_negotiation(db, deal_id, body.version, change)
            return _view(db, deal_id)

    if SITE.is_dir():
        app.mount('/', StaticFiles(directory=SITE, html=True), name='site')
    return app
