import data from '../../assets/data/plants.json';
import type { PlantsFile } from './plants';

/** The bundled plant safety list (D-023). Regenerate with `python -m kyd_ml.plants build`; never edit by hand. */
export const PLANTS = data as unknown as PlantsFile;
