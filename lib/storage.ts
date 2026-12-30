import Storage from 'expo-sqlite/kv-store';
import { useCallback, useEffect, useState } from 'react';

/**
 * Local-first persistence (no backend). Values are JSON in expo-sqlite's key-value store.
 * Keys are versioned (`kyd.v1.*`) so we can migrate later.
 *
 * D-037: the user's data (dog, routine, checklist) moved to the database (lib/db, hooks in lib/db/hooks.ts). The
 * old `kyd.v1.*` values are read once at start-up and copied in; screens must not use these keys for that data.
 */
/**
 * Values are shared per key across every mounted screen: tabs stay mounted, so without this a change saved on
 * one tab (e.g. the dog profile from Breed Scan) would not show on another until restart.
 */
const cache = new Map<string, unknown>();
const listeners = new Map<string, Set<(v: unknown) => void>>();

function publish(key: string, value: unknown) {
  cache.set(key, value);
  listeners.get(key)?.forEach((l) => l(value));
}

export function usePersistentState<T>(key: string, initial: T): [T, (next: T | ((prev: T) => T)) => void, boolean] {
  const [value, setValue] = useState<T>(() => (cache.has(key) ? (cache.get(key) as T) : initial));
  const [loaded, setLoaded] = useState(cache.has(key));

  useEffect(() => {
    let cancelled = false;
    const listener = (v: unknown) => !cancelled && setValue(v as T);
    if (!listeners.has(key)) listeners.set(key, new Set());
    listeners.get(key)!.add(listener);

    if (cache.has(key)) {
      setValue(cache.get(key) as T);
      setLoaded(true);
    } else {
      setLoaded(false);
      Storage.getItem(key)
        .then((raw) => {
          if (cancelled) return;
          // Another screen may have written meanwhile; the cache wins over what was on disk.
          if (!cache.has(key)) cache.set(key, raw != null ? (JSON.parse(raw) as T) : initial);
          setValue(cache.get(key) as T);
          setLoaded(true);
        })
        .catch(() => !cancelled && setLoaded(true));
    }
    return () => {
      cancelled = true;
      listeners.get(key)?.delete(listener);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);

  const update = useCallback(
    (next: T | ((prev: T) => T)) => {
      const prev = (cache.has(key) ? cache.get(key) : initial) as T;
      const resolved = typeof next === 'function' ? (next as (p: T) => T)(prev) : next;
      publish(key, resolved);
      Storage.setItem(key, JSON.stringify(resolved)).catch((e) => console.warn('[storage] write failed', e));
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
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
