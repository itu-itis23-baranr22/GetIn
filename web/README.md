# GetIn Web

Vite + React + TypeScript web istemcisi. Tailwind CSS, shadcn/ui ve React Router #3 (WBS-4.3) ile eklenecek.

## Gereksinimler

- Node.js **22.12+** (Vite 8 ve Vitest 5 için)

## Çalıştırma

Docker ile (repo kökünden):

```bash
docker compose up web
```

Yerelde:

```bash
cd web
npm ci
npm run dev        # http://localhost:5173
```

API adresi `VITE_API_URL` ortam değişkeninden okunur (varsayılan `http://localhost:8000`).
Ana sayfa açılışta backend'in `/health` uç noktasını yoklar ve bağlantı durumunu gösterir.

## Komutlar

| Komut | Açıklama |
|---|---|
| `npm run dev` | Geliştirme sunucusu |
| `npm run build` | Tip kontrolü (`tsc -b`) + üretim derlemesi |
| `npm run lint` | ESLint |
| `npm test` | Vitest testlerini bir kez çalıştırır (CI için) |
| `npm run test:watch` | Vitest izleme modu |

## Klasör yapısı

```
src/
  pages/        Rota başına bir sayfa bileşeni (HomePage.tsx …)
  components/   Tekrar kullanılan UI bileşenleri (shadcn/ui bileşenleri de buraya)
  layouts/      Sayfa iskeletleri (navbar, container) — #3
  routes/       Router tanımı ve korumalı rota bileşeni — #3
  hooks/        Özel React hook'ları (useApiHealth …)
  lib/          API istemcisi (api.ts), ortam değişkenleri (env.ts), yardımcılar
  mocks/        MSW mock handler'ları — #20 (WBS-1.2)
  assets/       Görseller, fontlar
  test/         Vitest kurulum dosyası
```

- İçe aktarmalarda `@/` takma adı `src/`'yi gösterir: `import { apiFetch } from '@/lib/api'`.
- Testler test ettikleri dosyanın yanında durur: `api.ts` → `api.test.ts`.
- Backend'e istekler `@/lib/api` içindeki `apiFetch` ile atılır; 2xx dışı yanıtlarda `ApiError` (status + body) fırlatır.
