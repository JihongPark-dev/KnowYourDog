import data from '../../assets/data/dog_signals.json';
import type { DogSignalsFile } from './signals';

/** The bundled dog behaviour cards. Regenerate with `python -m kyd_ml.dog_signals build`; never edit by hand. */
export const DOG_SIGNALS = data as unknown as DogSignalsFile;
