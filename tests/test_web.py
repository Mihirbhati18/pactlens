"""These run against a real PostgreSQL. Set PACTLENS_TEST_DATABASE_URL to a database ending in _test."""
import os
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest

pytest.importorskip('fastapi')
URL = os.environ.get('PACTLENS_TEST_DATABASE_URL')
pytestmark = pytest.mark.skipif(not URL, reason='PACTLENS_TEST_DATABASE_URL is not set')

from dataclasses import asdict, replace  # noqa: E402

from fastapi.testclient import TestClient  # noqa: E402

from pactlens.benchmark.demo import FINAL  # noqa: E402
from pactlens.extraction import Terms  # noqa: E402
from pactlens.llm import ModelError, QuotaReached, Unavailable  # noqa: E402
from pactlens.web import queue, sample  # noqa: E402
from pactlens.web.api import create_app  # noqa: E402
from pactlens.web.db import connect  # noqa: E402
from pactlens.web.worker import work_once  # noqa: E402

PDF = sample.FIRST.read_bytes()


@pytest.fixture(scope='module')
def pool():
    assert URL.split('?')[0].endswith('_test'), 'Refusing to empty a database that is not for tests'
    with connect(URL) as pool:
        yield pool


@pytest.fixture
def web(pool):
    with pool.connection() as db:
        db.execute('truncate visitors, deals, uses cascade')
    return TestClient(create_app(pool), base_url='http://localhost')


def reads(terms):
    return lambda pages: terms


def with_evidence(offer):
    return replace(offer.terms(), evidence={'extra': [dict(page=6, quote='x')]})


FIRST = with_evidence(sample.OPENING)
LAST = Terms(**asdict(FINAL), evidence={'extra': [dict(page=6, quote='INR 75,000 per year')]})


def new_deal(web, **changes):
    body = dict(name='CRM', policy=asdict(sample.POLICY), goals=asdict(sample.GOALS)) | changes
    return web.post('/api/deals', json=body)


def upload(web, deal, kind='first', pdf=PDF, name='contract.pdf'):
    return web.post(f'/api/deals/{deal}/contracts/{kind}', files={'file': (name, pdf, 'application/pdf')})


def approve(web, view, name='Mihir'):
    return web.post(f"/api/deals/{view['id']}/negotiation/approve",
                    json=dict(version=view['negotiation']['version'], name=name))


def sample_until_agreed(web, pool):
    view = web.post('/api/deals/sample').json()
    assert work_once(pool, reads(FIRST))
    view = web.post(f"/api/deals/{view['id']}/negotiation", json={}).json()
    while view['negotiation']['status'] != 'agreed':
        view = approve(web, view).json()
        if view['negotiation']['status'] == 'waiting_for_vendor':
            view = web.post(f"/api/deals/{view['id']}/negotiation/practice-reply",
                            json=dict(version=view['negotiation']['version'])).json()
    return view


def test_the_whole_sample_from_first_contract_to_broken_promise(web, pool):
    view = sample_until_agreed(web, pool)
    assert view['assessment']['outcome'] == 'fail'
    assert view['negotiation']['agreed'] == asdict(sample.AGREED)
    assert view['report'] is None
    web.post(f"/api/deals/{view['id']}/sample-final")
    assert work_once(pool, reads(LAST))
    view = web.get(f"/api/deals/{view['id']}").json()
    assert view['report']['recommendation'] == 'do_not_approve'
    assert view['report']['impact']['extra_cost'] == 225_000_00
    assert view['report']['assessment']['first_year_over'] == 2
    assert 'INR 75,000 a year (page 6)' in view['report']['message']
    assert [e['actor'] for e in view['events']].count('Mihir') == 5
    page = web.get(f"/api/deals/{view['id']}/contracts/{view['final']['id']}/pages/6").json()
    assert 'INR 75,000 per year' in ' '.join(page['text'].split()) and page['pages'] == 8


def test_a_corrected_final_contract_replaces_the_first_result(web, pool):
    view = sample_until_agreed(web, pool)
    for terms, expected in ((LAST, 'do_not_approve'), (replace(LAST, extra=0), 'matches')):
        upload(web, view['id'], 'final')
        work_once(pool, reads(terms))
        assert web.get(f"/api/deals/{view['id']}").json()['report']['recommendation'] == expected


def test_approving_twice_counts_once(web, pool):
    view = web.post('/api/deals/sample').json()
    work_once(pool, reads(FIRST))
    view = web.post(f"/api/deals/{view['id']}/negotiation", json={}).json()
    with ThreadPoolExecutor(4) as many:
        codes = sorted(r.status_code for r in many.map(lambda _: approve(web, view), range(4)))
    assert codes == [200, 409, 409, 409]
    assert len(web.get(f"/api/deals/{view['id']}").json()['negotiation']['history']) == 1


def test_steps_out_of_order_are_refused(web, pool):
    deal = new_deal(web).json()['id']
    assert web.post(f'/api/deals/{deal}/negotiation', json={}).status_code == 409
    assert upload(web, deal, 'final').status_code == 409
    early = web.post(f'/api/deals/{deal}/negotiation/approve', json=dict(version=1, name='A'))
    assert early.status_code == 409
    upload(web, deal)
    work_once(pool, reads(FIRST))
    view = web.post(f'/api/deals/{deal}/negotiation', json={}).json()
    assert web.post(f'/api/deals/{deal}/negotiation', json={}).status_code == 409
    assert upload(web, deal).status_code == 409
    reply = dict(version=view['negotiation']['version'], accepted=True)
    assert web.post(f'/api/deals/{deal}/negotiation/reply', json=reply).status_code == 409
    assert web.post(f'/api/deals/{deal}/negotiation/practice-reply', json=dict(version=1)).status_code == 409
    assert web.post(f'/api/deals/{deal}/sample-final').status_code == 409


def test_a_real_vendor_reply_can_be_typed_in(web, pool):
    deal = new_deal(web).json()['id']
    upload(web, deal)
    work_once(pool, reads(FIRST))
    view = approve(web, web.post(f'/api/deals/{deal}/negotiation', json={}).json()).json()
    url, version = f'/api/deals/{deal}/negotiation/reply', view['negotiation']['version']
    terms = asdict(sample.GOALS.target)
    for bad in (dict(), dict(accepted=True, terms=terms), dict(terms=terms | {'base': -1}),
                dict(terms=terms | {'base': 1.5}), dict(terms={'base': 1})):
        assert web.post(url, json=dict(version=version) | bad).status_code == 422
    view = web.post(url, json=dict(version=version, terms=terms)).json()
    assert view['negotiation']['pending']['action'] == 'accept'
    assert approve(web, view).json()['negotiation']['agreed'] == terms


def test_bad_deals_are_refused_with_a_reason(web):
    goals = asdict(sample.GOALS)
    assert 'target length' in new_deal(web, goals=goals | {'lengths': [12]}).json()['detail']
    dear = goals | {'target': goals['target'] | {'base': 2_000_000_00}}
    assert new_deal(web, goals=dear).status_code == 422
    assert new_deal(web, name='  ').status_code == 422
    assert new_deal(web, surprise=1).status_code == 422
    assert web.get('/api/deals').json() == []


def test_bad_files_are_refused(web, pool):
    deal = new_deal(web).json()['id']
    assert upload(web, deal, pdf=b'<html>').status_code == 415
    assert upload(web, deal, pdf=b'%PDF-' + b'0' * (10 * 1024 * 1024)).status_code == 413
    assert upload(web, uuid4()).status_code == 404
    assert upload(web, deal, pdf=b'%PDF-1.4 broken', name='../../evil.pdf').status_code == 201
    work_once(pool, reads(FIRST))
    first = web.get(f'/api/deals/{deal}').json()['first']
    assert first['status'] == 'failed' and 'No text could be read' in first['note']
    assert first['filename'] == 'evil.pdf'


def test_other_sites_and_hosts_are_refused(web):
    assert web.post('/api/deals/sample', headers={'Origin': 'https://evil.example'}).status_code == 403
    assert web.post('/api/deals/sample', headers={'Origin': 'http://localhost'}).status_code == 201
    assert web.get('/api/deals', headers={'Host': 'evil.example'}).status_code == 400


def test_deleting_a_deal_removes_its_contracts(web, pool):
    deal = web.post('/api/deals/sample').json()['id']
    assert web.delete(f'/api/deals/{deal}').status_code == 204
    assert web.get(f'/api/deals/{deal}').status_code == 404
    with pool.connection() as db:
        for table in ('contracts', 'jobs', 'events', 'negotiations'):
            assert db.execute(f'select count(*) as n from {table}').fetchone()['n'] == 0


def raises(error):
    def read(pages):
        raise error
    return read


def job(pool):
    with pool.connection() as db:
        return db.execute("""select *, run_after > now() as later,
                             extract(epoch from run_after - now()) as wait from jobs""").fetchone()


def ready(pool):
    with pool.connection() as db:
        db.execute('update jobs set run_after = now()')


@pytest.mark.parametrize('error', [Unavailable('down'), ModelError('bad'), RuntimeError('bug')])
def test_a_failing_read_is_tried_three_times(web, pool, error):
    web.post('/api/deals/sample')
    for attempt in range(1, 4):
        ready(pool)
        assert work_once(pool, raises(error))
        row = job(pool)
        assert (row['attempts'], row['status']) == (attempt, 'failed' if attempt == 3 else 'queued')
    ready(pool)
    assert not work_once(pool, reads(FIRST))


def test_waiting_for_quota_never_uses_up_the_attempts(web, pool):
    web.post('/api/deals/sample')
    for _ in range(5):
        ready(pool)
        work_once(pool, raises(QuotaReached('cap')))
    row = job(pool)
    assert (row['status'], row['attempts']) == ('queued', 0) and row['wait'] > 1700
    assert 'daily AI limit' in row['note']


def test_workers_never_take_the_same_job(web, pool):
    for _ in range(6):
        web.post('/api/deals/sample')

    def claim(_):
        with pool.connection() as db:
            return queue.claim(db, uuid4())

    with ThreadPoolExecutor(8) as many:
        jobs = [j for j in many.map(claim, range(12)) if j]
    assert len(jobs) == len({j.contract_id for j in jobs}) == 6


def test_a_dead_workers_job_is_taken_over_and_its_late_result_ignored(web, pool):
    web.post('/api/deals/sample')
    with pool.connection() as db:
        dead = queue.claim(db, uuid4())
        assert queue.claim(db, uuid4()) is None
    with pool.connection() as db:
        db.execute("update jobs set lease_until = now() - interval '1 second'")
    assert work_once(pool, reads(FIRST))
    with pool.connection() as db:
        assert queue.finish(db, dead, ['late'], '{}') is False
        queue.fail(db, dead, 'late')
        assert db.execute('select terms from contracts').fetchone()['terms']['base'] == sample.OPENING.base
    assert job(pool)['status'] == 'done'


def test_a_job_that_keeps_killing_its_worker_is_given_up(web, pool):
    web.post('/api/deals/sample')
    for _ in range(3):
        with pool.connection() as db:
            assert queue.claim(db, uuid4())
        with pool.connection() as db:
            db.execute("update jobs set lease_until = now() - interval '1 second'")
    with pool.connection() as db:
        assert queue.claim(db, uuid4()) is None
    assert job(pool)['status'] == 'failed'
