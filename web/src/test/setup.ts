// Vitest ortak kurulumu: jest-dom eşleştiricileri (toBeInTheDocument vb.),
// her testten sonra render edilen bileşenlerin, oturumun (bellek + localStorage), tema sınıfının
// ve sahte (stub/spy) nesnelerin temizlenmesi.
import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterEach, vi } from 'vitest'
import { clearSession } from '@/lib/auth-storage'
import { resetConfirmations } from '@/lib/student-verification-cache'

afterEach(() => {
  cleanup()
  vi.useRealTimers()
  vi.restoreAllMocks() // spyOn ile bozulan localStorage vb. geri gelsin
  resetConfirmations() // onaylanmış token sonuçları testler arasında sızmasın
  clearSession() // bellekteki oturum testler arasında sızmasın
  localStorage.clear()
  document.documentElement.classList.remove('light')
  vi.unstubAllGlobals()
})
