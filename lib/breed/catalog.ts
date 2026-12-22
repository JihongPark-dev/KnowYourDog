import { CUSTOM_MODEL } from './customModel';
import { IMAGENET_BREEDS, infoFromLabels } from './postprocess';
import type { BreedInfo } from './types';

let cached: BreedInfo[] | null = null;

/**
 * Every breed the app knows: the 118 ImageNet breeds, plus the fine-tuned model's labels when one is installed
 * (392 classes incl. Coton de Tulear, Havanese and designer crosses). Sorted by name, unique by id.
 * Used by the manual breed picker and to look up profiles for a saved dog.
 */
export function allBreeds(): BreedInfo[] {
  if (cached) return cached;
  const byId = new Map<string, BreedInfo>();
  for (const b of IMAGENET_BREEDS) byId.set(b.id, b);
  if (CUSTOM_MODEL) for (const b of infoFromLabels(CUSTOM_MODEL.labels)) byId.set(b.id, { ...byId.get(b.id), ...b });
  cached = [...byId.values()].sort((a, b) => a.name.localeCompare(b.name));
  return cached;
}

export function breedInfo(id: string): BreedInfo | undefined {
  return allBreeds().find((b) => b.id === id);
}
