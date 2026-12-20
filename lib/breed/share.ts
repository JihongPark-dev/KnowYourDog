import type { BreedShare } from './types';

/**
 * Whole-number percentages that always add up to exactly 100 (largest-remainder method),
 * so the legend, breed cards and share card never show 34% + 33% + 32% = 99%.
 */
export function roundPercents(shares: readonly BreedShare[]): number[] {
  const raw = shares.map((s) => s.share * 100);
  const total = raw.reduce((a, b) => a + b, 0);
  if (total <= 0) return raw.map(() => 0);
  const scaled = raw.map((r) => (r / total) * 100);
  const floors = scaled.map(Math.floor);
  let left = 100 - floors.reduce((a, b) => a + b, 0);
  const byRemainder = scaled.map((v, i) => ({ i, rem: v - floors[i] })).sort((a, b) => b.rem - a.rem || a.i - b.i);
  for (const { i } of byRemainder) {
    if (left <= 0) break;
    floors[i] += 1;
    left -= 1;
  }
  return floors;
}

/**
 * Headline for the share card. Always "looks / resembles" wording (D-006): photo results are
 * visual resemblance, not ancestry.
 */
export function shareHeadline(shares: readonly BreedShare[], dogName?: string): string {
  const who = dogName?.trim() || 'My dog';
  const named = shares.filter((s) => s.breed);
  const top = named[0];
  if (!top?.breed) return `${who} is one of a kind`;
  if (top.share >= 0.6 || named.length === 1) return `${who} looks mostly ${top.breed.name}`;
  const second = named[1]?.breed;
  if (second) return `${who} looks like ${top.breed.name} meets ${second.name}`;
  return `${who} looks a bit ${top.breed.name}`;
}
