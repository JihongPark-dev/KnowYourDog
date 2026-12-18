import Storage from 'expo-sqlite/kv-store';
import { useCallback, useEffect, useState } from 'react';

/**
 * Local-first persistence (no backend). Values are JSON in expo-sqlite's key-value store.
 * Keys are versioned (`kyd.v1.*`) so we can migrate later.
 */
export function usePersistentState<T>(key: string, initial: T): [T, (next: T | ((prev: T) => T)) => void, boolean] {
  const [value, setValue] = useState<T>(initial);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    let cancelled = false;
    setLoaded(false);
    Storage.getItem(key)
      .then((raw) => {
        if (cancelled) return;
        setValue(raw != null ? (JSON.parse(raw) as T) : initial);
        setLoaded(true);
      })
      .catch(() => !cancelled && setLoaded(true));
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);

  const update = useCallback(
    (next: T | ((prev: T) => T)) => {
      setValue((prev) => {
        const resolved = typeof next === 'function' ? (next as (p: T) => T)(prev) : next;
        Storage.setItem(key, JSON.stringify(resolved)).catch((e) => console.warn('[storage] write failed', e));
        return resolved;
      });
    },
    [key],
  );

  return [value, update, loaded];
}

export const KEYS = {
  dog: 'kyd.v1.dog',
  routine: 'kyd.v1.routine',
  day: (isoDate: string) => `kyd.v1.day.${isoDate}`,
  scans: 'kyd.v1.scans',
} as const;

export function todayIso(d = new Date()): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}
