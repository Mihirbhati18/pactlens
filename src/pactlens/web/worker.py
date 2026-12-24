"""Read uploaded contracts. Usage: python -m pactlens.web.worker"""
import json
import traceback
from collections.abc import Callable
from contextlib import suppress
from dataclasses import asdict
from io import BytesIO
from threading import Event
from uuid import uuid4

from psycopg import OperationalError
from psycopg_pool import ConnectionPool
from pypdf import PdfReader

from pactlens.evidence import read_pdf
from pactlens.extraction import Terms, extract
from pactlens.llm import Client, ModelError, QuotaReached, Unavailable
from pactlens.screen import SCREEN_MODEL
from pactlens.web import queue, sample
from pactlens.web.access import PAGES, Settings
from pactlens.web.db import connect


class Unreadable(ValueError):
    """The file cannot be read, and trying again will not help."""


def read_terms(pages: list[str]) -> Terms:
    terms, _ = extract(pages, Client(), Client(model=SCREEN_MODEL))
    return terms


def read_file(pdf: bytes, max_pages: int = PAGES) -> list[str]:
    try:
        count = len(PdfReader(BytesIO(pdf)).pages)
        pages = read_pdf(BytesIO(pdf)) if count <= max_pages else []
    except Exception:
        raise Unreadable('No text could be read from this PDF. Scanned, locked or damaged files, and files '
                         'with empty pages, are not supported.') from None
    if count > max_pages:
        raise Unreadable(f'This contract has {count} pages. The limit is {max_pages}.')
    return [p.replace('\x00', '') for p in pages]


def work_once(pool: ConnectionPool, read: Callable[[list[str]], Terms] = read_terms, *,
              max_pages: int = PAGES) -> bool:
    """Read one waiting contract. Returns False if there was nothing to do.

    No connection is held while the model works.
    """
    with pool.connection() as db:
        job = queue.claim(db, uuid4())
        if job is None:
            return False
        pdf = db.execute('select pdf from contracts where id = %s', (job.contract_id,)).fetchone()['pdf']
    try:
        pages = read_file(pdf, max_pages)
        terms = read(pages)
        action, details = queue.finish, (pages, json.dumps(asdict(terms)))
    except Unreadable as error:
        action, details = queue.fail, (str(error),)
    except QuotaReached:
        note = 'The daily AI limit is used up. Reading continues by itself after the limit resets.'
        action, details = queue.retry, (note, 1800, False)
    except Unavailable:
        action, details = queue.retry, ('The AI service is not responding. Trying again.', 60)
    except ModelError:
        traceback.print_exc()
        action, details = queue.retry, ('The AI gave an answer that could not be used.', 5)
    except Exception:
        traceback.print_exc()
        action, details = queue.retry, ('Something went wrong while reading.', 30)
    with pool.connection() as db:
        action(db, job, *details)
    return True


def run(pool: ConnectionPool, wake: Event, stop: Event, every: float | None = None,
        read: Callable[[list[str]], Terms] = read_terms, *, max_pages: int = PAGES) -> None:
    """Read contracts until told to stop.

    A separate worker looks for jobs every few seconds. Inside the web server, `every` is None: it sleeps
    until an upload wakes it or a retry is due, because constant checking keeps a hosted database awake.
    """
    while not stop.is_set():
        wake.clear()
        try:
            while not stop.is_set() and work_once(pool, read, max_pages=max_pages):
                pass
            wait = every
            if every is None:
                with pool.connection() as db:
                    wait = queue.next_due(db)
        except OperationalError:
            traceback.print_exc()
            wait = 30
        wake.wait(wait)


def main() -> None:
    pool = connect()
    sample.save_answers()
    print('Worker ready', flush=True)
    with suppress(KeyboardInterrupt):
        run(pool, Event(), Event(), every=1, max_pages=Settings.from_env().max_pages)


if __name__ == '__main__':
    main()
