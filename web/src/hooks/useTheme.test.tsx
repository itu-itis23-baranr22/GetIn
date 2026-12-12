import { act, renderHook } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { THEME_STORAGE_KEY, useTheme } from '@/hooks/useTheme'

beforeEach(() => {
  document.documentElement.classList.remove('light')
  localStorage.clear()
})

afterEach(() => {
  document.documentElement.classList.remove('light')
  localStorage.clear()
})

describe('useTheme', () => {
  it('varsayılan olarak koyu temayla başlar', () => {
    const { result } = renderHook(() => useTheme())

    expect(result.current.theme).toBe('dark')
    expect(document.documentElement).not.toHaveClass('light')
  })

  it('başlangıç script’inin eklediği light sınıfını okur', () => {
    document.documentElement.classList.add('light')
    const { result } = renderHook(() => useTheme())

    expect(result.current.theme).toBe('light')
  })

  it('temayı değiştirir, <html> sınıfını günceller ve seçimi saklar', () => {
    const { result } = renderHook(() => useTheme())

    act(() => result.current.toggleTheme())
    expect(result.current.theme).toBe('light')
    expect(document.documentElement).toHaveClass('light')
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe('light')

    act(() => result.current.toggleTheme())
    expect(result.current.theme).toBe('dark')
    expect(document.documentElement).not.toHaveClass('light')
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe('dark')
  })
})
