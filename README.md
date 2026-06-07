# argus-bi

**Argus BI** — automated **Business Intelligence** for public companies. Ask a question about a stock, get a research report backed by real SEC filings and optional web data.

A side project I built to learn how backend AI systems actually work — not just calling an LLM in a notebook, but wiring up agents, background jobs, and a real API around it.

You send a company ticker + a question (like `AAPL` + "how is revenue trending?") and get back a markdown research report. The heavy work runs in the background so the API doesn't block.

There's a **simple web UI** at `/` to create reports, browse past ones, and read the output — no curl required. Swagger is still at `/docs` if you want to hit the API directly.

**Live demo:** https://argus-bi-api.onrender.com — try the UI, or hit `/docs` for the API. First load may take ~30s on Render free tier (service sleeps when idle).

To run locally, open http://localhost:8000 after `docker compose up --build`.

---

## What is this?

argus-bi is an automated **Business Intelligence (BI)** tool for **public companies**. BI here means turning raw financial data into readable insights — not just charts, but narrative research you can act on.

You provide a stock ticker (like `AAPL`) and a question (like "how is revenue trending?"). The app:

1. **Fetches real data** — SEC filings, plus optional web search
2. **Runs a multi-agent AI pipeline** — research → analyze → critique → write
3. **Returns a markdown report** — with a confidence score, ready to read in the UI

It's a learning project focused on backend AI systems: agents, background jobs, vector search, and a real API — not just a single LLM prompt in a notebook.

Use a **ticker symbol** (e.g. `AAPL`, `MSFT`) for best results. Company names often work too, but tickers are more reliable for SEC lookups.

---

## Why I built this

- an multi-step **agent pipeline** (not one giant prompt)
- **async job processing** (reports take a few seconds, sometimes longer with LLM calls)
- pulling **real data** (SEC filings, optional web search)
- basic **RAG-style memory** with pgvector so repeat queries can reuse past sources

It's not production-ready. There's no auth, no Alembic migrations yet, and the confidence score is a simple formula I wrote myself — not some fancy ML model. But it runs end-to-end and that's what I cared about for learning.

---

## How it works (high level)

```
    Browser --> UI[Web UI at /]
    UI --> API
    Client --> API
    API --> DB[(Postgres)]
    API --> Redis
    Redis --> Celery
    Celery --> Graph[LangGraph pipeline]
    Graph --> SEC[SEC EDGAR]
    Graph --> Tavily[Tavily web search]
    Graph --> OpenAI[OpenAI optional]
    Graph --> Vector[(pgvector docs)]
    Graph --> DB
```

When you `POST /reports`, the API saves a row with status `pending` and queues a Celery task. The worker runs four agents in order:

| Step | What it does |
|------|----------------|
| **Researcher** | Grabs SEC filings, optional Tavily results, and similar docs from pgvector |
| **Analyst** | Turns raw sources into an analysis |
| **Critic** | Checks if it's too thin — can send back to Analyst **once** |
| **Writer** | Outputs the final markdown report + confidence score |

The UI polls automatically while a report is generating. Via the API, you poll `GET /reports/{id}` until status is `completed`.

---

## Stack

- **FastAPI** — HTTP API + serves the UI
- **Vanilla HTML/CSS/JS** — web UI at `/` (no build step)
- **PostgreSQL + pgvector** — store reports and indexed sources
- **Redis + Celery** — background report jobs
- **LangGraph** — agent orchestration
- **SEC EDGAR API** — free, no key needed (but SEC wants a proper User-Agent)
- **OpenAI** — optional, for better reports + embeddings
- **Tavily** — optional, for web search
- **Docker Compose** — run everything locally without much setup pain

---

## Project structure

```
app/
├── api/           # routes — health checks + reports
├── agents/        # LangGraph nodes, prompts, LLM helpers
├── static/        # web UI (index.html, styles, app.js)
├── tools/         # SEC + Tavily integrations
├── storage/       # SQLAlchemy models, db sessions, vector search
├── workers/       # Celery app + report task
├── schemas/       # Pydantic request/response shapes
└── config.py      # reads from .env
```

I kept it flat on purpose. No `services/` layer or `api/v1/` split — felt like overkill for a project this size.

---

## Run it locally

### Option A — Docker (what I'd recommend)

```bash
git clone <your-repo-url>
cd argus-bi

cp .env.example .env
# fill in keys if you have them (optional for basic SEC-only reports)

docker compose up --build
```

Then open http://localhost:8000

### Option B — run the app on your machine, DB in Docker

```bash
docker compose up postgres redis -d

python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env
```

Two terminals:

```bash
# terminal 1
uvicorn app.main:app --reload

# terminal 2
celery -A app.workers.celery_app worker --loglevel=info
```

Open http://localhost:8000 for the UI.

**Heads up:** if you change `.env`, restart uvicorn and celery. Settings get cached on startup and won't pick up new keys until you do.

---

## Try the UI

1. Open http://localhost:8000
2. Enter a ticker or company name (e.g. `AAPL` or `Apple`) and a research question
3. Click **Generate report** — the page polls until it's done
4. Click any report in the sidebar to view past results

The UI renders the final report as markdown and shows status + confidence score. Link in the header goes to Swagger if you need the raw API.

---

## Try the API

Same flow, via curl:

Create a report:

```bash
curl -X POST http://localhost:8000/reports \
  -H "Content-Type: application/json" \
  -d '{"company": "AAPL", "query": "Q4 revenue trends"}'
```

You'll get back JSON with an `id`. Wait a few seconds (longer if OpenAI is enabled), then:

```bash
curl http://localhost:8000/reports/<paste-id-here>
```

List past reports:

```bash
curl "http://localhost:8000/reports?company=AAPL"
```

Or use the web UI at `/` — easier for day-to-day use. Swagger at `/docs` is there for API testing.

---

## Environment variables

Copy `.env.example` → `.env`.

| Variable | Needed? | Notes |
|----------|---------|-------|
| `DATABASE_URL` | yes | defaults work with docker-compose |
| `REDIS_URL` | yes | same |
| `SEC_USER_AGENT` | yes | put your real email — SEC requires it |
| `OPENAI_API_KEY` | no | without it you still get SEC data + template text |
| `TAVILY_API_KEY` | no | adds web search results |
| `OPENAI_MODEL` | no | defaults to `gpt-4o-mini` |
| `DEBUG` | no | set `true` to see SQL queries |

Don't commit `.env`. Keys stay local.

---

## Confidence score

Every completed report has a `confidence_score` between 0 and 1.

Honestly it's pretty basic — I count sources, add a small bonus if OpenAI ran, and knock it down if the critic had to send the analysis back for a rewrite. Good enough to show in the API response, not something I'd bet money on.

---

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

Tests mock SEC/Tavily/OpenAI so they don't need network or API keys.

---

## Deploy for free (Render + Neon + Upstash)

Hosting costs **$0/month** if you use free tiers. You need three external services plus Render:

| Service | Role | Free tier |
|---------|------|-----------|
| [Neon](https://neon.tech) | Postgres + pgvector | Yes |
| [Upstash](https://upstash.com) | Redis for Celery | Yes |
| [Render](https://render.com) | API (+ Celery in same container) | Yes (sleeps when idle) |

### 1. Push code to GitHub

```bash
git add .
git commit -m "Prepare for deployment"
git push -u origin main
```

### 2. Create Neon database

1. Sign up at [neon.tech](https://neon.tech) → **New Project** → name it `argus-bi`
2. Open **Dashboard → Connection details**
3. Copy the connection string and convert it for this app:

   ```
   postgresql+asyncpg://USER:PASS@ep-xxx.region.aws.neon.tech/neondb?ssl=require
   ```

   Use `postgresql+asyncpg://` (not `postgresql://`) and `ssl=require`.

pgvector is enabled automatically on startup — no manual SQL needed.

### 3. Create Upstash Redis

1. Sign up at [upstash.com](https://upstash.com) → **Create database**
2. Copy the **TLS/SSL** URL (`rediss://...`, not `redis://`)

### 4. Deploy on Render

**Option A — Blueprint (easier)**

1. Go to [dashboard.render.com](https://dashboard.render.com) → **New +** → **Blueprint**
2. Connect your `argus-bi` GitHub repo (Render reads `render.yaml`)
3. When prompted, set these env vars (or link your environment group):

   | Variable | Value |
   |----------|--------|
   | `DATABASE_URL` | Your Neon URL |
   | `REDIS_URL` | Your Upstash `rediss://` URL |
   | `SEC_USER_AGENT` | `argus-bi research-bot you@yourdomain.com` |
   | `OPENAI_API_KEY` | optional |
   | `TAVILY_API_KEY` | optional |

4. Apply the blueprint — only **one** web service deploys (`argus-bi-api`)

   Render's free plan does not support separate background workers, so `scripts/start.sh` runs the Celery worker and API together in one container.

**Option B — Manual**

Create one **Web Service** (Docker, free) — the `Dockerfile` start script runs API + Celery.

Use the env vars above.

### 5. Verify

**Important:** Creating an Environment Group is not enough — you must **link it** to the service:

`argus-bi-api` → **Environment** → **Link Environment Group** → pick your group → Save

Or paste the vars directly on that service.

```bash
curl https://YOUR-APP.onrender.com/health
curl https://YOUR-APP.onrender.com/ready
```

Open https://argus-bi-api.onrender.com for the UI.

Create a test report in the UI. If it stays `pending`, check **argus-bi-api** logs on Render.

### Free tier notes

- **Render web service sleeps** after ~15 min idle — first page load may take 30–60s
- **Celery runs in the same container** as the API on Render free tier (no separate worker service)
- **OpenAI/Tavily** still cost money per use even if hosting is free — skip those keys for a SEC-only demo
- No auth yet — don't share the URL widely without rate limiting

---

## Stuff I'd do next (if I keep working on this)

- [ ] Alembic migrations instead of `create_all` on startup
- [x] simple frontend at `/`
- [ ] demo GIF in this README
- [x] deploy to Render — live at https://argus-bi-api.onrender.com
- [ ] API key auth
- [ ] better evals for the agent pipeline (right now I mostly eyeball outputs)

---

## Troubleshooting things I ran into

**Report stuck on `pending`** — Celery isn't running. Check `docker logs bi_celery` or make sure the worker terminal is open.

**`/ready` returns 503** — Postgres or Redis isn't up. `docker compose up postgres redis -d` usually fixes it.

**Docker says "cannot connect to daemon"** — Docker Desktop isn't running.

**Deploy failed on Render** — open **argus-bi-api → Logs**. Common causes:

- Environment group created but **not linked** to the service (app uses localhost DB)
- `DATABASE_URL` still `postgresql://` instead of `postgresql+asyncpg://...?ssl=require`
- `REDIS_URL` missing or still `redis://` instead of `rediss://`
- Neon waking from idle (fixed by startup retries; redeploy after linking env vars)

---

Feedback welcome — especially if something in the setup is broken or confusing.
