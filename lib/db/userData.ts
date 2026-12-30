/**
 * The app's data layer for the user's own data (D-037): dogs, routine, checklist days, scans, saved cards, health
 * log and the plan (free / premium). Screens call this instead of reading storage keys, so the storage and the
 * screens can change independently. Pure: storage comes in as a LocalStore (SqliteStore on the phone, MemoryStore
 * in tests), the clock and id maker can be replaced in tests.
 *
 * Every edit stamps `updated_at` and marks the row dirty, so sync (D-022 §3) can send it once accounts exist.
 * Deletes are soft (`deleted_at`) for the same reason. Premium-only additions are refused for free users
 * (PremiumRequired); data already saved stays readable after a downgrade.
 */
import type { BreedResult } from '../breed/types';
import { DEFAULT_DOG, type DogProfile } from '../dog';
import { gate, PremiumRequired } from '../premium/gate';
import type { Tier } from '../premium/plan';
import { DEFAULT_ROUTINE, type DayLog, type Routine } from '../routine';
import { META_HOUSEHOLD, type LocalStore } from '../sync/engine';
import {
  checklistRow, dogProfile, dogRow, routineRow, rowKey, rowsFromKv,
  type ChecklistRow, type DogRow, type FavoriteKind, type FavoriteRow, type HealthEventRow, type HealthKind,
  type Row, type RoutineRow, type ScanRow, type Table,
} from '../sync/rows';

/** The old key-value store (`kyd.v1.*`), read once to move its data into the database. */
export interface KvSource {
  get(key: string): Promise<string | null>;
  keys(): Promise<string[]>;
}

export const KV_KEYS = { dog: 'kyd.v1.dog', routine: 'kyd.v1.routine', dayPrefix: 'kyd.v1.day.' } as const;

const META = {
  kvMigrated: 'kv_migrated',
  activeDog: 'active_dog',
  tier: 'tier',
  photo: (dogId: string) => `photo.${dogId}`,
} as const;

export type Change = Table | 'meta';

/** Local calendar date, YYYY-MM-DD. */
export function localIsoDate(d: Date): string {
  const p = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}

/** RFC 4122 v4 id. Uses the platform's crypto when present (Node, newer Hermes), otherwise Math.random. */
export function newUuid(): string {
  const c = (globalThis as { crypto?: { randomUUID?: () => string; getRandomValues?: (a: Uint8Array) => Uint8Array } }).crypto;
  if (c?.randomUUID) return c.randomUUID();
  const b = new Uint8Array(16);
  if (c?.getRandomValues) c.getRandomValues(b);
  else for (let i = 0; i < 16; i++) b[i] = Math.floor(Math.random() * 256);
  b[6] = (b[6] & 0x0f) | 0x40;
  b[8] = (b[8] & 0x3f) | 0x80;
  const h = [...b].map((x) => x.toString(16).padStart(2, '0')).join('');
  return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`;
}

const live = <R extends Row>(rows: R[]) => rows.filter((r) => !r.deleted_at);

export interface DogEntry {
  id: string;
  profile: DogProfile;
}

export class UserData {
  private listeners = new Set<(changed: Set<Change>) => void>();
  private now: () => Date;
  private newId: () => string;

  constructor(private store: LocalStore, opts: { now?: () => Date; newId?: () => string } = {}) {
    this.now = opts.now ?? (() => new Date());
    this.newId = opts.newId ?? newUuid;
  }

  // ------------------------------------------------------------------------------------------ change events
  /** Called after every write with the tables that changed; returns an unsubscribe function. */
  subscribe(fn: (changed: Set<Change>) => void): () => void {
    this.listeners.add(fn);
    return () => this.listeners.delete(fn);
  }

  private emit(...changed: Change[]) {
    const s = new Set(changed);
    this.listeners.forEach((l) => l(s));
  }

  private stamp(): string {
    return this.now().toISOString();
  }

  private async edit(t: Table, row: Row) {
    await this.store.put(t, { ...row, updated_at: this.stamp() }, true);
  }

  private async rows<R extends Row>(t: Table): Promise<R[]> {
    return (await this.store.all(t)).map((e) => e.row as R);
  }

  async householdId(): Promise<string> {
    let id = await this.store.getMeta(META_HOUSEHOLD);
    if (!id) {
      id = this.newId();
      await this.store.setMeta(META_HOUSEHOLD, id);
    }
    return id;
  }

  // ------------------------------------------------------------------------------------------ start-up
  /**
   * Run on every app start: makes the household id, moves the old key-value data in once (never again, even if
   * the old keys are still there), and makes sure there is one dog to show.
   */
  async init(kv?: KvSource): Promise<void> {
    const householdId = await this.householdId();
    if (!(await this.store.getMeta(META.kvMigrated))) {
      if (kv && live(await this.rows<DogRow>('dogs')).length === 0) await this.importKv(kv, householdId);
      await this.store.setMeta(META.kvMigrated, this.stamp());
    }
    const dogs = live(await this.rows<DogRow>('dogs'));
    if (dogs.length === 0) {
      const id = this.newId();
      await this.store.put('dogs', dogRow(DEFAULT_DOG, { householdId, dogId: id }, this.stamp()), false);
      await this.store.setMeta(META.activeDog, id);
    } else {
      const active = await this.store.getMeta(META.activeDog);
      if (!active || !dogs.some((d) => d.id === active)) await this.store.setMeta(META.activeDog, dogs[0].id);
    }
    this.emit('dogs', 'meta');
  }

  private async importKv(kv: KvSource, householdId: string) {
    const parse = <T>(raw: string | null): T | null => {
      try {
        return raw == null ? null : (JSON.parse(raw) as T);
      } catch {
        return null;
      }
    };
    const dog = parse<DogProfile>(await kv.get(KV_KEYS.dog));
    const routine = parse<Routine>(await kv.get(KV_KEYS.routine));
    const days: Record<string, DayLog> = {};
    for (const k of await kv.keys()) {
      if (!k.startsWith(KV_KEYS.dayPrefix)) continue;
      const log = parse<DayLog>(await kv.get(k));
      if (log) days[k.slice(KV_KEYS.dayPrefix.length)] = log;
    }
    if (!dog && !routine && Object.keys(days).length === 0) return;
    const dogId = this.newId();
    const rows = rowsFromKv({ dog, routine, days }, { householdId, dogId }, this.stamp());
    for (const r of rows.dogs) await this.store.put('dogs', r, true);
    for (const r of rows.routine_settings) await this.store.put('routine_settings', r, true);
    for (const r of rows.checklist_days) await this.store.put('checklist_days', r, true);
    if (dog?.photoUri) await this.store.setMeta(META.photo(dogId), dog.photoUri);
    await this.store.setMeta(META.activeDog, dogId);
  }

  // ------------------------------------------------------------------------------------------ plan
  /** free until a purchase says otherwise (RevenueCat later; for now a local switch for testing). */
  async tier(): Promise<Tier> {
    return (await this.store.getMeta(META.tier)) === 'premium' ? 'premium' : 'free';
  }

  async setTier(tier: Tier): Promise<void> {
    await this.store.setMeta(META.tier, tier);
    this.emit('meta');
  }

  private async require(feature: Parameters<typeof gate>[1]) {
    if (!gate(await this.tier(), feature).open) throw new PremiumRequired(feature);
  }

  // ------------------------------------------------------------------------------------------ dogs
  /** Live dogs, named ones first (A–Z), then unnamed, so the order is stable. */
  async dogs(): Promise<DogEntry[]> {
    const rows = live(await this.rows<DogRow>('dogs'));
    rows.sort((a, b) => (!a.name !== !b.name ? (a.name ? -1 : 1) : a.name.localeCompare(b.name) || a.id.localeCompare(b.id)));
    return Promise.all(rows.map(async (r) => ({ id: r.id, profile: dogProfile(r, await this.photo(r.id)) })));
  }

  /** The dog's photo on this phone (never synced; see lib/dogPhoto.ts). */
  private async photo(dogId: string): Promise<string | null> {
    return (await this.store.getMeta(META.photo(dogId))) || null;
  }

  async activeDogId(): Promise<string> {
    const id = await this.store.getMeta(META.activeDog);
    if (!id) throw new Error('UserData.init() has not run');
    return id;
  }

  async setActiveDog(id: string): Promise<void> {
    const row = await this.store.get('dogs', id);
    if (!row || row.row.deleted_at) throw new Error(`no dog ${id}`);
    await this.store.setMeta(META.activeDog, id);
    this.emit('meta');
  }

  async dog(id?: string): Promise<DogProfile> {
    const dogId = id ?? (await this.activeDogId());
    const e = await this.store.get('dogs', dogId);
    return e ? dogProfile(e.row as DogRow, await this.photo(dogId)) : DEFAULT_DOG;
  }

  async saveDog(profile: DogProfile, id?: string): Promise<void> {
    const dogId = id ?? (await this.activeDogId());
    await this.edit('dogs', dogRow(profile, { householdId: await this.householdId(), dogId }, this.stamp()));
    const photo = META.photo(dogId);
    if ((profile.photoUri || null) !== (await this.photo(dogId))) await this.store.setMeta(photo, profile.photoUri || '');
    this.emit('dogs');
  }

  /** Another dog (premium: multiple_dogs). Becomes the active dog. */
  async addDog(profile: DogProfile = DEFAULT_DOG): Promise<string> {
    if (live(await this.rows<DogRow>('dogs')).length >= 1) await this.require('multiple_dogs');
    const id = this.newId();
    await this.saveDog(profile, id);
    await this.setActiveDog(id);
    return id;
  }

  /** Soft-deletes the dog and its routine; the last dog is replaced by a blank one so screens always have a dog. */
  async removeDog(id: string): Promise<void> {
    const e = await this.store.get('dogs', id);
    if (!e) return;
    const at = this.stamp();
    await this.edit('dogs', { ...e.row, deleted_at: at });
    const r = await this.store.get('routine_settings', id);
    if (r) await this.edit('routine_settings', { ...r.row, deleted_at: at });
    await this.store.setMeta(META.photo(id), '');
    const rest = await this.dogs();
    if (rest.length === 0) {
      const nid = this.newId();
      await this.store.put('dogs', dogRow(DEFAULT_DOG, { householdId: await this.householdId(), dogId: nid }, at), false);
      await this.store.setMeta(META.activeDog, nid);
    } else if ((await this.store.getMeta(META.activeDog)) === id) {
      await this.store.setMeta(META.activeDog, rest[0].id);
    }
    this.emit('dogs', 'routine_settings', 'meta');
  }

  // ------------------------------------------------------------------------------------------ routine + checklist
  async routine(dogId?: string): Promise<Routine> {
    const e = await this.store.get('routine_settings', dogId ?? (await this.activeDogId()));
    if (!e || e.row.deleted_at) return DEFAULT_ROUTINE;
    const r = e.row as RoutineRow;
    return { meals: r.meals, walks: r.walks, play: r.play };
  }

  async saveRoutine(r: Routine, dogId?: string): Promise<void> {
    const id = dogId ?? (await this.activeDogId());
    await this.edit('routine_settings', routineRow(r, { householdId: await this.householdId(), dogId: id }, this.stamp()));
    this.emit('routine_settings');
  }

  async dayLog(day: string, dogId?: string): Promise<DayLog> {
    const e = await this.store.get('checklist_days', rowKey('checklist_days', { dog_id: dogId ?? (await this.activeDogId()), day }));
    return e && !e.row.deleted_at ? { ...((e.row as ChecklistRow).done ?? {}) } : {};
  }

  async saveDayLog(day: string, log: DayLog, dogId?: string): Promise<void> {
    const id = dogId ?? (await this.activeDogId());
    await this.edit('checklist_days', checklistRow(day, log, { householdId: await this.householdId(), dogId: id }, this.stamp()));
    this.emit('checklist_days');
  }

  /** Day logs from `from` to `to` (inclusive, YYYY-MM-DD) for streaks and history; days with nothing are absent. */
  async dayLogs(from: string, to: string, dogId?: string): Promise<Record<string, DayLog>> {
    const id = dogId ?? (await this.activeDogId());
    const out: Record<string, DayLog> = {};
    for (const r of live(await this.rows<ChecklistRow>('checklist_days'))) {
      if (r.dog_id === id && r.day >= from && r.day <= to && Object.keys(r.done ?? {}).length) out[r.day] = { ...r.done };
    }
    return out;
  }

  // ------------------------------------------------------------------------------------------ scans
  /** Saves a scan's result (never the photo). Stored for every user: it counts toward the free daily scan. */
  async addScan(result: Extract<BreedResult, { kind: 'ok' }>, opts: { dogId?: string | null; model?: string } = {}): Promise<ScanRow> {
    const at = this.stamp();
    const row: ScanRow = {
      id: this.newId(),
      household_id: await this.householdId(),
      dog_id: opts.dogId === undefined ? await this.activeDogId() : opts.dogId,
      result: {
        shares: result.shares.map((s) => ({ id: s.breed?.id ?? null, name: s.breed?.name ?? 'Other', share: s.share })),
        engine: result.engine,
        ...(opts.model ? { model: opts.model } : {}),
      },
      scanned_at: at,
      updated_at: at,
      deleted_at: null,
    };
    await this.store.put('scans', row, true);
    this.emit('scans');
    return row;
  }

  /** Newest first. Showing past scans is premium (scan_history); the screen checks the gate. */
  async scans(dogId?: string): Promise<ScanRow[]> {
    const rows = live(await this.rows<ScanRow>('scans')).filter((r) => dogId === undefined || r.dog_id === dogId);
    return rows.sort((a, b) => b.scanned_at.localeCompare(a.scanned_at));
  }

  /** Local dates of every scan (including deleted ones, so deleting can't refill the free quota). */
  async scanDays(): Promise<string[]> {
    return (await this.rows<ScanRow>('scans')).map((r) => localIsoDate(new Date(r.scanned_at)));
  }

  async removeScan(id: string): Promise<void> {
    const e = await this.store.get('scans', id);
    if (e && !e.row.deleted_at) await this.edit('scans', { ...e.row, deleted_at: this.stamp() });
    this.emit('scans');
  }

  // ------------------------------------------------------------------------------------------ saved cards
  async favorites(kind?: FavoriteKind): Promise<FavoriteRow[]> {
    return live(await this.rows<FavoriteRow>('favorites')).filter((f) => !kind || f.kind === kind);
  }

  async isFavorite(kind: FavoriteKind, ref: string): Promise<boolean> {
    return (await this.favorites(kind)).some((f) => f.ref === ref);
  }

  /** Save or unsave a card. Saving is premium (saved_items); unsaving always works. Reuses the row per (kind, ref). */
  async setFavorite(kind: FavoriteKind, ref: string, on: boolean): Promise<void> {
    if (on) await this.require('saved_items');
    const existing = (await this.rows<FavoriteRow>('favorites')).find((f) => f.kind === kind && f.ref === ref);
    if (existing) {
      if (!existing.deleted_at === on) return;
      await this.edit('favorites', { ...existing, deleted_at: on ? null : this.stamp() });
    } else if (on) {
      const row: FavoriteRow = { id: this.newId(), household_id: await this.householdId(), kind, ref, updated_at: '', deleted_at: null };
      await this.edit('favorites', row);
    }
    this.emit('favorites');
  }

  // ------------------------------------------------------------------------------------------ health log
  /** Adds a health log entry (premium: health_log), e.g. a weight: { kind: 'weight', details: { weight_kg } }. */
  async addHealthEvent(
    e: { kind: HealthKind; occurred_on: string; title?: string; details?: Record<string, unknown> },
    dogId?: string,
  ): Promise<HealthEventRow> {
    await this.require('health_log');
    if (!/^\d{4}-\d{2}-\d{2}$/.test(e.occurred_on)) throw new Error('occurred_on: YYYY-MM-DD');
    const row: HealthEventRow = {
      id: this.newId(),
      household_id: await this.householdId(),
      dog_id: dogId ?? (await this.activeDogId()),
      kind: e.kind,
      occurred_on: e.occurred_on,
      title: (e.title ?? '').slice(0, 120),
      details: e.details ?? {},
      updated_at: '',
      deleted_at: null,
    };
    await this.edit('health_events', row);
    this.emit('health_events');
    return row;
  }

  /** Newest first. */
  async healthEvents(dogId?: string, kind?: HealthKind): Promise<HealthEventRow[]> {
    const id = dogId ?? (await this.activeDogId());
    return live(await this.rows<HealthEventRow>('health_events'))
      .filter((r) => r.dog_id === id && (!kind || r.kind === kind))
      .sort((a, b) => b.occurred_on.localeCompare(a.occurred_on) || b.updated_at.localeCompare(a.updated_at));
  }

  async removeHealthEvent(id: string): Promise<void> {
    const e = await this.store.get('health_events', id);
    if (e && !e.row.deleted_at) await this.edit('health_events', { ...e.row, deleted_at: this.stamp() });
    this.emit('health_events');
  }
}
