import { BREEDS, DOG_CLASS_START } from './breeds';
import type { CustomModelLabel } from './customModelTypes';
import type { BreedInfo, BreedResult, BreedShare, Engine } from './types';

export const POSTPROCESS = {
  /** Below this summed probability across ImageNet dog classes we say "no dog found". */
  minDogConfidence: 0.2,
  /** Breeds below this share go into "Other". */
  minShare: 0.08,
  /** Max named slices on the donut (the "Other" slice is extra). */
  maxSlices: 4,
  /** Hide the "Other" slice if it is smaller than this. */
  minOtherShare: 0.02,
  /** A breed learned from few photos (D-035 "limited") needs at least this share to be named. */
  minLimitedShare: 0.25,
};

const PROFILE_BY_ID = new Map(BREEDS.map((b) => [b.id, b]));

/** The 118 ImageNet breeds as BreedInfo, in model-output order. */
export const IMAGENET_BREEDS: BreedInfo[] = BREEDS.map((b) => ({ ...b, kind: 'breed' }));

/** Turn a custom model's label list into BreedInfo, merging in profiles we have. */
export function infoFromLabels(labels: CustomModelLabel[]): BreedInfo[] {
  const nameById = new Map(labels.map((l) => [l.id, l.name]));
  return labels.map((l) => {
    const profile = PROFILE_BY_ID.get(l.id);
    return {
      ...profile,
      id: l.id,
      name: profile?.name ?? l.name,
      kind: l.kind,
      ...(l.limited ? { limited: true } : {}),
      parentNames: l.parents.length
        ? l.parents.map((p) => PROFILE_BY_ID.get(p)?.name ?? nameById.get(p) ?? p)
        : undefined,
    };
  });
}

/** Summed probability on ImageNet's dog classes (labels file with background at index 0). */
export function imagenetDogMass(probs: ArrayLike<number>): number {
  let s = 0;
  for (let i = 0; i < BREEDS.length; i++) s += probs[DOG_CLASS_START + i] ?? 0;
  return Math.min(1, s);
}

/**
 * Breed probabilities (one per entry in `breeds`) → donut slices.
 * Probabilities are renormalized, so they needn't sum to 1.
 *
 * NOTE: shares describe visual resemblance, not genetic ancestry. See docs/BREED_MODEL.md.
 */
export function toShares(probs: ArrayLike<number>, breeds: BreedInfo[]): BreedShare[] {
  let total = 0;
  for (let i = 0; i < breeds.length; i++) total += probs[i] ?? 0;
  if (total <= 0) return [];

  const ranked = breeds.map((breed, i) => ({ breed, share: (probs[i] ?? 0) / total })).sort((a, b) => b.share - a.share);

  const confident = (r: (typeof ranked)[number]) => !r.breed.limited || r.share >= POSTPROCESS.minLimitedShare;
  const shares: BreedShare[] = [];
  for (const r of ranked) {
    if (shares.length >= POSTPROCESS.maxSlices || r.share < POSTPROCESS.minShare) break;
    if (confident(r)) shares.push(r); // an unsure limited-data breed goes into "Other"
  }
  // Always show a top breed: the best one we're confident about, else simply the best.
  if (shares.length === 0) shares.push(ranked.find(confident) ?? ranked[0]);

  const other = 1 - shares.reduce((s, x) => s + x.share, 0);
  if (other >= POSTPROCESS.minOtherShare) shares.push({ breed: null, share: other });
  else shares[0] = { ...shares[0], share: shares[0].share + other }; // keep the donut at 100%
  return shares;
}

/** ImageNet-only path: the full 1001-way probability vector → result. */
export function toBreedResult(probs: ArrayLike<number>, engine: Engine): BreedResult {
  const dogMass = imagenetDogMass(probs);
  if (dogMass < POSTPROCESS.minDogConfidence) return { kind: 'no-dog', dogConfidence: dogMass, engine };
  const dogProbs = Array.from({ length: BREEDS.length }, (_, i) => probs[DOG_CLASS_START + i] ?? 0);
  return { kind: 'ok', shares: toShares(dogProbs, IMAGENET_BREEDS), dogConfidence: dogMass, engine };
}
