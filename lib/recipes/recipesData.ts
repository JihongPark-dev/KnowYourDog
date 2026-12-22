import data from '../../assets/data/recipes.json';
import type { RecipesFile } from './recipes';

/** The bundled recipes (D-016 starter set). Regenerate with `python -m kyd_ml.recipes build`; never edit by hand. */
export const RECIPES = data as unknown as RecipesFile;
