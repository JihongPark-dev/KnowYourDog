import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import { APP_FORMATS, compareVersions, parseManifest, planUpdates } from '../lib/content/manifest';
import { sha256Hex } from '../lib/content/sha256';
import { ContentStore, dataKey, pick, STATE_KEY, type ContentIO, type FetchResult } from '../lib/content/store';

const sha = (s: string) => createHash('sha256').update(s, 'utf8').digest('hex');

test('sha256 matches node:crypto', () => {
  for (const s of ['', 'abc', 'é🐶 dog', 'x'.repeat(55), 'y'.repeat(56), 'z'.repeat(64), 'q'.repeat(1000)]) {
    assert.equal(sha256Hex(s), sha(s), JSON.stringify(s.slice(0, 10)));
  }
  const real = readFileSync(new URL('../assets/data/seasonal.json', import.meta.url), 'utf8');
  assert.equal(sha256Hex(real), sha(real));
});

test('compareVersions', () => {
  assert.ok(compareVersions('1.0.0', '1.0.1') < 0);
  assert.ok(compareVersions('1.10.0', '1.9.9') > 0);
  assert.equal(compareVersions('2.0.0', '2.0.0'), 0);
  assert.ok(compareVersions('garbage', '0.0.0') < 0);
});

function entry(name: string, body: string, extra: Record<string, unknown> = {}) {
  const h = sha(body);
  return { version: h.slice(0, 12), url: `content/${name}/${h.slice(0, 12)}.json`, sha256: h,
           bytes: Buffer.byteLength(body), format: 1, min_app: '1.0.0', ...extra };
}

test('parseManifest drops unsafe or malformed entries', () => {
  const good = entry('seasonal', '{"a":1}');
  const m = parseManifest({
    schema: 1, published_at: 'x',
    datasets: {
      seasonal: good,
      plants: { ...entry('plants', '{}'), url: 'https://evil.example/x.json' },
      dog_facts: { ...entry('dog_facts', '{}'), url: 'content/dog_facts/../../x.json' },
      breed_care: { ...entry('breed_care', '{}'), url: entry('seasonal', '{}').url }, // wrong folder
      recipes: { ...entry('recipes', '{}'), sha256: 'nothex' },
    },
  });
  assert.deepEqual(Object.keys(m.datasets), ['seasonal']);
  assert.throws(() => parseManifest({ schema: 2, datasets: {} }));
  assert.throws(() => parseManifest(null));
});

test('planUpdates: format, min_app, installed and bundled versions', () => {
  const formats = { a: { format: 1 }, b: { format: 1 }, c: { format: 2 }, d: { format: 1 }, e: { format: 1 } };
  const m = parseManifest({ schema: 1, datasets: {
    a: entry('a', 'A2'), b: entry('b', 'B'), c: entry('c', 'C'), d: entry('d', 'D', { min_app: '9.0.0' }),
    e: entry('e', 'E'), unknown: entry('unknown', 'U'),
  } });
  const plan = planUpdates(m, { a: { version: entry('a', 'A1').version }, b: { version: entry('b', 'B').version } },
    { appVersion: '1.0.0', formats, bundled: { e: entry('e', 'E').version } });
  // a changed; b same; c format 1 ≠ app's 2; d needs a newer app; e equals bundled; unknown not in this build
  assert.deepEqual(plan, ['a']);
  assert.ok(Object.keys(APP_FORMATS).includes('seasonal'));
});

class FakeIO implements ContentIO {
  kv = new Map<string, string>();
  files = new Map<string, FetchResult>();
  fetched: string[] = [];
  fail = new Set<string>();
  async fetch(url: string, etag?: string | null): Promise<FetchResult> {
    this.fetched.push(url);
    if (this.fail.has(url)) throw new Error('offline');
    const r = this.files.get(url);
    if (!r) return { status: 404 };
    if (etag && r.etag === etag) return { status: 304 };
    return r;
  }
  async read(k: string) { return this.kv.get(k) ?? null; }
  async write(k: string, v: string) { this.kv.set(k, v); }
  async remove(k: string) { this.kv.delete(k); }
}

const BASE = 'https://cdn.test/';
const T = 1_766_000_000_000;
const formats = { seasonal: { format: 1 }, plants: { format: 1 } };

function serve(io: FakeIO, datasets: Record<string, string>, etag: string, tamper: Record<string, string> = {}) {
  const ds: Record<string, unknown> = {};
  for (const [name, body] of Object.entries(datasets)) {
    const e = entry(name, body);
    ds[name] = e;
    io.files.set(BASE + e.url, { status: 200, body: tamper[name] ?? body });
  }
  io.files.set(BASE + 'manifest.json', { status: 200, etag, body: JSON.stringify({ schema: 1, published_at: 't', datasets: ds }) });
}

test('ContentStore: download, verify, switch, throttle, 304, fallback', async () => {
  const io = new FakeIO();
  const store = new ContentStore(io, { baseUrl: BASE, appVersion: '1.0.0', formats, minIntervalMs: 1000 });
  assert.deepEqual(await store.load(), {}); // nothing downloaded → bundled
  assert.equal(pick(await store.load(), 'seasonal', 'bundled'), 'bundled');

  serve(io, { seasonal: '{"v":1}', plants: '{"p":1}' }, 'E1', { plants: '{"p":"tampered"}' });
  let r = await store.refresh(T);
  assert.equal(r.status, 'updated');
  assert.deepEqual(r.updated, ['seasonal']);
  assert.match(r.errors[0], /^plants: size|^plants: sha256/);
  assert.deepEqual(await store.load(), { seasonal: { v: 1 } }); // tampered plants never installed

  assert.equal((await store.refresh(T + 500)).status, 'skipped'); // throttled

  // the failed dataset clears the etag, so the next check re-downloads the manifest and retries
  serve(io, { seasonal: '{"v":1}', plants: '{"p":1}' }, 'E1');
  r = await store.refresh(T + 2000);
  assert.deepEqual(r.updated, ['plants']);
  assert.equal((await store.refresh(T + 4000)).status, 'not_modified');

  // new version replaces old; old copy removed
  const oldKey = dataKey('seasonal', entry('seasonal', '{"v":1}').version);
  serve(io, { seasonal: '{"v":2}', plants: '{"p":1}' }, 'E2');
  r = await store.refresh(T + 6000);
  assert.deepEqual(r.updated, ['seasonal']);
  assert.equal(io.kv.has(oldKey), false);
  assert.deepEqual((await store.load()).seasonal, { v: 2 });

  // offline: keeps what it has
  io.fail.add(BASE + 'manifest.json');
  assert.equal((await store.refresh(T + 9000)).status, 'error');
  assert.deepEqual((await store.load()).seasonal, { v: 2 });
  io.fail.clear();

  // dataset dropped from the manifest → back to bundled
  serve(io, { seasonal: '{"v":2}' }, 'E3');
  r = await store.refresh(T + 12000);
  assert.deepEqual(r.removed, ['plants']);
  assert.deepEqual(Object.keys(await store.load()), ['seasonal']);
});

test('ContentStore: corrupt local copy and app update fall back to bundled', async () => {
  const io = new FakeIO();
  const store = new ContentStore(io, { baseUrl: BASE, appVersion: '1.0.0', formats, minIntervalMs: 0 });
  serve(io, { seasonal: '{"v":1}' }, 'E1');
  await store.refresh(T);
  const key = dataKey('seasonal', entry('seasonal', '{"v":1}').version);
  io.kv.set(key, '{"v":"edited"}');
  assert.deepEqual(await store.load(), {});

  io.kv.set(key, '{"v":1}');
  const updated = new ContentStore(io, { baseUrl: BASE, appVersion: '1.1.0', formats, minIntervalMs: 0 });
  assert.deepEqual(await updated.load(), {});
  assert.equal(io.kv.has(key), false);
  assert.equal(JSON.parse(io.kv.get(STATE_KEY)!).appVersion, '1.1.0');
});
