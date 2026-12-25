/// <reference types="node" />
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import type { FactsFile } from '../lib/breed/facts';
import { QUIZ_TRAITS, breedProfile, matchQuiz, type QuizAnswers, type QuizFile } from '../lib/quiz/dogQuiz';

const quiz: QuizFile = JSON.parse(readFileSync('lib/quiz/quiz.json', 'utf8'));
const facts: FactsFile = JSON.parse(readFileSync('assets/data/breed_facts.json', 'utf8'));

/** Every possible set of answers. */
function* allAnswers(): Generator<QuizAnswers> {
  const qs = quiz.questions;
  const idx = qs.map(() => 0);
  while (true) {
    yield Object.fromEntries(qs.map((q, i) => [q.id, idx[i]]));
    let i = 0;
    while (i < qs.length && ++idx[i] === qs[i].answers.length) idx[i++] = 0;
    if (i === qs.length) return;
  }
}

test('quiz file: valid questions, every trait asked, weights for each trait', () => {
  const ids = new Set<string>();
  for (const q of quiz.questions) {
    assert.ok(!ids.has(q.id), `duplicate question ${q.id}`);
    ids.add(q.id);
    assert.ok(QUIZ_TRAITS.includes(q.trait), q.id);
    assert.ok(q.answers.length >= 2, q.id);
    for (const a of q.answers) assert.ok([1, 2, 3].includes(a.value), q.id);
  }
  for (const t of QUIZ_TRAITS) {
    assert.ok(quiz.questions.some((q) => q.trait === t), `no question for ${t}`);
    assert.ok(quiz.weights[t] > 0, `weight ${t}`);
  }
});

test('quiz wording stays "just for fun" (D-032): no science, DNA or personality-test claims', () => {
  const text = JSON.stringify({ q: quiz.questions, d: quiz.disclaimer }).toLowerCase();
  for (const bad of ['dna', 'scientific', 'proven', 'accurate', 'genetic']) assert.ok(!text.includes(bad), bad);
  assert.match(quiz.disclaimer.toLowerCase(), /just for fun/);
});

test('every pool breed has a complete, distinct profile from the breed facts', () => {
  const seen = new Map<string, string>();
  for (const b of quiz.pool) {
    assert.ok(b.name.trim(), b.id);
    const p = breedProfile(facts, b.id);
    assert.ok(p, `${b.id}: missing a trait in breed_facts.json`);
    const key = QUIZ_TRAITS.map((t) => p![t]).join('');
    assert.ok(!seen.has(key), `${b.id} has the same profile as ${seen.get(key)}`);
    seen.set(key, b.id);
  }
  assert.ok(quiz.pool.length >= 40 && quiz.pool.length <= 60, String(quiz.pool.length));
});

test('every pool breed is a possible result, and the same answers always give the same result', () => {
  const hits = new Map<string, number>();
  for (const a of allAnswers()) {
    const r = matchQuiz(quiz, facts, a);
    assert.ok(r);
    assert.equal(r.alsoLike.length, 2);
    assert.ok(!r.alsoLike.some((x) => x.id === r.breedId));
    hits.set(r.breedId, (hits.get(r.breedId) ?? 0) + 1);
  }
  const unreached = quiz.pool.filter((b) => !hits.has(b.id)).map((b) => b.id);
  assert.deepEqual(unreached, []);
  const a = Object.fromEntries(quiz.questions.map((q) => [q.id, 2]));
  assert.deepEqual(matchQuiz(quiz, facts, a), matchQuiz(quiz, facts, { ...a }));
});

test('answers steer the result: all-low vs all-high give different, sensible breeds', () => {
  const low = matchQuiz(quiz, facts, Object.fromEntries(quiz.questions.map((q) => [q.id, 0])))!;
  const high = matchQuiz(quiz, facts, Object.fromEntries(quiz.questions.map((q) => [q.id, q.answers.length - 1])))!;
  assert.notEqual(low.breedId, high.breedId);
  assert.ok(breedProfile(facts, low.breedId)!.energy <= 2);
  assert.equal(breedProfile(facts, high.breedId)!.energy, 3);
});

test('no result until every question is answered with a valid choice', () => {
  const a: QuizAnswers = Object.fromEntries(quiz.questions.map((q) => [q.id, 0]));
  delete a[quiz.questions[0].id];
  assert.equal(matchQuiz(quiz, facts, a), undefined);
  assert.equal(matchQuiz(quiz, facts, { ...a, [quiz.questions[0].id]: 9 }), undefined);
});
