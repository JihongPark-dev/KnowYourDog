/**
 * Daily calorie estimate using the standard veterinary formulas:
 *   RER (resting energy requirement) = 70 × (body weight kg)^0.75
 *   MER (maintenance energy requirement) = RER × life-stage/activity factor
 * Factors are typical textbook values; individual needs vary ±25%+.
 */

export type LifeStage =
  | 'puppy_young'
  | 'puppy_old'
  | 'adult_neutered'
  | 'adult_intact'
  | 'active'
  | 'senior'
  | 'weight_loss';

export const LIFE_STAGES: { id: LifeStage; label: string; factor: number }[] = [
  { id: 'puppy_young', label: 'Puppy (< 4 months)', factor: 3.0 },
  { id: 'puppy_old', label: 'Puppy (4–12 months)', factor: 2.0 },
  { id: 'adult_neutered', label: 'Adult, spayed/neutered', factor: 1.6 },
  { id: 'adult_intact', label: 'Adult, intact', factor: 1.8 },
  { id: 'active', label: 'Active / working', factor: 2.5 },
  { id: 'senior', label: 'Senior / less active', factor: 1.4 },
  { id: 'weight_loss', label: 'Weight loss', factor: 1.0 },
];

export function restingEnergy(weightKg: number): number {
  return 70 * Math.pow(weightKg, 0.75);
}

export function dailyCalories(weightKg: number, stage: LifeStage): number {
  const f = LIFE_STAGES.find((s) => s.id === stage)?.factor ?? 1.6;
  return Math.round(restingEnergy(weightKg) * f);
}

export const LB_PER_KG = 2.20462;
