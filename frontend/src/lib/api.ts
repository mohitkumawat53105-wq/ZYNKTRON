/**
 * Typed client for the ZYNKTRON FastAPI backend.
 *
 * Server-configured provider credentials (OpenAI-compatible cloud endpoints;
 * "openai" is the primary endpoint, "groq" the optional second provider) live
 * server-side only and are never sent to the browser. A user may optionally
 * enter their own key for one provider in the UI; it is kept in memory for the
 * tab, sent to the local API only for that provider's discovery/route calls,
 * and never persisted.
 */

/**
 * Base URL for API calls.
 *
 * - Dev server (npm run dev): defaults to the local API on 127.0.0.1:8000.
 * - Production build (npm run build): defaults to "" so every call is
 *   same-origin — the FastAPI app serves the built UI, which is what makes the
 *   deployed site work from any device without CORS or a hardcoded host.
 * - The Docker/nginx profile overrides this with VITE_API_BASE_URL=/api.
 */
export const API_BASE_URL: string =
  (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, '') ??
  (import.meta.env.PROD ? '' : 'http://127.0.0.1:8000')

/**
 * Human-readable API origin for tooltips, footers and error messages.
 * Same-origin builds have an empty API_BASE_URL, so fall back to the page's
 * own origin — that is the host the browser is actually talking to.
 */
export const API_ORIGIN: string =
  API_BASE_URL || (typeof window !== 'undefined' ? window.location.origin : '')

/**
 * Optional bearer token for local development against a token-protected API
 * (`VITE_API_TOKEN`). Production never sets this: the secured nginx profile
 * injects the token at the reverse proxy, so the browser bundle stays secret-
 * free. Leave unset for normal dev and for any public deployment.
 */
const DEV_API_TOKEN: string | undefined = (import.meta.env.VITE_API_TOKEN as string | undefined) || undefined

// ── Domain types (mirror app/schemas.py) ────────────────────

export type TaskCategory = 'general' | 'coding' | 'math' | 'reasoning' | 'summarization' | 'unknown'
export type RoutingMode = 'auto' | 'manual'
export type RequestStatus = 'success' | 'failure'

export interface HealthResponse {
  status: string
  version: string
}

export interface ModelInfo {
  provider: string
  model: string
  available: boolean
  kind: 'cloud'
  configured: boolean
  enabled: boolean
  reachable: boolean
  verification: string
  role: string
  tier: string | null
  is_default: boolean
  context_window: number | null
  base_url: string | null
  detail: string
}

export interface ModelsResponse {
  models: ModelInfo[]
  checked_at: string | null
}

export interface DiscoveredModel {
  id: string
  owned_by: string | null
  created: number | null
}

export interface ProviderModelsResponse {
  provider: string
  base_url: string
  count: number
  models: DiscoveredModel[]
  validated: boolean
  validation_detail: string | null
}

export interface ProviderInfo {
  provider: string
  base_url: string
  configured: boolean
  enabled: boolean
  active: boolean
  models: string[]
  default_model: string | null
  credential_env: string
  enabled_env: string
  models_env: string
}

export interface SystemInfo {
  version: string
  api_host: string
  api_port: number
  request_timeout_seconds: number
  max_prompt_length: number
  default_classifier: string
  classifiers: string[]
  providers: ProviderInfo[]
  active_providers: string[]
  /** Primary cloud provider convenience fields (historical contract). */
  cloud_model: string
  cloud_base_url: string
  cloud_configured: boolean
  cloud_enabled: boolean
  cloud_active: boolean
  cloud_provider: string | null
  store_prompts: boolean
  default_temperature: number
  default_top_p: number
  default_max_tokens: number
  max_output_tokens: number
  analytics_default_days: number
  distinct_fallback_configured: boolean
  database_path_configured: boolean
}

export interface RouteRequest {
  prompt: string
  mode?: RoutingMode
  provider?: string | null
  model?: string | null
  allow_fallback?: boolean
  system_prompt?: string | null
  temperature?: number
  max_tokens?: number
  top_p?: number
}

export interface PromptDimensions {
  complexity: 'low' | 'medium' | 'high'
  reasoning_required: boolean
  coding_required: boolean
  context_length: 'short' | 'medium' | 'long'
  required_accuracy: 'low' | 'medium' | 'high'
  estimated_tokens: number
}

export interface RouteResponse {
  request_id: string
  category: TaskCategory
  classification_rationale: string
  classification_confidence: number | null
  classifier_version: string
  routing_mode: RoutingMode
  selected_provider: string
  selected_model: string
  routing_reason: string
  response_text: string
  latency_ms: number
  fallback_used: boolean
  final_provider: string
  final_model: string
  status: RequestStatus
  input_tokens: number | null
  output_tokens: number | null
  error_type: string | null
  error_message: string | null
  temperature: number
  max_tokens: number
  top_p: number
  /** Multi-dimensional prompt analysis (complexity, accuracy, size). */
  dimensions: PromptDimensions | null
  /** True when the quality gate retried the answer on a stronger model. */
  escalation_used: boolean
  /** Time the router itself spent classifying + deciding (ms). */
  routing_overhead_ms: number | null
  /** List-price spend from provider-reported tokens (null when unpriced). */
  cost_usd: number | null
  /** Pre-generation upper-bound estimate (null when unpriced). */
  estimated_cost_usd: number | null
}

export interface HistoryRecord {
  id: string
  created_at: string
  category: string
  classifier_version: string
  routing_mode: string
  selected_provider: string
  selected_model: string
  final_provider: string
  final_model: string
  routing_reason: string
  latency_ms: number
  status: string
  fallback_used: boolean
  error_type: string | null
  classification_confidence: number | null
  input_tokens: number | null
  output_tokens: number | null
  prompt: string | null
}

export interface HistoryResponse {
  records: HistoryRecord[]
  total: number
  limit: number
  offset: number
  has_more: boolean
}

export interface HistoryParams {
  limit?: number
  offset?: number
  search?: string
  category?: string
  provider?: string
  status?: string
  mode?: string
}

export interface LatencySummary {
  count: number
  average_ms: number
  median_ms: number
  p90_ms: number
  p95_ms: number
}

export interface DailyMetrics {
  date: string
  total: number
  success: number
  failure: number
  fallback: number
  average_latency_ms: number
}

export interface AnalyticsResponse {
  total_requests: number
  successful_requests: number
  failed_requests: number
  success_rate: number
  average_latency_ms: number
  median_latency_ms: number
  latency_p50_ms: number
  latency_p90_ms: number
  latency_p95_ms: number
  requests_by_category: Record<string, number>
  requests_by_model: Record<string, number>
  requests_by_provider: Record<string, number>
  fallback_count: number
  fallback_rate: number
  auto_vs_manual: Record<string, number>
  error_breakdown: Record<string, number>
  latency_by_provider: Record<string, LatencySummary>
  latency_by_model: Record<string, LatencySummary>
  requests_by_day: DailyMetrics[]
  total_input_tokens: number
  total_output_tokens: number
  last_request_at: string | null
  days: number
  /** List-price spend: provider-reported tokens (null when nothing priced). */
  actual_spend_usd: number | null
  /** Pre-generation upper-bound spend across priced requests. */
  estimated_spend_usd: number | null
  /** What the same tokens would cost on the strongest configured target. */
  baseline_spend_usd: number | null
  savings_usd: number | null
  savings_pct: number | null
  spend_by_model: Record<string, number>
  /** False when some successful rows lacked tokens or a known price. */
  pricing_complete: boolean
  unpriced_requests: number
  /** Router's own classify+decide overhead (ms), measured per request. */
  router_avg_overhead_ms: number | null
  escalation_count: number
  escalation_rate: number
}

export interface ExperimentFile {
  key: string
  available: boolean
  relative_path: string
  generated_at: string | null
  report: Record<string, unknown> | null
  error: string | null
}

export interface ExperimentsResponse {
  classification: ExperimentFile
  routing: ExperimentFile
  strategy: ExperimentFile
  dataset_size: number | null
}

// ── Errors ──────────────────────────────────────────────────

export class ApiError extends Error {
  status: number
  detail: string

  constructor(message: string, status: number, detail = '') {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
  }
}

function messageFromDetail(payload: unknown): string {
  if (!payload || typeof payload !== 'object') return ''
  const detail = (payload as { detail?: unknown }).detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail
      .map((item) => {
        if (item && typeof item === 'object') {
          const entry = item as { msg?: string; loc?: unknown[] }
          const location = Array.isArray(entry.loc) ? entry.loc.filter((part) => part !== 'body').join('.') : ''
          return [location, entry.msg].filter(Boolean).join(': ')
        }
        return String(item)
      })
      .join(' · ')
  }
  return ''
}

async function fetchJson<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      headers: {
        Accept: 'application/json',
        ...(init?.body ? { 'Content-Type': 'application/json' } : {}),
        ...(DEV_API_TOKEN ? { Authorization: `Bearer ${DEV_API_TOKEN}` } : {}),
        ...(init?.headers ?? {}),
      },
    })
  } catch (error) {
    throw new ApiError(
      `Cannot reach the ZYNKTRON API at ${API_ORIGIN}. Is the backend running?`,
      0,
      error instanceof Error ? error.message : String(error),
    )
  }

  const text = await response.text()
  let payload: unknown = null
  if (text) {
    try {
      payload = JSON.parse(text)
    } catch {
      payload = null
    }
  }

  if (!response.ok) {
    const detail = messageFromDetail(payload)
    throw new ApiError(detail || `Request failed with HTTP ${response.status}.`, response.status, text.slice(0, 500))
  }

  return payload as T
}

// ── Endpoints ───────────────────────────────────────────────

export function fetchHealth(): Promise<HealthResponse> {
  return fetchJson<HealthResponse>('/health')
}

export function fetchSystemInfo(): Promise<SystemInfo> {
  return fetchJson<SystemInfo>('/system/info')
}

export function fetchModels(): Promise<ModelsResponse> {
  return fetchJson<ModelsResponse>('/models')
}

/**
 * List the models a caller-supplied cloud API key can see on the server's
 * configured OpenAI-compatible endpoint.
 *
 * The key travels in a request header to our own API, which makes one
 * read-only GET /models call upstream. It is never placed in a URL, stored,
 * logged, or included in the response.
 */
export function discoverProviderModels(
  apiKey: string,
  provider = 'openai',
): Promise<ProviderModelsResponse> {
  const query = new URLSearchParams({ provider })
  return fetchJson<ProviderModelsResponse>(`/models/discover?${query.toString()}`, {
    method: 'POST',
    headers: { 'X-Provider-API-Key': apiKey },
  })
}

export function fetchAnalytics(days = 30): Promise<AnalyticsResponse> {
  return fetchJson<AnalyticsResponse>(`/analytics?days=${encodeURIComponent(days)}`)
}

export function fetchHistory(params: HistoryParams = {}): Promise<HistoryResponse> {
  const query = new URLSearchParams()
  if (params.limit !== undefined) query.set('limit', String(params.limit))
  if (params.offset !== undefined) query.set('offset', String(params.offset))
  if (params.search?.trim()) query.set('search', params.search.trim())
  if (params.category) query.set('category', params.category)
  if (params.provider) query.set('provider', params.provider)
  if (params.status) query.set('status', params.status)
  if (params.mode) query.set('mode', params.mode)
  const suffix = query.toString()
  return fetchJson<HistoryResponse>(`/history${suffix ? `?${suffix}` : ''}`)
}

export function routePrompt(
  request: RouteRequest,
  apiKey?: string | null,
  provider = 'openai',
): Promise<RouteResponse> {
  const headers: Record<string, string> = {}
  if (apiKey) {
    headers['X-Provider-API-Key'] = apiKey
    headers['X-Provider-Name'] = provider
  }
  return fetchJson<RouteResponse>('/route', {
    method: 'POST',
    body: JSON.stringify(request),
    headers: Object.keys(headers).length ? headers : undefined,
  })
}

export function fetchExperiments(): Promise<ExperimentsResponse> {
  return fetchJson<ExperimentsResponse>('/experiments')
}
