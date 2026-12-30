import assert from 'node:assert/strict';
import { test } from 'node:test';

import { FOOD_IMAGES, foodImageUri } from '../lib/data/foodImages';
import { FOODS } from '../lib/data/foods';

test('every Food Guide item has an image record', () => {
  for (const f of FOODS) {
    const img = FOOD_IMAGES.images[f.name];
    assert.ok(img, `${f.name}: no image`);
    assert.match(img.url ?? '', /^content\/images\/food\/[a-z0-9_]+\.[0-9a-f]{12}\.webp$/);
    assert.equal(img.license, 'ai_illustration');
  }
  assert.equal(Object.keys(FOOD_IMAGES.images).length, FOODS.length);
});

test('food image url needs the content base URL', () => {
  const name = FOODS[0].name;
  assert.equal(foodImageUri(name), undefined);
  assert.equal(foodImageUri(name, 'https://content.example.com/'), `https://content.example.com/${FOOD_IMAGES.images[name].url}`);
  assert.equal(foodImageUri('Not a food', 'https://content.example.com/'), undefined);
});
