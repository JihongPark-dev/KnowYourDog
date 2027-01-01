/// <reference types="node" />
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import { TRUSTED_FOOD_DOMAINS } from '../lib/data/foodSources';
import { canOpen, FEATURES } from '../lib/premium/plan';
import {
  isSafetySignal, searchSignals, SIGNAL_GROUPS, SIGNAL_MOODS, signalsFor, type DogSignal,
} from '../lib/signals/signals';
import { DOG_SIGNALS } from '../lib/signals/signalsData';

const sig = (id: string, moods: DogSignal['moods'], extra: Partial<DogSignal> = {}): DogSignal => ({
  id, group: 'habits', moods, behavior: id, meaning: 'Usually fine.', what_to_do: 'Enjoy it.',
  source: { title: 't', url: 'https://www.akc.org/x/' }, ...extra,
});

test('signalsFor filters by mood and group, most likely mood first', () => {
  const items = [sig('a', ['worried', 'happy']), sig('b', ['happy']), sig('c', ['happy'], { group: 'tail' })];
  assert.deepEqual(signalsFor(items, { mood: 'happy' }).map((s) => s.id), ['b', 'c', 'a']);
  assert.deepEqual(signalsFor(items, { mood: 'happy', group: 'tail' }).map((s) => s.id), ['c']);
  assert.equal(signalsFor(items).length, 3);
  assert.deepEqual(items.map((s) => s.id), ['a', 'b', 'c']); // input not reordered
});

test('searchSignals needs every word and ranks behaviour names first', () => {
  const items = [
    sig('a', ['happy'], { behavior: 'Yawns', meaning: 'Often tired. May also lick.' }),
    sig('b', ['happy'], { behavior: 'Licks your face' }),
  ];
  assert.deepEqual(searchSignals(items, 'LICK').map((s) => s.id), ['b', 'a']);
  assert.deepEqual(searchSignals(items, 'lick face').map((s) => s.id), ['b']);
  assert.deepEqual(searchSignals(items, '  '), []);
});

test('dog behaviours are free', () => {
  assert.equal(FEATURES.dog_signals, 'full');
  assert.ok(canOpen('free', 'dog_signals'));
});

test('every bundled behaviour card has the right shape and cites a trusted https page', () => {
  const read = (p: string) => Object.keys(JSON.parse(readFileSync(p, 'utf8')).domains);
  const domains = [
    ...read('ml/breed_facts/trusted_sources.json'), ...read('ml/behavior_guide/trusted_sources.json'),
    ...Object.keys(TRUSTED_FOOD_DOMAINS),
  ];
  assert.ok(DOG_SIGNALS.items.length >= 180, `only ${DOG_SIGNALS.items.length} cards`);
  const ids = new Set<string>();
  for (const s of DOG_SIGNALS.items) {
    assert.ok(!ids.has(s.id), `duplicate id ${s.id}`);
    ids.add(s.id);
    assert.ok(SIGNAL_GROUPS.includes(s.group), `${s.id}: group`);
    assert.ok(s.moods.length >= 1 && s.moods.every((m) => SIGNAL_MOODS.includes(m)), `${s.id}: moods`);
    assert.ok(s.behavior && s.meaning && s.what_to_do, `${s.id}: text`);
    if (s.moods.includes('see_vet')) assert.ok(s.vet_note, `${s.id}: vet note`);
    const url = new URL(s.source.url);
    assert.equal(url.protocol, 'https:');
    assert.ok(domains.some((d) => url.hostname === d || url.hostname.endsWith(`.${d}`)), `${s.id}: ${url.hostname}`);
  }
  assert.ok(DOG_SIGNALS.items.filter(isSafetySignal).length >= 20);
});
