// Vitest ortak kurulumu: jest-dom eşleştiricileri (toBeInTheDocument vb.),
// her testten sonra render edilen bileşenlerin, oturumun (bellek + localStorage), tema sınıfının
// ve sahte (stub/spy) nesnelerin temizlenmesi.
import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterEach, vi } from 'vitest'
import { clearSession } from '@/lib/auth-storage'

afterEach(() => {
  cleanup()
  vi.useRealTimers()
  vi.restoreAllMocks() // spyOn ile bozulan localStorage vb. geri gelsin
  clearSession() // bellekteki oturum testler arasında sızmasın
  localStorage.clear()
  document.documentElement.classList.remove('light')
  vi.unstubAllGlobals()
})
