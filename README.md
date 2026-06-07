# argus-bi

A side project I built to learn how backend AI systems actually work — not just calling an LLM in a notebook, but wiring up agents, background jobs, and a real API around it.

You send a company ticker + a question (like `Apple` + "how is revenue trending?") and get back a markdown research report. The heavy work runs in the background so the API doesn't block.

**No live demo** — this repo is meant to be cloned and run locally. Swagger docs at `/docs` once it's up.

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

Then you poll `GET /reports/{id}` until status is `completed`.

---

## Stack

- **FastAPI** — HTTP API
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

Then open http://localhost:8000/docs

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

**Heads up:** if you change `.env`, restart uvicorn and celery. Settings get cached on startup and won't pick up new keys until you do.

---

## Try the API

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

Or just use the Swagger UI — way easier when you're testing manually.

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

## Stuff I'd do next (if I keep working on this)

- [ ] Alembic migrations instead of `create_all` on startup
- [ ] simple frontend or at least a demo GIF in this README
- [ ] deploy to Railway/Render so there's a public `/docs` link
- [ ] API key auth
- [ ] better evals for the agent pipeline (right now I mostly eyeball outputs)

---

## Troubleshooting things I ran into

**Report stuck on `pending`** — Celery isn't running. Check `docker logs bi_celery` or make sure the worker terminal is open.

**`/ready` returns 503** — Postgres or Redis isn't up. `docker compose up postgres redis -d` usually fixes it.

**Docker says "cannot connect to daemon"** — Docker Desktop isn't running.

**Updated API keys but nothing changed** — restart api + celery containers (or your local terminals).

---

## Screenshots

<!-- add these when you get a chance — recruiters like seeing output even without a live demo -->

_Example: Swagger UI at `/docs`_

_Example: completed report JSON with `content` and `confidence_score`_

---

Built by me as a learning project. Feedback welcome — especially if something in the setup is broken or confusing.
