/**
 * Content manifest (D-022, docs/SYSTEM_DESIGN.md §1). Pure logic: parse, validate and plan updates.
 * The manifest is written by `python -m kyd_ml.publish`; dataset formats are shared via ./formats.json.
 */
import formatsJson from './formats.json';

export interface DatasetFormat {
  file: string;
  format: number;
  min_app: string;
}

/** Datasets this app build knows, with the format it can read. */
export const APP_FORMATS: Record<string, DatasetFormat> = formatsJson;

export interface ManifestEntry {
  version: string;
  url: string;
  sha256: string;
  bytes: number;
  format: number;
  min_app: string;
}

export interface Manifest {
  schema: 1;
  published_at: string;
  datasets: Record<string, ManifestEntry>;
}

const SEMVER = /^\d+\.\d+\.\d+$/;
const HEX64 = /^[0-9a-f]{64}$/;
/** Relative path under content/, no "..", no scheme: a manifest can't point the app at another host. */
const SAFE_URL = /^content\/[a-z][a-z0-9_]*\/[0-9a-f]{8,64}\.json$/;

/** Numeric compare of "1.2.3" versions: <0, 0, >0. Anything unparseable sorts lowest. */
export function compareVersions(a: string, b: string): number {
  const pa = SEMVER.test(a) ? a.split('.').map(Number) : [-1, -1, -1];
  const pb = SEMVER.test(b) ? b.split('.').map(Number) : [-1, -1, -1];
  for (let i = 0; i < 3; i++) if (pa[i] !== pb[i]) return pa[i] - pb[i];
  return 0;
}

/** Validate untrusted manifest JSON. Throws on a bad top level; drops individual bad entries. */
export function parseManifest(raw: unknown): Manifest {
  if (!raw || typeof raw !== 'object') throw new Error('manifest: not an object');
  const m = raw as Record<string, unknown>;
  if (m.schema !== 1) throw new Error(`manifest: unsupported schema ${String(m.schema)}`);
  if (!m.datasets || typeof m.datasets !== 'object') throw new Error('manifest: no datasets');
  const datasets: Record<string, ManifestEntry> = {};
  for (const [name, v] of Object.entries(m.datasets as Record<string, unknown>)) {
    const e = v as Partial<ManifestEntry> | null;
    if (
      e &&
      typeof e.version === 'string' &&
      typeof e.url === 'string' && SAFE_URL.test(e.url) && e.url.startsWith(`content/${name}/`) &&
      typeof e.sha256 === 'string' && HEX64.test(e.sha256) && e.sha256.startsWith(e.version) &&
      typeof e.bytes === 'number' && e.bytes >= 0 &&
      typeof e.format === 'number' &&
      typeof e.min_app === 'string' && SEMVER.test(e.min_app)
    ) {
      datasets[name] = {
        version: e.version, url: e.url, sha256: e.sha256, bytes: e.bytes, format: e.format, min_app: e.min_app,
      };
    }
  }
  return { schema: 1, published_at: String(m.published_at ?? ''), datasets };
}

/** Can this app build use the entry? Same format as the app was built with, and min_app ≤ app version. */
export function usable(name: string, e: Pick<ManifestEntry, 'format' | 'min_app'>, appVersion: string,
                       formats: Record<string, Pick<DatasetFormat, 'format'>> = APP_FORMATS): boolean {
  const f = formats[name];
  return !!f && f.format === e.format && compareVersions(e.min_app, appVersion) <= 0;
}

/**
 * Datasets to download: usable, and a version different from both the installed copy and the bundled copy
 * (when the bundled version is known).
 */
export function planUpdates(
  manifest: Manifest,
  installed: Record<string, { version: string }>,
  opts: { appVersion: string; formats?: Record<string, Pick<DatasetFormat, 'format'>>; bundled?: Record<string, string> },
): string[] {
  return Object.entries(manifest.datasets)
    .filter(([name, e]) => usable(name, e, opts.appVersion, opts.formats))
    .filter(([name, e]) => installed[name]?.version !== e.version)
    .filter(([name, e]) => !(installed[name] === undefined && opts.bundled?.[name] === e.version))
    .map(([name]) => name)
    .sort();
}
