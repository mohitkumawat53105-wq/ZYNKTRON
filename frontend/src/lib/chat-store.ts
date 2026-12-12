import type { RouteResponse, RoutingMode } from '@/lib/api'

/**
 * Client-side chat state for the Playground.
 *
 * This store holds the conversation threads, the composer draft and the
 * generation parameters so navigating between pages never discards them. It
 * is persisted to sessionStorage (tab-scoped, cleared when the tab closes) and
 * deliberately never receives the BYOK API key: that key stays in React
 * memory only.
 */

export const CHAT_STORAGE_KEY = 'zynktron.chat.v1'
export const MAX_THREADS = 20
export const MAX_MESSAGES_PER_THREAD = 60
export const MAX_TITLE_LENGTH = 60
export const MAX_PROMPT_LENGTH = 4000
export const MAX_STORED_MESSAGE_LENGTH = 40_000

export interface ChatSettings {
  mode: RoutingMode
  provider: string | null
  model: string | null
  temperature: number
  maxTokens: number
  topP: number
  systemPrompt: string
  allowFallback: boolean
}

export type ChatMessageStatus = 'done' | 'pending' | 'error'

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  createdAt: string
  status: ChatMessageStatus
  response?: RouteResponse
  error?: string | null
}

export interface ChatThread {
  id: string
  title: string
  createdAt: string
  updatedAt: string
  messages: ChatMessage[]
}

export interface ChatState {
  threads: ChatThread[]
  activeThreadId: string | null
  draft: string
  settings: ChatSettings
  settingsCustomized: boolean
  sending: boolean
}

export const DEFAULT_SETTINGS: ChatSettings = {
  mode: 'auto',
  provider: null,
  model: null,
  temperature: 0.2,
  maxTokens: 512,
  topP: 0.9,
  systemPrompt: '',
  allowFallback: true,
}

export type ChatAction =
  | { type: 'new-chat'; id: string }
  | { type: 'select-thread'; id: string }
  | { type: 'delete-thread'; id: string; fallbackId: string }
  | { type: 'clear-all'; id: string }
  | { type: 'set-draft'; draft: string }
  | { type: 'update-settings'; patch: Partial<ChatSettings> }
  | { type: 'apply-defaults'; defaults: Pick<ChatSettings, 'temperature' | 'maxTokens' | 'topP'> }
  | { type: 'reset-settings' }
  | {
      type: 'send-start'
      threadId: string
      user: ChatMessage
      assistant: ChatMessage
    }
  | {
      type: 'retry-start'
      threadId: string
      assistantId: string
    }
  | {
      type: 'send-success'
      threadId: string
      assistantId: string
      response: RouteResponse
    }
  | {
      type: 'send-failure'
      threadId: string
      assistantId: string
      error: string
    }

export function newId(): string {
  const cryptoApi = typeof globalThis !== 'undefined' ? globalThis.crypto : undefined
  if (cryptoApi?.randomUUID) return cryptoApi.randomUUID()
  return `id-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`
}

export function nowIso(): string {
  return new Date().toISOString()
}

/** Collapse whitespace and keep the first line short enough for the sidebar. */
export function deriveTitle(prompt: string): string {
  const normalized = prompt.replace(/\s+/g, ' ').trim()
  if (!normalized) return 'New chat'
  if (normalized.length <= MAX_TITLE_LENGTH) return normalized
  return `${normalized.slice(0, MAX_TITLE_LENGTH - 1).trimEnd()}…`
}

export function createThread(id: string = newId()): ChatThread {
  const timestamp = nowIso()
  return {
    id,
    title: 'New chat',
    createdAt: timestamp,
    updatedAt: timestamp,
    messages: [],
  }
}

export function createInitialState(): ChatState {
  const thread = createThread()
  return {
    threads: [thread],
    activeThreadId: thread.id,
    draft: '',
    settings: { ...DEFAULT_SETTINGS },
    settingsCustomized: false,
    sending: false,
  }
}

function replaceThread(state: ChatState, thread: ChatThread): ChatThread[] {
  return state.threads.map((entry) => (entry.id === thread.id ? thread : entry))
}

function findThread(state: ChatState, id: string): ChatThread | undefined {
  return state.threads.find((thread) => thread.id === id)
}

function withUpdatedThread(
  state: ChatState,
  threadId: string,
  update: (thread: ChatThread) => ChatThread,
): ChatState {
  const thread = findThread(state, threadId)
  if (!thread) return state
  return { ...state, threads: replaceThread(state, update(thread)) }
}

export function chatReducer(state: ChatState, action: ChatAction): ChatState {
  switch (action.type) {
    case 'new-chat': {
      const active = state.activeThreadId ? findThread(state, state.activeThreadId) : undefined
      if (active && active.messages.length === 0) {
        return { ...state, draft: '' }
      }
      const reusable = state.threads.find((thread) => thread.messages.length === 0)
      if (reusable) {
        return { ...state, activeThreadId: reusable.id, draft: '' }
      }
      const thread = createThread(action.id)
      return {
        ...state,
        threads: [thread, ...state.threads].slice(0, MAX_THREADS),
        activeThreadId: thread.id,
        draft: '',
      }
    }

    case 'select-thread': {
      if (!findThread(state, action.id)) return state
      return { ...state, activeThreadId: action.id }
    }

    case 'delete-thread': {
      const remaining = state.threads.filter((thread) => thread.id !== action.id)
      if (state.activeThreadId !== action.id) {
        return { ...state, threads: remaining }
      }
      const next = remaining[0] ?? createThread(action.fallbackId)
      return {
        ...state,
        threads: remaining.length ? remaining : [next],
        activeThreadId: next.id,
      }
    }

    case 'clear-all': {
      const thread = createThread(action.id)
      return {
        ...state,
        threads: [thread],
        activeThreadId: thread.id,
        draft: '',
      }
    }

    case 'set-draft':
      return { ...state, draft: action.draft.slice(0, MAX_PROMPT_LENGTH) }

    case 'update-settings':
      return {
        ...state,
        settings: { ...state.settings, ...action.patch },
        settingsCustomized: true,
      }

    case 'apply-defaults':
      if (state.settingsCustomized) return state
      return {
        ...state,
        settings: { ...state.settings, ...action.defaults },
      }

    case 'reset-settings':
      return {
        ...state,
        settings: { ...DEFAULT_SETTINGS },
        settingsCustomized: false,
      }

    case 'send-start': {
      const existing = findThread(state, action.threadId)
      const base = existing ?? createThread(action.threadId)
      const firstUserMessage = base.messages.every((message) => message.role !== 'user')
      const thread: ChatThread = {
        ...base,
        title: firstUserMessage ? deriveTitle(action.user.content) : base.title,
        updatedAt: action.user.createdAt,
        messages: [...base.messages, action.user, action.assistant].slice(-MAX_MESSAGES_PER_THREAD),
      }
      return {
        ...state,
        // Move the active thread to the front so the sidebar reads as a
        // most-recently-used list and trimming removes the coldest chat.
        threads: [thread, ...state.threads.filter((entry) => entry.id !== thread.id)].slice(0, MAX_THREADS),
        activeThreadId: thread.id,
        draft: '',
        sending: true,
      }
    }

    case 'retry-start':
      return {
        ...withUpdatedThread(state, action.threadId, (thread) => ({
          ...thread,
          updatedAt: nowIso(),
          messages: thread.messages.map((message) =>
            message.id === action.assistantId
              ? { ...message, status: 'pending', error: null, response: undefined }
              : message,
          ),
        })),
        sending: true,
      }

    case 'send-success': {
      const response = action.response
      const failed = response.status === 'failure'
      return {
        ...withUpdatedThread(state, action.threadId, (thread) => ({
          ...thread,
          updatedAt: nowIso(),
          messages: thread.messages.map((message) =>
            message.id === action.assistantId
              ? {
                  ...message,
                  status: failed ? 'error' : 'done',
                  content: response.response_text,
                  error: failed ? response.error_message ?? response.response_text : null,
                  response,
                }
              : message,
          ),
        })),
        sending: false,
      }
    }

    case 'send-failure':
      return {
        ...withUpdatedThread(state, action.threadId, (thread) => ({
          ...thread,
          updatedAt: nowIso(),
          messages: thread.messages.map((message) =>
            message.id === action.assistantId
              ? {
                  ...message,
                  status: 'error',
                  content: action.error,
                  error: action.error,
                  response: undefined,
                }
              : message,
          ),
        })),
        sending: false,
      }

    default:
      return state
  }
}

// ── Persistence ─────────────────────────────────────────────

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function stringValue(value: unknown, fallback = '', max = MAX_STORED_MESSAGE_LENGTH): string {
  return typeof value === 'string' ? value.slice(0, max) : fallback
}

function isoValue(value: unknown): string {
  if (typeof value === 'string' && !Number.isNaN(new Date(value).getTime())) return value
  return nowIso()
}

function numberInRange(value: unknown, min: number, max: number, fallback: number): number {
  if (typeof value !== 'number' || !Number.isFinite(value)) return fallback
  return Math.min(max, Math.max(min, value))
}

function isRouteResponse(value: unknown): value is RouteResponse {
  return (
    isRecord(value) &&
    typeof value.request_id === 'string' &&
    typeof value.response_text === 'string' &&
    (value.status === 'success' || value.status === 'failure')
  )
}

function sanitizeSettings(value: unknown): { settings: ChatSettings; customized: boolean } {
  if (!isRecord(value)) return { settings: { ...DEFAULT_SETTINGS }, customized: false }
  const mode = value.mode === 'manual' ? 'manual' : 'auto'
  return {
    settings: {
      mode,
      provider: typeof value.provider === 'string' ? value.provider.slice(0, 200) : null,
      model: typeof value.model === 'string' ? value.model.slice(0, 300) : null,
      temperature: numberInRange(value.temperature, 0, 2, DEFAULT_SETTINGS.temperature),
      maxTokens: Math.round(numberInRange(value.maxTokens, 16, 2048, DEFAULT_SETTINGS.maxTokens)),
      topP: numberInRange(value.topP, 0, 1, DEFAULT_SETTINGS.topP),
      systemPrompt: stringValue(value.systemPrompt, '', MAX_PROMPT_LENGTH),
      allowFallback: typeof value.allowFallback === 'boolean' ? value.allowFallback : true,
    },
    customized: value.customized === true,
  }
}

function sanitizeMessage(value: unknown): ChatMessage | null {
  if (!isRecord(value)) return null
  const role = value.role === 'user' ? 'user' : value.role === 'assistant' ? 'assistant' : null
  if (!role) return null
  const rawStatus = value.status === 'pending' ? 'pending' : value.status === 'error' ? 'error' : 'done'
  const response = isRouteResponse(value.response) ? value.response : undefined
  const interrupted = rawStatus === 'pending'
  return {
    id: typeof value.id === 'string' && value.id ? value.id.slice(0, 100) : newId(),
    role,
    content: stringValue(value.content),
    createdAt: isoValue(value.createdAt),
    status: interrupted ? 'error' : rawStatus,
    response,
    error: interrupted
      ? 'This response was interrupted by a page reload.'
      : typeof value.error === 'string'
        ? value.error.slice(0, 2000)
        : null,
  }
}

function sanitizeThread(value: unknown): ChatThread | null {
  if (!isRecord(value)) return null
  const rawMessages = Array.isArray(value.messages) ? value.messages : []
  const messages = rawMessages
    .map(sanitizeMessage)
    .filter((message): message is ChatMessage => message !== null)
    .slice(-MAX_MESSAGES_PER_THREAD)
  if (!messages.length) return null
  const createdAt = isoValue(value.createdAt)
  return {
    id: typeof value.id === 'string' && value.id ? value.id.slice(0, 100) : newId(),
    title: stringValue(value.title, deriveTitle(messages[0]?.content ?? ''), 120),
    createdAt,
    updatedAt: isoValue(value.updatedAt),
    messages,
  }
}

/** Read tab-scoped state defensively; corrupt or oversized data never throws. */
export function loadChatState(storage: Storage | null): ChatState {
  if (!storage) return createInitialState()
  let raw: string | null = null
  try {
    raw = storage.getItem(CHAT_STORAGE_KEY)
  } catch {
    return createInitialState()
  }
  if (!raw) return createInitialState()

  try {
    const parsed: unknown = JSON.parse(raw)
    if (!isRecord(parsed)) return createInitialState()
    const rawThreads = Array.isArray(parsed.threads) ? parsed.threads : []
    const threads = rawThreads
      .map(sanitizeThread)
      .filter((thread): thread is ChatThread => thread !== null)
      .slice(0, MAX_THREADS)
      .sort((a, b) => new Date(b.updatedAt).getTime() - new Date(a.updatedAt).getTime())
    const activeThreadId =
      typeof parsed.activeThreadId === 'string' && threads.some((thread) => thread.id === parsed.activeThreadId)
        ? parsed.activeThreadId
        : threads[0]?.id ?? null
    const { settings, customized } = sanitizeSettings(parsed.settings)
    if (!threads.length) {
      const thread = createThread()
      return {
        threads: [thread],
        activeThreadId: thread.id,
        draft: stringValue(parsed.draft, '', MAX_PROMPT_LENGTH),
        settings,
        settingsCustomized: customized,
        sending: false,
      }
    }
    return {
      threads,
      activeThreadId,
      draft: stringValue(parsed.draft, '', MAX_PROMPT_LENGTH),
      settings,
      settingsCustomized: customized,
      sending: false,
    }
  } catch {
    return createInitialState()
  }
}

/** Persist non-secret chat state. The BYOK key is never part of this payload. */
export function saveChatState(storage: Storage | null, state: ChatState): void {
  if (!storage) return
  const payload = {
    threads: state.threads.slice(0, MAX_THREADS),
    activeThreadId: state.activeThreadId,
    draft: state.draft.slice(0, MAX_PROMPT_LENGTH),
    settings: { ...state.settings, customized: state.settingsCustomized },
  }
  try {
    storage.setItem(CHAT_STORAGE_KEY, JSON.stringify(payload))
  } catch {
    // Quota or privacy-mode failure: keep the in-memory experience and drop
    // the oldest half of the history rather than breaking the Playground.
    try {
      storage.setItem(
        CHAT_STORAGE_KEY,
        JSON.stringify({ ...payload, threads: state.threads.slice(0, Math.ceil(MAX_THREADS / 2)) }),
      )
    } catch {
      // Ignore: persistence is a convenience, not a requirement.
    }
  }
}
