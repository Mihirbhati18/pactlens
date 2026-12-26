"""One door for every model call: cached, logged, paced and capped.

The free plan allows 100 requests a day and 8,000 tokens a minute for each model, and the account is
shared with other projects, so PactLens also keeps its own daily token cap.
"""
import hashlib
import json
import os
import time
import urllib.request
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError

URL = 'https://api.groq.com/openai/v1/chat/completions'
MODEL = 'openai/gpt-oss-120b'
TOKENS_PER_MINUTE = 8000
DEFAULT_DAILY_TOKENS = 100_000
TYPICAL_ANSWER = 1200
MAX_WAIT = 65


class QuotaReached(RuntimeError):
    """Stop now. Finished calls are cached, so running again later continues from here."""


class ModelError(RuntimeError):
    """The request was refused or the answer was unusable. This is the method's own failure."""


class RefusedAnswer(ModelError):
    """The model answered, but the provider refused the answer because it did not fit the schema."""


class Unavailable(RuntimeError):
    """The network or provider is down. It says nothing about the method, so it must not be scored."""


def post(body: bytes, key: str) -> dict:
    request = urllib.request.Request(URL, data=body, headers={
        'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json', 'User-Agent': 'PactLens/0.2'})
    with urllib.request.urlopen(request, timeout=120) as response:
        return json.load(response)


class Client:
    def __init__(self, folder: Path = Path('runs'), model: str = MODEL, daily_tokens: int | None = None,
                 send: Callable[[bytes, str], dict] = post, sleep=time.sleep, clock=time.time):
        self.cache = folder / 'cache'
        self.log = folder / 'usage.jsonl'
        self.model = model
        self.daily_tokens = daily_tokens if daily_tokens is not None else int(
            os.environ.get('PACTLENS_DAILY_TOKENS', DEFAULT_DAILY_TOKENS))
        self.send, self.sleep, self.clock = send, sleep, clock
        self.cache.mkdir(parents=True, exist_ok=True)

    def used(self, seconds: float | None = None) -> int:
        """Tokens used today (UTC) by all models, or by this model in the last given seconds."""
        if not self.log.exists():
            return 0
        now = self.clock()
        start = now - seconds if seconds else now - now % 86_400
        rows = map(json.loads, self.log.read_text(encoding='utf8').splitlines())
        return sum(r['tokens'] for r in rows
                   if r['time'] >= start and (seconds is None or r['model'] == self.model))

    def _reserve(self, need: int) -> None:
        if need > TOKENS_PER_MINUTE:
            raise ModelError(f'Request needs about {need} tokens, over the limit of {TOKENS_PER_MINUTE}')
        if self.used() + need > self.daily_tokens:
            raise QuotaReached(f'Daily cap: {self.used()} of {self.daily_tokens} tokens used')
        for _ in range(7):
            if self.used(60) + need <= TOKENS_PER_MINUTE:
                return
            self.sleep(10)

    def ask(self, system: str, data: dict, schema: dict, max_tokens: int = 2500) -> dict:
        """Return {answer, usage, seconds, cached}. The cache key is the whole request."""
        request = dict(
            model=self.model, temperature=0, reasoning_effort='low', max_completion_tokens=max_tokens,
            messages=[{'role': 'system', 'content': system},
                      {'role': 'user', 'content': json.dumps(data, ensure_ascii=False)}],
            response_format={'type': 'json_schema',
                             'json_schema': {'name': 'result', 'strict': True, 'schema': schema}})
        body = json.dumps(request, sort_keys=True).encode()
        path = self.cache / (hashlib.sha256(body).hexdigest() + '.json')
        if path.exists():
            return {**json.loads(path.read_text(encoding='utf8')), 'cached': True}
        key = os.environ.get('GROQ_API_KEY')
        if not key:
            raise ModelError('GROQ_API_KEY is not set')
        need = len(body) // 4 + min(max_tokens, TYPICAL_ANSWER)
        self._reserve(need)
        record = self._attempt(body, key, need)
        temporary = path.with_suffix('.tmp')
        temporary.write_text(json.dumps(record, indent=1), encoding='utf8')
        temporary.replace(path)
        return {**record, 'cached': False}

    def _attempt(self, body: bytes, key: str, need: int, tries: int = 3) -> dict:
        problem = ''
        for attempt in range(tries):
            started = time.monotonic()
            try:
                result = self.send(body, key)
            except HTTPError as error:
                problem = f'HTTP {error.code}'
                if error.code == 429:
                    wait = float(error.headers.get('Retry-After') or MAX_WAIT)
                    if wait > MAX_WAIT:
                        raise QuotaReached(f'Provider limit reached, retry in {wait:.0f} s') from None
                elif error.code >= 500:
                    wait = 2 ** (attempt + 1)
                else:
                    details = error.read().decode(errors='replace')
                    if 'failed_generation' in details:  # the model did answer, but no usage is reported
                        self._record({'total_tokens': need})
                        raise RefusedAnswer(f'{problem}: {details[:600]}') from None
                    raise ModelError(f'{problem}: {details[:600]}') from None
                self.sleep(wait)
                continue
            except (URLError, TimeoutError) as error:
                problem = f'Network error: {error}'
                self.sleep(2 ** (attempt + 1))
                continue
            usage = result.get('usage', {})
            self._record(usage)
            choice = result['choices'][0]
            try:
                if choice['finish_reason'] != 'stop':
                    raise ValueError(f'finish reason {choice["finish_reason"]}')
                return dict(answer=json.loads(choice['message']['content']), model=result.get('model'),
                            usage=usage, seconds=round(time.monotonic() - started, 2))
            except ValueError as error:
                raise ModelError(f'Unusable answer: {error}') from None
        raise Unavailable(f'Gave up after {tries} tries. {problem}')

    def _record(self, usage: dict) -> None:
        now = self.clock()
        row = dict(time=now, at=datetime.fromtimestamp(now, timezone.utc).isoformat(timespec='seconds'),
                   model=self.model, tokens=usage.get('total_tokens', 0))
        with self.log.open('a', encoding='utf8') as file:
            file.write(json.dumps(row) + '\n')
