import { useCallback, useState } from 'react'

export type Theme = 'dark' | 'light'

/** localStorage anahtarı; index.html içindeki başlangıç script'iyle aynı olmalı. */
export const THEME_STORAGE_KEY = 'getin-theme'

function currentTheme(): Theme {
  return document.documentElement.classList.contains('light') ? 'light' : 'dark'
}

/**
 * Koyu/açık tema durumu. Varsayılan koyudur; açık tema <html> üzerindeki `light`
 * sınıfıyla uygulanır ve seçim tarayıcıda saklanır.
 */
export function useTheme() {
  const [theme, setTheme] = useState<Theme>(currentTheme)

  const toggleTheme = useCallback(() => {
    const next: Theme = theme === 'dark' ? 'light' : 'dark'
    document.documentElement.classList.toggle('light', next === 'light')
    try {
      localStorage.setItem(THEME_STORAGE_KEY, next)
    } catch {
      // Depolama kapalıysa (gizli sekme vb.) tema yalnızca bu oturumda geçerli olur.
    }
    setTheme(next)
  }, [theme])

  return { theme, toggleTheme }
}
