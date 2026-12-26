import { afterEach, describe, expect, it, vi } from 'vitest'

import { ApiError, discoverProviderModels, fetchHistory, routePrompt } from './api'

function mockResponse(body: unknown, status = 200) {
  return {
    ok: status >= 200 && status < 300,
    status,
    text: async () => JSON.stringify(body),
  } as Response
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('api client', () => {
  it('builds history filters and pagination into the query string', async () => {
    const fetchMock = vi.fn(async (..._args: [RequestInfo | URL, RequestInit?]) =>
      mockResponse({ records: [], total: 0, limit: 5, offset: 10, has_more: false }),
    )
    vi.stubGlobal('fetch', fetchMock)

    await fetchHistory({
      limit: 5,
      offset: 10,
      search: 'binary tree',
      category: 'coding',
      status: 'success',
      mode: 'auto',
    })

    const url = String(fetchMock.mock.calls[0][0])
    expect(url).toContain('/history?')
    expect(url).toContain('limit=5')
    expect(url).toContain('offset=10')
    expect(url).toContain('search=binary+tree')
    expect(url).toContain('category=coding')
    expect(url).toContain('status=success')
    expect(url).toContain('mode=auto')
  })

  it('sends a JSON POST body to /route', async () => {
    const fetchMock = vi.fn(async (..._args: [RequestInfo | URL, RequestInit?]) =>
      mockResponse({ request_id: 'req-1', status: 'success' }),
    )
    vi.stubGlobal('fetch', fetchMock)

    await routePrompt({ prompt: 'hello', mode: 'auto', temperature: 0.2 })

    const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit]
    expect(url).toContain('/route')
    expect(init.method).toBe('POST')
    expect(JSON.parse(String(init.body))).toMatchObject({ prompt: 'hello', mode: 'auto' })
  })

  it('forwards a BYOK key only through the provider headers', async () => {
    const fetchMock = vi.fn(async (..._args: [RequestInfo | URL, RequestInit?]) =>
      mockResponse({ request_id: 'req-1', status: 'success' }),
    )
    vi.stubGlobal('fetch', fetchMock)

    await routePrompt({ prompt: 'hello', mode: 'manual', provider: 'openai', model: 'test-model' }, 'nvapi-user-key')

    const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit]
    expect(url).not.toContain('nvapi-user-key')
    expect(init.headers).toMatchObject({
      'X-Provider-API-Key': 'nvapi-user-key',
      'X-Provider-Name': 'openai',
    })
    expect(String(init.body)).not.toContain('nvapi-user-key')
  })

  it('scopes the BYOK provider header to groq when requested', async () => {
    const fetchMock = vi.fn(async (..._args: [RequestInfo | URL, RequestInit?]) =>
      mockResponse({ request_id: 'req-1', status: 'success' }),
    )
    vi.stubGlobal('fetch', fetchMock)

    await routePrompt(
      { prompt: 'hello', mode: 'manual', provider: 'groq', model: 'openai/gpt-oss-20b' },
      'gsk-user-key',
      'groq',
    )

    const [, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit]
    expect(init.headers).toMatchObject({
      'X-Provider-API-Key': 'gsk-user-key',
      'X-Provider-Name': 'groq',
    })
  })

  it('discovers models with a POST and no key in the URL or body', async () => {
    const fetchMock = vi.fn(async (..._args: [RequestInfo | URL, RequestInit?]) =>
      mockResponse({ provider: 'openai', base_url: 'https://example.test/v1', count: 0, models: [] }),
    )
    vi.stubGlobal('fetch', fetchMock)

    await discoverProviderModels('nvapi-user-key')

    const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit]
    expect(url).toContain('/models/discover?provider=openai')
    expect(url).not.toContain('nvapi-user-key')
    expect(init.method).toBe('POST')
    expect(init.headers).toMatchObject({ 'X-Provider-API-Key': 'nvapi-user-key' })
    expect(init.body).toBeUndefined()
  })

  it('discovers models for the selected groq provider', async () => {
    const fetchMock = vi.fn(async (..._args: [RequestInfo | URL, RequestInit?]) =>
      mockResponse({ provider: 'groq', base_url: 'https://api.groq.com/openai/v1', count: 0, models: [] }),
    )
    vi.stubGlobal('fetch', fetchMock)

    await discoverProviderModels('gsk-user-key', 'groq')

    const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit]
    expect(url).toContain('/models/discover?provider=groq')
    expect(url).not.toContain('gsk-user-key')
    expect(init.headers).toMatchObject({ 'X-Provider-API-Key': 'gsk-user-key' })
  })

  it('surfaces FastAPI error details as ApiError', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => mockResponse({ detail: 'Manual routing mode requires provider.' }, 400)),
    )

    await expect(routePrompt({ prompt: 'hello', mode: 'manual' })).rejects.toMatchObject({
      name: 'ApiError',
      status: 400,
      message: 'Manual routing mode requires provider.',
    })
  })

  it('reports an actionable message when the backend is unreachable', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => {
        throw new TypeError('fetch failed')
      }),
    )

    await expect(fetchHistory({ limit: 1 })).rejects.toBeInstanceOf(ApiError)
    await expect(fetchHistory({ limit: 1 })).rejects.toThrow(/Cannot reach the ZYNKTRON API/)
  })
})
