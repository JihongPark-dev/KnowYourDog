/**
 * The phone's database (D-037): user data as rows in SQLite, the local copy that sync (D-022 §3) works from.
 * Pure TypeScript over a tiny database interface, so the same code runs on the phone (expo-sqlite) and in Node
 * tests (node:sqlite). Each synced table keeps its rows as JSON with the same columns as Postgres; the amounts are
 * small (one household, a few dogs, a row per day), so a generic table is simpler than one SQL table per shape.
 *
 *   rows(tbl, key, data, dirty)  — `key` = rowKey(); `dirty` = changed here and not yet sent to the server
 *   meta(key, value)             — household id, active dog, sync cursors, plan, local photo paths, ...
 *
 * Schema changes: bump SCHEMA_VERSION and add a step to MIGRATIONS (PRAGMA user_version tracks it).
 */
import type { LocalEntry, LocalStore } from '../sync/engine';
import { rowKey, type Row, type Table } from '../sync/rows';

/** The subset of expo-sqlite's SQLiteDatabase we use (also implemented by the Node test adapter). */
export interface SqlDb {
  execAsync(sql: string): Promise<void>;
  runAsync(sql: string, params: (string | number | null)[]): Promise<unknown>;
  getFirstAsync<T>(sql: string, params: (string | number | null)[]): Promise<T | null>;
  getAllAsync<T>(sql: string, params: (string | number | null)[]): Promise<T[]>;
}

export const DB_NAME = 'kyd.db';

const MIGRATIONS: string[] = [
  // 1: generic synced rows + meta
  `CREATE TABLE IF NOT EXISTS rows (
     tbl TEXT NOT NULL,
     key TEXT NOT NULL,
     data TEXT NOT NULL,
     dirty INTEGER NOT NULL DEFAULT 0,
     PRIMARY KEY (tbl, key)
   );
   CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY NOT NULL, value TEXT NOT NULL);`,
];
export const SCHEMA_VERSION = MIGRATIONS.length;

/** Bring the database up to SCHEMA_VERSION. Safe to call on every start. */
export async function migrate(db: SqlDb): Promise<number> {
  await db.execAsync('PRAGMA journal_mode = WAL;');
  const v = (await db.getFirstAsync<{ user_version: number }>('PRAGMA user_version', []))?.user_version ?? 0;
  for (let i = v; i < MIGRATIONS.length; i++) {
    await db.execAsync(`BEGIN; ${MIGRATIONS[i]} PRAGMA user_version = ${i + 1}; COMMIT;`);
  }
  return Math.max(v, MIGRATIONS.length);
}

export class SqliteStore implements LocalStore {
  constructor(private db: SqlDb) {}

  async get(t: Table, key: string): Promise<LocalEntry | null> {
    const r = await this.db.getFirstAsync<{ data: string; dirty: number }>(
      'SELECT data, dirty FROM rows WHERE tbl = ? AND key = ?', [t, key]);
    return r ? { row: JSON.parse(r.data) as Row, dirty: r.dirty === 1 } : null;
  }

  async put(t: Table, row: Row, dirty: boolean): Promise<void> {
    await this.db.runAsync(
      'INSERT INTO rows (tbl, key, data, dirty) VALUES (?, ?, ?, ?) ' +
        'ON CONFLICT (tbl, key) DO UPDATE SET data = excluded.data, dirty = excluded.dirty',
      [t, rowKey(t, row), JSON.stringify(row), dirty ? 1 : 0]);
  }

  async all(t: Table): Promise<LocalEntry[]> {
    const rs = await this.db.getAllAsync<{ data: string; dirty: number }>(
      'SELECT data, dirty FROM rows WHERE tbl = ? ORDER BY key', [t]);
    return rs.map((r) => ({ row: JSON.parse(r.data) as Row, dirty: r.dirty === 1 }));
  }

  async remove(t: Table, key: string): Promise<void> {
    await this.db.runAsync('DELETE FROM rows WHERE tbl = ? AND key = ?', [t, key]);
  }

  async getMeta(key: string): Promise<string | null> {
    return (await this.db.getFirstAsync<{ value: string }>('SELECT value FROM meta WHERE key = ?', [key]))?.value ?? null;
  }

  async setMeta(key: string, value: string): Promise<void> {
    await this.db.runAsync(
      'INSERT INTO meta (key, value) VALUES (?, ?) ON CONFLICT (key) DO UPDATE SET value = excluded.value', [key, value]);
  }
}
