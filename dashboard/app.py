"""
MavRoutiq — Streamlit Interactive Web Application.

Provides:
1. Main Router Chat Interface with real-time routing explanation & latency metrics.
2. Analytics & Observability Dashboard with category breakdowns, latency distributions, and fallback stats.
3. System Health & Model Status Inspector.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

# Add project root to sys.path
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import httpx
import pandas as pd
import streamlit as st

from app.config import settings

# Page configuration
st.set_page_config(
    page_title="MavRoutiq — Multi-Model Router",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

API_BASE_URL = settings.api_base_url


def check_api_health() -> bool:
    """Check if FastAPI backend is reachable."""
    try:
        res = httpx.get(f"{API_BASE_URL}/health", timeout=2.0)
        return res.status_code == 200
    except Exception:
        return False


def get_available_models() -> list[dict]:
    """Fetch available models from API (or local orchestrator)."""
    try:
        res = httpx.get(
            f"{API_BASE_URL}/models", timeout=3.0,
            headers=settings.api_auth_headers,
        )
        if res.status_code == 200:
            return res.json().get("models", [])
    except Exception:
        pass
    # Fallback to local import
    try:
        from app.services.orchestrator import orchestrator
        return [m.model_dump() for m in orchestrator.list_available_models()]
    except Exception:
        return []


def send_route_request(payload: dict) -> dict:
    """Submit prompt to /route endpoint or execute via orchestrator directly."""
    try:
        res = httpx.post(
            f"{API_BASE_URL}/route", json=payload,
            timeout=float(settings.REQUEST_TIMEOUT_SECONDS),
            headers=settings.api_auth_headers,
        )
        if res.status_code == 200:
            return res.json()
        else:
            return {"status": "failure", "response_text": f"API Error {res.status_code}: {res.text}"}
    except Exception:
        # Direct execution fallback
        try:
            from app.schemas import RouteRequest
            from app.services.orchestrator import orchestrator
            req = RouteRequest(**payload)
            resp = orchestrator.process(req)
            return resp.model_dump()
        except Exception as exc:
            return {"status": "failure", "response_text": f"Execution error: {exc}"}


def get_history(limit: int = 20) -> list[dict]:
    """Retrieve history records."""
    try:
        res = httpx.get(
            f"{API_BASE_URL}/history?limit={limit}", timeout=3.0,
            headers=settings.api_auth_headers,
        )
        if res.status_code == 200:
            return res.json().get("records", [])
    except Exception:
        pass
    try:
        from app.storage.database import db_repository
        return [r.model_dump() for r in db_repository.get_history(limit=limit)]
    except Exception:
        return []


def get_analytics() -> dict:
    """Retrieve analytics aggregate."""
    try:
        res = httpx.get(
            f"{API_BASE_URL}/analytics", timeout=3.0,
            headers=settings.api_auth_headers,
        )
        if res.status_code == 200:
            return res.json()
    except Exception:
        pass
    try:
        from app.storage.database import db_repository
        return db_repository.get_analytics().model_dump()
    except Exception:
        return {}


# ── Sidebar ─────────────────────────────────────────────────

with st.sidebar:
    st.title("⚡ MavRoutiq")
    st.caption("Intelligent Multi-Model Routing System")
    st.divider()

    api_online = check_api_health()
    if api_online:
        st.success("🟢 FastAPI Backend Online")
    else:
        st.info("ℹ️ Local Engine Direct Mode (Backend offline)")

    st.subheader("Model Status")
    models = get_available_models()
    if models:
        for m in models:
            badge = "🟢" if m["available"] else "⚪"
            st.write(f"{badge} **{m['provider']}** / `{m['model']}`")
    else:
        st.write("No models detected.")

    st.divider()
    st.markdown("### Settings")
    st.write(f"**Default Ollama:** `{settings.OLLAMA_MODEL}`")
    st.write(f"**Gemini Model:** `{settings.GEMINI_MODEL}`")
    st.write(f"**Gemini Key:** {'Configured ✅' if settings.gemini_available else 'Not Set 💻'}")
    st.write(
        f"**OpenAI-compatible:** `{settings.OPENAI_MODEL}` @ `{settings.OPENAI_BASE_URL}` — "
        f"{'Configured ✅' if settings.openai_available else 'Not Set 💻'}"
    )
    st.write(f"**Active Cloud Target:** `{settings.cloud_provider or 'none (local only)'}`")


# ── Navigation Tabs ─────────────────────────────────────────

tab_chat, tab_analytics, tab_history, tab_about = st.tabs([
    "💬 Router Chat",
    "📊 Observability Analytics",
    "📜 Request History",
    "ℹ️ Architecture",
])


# ── Tab 1: Router Chat ──────────────────────────────────────

with tab_chat:
    st.header("Prompt Routing & Execution")
    st.write("Submit a prompt below. MavRoutiq will automatically classify the task category and dispatch to the optimal model.")

    col1, col2 = st.columns([3, 1])

    with col2:
        st.markdown("#### Routing Controls")
        mode_choice = st.radio(
            "Routing Mode",
            options=["Automatic (Intelligent)", "Manual Override"],
            index=0,
            help="Automatic uses the classifier & routing policy. Manual allows explicit model selection.",
        )
        is_manual = mode_choice == "Manual Override"

        manual_provider = None
        manual_model = None

        if is_manual:
            manual_provider = st.selectbox(
                "Select Provider",
                options=["ollama", "gemini", "openai"],
                index=0,
            )
            model_options = {
                "ollama": [settings.OLLAMA_MODEL, settings.OLLAMA_CODING_MODEL or "qwen2.5-coder:3b"],
                "gemini": [settings.GEMINI_MODEL],
                "openai": [settings.OPENAI_MODEL],
            }
            manual_model = st.selectbox(
                "Select Model",
                options=model_options.get(manual_provider, []),
            )

        allow_fallback = st.checkbox(
            "Enable Automatic Fallback",
            value=True,
            help="If the primary provider fails, automatically fallback to alternative model.",
        )

    with col1:
        prompt_input = st.text_area(
            "Enter your prompt:",
            height=140,
            placeholder="e.g., 'Write a Python function to sort a list of dictionaries by key' or 'Solve 3x + 12 = 45'",
        )

        submit_btn = st.button("🚀 Route & Generate", type="primary", use_container_width=True)

    if submit_btn:
        if not prompt_input.strip():
            st.warning("Please enter a valid prompt.")
        else:
            payload = {
                "prompt": prompt_input.strip(),
                "mode": "manual" if is_manual else "auto",
                "provider": manual_provider,
                "model": manual_model,
                "allow_fallback": allow_fallback,
            }

            with st.spinner("Classifying and generating..."):
                result = send_route_request(payload)

            st.divider()

            # Display Routing Information Cards
            metric_col1, metric_col2, metric_col3, metric_col4 = st.columns(4)

            category = result.get("category", "unknown")
            latency = result.get("latency_ms", 0)
            final_prov = result.get("final_provider", "unknown")
            final_mod = result.get("final_model", "unknown")
            fallback_used = result.get("fallback_used", False)
            status = result.get("status", "unknown")

            # Category badge colors
            cat_emojis = {
                "coding": "💻 Coding",
                "math": "📐 Mathematics",
                "reasoning": "🧠 Reasoning",
                "summarization": "📝 Summarization",
                "general": "🌐 General Knowledge",
                "unknown": "❓ Unknown",
            }

            with metric_col1:
                st.metric("Detected Category", cat_emojis.get(category, category.title()))
            with metric_col2:
                st.metric("Selected Model", f"{final_prov}:{final_mod}")
            with metric_col3:
                st.metric("End-to-End Latency", f"{latency:.1f} ms")
            with metric_col4:
                fallback_label = "⚠️ Triggered" if fallback_used else "No (Primary OK)"
                st.metric("Fallback", fallback_label)

            # Rationale explanation box
            st.info(f"**Routing Rationale:** {result.get('routing_reason', 'N/A')}")
            if result.get("classification_rationale"):
                st.caption(f"Classifier Rationale: {result.get('classification_rationale')}")

            # Generated Answer Box
            st.markdown("### Generated Response")
            if status == "success":
                st.markdown(result.get("response_text", ""))
            else:
                st.error(f"Generation Failed: {result.get('response_text', '')}")


# ── Tab 2: Analytics & Observability ────────────────────────

with tab_analytics:
    st.header("Observability & Performance Analytics")
    analytics = get_analytics()

    if not analytics or analytics.get("total_requests", 0) == 0:
        st.info("No requests logged yet. Submit prompts in the Chat tab to view live analytics.")
    else:
        # Top KPI Metrics
        m1, m2, m3, m4, m5 = st.columns(5)
        total = analytics.get("total_requests", 0)
        successful = analytics.get("successful_requests", 0)
        success_rate = analytics.get("success_rate", 0.0) * 100
        avg_lat = analytics.get("average_latency_ms", 0.0)
        fallback_cnt = analytics.get("fallback_count", 0)

        m1.metric("Total Requests", total)
        m2.metric("Successful", successful)
        m3.metric("Success Rate", f"{success_rate:.1f}%")
        m4.metric("Avg Latency", f"{avg_lat:.0f} ms")
        m5.metric("Fallbacks", fallback_cnt)

        st.divider()

        # Visualizations
        chart_col1, chart_col2 = st.columns(2)

        with chart_col1:
            st.subheader("Requests by Task Category")
            cat_data = analytics.get("requests_by_category", {})
            if cat_data:
                df_cat = pd.DataFrame(list(cat_data.items()), columns=["Category", "Count"])
                st.bar_chart(df_cat.set_index("Category"))

        with chart_col2:
            st.subheader("Model Usage Distribution")
            model_data = analytics.get("requests_by_model", {})
            if model_data:
                df_model = pd.DataFrame(list(model_data.items()), columns=["Model", "Count"])
                st.bar_chart(df_model.set_index("Model"))

        chart_col3, chart_col4 = st.columns(2)
        with chart_col3:
            st.subheader("Routing Mode: Auto vs Manual")
            mode_data = analytics.get("auto_vs_manual", {})
            if mode_data:
                df_mode = pd.DataFrame(list(mode_data.items()), columns=["Mode", "Count"])
                st.dataframe(df_mode, hide_index=True, use_container_width=True)

        with chart_col4:
            st.subheader("Provider Breakdown")
            prov_data = analytics.get("requests_by_provider", {})
            if prov_data:
                df_prov = pd.DataFrame(list(prov_data.items()), columns=["Provider", "Count"])
                st.dataframe(df_prov, hide_index=True, use_container_width=True)


# ── Tab 3: Request History ──────────────────────────────────

with tab_history:
    st.header("Request Execution History")
    history_records = get_history(limit=50)

    if not history_records:
        st.write("No requests recorded in database yet.")
    else:
        df_history = pd.DataFrame(history_records)
        columns_to_show = [
            "id", "created_at", "category", "routing_mode",
            "final_provider", "final_model", "latency_ms", "status", "fallback_used"
        ]
        available_cols = [c for c in columns_to_show if c in df_history.columns]
        st.dataframe(df_history[available_cols], use_container_width=True)


# ── Tab 4: Architecture & Design ────────────────────────────

with tab_about:
    st.header("MavRoutiq System Architecture")
    st.markdown("""
    ### Pipeline Workflow
    ```
    User Prompt (Streamlit / API)
          │
          ▼
    1. Input Validation & Request ID Generation
          │
          ▼
    2. Intelligent Task Classification (Rule-Based & TF-IDF ML)
          │
          ▼
    3. Routing Decision Engine (Category-to-Target Policy & Manual Override)
          │
          ▼
    4. Bounded Fallback Execution (1 Retry on Timeout / RateLimit / Service Down)
          │
          ▼
    5. Persistence & Analytics (SQLite Repository)
          │
          ▼
    Response with Routing Rationale & Latency Metadata
    ```

    ### Key Technical Principles:
    - **No hardcoded secrets:** Loaded strictly from `.env`.
    - **Lightweight hardware fit:** Supports CPU-only or RTX 3050 4GB VRAM.
    - **Bounded resilience:** Strict 1-retry fallback; never retries bad requests or 401 auth errors.
    - **Observability-first:** Every decision and millisecond is tracked in SQLite.
    """)
