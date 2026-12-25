/// <reference types="node" />
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import { catalogInfos, foldName, mergeBreedLists, searchBreeds, type CatalogFile } from '../lib/breed/breedCatalog';
import type { BreedInfo } from '../lib/breed/types';

const catalog: CatalogFile = JSON.parse(readFileSync('assets/data/breed_catalog.json', 'utf8'));
const labels: { id: string }[] = JSON.parse(readFileSync('assets/models/breed_labels.json', 'utf8')).labels;
const facts: { breeds: Record<string, unknown> } = JSON.parse(readFileSync('assets/data/breed_facts.json', 'utf8'));

test('catalog: 400+ breeds, unique ids and names, designer parents exist', () => {
  assert.ok(catalog.breeds.length >= 400, String(catalog.breeds.length));
  const ids = new Set<string>();
  const names = new Set<string>();
  for (const b of catalog.breeds) {
    assert.ok(!ids.has(b.id), `duplicate id ${b.id}`);
    assert.ok(!names.has(foldName(b.name)), `duplicate name ${b.name}`);
    ids.add(b.id);
    names.add(foldName(b.name));
    for (const url of Object.values(b.clubs)) assert.match(url!, /^https:\/\//);
    if (b.kind === 'designer') assert.ok((b.parents?.length ?? 0) >= 2, b.id);
  }
  for (const b of catalog.breeds) for (const p of b.parents ?? []) assert.ok(ids.has(p), `${b.id}: parent ${p}`);
});

test('catalog covers every model class and every breed with facts', () => {
  const ids = new Set(catalog.breeds.map((b) => b.id));
  assert.deepEqual(labels.filter((l) => !ids.has(l.id)).map((l) => l.id), []);
  assert.deepEqual(Object.keys(facts.breeds).filter((id) => !ids.has(id)), []);
  for (const id of ['coton_de_tulear', 'german_spitz', 'boykin_spaniel', 'bolognese', 'sheepadoodle']) assert.ok(ids.has(id), id);
});

test('search: name first, then other names (native FCI names, accents ignored)', () => {
  const all = catalogInfos(catalog);
  assert.equal(searchBreeds(all, 'coton')[0].id, 'coton_de_tulear');
  assert.equal(searchBreeds(all, 'Lowchen')[0].id, 'lowchen');
  assert.ok(searchBreeds(all, 'drahthaar').some((b) => b.id === 'german_wirehaired_pointer'));
  assert.ok(searchBreeds(all, 'schäferhund').some((b) => b.id === 'german_shepherd'));
  const lab = searchBreeds(all, 'lab');
  assert.equal(lab[0].id, 'labrador_retriever');
  assert.equal(searchBreeds(all, '').length, all.length);
  assert.deepEqual(searchBreeds(all, 'zzzz'), []);
});

test('mergeBreedLists keeps the first name and fills in profile fields', () => {
  const a: BreedInfo[] = [{ id: 'akita', name: 'Japanese Akita Inu', kind: 'breed' }];
  const b: BreedInfo[] = [{ id: 'akita', name: 'Akita', kind: 'breed', size: 'large', blurb: 'x' }, { id: 'pug', name: 'Pug', kind: 'breed' }];
  const m = mergeBreedLists(a, b);
  assert.deepEqual(m.map((x) => x.id), ['akita', 'pug']);
  assert.equal(m[0].name, 'Japanese Akita Inu');
  assert.equal(m[0].size, 'large');
});
