/// <reference types="node" />
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import { citedSources, formatRange, lookupFacts, mixTraits, sourceName, type BreedFacts, type FactsFile } from '../lib/breed/facts';

const breed = (facts: Record<string, unknown>): BreedFacts => ({
  facts: Object.fromEntries(Object.entries(facts).map(([k, v]) => [k, { value: v, src: ['s'] }])) as BreedFacts['facts'],
  sources: { s: { title: 'FCI', url: 'https://www.fci.be/x' } },
  reviewed_on: '2026-12-20',
});

const FILE: FactsFile = {
  version: 1,
  breeds: {
    border_collie: breed({ energy: 'high', shedding: 'moderate', weight_kg: [14, 20] }),
    labrador_retriever: breed({ energy: 'high', shedding: 'high', weight_kg: [25, 36] }),
    maltese: breed({ energy: 'moderate', shedding: 'low', weight_kg: [3, 4] }),
    basset_hound: breed({ energy: 'low' }),
  },
  designers: { maltipoo: ['maltese', 'toy_poodle'], labradoodle: ['labrador_retriever', 'standard_poodle'] },
};

test('lookupFacts: own facts, designer via parents, or nothing', () => {
  assert.equal(lookupFacts(FILE, 'maltese')?.via, 'breed');
  const mp = lookupFacts(FILE, 'maltipoo');
  assert.equal(mp?.via, 'parents');
  assert.deepEqual(mp?.via === 'parents' && mp.parents.map((p) => p.id), ['maltese']);
  assert.equal(lookupFacts(FILE, 'toy_poodle'), null);
  assert.equal(lookupFacts(FILE, 'unknown'), null);
});

test('mixTraits: levels and ranges weighted by share', () => {
  const m = mixTraits(FILE, [
    { id: 'border_collie', share: 0.6 },
    { id: 'labrador_retriever', share: 0.4 },
  ]);
  assert.equal(m.levels.energy, 'high');
  assert.equal(m.levels.shedding, 'moderate'); // 2*0.6 + 3*0.4 = 2.4 → moderate
  assert.deepEqual(m.ranges.weight_kg, [18.4, 26.4]);
  assert.equal(m.coverage, 1);
});

test('mixTraits: unknown breeds lower coverage; traits average only over breeds that have them', () => {
  const m = mixTraits(FILE, [
    { id: 'basset_hound', share: 0.5 },
    { id: 'mystery', share: 0.5 },
  ]);
  assert.equal(m.levels.energy, 'low');
  assert.equal(m.levels.shedding, undefined);
  assert.equal(m.coverage, 0.5);
});

test('mixTraits: designer cross counts every parent, known or not', () => {
  const m = mixTraits(FILE, [{ id: 'maltipoo', share: 1 }]);
  assert.equal(m.levels.shedding, 'low'); // from Maltese only
  assert.equal(m.coverage, 0.5); // Toy Poodle has no facts yet
  assert.deepEqual(mixTraits(FILE, []), { levels: {}, ranges: {}, coverage: 0 });
});

// D-011 enforcement on the file that actually ships.
test('bundled breed_facts.json: every fact cites a trusted source', () => {
  const file = JSON.parse(readFileSync('assets/data/breed_facts.json', 'utf8')) as FactsFile;
  const trusted = Object.keys(JSON.parse(readFileSync('ml/breed_facts/trusted_sources.json', 'utf8')).domains);
  const isTrusted = (url: string) => {
    const u = new URL(url);
    return u.protocol === 'https:' && trusted.some((d) => u.hostname === d || u.hostname.endsWith('.' + d));
  };
  assert.equal(file.version, 1);
  for (const [id, b] of Object.entries(file.breeds)) {
    const sources = b.sources ?? {};
    for (const [key, s] of Object.entries(sources)) assert.ok(isTrusted(s.url), `${id}: source ${key} ${s.url} not trusted`);
    const cited = [
      ...Object.entries(b.facts ?? {}).map(([k, f]) => [k, f.src] as const),
      ...(b.health ?? []).map((h) => [`health ${h.condition}`, h.src] as const),
      ...(b.fun_facts ?? []).map((f, i) => [`fun fact ${i}`, f.src] as const),
    ];
    for (const [what, src] of cited) {
      assert.ok(src?.length, `${id}: ${what} has no source`);
      for (const k of src) assert.ok(sources[k], `${id}: ${what} cites unknown source ${k}`);
    }
  }
  for (const [id, parents] of Object.entries(file.designers)) assert.ok(parents.length >= 2, `${id}: needs parents`);
});

test('formatRange: imperial first, metric in brackets, single value reads "about"', () => {
  assert.equal(formatRange([3, 4], 'kg'), '7–9 lb (3–4 kg)');
  assert.equal(formatRange([20, 25], 'cm'), '8–10 in (20–25 cm)');
  assert.equal(formatRange([5, 5], 'kg'), 'about 11 lb (5 kg)');
  assert.equal(formatRange([35.5, 37], 'cm'), '14–15 in (35.5–37 cm)');
  assert.equal(formatRange([12, 15], 'years'), '12–15 years');
});

test('citedSources: only sources that a fact cites, with short names', () => {
  const b: BreedFacts = {
    facts: { origin: { value: 'Malta', src: ['fci'] } },
    fun_facts: [{ text: 'x', src: ['rkc'] }],
    sources: {
      fci: { title: 'FCI breed standard No. 65: Maltese', url: 'https://www.fci.be/x.pdf' },
      rkc: { title: 'RKC page', url: 'https://www.royalkennelclub.com/x/' },
      unused: { title: 'AKC', url: 'https://www.akc.org/x' },
    },
    reviewed_on: '2026-12-20',
  };
  assert.deepEqual(citedSources(b).map(sourceName), ['FCI', 'The Royal Kennel Club']);
});
