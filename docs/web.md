# Web app

A FastAPI server, a worker that reads contracts, PostgreSQL, and a React site.

1. Set your limits and what you hope for, then add the vendor's first contract.
2. See which limits it breaks, with the clause behind each result.
3. Approve one suggested offer at a time and record the vendor's replies. PactLens sends nothing itself.
4. Add the final contract. Each term is compared with the agreed deal, and changes are marked.

The sample deal goes through all four steps with fictional contracts and a simulated vendor.

## Run it

Needs PostgreSQL 14 or newer and Node 22 or newer. On Windows, the `bin` folder of PostgreSQL must be on `PATH`.

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[web,dev]"
npm --prefix web install
npm --prefix web run build
$env:DATABASE_URL = "postgresql://user:password@localhost:5432/pactlens"
.\.venv\Scripts\python.exe -m uvicorn --factory pactlens.web.api:create_app
```

In a second window with the same `DATABASE_URL`, and `GROQ_API_KEY` set, start the worker:

```powershell
.\.venv\Scripts\python.exe -m pactlens.web.worker
```

Then open http://localhost:8000. Tables are created on first start.

## Reading jobs

- A worker claims a job with `for update skip locked`, so two workers never read the same contract.
- It holds the job for 10 minutes. If it dies, another worker takes over, and a late result is ignored.
- A failed read is tried three times. Waiting for the daily AI limit does not count as a try.

## Tests

`tests/test_web.py` runs against a real PostgreSQL and is skipped unless `PACTLENS_TEST_DATABASE_URL` is set. The
database name must end in `_test`, because the tests empty it. The reading itself is replaced in these tests.

## Limits

- **There are no user accounts, so the server must not be reachable from other computers yet.**
- Contract text is sent to the AI provider. Use only fictional or public contracts.
- Uploaded files are kept until the deal is deleted.
- PDFs need selectable text, up to 100 pages and 10 MB.
