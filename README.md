# ZYNKTRON — Intelligent LLM Routing

ZYNKTRON is an intelligent LLM request router that automatically analyzes incoming user prompts, determines their task category, selects the most suitable available LLM (local or cloud), generates responses with bounded fallback, and tracks latency, success rates, and performance analytics.

Instead of requiring users to guess and manually select an AI model for every request, ZYNKTRON makes this decision automatically while still providing manual override and complete decision transparency.

---

## 1. System Architecture

```
User Prompt (React Dashboard / REST API)
       │
       ▼
 Fast API Backend (`POST /route`)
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
    ├── Configurable Category-to-Target Mapping
    └── Manual Mode Override
       │
       ▼
 4. Bounded Fallback Execution (Max 1 retry; eligible errors only)
    ├── Primary Target: Ollama (`qwen3.5:4b`) or OpenAI-compatible Cloud (NVIDIA NIM default)
    └── Fallback Target: Alternative Provider / Model
       │
       ▼
 5. Persistence & Analytics (SQLite Repository)
       │
       ▼
 Response Assembly & Real-Time Visualization
```

---

## 2. Technology Stack & Hardware Alignment

| Component | Technology | Rationale |
|---|---|---|
| Core Language | Python 3.11+ (tested on Python 3.14) | Universal compatibility |
| Backend API | FastAPI + Uvicorn | High-performance async REST framework |
| Frontend UI | React 19 + Vite + Tailwind CSS + Recharts | Dashboard: playground, registry, analytics, history, experiments |
| Local LLM Engine | Ollama (`qwen3.5:4b`) | Fits within 4 GB VRAM budget; supports CPU fallback |
| Cloud LLM | Any OpenAI-compatible API (NVIDIA NIM default) | Optional cloud reasoning target |
| Machine Learning | Scikit-learn (TF-IDF + Logistic Regression) | Lightweight, interpretable classifier |
| Storage & Logging | SQLite | Zero-infrastructure local database |
| Data Processing | Pandas | Offline evaluation table aggregation |
| Testing | Pytest + HTTPX | Automated unit & integration testing |

### Hardware Fit (NVIDIA RTX 3050 Laptop 4GB VRAM & CPU)
- **VRAM Budget:** 4 GB dedicated VRAM.
- **Model Choice:** Quantized 3B–4B models (`qwen3.5:4b` or `qwen2.5:3b` at Q4_K_M) occupy ~2.0–3.3 GB of VRAM, leaving adequate space for the KV cache.
- **CPU Offloading:** Teammates without a dedicated GPU can run Ollama purely on CPU and 16 GB system RAM without code modifications.

---

## 3. Repository Structure

```text
ZYNKTRON/
├── app/
│   ├── __init__.py
│   ├── config.py                # Environment & settings loader
│   ├── main.py                  # FastAPI application entrypoint
│   ├── schemas.py               # Shared Pydantic schemas & contracts
│   ├── api/
│   │   ├── __init__.py
│   │   ├── auth.py               # Optional bearer-token middleware (API_AUTH_TOKEN)
│   │   └── routes.py            # /health, /models, /system/info, /route, /history, /analytics, /experiments
│   ├── classifiers/
│   │   ├── __init__.py          # Classifier factory
│   │   ├── base.py              # BaseClassifier ABC interface
│   │   ├── rule_based.py        # Keyword/regex pattern classifier
│   │   └── ml_classifier.py     # TF-IDF + Logistic Regression classifier
│   ├── providers/
│   │   ├── __init__.py          # Provider factory
│   │   ├── base.py              # BaseProvider ABC & exception hierarchy
│   │   ├── ollama_provider.py   # Ollama REST adapter
│   │   └── openai_provider.py   # OpenAI-compatible adapter (NVIDIA NIM default)
│   ├── router/
│   │   ├── __init__.py
│   │   ├── routing_engine.py    # Category-to-model selection & manual override
│   │   └── fallback.py          # Bounded fallback manager (1-retry limit)
│   ├── services/
│   │   ├── __init__.py
│   │   ├── experiments.py       # Reads on-disk evaluation reports
│   │   └── orchestrator.py      # End-to-end pipeline coordinator
│   └── storage/
│       ├── __init__.py
│       └── database.py          # SQLite repository & metrics engine
├── frontend/
│   ├── src/
│   │   ├── pages/               # Overview, Playground, Models, Analytics, History, Experiments, Architecture
│   │   ├── components/          # UI primitives, charts, layout
│   │   └── lib/                 # Typed API client, formatters
│   ├── package.json
│   └── vite.config.ts
├── data/
│   └── evaluation/              # Benchmark prompts & experiment reports
│       ├── dataset.json
│       ├── experiment1_classification_report.json
│       └── experiment2_routing_report.json
├── models/
│   └── classifier.joblib        # Trained Scikit-learn model artifact
├── scripts/
│   ├── generate_dataset.py      # Balanced dataset generator (120 prompts)
│   ├── evaluate_classifiers.py  # Experiment 1 benchmark runner
│   └── evaluate_routing.py      # Experiment 2 routing benchmark runner
├── deploy/
│   └── nginx/
│       ├── http/                 # HTTP nginx profile (SPA + /api proxy + edge token)
│       └── tls/                  # TLS profile: redirect, HSTS, certificates mount
├── tests/
│   ├── test_api.py              # FastAPI endpoints tests
│   ├── test_auth.py             # Token gate: open default, 401/200 matrix, CORS preflight
│   ├── test_classifiers.py      # Rule & ML classifier tests
│   ├── test_database.py         # SQLite persistence & metrics tests
│   ├── test_fallback.py         # Bounded fallback & error eligibility tests
│   ├── test_providers.py        # Ollama & cloud adapter tests
│   └── test_routing.py          # Routing engine & manual override tests
├── .dockerignore
├── .env.example
├── .gitignore
├── Dockerfile                   # API image (python:3.14-slim, non-root)
├── docker-compose.yml           # api + web (+ optional ollama profile)
├── requirements.txt             # Direct dependencies, pinned
├── requirements.lock.txt        # Full freeze; installs into the image
└── README.md
```

---

## 4. Team Division & Ownership

| Member | Focus Area | Key Deliverables |
|---|---|---|
| **Member 1** | Backend & Provider Integration | FastAPI routes, Ollama adapter, cloud provider adapter, error normalization |
| **Member 2** | Intelligence & Routing Policy | Rule classifier, TF-IDF ML model, routing engine, fallback manager |
| **Member 3** | UI, Storage & Evaluation | React dashboard, SQLite analytics, pytest suite, benchmark scripts |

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
*(Optional: add `CLOUD_API_KEY` and point `CLOUD_BASE_URL` + `CLOUD_MODEL` at any OpenAI-compatible provider: NVIDIA NIM (the shipped default), OpenAI, OpenRouter, Groq, DeepSeek, Together, or a local vLLM/LM Studio server. ZYNKTRON works 100% offline with Ollama if the cloud key is left blank. Keep `CLOUD_ENABLED=false` unless cloud credit is confirmed. Legacy `OPENAI_*` names are still accepted, but `CLOUD_*` wins.)*

**Bring your own key (BYOK).** You can also leave the server key blank and paste a key into **Models → Use your own provider API key**. The key must belong to the endpoint shown in that card (the server's `CLOUD_BASE_URL`). ZYNKTRON reads that provider's model catalog, confirms the key with a one-token test request (some providers expose their catalog anonymously, so a listing alone is not proof), and adds the discovered models to the Playground picker for the browser tab. The key is held only in React memory: it is never written to `localStorage`, the database, request history, or logs, and is sent to the API only for model discovery/verification and that tab's cloud requests. Server-configured keys remain separate and are never sent to the browser.

**Playground chats are tab-scoped.** Threads, the composer draft, and run parameters are kept in `sessionStorage` so switching between pages never loses a conversation; they disappear when the tab closes. Every message is still routed independently: earlier turns are displayed for context but are not sent to the model, because `POST /route` accepts one prompt per call. API keys are never part of that stored chat state.

Relevant runtime flags:

| Variable | Default | Purpose |
|---|---|---|
| `CLOUD_API_KEY` / `CLOUD_BASE_URL` / `CLOUD_MODEL` | — / `https://integrate.api.nvidia.com/v1` / `nvidia/nemotron-3-ultra-550b-a55b` | Cloud target. NVIDIA NIM is the default; any OpenAI-compatible endpoint works. Legacy `OPENAI_*` aliases are accepted. |
| `CLOUD_ENABLED` | `false` | Allows cloud routing. A key alone is not enough. |
| `STORE_PROMPTS` | `false` | Stores prompt text in SQLite for local search. Off by default for privacy. |
| `OLLAMA_NUM_CTX` | `4096` | Local context window. |
| `OLLAMA_NUM_PREDICT` | `512` | Default max generated tokens. |
| `OLLAMA_THINK` | `false` | Disables Qwen thinking traces for faster responses. |
| `OLLAMA_KEEP_ALIVE` | `10m` | Keeps the local model warm between requests. |
| `DEFAULT_TEMPERATURE` / `DEFAULT_TOP_P` | `0.2` / `0.9` | Generation defaults surfaced to the UI. |
| `CONFIDENCE_ESCALATION_THRESHOLD` | `0.55` | Below this classification confidence the router ignores the label and escalates to the strongest target. |
| `QUALITY_ESCALATION_ENABLED` / `QUALITY_ESCALATION_MIN_SCORE` | `true` / `3` | Quality gate: an answer scoring below 1–5 minimum gets exactly one bounded retry on a stronger model. |
| `LOCAL_PREFERENCE_LOW_COMPLEXITY` | `true` | Prefers the $0 local target for low-complexity prompts (capability gate still applies first). |
| `AVAILABILITY_CACHE_SECONDS` | `60` | TTL for provider availability probes used by the decision engine. |
| `CLOUD_PRICE_INPUT_PER_MTOK` / `CLOUD_PRICE_OUTPUT_PER_MTOK` | vendor list price | Override list-price USD per million tokens for the configured cloud target when your contract differs. Legacy `OPENAI_PRICE_*` names are accepted. |
| `MODEL_PROFILE_OVERRIDES` | — | JSON keyed by `provider:model` to override capability scores or `cost_in`/`cost_out` per profile. |

### Step 4: Ensure Ollama is Running
In a terminal, verify Ollama:
```powershell
ollama list
```
*(If the daemon is not running, run `ollama serve` in a background terminal).*

### Step 5: Run the Test Suites
```powershell
.venv\Scripts\pytest -q
cd frontend
npm.cmd test
npm.cmd run build
```
*(The backend pytest suite and frontend vitest suite must pass; the build must typecheck cleanly.)*

### Step 6: Start Services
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

### Step 7: Serve as a Website (any device)
`npm run build` writes `frontend/dist`, and FastAPI then serves the UI **and** the API from one process — one port, one origin, no CORS:

```powershell
.\start-website.ps1          # builds if needed, starts Ollama + API + a public tunnel, prints URLs
.\start-website.ps1 -NoTunnel  # local + LAN only
.\start-website.ps1 -Stop      # stop the API and tunnel
```

The script does the same as running the pieces by hand:

```powershell
cd frontend; npm.cmd run build; cd ..
.venv\Scripts\uvicorn app.main:app --host 0.0.0.0 --port 8000
```

- Same network: open `http://<PC-IP>:8000` (e.g. `http://192.168.1.8:8000`) from a phone or laptop.
- Public internet: the launcher prints a tunnel URL — free Cloudflare quick tunnel by default (**changes on every run**), or a **permanent** one when `NGROK_AUTHTOKEN` + `NGROK_DOMAIN` are set in `.env` (Step 8A).
- Deep links and refresh work on any path (`/playground`, `/history`, …): an `Accept`-based middleware returns `index.html` for browser navigations to UI paths, while JSON clients (`Accept: application/json` or `*/*`) always reach the API endpoints of the same name.
- Provider keys stay in `.env` on the server; the browser bundle is built with a same-origin API base (`VITE_API_BASE_URL` unset) and never contains secrets.

### Step 8: Permanent URL + always-on cloud instance

Two links, two behaviors — same app:

| | Local (this PC) | Cloud (Render) |
|---|---|---|
| Run when | PC on | always (free tier sleeps when idle, wakes in ~1 min) |
| Local model (Ollama) | ✅ yes | ❌ no GPU — falls back to cloud automatically |
| Cloud model (OpenAI-compatible; NVIDIA NIM default) | ✅ yes | ✅ yes |
| URL | `http://<PC-IP>:8000` + tunnel | permanent `https://…onrender.com` |
| History data | full, persistent | resets on redeploy (ephemeral disk) |

**8A — Permanent public URL on your PC (free, 2 min):**
1. Sign up at <https://dashboard.ngrok.com> (free plan: one static dev domain + monthly traffic caps).
2. Copy **Your Authtoken**, and under **Domains → New +** claim your free dev domain (e.g. `my-zynktron.ngrok-free.app`).
3. Put both in your git-ignored `.env`:
   ```powershell
   NGROK_AUTHTOKEN=2abc...      # Your Authtoken
   NGROK_DOMAIN=my-zynktron.ngrok-free.app
   ```
4. Run `.\start-website.ps1` — it prints the **same URL every time**. (Delete the two lines to fall back to the rotating quick tunnel.)

**8B — Always-on cloud instance (free, works when your PC is off):**
1. Create a GitHub repo and push: `git remote add origin https://github.com/<you>/ZYNKTRON.git && git push -u origin main` (auth via `gh auth login` or a PAT).
2. Render dashboard → **New → Blueprint** → select the repo. Render reads `render.yaml`.
3. When prompted, paste `CLOUD_API_KEY` (an NVIDIA NIM `nvapi-…` key by default, or a key for whatever OpenAI-compatible endpoint you set in `render.yaml`). Deploy (~5 min: builds the Docker image, including the UI).
4. You get a permanent `https://zynktron-*.onrender.com` URL. `CLOUD_ENABLED=true` and the NVIDIA NIM endpoint come from the blueprint — nothing else to configure unless you switch providers.

Notes for 8B:
- The cloud instance has no Ollama, so the Models page honestly shows the local target as unavailable; general/summarization prompts whose primary target is local **automatically retry on the cloud target** (bounded fallback, `app/router/fallback.py`).
- Free Render sleeps after 15 min without traffic (cold wake ≈ 1 min). Keep it warm with a free ping every 10 minutes (e.g. <https://cron-job.org>) hitting `/health`.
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
1. **Fixed Single-Model Baseline** (`ollama:qwen3.5:4b`)
2. **Rule-Based Routing**
3. **ML-Based Routing**

*Metrics recorded per configuration:* sample count, mean/median latency, average 1–5 quality score, success rate, and fallback rate. All runs are reproducible via `scripts/evaluate_routing.py`; nothing is synthesized.

> **Current report status:** the checked-in `experiment2_routing_report.json` is a **5-prompt smoke test**, not a comparative benchmark. Every configuration routed every prompt to `ollama:qwen3.5:4b`, all quality scores were 5/5, and the run used a small token budget. It validates the evaluation plumbing only. Re-run the script after enabling a genuinely distinct second target before citing latency or quality differences.

### Experiment 3 — Strategy Benchmark (5 configurations)
`scripts/benchmark_strategies.py` runs five strategies over the same stratified prompt sample and writes `data/evaluation/experiment3_strategy_benchmark.json`:

1. **strong_only** — always the strongest configured target (pure policy, no fallback)
2. **cheap_only** — always the cheapest target (pure policy, no fallback)
3. **random** — uniform random target (bounded fallback)
4. **rule_based** — legacy keyword-rule routing (bounded fallback)
5. **ml_router** — proposed system: multi-dimensional classification + 5-factor decision engine, capability gate, confidence escalation and quality-gate escalation (bounded fallback)

*Metrics recorded per strategy:* sample count, success/fallback/escalation rates, mean & P95 latency, 1–5 answer quality (heuristic rubric, optional `--judge llm`), token totals, actual spend at published list prices (failed calls cost $0), priced-call coverage, cost reduction versus strong-only, and the **router's own inference cost and latency** (local TF-IDF + LogReg: $0 API cost, measured wall-clock overhead per request).

Reproduce:
```powershell
.venv\Scripts\python scripts\benchmark_strategies.py --max-prompts 120 --workers 2 --max-tokens 512
# optional: --strategies strong_only,cheap_only  --judge llm  --seed 42
```

Lower worker counts avoid cloud rate limits and local-VRAM contention. A cheaper strategy is not credited with savings when it fails calls: `cost_reduction_pct_vs_strong` is withheld if its success rate is more than 5 points below strong-only, or if any successful call lacks token/price data.

> **Current report status:** the checked-in 120-prompt run is real but provider-limited. NVIDIA returned HTTP 429 after 62 `ml_router` calls, and the local Ollama target timed out on `cheap_only` at the 512-token budget. The report states both limitations and withholds cost savings where success rates are not comparable; re-run after the NIM quota resets and with Ollama healthy before citing the full comparison.

Honesty notes carried in the report itself: quality averages cover successful answers only (read with success rate), classification accuracy ≠ routing effectiveness, pricing columns are vendor list prices with provenance (NVIDIA's hosted catalog bills free credits), and router overhead is $0 in API spend but **not** free in wall-clock time.

---

## 7. API Specification

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/health` | Service health status |
| `GET` | `/models` | Configured models, roles, and real-time availability |
| `GET` | `/system/info` | Safe runtime configuration for the UI (no secrets) |
| `POST` | `/route` | Classifies, routes, executes, and records generation |
| `GET` | `/history` | Paginated request metadata with `search`, `category`, `status`, `provider`, `mode`, `limit`, `offset` |
| `GET` | `/analytics` | Aggregates, latency percentiles, token totals, provider/model breakdowns, daily series (`days=7\|30\|90`) |
| `GET` | `/experiments` | On-disk classification and routing reports with provenance |

All endpoints except `GET /health` return `401` when `API_AUTH_TOKEN` is set
and the request lacks `Authorization: Bearer <token>` (or `X-API-Token`).
With the variable unset — the local default — the API is open.

---

## 8. Deployment (Docker)

The repository ships a containerized deployment: FastAPI behind an nginx
reverse proxy that also serves the built React UI, with optional TLS and an
optional bundled Ollama.

```bash
# HTTP (local demo or behind an external TLS layer)
docker compose up --build
# -> UI + API at http://localhost:8080  (API directly on 127.0.0.1:8000)

# TLS profile (requires certificates, see deploy/nginx/tls/README.md)
NGINX_TEMPLATE=tls docker compose up --build

# With a bundled Ollama instead of one on the host
docker compose --profile ollama up --build   # set OLLAMA_BASE_URL=http://ollama:11434
```

Configuration is read from `.env` (git-ignored) with safe defaults:

| Variable | Default | Purpose |
|---|---|---|
| `API_AUTH_TOKEN` | *(empty)* | Shared bearer token for every endpoint except `/health`. **Set this for any network-exposed deployment** — an unauthenticated API can be driven by anyone who can reach it. |
| `STORE_PROMPTS` | `false` | Prompt bodies in History. Keep off for shared deployments. |
| `CLOUD_ENABLED` | `false` | Cloud routing stays opt-in. |
| `CLOUD_API_KEY` / `CLOUD_BASE_URL` / `CLOUD_MODEL` | *(empty)* / NVIDIA NIM / `nvidia/nemotron-3-ultra-550b-a55b` | Cloud target; any OpenAI-compatible endpoint. Legacy `OPENAI_*` aliases are accepted. |
| `WEB_PORT` | `8080` | Published UI port. |
| `NGINX_TEMPLATE` | `http` | `http` or `tls` nginx profile. |
| `OLLAMA_BASE_URL` | `http://host.docker.internal:11434` | Ollama on the host. |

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
- Local inference latency depends directly on GPU VRAM availability and hardware offload. Warm runs still take several seconds.
- Rule-based classification can be sensitive to rare phrasing, while small-sample ML models require careful probability calibration.
- ZYNKTRON logs **metadata only** (latencies, models, categories) by default. Prompt bodies are stored only when `STORE_PROMPTS=true`, which is intended for local demos; keep it off for shared deployments.
- Cloud providers may reject generation with HTTP 403/402 even when the key and model metadata are valid; NVIDIA NIM is a common example. `CLOUD_ENABLED=false` keeps the provider out of automatic routing; the UI shows it as configured but disabled instead of sending traffic into a guaranteed failure. Set `CLOUD_API_KEY`, `CLOUD_BASE_URL` and `CLOUD_MODEL` (the shipped defaults target `https://integrate.api.nvidia.com/v1` with `nvidia/nemotron-3-ultra-550b-a55b`), then enable cloud routing only after confirming credit.
- A provider failure is returned as HTTP 200 with `status: "failure"` and an error type. The React UI treats that as a failure; it never masks provider errors as success.
- Fallback is capped at one attempt and requires a genuinely distinct configured target. With only one usable local target, a local outage cannot be rescued.
- The checked-in routing evaluation is a smoke test; only the classification report supports comparative claims.
- The React dashboard reads the API only. Provider keys remain server-side and are never bundled into the frontend.
