"""Who may open a deal, and who may upload a contract.

There are no accounts. Each browser gets a random secret in a cookie, and the database keeps only its hash.
Every upload uses a shared AI limit, so a public server refuses uploads, asks for an access code, or lets
everyone upload a few short contracts a day.
"""
import hmac
import os
import secrets
from dataclasses import dataclass
from hashlib import sha256

from fastapi import HTTPException, Request, Response
from psycopg import Connection

COOKIE = 'pactlens_visitor'
LOCAL = {'localhost', '127.0.0.1'}
SHORTEST_CODE = 12
WRONG_CODES_PER_HOUR = 50
UPLOADS_PER_VISITOR = 2  # a day, enough for the first and the final contract of one deal
PAGES, PAGES_LIMITED = 100, 15
DEALS_PER_VISITOR = 20
DEALS_IN_TOTAL = 1000


@dataclass(frozen=True)
class Settings:
    hosts: tuple[str, ...] = ('localhost', '127.0.0.1')
    code: str | None = None
    daily_uploads: int = 10
    keep_days: int = 7
    limited: bool = False  # everyone may upload to a public server, within the daily limits
    worker: bool = False  # read contracts inside the web server, for a host that runs only one process

    def __post_init__(self):
        if self.code and len(self.code) < SHORTEST_CODE:
            raise ValueError(f'PACTLENS_ACCESS_CODE needs at least {SHORTEST_CODE} characters')

    @property
    def public(self) -> bool:
        return not set(self.hosts) <= LOCAL

    @property
    def uploads(self) -> str:
        """open, code, limited or closed. A public server refuses uploads unless told otherwise."""
        return 'code' if self.code else 'open' if not self.public else 'limited' if self.limited else 'closed'

    @property
    def max_pages(self) -> int:
        return PAGES_LIMITED if self.uploads == 'limited' else PAGES

    @classmethod
    def from_env(cls) -> 'Settings':
        env = os.environ
        worker = env.get('PACTLENS_INLINE_WORKER') == '1'
        # Without a key this server could take a contract but never read it, so uploads stay closed.
        limited = env.get('PACTLENS_UPLOADS') == 'limited' and bool(env.get('GROQ_API_KEY') or not worker)
        return cls(tuple(h.strip() for h in (env.get('PACTLENS_HOSTS') or 'localhost,127.0.0.1').split(',')),
                   env.get('PACTLENS_ACCESS_CODE') or None, int(env.get('PACTLENS_DAILY_UPLOADS') or 10),
                   int(env.get('PACTLENS_KEEP_DAYS') or 7), limited, worker)


def _hash(text: str) -> str:
    return sha256(text.encode()).hexdigest()


def visitor(request: Request) -> str:
    """The hash of this browser's secret. Without a cookie it is empty, which owns nothing."""
    token = request.cookies.get(COOKIE)
    return _hash(token) if token else ''


def enter(db: Connection, request: Request, response: Response, settings: Settings) -> str:
    """This browser's visitor, created if needed. A secret we did not issue is replaced, never adopted."""
    known = visitor(request)
    if known and db.execute('select 1 from visitors where id = %s', (known,)).fetchone():
        return known
    token = secrets.token_urlsafe(32)
    db.execute('insert into visitors (id) values (%s)', (_hash(token),))
    response.set_cookie(COOKIE, token, max_age=30 * 86_400, httponly=True, samesite='strict',
                        secure=settings.public)
    return _hash(token)


def _used(db: Connection, kind: str, hours: int, who: str | None = None) -> int:
    """How often this happened lately, for everyone or one visitor.

    The lock makes requests that arrive together count one by one.
    """
    db.execute('select pg_advisory_xact_lock(7026)')
    return db.execute("""select count(*) as n from uses
                         where kind = %s and at > now() - make_interval(hours => %s)
                         and (%s::text is null or visitor = %s)""", (kind, hours, who, who)).fetchone()['n']


def unlocked(db: Connection, who: str, settings: Settings) -> bool:
    """Changing the code locks everyone out again."""
    if settings.uploads != 'code':
        return settings.uploads in ('open', 'limited')
    row = db.execute('select code_hash from visitors where id = %s', (who,)).fetchone()
    return bool(row and row['code_hash'] == _hash(settings.code))


def try_code(db: Connection, code: str, settings: Settings) -> bool:
    if _used(db, 'wrong_code', 1) >= WRONG_CODES_PER_HOUR:
        raise HTTPException(429, 'Too many wrong codes were tried. Try again in an hour.')
    if settings.code and hmac.compare_digest(code.encode(), settings.code.encode()):
        return True
    db.execute("insert into uses (kind) values ('wrong_code')")
    return False


def unlock(db: Connection, who: str, settings: Settings) -> None:
    db.execute('update visitors set code_hash = %s where id = %s', (_hash(settings.code), who))


def uploads_left(db: Connection, who: str, settings: Settings) -> int | None:
    """How many more contracts this visitor can upload today, or None on a server with no daily limit."""
    if settings.uploads not in ('code', 'limited'):
        return None
    left = settings.daily_uploads - _used(db, 'upload', 24)
    if settings.uploads == 'limited':
        left = min(left, UPLOADS_PER_VISITOR - _used(db, 'upload', 24, who))
    return max(left, 0)


def count_upload(db: Connection, who: str, settings: Settings) -> None:
    """Refuse an upload that is not allowed. Uploads stay counted when their deal is deleted."""
    if not unlocked(db, who, settings):
        raise HTTPException(403, 'Uploading needs an access code. The sample deal works without one.')
    left = uploads_left(db, who, settings)
    if left == 0:
        raise HTTPException(429, 'Today’s uploads are used up. Try again tomorrow, or open the sample.')
    if left is not None:
        db.execute("insert into uses (kind, visitor) values ('upload', %s)", (who,))


def check_room(db: Connection, who: str, settings: Settings) -> None:
    if not settings.public:
        return
    expire(db, settings)
    n = db.execute('select count(*) as total, count(*) filter (where visitor = %s) as mine from deals',
                   (who,)).fetchone()
    if n['mine'] >= DEALS_PER_VISITOR:
        raise HTTPException(429, 'You have too many deals. Delete one first.')
    if n['total'] >= DEALS_IN_TOTAL:
        raise HTTPException(429, 'The demo is full right now. Try again tomorrow.')


def expire(db: Connection, settings: Settings) -> None:
    """On a public server, delete old deals with their contracts. A local server keeps everything."""
    if settings.public:
        db.execute('delete from deals where created_at < now() - make_interval(days => %s)',
                   (settings.keep_days,))
        db.execute("""delete from visitors v where created_at < now() - make_interval(days => %s)
                      and not exists (select 1 from deals d where d.visitor = v.id)""", (settings.keep_days,))
        db.execute("delete from uses where at < now() - interval '2 days'")
