import { describe, expect, it } from 'vitest'

import { formatMs, formatRatio, formatTokens, providerLabel, titleCase, truncate } from './format'

describe('format helpers', () => {
  it('formats latency using readable units', () => {
    expect(formatMs(0.02)).toBe('0 ms')
    expect(formatMs(850)).toBe('850 ms')
    expect(formatMs(14232.81)).toBe('14.23 s')
    expect(formatMs(61000)).toBe('1.0 min')
  })

  it('formats ratios as percentages without inventing precision', () => {
    expect(formatRatio(0.8611111, 2)).toBe('86.11%')
    expect(formatRatio(1)).toBe('100.0%')
    expect(formatRatio(null)).toBe('—')
  })

  it('formats compact token counts', () => {
    expect(formatTokens(0)).toBe('0')
    expect(formatTokens(12500)).toBe('12.5K')
    expect(formatTokens(null)).toBe('—')
  })

  it('normalizes enum-like labels', () => {
    expect(titleCase('rule_based')).toBe('Rule Based')
    expect(titleCase('ollama')).toBe('Ollama')
    expect(titleCase(null)).toBe('—')
  })

  it('names the OpenAI-compatible cloud target as NVIDIA NIM', () => {
    expect(providerLabel('openai')).toBe('NVIDIA NIM')
    expect(providerLabel('ollama')).toBe('Ollama')
    expect(providerLabel(null)).toBe('—')
  })

  it('truncates long text at a stable boundary', () => {
    expect(truncate('short', 20)).toBe('short')
    expect(truncate('a'.repeat(20), 10)).toBe('aaaaaaaaa…')
  })
})
