import data from '../../assets/data/seasonal.json';
import type { SeasonalFile } from './seasonal';

/** The bundled seasonal safety items (D-026). Regenerate with `python -m kyd_ml.seasonal build`; never edit by hand. */
export const SEASONAL = data as unknown as SeasonalFile;
