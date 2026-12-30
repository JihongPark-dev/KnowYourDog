import assert from 'node:assert/strict';
import { test } from 'node:test';

import quiz from '../lib/quiz/quiz.json';
import { QUIZ_IMAGES, quizImageUri } from '../lib/quiz/quizImages';

test('every quiz result breed has an image record', () => {
  for (const b of quiz.pool) {
    const img = QUIZ_IMAGES.images[b.id];
    assert.ok(img, `${b.id}: no image`);
    assert.match(img.url ?? '', new RegExp(`^content/images/quiz/${b.id}\\.[0-9a-f]{12}\\.webp$`));
    assert.equal(img.license, 'ai_illustration');
  }
  assert.equal(Object.keys(QUIZ_IMAGES.images).length, quiz.pool.length);
});

test('quiz image url needs the content base URL', () => {
  const id = quiz.pool[0].id;
  assert.equal(quizImageUri(id), undefined);
  assert.equal(quizImageUri(id, 'https://content.example.com'), `https://content.example.com/${QUIZ_IMAGES.images[id].url}`);
  assert.equal(quizImageUri('not_a_breed', 'https://content.example.com/'), undefined);
});
