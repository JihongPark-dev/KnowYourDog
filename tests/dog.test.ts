/// <reference types="node" />
import assert from 'node:assert/strict';
import { test } from 'node:test';

import type { BreedResult } from '../lib/breed/types';
import {
  ageInMonths,
  birthDateFromAge,
  breedFromScan,
  breedSummary,
  formatAge,
  manualBreed,
  suggestedLifeStage,
} from '../lib/dog';

const NOW = new Date(2026, 11, 20); // 2026-12-20

const scan: Extract<BreedResult, { kind: 'ok' }> = {
  kind: 'ok',
  engine: 'tflite-custom',
  dogConfidence: 0.9,
  shares: [
    { breed: { id: 'maltese_dog', name: 'Maltese', kind: 'breed' }, share: 0.5 },
    { breed: { id: 'toy_poodle', name: 'Toy Poodle', kind: 'breed' }, share: 0.3 },
    { breed: null, share: 0.2 },
  ],
};

test('breedFromScan keeps named breeds with shares and the other share', () => {
  const b = breedFromScan(scan, NOW);
  assert.equal(b.source, 'scan');
  assert.deepEqual(b.breeds, [
    { id: 'maltese_dog', name: 'Maltese', share: 0.5 },
    { id: 'toy_poodle', name: 'Toy Poodle', share: 0.3 },
  ]);
  assert.equal(b.otherShare, 0.2);
  assert.equal(b.engine, 'tflite-custom');
});

test('breedSummary wording', () => {
  assert.equal(breedSummary(breedFromScan(scan, NOW)), 'Maltese × Toy Poodle mix');
  assert.equal(
    breedSummary({ source: 'scan', breeds: [{ id: 'a', name: 'Beagle', share: 0.7 }], updatedAt: '' }),
    'Mostly Beagle',
  );
  assert.equal(breedSummary(manualBreed([{ id: 'a', name: 'Beagle' }], NOW)), 'Beagle');
  assert.equal(breedSummary(null), null);
});

test('manualBreed dedupes, caps at 3, and returns null when empty', () => {
  const b = manualBreed(
    [
      { id: 'a', name: 'A' },
      { id: 'a', name: 'A' },
      { id: 'b', name: 'B' },
      { id: 'c', name: 'C' },
      { id: 'd', name: 'D' },
    ],
    NOW,
  );
  assert.deepEqual(
    b?.breeds.map((x) => x.id),
    ['a', 'b', 'c'],
  );
  assert.equal(manualBreed([], NOW), null);
});

test('age round-trips through birthDateFromAge', () => {
  assert.equal(ageInMonths(birthDateFromAge(2, 3, NOW), NOW), 27);
  assert.equal(ageInMonths(birthDateFromAge(0, 5, NOW), NOW), 5);
  assert.equal(ageInMonths('2030-01-01', NOW), null); // future
  assert.equal(ageInMonths('not a date', NOW), null);
  assert.equal(birthDateFromAge(-1, 0, NOW), null);
});

test('formatAge', () => {
  assert.equal(formatAge(27), '2 yrs 3 mos');
  assert.equal(formatAge(12), '1 yr');
  assert.equal(formatAge(1), '1 mo');
  assert.equal(formatAge(0), 'Under 1 month');
  assert.equal(formatAge(null), null);
});

test('suggestedLifeStage from age and neutered status', () => {
  const at = (y: number, m: number, neutered?: boolean) =>
    suggestedLifeStage({ name: '', weightKg: null, birthDate: birthDateFromAge(y, m, NOW), neutered }, NOW);
  assert.equal(at(0, 2), 'puppy_young');
  assert.equal(at(0, 8), 'puppy_old');
  assert.equal(at(3, 0), 'adult_neutered');
  assert.equal(at(3, 0, false), 'adult_intact');
  assert.equal(at(9, 0), 'senior');
  assert.equal(suggestedLifeStage({ name: '', weightKg: null }, NOW), null);
});
