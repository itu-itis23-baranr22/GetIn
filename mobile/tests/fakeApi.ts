type Fixture = { status: number; body?: unknown; headers?: Record<string, string> };
type Handler = Fixture | ((body: unknown) => Fixture);

export type Call = {
  method: string;
  path: string;
  body: unknown;
  authorization: string | null;
  contentType: string | null;
};

/**
 * `globalThis.fetch` yerine geçen sahte backend. Rotalar `"GET /api/v1/users/me"` biçimindedir; sorgu
 * dizgesi de rota anahtarına dahildir. Bilinmeyen bir istek testi düşürür.
 */
export function fakeApi(routes: Record<string, Handler>) {
  const calls: Call[] = [];
  const fetchMock = jest.fn(async (url: string, init: RequestInit = {}) => {
    const { pathname, search } = new URL(url);
    const method = init.method ?? 'GET';
    const key = `${method} ${pathname}${search}`;
    const body = typeof init.body === 'string'
      ? JSON.parse(init.body)
      : init.body instanceof FormData
        ? init.body
        : undefined;
    const headers = new Headers(init.headers);
    calls.push({
      method,
      path: `${pathname}${search}`,
      body,
      authorization: headers.get('Authorization'),
      contentType: headers.get('Content-Type'),
    });
    const handler = routes[key];
    if (!handler) throw new Error(`Unexpected request: ${key}`);
    const fixture = typeof handler === 'function' ? handler(body) : handler;
    return {
      status: fixture.status,
      ok: fixture.status >= 200 && fixture.status < 300,
      headers: new Headers(fixture.headers),
      json: async () => fixture.body,
    };
  });
  globalThis.fetch = fetchMock as unknown as typeof fetch;
  return {
    calls,
    /** Bir rotanın yanıtını sonradan değiştirir. */
    set: (key: string, handler: Handler) => {
      routes[key] = handler;
    },
    callsTo: (method: string, path: string) => calls.filter((call) => call.method === method && call.path === path),
  };
}
