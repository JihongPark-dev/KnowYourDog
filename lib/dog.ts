import type { BreedResult, Engine } from './breed/types';
import type { LifeStage } from './data/nutrition';

/**
 * The user's dog. Stored under KEYS.dog. All fields added after v1 are optional, so profiles saved by
 * older app versions ({ name, weightKg }) still load without a migration.
 * Free tier = one dog (D-009); multiple dogs will need a list-shaped key + migration.
 */
export interface DogProfile {
  name: string;
  weightKg: number | null;
  /** Local file in the app's document directory (copied, so the OS can't clear it). */
  photoUri?: string | null;
  /** YYYY-MM-DD. Often approximate: derived from an age the owner typed in. */
  birthDate?: string | null;
  sex?: 'female' | 'male' | null;
  neutered?: boolean | null;
  breed?: DogBreed | null;
}

export interface DogBreedEntry {
  /** Breed id from the taxonomy (`ml/kyd_ml/taxonomy.py`) / `lib/breed/breeds.ts`. */
  id: string;
  /** Display name at the time of saving, so the profile still reads well if a model changes. */
  name: string;
  /** 0..1 visual resemblance share (scan only). */
  share?: number;
}

export interface DogBreed {
  /** 'scan' = photo resemblance; 'manual' = what the owner told us (e.g. from papers or a DNA test). */
  source: 'scan' | 'manual';
  breeds: DogBreedEntry[];
  /** Scan only: the aggregated "Other breeds" share. */
  otherShare?: number;
  updatedAt: string;
  engine?: Engine;
}

export const DEFAULT_DOG: DogProfile = { name: '', weightKg: null };

export const MAX_MANUAL_BREEDS = 3;

export function breedFromScan(result: Extract<BreedResult, { kind: 'ok' }>, now = new Date()): DogBreed {
  const breeds: DogBreedEntry[] = [];
  let otherShare = 0;
  for (const s of result.shares) {
    if (s.breed) breeds.push({ id: s.breed.id, name: s.breed.name, share: s.share });
    else otherShare += s.share;
  }
  return { source: 'scan', breeds, otherShare: otherShare || undefined, updatedAt: now.toISOString(), engine: result.engine };
}

export function manualBreed(entries: { id: string; name: string }[], now = new Date()): DogBreed | null {
  const unique = entries.filter((e, i) => entries.findIndex((x) => x.id === e.id) === i).slice(0, MAX_MANUAL_BREEDS);
  if (!unique.length) return null;
  return { source: 'manual', breeds: unique.map(({ id, name }) => ({ id, name })), updatedAt: now.toISOString() };
}

/** One-line description, e.g. "Mostly Maltese", "Maltese × Toy Poodle mix", "Beagle". */
export function breedSummary(b: DogBreed | null | undefined): string | null {
  if (!b || !b.breeds.length) return null;
  const names = b.breeds.map((x) => x.name);
  if (b.source === 'scan') {
    const top = b.breeds[0];
    if ((top.share ?? 0) >= 0.6 || names.length === 1) return `Mostly ${top.name}`;
    return `${names.slice(0, 2).join(' × ')} mix`;
  }
  return names.length === 1 ? names[0] : `${names.join(' × ')} mix`;
}

// ---------- age ----------

function parseIsoDate(iso: string): Date | null {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso);
  if (!m) return null;
  const d = new Date(+m[1], +m[2] - 1, +m[3]);
  return Number.isNaN(d.getTime()) ? null : d;
}

function isoDate(d: Date): string {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

/** Whole months between birth date and now (null if unknown or in the future). */
export function ageInMonths(birthDate: string | null | undefined, now = new Date()): number | null {
  const b = birthDate ? parseIsoDate(birthDate) : null;
  if (!b) return null;
  let months = (now.getFullYear() - b.getFullYear()) * 12 + (now.getMonth() - b.getMonth());
  if (now.getDate() < b.getDate()) months -= 1;
  return months >= 0 ? months : null;
}

/** Approximate birth date from an age the owner typed in (years + months). */
export function birthDateFromAge(years: number, months: number, now = new Date()): string | null {
  const total = Math.round((years || 0) * 12 + (months || 0));
  if (!Number.isFinite(total) || total < 0 || total > 12 * 30) return null;
  const d = new Date(now.getFullYear(), now.getMonth() - total, Math.min(now.getDate(), 28));
  return isoDate(d);
}

export function formatAge(months: number | null): string | null {
  if (months == null) return null;
  if (months < 1) return 'Under 1 month';
  const y = Math.floor(months / 12);
  const m = months % 12;
  const ys = y ? `${y} yr${y > 1 ? 's' : ''}` : '';
  const ms = m ? `${m} mo${m > 1 ? 's' : ''}` : '';
  return [ys, ms].filter(Boolean).join(' ');
}

/** Life stage for the calorie estimate, from the profile. Null when we can't tell (age unknown). */
export function suggestedLifeStage(dog: DogProfile, now = new Date()): LifeStage | null {
  const months = ageInMonths(dog.birthDate, now);
  if (months == null) return null;
  if (months < 4) return 'puppy_young';
  if (months < 12) return 'puppy_old';
  if (months >= 8 * 12) return 'senior';
  return dog.neutered === false ? 'adult_intact' : 'adult_neutered';
}
