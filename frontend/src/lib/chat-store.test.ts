import { describe, expect, it } from 'vitest'

import {
  CHAT_STORAGE_KEY,
  chatReducer,
  createInitialState,
  deriveTitle,
  loadChatState,
  saveChatState,
  type ChatState,
} from './chat-store'

class MemoryStorage implements Storage {
  private values = new Map<string, string>()

  get length(): number {
    return this.values.size
  }

  clear(): void {
    this.values.clear()
  }

  getItem(key: string): string | null {
    return this.values.get(key) ?? null
  }

  key(index: number): string | null {
    return Array.from(this.values.keys())[index] ?? null
  }

  removeItem(key: string): void {
    this.values.delete(key)
  }

  setItem(key: string, value: string): void {
    this.values.set(key, value)
  }
}

function stateWithExchange(): ChatState {
  const base = createInitialState()
  const threadId = base.activeThreadId!
  return chatReducer(base, {
    type: 'send-start',
    threadId,
    user: {
      id: 'user-1',
      role: 'user',
      content: 'Explain how a hash table handles collisions.',
      createdAt: '2026-12-12T10:00:00.000Z',
      status: 'done',
    },
    assistant: {
      id: 'assistant-1',
      role: 'assistant',
      content: '',
      createdAt: '2026-12-12T10:00:00.000Z',
      status: 'pending',
    },
  })
}

describe('chat store', () => {
  it('derives a compact chat title from the first prompt', () => {
    expect(deriveTitle('  Explain   how a hash table works.  ')).toBe('Explain how a hash table works.')
    const long = deriveTitle('a'.repeat(100))
    expect(long.endsWith('…')).toBe(true)
    expect(long.length).toBe(60)
  })

  it('reuses an empty chat instead of creating duplicates', () => {
    const state = createInitialState()
    const next = chatReducer(state, { type: 'new-chat', id: 'new-thread' })
    expect(next.threads).toHaveLength(1)
    expect(next.activeThreadId).toBe(state.activeThreadId)
  })

  it('creates a new thread once the current chat has messages', () => {
    const started = stateWithExchange()
    const next = chatReducer(started, { type: 'new-chat', id: 'new-thread' })
    expect(next.activeThreadId).toBe('new-thread')
    expect(next.threads[0].id).toBe('new-thread')
    expect(next.threads[0].messages).toHaveLength(0)
  })

  it('titles the thread and replaces the pending assistant message', () => {
    const started = stateWithExchange()
    const thread = started.threads.find((entry) => entry.id === started.activeThreadId)!
    expect(thread.title).toBe('Explain how a hash table handles collisions.')
    expect(thread.messages[1].status).toBe('pending')

    const finished = chatReducer(started, {
      type: 'send-success',
      threadId: thread.id,
      assistantId: 'assistant-1',
      response: {
        request_id: 'req-1',
        category: 'general',
        classification_rationale: 'test',
        classification_confidence: 0.9,
        classifier_version: 'rule_based',
        routing_mode: 'auto',
        selected_provider: 'openai',
        selected_model: 'qwen/qwen4-35b-a3b',
        routing_reason: 'test',
        response_text: 'A hash table maps keys to buckets.',
        latency_ms: 120,
        fallback_used: false,
        final_provider: 'openai',
        final_model: 'qwen/qwen4-35b-a3b',
        status: 'success',
        input_tokens: 10,
        output_tokens: 8,
        error_type: null,
        error_message: null,
        temperature: 0.2,
        max_tokens: 512,
        top_p: 0.9,
        dimensions: null,
        escalation_used: false,
        routing_overhead_ms: 2,
        cost_usd: 0,
        estimated_cost_usd: 0,
      },
    })
    const done = finished.threads.find((entry) => entry.id === thread.id)!
    expect(done.messages[1].status).toBe('done')
    expect(done.messages[1].content).toContain('hash table')
    expect(finished.sending).toBe(false)
  })

  it('marks an interrupted pending message as an error on reload', () => {
    const started = stateWithExchange()
    const storage = new MemoryStorage()
    saveChatState(storage, started)
    const restored = loadChatState(storage)
    const thread = restored.threads.find((entry) => entry.id === restored.activeThreadId)!
    expect(thread.messages[1].status).toBe('error')
    expect(thread.messages[1].error).toMatch(/interrupted/i)
    expect(restored.sending).toBe(false)
  })

  it('moves an active thread to the top when it receives a new message', () => {
    const first = stateWithExchange()
    const firstId = first.activeThreadId!
    const second = chatReducer(first, {
      type: 'send-start',
      threadId: 'thread-2',
      user: {
        id: 'user-2',
        role: 'user',
        content: 'A second chat about SQLite.',
        createdAt: '2026-12-12T11:00:00.000Z',
        status: 'done',
      },
      assistant: {
        id: 'assistant-2',
        role: 'assistant',
        content: '',
        createdAt: '2026-12-12T11:00:00.000Z',
        status: 'pending',
      },
    })
    const reselected = chatReducer(second, { type: 'select-thread', id: firstId })
    const updated = chatReducer(reselected, {
      type: 'send-start',
      threadId: firstId,
      user: {
        id: 'user-3',
        role: 'user',
        content: 'Follow-up in the first chat.',
        createdAt: '2026-12-12T12:00:00.000Z',
        status: 'done',
      },
      assistant: {
        id: 'assistant-3',
        role: 'assistant',
        content: '',
        createdAt: '2026-12-12T12:00:00.000Z',
        status: 'pending',
      },
    })

    expect(updated.threads[0].id).toBe(firstId)

    const storage = new MemoryStorage()
    saveChatState(storage, updated)
    const restored = loadChatState(storage)
    expect(restored.threads[0].id).toBe(firstId)
    expect(restored.activeThreadId).toBe(firstId)
  })

  it('persists chat state without any API key field', () => {
    const storage = new MemoryStorage()
    saveChatState(storage, stateWithExchange())
    const payload = storage.getItem(CHAT_STORAGE_KEY)
    expect(payload).toBeTruthy()
    const parsed = JSON.parse(payload!)
    expect(parsed.apiKey).toBeUndefined()
    expect(JSON.stringify(parsed)).not.toMatch(/nvapi-/i)
  })
})
