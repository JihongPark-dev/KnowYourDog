/// <reference types="node" />
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import { TRUSTED_FOOD_DOMAINS } from '../lib/data/foodSources';
import { factForDay, localDayNumber, sourceSite, type DogFact } from '../lib/facts/dailyFacts';
import { DOG_FACTS } from '../lib/facts/dogFactsData';

const fact = (id: string): DogFact => ({
  id, topic: 'body', text: `${id}.`, source: { title: 't', url: 'https://www.akc.org/x/' },
});

test('factForDay walks the list one fact per local day and wraps around', () => {
  const facts = ['a', 'b', 'c'].map(fact);
  const d0 = new Date(2026, 11, 21, 8, 0);
  const d0late = new Date(2026, 11, 21, 23, 59);
  const d1 = new Date(2026, 11, 22, 0, 1);
  assert.equal(factForDay(facts, d0)?.id, factForDay(facts, d0late)?.id); // same day, same fact
  const i0 = facts.findIndex((f) => f.id === factForDay(facts, d0)?.id);
  assert.equal(factForDay(facts, d1)?.id, facts[(i0 + 1) % 3].id); // next day, next fact
  assert.equal(factForDay(facts, d0, 1)?.id, facts[(i0 + 1) % 3].id); // offset shifts the start
  assert.equal(factForDay(facts, d0, -4)?.id, facts[(i0 + 2) % 3].id); // negative offsets wrap
  assert.equal(factForDay([], d0), undefined);
});

test('localDayNumber ignores the time of day', () => {
  assert.equal(localDayNumber(new Date(2026, 0, 1, 0, 0)), localDayNumber(new Date(2026, 0, 1, 23, 59)));
  assert.equal(localDayNumber(new Date(2026, 0, 2)) - localDayNumber(new Date(2026, 0, 1)), 1);
});

test('sourceSite strips scheme and www', () => {
  assert.equal(sourceSite('https://www.akc.org/expert-advice/x/'), 'akc.org');
});

// The Python builder already enforces these; this re-checks the shipped JSON (D-020).
test('every bundled dog fact is short, unique and cites a trusted https page', () => {
  const breedDomains = Object.keys(
    JSON.parse(readFileSync('ml/breed_facts/trusted_sources.json', 'utf8')).domains as Record<string, string>,
  );
  const domains = new Set([...breedDomains, ...Object.keys(TRUSTED_FOOD_DOMAINS)]);
  const ids = new Set<string>();
  for (const f of DOG_FACTS.facts) {
    assert.ok(!ids.has(f.id), `duplicate id ${f.id}`);
    ids.add(f.id);
    assert.ok(f.text.length >= 40 && f.text.length <= 220, `${f.id}: text length`);
    const host = /^https:\/\/([^/?#]+)/i.exec(f.source.url)?.[1].toLowerCase() ?? '';
    assert.ok([...domains].some((d) => host === d || host.endsWith(`.${d}`)), `${f.id}: untrusted ${f.source.url}`);
    assert.ok(f.source.title.length > 0, `${f.id}: source title`);
  }
});
