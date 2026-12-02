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

API adresi `VITE_API_URL` ortam değişkeninden okunur (varsayılan `http://localhost:8000`, sonuna `/api/v1` eklenmez).
Backend uçları `/api/v1` altındadır (`API_PREFIX`, `src/lib/env.ts`); `/health` bunun dışındadır.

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
  pages/        Rota başına bir sayfa bileşeni (HomePage, LoginPage, RegisterPage, ProfilePage …)
  components/   Tekrar kullanılan UI bileşenleri (shadcn/ui bileşenleri de ui/ altına)
  layouts/      Sayfa iskeletleri (MainLayout: navbar + içerik + footer)
  routes/       Rota tanımları (routes.tsx), ProtectedRoute ve GuestRoute
  auth/         Oturum durumu: AuthProvider, useAuth
  hooks/        Özel React hook'ları (useTheme, useApiHealth …)
  lib/          API istemcisi (api.ts), oturum saklama (auth-storage.ts), auth uçları (auth-api.ts),
                hata ayrıştırma (problem.ts), form doğrulama (validation.ts), ortam değişkenleri (env.ts)
  mocks/        MSW mock handler'ları — #20 (WBS-1.2)
  assets/       Görseller, fontlar
  test/         Vitest kurulumu (setup.ts) ve test yardımcıları (utils.tsx)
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
- Arayüz metinleri İngilizcedir. `/forgot-password` şimdilik yer tutucudur; şifre sıfırlama ekranları ayrı bir işte gelecek.

## Kimlik doğrulama

- `AuthProvider` (`src/auth/`) uygulamayı sarar; `useAuth()` ile `status` (`loading` | `authenticated` |
  `anonymous`), `user`, `signIn`, `signUp` ve `signOut` kullanılır.
- Giriş/kayıt yanıtındaki token hem bellekte hem `localStorage`'da (`getin-auth`) saklanır; depolama
  kapalıysa (gizli sekme vb.) oturum sayfa açık kaldığı sürece bellekte çalışır. Sayfa yenilenince
  `GET /users/me` ile doğrulanır.
- `apiFetch` kayıtlı token varsa isteğe `Authorization: Bearer` ekler. Backend hataları
  (`application/problem+json`) `@/lib/problem` ile ayrıştırılır: `errorMessage`, `fieldErrorMap`.
- Rotalar: `/login` ve `/register` yalnızca giriş yapmamışlar içindir (`GuestRoute`), `/profile`
  yalnızca girişliler içindir (`ProtectedRoute`; girişten sonra istenen sayfaya dönülür).
  Yeni korumalı sayfa eklemek için rotayı `routes.tsx` içinde `ProtectedRoute` altına koyun.
- Profil sayfası şimdilik yalnızca görüntülemedir (ilgi alanları kategori ve seviyesiyle listelenir).
  Düzenleme (`PATCH /users/me`, `GET /categories`) ve hesap silme backend'de hazırdır, ayrı işlerde eklenecek.
- Oturum, token'ın süresi dolduğu anda (istek beklemeden) kapanır. Ayrıca herhangi bir istek `401` ya da
  `403 ACCOUNT_SUSPENDED` alırsa, istekte token olsun olmasın, kullanıcı oturum açıkken çıkış yapmış
  sayılır ve girişe yönlendirilir; oturum yokken gelen `401` (ör. giriş formunda yanlış şifre) durumu
  değiştirmez. Karar `AuthProvider`'da oturum durumuna göre verilir (`setUnauthorizedHandler`).
- Testlerde `@/test/utils`: `renderApp('/yol')` uygulamayı rotalarıyla çizer, `stubApi({ 'POST /auth/login': … })`
  sahte backend kurar, `startSignedIn()` kayıtlı oturum varmış gibi başlatır.

- İçe aktarmalarda `@/` takma adı `src/`'yi gösterir: `import { apiFetch } from '@/lib/api'`.
- Testler test ettikleri dosyanın yanında durur: `api.ts` → `api.test.ts`.
- Backend'e istekler `@/lib/api` içindeki `apiFetch` ile atılır; 2xx dışı yanıtlarda `ApiError` (status + body) fırlatır.
