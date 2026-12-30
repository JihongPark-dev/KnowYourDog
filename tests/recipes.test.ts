/// <reference types="node" />
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { isTrustedFoodUrl } from '../lib/data/foodSources';
import { FOODS } from '../lib/data/foods';
import { recipeForPeriod, RECIPE_EVERY_DAYS } from '../lib/daily/daily';
import { imageCredit, imageUri, RECIPE_NOTE, treatPortion, type Recipe } from '../lib/recipes/recipes';
import { RECIPES } from '../lib/recipes/recipesData';

const LICENSES = ['own', 'ai_illustration', 'CC0-1.0', 'CC-BY-4.0', 'CC-BY-SA-4.0', 'Unsplash', 'Pexels'];

test('treatPortion keeps treats within 10% of daily calories (D-010)', () => {
  const bite = { kcal_per_unit: 8, yield: { count: 20, unit: 'bite' } };
  assert.deepEqual(treatPortion(bite, 800), { units: 10, unit: 'bite', kcalPerUnit: 8, budgetKcal: 80 });
  assert.equal(treatPortion(bite, 300).units, 3); // 30 kcal budget → 3 bites
  assert.equal(treatPortion({ kcal_per_unit: 50, yield: { count: 4, unit: 'cookie' } }, 300).units, 0);
  assert.equal(treatPortion(bite, 5000).units, 20); // never more than the batch makes
});

test('imageCredit shows attribution when the license needs it', () => {
  assert.equal(imageCredit({ license: 'own' }), null);
  assert.equal(imageCredit({ license: 'Unsplash', author: 'A B' }), 'Photo: A B on Unsplash');
  assert.equal(imageCredit({ license: 'CC-BY-4.0', author: 'A B' }), 'Photo: A B (CC BY 4.0)');
  assert.equal(imageCredit({ license: 'ai_illustration' }), 'Illustration (AI-generated)');
});

// The Python builder already enforces these; this re-checks the shipped JSON (D-015, D-016).
test('every bundled recipe is sourced, licensed and within the easy-recipe rules', () => {
  for (const r of RECIPES.recipes as Recipe[]) {
    assert.ok(r.sources.length > 0, `${r.id}: no sources`);
    for (const s of r.sources) assert.ok(isTrustedFoodUrl(s.url), `${r.id}: untrusted source ${s.url}`);
    assert.ok(LICENSES.includes(r.image.license), `${r.id}: image license`);
    assert.ok(r.image.file || r.image.url, `${r.id}: image file/url`);
    assert.ok(r.kcal_per_unit > 0 && r.kcal_total > 0, `${r.id}: calories`);
    assert.ok(r.active_minutes <= 20, `${r.id}: active time`);
    assert.ok(r.ingredients.length >= 1 && r.ingredients.length <= 6, `${r.id}: ingredient count`);
    for (const i of r.ingredients) {
      if (!i.food) continue; // water
      const f = FOODS.find((x) => x.name === i.food);
      assert.equal(f?.status, 'safe', `${r.id}: ${i.name} maps to ${i.food} (${f?.status ?? 'missing'}); safe foods only (D-010)`);
    }
  }
});

test('imageUri joins a downloaded image to the content base URL (D-036)', () => {
  const img = { url: 'content/images/recipes/pumpkin_bites.abc123def456.webp' };
  assert.equal(
    imageUri(img, 'https://cdn.example.com/kyd/'),
    'https://cdn.example.com/kyd/content/images/recipes/pumpkin_bites.abc123def456.webp',
  );
  assert.equal(imageUri(img, 'https://cdn.example.com/kyd'), 'https://cdn.example.com/kyd/' + img.url);
  assert.equal(imageUri(img), undefined); // no base URL yet: show no picture
  assert.equal(imageUri({ url: 'https://other.example.com/a.webp' }), 'https://other.example.com/a.webp');
  assert.equal(imageUri({}), undefined);
});

test('a recipe stays featured for the whole period, then changes (D-036)', () => {
  const recipes = [
    { id: 'a', life_stages: ['adult'] },
    { id: 'b', life_stages: ['puppy', 'adult'] },
    { id: 'c', life_stages: ['senior'] },
  ];
  const day = (n: number) => new Date(2027, 0, n, 12);
  const picks = Array.from({ length: 12 }, (_, i) => recipeForPeriod(recipes, day(i + 1))!.id);
  const changes = picks.filter((p, i) => i > 0 && p !== picks[i - 1]).length;
  assert.ok(changes >= 3 && changes <= 4, `changes every ${RECIPE_EVERY_DAYS} days: ${picks.join('')}`);
  const weekly = Array.from({ length: 14 }, (_, i) => recipeForPeriod(recipes, day(i + 1), { days: 7 })!.id);
  assert.ok(weekly.filter((p, i) => i > 0 && p !== weekly[i - 1]).length <= 2);
  for (let i = 1; i <= 10; i++) assert.notEqual(recipeForPeriod(recipes, day(i), { stage: 'puppy' })?.id, 'c');
  assert.equal(recipeForPeriod([], day(1)), undefined);
});

test('every recipe screen can show the "every dog is different" note (D-037)', () => {
  assert.match(RECIPE_NOTE, /allergic/);
  assert.match(RECIPE_NOTE, /vet/);
});
