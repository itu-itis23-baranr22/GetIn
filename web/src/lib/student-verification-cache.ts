/**
 * Doğrulama linkinin token'ı tek kullanımlıktır. Sayfa yeniden açılsa (geri tuşu, yeniden bağlanma)
 * aynı token ikinci kez gönderilirse backend reddeder ve doğrulanmış kullanıcı "Link invalid" görür.
 * Bu yüzden her token için onay isteği yalnızca bir kez atılır, sonucu bellekte tutulur.
 * Hata sonuçları saklanmaz: "Try again" ile yeniden denenebilsin.
 */
const confirmations = new Map<string, Promise<{ kind: string }>>()

export function confirmOnce<T extends { kind: string }>(token: string, run: () => Promise<T>): Promise<T> {
  const existing = confirmations.get(token)
  if (existing) return existing as Promise<T>
  const promise = run()
  confirmations.set(token, promise)
  void promise.then((result) => {
    if (result.kind === 'error') confirmations.delete(token)
  })
  return promise
}

export function resetConfirmations() {
  confirmations.clear()
}
