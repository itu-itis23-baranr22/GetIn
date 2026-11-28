// Vitest ortak kurulumu: jest-dom eşleştiricileri (toBeInTheDocument vb.),
// her testten sonra render edilen bileşenlerin, localStorage'ın, tema sınıfının
// ve sahte (stub) global'lerin temizlenmesi.
import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterEach, vi } from 'vitest'

afterEach(() => {
  cleanup()
  localStorage.clear()
  document.documentElement.classList.remove('light')
  vi.unstubAllGlobals()
})
