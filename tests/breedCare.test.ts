/// <reference types="node" />
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { careFor, CARE_TOPICS, mixCareTips, type BreedCareFile } from '../lib/care/breedCare';
import { BREED_CARE } from '../lib/care/breedCareData';

const file: BreedCareFile = {
  version: 1,
  source: { name: 'AKC', url: 'https://www.akc.org/dog-breeds/' },
  breeds: {
    'labrador-retriever': {
      name: 'Labrador Retriever', breed_id: 'labrador_retriever', url: 'https://www.akc.org/dog-breeds/labrador-retriever/',
      care: { exercise: ['Lab tip 1', 'Lab tip 2', 'Lab tip 3'] },
    },
    poodle: { name: 'Poodle', breed_id: 'standard_poodle', url: 'https://www.akc.org/dog-breeds/poodle/', care: { exercise: ['Poodle tip'] } },
    pug: { name: 'Pug', breed_id: 'pug', url: 'https://www.akc.org/dog-breeds/pug/', care: { exercise: ['Pug tip'] } },
  },
};

test('careFor finds a breed by taxonomy id or slug', () => {
  assert.equal(careFor(file, 'standard_poodle')?.name, 'Poodle');
  assert.equal(careFor(file, 'pug')?.name, 'Pug');
  assert.equal(careFor(file, 'nope'), undefined);
});

test('mixCareTips orders by share, caps per breed, drops small shares', () => {
  const tips = mixCareTips(file, [
    { breedId: 'standard_poodle', share: 0.3 },
    { breedId: 'labrador_retriever', share: 0.6 },
    { breedId: 'pug', share: 0.1 },
  ], 'exercise');
  assert.deepEqual(tips.map((t) => t.tip), ['Lab tip 1', 'Lab tip 2', 'Poodle tip']);
  assert.equal(tips[0].breed, 'Labrador Retriever');
});

test('bundled breed care data is well formed', () => {
  const breeds = Object.values(BREED_CARE.breeds);
  assert.ok(breeds.length >= 250, `only ${breeds.length} breeds`);
  for (const b of breeds) {
    // AKC page, or the Royal / Canadian Kennel Club page for breeds without one (trusted sources, D-011)
    assert.match(b.url, /^https:\/\/www\.(akc\.org\/dog-breeds|royalkennelclub\.com|ckc\.ca)\//);
    for (const [topic, tips] of Object.entries(b.care)) {
      assert.ok(CARE_TOPICS.includes(topic as never), `${b.name}: topic ${topic}`);
      for (const t of tips ?? []) assert.ok(t.length >= 30 && t.length <= 200, `${b.name}: tip length`);
    }
  }
});

test('designer crosses get care tips via their parents', async () => {
  const { BREED_FACTS } = await import('../lib/breed/factsData');
  const { mixCareTips: mc } = await import('../lib/care/breedCare');
  const { BREED_CARE } = await import('../lib/care/breedCareData');
  const tips = mc(BREED_CARE, [{ breedId: 'puggle', share: 1 }], 'grooming', { designers: BREED_FACTS.designers });
  assert.deepEqual([...new Set(tips.map((t) => t.breed))].sort(), ['Beagle', 'Pug']);
});
