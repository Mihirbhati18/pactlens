"""Reading jobs in PostgreSQL. Workers claim them with a lease, so no extra queue service is needed."""
from dataclasses import dataclass
from uuid import UUID

from psycopg import Connection

LEASE_MINUTES = 10
MAX_ATTEMPTS = 3


@dataclass(frozen=True)
class Job:
    contract_id: UUID
    deal_id: UUID
    worker: UUID
    attempts: int


def add(db: Connection, contract_id: UUID) -> None:
    db.execute('insert into jobs (contract_id) values (%s)', (contract_id,))


def claim(db: Connection, worker: UUID) -> Job | None:
    """Take the next waiting job, or one whose worker went silent. Two workers never get the same one."""
    with db.transaction():
        db.execute("""update jobs set status = 'failed', note = 'Reading stopped unexpectedly too many times.'
                      where status = 'running' and lease_until < now() and attempts >= %s""", (MAX_ATTEMPTS,))
        row = db.execute(
            """update jobs j set status = 'running', worker = %s, attempts = attempts + 1, note = null,
                      lease_until = now() + make_interval(mins => %s)
               from contracts c
               where c.id = j.contract_id and j.contract_id = (
                   select contract_id from jobs
                   where (status = 'queued' and run_after <= now())
                      or (status = 'running' and lease_until < now())
                   order by run_after limit 1 for update skip locked)
               returning j.contract_id, c.deal_id, j.attempts""", (worker, LEASE_MINUTES)).fetchone()
    return Job(row['contract_id'], row['deal_id'], worker, row['attempts']) if row else None


def next_due(db: Connection) -> float | None:
    """Seconds until a waiting job can be tried or a lease runs out. None if there are no open jobs."""
    seconds = db.execute(
        """select extract(epoch from
                  min(case status when 'queued' then run_after else lease_until end) - now()) as seconds
           from jobs where status in ('queued', 'running')""").fetchone()['seconds']
    return None if seconds is None else max(float(seconds), 0) + 0.1


def finish(db: Connection, job: Job, pages: list[str], terms: str) -> bool:
    """Save the result. Returns False if the lease was lost to another worker, whose result counts instead."""
    with db.transaction():
        done = db.execute("""update jobs set status = 'done', lease_until = null, note = null
                             where contract_id = %s and worker = %s and status = 'running'""",
                          (job.contract_id, job.worker)).rowcount
        if done:
            db.execute('update contracts set pages = to_jsonb(%s::text[]), terms = %s::jsonb where id = %s',
                       (pages, terms, job.contract_id))
    return bool(done)


def retry(db: Connection, job: Job, note: str, seconds: int, counts: bool = True) -> None:
    """Try again later, or give up after too many attempts. A wait for quota does not count as an attempt."""
    if counts and job.attempts >= MAX_ATTEMPTS:
        fail(db, job, note)
        return
    db.execute("""update jobs set status = 'queued', lease_until = null, note = %s,
                         attempts = attempts - %s, run_after = now() + make_interval(secs => %s)
                  where contract_id = %s and worker = %s and status = 'running'""",
               (note, 0 if counts else 1, seconds, job.contract_id, job.worker))


def fail(db: Connection, job: Job, note: str) -> None:
    db.execute("""update jobs set status = 'failed', lease_until = null, note = %s
                  where contract_id = %s and worker = %s and status = 'running'""",
               (note, job.contract_id, job.worker))
