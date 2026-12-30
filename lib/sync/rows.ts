/**
 * Synced row shapes (D-022 §3, supabase/migrations) and conversions from today's kv-store values. Pure.
 *
 * Column names match Postgres (snake_case) so rows go to the server unchanged. Server-managed columns
 * (server_updated_at, updated_by, created_at) are never sent; `server_updated_at` is kept locally only as
 * information. `updated_at` is the phone clock, used for last-write-wins between phones.
 */
import type { DogProfile } from '../dog';
import type { DayLog, Routine } from '../routine';

export type Table = 'dogs' | 'routine_settings' | 'checklist_days' | 'scans' | 'favorites' | 'health_events';

/** Push order respects foreign keys (dogs first). */
export const SYNC_TABLES: Table[] = ['dogs', 'routine_settings', 'checklist_days', 'scans', 'favorites', 'health_events'];

export const KEY_COLUMNS: Record<Table, string[]> = {
  dogs: ['id'],
  routine_settings: ['dog_id'],
  checklist_days: ['dog_id', 'day'],
  scans: ['id'],
  favorites: ['id'],
  health_events: ['id'],
};

export const SERVER_COLUMNS = ['server_updated_at', 'updated_by', 'created_at'] as const;

export type Row = Record<string, unknown> & {
  household_id: string;
  updated_at: string;
  deleted_at?: string | null;
  server_updated_at?: string | null;
};

export interface DogRow extends Row {
  id: string;
  name: string;
  birth_date: string | null;
  weight_kg: number | null;
  sex: 'female' | 'male' | null;
  neutered: boolean | null;
  breed: DogProfile['breed'] | null;
  photo_path: string | null;
}

export interface RoutineRow extends Row {
  dog_id: string;
  meals: number;
  walks: number;
  play: number;
}

export interface ChecklistRow extends Row {
  dog_id: string;
  day: string; // YYYY-MM-DD (local date)
  done: DayLog;
}

/** Breed shares + model only; never the photo (AGENTS.md). Matches public.scans. */
export interface ScanRow extends Row {
  id: string;
  dog_id: string | null;
  result: {
    shares: { id: string | null; name: string; share: number }[];
    engine?: string;
    model?: string;
  };
  scanned_at: string;
}

export type FavoriteKind = 'recipe' | 'tip' | 'fact' | 'plant' | 'seasonal';

/** A saved card (premium, D-029). One live row per (household, kind, ref); unsaving soft-deletes it. */
export interface FavoriteRow extends Row {
  id: string;
  kind: FavoriteKind;
  ref: string;
}

export type HealthKind = 'vaccine' | 'medication' | 'vet_visit' | 'weight' | 'other';

/** Health log entry (premium, D-009). `details` e.g. { weight_kg: 12.3 } for kind 'weight'. */
export interface HealthEventRow extends Row {
  id: string;
  dog_id: string;
  kind: HealthKind;
  occurred_on: string; // YYYY-MM-DD
  title: string;
  details: Record<string, unknown>;
}

export function rowKey(table: Table, row: Record<string, unknown>): string {
  return KEY_COLUMNS[table].map((c) => String(row[c])).join('|');
}

/** Row as sent to the server: no server-managed columns. */
export function forUpload(row: Row): Row {
  const out = { ...row };
  for (const c of SERVER_COLUMNS) delete (out as Record<string, unknown>)[c];
  return out;
}

export function dogRow(p: DogProfile, ids: { householdId: string; dogId: string }, now: string): DogRow {
  return {
    id: ids.dogId,
    household_id: ids.householdId,
    name: p.name ?? '',
    birth_date: p.birthDate ?? null,
    weight_kg: p.weightKg ?? null,
    sex: p.sex ?? null,
    neutered: p.neutered ?? null,
    breed: p.breed ?? null,
    photo_path: null, // photos stay on the phone unless "back up photos" is on (P3)
    updated_at: now,
    deleted_at: null,
  };
}

/** Dog profile for the screens. The local photo uri is phone-only, so it comes from the caller. */
export function dogProfile(r: DogRow, localPhotoUri: string | null = null): DogProfile {
  return {
    name: r.name,
    weightKg: r.weight_kg == null ? null : Number(r.weight_kg),
    photoUri: localPhotoUri,
    birthDate: r.birth_date,
    sex: r.sex,
    neutered: r.neutered,
    breed: r.breed ?? null,
  };
}

export function routineRow(r: Routine, ids: { householdId: string; dogId: string }, now: string): RoutineRow {
  return { dog_id: ids.dogId, household_id: ids.householdId, meals: r.meals, walks: r.walks, play: r.play,
           updated_at: now, deleted_at: null };
}

export function checklistRow(day: string, log: DayLog, ids: { householdId: string; dogId: string }, now: string): ChecklistRow {
  return { dog_id: ids.dogId, day, household_id: ids.householdId, done: { ...log }, updated_at: now, deleted_at: null };
}

/** Same rule as the server trigger: a slot checked anywhere stays checked, with the earliest time. */
export function mergeDone(a: DayLog, b: DayLog): DayLog {
  const out: DayLog = { ...a };
  for (const [k, v] of Object.entries(b)) if (!(k in out) || v < out[k]) out[k] = v;
  return out;
}

/**
 * One-time migration from the kv-store (`kyd.v1.dog`, `kyd.v1.routine`, `kyd.v1.day.<iso>`) to rows.
 * `days` = every stored day log by ISO date. Empty day logs are skipped.
 */
export function rowsFromKv(
  kv: { dog: DogProfile | null; routine: Routine | null; days: Record<string, DayLog> },
  ids: { householdId: string; dogId: string },
  now: string,
): { dogs: DogRow[]; routine_settings: RoutineRow[]; checklist_days: ChecklistRow[] } {
  return {
    dogs: [dogRow(kv.dog ?? { name: '', weightKg: null }, ids, now)],
    routine_settings: kv.routine ? [routineRow(kv.routine, ids, now)] : [],
    checklist_days: Object.entries(kv.days)
      .filter(([day, log]) => /^\d{4}-\d{2}-\d{2}$/.test(day) && log && Object.keys(log).length > 0)
      .sort(([a], [b]) => a.localeCompare(b))
      .map(([day, log]) => checklistRow(day, log, ids, now)),
  };
}
