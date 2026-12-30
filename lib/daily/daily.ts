/**
 * Daily drip pickers (D-029): one item per local day for each content stream (training tip, breed fun fact,
 * care tip, ...). The same day always gives the same item; the item changes at local midnight.
 * Pure (no React Native imports) so tests can use it. Dog facts keep their own picker (lib/facts/dailyFacts.ts).
 */

import type { LifeStage, TrainingTip } from '../behavior/guide';
import type { FactsFile } from '../breed/facts';
import { localDayNumber } from '../facts/dailyFacts';

export { localDayNumber };

function mod(a: number, n: number): number {
  return ((a % n) + n) % n;
}

/**
 * Today's item. `offset` (e.g. a per-install random number) spreads users over the list so not everyone sees
 * the same item on the same day. Undefined for an empty list.
 */
export function itemForDay<T>(items: readonly T[], date: Date, offset = 0): T | undefined {
  if (items.length === 0) return undefined;
  return items[mod(localDayNumber(date) + offset, items.length)];
}

/** Today's training tip for the dog's life stage (any stage when unknown). */
export function tipForDay(tips: TrainingTip[], date: Date, opts: { stage?: LifeStage; offset?: number } = {}) {
  const pool = opts.stage ? tips.filter((t) => t.life_stages.includes(opts.stage!)) : tips;
  return itemForDay(pool, date, opts.offset ?? 0);
}

/**
 * The featured item for a period of `days` local days (D-036: a recipe card every few days). Every day in the same
 * period gives the same item; periods are counted from the local-day epoch, so they don't depend on install date.
 */
export function itemForPeriod<T>(items: readonly T[], date: Date, days: number, offset = 0): T | undefined {
  if (items.length === 0) return undefined;
  const period = Math.floor(localDayNumber(date) / Math.max(1, Math.floor(days)));
  return items[mod(period + offset, items.length)];
}

/** Days between featured recipes (D-036); the owner may switch this to 7 (weekly). */
export const RECIPE_EVERY_DAYS = 3;

/** The featured recipe for this period, for the dog's life stage when known (recipes for any stage otherwise). */
export function recipeForPeriod<R extends { life_stages: readonly string[] }>(
  recipes: readonly R[],
  date: Date,
  opts: { stage?: string; days?: number; offset?: number } = {},
): R | undefined {
  const pool = opts.stage ? recipes.filter((r) => r.life_stages.includes(opts.stage!)) : recipes;
  return itemForPeriod(pool, date, opts.days ?? RECIPE_EVERY_DAYS, opts.offset ?? 0);
}

/** Deterministic number in [0, 1) for a day (integer hash), so the breed choice looks random but is stable. */
export function dayFraction(day: number): number {
  let x = (day | 0) ^ 0x9e3779b9;
  x = Math.imul(x ^ (x >>> 16), 0x85ebca6b);
  x = Math.imul(x ^ (x >>> 13), 0xc2b2ae35);
  x ^= x >>> 16;
  return (x >>> 0) / 4294967296;
}

export interface DailyBreedFact {
  breedId: string;
  text: string;
  src: string[];
}

/**
 * Today's breed fun fact for a dog's breed mix: picks a breed weighted by its share (designer crosses count as
 * their parents, split evenly), then walks that breed's fun facts one per day. Breeds without fun facts are skipped.
 */
export function breedFunFactForDay(
  file: FactsFile,
  shares: { id: string; share: number }[],
  date: Date,
  offset = 0,
): DailyBreedFact | undefined {
  const weights = new Map<string, number>();
  const add = (id: string, w: number) => {
    if ((file.breeds[id]?.fun_facts?.length ?? 0) > 0) weights.set(id, (weights.get(id) ?? 0) + w);
  };
  for (const { id, share } of shares) {
    if (!(share > 0)) continue;
    const parents = file.breeds[id] ? undefined : file.designers[id];
    if (parents?.length) parents.forEach((p) => add(p, share / parents.length));
    else add(id, share);
  }
  const total = [...weights.values()].reduce((a, b) => a + b, 0);
  if (total <= 0) return undefined;

  const day = localDayNumber(date) + offset;
  let r = dayFraction(day) * total;
  let breedId = '';
  for (const [id, w] of [...weights].sort(([a], [b]) => (a < b ? -1 : 1))) {
    breedId = id;
    r -= w;
    if (r < 0) break;
  }
  const facts = file.breeds[breedId].fun_facts!;
  const f = facts[mod(day, facts.length)];
  return { breedId, text: f.text, src: f.src };
}
