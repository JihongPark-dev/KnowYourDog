/// <reference types="node" />
import assert from 'node:assert/strict';
import { test } from 'node:test';

import type { TrainingTip } from '../lib/behavior/guide';
import type { FactsFile } from '../lib/breed/facts';
import { breedFunFactForDay, dayFraction, itemForDay, tipForDay } from '../lib/daily/daily';
import {
  FEATURES, NEVER_PAYWALLED, access, canOpen, canSave, scansLeftToday, type Feature,
} from '../lib/premium/plan';

test('safety and welfare info is never paywalled or dripped', () => {
  for (const f of NEVER_PAYWALLED) assert.equal(access('free', f), 'full', f);
  for (const f of ['food_safety', 'plant_safety', 'seasonal_safety', 'poison_control', 'scan_disclaimer'] as Feature[]) {
    assert.ok(NEVER_PAYWALLED.includes(f), f);
  }
});

test('premium gets everything; free gets daily items but cannot save', () => {
  for (const f of Object.keys(FEATURES) as Feature[]) assert.equal(access('premium', f), 'full');
  assert.equal(access('free', 'dog_fact'), 'daily');
  assert.ok(canOpen('free', 'training_tip'));
  assert.ok(!canOpen('free', 'content_library'));
  assert.ok(!canSave('free'));
  assert.ok(canSave('premium'));
});

test('free users get one scan per local day', () => {
  assert.equal(scansLeftToday('free', [], '2026-12-23'), 1);
  assert.equal(scansLeftToday('free', ['2026-12-22'], '2026-12-23'), 1);
  assert.equal(scansLeftToday('free', ['2026-12-23'], '2026-12-23'), 0);
  assert.equal(scansLeftToday('premium', ['2026-12-23', '2026-12-23'], '2026-12-23'), Infinity);
});

test('itemForDay: same item all day, next item tomorrow, empty list gives undefined', () => {
  const items = ['a', 'b', 'c'];
  const a = itemForDay(items, new Date(2026, 11, 23, 0, 1));
  assert.equal(itemForDay(items, new Date(2026, 11, 23, 23, 59)), a);
  const b = itemForDay(items, new Date(2026, 11, 24, 0, 1));
  assert.equal(items.indexOf(b!), (items.indexOf(a!) + 1) % 3);
  assert.equal(itemForDay([], new Date()), undefined);
});

test('tipForDay only picks tips for the dog\'s life stage', () => {
  const tip = (id: string, stages: TrainingTip['life_stages']): TrainingTip => ({
    id, goal: 'g', title: id, life_stages: stages, summary: '', steps: [], mistakes: [], source: { title: '', url: '' } as TrainingTip['source'],
  });
  const tips = [tip('p', ['puppy']), tip('s', ['senior']), tip('ps', ['puppy', 'senior'])];
  for (let d = 0; d < 10; d++) {
    const t = tipForDay(tips, new Date(2026, 0, 1 + d), { stage: 'senior' });
    assert.ok(t && t.life_stages.includes('senior'));
  }
});

test('breedFunFactForDay follows the mix, expands designer crosses, skips breeds without fun facts', () => {
  const ff = (n: number, p: string) => Array.from({ length: n }, (_, i) => ({ text: `${p}${i}`, src: ['x'] }));
  const file: FactsFile = {
    version: 1,
    breeds: {
      poodle: { fun_facts: ff(3, 'poodle'), reviewed_on: '' },
      labrador: { fun_facts: ff(2, 'lab'), reviewed_on: '' },
      pug: { reviewed_on: '' },
    },
    designers: { labradoodle: ['labrador', 'poodle'] },
  };
  const counts: Record<string, number> = {};
  for (let d = 0; d < 2000; d++) {
    const f = breedFunFactForDay(file, [{ id: 'poodle', share: 0.75 }, { id: 'pug', share: 0.25 }], new Date(2026, 0, 1 + d));
    counts[f!.breedId] = (counts[f!.breedId] ?? 0) + 1;
  }
  assert.deepEqual(Object.keys(counts), ['poodle']); // pug has no fun facts

  const seen = new Set<string>();
  for (let d = 0; d < 2000; d++) {
    seen.add(breedFunFactForDay(file, [{ id: 'labradoodle', share: 1 }], new Date(2026, 0, 1 + d))!.breedId);
  }
  assert.deepEqual([...seen].sort(), ['labrador', 'poodle']);
  assert.equal(breedFunFactForDay(file, [{ id: 'pug', share: 1 }], new Date()), undefined);

  const day = new Date(2026, 5, 1, 9);
  assert.deepEqual(
    breedFunFactForDay(file, [{ id: 'labradoodle', share: 1 }], day),
    breedFunFactForDay(file, [{ id: 'labradoodle', share: 1 }], new Date(2026, 5, 1, 22)),
  );
});

test('dayFraction stays in [0, 1) and is roughly uniform', () => {
  let low = 0;
  for (let d = 0; d < 10000; d++) {
    const x = dayFraction(d);
    assert.ok(x >= 0 && x < 1);
    if (x < 0.5) low++;
  }
  assert.ok(low > 4500 && low < 5500, String(low));
});
