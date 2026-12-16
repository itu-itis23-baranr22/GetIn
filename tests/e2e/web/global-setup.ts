import { API_URL } from './playwright.config'

/** Render'ın ücretsiz planı boştayken uyur; testlerden önce API uyandırılır. */
export default async function globalSetup() {
  for (let attempt = 0; attempt < 3; attempt++) {
    try {
      const response = await fetch(`${API_URL}/health`, { signal: AbortSignal.timeout(120_000) })
      if (response.ok) return
    } catch {
      // bir sonraki deneme
    }
  }
}
