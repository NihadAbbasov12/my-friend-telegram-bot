# Friend — a personal AI friend & advisor bot for Telegram

Friend is a production-oriented Telegram bot that acts as a grounded, honest
companion inside a **Telegram group with Topics (Forum mode)**. It helps you
reflect, plan your day, think through problems, and stay disciplined — like a
smart friend, not a corporate assistant.

It is **provider-agnostic**: the same code runs on **Google Gemini**, **OpenAI**,
**Anthropic (Claude)**, or **OpenRouter** by changing one environment variable.

---

## Features

- **Topic-aware routing** — knows which forum topic a message belongs to and
  replies back into the same topic.
- **Speaks only when wanted** — in groups it responds only to @mentions,
  replies to its own messages, trigger words, or allow-listed topics. No
  replying to every message.
- **Multi-provider LLM layer** — Gemini / OpenAI / Claude / OpenRouter behind one
  interface; switch with `LLM_PROVIDER`.
- **Persistent memory** — SQLite-backed conversation history per chat+topic,
  plus lightweight per-user notes (`/note`). Clean upgrade path to a vector DB.
- **Modes** — `/plan`, `/reflect`, `/focus`, and a stress-aware `/support` mode,
  each with its own behavioural guidance.
- **Crafted persona** — honest, direct, supportive-but-not-fake, with built-in
  crisis-safety guidance, plus a deterministic crisis-language pre-check (EN/RU)
  that escalates to support mode independently of the model.
- **Safety** — per-user rate limiting + anti-flood, applied only to messages the
  bot would actually answer.
- **Graceful** — typing indicators, message splitting (4096-char limit), retries
  with a friendly fallback, clean startup/shutdown.
- **Tested** — unit tests for routing, prompt building, memory, and orchestration.

---

## Architecture

```
My Friend/
├── app/
│   ├── __main__.py            # Entry point: `python -m app`
│   ├── bot.py                 # Wiring: Bot + Dispatcher, lifecycle, routers
│   ├── config.py              # Settings (pydantic-settings, reads .env)
│   ├── logging_setup.py       # Logging configuration
│   │
│   ├── llm/                   # ── LLM integration layer ──
│   │   ├── base.py            # LLMProvider ABC + ChatMessage + LLMError
│   │   ├── openai_provider.py # OpenAI & OpenAI-compatible (OpenRouter, etc.)
│   │   ├── anthropic_provider.py
│   │   ├── gemini_provider.py # Google Gemini (google-genai SDK)
│   │   └── factory.py         # build_provider(settings) — the only switch point
│   │
│   ├── memory/                # ── Memory system ──
│   │   ├── store.py           # MemoryStore ABC (swap-in interface)
│   │   ├── sqlite_store.py    # aiosqlite implementation (history + user state)
│   │   └── models.py          # StoredMessage dataclass
│   │
│   ├── prompts/               # ── Prompt system ──
│   │   ├── persona.py         # Personality + per-mode guidance
│   │   └── builder.py         # Dynamic context injection (date, name, notes, history)
│   │
│   ├── handlers/              # ── Bot core: handlers & filtering ──
│   │   ├── routing.py         # should_engage() + ShouldRespond filter
│   │   ├── commands.py        # /plan /reflect /focus /support /note /forget /id ...
│   │   ├── chat.py            # free-text conversation handler
│   │   └── turn.py            # shared "run one turn" helper
│   │
│   ├── middlewares/           # ── Safety ──
│   │   ├── rate_limit.py      # per-user throttling (inner middleware)
│   │   └── logging_mw.py      # incoming-update logging
│   │
│   └── services/              # ── Orchestration ──
│       ├── conversation.py    # memory + prompt + LLM glue
│       └── reply.py           # safe sending, topic targeting, message splitting
│
├── tests/                     # pytest unit tests (no network needed)
├── deploy/friendbot.service   # systemd unit for a VPS
├── Dockerfile, docker-compose.yml
├── requirements.txt, requirements-dev.txt, pyproject.toml, Makefile
└── .env.example
```

**Design principles**

- **Layered & dependency-inverted.** Handlers depend on a `ConversationService`;
  the service depends on `MemoryStore` and `LLMProvider` *interfaces*. Concrete
  implementations (SQLite, OpenAI) are constructed once in `bot.py` and injected.
  Swapping SQLite → Postgres, or adding a vector store, touches one file.
- **Single switch points.** Provider choice lives only in `llm/factory.py`;
  personality lives only in `prompts/persona.py`.
- **Thin handlers.** Telegram-specific code stays in `handlers/`; business logic
  is testable without a running bot.

### Request flow (one message)

```
Telegram update
   │
   ▼
LoggingMiddleware (outer)               # logs every message
   │
   ├── commands.router  ──► Command matched? ──► process_turn() ─┐
   │                                                             │
   └── chat.router                                               │
         │  F.text + ShouldRespond filter  (mention / reply /    │
         │  trigger / allowed topic / private)                   │
         ▼                                                       │
       ThrottlingMiddleware (inner)  # only for messages we'll answer
         │                                                       │
         ▼                                                       │
       process_turn() ◄──────────────────────────────────────────┘
         │
         ▼
   ConversationService.handle()
         │  1. load recent history (SQLite) + user notes
         │  2. build_messages(): persona + context + history + message
         │  3. LLMProvider.complete()  (with retry → fallback)
         │  4. persist user + assistant turn
         ▼
   send_reply()  # split if long, post back into the same topic
```

---

## Installation (local)

**Prerequisites:** Python 3.10+ and a Telegram bot token from
[@BotFather](https://t.me/BotFather).

```bash
# 1. Clone / open the project, then create a virtual environment
python -m venv .venv
# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# macOS/Linux:
source .venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure
cp .env.example .env          # Windows: copy .env.example .env
#   then edit .env and set BOT_TOKEN + your LLM provider key

# 4. Run
python -m app
```

You should see a log line like:

```
Starting @your_bot (id=123456789) with provider=openai model=gpt-4o-mini
```

### Run the tests

```bash
pip install -r requirements-dev.txt
pytest -q
```

---

## Telegram group setup (Topics)

1. **Create the bot:** message **@BotFather** → `/newbot` → copy the token into
   `BOT_TOKEN`.
2. **Allow group reading:** in @BotFather → `/setprivacy` → select your bot →
   **Disable** privacy mode. (Otherwise the bot only sees commands and replies,
   not free-text messages — required for mentions/triggers/topics to work.)
3. **Enable Topics:** in your Telegram group → *Edit* → turn on **Topics**.
4. **Add the bot** to the group (as an admin is simplest, so it can read and post
   freely in topics).
5. **Find ids:** send `/id` in the group and inside a topic. Put the values into
   `.env`:
   - `ALLOWED_CHAT_IDS=-1001234567890` (optional — restricts the bot to your group)
   - `ALLOWED_TOPIC_IDS=42,57` (topics where it answers without a mention)
6. **Talk to it:** `@your_bot how do I plan today?`, or `friend, I'm stuck`, or
   just post in an allow-listed topic, or use `/plan`, `/reflect`, `/focus`,
   `/support`.

> Tip: in any topic the bot is *not* allow-listed in, it stays silent unless you
> @mention it or reply to it — exactly the "don't reply to everything" behaviour.

---

## How memory & prompts work

- Every answered turn stores the **user message** and the **assistant reply** in
  SQLite, keyed by `(chat_id, thread_id)` — so each topic has its own running
  context. `HISTORY_LIMIT` controls how many recent messages are replayed.
- `/note <text>` saves a durable fact about you (per chat+user). It's injected
  into the system prompt as "things you remember about them", surviving restarts.
- `/forget` clears the stored history for the current topic.
- The system prompt = **persona** (`prompts/persona.py`) + **dynamic context**
  (current date/time in your `TZ`, your name, your notes) + an optional **mode**
  directive for `/plan` `/reflect` `/focus` `/support`.

---

## Switching LLM providers

Change two variables in `.env`:

| Provider    | `LLM_PROVIDER` | `LLM_MODEL` example                | Key variable        |
|-------------|----------------|------------------------------------|---------------------|
| Google Gemini | `gemini`     | `gemini-2.5-flash`, `gemini-2.5-flash-lite` | `GEMINI_API_KEY` |
| OpenAI      | `openai`       | `gpt-4o-mini`, `gpt-4o`            | `OPENAI_API_KEY`    |
| Anthropic   | `anthropic`    | `claude-3-5-sonnet-latest`        | `ANTHROPIC_API_KEY` |
| OpenRouter  | `openrouter`   | `anthropic/claude-3.5-sonnet`     | `OPENROUTER_API_KEY`|

Get a Gemini key (free tier available) at
[aistudio.google.com/apikey](https://aistudio.google.com/apikey).

> **Quota (HTTP 429 `RESOURCE_EXHAUSTED`)** — on many keys `gemini-2.0-flash`
> has **zero** free-tier quota (`limit: 0`). If you hit 429, switch to
> `gemini-2.5-flash` or `gemini-2.5-flash-lite`, which generally do have free
> quota. (List the models your key can use with
> `client.models.list()`.)
>
> **Gemini 2.5 "thinking" models** spend part of the output-token budget on
> internal reasoning, so keep `LLM_MAX_TOKENS` generous (2000+) or replies can
> come back empty.

The OpenAI provider also works against any OpenAI-compatible endpoint (Azure
proxy, local vLLM/Ollama) via `OPENAI_BASE_URL`. **Gemini** even exposes an
OpenAI-compatible endpoint, so as an alternative to the native provider you can
set `LLM_PROVIDER=openai`,
`OPENAI_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/`, and
`OPENAI_API_KEY=<your Gemini key>`. The native `gemini` provider is recommended.

---

## Deployment

### Option A — Docker (recommended)

```bash
# On the server, with Docker + Docker Compose installed:
cp .env.example .env   # edit it
docker compose up -d --build
docker compose logs -f # follow logs
```

The SQLite database is persisted in a **named Docker volume** (`friendbot-data`),
so it survives restarts and rebuilds without host-permission issues. The bot uses
**outbound long-polling only** — no inbound ports or domain/TLS needed.

Back up or inspect the database:

```bash
# Copy the DB out of the volume to the current directory
docker run --rm -v friendbot-data:/data -v "$PWD":/backup alpine \
  cp /data/friendbot.sqlite3 /backup/friendbot.backup.sqlite3
```

> Prefer the DB as a plain file under `./data` on the host instead? Replace the
> volume line in `docker-compose.yml` with `- ./data:/app/data`, then run
> `mkdir -p data && sudo chown -R 10001:10001 data` first so the container's
> non-root user (uid 10001) can write to it.

### Option B — systemd on a VPS (no Docker)

```bash
# 1. Put the code in /opt/friend-bot and create a venv
sudo mkdir -p /opt/friend-bot && sudo chown $USER /opt/friend-bot
# (copy the project files into /opt/friend-bot)
cd /opt/friend-bot
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# 2. Create a dedicated user and the .env file
sudo useradd --system --home /opt/friend-bot friendbot
cp .env.example .env && nano .env          # set tokens/keys
sudo chown -R friendbot:friendbot /opt/friend-bot

# 3. Install the service
sudo cp deploy/friendbot.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now friendbot

# 4. Operate
sudo systemctl status friendbot
journalctl -u friendbot -f                 # live logs
sudo systemctl restart friendbot           # after editing .env
```

The provided unit (`deploy/friendbot.service`) auto-restarts on failure and
includes basic hardening (`NoNewPrivileges`, `ProtectSystem`, restricted
write paths).

### Notes for any deployment
- Keep `.env` private (it's gitignored). Never commit real keys.
- Only **one** instance should poll a given bot token at a time (running two
  causes Telegram `Conflict` errors).
- Back up `data/friendbot.sqlite3` if memory matters to you.

---

## Future improvements

**Memory / retrieval**
- Upgrade to semantic memory: embed each message and store vectors in **Chroma**
  or **FAISS**; retrieve the top-k relevant past messages instead of only the
  last N. The `MemoryStore` interface is designed for exactly this swap — add a
  `VectorMemoryStore` alongside `SQLiteMemoryStore`.
- Periodic **summarisation**: roll old history into a compact "what I know about
  you" summary to keep prompts cheap and long-horizon.
- Move state to **Postgres + Redis** for multi-process / horizontal scaling
  (also lets the rate limiter become distributed).

**Capabilities / agentic**
- **Tools/function-calling**: reminders, a habit tracker, calendar integration,
  web search — let the bot *do* things, not just talk.
- **Scheduled check-ins**: a proactive "morning plan / evening reflection" cron
  using APScheduler.
- **Per-user profiles & goals**: structured long-term goals the bot holds you
  accountable to, with streaks.

**Quality / ops**
- **Streaming responses** and editing the message as tokens arrive.
- **Structured cost/latency logging** and per-user usage metrics.
- **Richer crisis detection** — the current pre-check (`app/safety/crisis.py`)
  is explicit-keyword based; upgrade to multilingual sentiment/intent
  classification and surface localised helpline resources proactively.
- **CI** (GitHub Actions) running `ruff` + `pytest`; add `mypy` for type-checking.
- **Webhook mode** behind a reverse proxy for lower-latency, higher-scale setups.

---

## Command reference

| Command          | What it does                                            |
|------------------|---------------------------------------------------------|
| `/plan [text]`   | Build a realistic, prioritised plan for your day        |
| `/reflect [text]`| Reflect honestly on your day or a situation             |
| `/focus [text]`  | Diagnose what's blocking you and give a next step        |
| `/support [text]`| Calm, grounded support when you're stressed             |
| `/note <text>`   | Save a durable fact about you                           |
| `/forget`        | Wipe stored memory for the current chat/topic           |
| `/id`            | Show chat id + topic thread id (for setup)              |
| `/ping`          | Liveness check                                          |
| `/help`          | Full command list                                       |

---

## Disclaimer

Friend is a supportive companion, **not** a substitute for professional mental
health care. The persona is instructed to take signs of crisis seriously and
encourage reaching out to trusted people or local emergency/crisis services, but
it is not a crisis service itself.
