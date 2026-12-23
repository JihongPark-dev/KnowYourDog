// Live sync check: two simulated phones on ONE test account against the real project (D-022 §3).
//   NODE_USE_ENV_PROXY=1 KYD_A_EMAIL=… KYD_A_PASSWORD=… node --import tsx supabase/tests/sync_live.mts
// Phone 1 has a dog + routine + checklist; phone 2 is a fresh install. Checks: household adoption, upload,
// download, offline checklist merge, last-write-wins on dog edits. Delete the test user afterwards to clean up.
import { randomUUID } from 'node:crypto';
import { readFileSync } from 'node:fs';

import { MemoryStore, META_HOUSEHOLD, SyncEngine } from '../../lib/sync/engine';
import { PostgrestApi } from '../../lib/sync/postgrest';
import { checklistRow, rowsFromKv, type Table } from '../../lib/sync/rows';

const env = Object.fromEntries(readFileSync(new URL('../../.env', import.meta.url), 'utf8').split('\n')
  .filter((l) => /^\w+=/.test(l)).map((l) => [l.slice(0, l.indexOf('=')), l.slice(l.indexOf('=') + 1).trim()]));
const url = env.EXPO_PUBLIC_SUPABASE_URL, key = env.EXPO_PUBLIC_SUPABASE_KEY;

let failed = 0;
const ok = (c: boolean, m: string, x = '') => { console.log(`${c ? 'PASS' : 'FAIL'}  ${m}${!c && x ? `  → ${x}` : ''}`); if (!c) failed++; };

const r = await fetch(`${url}/auth/v1/token?grant_type=password`, { method: 'POST',
  headers: { apikey: key, 'Content-Type': 'application/json' },
  body: JSON.stringify({ email: process.env.KYD_A_EMAIL, password: process.env.KYD_A_PASSWORD }) });
const auth = await r.json();
if (!r.ok) throw new Error(`sign-in: ${auth.error_description || auth.msg}`);
const api = () => new PostgrestApi({ url, key, token: auth.access_token, userId: auth.user.id });

async function phone(kv: Parameters<typeof rowsFromKv>[0]) {
  const s = new MemoryStore();
  const ids = { householdId: randomUUID(), dogId: randomUUID() };
  for (const [t, list] of Object.entries(rowsFromKv(kv, ids, new Date().toISOString())))
    for (const row of list) await s.put(t as Table, row, true);
  await s.setMeta(META_HOUSEHOLD, ids.householdId);
  return { s, ids };
}

const name = `Live ${Date.now() % 100000}`;
const p1 = await phone({ dog: { name, weightKg: 9.5, sex: 'male' }, routine: { meals: 2, walks: 3, play: 1 },
  days: { '2026-12-23': { 'meal-0': '2026-12-23T08:00:00.000Z' } } });
const r1 = await new SyncEngine(p1.s, api()).sync();
const hid = r1.householdId;
ok(r1.pushed >= 3, `phone 1 uploads dog, routine, checklist (household ${r1.adopted ? 'adopted' : 'created'})`, JSON.stringify(r1));

const p2 = await phone({ dog: { name: '', weightKg: null }, routine: null, days: {} });
const r2 = await new SyncEngine(p2.s, api()).sync();
ok(r2.householdId === hid, 'phone 2 joins the same household', JSON.stringify(r2));
const dog2 = (await p2.s.get('dogs', p1.ids.dogId))?.row;
ok(dog2?.name === name && Number(dog2?.weight_kg) === 9.5, 'phone 2 downloads the dog', JSON.stringify(dog2));
ok(!(await p2.s.all('dogs')).some((e) => e.row.id === p2.ids.dogId), 'phone 2\'s blank placeholder dog is not uploaded');
ok((await p2.s.get('routine_settings', p1.ids.dogId))?.row.walks === 3, 'phone 2 downloads the routine');

const ids = { householdId: hid, dogId: p1.ids.dogId };
const day = '2026-12-24';
await p1.s.edit('checklist_days', checklistRow(day, { 'meal-0': '2026-12-24T08:00:00.000Z' }, ids, ''), new Date().toISOString());
await p2.s.edit('checklist_days', checklistRow(day, { 'walk-0': '2026-12-24T09:00:00.000Z', 'meal-0': '2026-12-24T07:59:00.000Z' }, ids, ''), new Date().toISOString());
await new SyncEngine(p1.s, api()).sync();
await new SyncEngine(p2.s, api()).sync();
await new SyncEngine(p1.s, api()).sync();
const k = `${p1.ids.dogId}|${day}`;
const a = (await p1.s.get('checklist_days', k))?.row.done, b = (await p2.s.get('checklist_days', k))?.row.done;
ok(JSON.stringify(a) === JSON.stringify(b) && (a as Record<string, string>)?.['walk-0'] === '2026-12-24T09:00:00.000Z'
  && (a as Record<string, string>)?.['meal-0'] === '2026-12-24T07:59:00.000Z', 'offline ticks from both phones merge (earliest time)', JSON.stringify({ a, b }));

const base = (await p1.s.get('dogs', p1.ids.dogId))!.row;
const t0 = Date.now();
await p1.s.edit('dogs', { ...base, name: `${name} older` }, new Date(t0).toISOString());
await p2.s.edit('dogs', { ...base, name: `${name} newer` }, new Date(t0 + 60_000).toISOString());
await new SyncEngine(p1.s, api()).sync();
await new SyncEngine(p2.s, api()).sync();
await new SyncEngine(p1.s, api()).sync();
ok((await p1.s.get('dogs', p1.ids.dogId))?.row.name === `${name} newer` && (await p2.s.get('dogs', p1.ids.dogId))?.row.name === `${name} newer`,
  'conflicting dog edits: newer edit wins on both phones');
// Server-side guard: a stale upload sent straight to the server (no pull first) must not overwrite the newer row.
const cur = (await p1.s.get('dogs', p1.ids.dogId))!.row;
const stale = { ...cur, name: `${name} stale`, updated_at: new Date(t0 - 3_600_000).toISOString() };
delete (stale as Record<string, unknown>).server_updated_at;
delete (stale as Record<string, unknown>).updated_by;
delete (stale as Record<string, unknown>).created_at;
const back = await api().upsert('dogs', [stale]);
ok(back[0]?.name === `${name} newer`, 'server refuses a stale edit and returns the newer row', JSON.stringify(back[0]?.name));
const again = await new SyncEngine(p2.s, api()).sync();
ok(again.pushed === 0, 'nothing left to send after convergence', JSON.stringify(again));

console.log(failed ? `\n${failed} FAILED` : '\nall live sync checks passed');
process.exit(failed ? 1 : 0);
