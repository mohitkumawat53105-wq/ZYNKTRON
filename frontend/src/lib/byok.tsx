/**
 * Bring-your-own-key (BYOK) session state.
 *
 * The key is deliberately held only in React memory: no localStorage, no
 * sessionStorage, no cookies, no logs. It survives client-side navigation
 * between pages but disappears on refresh or when the user clears it.
 */
import { createContext, useCallback, useContext, useMemo, useRef, useState, type ReactNode } from 'react'

import { discoverProviderModels, type DiscoveredModel } from '@/lib/api'

export type ByokStatus = 'idle' | 'loading' | 'ready' | 'error'

interface ByokContextValue {
  apiKey: string | null
  models: DiscoveredModel[]
  baseUrl: string | null
  validated: boolean
  validationDetail: string | null
  status: ByokStatus
  error: string | null
  connect: (key: string) => Promise<boolean>
  clear: () => void
}

const ByokContext = createContext<ByokContextValue | null>(null)

export function ByokProvider({ children }: { children: ReactNode }) {
  const [apiKey, setApiKey] = useState<string | null>(null)
  const [models, setModels] = useState<DiscoveredModel[]>([])
  const [baseUrl, setBaseUrl] = useState<string | null>(null)
  const [validated, setValidated] = useState(false)
  const [validationDetail, setValidationDetail] = useState<string | null>(null)
  const [status, setStatus] = useState<ByokStatus>('idle')
  const [error, setError] = useState<string | null>(null)
  const requestId = useRef(0)

  const connect = useCallback(async (key: string): Promise<boolean> => {
    const trimmed = key.trim()
    if (!trimmed) return false

    const current = ++requestId.current
    setApiKey(trimmed)
    setStatus('loading')
    setError(null)

    try {
      const data = await discoverProviderModels(trimmed)
      if (requestId.current !== current) return false
      setModels(data.models)
      setBaseUrl(data.base_url)
      setValidated(data.validated)
      setValidationDetail(data.validation_detail)
      setStatus('ready')
      return true
    } catch (caught) {
      if (requestId.current !== current) return false
      // A key that failed verification must not be used for generation.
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
