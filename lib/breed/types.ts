import type { Energy, Size } from './breeds';

/** What the UI knows about a breed. Profile fields exist only for breeds we've written profiles for. */
export interface BreedInfo {
  id: string;
  name: string;
  kind: 'breed' | 'designer';
  /** For designer crosses: display names of the parent breeds. */
  parentNames?: string[];
  group?: string;
  size?: Size;
  energy?: Energy;
  blurb?: string;
  /** Other names clubs use (D-033 catalog), for search: "Alsatian", "Deutsch Drahthaar". */
  aka?: string[];
  /** The scan model learned this breed from few photos (D-035): shown only when the model is fairly sure. */
  limited?: boolean;
}

export interface BreedShare {
  /** null for the aggregated "Other breeds" slice. */
  breed: BreedInfo | null;
  /** 0..1, all shares in a result sum to 1. */
  share: number;
}

export type Engine = 'tflite-custom' | 'tflite-mobilenet-v1' | 'demo';

export type BreedResult =
  | {
      kind: 'ok';
      shares: BreedShare[];
      /** How strongly the model thinks the photo contains a dog at all (0..1). */
      dogConfidence: number;
      /** Which engine produced this result, shown in debug UI and stored with scans. */
      engine: Engine;
    }
  | { kind: 'no-dog'; dogConfidence: number; engine: Engine };

export interface BreedClassifier {
  readonly engine: Engine;
  classify(imageUri: string): Promise<BreedResult>;
}
