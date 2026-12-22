import data from '../../assets/data/breed_facts.json';
import type { FactsFile } from './facts';

/** The bundled breed facts (D-011). Regenerate with `python -m kyd_ml.breed_facts build`; never edit by hand. */
export const BREED_FACTS = data as unknown as FactsFile;
