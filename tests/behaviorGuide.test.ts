/// <reference types="node" />
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import { TRUSTED_FOOD_DOMAINS } from '../lib/data/foodSources';
import { dosForTopic, tipsFor, type DoItem, type TrainingTip } from '../lib/behavior/guide';
import { BEHAVIOR_GUIDE } from '../lib/behavior/guideData';

const src = { title: 't', url: 'https://www.akc.org/x/' };

test('dosForTopic filters by topic and puts "do" before "dont"', () => {
  const items: DoItem[] = [
    { id: 'a', kind: 'dont', topic: 'handling', title: 'Don’t grab', why: 'x.', source: src },
    { id: 'b', kind: 'do', topic: 'handling', title: 'Let it sniff', why: 'x.', source: src },
    { id: 'c', kind: 'do', topic: 'play_and_enrichment', title: 'Play', why: 'x.', source: src },
  ];
  assert.deepEqual(dosForTopic(items, 'handling').map((i) => i.id), ['b', 'a']);
});

test('tipsFor filters by goal and life stage', () => {
  const tip = (id: string, goal: string, life_stages: TrainingTip['life_stages']): TrainingTip => ({
    id, goal, title: id, life_stages, summary: '', steps: [], mistakes: [], source: src,
  });
  const tips = [tip('a', 'recall', ['puppy', 'adult']), tip('b', 'recall', ['senior']), tip('c', 'sit', ['puppy'])];
  assert.deepEqual(tipsFor(tips, { goal: 'recall' }).map((t) => t.id), ['a', 'b']);
  assert.deepEqual(tipsFor(tips, { stage: 'puppy' }).map((t) => t.id), ['a', 'c']);
  assert.equal(tipsFor(tips).length, 3);
});

// The Python builder already enforces these (incl. evidence + the D-021 reward-based rule); this re-checks the
// shipped JSON.
test('every bundled behavior item cites a trusted https page and has the right shape', () => {
  const breed = Object.keys(JSON.parse(readFileSync('ml/breed_facts/trusted_sources.json', 'utf8')).domains);
  const extra = Object.keys(JSON.parse(readFileSync('ml/behavior_guide/trusted_sources.json', 'utf8')).domains);
  const domains = [...breed, ...extra, ...Object.keys(TRUSTED_FOOD_DOMAINS)];
  const trusted = (url: string) => {
    const host = /^https:\/\/([^/?#]+)/i.exec(url)?.[1].toLowerCase() ?? '';
    return domains.some((d) => host === d || host.endsWith(`.${d}`));
  };
  const ids = new Set<string>();
  for (const i of BEHAVIOR_GUIDE.dos) {
    assert.ok(!ids.has(i.id), `duplicate id ${i.id}`);
    ids.add(i.id);
    assert.ok(i.kind === 'do' || i.kind === 'dont', `${i.id}: kind`);
    assert.ok(i.title.length >= 10 && i.title.length <= 80, `${i.id}: title`);
    assert.ok(trusted(i.source.url), `${i.id}: untrusted ${i.source.url}`);
  }
  for (const t of BEHAVIOR_GUIDE.training) {
    assert.ok(!ids.has(t.id), `duplicate id ${t.id}`);
    ids.add(t.id);
    assert.ok(t.steps.length >= 2 && t.steps.length <= 8, `${t.id}: steps`);
    assert.ok(t.life_stages.length > 0, `${t.id}: life stages`);
    assert.ok(trusted(t.source.url), `${t.id}: untrusted ${t.source.url}`);
  }
});
