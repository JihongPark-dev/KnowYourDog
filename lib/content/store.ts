/**
 * Over-the-air content (D-022). Pure: storage and network come in through `ContentIO`, so this runs in Node tests;
 * the app wires it to expo-file-system / fetch in P1.
 *
 * - The bundled assets/data/*.json are the baseline: first launch and offline always work.
 * - `refresh()` checks the manifest (at most every `minIntervalMs`, with If-None-Match), downloads changed
 *   datasets, checks sha256 + JSON, writes the new copy, then switches the installed pointer. Any failure leaves
 *   the previous copy in use.
 * - `load()` returns downloaded datasets that this build can read; `pick()` falls back to the bundled copy.
 * - After an app update, downloaded copies are dropped (the new build's bundled data is at least as new) and the
 *   next refresh fetches whatever is newer.
 */
import { APP_FORMATS, type DatasetFormat, parseManifest, planUpdates, usable } from './manifest';
import { sha256Hex, utf8Bytes } from './sha256';

export interface FetchResult {
  status: number;
  body?: string;
  etag?: string | null;
}

export interface ContentIO {
  fetch(url: string, etag?: string | null): Promise<FetchResult>;
  read(key: string): Promise<string | null>;
  write(key: string, value: string): Promise<void>;
  remove(key: string): Promise<void>;
}

export interface ContentConfig {
  /** Base URL that holds manifest.json and content/…, ending in "/". */
  baseUrl: string;
  appVersion: string;
  formats?: Record<string, Pick<DatasetFormat, 'format'>>;
  /** Versions of the bundled copies, when known, so an unchanged dataset isn't downloaded. */
  bundled?: Record<string, string>;
  minIntervalMs?: number;
}

export interface InstalledEntry {
  version: string;
  sha256: string;
  format: number;
  min_app: string;
}

export interface ContentState {
  appVersion: string;
  etag: string | null;
  checkedAt: number;
  installed: Record<string, InstalledEntry>;
}

export interface RefreshResult {
  status: 'skipped' | 'not_modified' | 'updated' | 'error';
  updated: string[];
  removed: string[];
  errors: string[];
}

export const STATE_KEY = 'kyd.content.v1.state';
export const dataKey = (name: string, version: string) => `kyd.content.v1.data.${name}.${version}`;
const SIX_HOURS = 6 * 60 * 60 * 1000;

export class ContentStore {
  constructor(private io: ContentIO, private cfg: ContentConfig) {}

  private get formats() {
    return this.cfg.formats ?? APP_FORMATS;
  }

  async state(): Promise<ContentState> {
    const empty: ContentState = { appVersion: this.cfg.appVersion, etag: null, checkedAt: 0, installed: {} };
    let s: ContentState | null = null;
    try {
      const raw = await this.io.read(STATE_KEY);
      s = raw ? (JSON.parse(raw) as ContentState) : null;
    } catch {
      s = null;
    }
    if (!s || typeof s !== 'object' || !s.installed) return empty;
    if (s.appVersion !== this.cfg.appVersion) {
      // New build: its bundled data is the new baseline. Drop downloads; the next refresh fetches anything newer.
      for (const [name, e] of Object.entries(s.installed)) await this.io.remove(dataKey(name, e.version));
      await this.io.write(STATE_KEY, JSON.stringify(empty));
      return empty;
    }
    return s;
  }

  async refresh(now: number, opts: { force?: boolean } = {}): Promise<RefreshResult> {
    const res: RefreshResult = { status: 'updated', updated: [], removed: [], errors: [] };
    const st = await this.state();
    if (!opts.force && st.checkedAt > 0 && now - st.checkedAt < (this.cfg.minIntervalMs ?? SIX_HOURS)) return { ...res, status: 'skipped' };

    let mres: FetchResult;
    try {
      mres = await this.io.fetch(`${this.cfg.baseUrl}manifest.json`, st.etag);
    } catch (e) {
      return { ...res, status: 'error', errors: [`manifest: ${String(e)}`] };
    }
    if (mres.status === 304) {
      await this.save({ ...st, checkedAt: now });
      return { ...res, status: 'not_modified' };
    }
    if (mres.status !== 200 || mres.body == null) {
      return { ...res, status: 'error', errors: [`manifest: HTTP ${mres.status}`] };
    }
    let manifest;
    try {
      manifest = parseManifest(JSON.parse(mres.body));
    } catch (e) {
      return { ...res, status: 'error', errors: [String(e)] };
    }

    const installed = { ...st.installed };
    for (const name of planUpdates(manifest, installed, {
      appVersion: this.cfg.appVersion, formats: this.formats, bundled: this.cfg.bundled,
    })) {
      const e = manifest.datasets[name];
      try {
        const r = await this.io.fetch(this.cfg.baseUrl + e.url);
        if (r.status !== 200 || r.body == null) throw new Error(`HTTP ${r.status}`);
        const bytes = utf8Bytes(r.body);
        if (bytes.length !== e.bytes) throw new Error(`size ${bytes.length} ≠ ${e.bytes}`);
        if (sha256Hex(bytes) !== e.sha256) throw new Error('sha256 mismatch');
        JSON.parse(r.body);
        await this.io.write(dataKey(name, e.version), r.body);
        const old = installed[name];
        installed[name] = { version: e.version, sha256: e.sha256, format: e.format, min_app: e.min_app };
        await this.save({ ...st, installed }); // switch only after the new copy is written
        if (old && old.version !== e.version) await this.io.remove(dataKey(name, old.version));
        res.updated.push(name);
      } catch (err) {
        res.errors.push(`${name}: ${err instanceof Error ? err.message : String(err)}`);
      }
    }
    // A dataset dropped from the manifest (or no longer readable) goes back to the bundled copy.
    for (const [name, old] of Object.entries(installed)) {
      const e = manifest.datasets[name];
      if (!e || !usable(name, e, this.cfg.appVersion, this.formats)) {
        delete installed[name];
        await this.save({ ...st, installed });
        await this.io.remove(dataKey(name, old.version));
        res.removed.push(name);
      }
    }
    await this.save({ ...st, installed, etag: res.errors.length ? null : mres.etag ?? null, checkedAt: now });
    return res;
  }

  /** Downloaded datasets this build can read, parsed. Corrupt or unreadable entries are skipped. */
  async load(): Promise<Record<string, unknown>> {
    const st = await this.state();
    const out: Record<string, unknown> = {};
    for (const [name, e] of Object.entries(st.installed)) {
      if (!usable(name, e, this.cfg.appVersion, this.formats)) continue;
      try {
        const raw = await this.io.read(dataKey(name, e.version));
        if (raw != null && sha256Hex(raw) === e.sha256) out[name] = JSON.parse(raw);
      } catch {
        // fall back to bundled
      }
    }
    return out;
  }

  private save(s: ContentState): Promise<void> {
    return this.io.write(STATE_KEY, JSON.stringify(s));
  }
}

/** The downloaded copy if there is one, else the bundled copy. */
export function pick<T>(loaded: Record<string, unknown>, name: string, bundled: T): T {
  return (loaded[name] as T | undefined) ?? bundled;
}
