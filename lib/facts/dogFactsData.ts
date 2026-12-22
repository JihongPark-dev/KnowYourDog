import data from '../../assets/data/dog_facts.json';
import type { DogFactsFile } from './dailyFacts';

/** The bundled daily dog facts (D-020). Regenerate with `python -m kyd_ml.dog_facts build`; never edit by hand. */
export const DOG_FACTS = data as unknown as DogFactsFile;
