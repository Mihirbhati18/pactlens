import json
from email.message import Message
from io import BytesIO
from urllib.error import HTTPError, URLError

import pytest

from pactlens.llm import Client, ModelError, QuotaReached, Unavailable


def reply(content='{"ok": true}', tokens=100, finish='stop'):
    return dict(model='m', usage=dict(total_tokens=tokens),
                choices=[dict(finish_reason=finish, message=dict(content=content))])


def http_error(code, retry_after=None, body=b'details'):
    headers = Message()
    if retry_after is not None:
        headers['Retry-After'] = str(retry_after)
    return HTTPError('url', code, 'error', headers, BytesIO(body))


@pytest.fixture
def make(tmp_path, monkeypatch):
    monkeypatch.setenv('GROQ_API_KEY', 'test-key')

    def build(*responses, daily=100_000, now=1_000_000.0):
        queue, state = list(responses), dict(now=now, sent=0, waits=[])

        def send(body, key):
            state['sent'] += 1
            item = queue.pop(0)
            if isinstance(item, Exception):
                raise item
            return item

        def sleep(seconds):
            state['waits'].append(seconds)
            state['now'] += seconds

        return Client(tmp_path, daily_tokens=daily, send=send, sleep=sleep, clock=lambda: state['now']), state
    return build


def test_same_request_is_sent_once_and_any_change_is_new(make):
    client, state = make(reply(), reply())
    assert client.ask('rules', {'a': 1}, {})['cached'] is False
    assert client.ask('rules', {'a': 1}, {})['cached'] is True
    client.ask('new rules', {'a': 1}, {})
    assert state['sent'] == 2


def test_daily_cap_stops_before_sending_and_resets_the_next_day(make):
    client, state = make(reply(tokens=900), reply(), daily=2100)
    client.ask('one', {}, {})
    with pytest.raises(QuotaReached):
        client.ask('two', {}, {})
    assert state['sent'] == 1
    assert client.ask('one', {}, {})['cached'] is True  # finished work stays available
    state['now'] += 86_400
    client.ask('two', {}, {})
    assert state['sent'] == 2


def test_waits_for_the_minute_limit(make):
    client, state = make(reply(tokens=7900), reply())
    client.ask('one', {}, {})
    client.ask('two', {}, {})
    assert sum(state['waits']) >= 60


def test_short_rate_limit_is_retried_and_long_one_stops(make):
    client, state = make(http_error(429, 5), reply())
    assert client.ask('one', {}, {})['answer'] == {'ok': True}
    assert state['waits'] == [5]
    client, _ = make(http_error(429, 900))
    with pytest.raises(QuotaReached):
        client.ask('two', {}, {})


def test_server_and_network_errors_are_retried_then_reported(make):
    client, state = make(http_error(503), URLError('down'), http_error(500))
    with pytest.raises(Unavailable, match='Gave up'):
        client.ask('one', {}, {})
    assert state['sent'] == 3


def test_bad_request_is_not_retried(make):
    client, state = make(http_error(400))
    with pytest.raises(ModelError, match='400'):
        client.ask('one', {}, {})
    assert state['sent'] == 1


@pytest.mark.parametrize('bad', [reply('not json'), reply(finish='length')])
def test_unusable_answers_cost_tokens_but_are_never_cached(make, bad):
    client, state = make(bad, reply())
    with pytest.raises(ModelError):
        client.ask('one', {}, {})
    assert client.used() == 100
    assert client.ask('one', {}, {})['cached'] is False


def test_key_is_never_written_to_disk(make, tmp_path):
    client, _ = make(reply())
    client.ask('one', {}, {})
    assert all('test-key' not in p.read_text() for p in tmp_path.rglob('*') if p.is_file())
    assert json.loads((tmp_path / 'usage.jsonl').read_text())['tokens'] == 100


def test_an_answer_refused_by_the_provider_counts_towards_the_cap(make):
    client, _ = make(http_error(400, body=b'{"error": {"failed_generation": "{}"}}'), http_error(400))
    with pytest.raises(ModelError, match='failed_generation'):
        client.ask('one', {}, {})
    used = client.used()
    assert used > 0
    with pytest.raises(ModelError):
        client.ask('one', {}, {})
    assert client.used() == used  # a request refused before any answer costs nothing
