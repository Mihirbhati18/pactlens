"""Who can open deals and upload. These need the same test database as test_web.py."""
import socket
import threading
import time
from dataclasses import asdict
from uuid import uuid4

import pytest

pytest.importorskip('fastapi')

from fastapi.testclient import TestClient  # noqa: E402
from test_web import FIRST, LAST, new_deal, pool, pytestmark, reads, upload  # noqa: E402, F401

from pactlens.evidence import read_pdf  # noqa: E402
from pactlens.web import queue, sample, smoke, worker  # noqa: E402
from pactlens.web.access import COOKIE, WRONG_CODES_PER_HOUR, Settings  # noqa: E402
from pactlens.web.api import create_app  # noqa: E402

CODE = 'correct-horse-battery'
HOST = 'demo.example'


@pytest.fixture
def site(pool):  # noqa: F811
    with pool.connection() as db:
        db.execute('truncate visitors, deals, uses cascade')

    def browser(app=None, **settings):
        """A new browser on a public server."""
        app = app or create_app(pool, Settings(**(dict(hosts=(HOST,), code=CODE) | settings)))
        return TestClient(app, base_url=f'https://{HOST}')
    return browser


def unlock(web, code=CODE):
    return web.post('/api/access', json=dict(code=code))


def test_another_visitor_cannot_reach_a_deal_through_any_route(site):
    mine = site()
    deal = mine.post('/api/deals/sample').json()['id']
    other = site(mine.app)
    other.post('/api/deals/sample')
    bodies = {'approve': dict(version=1, name='X'), 'reply': dict(version=1, accepted=True),
              'practice-reply': dict(version=1), 'negotiation': {}}
    tried = 0
    for path, methods in mine.app.openapi()['paths'].items():
        if '{deal_id}' not in path:
            continue
        url = path.format(deal_id=deal, kind='first', contract_id=uuid4(), number=1)
        for method in methods:
            send = dict(files={'file': ('a.pdf', b'%PDF-1.4')}) if path.endswith('{kind}') else dict(
                json=bodies.get(path.split('/')[-1])) if method == 'post' else {}
            for web in (other, site(mine.app)):
                assert web.request(method, url, **send).status_code == 404, (method, path)
            tried += 1
    assert tried == 9
    assert len(mine.get('/api/deals').json()) == 1 and mine.get(f'/api/deals/{deal}').status_code == 200


def test_the_cookie_is_protected_and_only_its_hash_is_stored(site, pool):  # noqa: F811
    web = site()
    assert COOKIE not in web.get('/api/deals').cookies  # looking around sets nothing
    header = web.post('/api/deals/sample').headers['set-cookie']
    assert all(flag in header for flag in ('HttpOnly', 'Secure', 'SameSite=strict'))
    with pool.connection() as db:
        assert db.execute('select id from visitors').fetchone()['id'] not in header
    chosen = site(web.app)
    chosen.cookies.set(COOKIE, 'chosen-by-someone-else')
    assert COOKIE in chosen.post('/api/deals/sample').cookies


def test_uploading_needs_the_code_and_changing_it_locks_again(site, pool):  # noqa: F811
    web = site()
    deal = new_deal(web).json()['id']
    assert upload(web, deal).status_code == 403
    assert unlock(web, 'wrong').status_code == 403
    assert not web.get('/api/access').json()['unlocked']
    assert unlock(web, f' {CODE} ').json()['unlocked']
    assert upload(web, deal).status_code == 201
    web.app = create_app(pool, Settings((HOST,), 'another-long-code'))
    moved = TestClient(web.app, base_url=f'https://{HOST}', cookies=dict(web.cookies))
    assert moved.get(f'/api/deals/{deal}').status_code == 200
    assert upload(moved, deal).status_code == 403


def test_a_public_server_without_a_code_refuses_uploads(site):
    web = site(code=None)
    assert web.get('/api/access').json()['uploads'] == 'closed'
    assert upload(web, new_deal(web).json()['id']).status_code == 403
    assert unlock(web, '').status_code == 403
    assert Settings().uploads == 'open' and not Settings().public
    with pytest.raises(ValueError):
        Settings(code='short')


def test_deleting_deals_does_not_give_uploads_back(site):
    web = site(daily_uploads=2)
    unlock(web)
    for expected in (201, 201, 429):
        deal = new_deal(web).json()['id']
        assert upload(web, deal).status_code == expected
        web.delete(f'/api/deals/{deal}')
    assert web.post('/api/deals/sample').status_code == 201


def test_everyone_can_upload_a_few_contracts_a_day(site):
    web = site(code=None, limited=True, daily_uploads=3)
    seen = web.get('/api/access').json()
    assert (seen['uploads'], seen['unlocked'], seen['left'], seen['max_pages']) == ('limited', True, 2, 15)
    deal = new_deal(web).json()['id']
    assert [upload(web, deal).status_code for _ in range(3)] == [201, 201, 429]
    assert web.get('/api/access').json()['left'] == 0
    other, third = site(web.app), site(web.app)
    deal = new_deal(other).json()['id']
    assert other.get('/api/access').json()['left'] == 1  # one is left of the three for everyone
    assert [upload(other, deal).status_code for _ in range(2)] == [201, 429]
    assert upload(third, new_deal(third).json()['id']).status_code == 429
    assert third.post('/api/deals/sample').status_code == 201


def test_uploads_open_again_the_next_day(site, pool):  # noqa: F811
    web = site(code=None, limited=True)
    deal = new_deal(web).json()['id']
    assert [upload(web, deal).status_code for _ in range(3)] == [201, 201, 429]
    with pool.connection() as db:
        db.execute("update uses set at = at - interval '25 hours'")
    assert upload(web, deal).status_code == 201


def test_a_refused_file_does_not_use_up_an_upload(site):
    web = site(code=None, limited=True)
    deal = new_deal(web).json()['id']
    file = {'file': ('a.pdf', b'not a pdf')}
    assert web.post(f'/api/deals/{deal}/contracts/first', files=file).status_code == 415
    assert web.get('/api/access').json()['left'] == 2


def test_open_uploads_need_the_setting_and_a_key(monkeypatch):
    for name in ('PACTLENS_ACCESS_CODE', 'GROQ_API_KEY', 'PACTLENS_UPLOADS'):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv('PACTLENS_HOSTS', HOST)
    monkeypatch.setenv('PACTLENS_INLINE_WORKER', '1')
    assert Settings.from_env().uploads == 'closed'
    monkeypatch.setenv('PACTLENS_UPLOADS', 'limited')
    assert Settings.from_env().uploads == 'closed'
    monkeypatch.setenv('GROQ_API_KEY', 'not-a-real-key')
    assert Settings.from_env().uploads == 'limited' and Settings.from_env().max_pages == 15
    monkeypatch.setenv('PACTLENS_ACCESS_CODE', CODE)
    assert Settings.from_env().uploads == 'code' and Settings.from_env().max_pages == 100


def test_a_long_contract_is_refused_before_the_model_is_asked(site, pool):  # noqa: F811
    web = site(code=None, limited=True)
    deal = new_deal(web).json()['id']
    upload(web, deal)
    pages = len(read_pdf(sample.FIRST))

    def never(_):
        raise AssertionError('the model was asked')
    assert worker.work_once(pool, never, max_pages=pages - 1)
    first = web.get(f'/api/deals/{deal}').json()['first']
    assert first['status'] == 'failed' and f'The limit is {pages - 1}' in first['note']


def test_the_test_contract_can_be_downloaded_and_read(site):
    reply = site().get('/api/test-contract')
    assert reply.headers['content-type'] == 'application/pdf'
    assert 'attachment' in reply.headers['content-disposition']
    pages = worker.read_file(reply.content, 15)
    assert 'INR 9,60,000' in pages[0] and any('INR 72,000' in p for p in pages)


def test_guessing_codes_is_stopped(site):
    web = site()
    assert {unlock(web, f'guess {i}').status_code for i in range(WRONG_CODES_PER_HOUR)} == {403}
    assert unlock(web).status_code == 429


def test_old_deals_are_deleted_only_on_a_public_server(site, pool):  # noqa: F811
    web = site()
    deal = web.post('/api/deals/sample').json()['id']
    with pool.connection() as db:
        db.execute("update deals set created_at = now() - interval '8 days'")
    TestClient(create_app(pool, Settings()), base_url='http://localhost').post('/api/deals/sample')
    assert web.get(f'/api/deals/{deal}').status_code == 200
    site(web.app).post('/api/deals/sample')
    assert web.get(f'/api/deals/{deal}').status_code == 404


def test_one_visitor_cannot_fill_the_server(site):
    web = site()
    assert [web.post('/api/deals/sample').status_code for _ in range(21)] == [201] * 20 + [429]
    assert site(web.app).post('/api/deals/sample').status_code == 201


def test_large_requests_are_refused_before_they_are_read(site):
    web = site()
    assert web.post('/api/access', content=b'x' * 70_000).status_code == 413
    assert web.post('/api/access', content=iter([b'{}'])).status_code == 411


def test_the_sample_is_read_from_saved_answers_without_a_key(tmp_path, monkeypatch):
    first, final = read_pdf(sample.FIRST), read_pdf(sample.FINAL)
    sample.save_answers(tmp_path / 'runs' / 'cache')
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv('GROQ_API_KEY', raising=False)
    values = {k: v for k, v in asdict(sample.OPENING).items()}
    assert {k: getattr(worker.read_terms(first), k) for k in values} == values
    assert {k: getattr(worker.read_terms(final), k) for k in values} == values | asdict(sample.AGREED) | {
        'extra': 75_000_00}


def test_an_idle_worker_sleeps_until_it_is_needed(site, pool):  # noqa: F811
    web = site()
    with pool.connection() as db:
        assert queue.next_due(db) is None
    web.post('/api/deals/sample')
    with pool.connection() as db:
        assert queue.next_due(db) < 1
        db.execute("update jobs set run_after = now() + interval '1 hour'")
        assert 3500 < queue.next_due(db) < 3601


def test_the_whole_sample_on_a_running_server(site, pool, monkeypatch):  # noqa: F811
    """A real server on a real port, with the worker inside it, checked by the same script as a deployment."""
    import uvicorn

    monkeypatch.setattr(worker.run, '__defaults__',
                        (None, lambda pages: LAST if 'INR 900,000' in ' '.join(pages) else FIRST))
    with socket.socket() as free:
        free.bind(('127.0.0.1', 0))
        port = free.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(create_app(pool, Settings(worker=True)), port=port,
                                           log_level='warning'))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(.05)
    started = time.monotonic()
    if not (sample.Path('web') / 'dist').is_dir():
        monkeypatch.setattr(smoke.Browser, 'site', lambda self: None)
    assert 'works' in smoke.check(f'http://127.0.0.1:{port}')
    assert time.monotonic() - started < 20
    server.should_exit = True
    thread.join(10)
    assert not thread.is_alive()
