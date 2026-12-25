import data from '../../assets/data/breed_catalog.json';
import type { CatalogFile } from './breedCatalog';

/** The bundled breed catalog (D-033). Regenerate with `python -m kyd_ml.breed_catalog build`; never edit by hand. */
export const BREED_CATALOG = data as unknown as CatalogFile;
