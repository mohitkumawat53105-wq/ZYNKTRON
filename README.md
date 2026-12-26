# ZYNKTRON — Intelligent LLM Routing

ZYNKTRON is a cloud-only, multi-provider LLM request router. It analyzes each incoming prompt, determines its task category and dimensions, selects a model from the active cloud targets (tiered NVIDIA NIM models on the primary OpenAI-compatible provider by default, plus an optional second Groq provider), generates the response with bounded fallback, and records honest latency, token, and cost telemetry.

Instead of requiring users to guess and manually select a model for every request, ZYNKTRON decides automatically while still offering manual override, per-provider bring-your-own-key (BYOK), and complete decision transparency.

---

## 1. System Architecture

```
User Prompt (React Dashboard / REST API)
       │
       ▼
 FastAPI Backend (`POST /route`)
       │
       ▼
 1. Request Validation (Pydantic Schemas)
       │
       ▼
 2. Intelligent Task Classifier
    ├── Stage A: Rule-Based Classifier (Keyword & Regex Patterns)
    └── Stage B: ML Classifier (TF-IDF + Logistic Regression)
       │
       ▼
 3. Routing Decision Engine
    ├── Automatic: 5-factor scoring (capability, cost, latency,
    │   availability probe, expected quality) with a capability gate
    ├── Confidence escalation + bounded quality-gate escalation
    └── Manual Mode Override (provider + model)
       │
       ▼
 4. Bounded Fallback Execution (max 1 retry; eligible errors only)
    ├── Primary provider: `openai` — OpenAI-compatible (NVIDIA NIM tiered models default)
    ├── Optional second provider: `groq` — Groq (OpenAI-compatible)
    └── Distinct targets handled per provider/model with tiered model lists
       │
       ▼
 5. Persistence & Analytics (SQLite Repository)
    └── Tokens, latency, status, routing trace, list-price spend (when priced)
       │
       ▼
 Response Assembly & Real-Time Visualization
```

---

## 2. Technology Stack

| Component | Technology | Rationale |
|---|---|---|
| Core Language | Python 3.11+ (tested on Python 3.14) | Universal compatibility |
| Backend API | FastAPI + Uvicorn | High-performance async REST framework |
| Frontend UI | React 19 + Vite + Tailwind CSS + Recharts | Dashboard: playground, registry, analytics, history, experiments, architecture |
| Primary LLM Provider (`openai`) | Any OpenAI-compatible `/chat/completions` API — NVIDIA NIM default with tiered `CLOUD_MODELS` | Multiple capability tiers behind one provider contract |
| Secondary LLM Provider (`groq`) | Groq OpenAI-compatible API (`GROQ_*`) | Optional cross-provider fallback with a separate key and endpoint |
| Routing Intelligence | Scikit-learn (TF-IDF + Logistic Regression) + deterministic decision engine | Interpretable classification and configurable 5-factor routing |
| Storage & Logging | SQLite | Zero-infrastructure local database |
| Data Processing | Pandas | Offline evaluation table aggregation |
| Testing | Pytest + HTTPX (backend), Vitest (frontend) | Automated unit & integration testing |
| Deployment | Docker + Docker Compose, Render blueprint (`render.yaml`) | Containerized UI + API, optional always-on cloud instance |

No local model runtime is required or supported; every routing target is a configured cloud provider.

---

## 3. Repository Structure

```text
ZYNKTRON/
├── app/
│   ├── __init__.py
│   ├── config.py                # Environment & provider settings (`openai`, `groq`)
│   ├── main.py                  # FastAPI application entrypoint
│   ├── schemas.py               # Shared Pydantic schemas & contracts
│   ├── api/
│   │   ├── __init__.py
│   │   ├── auth.py               # Optional bearer-token middleware (API_AUTH_TOKEN)
│   │   └── routes.py            # /health, /models, /models/discover, /system/info, /route, /history, /analytics, /experiments
│   ├── classifiers/
│   │   ├── __init__.py          # Classifier factory
│   │   ├── base.py              # BaseClassifier ABC interface
│   │   ├── dimensions.py        # Deterministic prompt dimension analysis
│   │   ├── rule_based.py        # Keyword/regex pattern classifier
│   │   └── ml_classifier.py     # TF-IDF + Logistic Regression classifier
│   ├── providers/
│   │   ├── __init__.py          # Provider factory & error hierarchy re-exports
│   │   ├── base.py              # BaseProvider ABC & exception hierarchy
│   │   └── openai_provider.py   # OpenAI-compatible adapter (primary `openai` + `groq`)
│   ├── router/
│   │   ├── __init__.py
│   │   ├── model_registry.py    # Tiered model profiles, capability priors, list-price costing
│   │   ├── decision_engine.py   # 5-factor scoring, capability gate, availability cache
│   │   ├── routing_engine.py    # Manual override & legacy policy surface
│   │   └── fallback.py          # Bounded fallback manager (1-retry limit, provider-scoped BYOK)
│   ├── services/
│   │   ├── __init__.py
│   │   ├── costing.py           # Actual/estimated/baseline spend at published list prices
│   │   ├── experiments.py       # Reads on-disk evaluation reports
│   │   ├── orchestrator.py      # End-to-end pipeline & model discovery
│   │   └── quality.py           # Shared 1-5 heuristic answer-quality rubric
│   └── storage/
│       ├── __init__.py
│       └── database.py          # SQLite repository & metrics engine
├── frontend/
│   ├── src/
│   │   ├── pages/               # Overview, Playground, Models, Analytics, History, Experiments, Architecture
│   │   ├── components/          # UI primitives, charts, layout
│   │   └── lib/                 # Typed API client, BYOK state, chat state, formatters
│   ├── package.json
│   └── vite.config.ts
├── data/
│   └── evaluation/              # Benchmark prompts & historical experiment reports
│       ├── dataset.json
│       ├── experiment1_classification_report.json
│       ├── experiment2_routing_report.json
│       └── experiment3_strategy_benchmark.json
├── models/
│   └── classifier.joblib        # Trained Scikit-learn model artifact
├── scripts/
│   ├── generate_dataset.py      # Balanced dataset generator (120 prompts)
│   ├── evaluate_classifiers.py  # Experiment 1 benchmark runner
│   ├── evaluate_routing.py      # Experiment 2 routing benchmark runner
│   └── benchmark_strategies.py  # Experiment 3 five-strategy benchmark runner
├── deploy/
│   └── nginx/
│       ├── http/                 # HTTP nginx profile (SPA + /api proxy + edge token)
│       └── tls/                  # TLS profile: redirect, HSTS, certificates mount
├── tests/
│   ├── test_api.py              # FastAPI endpoints tests
│   ├── test_auth.py             # Token gate: open default, 401/200 matrix, CORS preflight
│   ├── test_classifiers.py      # Rule & ML classifier tests
│   ├── test_config.py           # Env aliases, provider contract, default model lists
│   ├── test_database.py         # SQLite persistence & metrics tests
│   ├── test_decision_engine.py  # Tiering, pricing, savings, BYOK scope tests
│   ├── test_fallback.py         # Bounded fallback, error eligibility, provider-scoped BYOK
│   ├── test_providers.py        # OpenAI-compatible adapter tests (`openai` & `groq`)
│   └── test_routing.py          # Routing engine & manual override tests
├── .dockerignore
├── .env.example
├── .gitignore
├── Dockerfile                   # API image (python:3.14-slim, non-root)
├── docker-compose.yml           # api + web (nginx reverse proxy)
├── render.yaml                  # Render blueprint (cloud-only, Docker)
├── start-website.ps1            # Builds UI, starts API + optional public tunnel
├── requirements.txt             # Direct dependencies, pinned
├── requirements.lock.txt        # Full freeze; installs into the image
└── README.md
```

---

## 4. Team Division & Ownership

| Member | Focus Area | Key Deliverables |
|---|---|---|
| **Member 1** | Backend & Provider Integration | FastAPI routes, OpenAI-compatible provider adapter (`openai` + `groq`), tiered model config, error normalization |
| **Member 2** | Intelligence & Routing Policy | Rule classifier, TF-IDF ML model, 5-factor decision engine, fallback manager, costing |
| **Member 3** | UI, Storage & Evaluation | React dashboard, SQLite analytics, pytest/vitest suites, benchmark scripts |

---

## 5. Quick-Start Guide (Windows PowerShell)

### Step 1: Navigate to the project
```powershell
cd path\to\ZYNKTRON
```

### Step 2: Virtual Environment & Dependencies
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### Step 3: Configure Environment
Copy `.env.example` to `.env`:
```powershell
Copy-Item .env.example .env
```

ZYNKTRON is cloud-only and ships with two OpenAI-compatible provider slots:

- **Primary provider (`openai`)** — NVIDIA NIM by default (`CLOUD_BASE_URL=https://integrate.api.nvidia.com/v1`). Set `CLOUD_API_KEY`, and configure one or more tiered models in `CLOUD_MODELS` (ordered fast → strong, comma-separated). The last entry is the provider's default model for manual requests. Legacy `CLOUD_MODEL` / `OPENAI_MODEL` still works as a single-model override, and legacy `OPENAI_*` env aliases are accepted (the `CLOUD_*` name wins).
- **Secondary provider (`groq`)** — optional cross-provider fallback (`GROQ_BASE_URL=https://api.groq.com/openai/v1`). Set `GROQ_API_KEY`, tune `GROQ_MODELS` (default `openai/gpt-oss-20b,openai/gpt-oss-120b`), and set `GROQ_ENABLED=true` only after confirming access.

Keep `CLOUD_ENABLED=false` / `GROQ_ENABLED=false` until you have confirmed model access and account credit; a key alone is never enough to route traffic.

Default tiered model lists:

| Provider | Env | Default models (ordered fast → strong) |
|---|---|---|
| `openai` (NVIDIA NIM) | `CLOUD_MODELS` | `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning`, `qwen/qwen4-35b-a3b`, `nvidia/nemotron-3.5-super-vl-120b-a12b` |
| `groq` | `GROQ_MODELS` | `openai/gpt-oss-20b`, `openai/gpt-oss-120b` |

**Bring your own key (BYOK).** You can also leave the server key blank and paste a key into **Models → Use your own provider API key**. The key is **provider-scoped**: choose the provider on the Models page (`NVIDIA NIM` / `openai` or `Groq` / `groq`), and the key must belong to that provider's configured endpoint. ZYNKTRON reads that provider's model catalog, confirms the key with a one-token test request (some providers expose their catalog anonymously, so a listing alone is not proof), and adds the discovered models to the Playground picker for the browser tab. During `/route`, the browser sends the key in `X-Provider-API-Key` with `X-Provider-Name`; the server forwards it only to targets belonging to that provider. Other providers keep using server credentials when configured. Automatic routing is scoped to the BYOK provider, and manual mode validates the chosen target against it. The key is held only in React memory: it is never written to `localStorage`, the database, request history, or logs. Server-configured keys remain separate and are never sent to the browser.

**Playground chats are tab-scoped.** Threads, the composer draft, and run parameters are kept in `sessionStorage` so switching between pages never loses a conversation; they disappear when the tab closes. Every message is still routed independently: earlier turns are displayed for context but are not sent to the model, because `POST /route` accepts one prompt per call. API keys are never part of that stored chat state.

Relevant runtime flags:

| Variable | Default | Purpose |
|---|---|---|
| `CLOUD_API_KEY` / `CLOUD_BASE_URL` / `CLOUD_MODELS` | — / `https://integrate.api.nvidia.com/v1` / three tiered NIM models | Primary provider (`openai`). NVIDIA NIM is the default; any OpenAI-compatible endpoint works. Legacy `CLOUD_MODEL` / `OPENAI_*` aliases are accepted. |
| `CLOUD_ENABLED` | `false` | Explicitly enables the primary provider. A key alone is not enough. |
| `GROQ_API_KEY` / `GROQ_BASE_URL` / `GROQ_MODELS` | — / `https://api.groq.com/openai/v1` / `openai/gpt-oss-20b,openai/gpt-oss-120b` | Optional second provider (`groq`) for cross-provider fallback. |
| `GROQ_ENABLED` | `false` | Explicitly enables the Groq provider. |
| `STORE_PROMPTS` | `false` | Stores prompt text in SQLite so History can search prompts. Off by default for privacy. |
| `DEFAULT_TEMPERATURE` / `DEFAULT_TOP_P` | `0.2` / `0.9` | Generation defaults surfaced to the UI. |
| `CONFIDENCE_ESCALATION_THRESHOLD` | `0.55` | Below this classification confidence the router ignores cost and escalates to the strongest active target. |
| `QUALITY_ESCALATION_ENABLED` / `QUALITY_ESCALATION_MIN_SCORE` | `true` / `3` | Quality gate: an answer scoring below the 1–5 minimum gets one bounded retry on a stronger distinct target. |
| `AVAILABILITY_CACHE_SECONDS` | `60` | TTL for the one-token provider availability probes used by the decision engine. |
| `CLOUD_PRICE_INPUT_PER_MTOK` / `CLOUD_PRICE_OUTPUT_PER_MTOK` | unset | Override list-price USD per million tokens for primary-provider models when your contract differs. `GROQ_PRICE_*` does the same for Groq. |
| `MODEL_PROFILE_OVERRIDES` | — | JSON keyed by `provider:model` to override capability scores, tier, latency prior, or `cost_in`/`cost_out` per profile. |

Notes on cost data: Groq preset prices come from Groq's published catalog (checked December 2026) with provenance recorded in `app/router/model_registry.py`; the NVIDIA NIM catalog does not publish a per-token price for its hosted models, so NIM profiles are intentionally **unpriced** unless you supply an override. Spend is "estimated at published list prices" and stays `None` where no published price exists — ZYNKTRON never fabricates a bill.

### Step 4: Run the Test Suites
```powershell
.venv\Scripts\python -m pytest -q
cd frontend
npm.cmd test
npm.cmd run build
```
*(The backend pytest suite and frontend vitest suite must pass; the build must typecheck cleanly.)*

### Step 5: Start Services
**Terminal 1 — FastAPI Backend:**
```powershell
.venv\Scripts\uvicorn app.main:app --reload --port 8000
```
API Documentation: `http://127.0.0.1:8000/docs`

**Terminal 2 — React Dashboard:**
```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```
UI Dashboard: `http://localhost:5173`

### Step 6: Serve as a Website (any device)
`npm run build` writes `frontend/dist`, and FastAPI serves the UI **and** the API from one process — one port, one origin, no CORS:

```powershell
.\start-website.ps1            # builds if needed, starts API + a public tunnel, prints URLs
.\start-website.ps1 -NoTunnel  # local + LAN only
.\start-website.ps1 -Stop      # stop the API and tunnel
```

The script starts the API (and only the API — there is no local model daemon to manage):

```powershell
cd frontend; npm.cmd run build; cd ..
.venv\Scripts\uvicorn app.main:app --host 0.0.0.0 --port 8000
```

- Same network: open `http://<PC-IP>:8000` (e.g. `http://192.168.1.8:8000`) from a phone or laptop.
- Public internet: the launcher prints a tunnel URL — free Cloudflare quick tunnel by default (**changes on every run**), or a **permanent** one when `NGROK_AUTHTOKEN` + `NGROK_DOMAIN` are set in `.env` (Step 7A).
- Deep links and refresh work on any path (`/playground`, `/history`, …): an `Accept`-based middleware returns `index.html` for browser navigations to UI paths, while JSON clients (`Accept: application/json` or `*/*`) always reach the API endpoints of the same name.
- Provider keys stay in `.env` on the server; the browser bundle is built with a same-origin API base (`VITE_API_BASE_URL` unset) and never contains secrets.

### Step 7: Permanent URL + always-on cloud instance

Two links, two behaviors — same app:

| | Local (this PC) | Cloud (Render) |
|---|---|---|
| Run when | PC on | always (free tier sleeps when idle, wakes in ~1 min) |
| Cloud targets (NVIDIA NIM via `openai` by default) | ✅ yes | ✅ yes |
| Second provider (Groq via `groq`) | optional | optional |
| URL | `http://<PC-IP>:8000` + tunnel | permanent `https://…onrender.com` |
| History data | full, persistent | resets on redeploy (ephemeral disk) |

**7A — Permanent public URL on your PC (free, 2 min):**
1. Sign up at <https://dashboard.ngrok.com> (free plan: one static dev domain + monthly traffic caps).
2. Copy **Your Authtoken**, and under **Domains → New +** claim your free dev domain (e.g. `my-zynktron.ngrok-free.app`).
3. Put both in your git-ignored `.env`:
   ```powershell
   NGROK_AUTHTOKEN=2abc...      # Your Authtoken
   NGROK_DOMAIN=my-zynktron.ngrok-free.app
   ```
4. Run `.\start-website.ps1` — it prints the **same URL every time**. (Delete the two lines to fall back to the rotating quick tunnel.)

**7B — Always-on cloud instance (free, works when your PC is off):**
1. Create a GitHub repo and push: `git remote add origin https://github.com/<you>/ZYNKTRON.git && git push -u origin main` (auth via `gh auth login` or a PAT).
2. Render dashboard → **New → Blueprint** → select the repo. Render reads `render.yaml`.
3. When prompted, paste `CLOUD_API_KEY` (an NVIDIA NIM `nvapi-…` key by default, or a key for whatever OpenAI-compatible endpoint you set in `render.yaml`), and optionally `GROQ_API_KEY`. Deploy (~5 min: builds the Docker image, including the UI).
4. You get a permanent `https://zynktron-*.onrender.com` URL. The blueprint sets `CLOUD_ENABLED=true` with `CLOUD_BASE_URL` + `CLOUD_MODELS` (the three tiered NIM defaults) and sets `GROQ_ENABLED=true` with the Groq defaults. Groq stays inactive until you paste `GROQ_API_KEY` into the Render dashboard; after adding it, check `/models` (or the Models page) to confirm live availability.

Notes for 7B:
- The cloud instance is cloud-only by design: every target is a remote provider. There is no local model fallback to worry about.
- Render's free tier sleeps after 15 min without traffic (cold wake ≈ 1 min). Keep it warm with a free ping every 10 minutes (e.g. <https://cron-job.org>) hitting `/health`.
- The free instance has an ephemeral disk, so SQLite request history resets on each redeploy. Use the local deployment (or an external database) if you need persistent history.
- The URL is public: anyone who has it can spend your provider quota (keys stay server-side either way). Keep the link unlisted and set a spend limit on the provider key.
- The Docker image is self-contained (`docker build -t zynktron . && docker run -p 8000:8000 zynktron` works anywhere: LAN box, VPS, Oracle always-free VM).

---

## 6. Mandatory Experimental Evaluation Results

### Experiment 1 — Classification Evaluation
Evaluated on a balanced, stratified dataset of **120 labeled prompts** across 6 task categories (`coding`, `math`, `reasoning`, `summarization`, `general`, `unknown`) with a **70% train / 30% held-out test split**:

| Metric | Rule-Based Classifier | ML Classifier (TF-IDF + LogReg) |
|---|---|---|
| **Accuracy** | **86.11%** | 80.56% |
| **Macro-Precision** | **0.9000** | 0.8505 |
| **Macro-Recall** | **0.8611** | 0.8056 |
| **Macro-F1 Score** | **0.8674** | 0.7949 |

*Findings:* On small prompt datasets, domain-specific regex and keyword patterns achieve strong precision and recall because task intents (e.g. `def`, `solve`, `summarize`) carry sharp lexical signals. The ML classifier achieves 80.56% accuracy and generalizes well to variations not explicitly captured by keyword lists.

### Experiment 2 — Routing Strategy Evaluation
The runner compares three configurations on the same benchmark prompt suite:
1. **Fixed Single-Model Baseline** — the strongest configured cloud target (selected by highest average capability prior in `build_registry()`; with the shipped default tiered NIM list this is `openai:nvidia/nemotron-3.5-super-vl-120b-a12b`)
2. **Rule-Based Routing**
3. **ML-Based Routing**

*Metrics recorded per configuration:* sample count, mean/median latency, average 1–5 quality score, success rate, and fallback rate. All runs are reproducible via `scripts/evaluate_routing.py`; nothing is synthesized. The baseline and fixed fallback are cloud-only and computed from the active registry.

> **Current report status:** the checked-in `experiment2_routing_report.json` is a **historical 5-prompt smoke test from the earlier Ollama-era setup**, kept as a record. In that run every configuration routed to `ollama:qwen3.5:4b`, all quality scores were 5/5, and the run used a small token budget. It validates the evaluation plumbing only and says nothing about the current cloud-only providers. Re-run `scripts/evaluate_routing.py` after configuring at least two distinct active cloud targets (multiple `CLOUD_MODELS` and/or `GROQ_*`) before citing latency or quality differences.

### Experiment 3 — Strategy Benchmark (5 configurations)
`scripts/benchmark_strategies.py` runs five strategies over the same stratified prompt sample and writes `data/evaluation/experiment3_strategy_benchmark.json`:

1. **strong_only** — always the strongest active target (pure policy, no fallback)
2. **cheap_only** — always the cheapest active target (unpriced profiles rank last; pure policy, no fallback)
3. **random** — uniform random target among configured models (bounded fallback)
4. **rule_based** — legacy keyword-rule routing (bounded fallback)
5. **ml_router** — proposed system: multi-dimensional classification + 5-factor decision engine, capability gate, confidence escalation and quality-gate escalation (bounded fallback)

*Metrics recorded per strategy:* sample count, success/fallback/escalation rates, mean & P95 latency, 1–5 answer quality (heuristic rubric, optional `--judge llm` which uses an active provider's default model), token totals, actual spend at published list prices (failed calls cost $0), priced-call coverage, cost reduction versus strong-only, and the **router's own inference cost and latency** (local TF-IDF + LogReg: $0 API cost, measured wall-clock overhead per request).

Reproduce:
```powershell
.venv\Scripts\python scripts\benchmark_strategies.py --max-prompts 120 --workers 2 --max-tokens 512
# optional: --strategies strong_only,cheap_only  --judge llm  --seed 42
```

Lower worker counts avoid provider rate limits. A cheaper strategy is not credited with savings when it fails calls: `cost_reduction_pct_vs_strong` is withheld if its success rate is more than 5 points below strong-only, or if any successful call lacks token/price data.

> **Current report status:** the checked-in 120-prompt run is a real historical run from the Ollama + NIM era. NVIDIA returned HTTP 429 after 62 `ml_router` calls, and the then-configured local Ollama target timed out on `cheap_only` at the 512-token budget. The report records both limitations and withholds cost savings where success rates are not comparable. Re-run the script with the current cloud-only provider configuration after your NIM/Groq quota is confirmed before citing the full comparison.

Honesty notes carried in the report itself: quality averages cover successful answers only (read with success rate), classification accuracy ≠ routing effectiveness, pricing columns are vendor list prices with provenance (NVIDIA's hosted catalog is unpriced unless overridden; Groq preset prices are published list prices), and router overhead is $0 in API spend but **not** free in wall-clock time.

---

## 7. API Specification

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/health` | Service health status |
| `GET` | `/models` | Configured cloud targets with tier, default flag, and live availability from one-token chat probes |
| `POST` | `/models/discover?provider=openai\|groq` | Read one provider's model catalog with a caller-supplied key (`X-Provider-API-Key`) and verify the key; key is never stored or echoed |
| `GET` | `/system/info` | Safe runtime configuration for the UI: `providers[]`, `active_providers[]`, and primary-provider convenience fields (no secrets) |
| `POST` | `/route` | Classifies, routes, executes, and records generation; optional BYOK via `X-Provider-API-Key` + `X-Provider-Name` (defaults to `openai`) |
| `GET` | `/history` | Paginated request metadata with `search`, `category`, `status`, `provider`, `mode`, `limit`, `offset` |
| `GET` | `/analytics` | Aggregates, latency percentiles, token totals, provider/model breakdowns, list-price spend, daily series (`days=7\|30\|90`) |
| `GET` | `/experiments` | On-disk classification, routing, and strategy reports with provenance |

BYOK semantics: when `X-Provider-API-Key` is present, `X-Provider-Name` selects which provider owns that key (`openai` or `groq`; any other value returns `400`). The key is forwarded only to targets belonging to that provider — automatic routing is scoped to it, and fallback/escalation to another provider uses the server's credentials for that provider. Keys are limited to 512 characters and are never persisted or logged.

All endpoints except `GET /health` return `401` when `API_AUTH_TOKEN` is set
and the request lacks `Authorization: Bearer <token>` (or `X-API-Token`).
With the variable unset — the local default — the API is open.

---

## 8. Deployment (Docker & Render)

The repository ships a containerized deployment: FastAPI behind an nginx
reverse proxy that also serves the built React UI, with optional TLS.

```bash
# HTTP (local demo or behind an external TLS layer)
docker compose up --build
# -> UI + API at http://localhost:8080  (API directly on 127.0.0.1:8000)

# TLS profile (requires certificates, see deploy/nginx/tls/README.md)
NGINX_TEMPLATE=tls docker compose up --build
```

Configuration is read from `.env` (git-ignored) with safe defaults:

| Variable | Default | Purpose |
|---|---|---|
| `API_AUTH_TOKEN` | *(empty)* | Shared bearer token for every endpoint except `/health`. **Set this for any network-exposed deployment** — an unauthenticated API can be driven by anyone who can reach it. |
| `STORE_PROMPTS` | `false` | Prompt bodies in History. Keep off for shared deployments. |
| `CLOUD_ENABLED` | `false` (compose) / `true` (Render blueprint) | Enables the primary provider (`openai`). |
| `CLOUD_API_KEY` / `CLOUD_BASE_URL` / `CLOUD_MODELS` | *(empty)* / NVIDIA NIM / three tiered NIM defaults | Primary provider; any OpenAI-compatible endpoint works. Legacy `CLOUD_MODEL` / `OPENAI_*` aliases are accepted. |
| `GROQ_API_KEY` / `GROQ_BASE_URL` / `GROQ_MODELS` / `GROQ_ENABLED` | *(empty)* / Groq / `openai/gpt-oss-20b,openai/gpt-oss-120b` / `false` (`true` in Render blueprint) | Optional second provider (`groq`) for cross-provider fallback; inactive until a key is set. |
| `WEB_PORT` | `8080` | Published UI port. |
| `NGINX_TEMPLATE` | `http` | `http` or `tls` nginx profile. |

**Render blueprint (`render.yaml`).** Render reads the blueprint on Blueprint deploy, builds the Docker image, and prompts for `CLOUD_API_KEY` plus optional `GROQ_API_KEY`. It configures the tiered `CLOUD_*` defaults with `CLOUD_ENABLED=true` and the `GROQ_*` defaults with `GROQ_ENABLED=true` (Groq stays inactive until `GROQ_API_KEY` is supplied in the dashboard). Render's free tier sleeps when idle and has an ephemeral SQLite disk (history resets on redeploy). If your Render service was created before the multi-provider refactor, update its environment variables in the dashboard: replace any stale single `CLOUD_MODEL` (such as a retired NIM model) with `CLOUD_MODELS` or remove it, and add `GROQ_*` if you want the second provider.

How the pieces fit together:

- **Auth at the edge.** The browser never receives `API_AUTH_TOKEN`: the nginx
  template injects it as `X-API-Token` on every proxied `/api/` request
  (`deploy/nginx/http/default.conf.template`). The backend verifies it in
  constant time; `/health` stays open for container health checks. For
  non-browser clients, send `Authorization: Bearer <token>` or `X-API-Token`.
- **Same-origin API.** The frontend is built with `VITE_API_BASE_URL=/api`;
  nginx strips the prefix and proxies to the API. `UVICORN_ROOT_PATH=/api`
  keeps the Swagger UI (`/api/docs`) and OpenAPI `servers` entry correct.
- **Persistence.** The `zynktron-data` volume holds the SQLite history and is
  seeded with `data/evaluation/` (Experiments page) on first start. `docker
  compose down -v` resets it.
- **Pinned dependencies.** `requirements.txt` pins direct dependencies;
  `requirements.lock.txt` is the full freeze the image installs from, so
  builds are reproducible.

To run the API without Docker, `uvicorn app.main:app` behaves exactly as
before — authentication is opt-in via `API_AUTH_TOKEN` and disabled when unset.

---

## 9. Limitations & Honest Engineering Notes
- ZYNKTRON is **cloud-only**: every generation is a remote API call, so latency, availability, and throughput depend on provider network conditions, model access, and account quota. There is no local model fallback.
- Rule-based classification can be sensitive to rare phrasing, while small-sample ML models require careful probability calibration.
- ZYNKTRON logs **metadata only** (latencies, models, categories) by default. Prompt bodies are stored only when `STORE_PROMPTS=true`; keep it off for shared deployments.
- Cloud providers may reject generation with HTTP 403/402 even when the key and model metadata are valid, and catalogs can list models an account cannot call. Availability in ZYNKTRON therefore requires a successful one-token `/chat/completions` probe, not just a `/models` listing. `CLOUD_ENABLED=false` / `GROQ_ENABLED=false` keep providers out of automatic routing until access and credit are confirmed.
- Cost figures are estimates at published list prices. Groq preset prices are from its published catalog with provenance; NVIDIA NIM profiles are intentionally unpriced (the hosted catalog does not publish per-token pricing) so spend stays `None` unless you configure `MODEL_PROFILE_OVERRIDES` or provider price env vars.
- A provider failure is returned as HTTP 200 with `status: "failure"` and an error type. The React UI treats that as a failure; it never masks provider errors as success.
- Fallback is capped at one attempt and requires a genuinely distinct active target. With only one usable target, a provider outage cannot be rescued. Quality-gate escalation is also bounded to one retry on a stronger distinct target and never runs on top of an infrastructure fallback.
- The checked-in routing evaluation (`experiment2_routing_report.json`) is a historical smoke test, and the strategy benchmark (`experiment3_strategy_benchmark.json`) is a historical provider-limited run; only the classification report supports clean comparative claims until the scripts are re-run on current providers.
- The React dashboard reads the API only. Server-side provider keys remain in the server environment and are never bundled into the frontend. A key pasted into the UI stays in that tab's React memory and is scoped to the chosen provider.
- Render's free tier sleeps after inactivity and uses an ephemeral disk; request history is not durable there.
