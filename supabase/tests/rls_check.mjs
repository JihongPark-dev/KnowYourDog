// Row-level security check against a real Supabase project (D-022 / D-027).
//
//   KYD_A_EMAIL=… KYD_A_PASSWORD=… KYD_B_EMAIL=… KYD_B_PASSWORD=… node supabase/tests/rls_check.mjs
//
// Needs two confirmed TEST users (Authentication → Users → Add user, "Auto Confirm"). Reads the public URL + key
// from .env. Creates one household + dog per user and checks that neither can see or change the other's data,
// that signed-out requests see nothing, and that the checklist merge and server-set columns work.
// Clean up afterwards by deleting both test users in the dashboard (their households and rows cascade).
import { readFileSync } from 'node:fs';
import { randomUUID } from 'node:crypto';

const env = Object.fromEntries(
  readFileSync(new URL('../../.env', import.meta.url), 'utf8')
    .split('\n').filter((l) => /^\w+=/.test(l)).map((l) => [l.slice(0, l.indexOf('=')), l.slice(l.indexOf('=') + 1).trim()]),
);
const URL_ = env.EXPO_PUBLIC_SUPABASE_URL;
const KEY = env.EXPO_PUBLIC_SUPABASE_KEY;
for (const v of ['KYD_A_EMAIL', 'KYD_A_PASSWORD', 'KYD_B_EMAIL', 'KYD_B_PASSWORD']) {
  if (!process.env[v]) { console.error(`missing ${v}`); process.exit(2); }
}

let failed = 0;
const ok = (cond, msg, extra = '') => {
  console.log(`${cond ? 'PASS' : 'FAIL'}  ${msg}${!cond && extra ? `  → ${extra}` : ''}`);
  if (!cond) failed++;
};

async function signIn(email, password) {
  const r = await fetch(`${URL_}/auth/v1/token?grant_type=password`, {
    method: 'POST', headers: { apikey: KEY, 'Content-Type': 'application/json' }, body: JSON.stringify({ email, password }),
  });
  const j = await r.json();
  if (!r.ok) throw new Error(`sign-in ${email}: ${j.error_description || j.msg || r.status}`);
  return { token: j.access_token, id: j.user.id };
}

async function rest(user, method, path, body, prefer = 'return=representation') {
  const headers = { apikey: KEY, 'Content-Type': 'application/json', Prefer: prefer };
  if (user) headers.Authorization = `Bearer ${user.token}`;
  const r = await fetch(`${URL_}/rest/v1/${path}`, { method, headers, body: body ? JSON.stringify(body) : undefined });
  const text = await r.text();
  let json = null;
  try { json = text ? JSON.parse(text) : null; } catch { json = text; }
  return { status: r.status, json };
}

const A = await signIn(process.env.KYD_A_EMAIL, process.env.KYD_A_PASSWORD);
const B = await signIn(process.env.KYD_B_EMAIL, process.env.KYD_B_PASSWORD);
ok(A.id !== B.id, 'two different test users');

const hA = randomUUID(), hB = randomUUID(), dA = randomUUID(), dB = randomUUID();

// households + membership
let r = await rest(A, 'POST', 'households', { id: hA, name: 'RLS test A' });
ok(r.status === 201 && r.json?.[0]?.owner_id === A.id, 'A creates a household and sees it (insert…returning)', JSON.stringify(r.json));
r = await rest(B, 'POST', 'households', { id: hB, name: 'RLS test B' });
ok(r.status === 201, 'B creates a household', JSON.stringify(r.json));
r = await rest(A, 'POST', 'households', { id: randomUUID(), owner_id: B.id });
ok(r.status >= 400, 'A cannot create a household owned by B', `${r.status}`);
r = await rest(A, 'GET', `household_members?household_id=eq.${hA}&select=user_id,role`);
ok(r.json?.length === 1 && r.json[0].user_id === A.id && r.json[0].role === 'owner', 'creator became owner member', JSON.stringify(r.json));
r = await rest(A, 'POST', 'household_members', { household_id: hA, user_id: B.id });
ok(r.status >= 400, 'A cannot add members directly (invites go through a server function)', `${r.status}`);
r = await rest(B, 'POST', 'household_members', { household_id: hA, user_id: B.id });
ok(r.status >= 400, 'B cannot join A\'s household', `${r.status}`);

// dogs
r = await rest(A, 'POST', 'dogs', { id: dA, household_id: hA, name: 'Alpha', weight_kg: 12.5 });
ok(r.status === 201, 'A adds a dog', JSON.stringify(r.json));
ok(r.json?.[0]?.updated_by === A.id && !!r.json?.[0]?.server_updated_at, 'server sets updated_by + server_updated_at', JSON.stringify(r.json?.[0]));
r = await rest(B, 'POST', 'dogs', { id: dB, household_id: hB, name: 'Bravo' });
ok(r.status === 201, 'B adds a dog', JSON.stringify(r.json));

r = await rest(B, 'GET', 'dogs?select=id');
ok(Array.isArray(r.json) && r.json.every((d) => d.id !== dA) && r.json.some((d) => d.id === dB), 'B sees only B\'s dogs', JSON.stringify(r.json));
r = await rest(B, 'GET', `households?id=eq.${hA}`);
ok(Array.isArray(r.json) && r.json.length === 0, 'B cannot see A\'s household', JSON.stringify(r.json));
r = await rest(B, 'POST', 'dogs', { id: randomUUID(), household_id: hA, name: 'Intruder' });
ok(r.status >= 400, 'B cannot add a dog to A\'s household', `${r.status}`);
r = await rest(B, 'PATCH', `dogs?id=eq.${dA}`, { name: 'Hacked' });
ok(Array.isArray(r.json) && r.json.length === 0, 'B cannot rename A\'s dog', JSON.stringify(r.json));
r = await rest(A, 'PATCH', `dogs?id=eq.${dA}`, { household_id: hB });
ok(r.status >= 400, 'A cannot move a dog into B\'s household', `${r.status}`);
r = await rest(A, 'DELETE', `dogs?id=eq.${dA}`);
const still = await rest(A, 'GET', `dogs?id=eq.${dA}&select=name`);
ok(still.json?.[0]?.name === 'Alpha', 'no hard delete from the app (soft delete only); A\'s dog unchanged', JSON.stringify(still.json));
r = await rest(A, 'PATCH', `dogs?id=eq.${dA}`, { deleted_at: new Date().toISOString() });
ok(r.status === 200 && !!r.json?.[0]?.deleted_at, 'soft delete works', JSON.stringify(r.json));
await rest(A, 'PATCH', `dogs?id=eq.${dA}`, { deleted_at: null });

// signed out
r = await rest(null, 'GET', 'dogs?select=id');
ok(r.status >= 400 || (Array.isArray(r.json) && r.json.length === 0), 'signed-out request sees no dogs', `${r.status} ${JSON.stringify(r.json)}`);
r = await rest(null, 'POST', 'households', { id: randomUUID() });
ok(r.status >= 400, 'signed-out request cannot create a household', `${r.status}`);

// checklist merge: union of slots, earliest time
const day = '2026-12-22';
const up = (done) => rest(A, 'POST', 'checklist_days?on_conflict=dog_id,day', { dog_id: dA, household_id: hA, day, done },
  'return=representation,resolution=merge-duplicates');
r = await up({ 'meal-0': '2026-12-22T08:05:00.000Z' });
ok(r.status === 201 || r.status === 200, 'checklist day saved', JSON.stringify(r.json));
r = await up({ 'meal-0': '2026-12-22T08:00:00.000Z', 'walk-0': '2026-12-22T09:00:00.000Z' });
const done = r.json?.[0]?.done ?? {};
ok(done['meal-0'] === '2026-12-22T08:00:00.000Z' && done['walk-0'] === '2026-12-22T09:00:00.000Z',
  'second phone\'s checks merge (union, earliest time)', JSON.stringify(done));
r = await up({});
ok(Object.keys(r.json?.[0]?.done ?? {}).length === 2, 'an empty upload does not erase checks', JSON.stringify(r.json?.[0]?.done));
r = await rest(B, 'GET', `checklist_days?dog_id=eq.${dA}`);
ok(Array.isArray(r.json) && r.json.length === 0, 'B cannot see A\'s checklist', JSON.stringify(r.json));

// entitlements are read-only
r = await rest(A, 'POST', 'entitlements', { household_id: hA, entitlement: 'premium', active: true });
ok(r.status >= 400, 'A cannot grant itself premium', `${r.status}`);

console.log(failed ? `\n${failed} check(s) FAILED` : '\nall checks passed');
console.log('Clean up: delete both test users in Authentication → Users (their data cascades).');
process.exit(failed ? 1 : 0);
