import data from '../../assets/data/behavior_guide.json';
import type { BehaviorGuideFile } from './guide';

/** The bundled behavior guide (D-021). Regenerate with `python -m kyd_ml.behavior_guide build`; never edit by hand. */
export const BEHAVIOR_GUIDE = data as unknown as BehaviorGuideFile;
