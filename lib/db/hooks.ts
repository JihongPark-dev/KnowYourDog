/**
 * React hooks over the data layer (D-037). Screens use these instead of storage keys:
 *   const [dog, setDog, loaded] = useDog();          // same shape as the old usePersistentState
 *   const [log, setLog] = useDayLog(today);
 *   const tier = useTier();  const g = useGate('breed_scan');
 *
 * One database and one UserData for the whole app; it starts on first use (opens kyd.db, migrates, moves the old
 * key-value data in once). Every hook re-reads when a table it shows changes, so all tabs stay in step.
 */
import Storage from 'expo-sqlite/kv-store';
import { openDatabaseAsync } from 'expo-sqlite';
import { useCallback, useEffect, useRef, useState } from 'react';

import { DEFAULT_DOG, type DogProfile } from '../dog';
import { gate, type Gate, type GateContext } from '../premium/gate';
import type { Feature, Tier } from '../premium/plan';
import { DEFAULT_ROUTINE, type DayLog, type Routine } from '../routine';
import { DB_NAME, migrate, SqliteStore } from './sqliteStore';
import { localIsoDate, UserData, type Change, type DogEntry } from './userData';

let ready: Promise<UserData> | null = null;

/** The app's UserData, ready to use (database open, migrated, initialised). */
export function userData(): Promise<UserData> {
  if (!ready) {
    ready = (async () => {
      const db = await openDatabaseAsync(DB_NAME);
      await migrate(db);
      const data = new UserData(new SqliteStore(db));
      await data.init({ get: (k) => Storage.getItem(k), keys: () => Storage.getAllKeys() });
      return data;
    })();
    ready.catch((e) => {
      console.warn('[db] start failed', e);
      ready = null; // try again next time
    });
  }
  return ready;
}

/** Reads `read(data)` now and again whenever one of `tables` changes. Returns [value, loaded]. */
export function useQuery<T>(read: (d: UserData) => Promise<T>, tables: Change[], initial: T, deps: unknown[] = []): [T, boolean] {
  const [state, setState] = useState<{ value: T; loaded: boolean }>({ value: initial, loaded: false });
  useEffect(() => {
    let cancelled = false;
    let unsub = () => {};
    const load = (d: UserData) =>
      read(d).then((value) => !cancelled && setState({ value, loaded: true })).catch((e) => console.warn('[db] read', e));
    userData().then((d) => {
      if (cancelled) return;
      load(d);
      unsub = d.subscribe((changed) => tables.some((t) => changed.has(t)) && load(d));
    }, () => !cancelled && setState((s) => ({ ...s, loaded: true })));
    return () => {
      cancelled = true;
      unsub();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  return [state.value, state.loaded];
}

type Setter<T> = (next: T | ((prev: T) => T)) => void;

/**
 * Editable value: the screen sees its own edits at once (no lag while typing); writes go out in order. While this
 * screen still has writes in flight it ignores re-reads, so an older saved value can't flash back into a text box.
 */
function useEditable<T>(
  read: (d: UserData) => Promise<T>,
  write: (d: UserData, v: T) => Promise<void>,
  tables: Change[],
  initial: T,
  deps: unknown[] = [],
): [T, Setter<T>, boolean] {
  const [value, setValue] = useState<T>(initial);
  const [loaded, setLoaded] = useState(false);
  const latest = useRef(initial);
  const pending = useRef(0);
  const queue = useRef<Promise<void>>(Promise.resolve());

  useEffect(() => {
    let cancelled = false;
    let unsub = () => {};
    const load = (d: UserData) =>
      read(d).then((v) => {
        if (cancelled || pending.current > 0) return;
        latest.current = v;
        setValue(v);
        setLoaded(true);
      }).catch((e) => console.warn('[db] read', e));
    setLoaded(false);
    userData().then((d) => {
      if (cancelled) return;
      load(d);
      unsub = d.subscribe((changed) => tables.some((t) => changed.has(t)) && load(d));
    }, () => !cancelled && setLoaded(true));
    return () => {
      cancelled = true;
      unsub();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);

  const set = useCallback<Setter<T>>((next) => {
    const v = typeof next === 'function' ? (next as (p: T) => T)(latest.current) : next;
    latest.current = v;
    setValue(v);
    pending.current++;
    queue.current = queue.current
      .then(() => userData())
      .then((d) => write(d, v))
      .catch((e) => console.warn('[db] write failed', e))
      .finally(() => {
        pending.current--;
      });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);

  return [value, set, loaded];
}

/** The active dog's profile. */
export function useDog(): [DogProfile, Setter<DogProfile>, boolean] {
  const [activeId] = useQuery((d) => d.activeDogId(), ['meta'], '');
  return useEditable((d) => d.dog(activeId || undefined), (d, v) => d.saveDog(v, activeId || undefined), ['dogs'], DEFAULT_DOG, [activeId]);
}

/** Every dog (for a dog switcher). */
export function useDogs(): [DogEntry[], boolean] {
  return useQuery((d) => d.dogs(), ['dogs'], []);
}

export function useRoutine(): [Routine, Setter<Routine>, boolean] {
  const [activeId] = useQuery((d) => d.activeDogId(), ['meta'], '');
  return useEditable((d) => d.routine(activeId || undefined), (d, v) => d.saveRoutine(v, activeId || undefined),
    ['routine_settings'], DEFAULT_ROUTINE, [activeId]);
}

/** One day's checklist for the active dog (`day` = YYYY-MM-DD, local). */
export function useDayLog(day: string): [DayLog, Setter<DayLog>, boolean] {
  const [activeId] = useQuery((d) => d.activeDogId(), ['meta'], '');
  return useEditable((d) => d.dayLog(day, activeId || undefined), (d, v) => d.saveDayLog(day, v, activeId || undefined),
    ['checklist_days'], {}, [day, activeId]);
}

export function useTier(): Tier {
  return useQuery((d) => d.tier(), ['meta'], 'free' as Tier)[0];
}

/** Free / premium answer for a feature; breed_scan counts today's scans for the free quota. */
export function useGate(feature: Feature, ctx: Omit<GateContext, 'scanDays' | 'today'> = {}): Gate {
  const tier = useTier();
  const [scanDays] = useQuery((d) => (feature === 'breed_scan' ? d.scanDays() : Promise.resolve([])), ['scans'], [] as string[], [feature]);
  return gate(tier, feature, { ...ctx, scanDays, today: localIsoDate(new Date()) });
}
