/**
 * Bring-your-own-key (BYOK) session state.
 *
 * A key belongs to exactly one provider ("openai" = primary cloud endpoint,
 * "groq" = optional second provider). The key is deliberately held only in
 * React memory: no localStorage, no sessionStorage, no cookies, no logs. It
 * survives client-side navigation between pages but disappears on refresh or
 * when the user clears it.
 */
import { createContext, useCallback, useContext, useMemo, useRef, useState, type ReactNode } from 'react'

import { discoverProviderModels, type DiscoveredModel } from '@/lib/api'

type ByokStatus = 'idle' | 'loading' | 'ready' | 'error'

interface ByokContextValue {
  apiKey: string | null
  /** Provider that owns the connected key (or the last attempted connect). */
  provider: string | null
  models: DiscoveredModel[]
  baseUrl: string | null
  validated: boolean
  validationDetail: string | null
  status: ByokStatus
  error: string | null
  connect: (key: string, provider?: string) => Promise<boolean>
  clear: () => void
}

const ByokContext = createContext<ByokContextValue | null>(null)

export function ByokProvider({ children }: { children: ReactNode }) {
  const [apiKey, setApiKey] = useState<string | null>(null)
  const [provider, setProvider] = useState<string | null>(null)
  const [models, setModels] = useState<DiscoveredModel[]>([])
  const [baseUrl, setBaseUrl] = useState<string | null>(null)
  const [validated, setValidated] = useState(false)
  const [validationDetail, setValidationDetail] = useState<string | null>(null)
  const [status, setStatus] = useState<ByokStatus>('idle')
  const [error, setError] = useState<string | null>(null)
  const requestId = useRef(0)

  const connect = useCallback(async (key: string, providerName = 'openai'): Promise<boolean> => {
    const trimmed = key.trim()
    if (!trimmed) return false
    const normalizedProvider = providerName.trim().toLowerCase() || 'openai'

    const current = ++requestId.current
    setProvider(normalizedProvider)
    setApiKey(trimmed)
    setStatus('loading')
    setError(null)

    try {
      const data = await discoverProviderModels(trimmed, normalizedProvider)
      if (requestId.current !== current) return false
      setModels(data.models)
      setBaseUrl(data.base_url)
      setValidated(data.validated)
      setValidationDetail(data.validation_detail)
      setStatus('ready')
      return true
    } catch (caught) {
      if (requestId.current !== current) return false
      // A key that failed verification must not be used for generation. Keep
      // the attempted provider so the UI can explain which target rejected it.
      setApiKey(null)
      setModels([])
      setBaseUrl(null)
      setValidated(false)
      setValidationDetail(null)
      setStatus('error')
      setError(caught instanceof Error ? caught.message : 'Could not load models for this key.')
      return false
    }
  }, [])

  const clear = useCallback(() => {
    requestId.current += 1
    setApiKey(null)
    setProvider(null)
    setModels([])
    setBaseUrl(null)
    setValidated(false)
    setValidationDetail(null)
    setStatus('idle')
    setError(null)
  }, [])

  const value = useMemo(
    () => ({
      apiKey,
      provider,
      models,
      baseUrl,
      validated,
      validationDetail,
      status,
      error,
      connect,
      clear,
    }),
    [
      apiKey,
      provider,
      models,
      baseUrl,
      validated,
      validationDetail,
      status,
      error,
      connect,
      clear,
    ],
  )

  return <ByokContext.Provider value={value}>{children}</ByokContext.Provider>
}

export function useByok(): ByokContextValue {
  const context = useContext(ByokContext)
  if (!context) throw new Error('useByok must be used inside <ByokProvider>.')
  return context
}
