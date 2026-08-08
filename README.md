# Agentic AI Financial Assistant

A modular, multi-agent financial assistant that lives in Telegram, built on
LangGraph + Groq. No slash commands — you just talk to it.

> **Build status:** this is **Phases 1–3 (+ the scheduler feature) of the
> 10-phase plan** in the original spec, implemented and wired end-to-end.
> Voice/image/document analysis (Phase 7) and Gmail/Calendar/Sheets
> integrations (Phase 9) are stubbed with honest "not yet available"
> messages rather than faked. See **Roadmap** below.

## What works right now

- Natural Telegram conversation (text) routed through a real multi-agent
  LangGraph: Supervisor → Market / Financial / Filing / News agents →
  Synthesis → Memory.
- Live stock prices & fundamentals via **Yahoo Finance**.
- SEC filings via **SEC EDGAR** (requires a `SEC_USER_AGENT`).
- News context via **Tavily** web search (optional, degrades gracefully
  if no API key is set).
- **Scheduled reports** — the feature you asked about specifically:
  - "Send me an NVDA report every day at 8pm" → creates a recurring job.
  - "Cancel my 8pm report" → cancels it (matches by time or ticker).
  - "Move my NVDA report to 9:30pm" → reschedules it live, no restart needed.
  - "What reports do I have scheduled?" → lists active jobs.
  - Each report is **rich**: a text summary (price, % change, verified/
    unverified flags) plus a **1-month trend chart image** rendered with
    matplotlib and sent as a Telegram photo.
  - Jobs are persisted in SQLite and re-registered with APScheduler on
    every app restart (`restore_all_active_jobs`), so a redeploy doesn't
    silently drop anyone's schedule.
- Memory: an LLM-based Memory Agent proposes what's worth remembering
  (stable, explicit, useful facts only) with a deterministic backstop
  policy (`memory/policy.py`) and secret-detection filter so API keys,
  passwords, or card numbers are never stored.
- Guardrails: prompt-injection pattern flagging on input, sensitive-data
  redaction, financial-certainty language softening (no "guaranteed
  returns" type claims survive to the user), untrusted-content wrapping
  for anything fetched from the web.
- Tool registry with enable/disable + reliability-based selection —
  missing an API key disables that tool instead of crashing the app.
- `/health` endpoint reporting tool status for deployment checks.

## Architecture

```
Telegram → Webhook → Input Guard → Supervisor (routing decision)
    → [Market | Financial | Filing | News | Scheduler] agents (as needed)
    → Synthesis → Memory Agent → Telegram reply
```

Scheduled jobs run out-of-band via APScheduler and call the same report
builder used for on-demand queries — see `scheduler/`.

### Directory structure

```
app/            FastAPI entrypoint, config
api/            health + telegram webhook routes
telegram/       bot instance, message handlers, chunking, media stubs
graph/          LangGraph state, router, graph assembly, LLM factory
agents/         supervisor, market, financial, filing, news, synthesis, memory, safety
tools/          registry + yahoo_finance, sec_edgar, web_search
scheduler/      APScheduler service, DB-backed job manager, report builder, NL parser
database/       SQLAlchemy models + repositories (all user-scoped)
guardrails/     financial-claim softening
memory/         memory policy (expiry, categories, usefulness test)
observability/  structured logging
```

Every module stays under ~250 lines per the spec's 300-line rule.

## Setup

```bash
cp .env.example .env
# fill in GROQ_API_KEY, TELEGRAM_BOT_TOKEN at minimum
pip install -r requirements.txt
uvicorn app.main:app --reload
```

### Telegram webhook

Point Telegram at your deployed URL:

```bash
curl -X POST "https://api.telegram.org/bot<TOKEN>/setWebhook" \
  -d "url=https://<your-domain>/webhook/telegram" \
  -d "secret_token=<TELEGRAM_WEBHOOK_SECRET>"
```

### SEC EDGAR

Set `SEC_USER_AGENT` to something identifying you, e.g.
`"MyFinAssistant contact@example.com"` — SEC blocks generic/missing
User-Agents.

### Tavily (news search)

Optional. Without `TAVILY_API_KEY`, the News agent reports it's disabled
rather than failing the whole turn.

## Running locally without a real Telegram bot

You can exercise the graph directly:

```python
from graph.graph import run_turn
result = run_turn({"user_id": 1, "telegram_chat_id": "test", "current_message": "What's NVDA trading at?"})
print(result["final_answer"])
```

## Deployment (Render)

1. Push to GitHub.
2. New Web Service → point at the repo → Render detects the `Dockerfile`.
3. Set all env vars from `.env.example` in the Render dashboard.
4. Health check path: `/health`.
5. After deploy, register the Telegram webhook (above) with your Render URL.

**Known limitation:** APScheduler here uses an in-memory jobstore inside a
single process. That's fine on a single Render instance, and jobs survive
restarts because they're rebuilt from the DB on startup — but it will
**not** work correctly if you scale to multiple instances (each instance
would fire its own copy of every job). For multi-instance deployment,
switch to APScheduler's SQLAlchemy jobstore or move scheduling to a
dedicated worker process.

## Roadmap (not yet built)

- **Voice (Phase 7):** Whisper transcription → same text pipeline.
  Stubbed in `telegram/media.py`.
- **Documents/images (Phase 7):** extraction → chunking → retrieval →
  analysis. Stubbed.
- **Productivity integrations (Phase 9):** Gmail, Calendar, Drive, Sheets.
  `settings.gmail_enabled` / `settings.smtp_enabled` exist as feature
  flags for graceful degradation once implemented.
- **Daily proactive briefings & watchlist relevance filtering (Phase 8):**
  the scheduler infra here is generic enough to support this, but the
  "is this actually worth notifying about" relevance-scoring logic isn't
  built yet.
- **Full test suite (Phase 10):** unit tests for guardrails/routing/memory
  policy, integration tests for the graph, agentic-behavior tests (does
  the router pick the right agent for a given question).
- **Structured tracing** (trace_id per turn) beyond basic logging.

## Security notes

- All DB queries go through `database/repositories.py`, scoped by
  `user_id` — no cross-user query paths exist.
- Secrets are never logged (redacted at the safety-agent layer before
  anything downstream sees them).
- Web/news content is explicitly wrapped as untrusted data
  (`agents/safety.sanitize_external_content`) before reaching any prompt.
- No user-supplied text is ever passed to `eval`, a shell, or raw SQL.
