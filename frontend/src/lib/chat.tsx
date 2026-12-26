import { createContext, useCallback, useContext, useEffect, useMemo, useReducer, useRef, type ReactNode } from 'react'
import { toast } from 'sonner'

import {
  chatReducer,
  loadChatState,
  newId,
  nowIso,
  saveChatState,
  type ChatSettings,
  type ChatState,
  type ChatThread,
} from '@/lib/chat-store'
import { routePrompt, type RouteRequest } from '@/lib/api'
import { useByok } from '@/lib/byok'
import { formatMs } from '@/lib/format'

interface ChatContextValue {
  threads: ChatThread[]
  activeThreadId: string | null
  activeThread: ChatThread | null
  draft: string
  settings: ChatSettings
  sending: boolean
  newChat: () => void
  selectThread: (id: string) => void
  deleteThread: (id: string) => void
  clearAll: () => void
  setDraft: (draft: string) => void
  updateSettings: (patch: Partial<ChatSettings>) => void
  applyDefaults: (defaults: Pick<ChatSettings, 'temperature' | 'maxTokens' | 'topP'>) => void
  resetSettings: () => void
  sendPrompt: (prompt: string) => void
  retryAssistant: (threadId: string, assistantId: string) => void
}

const ChatContext = createContext<ChatContextValue | null>(null)

function getSessionStorage(): Storage | null {
  try {
    return typeof window !== 'undefined' ? window.sessionStorage : null
  } catch {
    return null
  }
}

function buildRequest(prompt: string, settings: ChatSettings): RouteRequest {
  return {
    prompt,
    mode: settings.mode,
    provider: settings.mode === 'manual' ? settings.provider : null,
    model: settings.mode === 'manual' ? settings.model : null,
    allow_fallback: settings.allowFallback,
    system_prompt: settings.systemPrompt.trim() || null,
    temperature: settings.temperature,
    max_tokens: settings.maxTokens,
    top_p: settings.topP,
  }
}

export function ChatProvider({ children }: { children: ReactNode }) {
  const [state, dispatch] = useReducer(chatReducer, null, () => loadChatState(getSessionStorage()))
  const stateRef = useRef<ChatState>(state)
  const byok = useByok()

  useEffect(() => {
    stateRef.current = state
  }, [state])

  // Debounced persistence keeps typing smooth; pagehide flushes the latest
  // draft when the tab is closed or backgrounded.
  useEffect(() => {
    const storage = getSessionStorage()
    const timer = window.setTimeout(() => saveChatState(storage, state), 250)
    return () => window.clearTimeout(timer)
  }, [state])

  useEffect(() => {
    const flush = () => saveChatState(getSessionStorage(), stateRef.current)
    window.addEventListener('pagehide', flush)
    return () => {
      window.removeEventListener('pagehide', flush)
      flush()
    }
  }, [])

  const activeThread = useMemo(
    () => state.threads.find((thread) => thread.id === state.activeThreadId) ?? null,
    [state.threads, state.activeThreadId],
  )

  const newChat = useCallback(() => {
    dispatch({ type: 'new-chat', id: newId() })
  }, [])

  const selectThread = useCallback((id: string) => {
    dispatch({ type: 'select-thread', id })
  }, [])

  const deleteThread = useCallback((id: string) => {
    dispatch({ type: 'delete-thread', id, fallbackId: newId() })
  }, [])

  const clearAll = useCallback(() => {
    dispatch({ type: 'clear-all', id: newId() })
  }, [])

  const setDraft = useCallback((draft: string) => {
    dispatch({ type: 'set-draft', draft })
  }, [])

  const updateSettings = useCallback((patch: Partial<ChatSettings>) => {
    dispatch({ type: 'update-settings', patch })
  }, [])

  const applyDefaults = useCallback(
    (defaults: Pick<ChatSettings, 'temperature' | 'maxTokens' | 'topP'>) => {
      dispatch({ type: 'apply-defaults', defaults })
    },
    [],
  )

  const resetSettings = useCallback(() => {
    dispatch({ type: 'reset-settings' })
  }, [])

  const runRequest = useCallback(
    async (threadId: string, assistantId: string, prompt: string) => {
      const request = buildRequest(prompt, stateRef.current.settings)
      try {
        const response = await routePrompt(request, byok.apiKey, byok.provider ?? 'openai')
        dispatch({ type: 'send-success', threadId, assistantId, response })
        if (response.status === 'success') {
          toast.success(`Answered by ${response.final_model} in ${formatMs(response.latency_ms)}`)
        } else {
          toast.error(response.error_message?.slice(0, 140) || 'Generation failed.')
        }
      } catch (caught) {
        const message = caught instanceof Error ? caught.message : 'Request failed.'
        dispatch({ type: 'send-failure', threadId, assistantId, error: message })
        toast.error(message.slice(0, 140))
      }
    },
    [byok.apiKey, byok.provider],
  )

  const sendPrompt = useCallback(
    (prompt: string) => {
      const trimmed = prompt.trim()
      if (!trimmed || stateRef.current.sending) return
      const threadId = stateRef.current.activeThreadId ?? newId()
      const assistantId = newId()
      const createdAt = nowIso()
      dispatch({
        type: 'send-start',
        threadId,
        user: {
          id: newId(),
          role: 'user',
          content: trimmed,
          createdAt,
          status: 'done',
        },
        assistant: {
          id: assistantId,
          role: 'assistant',
          content: '',
          createdAt,
          status: 'pending',
        },
      })
      void runRequest(threadId, assistantId, trimmed)
    },
    [runRequest],
  )

  const retryAssistant = useCallback(
    (threadId: string, assistantId: string) => {
      if (stateRef.current.sending) return
      const thread = stateRef.current.threads.find((entry) => entry.id === threadId)
      if (!thread) return
      const index = thread.messages.findIndex((message) => message.id === assistantId)
      const prompt = index > 0 ? thread.messages[index - 1] : undefined
      if (!prompt || prompt.role !== 'user') return
      dispatch({ type: 'retry-start', threadId, assistantId })
      void runRequest(threadId, assistantId, prompt.content)
    },
    [runRequest],
  )

  const value = useMemo<ChatContextValue>(
    () => ({
      threads: state.threads,
      activeThreadId: state.activeThreadId,
      activeThread,
      draft: state.draft,
      settings: state.settings,
      sending: state.sending,
      newChat,
      selectThread,
      deleteThread,
      clearAll,
      setDraft,
      updateSettings,
      applyDefaults,
      resetSettings,
      sendPrompt,
      retryAssistant,
    }),
    [
      state.threads,
      state.activeThreadId,
      state.draft,
      state.settings,
      state.sending,
      activeThread,
      newChat,
      selectThread,
      deleteThread,
      clearAll,
      setDraft,
      updateSettings,
      applyDefaults,
      resetSettings,
      sendPrompt,
      retryAssistant,
    ],
  )

  return <ChatContext.Provider value={value}>{children}</ChatContext.Provider>
}

export function useChat(): ChatContextValue {
  const context = useContext(ChatContext)
  if (!context) throw new Error('useChat must be used inside <ChatProvider>.')
  return context
}
