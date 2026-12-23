create table if not exists deals (
    id uuid primary key default gen_random_uuid(),
    name text not null,
    policy jsonb not null,
    goals jsonb not null,
    sample boolean not null default false,
    created_at timestamptz not null default now()
);

create table if not exists contracts (
    id uuid primary key default gen_random_uuid(),
    deal_id uuid not null references deals on delete cascade,
    kind text not null check (kind in ('first', 'final')),
    filename text not null,
    pdf bytea not null,
    pages jsonb,
    terms jsonb,
    created_at timestamptz not null default now()
);
create index if not exists contracts_deal on contracts (deal_id, kind, created_at desc);

-- One reading job for each contract. A worker holds a job until its lease runs out, so a job is not lost
-- if the worker dies.
create table if not exists jobs (
    contract_id uuid primary key references contracts on delete cascade,
    status text not null default 'queued' check (status in ('queued', 'running', 'done', 'failed')),
    attempts int not null default 0,
    run_after timestamptz not null default now(),
    lease_until timestamptz,
    worker uuid,
    note text
);
create index if not exists jobs_waiting on jobs (run_after) where status in ('queued', 'running');

create table if not exists negotiations (
    deal_id uuid primary key references deals on delete cascade,
    state jsonb not null,
    version int not null default 1
);

create table if not exists events (
    id bigint generated always as identity primary key,
    deal_id uuid not null references deals on delete cascade,
    at timestamptz not null default now(),
    actor text not null,
    what text not null
);
create index if not exists events_deal on events (deal_id, id);
