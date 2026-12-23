/**
 * Local-first sync (D-022 §3). Pure: local storage and the server come in through interfaces, so the same code runs
 * in Node tests (memory store + fake or live server) and in the app (SQLite + PostgREST, wired in P2).
 *
 * One sync = household → pull → push, per table in foreign-key order:
 * - Household: the phone made a household id before any account existed. On first sign-in it is created on the
 *   server; if the account already has a household (second phone), local rows move to that one.
 * - Pull: rows with server_updated_at after the table's cursor (minus a small overlap, because concurrent commits
 *   can land slightly out of order; applying a row twice is harmless). A server row replaces a clean local row.
 *   If the local row has unsent changes: checklist days merge (union of checked slots), other tables keep the
 *   newer `updated_at` (last write wins).
 * - Push: unsent rows are upserted; the server's copy (with server-set columns, and the merged checklist) is saved,
 *   unless the user changed the row again while the request was in flight.
 */
import { forUpload, KEY_COLUMNS, mergeDone, rowKey, SYNC_TABLES, type Row, type Table } from './rows';

export interface LocalEntry {
  row: Row;
  dirty: boolean;
}

export interface LocalStore {
  get(table: Table, key: string): Promise<LocalEntry | null>;
  put(table: Table, row: Row, dirty: boolean): Promise<void>;
  all(table: Table): Promise<LocalEntry[]>;
  remove(table: Table, key: string): Promise<void>;
  getMeta(key: string): Promise<string | null>;
  setMeta(key: string, value: string): Promise<void>;
}

export interface RemoteApi {
  /** Households the signed-in user belongs to, oldest first. */
  myHouseholds(): Promise<string[]>;
  createHousehold(id: string): Promise<void>;
  /** Insert or update; returns the rows as stored on the server. */
  upsert(table: Table, rows: Row[]): Promise<Row[]>;
  /** Rows changed after `since` (ISO, exclusive; null = all), ordered by server_updated_at ascending. */
  pull(table: Table, householdId: string, since: string | null, limit: number): Promise<Row[]>;
}

export interface SyncResult {
  householdId: string;
  adopted: boolean;
  pulled: number;
  pushed: number;
  conflicts: number;
}

export const META_HOUSEHOLD = 'household_id';
const cursorKey = (t: Table) => `cursor.${t}`;
const OVERLAP_MS = 10_000;
const PAGE = 500;

/** A dog row nobody filled in: no name, weight, birth date or breed. */
export function isBlankDog(r: Row): boolean {
  return !String(r.name ?? '').trim() && r.weight_kg == null && r.birth_date == null && r.breed == null;
}

const ms = (iso: unknown) => (typeof iso === 'string' ? Date.parse(iso) : NaN);

export class SyncEngine {
  constructor(private local: LocalStore, private remote: RemoteApi, private opts: { batch?: number } = {}) {}

  async sync(): Promise<SyncResult> {
    const res: SyncResult = { householdId: '', adopted: false, pulled: 0, pushed: 0, conflicts: 0 };
    res.householdId = await this.household(res);
    for (const t of SYNC_TABLES) await this.pull(t, res);
    for (const t of SYNC_TABLES) await this.push(t, res);
    return res;
  }

  private async household(res: SyncResult): Promise<string> {
    const local = await this.local.getMeta(META_HOUSEHOLD);
    if (!local) throw new Error('no local household id (run the kv migration first)');
    const remote = await this.remote.myHouseholds();
    if (remote.includes(local)) return local;
    if (remote.length === 0) {
      await this.remote.createHousehold(local);
      return local;
    }
    // Second phone: join the account's existing household; local rows move there and get sent. A placeholder dog
    // that was never filled in (fresh install) is dropped with its rows instead of becoming a blank second dog.
    const target = remote[0];
    const blank = new Set((await this.local.all('dogs')).filter((e) => isBlankDog(e.row)).map((e) => String(e.row.id)));
    for (const t of SYNC_TABLES) {
      for (const e of await this.local.all(t)) {
        if (e.row.household_id !== local) continue;
        const dogId = String(t === 'dogs' ? e.row.id : e.row.dog_id);
        if (blank.has(dogId)) await this.local.remove(t, rowKey(t, e.row));
        else await this.local.put(t, { ...e.row, household_id: target }, true);
      }
      await this.local.setMeta(cursorKey(t), '');
    }
    await this.local.setMeta(META_HOUSEHOLD, target);
    res.adopted = true;
    return target;
  }

  private async pull(t: Table, res: SyncResult): Promise<void> {
    const hid = (await this.local.getMeta(META_HOUSEHOLD))!;
    const cursor = (await this.local.getMeta(cursorKey(t))) || null;
    let since = cursor && Number.isFinite(ms(cursor)) ? new Date(ms(cursor) - OVERLAP_MS).toISOString() : null;
    let newest = cursor;
    for (;;) {
      const rows = await this.remote.pull(t, hid, since, PAGE);
      for (const s of rows) {
        const key = rowKey(t, s);
        const l = await this.local.get(t, key);
        if (!l || !l.dirty) {
          await this.local.put(t, s, false);
        } else if (t === 'checklist_days') {
          res.conflicts++;
          await this.local.put(t, { ...l.row, done: mergeDone(l.row.done as Record<string, string>, s.done as Record<string, string>) }, true);
        } else if (ms(s.updated_at) > ms(l.row.updated_at)) {
          res.conflicts++;
          await this.local.put(t, s, false); // the other phone's edit is newer
        } else {
          res.conflicts++; // ours is newer: keep it, push sends it
        }
        res.pulled++;
        if (s.server_updated_at && (!newest || ms(s.server_updated_at) > ms(newest))) newest = s.server_updated_at;
      }
      if (rows.length < PAGE) break;
      since = rows[rows.length - 1].server_updated_at ?? null;
    }
    if (newest) await this.local.setMeta(cursorKey(t), newest);
  }

  private async push(t: Table, res: SyncResult): Promise<void> {
    const dirty = (await this.local.all(t)).filter((e) => e.dirty).map((e) => e.row);
    const size = this.opts.batch ?? 200;
    for (let i = 0; i < dirty.length; i += size) {
      const sent = dirty.slice(i, i + size);
      const saved = await this.remote.upsert(t, sent.map(forUpload));
      for (const s of saved) {
        const key = rowKey(t, s);
        const now = await this.local.get(t, key);
        const was = sent.find((r) => rowKey(t, r) === key);
        // Edited again during the request: keep it dirty for the next sync.
        if (now && was && now.row.updated_at !== was.updated_at) continue;
        await this.local.put(t, s, false);
        res.pushed++;
      }
    }
  }
}

/** Simple in-memory LocalStore (tests; also a reference for the SQLite version). */
export class MemoryStore implements LocalStore {
  tables = new Map<Table, Map<string, LocalEntry>>();
  meta = new Map<string, string>();
  private tbl(t: Table) {
    if (!this.tables.has(t)) this.tables.set(t, new Map());
    return this.tables.get(t)!;
  }
  async get(t: Table, key: string) {
    const e = this.tbl(t).get(key);
    return e ? { row: { ...e.row }, dirty: e.dirty } : null;
  }
  async put(t: Table, row: Row, dirty: boolean) {
    this.tbl(t).set(rowKey(t, row), { row: { ...row }, dirty });
  }
  async all(t: Table) {
    return [...this.tbl(t).values()].map((e) => ({ row: { ...e.row }, dirty: e.dirty }));
  }
  async remove(t: Table, key: string) {
    this.tbl(t).delete(key);
  }
  async getMeta(k: string) {
    return this.meta.get(k) ?? null;
  }
  async setMeta(k: string, v: string) {
    this.meta.set(k, v);
  }
  /** A local edit by the app: stamps updated_at and marks the row for upload. */
  async edit(t: Table, row: Row, now: string) {
    await this.put(t, { ...row, updated_at: now }, true);
  }
}

export { KEY_COLUMNS };
