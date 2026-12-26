# Web app

A FastAPI server, a worker that reads contracts, PostgreSQL, and a React site.

1. Set your limits and what you hope for, then add the vendor's first contract.
2. See which limits it breaks, with the clause behind each result.
3. Approve one suggested offer at a time and record the vendor's replies. PactLens sends nothing itself.
4. Add the final contract. Each term is compared with the agreed deal, and changes are marked.

The sample deal goes through all four steps with fictional contracts and a simulated vendor.

## Run it with Docker

```powershell
docker compose up --build
```

Then open http://localhost:8000. This starts PostgreSQL, the site and API, and a worker. The sample deal needs no
AI key, because the model's saved answers for its two contracts are in `data/demo/answers`. The PDF reading and
evidence checks still run. To read other contracts, set `GROQ_API_KEY` first.

To check a running copy, `python -m pactlens.web.smoke` goes through the whole sample deal.

## Run it without Docker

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

## The live demo

https://pactlens-demo.onrender.com runs the Docker image as one free Render service in Singapore, with a free Neon
PostgreSQL database in the same region. Render builds it again when `main` changes.

| Setting | Value |
|---|---|
| `DATABASE_URL` | Neon's direct address, without its connection pooler. PactLens has its own pool |
| `PACTLENS_HOSTS` | `pactlens-demo.onrender.com` |
| `PACTLENS_INLINE_WORKER` | `1` |

No access code and no AI key are set, so uploads are refused and visitors cannot use the AI limit. The service sleeps
after 15 minutes without visitors. Check it with `python -m pactlens.web.smoke https://pactlens-demo.onrender.com`.

## Who can see and do what

There are no accounts. Each browser gets a random secret in a protected cookie, and the database stores only its
hash. Every deal belongs to one browser, and a deal of someone else looks like one that does not exist. Clearing the
cookies loses access to the deals.

| Setting | Default | Meaning |
|---|---|---|
| `PACTLENS_HOSTS` | `localhost,127.0.0.1` | Names the server answers to. Any other name makes it a public server |
| `PACTLENS_ACCESS_CODE` | none | Code needed to upload, at least 12 characters. Takes priority over `PACTLENS_UPLOADS` |
| `PACTLENS_UPLOADS` | off | `limited` lets everyone upload to a public server, within the limits below. Needs `GROQ_API_KEY` |
| `PACTLENS_DAILY_UPLOADS` | 10 | Uploads in 24 hours for everyone together, on a public server |
| `PACTLENS_KEEP_DAYS` | 7 | A public server deletes older deals when it starts or a deal is created |
| `PACTLENS_INLINE_WORKER` | off | `1` reads contracts inside the web server, for a host that runs one process |

A public server with neither a code nor `limited` refuses uploads. With `limited`, each visitor can upload 2 contracts
in 24 hours, of up to 15 pages each, and can download a fictional contract to try it with. A visitor who clears their
cookies gets 2 more, so the total for everyone is the limit that counts.

The sample deal is open to everyone and uses no AI quota. On a public server each visitor can keep 20 deals.

## Reading jobs

- A worker claims a job with `for update skip locked`, so two workers never read the same contract.
- It holds the job for 10 minutes. If it dies, another worker takes over, and a late result is ignored.
- A separate worker checks for jobs every second. Inside the web server it sleeps until an upload or a retry is due,
  so a hosted database can go to sleep.
- A failed read is tried three times. Waiting for the daily AI limit does not count as a try.

## Tests

`tests/test_web.py` and `tests/test_access.py` run against a real PostgreSQL and are skipped unless `PACTLENS_TEST_DATABASE_URL` is set. The
database name must end in `_test`, because the tests empty it. The reading itself is replaced in these tests.

## Limits

- There are no accounts, so a deal cannot be shared or opened on a second device.
- The name on an approval is typed in and not verified.
- All visitors share one daily limit, so a few people can use it up for everyone.
- Contract text is sent to the AI provider. Use only fictional or public contracts.
- Uploaded files are kept until the deal is deleted, by you or after the days set above.
- Budgets are in rupees. A price in another currency, or in none, is reported as not settled and never compared.
- PDFs need selectable text, up to 10 MB and 100 pages, or 15 pages with limited uploads.
