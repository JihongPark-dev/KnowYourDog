/**
 * "What dog would you be?" quiz (D-032): a just-for-fun match between a person's answers and breed trait levels.
 * No photo, nothing sent anywhere. Questions + result pool: ./quiz.json (hand-written). Breed traits come from
 * assets/data/breed_facts.json (sourced, reviewed). Pure (no React Native imports) so tests can use it.
 */

import type { FactsFile, Level } from '../breed/facts';

export type QuizTrait = 'energy' | 'trainability' | 'barking' | 'grooming' | 'shedding' | 'size';
export const QUIZ_TRAITS: QuizTrait[] = ['energy', 'trainability', 'barking', 'grooming', 'shedding', 'size'];

export interface QuizQuestion {
  id: string;
  trait: QuizTrait;
  text: string;
  answers: { text: string; value: 1 | 2 | 3 }[];
}

export interface QuizFile {
  version: number;
  disclaimer: string;
  weights: Record<QuizTrait, number>;
  questions: QuizQuestion[];
  pool: { id: string; name: string }[];
}

/** answer index (0-based) per question id. */
export type QuizAnswers = Record<string, number>;

export interface QuizResult {
  breedId: string;
  name: string;
  /** The next two closest breeds ("you're also a bit like..."). */
  alsoLike: { id: string; name: string }[];
}

const LEVEL: Record<Level, number> = { low: 1, moderate: 2, high: 3 };

/** 1 small / 2 medium / 3 large: average adult weight (< 10 kg, < 25 kg), else average height (< 35 cm, < 55 cm). */
export function sizeClass(facts: FactsFile, id: string): number | undefined {
  const f = facts.breeds[id]?.facts;
  const w = f?.weight_kg?.value;
  if (w) {
    const m = (w[0] + w[1]) / 2;
    return m < 10 ? 1 : m < 25 ? 2 : 3;
  }
  const h = f?.height_cm?.value;
  if (h) {
    const m = (h[0] + h[1]) / 2;
    return m < 35 ? 1 : m < 55 ? 2 : 3;
  }
  return undefined;
}

/** A breed's profile on the quiz traits, or undefined when any trait is missing. */
export function breedProfile(facts: FactsFile, id: string): Record<QuizTrait, number> | undefined {
  const f = facts.breeds[id]?.facts;
  if (!f) return undefined;
  const out = {} as Record<QuizTrait, number>;
  for (const t of QUIZ_TRAITS) {
    const v = t === 'size' ? sizeClass(facts, id) : f[t] ? LEVEL[f[t]!.value] : undefined;
    if (v === undefined) return undefined;
    out[t] = v;
  }
  return out;
}

/** FNV-1a hash: picks among equally close breeds so the same answers always give the same result. */
function hash(s: string): number {
  let x = 2166136261;
  for (let i = 0; i < s.length; i++) {
    x ^= s.charCodeAt(i);
    x = Math.imul(x, 16777619);
  }
  return x >>> 0;
}

/** The person's score per trait (the average when several questions share a trait). */
export function answerProfile(quiz: QuizFile, answers: QuizAnswers): Partial<Record<QuizTrait, number>> {
  const sum: Partial<Record<QuizTrait, number[]>> = {};
  for (const q of quiz.questions) {
    const a = q.answers[answers[q.id]];
    if (a) (sum[q.trait] ??= []).push(a.value);
  }
  const out: Partial<Record<QuizTrait, number>> = {};
  for (const [t, vs] of Object.entries(sum) as [QuizTrait, number[]][]) out[t] = vs.reduce((a, b) => a + b, 0) / vs.length;
  return out;
}

/**
 * Closest breed in the pool (weighted squared distance over the answered traits). Undefined until every
 * question has a valid answer.
 */
export function matchQuiz(quiz: QuizFile, facts: FactsFile, answers: QuizAnswers): QuizResult | undefined {
  if (!quiz.questions.every((q) => Number.isInteger(answers[q.id]) && q.answers[answers[q.id]])) return undefined;
  const me = answerProfile(quiz, answers);
  const scored = quiz.pool
    .map((b) => {
      const p = breedProfile(facts, b.id);
      if (!p) return undefined;
      let d = 0;
      for (const t of QUIZ_TRAITS) if (me[t] !== undefined) d += quiz.weights[t] * (p[t] - me[t]!) ** 2;
      return { ...b, d };
    })
    .filter((x): x is { id: string; name: string; d: number } => !!x)
    .sort((a, b) => a.d - b.d || (a.id < b.id ? -1 : 1));
  if (scored.length === 0) return undefined;
  const ties = scored.filter((s) => s.d === scored[0].d);
  const key = quiz.questions.map((q) => answers[q.id]).join('');
  const pick = ties[hash(key) % ties.length];
  const alsoLike = scored.filter((s) => s.id !== pick.id).slice(0, 2).map(({ id, name }) => ({ id, name }));
  return { breedId: pick.id, name: pick.name, alsoLike };
}
