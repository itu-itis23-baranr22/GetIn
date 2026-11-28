# GetIn Web

Vite + React + TypeScript web istemcisi. Arayüz Tailwind CSS v4 ve shadcn/ui tarzı bileşenlerle, yönlendirme React Router ile yapılır.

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
  layouts/      Sayfa iskeletleri (MainLayout: navbar + içerik + footer)
  routes/       Rota tanımları (routes.tsx); yeni sayfalar MainLayout'un children'ına eklenir
  hooks/        Özel React hook'ları (useApiHealth …)
  lib/          API istemcisi (api.ts), ortam değişkenleri (env.ts), yardımcılar
  mocks/        MSW mock handler'ları — #20 (WBS-1.2)
  assets/       Görseller, fontlar
  test/         Vitest kurulum dosyası
```

## Arayüz ve tema

- Renkler, yuvarlaklık ve fontlar `src/index.css` başındaki **tasarım token'larında** tutulur
  (`--primary`, `--background`, `--card` …). Bileşenlerde `bg-primary`, `text-muted-foreground`
  gibi anlamsal Tailwind sınıfları kullanılır; renk değiştirmek için yalnızca token'ları düzenleyin.
- **Koyu tema varsayılandır.** Açık tema `<html>` üzerindeki `light` sınıfıyla açılır; navbar'daki
  düğme (`ThemeToggle`, `useTheme`) bunu değiştirir ve seçimi `localStorage`'da (`getin-theme`) saklar.
  `index.html` içindeki küçük script kayıtlı temayı sayfa çizilmeden uygular (titremeyi önler).
- Başlıklarda Fraunces (serif), gövdede Inter kullanılır (`@fontsource-variable`).
- Yeni shadcn/ui bileşeni eklemek için `components.json` hazırdır: `npx shadcn@latest add <bileşen>`
  (bileşenler `src/components/ui/` altına gelir).
- Arayüz metinleri İngilizcedir. Giriş ve kayıt rotaları (`/login`, `/register`) şimdilik yer tutucudur; gerçek sayfalar kendi issue'larında gelecek.

- İçe aktarmalarda `@/` takma adı `src/`'yi gösterir: `import { apiFetch } from '@/lib/api'`.
- Testler test ettikleri dosyanın yanında durur: `api.ts` → `api.test.ts`.
- Backend'e istekler `@/lib/api` içindeki `apiFetch` ile atılır; 2xx dışı yanıtlarda `ApiError` (status + body) fırlatır.
