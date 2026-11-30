const DEFAULT_API_URL = 'http://localhost:8000'

/** Backend API kök adresi (sonundaki `/` atılır). */
export const API_URL = (import.meta.env.VITE_API_URL || DEFAULT_API_URL).replace(/\/+$/, '')
