import { useEffect, useState } from 'react';
import { errorMessage, problemCode } from '../api/client';

export type Load<T> = { kind: 'ok'; data: T } | { kind: 'error'; message: string; code?: string };

/**
 * `key` değişince ve `reload` çağrılınca yükler. Eski yanıt (başka anahtarın ya da önceki isteğin)
 * yenisinin üzerine yazılmaz. `value` ilk yüklemede `null`'dır; `reload` sırasında eski değer kalır.
 */
export function useLoad<T>(key: string, load: () => Promise<T>) {
  const [state, setState] = useState<{ key: string; stamp: string; value: Load<T> } | null>(null);
  const [token, setToken] = useState(0);
  const stamp = `${key}|${token}`;

  useEffect(() => {
    let active = true;
    load()
      .then((data): Load<T> => ({ kind: 'ok', data }))
      .catch((error: unknown): Load<T> => ({ kind: 'error', message: errorMessage(error), code: problemCode(error) }))
      .then((value) => {
        if (active) setState({ key, stamp, value });
      });
    return () => {
      active = false;
    };
    // `load` her render'da yeni bir işlev; ne yükleneceğini `key` ve `token` belirler.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [stamp]);

  return {
    value: state?.key === key ? state.value : null,
    set: (value: Load<T>) => setState({ key, stamp, value }),
    reload: () => setToken((value) => value + 1),
  };
}
