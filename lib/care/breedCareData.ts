import data from '../../assets/data/breed_care.json';
import type { BreedCareFile } from './breedCare';

/** The bundled breed care tips (D-025). Regenerate with `python -m kyd_ml.breed_care build`; never edit by hand. */
export const BREED_CARE = data as unknown as BreedCareFile;
