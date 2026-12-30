/// <reference types="node" />
import assert from 'node:assert/strict';
import { DatabaseSync } from 'node:sqlite';
import { test } from 'node:test';

import { migrate, SCHEMA_VERSION, SqliteStore, type SqlDb } from '../lib/db/sqliteStore';
import { KV_KEYS, localIsoDate, newUuid, UserData, type KvSource } from '../lib/db/userData';
import { gate, PremiumRequired } from '../lib/premium/gate';
import { MemoryStore, META_HOUSEHOLD } from '../lib/sync/engine';
import type { BreedResult } from '../lib/breed/types';

/** expo-sqlite's async API over Node's built-in SQLite, so the real SQL runs in tests. */
function nodeDb(): SqlDb {
  const db = new DatabaseSync(':memory:');
  return {
    async execAsync(sql) { db.exec(sql); },
    async runAsync(sql, params) { return db.prepare(sql).run(...params); },
    async getFirstAsync<T>(sql: string, params: (string | number | null)[]) {
      return (db.prepare(sql).get(...params) as T | undefined) ?? null;
    },
    async getAllAsync<T>(sql: string, params: (string | number | null)[]) { return db.prepare(sql).all(...params) as T[]; },
  };
}

function kv(values: Record<string, unknown>): KvSource {
  return {
    async get(k) { return k in values ? JSON.stringify(values[k]) : null; },
    async keys() { return Object.keys(values); },
  };
}

function clock(start = Date.UTC(2026, 11, 29, 15)) {
  let t = start;
  return { now: () => new Date((t += 1000)) };
}

let n = 0;
const ids = () => `00000000-0000-4000-8000-${String(++n).padStart(12, '0')}`;

const scan = (shares: [string | null, number][]): Extract<BreedResult, { kind: 'ok' }> => ({
  kind: 'ok',
  dogConfidence: 0.9,
  engine: 'custom',
  shares: shares.map(([id, share]) => ({ share, breed: id ? { id, name: id, kind: 'breed' } : null })),
}) as unknown as Extract<BreedResult, { kind: 'ok' }>;

test('migrate creates the schema once and is safe to re-run', async () => {
  const db = nodeDb();
  assert.equal(await migrate(db), SCHEMA_VERSION);
  assert.equal(await migrate(db), SCHEMA_VERSION);
  const store = new SqliteStore(db);
  await store.setMeta('a', '1');
  await store.setMeta('a', '2');
  assert.equal(await store.getMeta('a'), '2');
  assert.equal(await store.getMeta('missing'), null);
});

test('old key-value data moves into the database once, dirty so it syncs later', async () => {
  const db = nodeDb();
  await migrate(db);
  const store = new SqliteStore(db);
  const data = new UserData(store, { ...clock(), newId: ids });
  const old = kv({
    [KV_KEYS.dog]: { name: 'Mochi', weightKg: 6.2, photoUri: 'file:///docs/dog.jpg', sex: 'female' },
    [KV_KEYS.routine]: { meals: 3, walks: 1, play: 2 },
    [`${KV_KEYS.dayPrefix}2026-12-27`]: { 'meal-0': '2026-12-27T08:00:00Z' },
    [`${KV_KEYS.dayPrefix}2026-12-28`]: {},
    'kyd.v1.scans': [],
  });
  await data.init(old);
  assert.equal((await data.dog()).name, 'Mochi');
  assert.equal((await data.dog()).photoUri, 'file:///docs/dog.jpg');
  assert.deepEqual(await data.routine(), { meals: 3, walks: 1, play: 2 });
  assert.deepEqual(await data.dayLog('2026-12-27'), { 'meal-0': '2026-12-27T08:00:00Z' });
  assert.deepEqual(Object.keys(await data.dayLogs('2026-12-01', '2026-12-31')), ['2026-12-27']);
  assert.ok((await store.all('dogs')).every((e) => e.dirty));
  assert.ok(await store.getMeta(META_HOUSEHOLD));

  // A second start never imports again (even though the old keys are still there).
  await data.saveDog({ ...(await data.dog()), name: 'Mochi B' });
  await new UserData(store, { ...clock(), newId: ids }).init(old);
  assert.equal((await data.dogs()).length, 1);
  assert.equal((await data.dog()).name, 'Mochi B');
});

test('a fresh install gets one blank dog that is not sent to the server until filled in', async () => {
  const store = new MemoryStore();
  const data = new UserData(store, { ...clock(), newId: ids });
  await data.init(kv({}));
  assert.equal((await data.dogs()).length, 1);
  assert.equal((await store.all('dogs'))[0].dirty, false);
  await data.saveDog({ name: 'Bori', weightKg: null });
  assert.equal((await store.all('dogs'))[0].dirty, true);
  assert.equal((await data.dog()).photoUri, null);
});

test('premium-only additions are refused for free users and allowed for premium', async () => {
  const data = new UserData(new MemoryStore(), { ...clock(), newId: ids });
  await data.init();
  assert.equal(await data.tier(), 'free');
  await assert.rejects(data.addDog({ name: 'Second', weightKg: null }), PremiumRequired);
  await assert.rejects(data.setFavorite('recipe', 'banana_oat_cookies', true), PremiumRequired);
  await assert.rejects(data.addHealthEvent({ kind: 'weight', occurred_on: '2026-12-29', details: { weight_kg: 7 } }), PremiumRequired);

  await data.setTier('premium');
  const second = await data.addDog({ name: 'Second', weightKg: null });
  assert.equal(await data.activeDogId(), second);
  await data.setFavorite('recipe', 'banana_oat_cookies', true);
  await data.setFavorite('recipe', 'banana_oat_cookies', true); // no duplicate
  assert.equal((await data.favorites('recipe')).length, 1);
  await data.addHealthEvent({ kind: 'weight', occurred_on: '2026-12-29', details: { weight_kg: 7 } });
  assert.equal((await data.healthEvents()).length, 1);

  // Downgrade: saved data stays readable, unsaving still works.
  await data.setTier('free');
  assert.ok(await data.isFavorite('recipe', 'banana_oat_cookies'));
  await data.setFavorite('recipe', 'banana_oat_cookies', false);
  assert.equal((await data.favorites()).length, 0);
  assert.equal((await data.dogs()).length, 2);
});

test('scans keep results only, count toward the free daily scan, and deleting does not refill it', async () => {
  const c = clock(new Date(2026, 11, 29, 9).getTime());
  const data = new UserData(new MemoryStore(), { ...c, newId: ids });
  await data.init();
  const today = localIsoDate(new Date(2026, 11, 29, 12));
  assert.ok(gate('free', 'breed_scan', { scanDays: await data.scanDays(), today }).open);
  const s = await data.addScan(scan([['maltese', 0.7], [null, 0.3]]), { model: 'v2' });
  assert.deepEqual(s.result.shares, [{ id: 'maltese', name: 'maltese', share: 0.7 }, { id: null, name: 'Other', share: 0.3 }]);
  assert.ok(!('photo' in s) && !JSON.stringify(s).includes('file://'));
  const g = gate('free', 'breed_scan', { scanDays: await data.scanDays(), today });
  assert.deepEqual(g, { open: false, reason: 'quota', left: 0 });
  await data.removeScan(s.id);
  assert.equal((await data.scans()).length, 0);
  assert.equal(gate('free', 'breed_scan', { scanDays: await data.scanDays(), today }).open, false);
  assert.equal(gate('premium', 'breed_scan', { scanDays: await data.scanDays(), today }).left, Infinity);
});

test('removing the last dog leaves a blank one; changes are announced to listeners', async () => {
  const data = new UserData(new MemoryStore(), { ...clock(), newId: ids });
  await data.init();
  const seen: string[] = [];
  const off = data.subscribe((c) => seen.push(...c));
  const first = await data.activeDogId();
  await data.saveDog({ name: 'Gone', weightKg: 3 });
  await data.removeDog(first);
  const rest = await data.dogs();
  assert.equal(rest.length, 1);
  assert.notEqual(rest[0].id, first);
  assert.equal(await data.activeDogId(), rest[0].id);
  assert.ok(seen.includes('dogs') && seen.includes('meta'));
  off();
});

test('gate answers for every kind of access', () => {
  assert.deepEqual(gate('free', 'food_safety'), { open: true });
  assert.deepEqual(gate('free', 'scan_history'), { open: false, reason: 'premium' });
  assert.deepEqual(gate('free', 'dog_fact', { isToday: false }), { open: false, reason: 'not_today' });
  assert.deepEqual(gate('free', 'recipe', { isFeatured: false }), { open: false, reason: 'not_featured' });
  assert.deepEqual(gate('free', 'recipe'), { open: true });
  assert.deepEqual(gate('premium', 'recipe', { isFeatured: false }), { open: true });
});

test('newUuid makes v4 ids', () => {
  const a = newUuid();
  assert.match(a, /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
  assert.notEqual(a, newUuid());
});
