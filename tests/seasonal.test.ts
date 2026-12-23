/// <reference types="node" />
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { easter, itemsForDate, nearOccasion, occasionDate, type SeasonalItem } from '../lib/seasonal/seasonal';
import { SEASONAL } from '../lib/seasonal/seasonalData';

test('easter and thanksgiving dates', () => {
  assert.deepEqual(easter(2026), { month: 4, day: 5 });
  assert.deepEqual(easter(2027), { month: 3, day: 28 });
  assert.deepEqual(easter(2024), { month: 3, day: 31 });
  const tg = occasionDate('thanksgiving', 2026);
  assert.equal(tg.getMonth(), 10);
  assert.equal(tg.getDate(), 26);
  assert.equal(occasionDate('thanksgiving', 2027).getDate(), 25);
});

test('nearOccasion: two weeks before, the day after, and across the new year', () => {
  assert.ok(nearOccasion('halloween', new Date(2026, 9, 20)));
  assert.ok(nearOccasion('halloween', new Date(2026, 10, 1)));
  assert.ok(!nearOccasion('halloween', new Date(2026, 10, 3)));
  assert.ok(!nearOccasion('halloween', new Date(2026, 9, 10)));
  assert.ok(nearOccasion('new_year', new Date(2027, 0, 1)));
  assert.ok(nearOccasion('winter_holidays', new Date(2026, 11, 21)));
});

const item = (id: string, extra: Partial<SeasonalItem>): SeasonalItem => ({
  id, kind: 'do', category: 'heat', months: [6, 7, 8], title: id, why: 'x.', source: { title: 't', url: 'https://www.akc.org/x/' },
  ...extra,
});

test('itemsForDate: months, hemisphere shift, holidays, urgent first', () => {
  const items = [
    item('shade', {}),
    item('heatstroke', { kind: 'sign', urgent: true }),
    item('ice_melt', { category: 'cold', months: [12, 1, 2] }),
    item('candy', { category: 'holiday', occasion: 'halloween', months: [10] }),
  ];
  assert.deepEqual(itemsForDate(items, new Date(2026, 6, 10)).map((i) => i.id), ['heatstroke', 'shade']);
  assert.deepEqual(itemsForDate(items, new Date(2026, 6, 10), { hemisphere: 'south' }).map((i) => i.id), ['ice_melt']);
  assert.deepEqual(itemsForDate(items, new Date(2026, 9, 25)).map((i) => i.id), ['candy']);
  assert.deepEqual(itemsForDate(items, new Date(2026, 0, 10), { hemisphere: 'south' }).map((i) => i.id), ['heatstroke', 'shade']);
});

test('bundled seasonal data is well formed and covers every month', () => {
  assert.ok(SEASONAL.items.length >= 150, `only ${SEASONAL.items.length} items`);
  for (let m = 1; m <= 12; m++) {
    assert.ok(SEASONAL.items.some((i) => !i.occasion && i.months.includes(m)), `no items for month ${m}`);
  }
  for (const i of SEASONAL.items) {
    if (i.category === 'holiday') assert.ok(i.occasion, `${i.id}: holiday without occasion`);
    if (i.urgent) assert.equal(i.kind, 'sign');
  }
});
