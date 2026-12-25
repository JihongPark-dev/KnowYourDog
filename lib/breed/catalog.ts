import { CUSTOM_MODEL } from './customModel';
import { IMAGENET_BREEDS, infoFromLabels } from './postprocess';
import { catalogInfos, mergeBreedLists } from './breedCatalog';
import { BREED_CATALOG } from './catalogData';
import type { BreedInfo } from './types';

let cached: BreedInfo[] | null = null;

/**
 * Every breed the app knows (D-033): the breed catalog (AKC, Royal Kennel Club, Canadian Kennel Club and FCI lists +
 * designer crosses), plus profiles of the 118 ImageNet breeds and the fine-tuned model's labels. The catalog name
 * wins. Sorted by name, unique by id. Used by the manual breed picker and to look up a saved dog's breeds.
 */
export function allBreeds(): BreedInfo[] {
  if (cached) return cached;
  cached = mergeBreedLists(
    catalogInfos(BREED_CATALOG),
    IMAGENET_BREEDS,
    CUSTOM_MODEL ? infoFromLabels(CUSTOM_MODEL.labels) : [],
  );
  return cached;
}

export function breedInfo(id: string): BreedInfo | undefined {
  return allBreeds().find((b) => b.id === id);
}
