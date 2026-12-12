const DEFAULT_API_URL = 'http://localhost:8000';

/**
 * Backend API kök adresi (sonundaki `/` atılır). Fiziksel cihazda `localhost` telefonun kendisidir;
 * `EXPO_PUBLIC_API_URL=http://<bilgisayarın-yerel-IP>:8000 npm start` ile değiştirilir.
 */
export const API_URL = (process.env.EXPO_PUBLIC_API_URL || DEFAULT_API_URL).replace(/\/+$/, '');

/** Backend'in uç noktalarını sunduğu yol öneki (backend: app/main.py `API_PREFIX`). */
export const API_PREFIX = '/api/v1';
