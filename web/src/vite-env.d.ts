/// <reference types="vite/client" />

// Uygulamanın okuduğu VITE_* ortam değişkenleri burada tiplenir.
interface ImportMetaEnv {
  /** Backend API kök adresi, ör. http://localhost:8000 */
  readonly VITE_API_URL?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
