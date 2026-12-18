import { BREEDS, DOG_CLASS_START } from './breeds';
import { toBreedResult } from './postprocess';
import type { BreedClassifier, BreedResult } from './types';

/**
 * Fallback used when the native TFLite module isn't available (Expo Go, web).
 * Produces a deterministic, clearly-labeled fake result so the UI can be developed.
 */
export class DemoBreedClassifier implements BreedClassifier {
  readonly engine = 'demo' as const;

  async classify(imageUri: string): Promise<BreedResult> {
    let seed = 0;
    for (let i = 0; i < imageUri.length; i++) seed = (seed * 31 + imageUri.charCodeAt(i)) >>> 0;
    const rand = () => {
      seed = (seed * 1664525 + 1013904223) >>> 0;
      return seed / 2 ** 32;
    };

    const probs = new Float32Array(1001);
    const weights = [0.45, 0.25, 0.12, 0.06];
    for (const w of weights) {
      const idx = DOG_CLASS_START + Math.floor(rand() * BREEDS.length);
      probs[idx] += w;
    }
    probs[DOG_CLASS_START + Math.floor(rand() * BREEDS.length)] += 0.04;
    await new Promise((r) => setTimeout(r, 400));
    return toBreedResult(probs, this.engine);
  }
}
