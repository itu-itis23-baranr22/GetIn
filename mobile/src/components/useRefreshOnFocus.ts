import { useFocusEffect } from 'expo-router';
import { useCallback, useEffect, useRef } from 'react';

/** Ekran yeniden odaklanınca (ör. sekmeye geri dönülünce) `refresh` çağrılır; ilk açılışta çağrılmaz. */
export function useRefreshOnFocus(refresh: () => void) {
  const first = useRef(true);
  const latest = useRef(refresh);
  useEffect(() => {
    latest.current = refresh;
  });
  useFocusEffect(
    useCallback(() => {
      if (first.current) {
        first.current = false;
        return;
      }
      latest.current();
    }, []),
  );
}
