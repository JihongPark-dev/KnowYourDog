/**
 * RemoteApi over Supabase's REST endpoint (PostgREST) with plain fetch: no SDK, works in the app and in Node.
 * `token` = the signed-in user's access token (Supabase Auth, P2). Row-level security limits every call to the
 * user's households.
 */
import type { RemoteApi } from './engine';
import { KEY_COLUMNS, type Row, type Table } from './rows';

export class PostgrestApi implements RemoteApi {
  constructor(
    private cfg: { url: string; key: string; token: string; userId: string },
    private fetchFn: typeof fetch = fetch,
  ) {}

  private async req(method: string, path: string, body?: unknown, prefer?: string): Promise<unknown> {
    const headers: Record<string, string> = {
      apikey: this.cfg.key,
      Authorization: `Bearer ${this.cfg.token}`,
      'Content-Type': 'application/json',
    };
    if (prefer) headers.Prefer = prefer;
    const r = await this.fetchFn(`${this.cfg.url}/rest/v1/${path}`, {
      method, headers, body: body === undefined ? undefined : JSON.stringify(body),
    });
    const text = await r.text();
    if (!r.ok) throw new Error(`${method} ${path.split('?')[0]}: HTTP ${r.status} ${text.slice(0, 200)}`);
    return text ? JSON.parse(text) : null;
  }

  async myHouseholds(): Promise<string[]> {
    const rows = (await this.req('GET',
      `household_members?user_id=eq.${this.cfg.userId}&select=household_id&order=created_at.asc`)) as { household_id: string }[];
    return rows.map((r) => r.household_id);
  }

  async createHousehold(id: string): Promise<void> {
    try {
      await this.req('POST', 'households', { id }, 'return=minimal');
    } catch (e) {
      // A retry after a lost response: the household already exists and is ours.
      if (!(await this.myHouseholds()).includes(id)) throw e;
    }
  }

  async upsert(table: Table, rows: Row[]): Promise<Row[]> {
    if (!rows.length) return [];
    return (await this.req('POST', `${table}?on_conflict=${KEY_COLUMNS[table].join(',')}`, rows,
      'return=representation,resolution=merge-duplicates')) as Row[];
  }

  async pull(table: Table, householdId: string, since: string | null, limit: number): Promise<Row[]> {
    const q = [`household_id=eq.${householdId}`, `order=server_updated_at.asc`, `limit=${limit}`];
    if (since) q.push(`server_updated_at=gt.${encodeURIComponent(since)}`);
    return (await this.req('GET', `${table}?${q.join('&')}`)) as Row[];
  }
}
