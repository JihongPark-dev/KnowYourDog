import { DemoBreedClassifier } from './demoClassifier';
import type { BreedClassifier } from './types';

export * from './types';
export { BREEDS } from './breeds';

let pending: Promise<BreedClassifier> | null = null;

/**
 * Returns the on-device TFLite classifier when the native module is present
 * (development/production builds), otherwise the demo classifier (Expo Go, web).
 */
export function getBreedClassifier(): Promise<BreedClassifier> {
  if (!pending) {
    pending = (async () => {
      try {
        const { loadTfliteClassifier } = require('./tfliteClassifier') as typeof import('./tfliteClassifier');
        return await loadTfliteClassifier();
      } catch (e) {
        console.warn('[breed] TFLite unavailable, using demo classifier:', e);
        return new DemoBreedClassifier();
      }
    })();
  }
  return pending;
}
