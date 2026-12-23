import data from '../../assets/data/breed_health.json';
import type { BreedHealthFile } from './breedHealth';

/** The bundled breed health watchlist (D-024). Regenerate with `python -m kyd_ml.breed_health build`; never edit by hand. */
export const BREED_HEALTH = data as unknown as BreedHealthFile;
