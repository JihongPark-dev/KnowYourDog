import assert from 'node:assert/strict';
import { randomUUID } from 'node:crypto';
import { test } from 'node:test';

import { MemoryStore, META_HOUSEHOLD, SyncEngine, type RemoteApi } from '../lib/sync/engine';
import { checklistRow, dogProfile, dogRow, mergeDone, rowKey, rowsFromKv, type Row, type Table } from '../lib/sync/rows';

/** In-memory server with the same rules as the migration: RLS by membership, server clock, checklist merge. */
class FakeServer {
  rows = new Map<Table, Map<string, Row>>();
  members = new Map<string, Set<string>>(); // household → users
  clock = Date.UTC(2026, 11, 23);
  tick() { this.clock += 1000; return new Date(this.clock).toISOString(); }
  table(t: Table) { if (!this.rows.has(t)) this.rows.set(t, new Map()); return this.rows.get(t)!; }
  api(user: string): RemoteApi {
    const srv = this;
    const member = (hid: string) => srv.members.get(hid)?.has(user) ?? false;
    return {
      async myHouseholds() { return [...srv.members].filter(([, u]) => u.has(user)).map(([h]) => h); },
      async createHousehold(id) {
        if (srv.members.has(id)) throw new Error('exists');
        srv.members.set(id, new Set([user]));
      },
      async upsert(t, rows) {
        return rows.map((r) => {
          if (!member(r.household_id)) throw new Error('RLS: not a member');
          const key = rowKey(t, r);
          const old = srv.table(t).get(key);
          if (old && old.household_id !== r.household_id) throw new Error('household_id cannot change');
          const next: Row = { ...old, ...r, server_updated_at: srv.tick(), updated_by: user };
          if (t === 'checklist_days' && old) next.done = mergeDone(old.done as Record<string, string>, r.done as Record<string, string>);
          srv.table(t).set(key, next);
          return { ...next };
        });
      },
      async pull(t, hid, since, limit) {
        if (!member(hid)) return [];
        return [...srv.table(t).values()]
          .filter((r) => r.household_id === hid && (!since || Date.parse(r.server_updated_at!) > Date.parse(since)))
          .sort((a, b) => Date.parse(a.server_updated_at!) - Date.parse(b.server_updated_at!))
          .slice(0, limit).map((r) => ({ ...r }));
      },
    };
  }
}

async function phone(kv: Parameters<typeof rowsFromKv>[0]) {
  const s = new MemoryStore();
  const ids = { householdId: randomUUID(), dogId: randomUUID() };
  const rows = rowsFromKv(kv, ids, '2026-12-23T08:00:00.000Z');
  for (const [t, list] of Object.entries(rows)) for (const r of list) await s.put(t as Table, r, true);
  await s.setMeta(META_HOUSEHOLD, ids.householdId);
  return { s, ids };
}

const DOG = { name: 'Mochi', weightKg: 8.2, birthDate: '2024-03-01', sex: 'female' as const };

test('rowsFromKv + dogProfile round trip; empty days skipped', () => {
  const ids = { householdId: 'h', dogId: 'd' };
  const r = rowsFromKv({ dog: DOG, routine: { meals: 3, walks: 2, play: 1 },
    days: { '2026-12-22': { 'meal-0': 't1' }, '2026-12-21': {}, junk: { a: 'b' } } }, ids, 'now');
  assert.equal(r.checklist_days.length, 1);
  assert.equal(r.routine_settings[0].meals, 3);
  const back = dogProfile(r.dogs[0]);
  assert.equal(back.name, 'Mochi');
  assert.equal(back.weightKg, 8.2);
  assert.equal(back.sex, 'female');
});

test('first sign-in creates the household and uploads everything', async () => {
  const srv = new FakeServer();
  const { s, ids } = await phone({ dog: DOG, routine: { meals: 2, walks: 2, play: 1 }, days: { '2026-12-23': { 'meal-0': 'a' } } });
  const r = await new SyncEngine(s, srv.api('u1')).sync();
  assert.equal(r.householdId, ids.householdId);
  assert.equal(r.pushed, 3);
  assert.ok((await s.all('dogs')).every((e) => !e.dirty && e.row.server_updated_at));
  const again = await new SyncEngine(s, srv.api('u1')).sync();
  assert.equal(again.pushed, 0);
});

test('second phone adopts the household; blank placeholder dog dropped; checklists merge', async () => {
  const srv = new FakeServer();
  const p1 = await phone({ dog: DOG, routine: null, days: {} });
  await new SyncEngine(p1.s, srv.api('u1')).sync();

  const p2 = await phone({ dog: { name: '', weightKg: null }, routine: null, days: { '2026-12-23': { 'walk-0': 'x' } } });
  const r2 = await new SyncEngine(p2.s, srv.api('u1')).sync();
  assert.equal(r2.adopted, true);
  assert.equal(r2.householdId, p1.ids.householdId);
  const dogs2 = await p2.s.all('dogs');
  assert.deepEqual(dogs2.map((e) => e.row.name), ['Mochi']); // blank dog (and its checklist) not uploaded
  assert.equal(srv.table('dogs').size, 1);

  // both phones tick different slots for the same day while offline
  const day = '2026-12-24';
  const h = p1.ids.householdId, d = p1.ids.dogId;
  await p1.s.edit('checklist_days', checklistRow(day, { 'meal-0': '2026-12-24T08:00:00Z' }, { householdId: h, dogId: d }, 'x'), '2026-12-24T08:00:00Z');
  await p2.s.edit('checklist_days', checklistRow(day, { 'walk-0': '2026-12-24T09:00:00Z', 'meal-0': '2026-12-24T07:59:00Z' }, { householdId: h, dogId: d }, 'x'), '2026-12-24T09:00:00Z');
  await new SyncEngine(p1.s, srv.api('u1')).sync();
  await new SyncEngine(p2.s, srv.api('u1')).sync();
  await new SyncEngine(p1.s, srv.api('u1')).sync();
  const key = `${d}|${day}`;
  const a = (await p1.s.get('checklist_days', key))!.row.done;
  const b = (await p2.s.get('checklist_days', key))!.row.done;
  assert.deepEqual(a, { 'meal-0': '2026-12-24T07:59:00Z', 'walk-0': '2026-12-24T09:00:00Z' });
  assert.deepEqual(a, b);
});

test('conflicting dog edits: the newer edit wins on both phones', async () => {
  const srv = new FakeServer();
  const p1 = await phone({ dog: DOG, routine: null, days: {} });
  await new SyncEngine(p1.s, srv.api('u1')).sync();
  const p2 = new MemoryStore();
  await p2.setMeta(META_HOUSEHOLD, p1.ids.householdId);
  await new SyncEngine(p2, srv.api('u1')).sync();
  const base = (await p1.s.get('dogs', p1.ids.dogId))!.row;

  await p1.s.edit('dogs', { ...base, name: 'Older edit' }, '2026-12-24T10:00:00Z');
  await p2.edit('dogs', { ...base, name: 'Newer edit' }, '2026-12-24T11:00:00Z');
  // the older edit reaches the server first; the newer one must still win everywhere
  await new SyncEngine(p1.s, srv.api('u1')).sync();
  await new SyncEngine(p2, srv.api('u1')).sync();
  await new SyncEngine(p1.s, srv.api('u1')).sync();
  assert.equal((await p1.s.get('dogs', p1.ids.dogId))!.row.name, 'Newer edit');
  assert.equal((await p2.get('dogs', p1.ids.dogId))!.row.name, 'Newer edit');

  // and if the newer edit syncs first, the older one doesn't overwrite it
  await p2.edit('dogs', { ...(await p2.get('dogs', p1.ids.dogId))!.row, name: 'Newest' }, '2026-12-24T13:00:00Z');
  await p1.s.edit('dogs', { ...(await p1.s.get('dogs', p1.ids.dogId))!.row, name: 'Stale' }, '2026-12-24T12:00:00Z');
  await new SyncEngine(p2, srv.api('u1')).sync();
  await new SyncEngine(p1.s, srv.api('u1')).sync();
  await new SyncEngine(p2, srv.api('u1')).sync();
  assert.equal((await p1.s.get('dogs', p1.ids.dogId))!.row.name, 'Newest');
  assert.equal((await p2.get('dogs', p1.ids.dogId))!.row.name, 'Newest');
});

test('another account cannot see or write this household', async () => {
  const srv = new FakeServer();
  const p1 = await phone({ dog: DOG, routine: null, days: {} });
  await new SyncEngine(p1.s, srv.api('u1')).sync();
  const intruder = new MemoryStore();
  await intruder.setMeta(META_HOUSEHOLD, p1.ids.householdId); // guessed id
  await assert.rejects(new SyncEngine(intruder, srv.api('u2')).sync()); // createHousehold fails: exists
  assert.equal((await srv.api('u2').pull('dogs', p1.ids.householdId, null, 10)).length, 0);
});

test('edit during an in-flight push stays dirty', async () => {
  const srv = new FakeServer();
  const p1 = await phone({ dog: DOG, routine: null, days: {} });
  const api = srv.api('u1');
  const slow: RemoteApi = { ...api, upsert: async (t, rows) => {
    const out = await api.upsert(t, rows);
    if (t === 'dogs') await p1.s.edit('dogs', { ...dogRow(DOG, p1.ids, 'x'), name: 'Changed meanwhile' }, '2026-12-23T09:00:00Z');
    return out;
  } };
  await new SyncEngine(p1.s, slow).sync();
  const e = (await p1.s.get('dogs', p1.ids.dogId))!;
  assert.equal(e.dirty, true);
  assert.equal(e.row.name, 'Changed meanwhile');
});
