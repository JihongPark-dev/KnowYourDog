/// <reference types="node" />
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { healthFor, mixWatchlist, type BreedHealth, type BreedHealthFile } from '../lib/health/breedHealth';
import { BREED_HEALTH } from '../lib/health/breedHealthData';

const breed = (name: string, breed_id: string, keys: string[]): BreedHealth => ({
  name, breed_id, url: 'https://www.akc.org/dog-breeds/x/', club: '', club_url: '', health_statement: '',
  tests: [],
  conditions: keys.map((key) => ({ key, condition: key, area: 'other', note: `${name}: ${key}` })),
});

const file: BreedHealthFile = {
  version: 1,
  source: { name: 'AKC', url: 'https://www.akc.org/dog-breeds/' },
  breeds: {
    'labrador-retriever': breed('Labrador Retriever', 'labrador_retriever', ['hip_dysplasia', 'exercise_induced_collapse']),
    poodle: breed('Poodle', 'standard_poodle', ['hip_dysplasia', 'progressive_retinal_atrophy']),
    pug: breed('Pug', 'pug', ['brachycephalic_airway']),
  },
};

test('healthFor finds a breed by taxonomy id or AKC slug', () => {
  assert.equal(healthFor(file, 'standard_poodle')?.name, 'Poodle');
  assert.equal(healthFor(file, 'labrador-retriever')?.name, 'Labrador Retriever');
  assert.equal(healthFor(file, 'unknown'), undefined);
});

test('mixWatchlist merges shared conditions and ignores tiny shares', () => {
  const mix = mixWatchlist(file, [
    { breedId: 'labrador_retriever', share: 0.6 },
    { breedId: 'standard_poodle', share: 0.35 },
    { breedId: 'pug', share: 0.05 },
  ]);
  assert.deepEqual(mix.map((m) => m.key), ['hip_dysplasia', 'exercise_induced_collapse', 'progressive_retinal_atrophy']);
  assert.equal(mix[0].breeds.length, 2);
  assert.equal(mix[0].breeds[0].name, 'Labrador Retriever');
  assert.ok(Math.abs(mix[0].weight - 0.95) < 1e-9);
});

test('bundled breed health data is well formed', () => {
  const breeds = Object.values(BREED_HEALTH.breeds);
  assert.ok(breeds.length >= 250, `only ${breeds.length} breeds`);
  assert.ok(breeds.filter((b) => b.conditions.length).length >= 200, 'too few breeds with a watchlist');
  for (const b of breeds) {
    assert.match(b.url, /^https:\/\/www\.akc\.org\/dog-breeds\//);
    for (const t of b.tests) assert.ok(t.what.length > 0, `${b.name}: test ${t.name} unexplained`);
    const keys = new Set(b.conditions.map((c) => c.key));
    assert.equal(keys.size, b.conditions.length, `${b.name}: duplicate condition key`);
  }
  assert.ok(healthFor(BREED_HEALTH, 'labrador_retriever'), 'labrador_retriever should map');
});
