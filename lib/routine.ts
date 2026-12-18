export type TaskKind = 'meal' | 'walk' | 'play';

export interface Routine {
  meals: number;
  walks: number;
  play: number;
}

export const DEFAULT_ROUTINE: Routine = { meals: 2, walks: 2, play: 1 };

export interface TaskSlot {
  id: string; // e.g. "meal-0"
  kind: TaskKind;
  label: string;
}

const LABELS: Record<TaskKind, (i: number, n: number) => string> = {
  meal: (i, n) => (n === 2 ? ['Breakfast', 'Dinner'][i] : n === 3 ? ['Breakfast', 'Lunch', 'Dinner'][i] : `Meal ${i + 1}`),
  walk: (i, n) => (n === 2 ? ['Morning walk', 'Evening walk'][i] : `Walk ${i + 1}`),
  play: (i) => `Play session ${i + 1}`,
};

export function slotsFor(r: Routine): TaskSlot[] {
  const out: TaskSlot[] = [];
  (['meal', 'walk', 'play'] as const).forEach((kind) => {
    const n = kind === 'meal' ? r.meals : kind === 'walk' ? r.walks : r.play;
    for (let i = 0; i < n; i++) out.push({ id: `${kind}-${i}`, kind, label: LABELS[kind](i, n) });
  });
  return out;
}

/** Per-day completion: slot id → ISO timestamp when it was checked. */
export type DayLog = Record<string, string>;

export interface DogProfile {
  name: string;
  weightKg: number | null;
}

export const DEFAULT_DOG: DogProfile = { name: '', weightKg: null };
