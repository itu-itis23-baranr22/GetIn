// Vitest ortak kurulumu: jest-dom eşleştiricileri (toBeInTheDocument vb.),
// her testten sonra render edilen bileşenlerin, oturumun (bellek + localStorage), tema sınıfının
// ve sahte (stub/spy) nesnelerin temizlenmesi.
import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterEach, vi } from 'vitest'
import { clearSession } from '@/lib/auth-storage'
import { resetConfirmations } from '@/lib/student-verification-cache'

// jsdom <dialog>'un showModal/close yöntemlerini içermez; tarayıcıdaki davranışın test için
// yeterli kısmı: `open` özniteliği ve kapanınca `close` olayı.
if (typeof HTMLDialogElement.prototype.showModal !== 'function') {
  HTMLDialogElement.prototype.showModal = function showModal(this: HTMLDialogElement) {
    this.setAttribute('open', '')
  }
  HTMLDialogElement.prototype.close = function close(this: HTMLDialogElement) {
    if (!this.hasAttribute('open')) return
    this.removeAttribute('open')
    this.dispatchEvent(new Event('close'))
  }
}

// jsdom window.scrollTo yöntemini uygulamayıp stderr'e uyarı yazar; test çıktısını temiz tut.
window.scrollTo = () => undefined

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
