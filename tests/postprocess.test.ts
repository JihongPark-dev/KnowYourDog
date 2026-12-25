/// <reference types="node" />
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { BREEDS, DOG_CLASS_START } from '../lib/breed/breeds';
import { infoFromLabels, toBreedResult, toShares } from '../lib/breed/postprocess';

const idx = (id: string) => DOG_CLASS_START + BREEDS.findIndex((b) => b.id === id);
const vec = (entries: Record<number, number>) => {
  const v = new Float32Array(1001);
  for (const [i, p] of Object.entries(entries)) v[+i] = p;
  return v;
};

test('breed table has the 118 ImageNet dog classes', () => {
  assert.equal(BREEDS.length, 118);
  assert.equal(new Set(BREEDS.map((b) => b.id)).size, 118);
  assert.equal(BREEDS[0].id, 'chihuahua'); // label index 152
  assert.equal(BREEDS[117].id, 'xoloitzcuintli'); // label index 269
});

test('non-dog photo returns no-dog', () => {
  const r = toBreedResult(vec({ 500: 0.9, [idx('beagle')]: 0.05 }), 'demo');
  assert.equal(r.kind, 'no-dog');
});

test('mixed-looking dog: shares renormalized over dog classes and sum to 1', () => {
  const r = toBreedResult(
    vec({ [idx('labrador_retriever')]: 0.3, [idx('boxer')]: 0.2, [idx('beagle')]: 0.1, [idx('pug')]: 0.02, 500: 0.38 }),
    'demo',
  );
  assert.equal(r.kind, 'ok');
  if (r.kind !== 'ok') return;
  assert.equal(r.shares[0].breed?.id, 'labrador_retriever');
  assert.ok(Math.abs(r.shares[0].share - 0.3 / 0.62) < 1e-6);
  assert.equal(r.shares.at(-1)?.breed, null); // "Other" slice from the pug's 2/62
  const total = r.shares.reduce((s, x) => s + x.share, 0);
  assert.ok(Math.abs(total - 1) < 1e-6);
});

test('custom-model labels: profiles merged, designer parents resolved, shares sum to 1', () => {
  const breeds = infoFromLabels([
    { id: 'maltese', name: 'Maltese', kind: 'breed', parents: [] },
    { id: 'coton_de_tulear', name: 'Coton de Tulear', kind: 'breed', parents: [] },
    { id: 'maltipoo', name: 'Maltipoo', kind: 'designer', parents: ['maltese', 'toy_poodle'] },
  ]);
  assert.equal(breeds[0].blurb !== undefined, true); // Maltese has a written profile
  assert.equal(breeds[1].blurb, undefined); // Coton doesn't (yet)
  assert.deepEqual(breeds[2].parentNames, ['Maltese', 'Toy Poodle']);

  const shares = toShares([0.5, 0.3, 0.2], breeds);
  assert.deepEqual(shares.map((s) => s.breed?.id), ['maltese', 'coton_de_tulear', 'maltipoo']);
  assert.ok(Math.abs(shares.reduce((s, x) => s + x.share, 0) - 1) < 1e-6);
});

test('confident single breed folds tiny remainder into top slice', () => {
  const r = toBreedResult(vec({ [idx('golden_retriever')]: 0.95, [idx('pug')]: 0.01 }), 'demo');
  assert.equal(r.kind, 'ok');
  if (r.kind !== 'ok') return;
  assert.equal(r.shares.length, 1);
  assert.ok(Math.abs(r.shares[0].share - 1) < 1e-6);
});

test('limited-data breeds (D-035) are named only when the model is fairly sure', () => {
  const breeds = infoFromLabels([
    { id: 'beagle', name: 'Beagle', kind: 'breed', parents: [] },
    { id: 'halden_hound', name: 'Halden Hound', kind: 'breed', parents: [], train_images: 20, limited: true },
    { id: 'harrier', name: 'Harrier', kind: 'breed', parents: [] },
  ]);
  assert.equal(breeds[1].limited, true);
  // Unsure (15%): the rare hound goes into "Other" instead of getting its own slice.
  let shares = toShares([0.6, 0.15, 0.25], breeds);
  assert.deepEqual(shares.map((s) => s.breed?.id ?? null), ['beagle', 'harrier', null]);
  assert.ok(Math.abs(shares.reduce((s, x) => s + x.share, 0) - 1) < 1e-6);
  // Fairly sure (55%): it is named.
  shares = toShares([0.3, 0.55, 0.15], breeds);
  assert.equal(shares[0].breed?.id, 'halden_hound');
  // Top breed is an unsure limited one (22%): it isn't named; a confident breed leads instead.
  shares = toShares([0.2, 0.22, 0.19, 0.2, 0.19], [...breeds, breeds[0], breeds[2]]);
  assert.notEqual(shares[0].breed?.id, 'halden_hound');
  assert.ok(!shares.some((s) => s.breed?.id === 'halden_hound'));
});
