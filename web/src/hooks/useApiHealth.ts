import { useEffect, useState } from 'react'
import { getHealth } from '@/lib/api'

export type ApiHealthState = 'loading' | 'ok' | 'error'

/** Sayfa açılınca backend'in `/health` uç noktasını bir kez yoklar. */
export function useApiHealth(): ApiHealthState {
  const [state, setState] = useState<ApiHealthState>('loading')

  useEffect(() => {
    let active = true
    getHealth()
      .then((res) => {
        if (active) setState(res.status === 'ok' ? 'ok' : 'error')
      })
      .catch(() => {
        if (active) setState('error')
      })
    return () => {
      active = false
    }
  }, [])

  return state
}
