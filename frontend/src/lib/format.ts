const numberFormatter = new Intl.NumberFormat('en-US')

export function formatNumber(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  return numberFormatter.format(value)
}

export function formatCompact(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  return new Intl.NumberFormat('en-US', { notation: 'compact', maximumFractionDigits: 1 }).format(value)
}

/** Format a 0–1 ratio as a percentage. */
export function formatRatio(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  return `${(value * 100).toFixed(digits)}%`
}

/** Format a value that is already a percentage (0–100). */
export function formatPercent(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  return `${value.toFixed(digits)}%`
}

/**
 * Format a USD amount with adaptive precision: micro-costs from routing are
 * fractions of a cent, so fixed 2-digit formatting would render everything as
 * $0.00 and hide real differences between strategies.
 */
export function formatUsd(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  const abs = Math.abs(value)
  if (abs === 0) return '$0.00'
  if (abs < 0.01) return `$${value.toFixed(6)}`
  if (abs < 1) return `$${value.toFixed(4)}`
  return `$${value.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
}

export function formatMs(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  if (value >= 60_000) return `${(value / 60_000).toFixed(1)} min`
  if (value >= 1_000) return `${(value / 1_000).toFixed(2)} s`
  return `${value.toFixed(0)} ms`
}

export function formatTokens(value: number | null | undefined): string {
  if (value === null || value === undefined) return '—'
  return formatCompact(value)
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return new Intl.DateTimeFormat('en-US', {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  }).format(date)
}

export function formatDateShort(value: string | null | undefined): string {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric' }).format(date)
}

export function formatRelative(value: string | null | undefined): string {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  const deltaSeconds = Math.round((date.getTime() - Date.now()) / 1000)
  const formatter = new Intl.RelativeTimeFormat('en', { numeric: 'auto' })
  const thresholds: Array<[Intl.RelativeTimeFormatUnit, number]> = [
    ['second', 60],
    ['minute', 60],
    ['hour', 24],
    ['day', 30],
    ['month', 12],
    ['year', Number.POSITIVE_INFINITY],
  ]
  let unitValue = deltaSeconds
  for (const [unit, limit] of thresholds) {
    if (Math.abs(unitValue) < limit) return formatter.format(Math.round(unitValue), unit)
    unitValue /= limit
  }
  return formatter.format(Math.round(unitValue), 'year')
}

export function titleCase(value: string | null | undefined): string {
  if (!value) return '—'
  return value.replace(/[_-]/g, ' ').replace(/\b\w/g, (char) => char.toUpperCase())
}

/** Human label for a provider id. The wire id stays "openai" because the
 * endpoint speaks the OpenAI protocol, but the UI names the cloud contract
 * generically so any compatible provider can be configured. */
export function providerLabel(provider: string | null | undefined): string {
  if (!provider) return '—'
  if (provider.toLowerCase() === 'openai') return 'Cloud'
  return titleCase(provider)
}

/** Name the configured cloud endpoint without assuming a vendor. */
export function cloudEndpointLabel(baseUrl: string | null | undefined): string {
  if (!baseUrl) return 'Cloud provider'
  try {
    const host = new URL(baseUrl).hostname.toLowerCase()
    if (host.includes('nvidia.com')) return 'NVIDIA NIM'
    if (host === 'api.openai.com') return 'OpenAI'
    if (host.includes('openrouter.ai')) return 'OpenRouter'
    if (host.includes('groq.com')) return 'Groq'
    if (host === 'api.deepseek.com') return 'DeepSeek'
    if (host.includes('together.xyz')) return 'Together'
    if (host === 'localhost' || host === '127.0.0.1' || host.endsWith('.local')) {
      return 'Local OpenAI-compatible'
    }
  } catch {
    // Fall through to the generic label for malformed URLs.
  }
  return 'OpenAI-compatible'
}

export function truncate(value: string, length = 120): string {
  if (value.length <= length) return value
  return `${value.slice(0, length - 1).trimEnd()}…`
}
