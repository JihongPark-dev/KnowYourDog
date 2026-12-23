/// <reference types="node" />
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { normalize, searchPlants, statusLabel, type Plant } from '../lib/plants/plants';
import { PLANTS } from '../lib/plants/plantsData';

const plant = (id: string, name: string, dogs: Plant['dogs'], extra: Partial<Plant> = {}): Plant => ({
  id, name, dogs, other_names: [], scientific: '', family: '', also_toxic_to: [],
  url: `https://www.aspca.org/pet-care/aspca-poison-control/toxic-and-non-toxic-plants/${id}`, ...extra,
});

test('normalize strips accents and punctuation', () => {
  assert.equal(normalize('  Lily-of-the-Valley '), 'lily of the valley');
  assert.equal(normalize('Pothos (Golden)'), 'pothos golden');
});

test('searchPlants ranks exact > prefix > other names > scientific, toxic first on ties', () => {
  const plants = [
    plant('spider_plant', 'Spider Plant', 'non_toxic'),
    plant('sago_palm', 'Sago Palm', 'toxic', { other_names: ['Coontie Palm'], scientific: 'Cycas revoluta' }),
    plant('palm_lily', 'Palm Lily', 'toxic'),
    plant('areca_palm', 'Areca Palm', 'non_toxic', { other_names: ['Golden Palm'] }),
    plant('parlor_palm', 'Parlor Palm', 'non_toxic'),
  ];
  assert.deepEqual(searchPlants(plants, 'sago palm').map((p) => p.id), ['sago_palm']);
  assert.deepEqual(searchPlants(plants, 'coontie').map((p) => p.id), ['sago_palm']);
  assert.deepEqual(searchPlants(plants, 'cycas').map((p) => p.id), ['sago_palm']);
  // "palm": name prefix (Palm Lily) first, then word matches with toxic first
  assert.deepEqual(searchPlants(plants, 'palm').map((p) => p.id),
    ['palm_lily', 'sago_palm', 'areca_palm', 'parlor_palm']);
  assert.deepEqual(searchPlants(plants, '  '), []);
});

test('statusLabel mentions serious signs and cat-only toxicity', () => {
  assert.equal(statusLabel(plant('a', 'A', 'toxic', { serious: true })), 'Toxic to dogs: can be serious');
  assert.equal(statusLabel(plant('b', 'B', 'toxic')), 'Toxic to dogs');
  assert.equal(statusLabel(plant('c', 'C', 'non_toxic', { also_toxic_to: ['cats'] })),
    'Non-toxic to dogs (toxic to cats)');
});

test('bundled plants data is well formed and cites ASPCA', () => {
  assert.ok(PLANTS.plants.length >= 900, `only ${PLANTS.plants.length} plants`);
  const ids = new Set<string>();
  for (const p of PLANTS.plants) {
    assert.ok(!ids.has(p.id), `duplicate id ${p.id}`);
    ids.add(p.id);
    assert.match(p.url, /^https:\/\/www\.aspca\.org\//);
    assert.ok(p.dogs === 'toxic' || p.dogs === 'non_toxic');
    if (p.dogs === 'toxic') assert.equal(typeof p.serious, 'boolean');
    else assert.equal(p.signs, undefined);
  }
  assert.match(PLANTS.source.phone, /426-4435/);
});
