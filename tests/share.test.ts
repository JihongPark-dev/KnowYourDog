/// <reference types="node" />
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { roundPercents, shareHeadline } from '../lib/breed/share';
import type { BreedShare } from '../lib/breed/types';

const breed = (name: string, share: number): BreedShare => ({
  breed: { id: name.toLowerCase().replace(/ /g, '_'), name, kind: 'breed' },
  share,
});
const other = (share: number): BreedShare => ({ breed: null, share });

test('roundPercents always sums to 100', () => {
  assert.deepEqual(roundPercents([breed('A', 1 / 3), breed('B', 1 / 3), breed('C', 1 / 3)]), [34, 33, 33]);
  assert.deepEqual(roundPercents([breed('A', 0.455), breed('B', 0.455), other(0.09)]), [46, 45, 9]);
  for (const shares of [
    [breed('A', 0.501), breed('B', 0.249), breed('C', 0.15), other(0.1)],
    [breed('A', 0.123), breed('B', 0.456), breed('C', 0.421)],
  ]) {
    assert.equal(
      roundPercents(shares).reduce((a, b) => a + b, 0),
      100,
    );
  }
});

test('roundPercents handles empty and zero input', () => {
  assert.deepEqual(roundPercents([]), []);
  assert.deepEqual(roundPercents([other(0)]), [0]);
});

test('shareHeadline uses resemblance wording and the dog name', () => {
  assert.equal(shareHeadline([breed('Maltese', 0.72), other(0.28)], 'Mochi'), 'Mochi looks mostly Maltese');
  assert.equal(
    shareHeadline([breed('Maltese', 0.45), breed('Toy Poodle', 0.35), other(0.2)], ' Mochi '),
    'Mochi looks like Maltese meets Toy Poodle',
  );
  assert.equal(shareHeadline([breed('Beagle', 0.4), other(0.6)], ''), 'My dog looks mostly Beagle');
  assert.equal(shareHeadline([other(1)]), 'My dog is one of a kind');
});
