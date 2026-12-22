/// <reference types="node" />
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { isTrustedFoodUrl } from '../lib/data/foodSources';
import { FOODS } from '../lib/data/foods';

test('isTrustedFoodUrl: https + trusted domain or subdomain only', () => {
  assert.ok(isTrustedFoodUrl('https://www.aspca.org/pet-care/x'));
  assert.ok(isTrustedFoodUrl('https://vet.cornell.edu/x'));
  assert.ok(!isTrustedFoodUrl('http://www.aspca.org/x'));
  assert.ok(!isTrustedFoodUrl('https://aspca.org.evil.com/x'));
  assert.ok(!isTrustedFoodUrl('https://www.petmd.com/x'));
});

test('every food-safety item cites at least one trusted source (D-015)', () => {
  for (const f of FOODS) {
    assert.ok(f.sources.length > 0, `${f.name}: no source`);
    for (const s of f.sources) {
      assert.ok(isTrustedFoodUrl(s.url), `${f.name}: untrusted source ${s.url}`);
      assert.ok(s.site && s.title, `${f.name}: source needs site + title`);
    }
  }
});

test('food names are unique (they are list keys)', () => {
  assert.equal(new Set(FOODS.map((f) => f.name)).size, FOODS.length);
});
