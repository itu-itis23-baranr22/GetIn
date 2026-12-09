const DEFAULT_API_URL = 'http://localhost:8000'

/**
 * Backend'in uç noktalarını sunduğu yol öneki (backend: app/main.py `API_PREFIX`).
 * `/health` bunun dışındadır; diğer tüm uçlar `${API_PREFIX}/...` altındadır.
 */
export const API_PREFIX = '/api/v1'

/** Backend API kök adresi (sonundaki `/` atılır). */
export const API_URL = (import.meta.env.VITE_API_URL || DEFAULT_API_URL).replace(/\/+$/, '')
