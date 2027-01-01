/**
 * Free vs premium (D-009, revised by D-029). One table says what each tier gets, so screens never decide this
 * on their own. Pure (no React Native imports) so tests can check the rules, e.g. safety is never paywalled.
 *
 * Access for the free tier:
 * - 'full':    everything, searchable (safety and welfare info is always here).
 * - 'daily':   today's item only (the daily drip); premium gets the whole library at once.
 * - 'featured': the current period's featured item only (recipes: one every RECIPE_EVERY_DAYS days, D-036).
 * - 'limited': usable with a quota (see FREE_SCANS_PER_DAY).
 * - 'locked':  premium only.
 * Premium always gets 'full'.
 */

export type Tier = 'free' | 'premium';
export type Access = 'full' | 'daily' | 'featured' | 'limited' | 'locked';

export const FEATURES = {
  // Safety + welfare: never paywalled, never dripped (D-009, D-021, D-029).
  food_safety: 'full',
  plant_safety: 'full',
  seasonal_safety: 'full',
  poison_control: 'full',
  scan_disclaimer: 'full',
  do_and_dont: 'full',
  health_watchlist_names: 'full',

  // Dog behaviours (owner, 2026-12-31: free; may be revisited). If this ever changes, the 'warning' and 'see_vet'
  // cards must stay free: they are safety info (see isSafetySignal in lib/signals/signals.ts).
  dog_signals: 'full',

  // Core free tools.
  daily_checklist: 'full',
  calorie_estimate: 'full',
  share_scan_card: 'full',
  breed_scan: 'limited',

  // Daily drip: free sees today's card; premium browses everything.
  dog_fact: 'daily',
  training_tip: 'daily',
  breed_fun_fact: 'daily',
  breed_care_tip: 'daily',
  recipe: 'featured',

  // Premium.
  saved_items: 'locked', // save any card (fact, tip, recipe, care tip) to the user's own lists, with notes
  content_library: 'locked', // browse / search every past and future daily item
  full_breed_profile: 'locked',
  breed_care_plan: 'locked',
  health_watchlist_plan: 'locked', // age-based check-ups, recommended tests, reminders
  training_programs: 'locked',
  meal_of_the_day: 'locked',
  treat_portions: 'locked',
  scan_history: 'locked',
  multiple_dogs: 'locked',
  health_log: 'locked',
  reminders: 'locked',
  vet_pdf: 'locked',
  adult_size_estimate: 'locked',
  family_sync: 'locked',
} as const satisfies Record<string, Access>;

export type Feature = keyof typeof FEATURES;

/** Must stay 'full' for free users. Checked by tests/premium.test.ts. */
export const NEVER_PAYWALLED: Feature[] = [
  'food_safety', 'plant_safety', 'seasonal_safety', 'poison_control', 'scan_disclaimer',
  'do_and_dont', 'health_watchlist_names',
];

export const FREE_SCANS_PER_DAY = 1;

export function access(tier: Tier, feature: Feature): Access {
  return tier === 'premium' ? 'full' : FEATURES[feature];
}

/** True when the feature can be opened at all (a 'daily' feature opens, but only on today's item). */
export function canOpen(tier: Tier, feature: Feature): boolean {
  return access(tier, feature) !== 'locked';
}

/** Saving cards to personal lists / notes is premium (D-029). Free users can still read today's card. */
export function canSave(tier: Tier): boolean {
  return canOpen(tier, 'saved_items');
}

/**
 * Scans left today. `scanDays` = local ISO dates (YYYY-MM-DD) of past scans; free users get
 * FREE_SCANS_PER_DAY per local day, premium is unlimited (Infinity).
 */
export function scansLeftToday(tier: Tier, scanDays: string[], todayIso: string): number {
  if (tier === 'premium') return Infinity;
  const used = scanDays.filter((d) => d === todayIso).length;
  return Math.max(0, FREE_SCANS_PER_DAY - used);
}
