/**
 * Designer crosses (e.g. labradoodle) usually have no breed-club page of their own. Datasets keyed by breed
 * (health watchlist, care tips) describe them through their parent breeds: the cross's share is split evenly
 * between its parents and merged with any share those parents already have. Pure, no React Native imports.
 * The parent map is `designers` in assets/data/breed_facts.json (BREED_FACTS.designers).
 */
export function expandDesigners(
  results: { breedId: string; share: number }[],
  designers: Record<string, string[]>,
  hasOwnRecord: (breedId: string) => boolean,
): { breedId: string; share: number }[] {
  const out = new Map<string, number>();
  for (const r of results) {
    const parents = designers[r.breedId];
    if (parents?.length && !hasOwnRecord(r.breedId)) {
      for (const p of parents) out.set(p, (out.get(p) ?? 0) + r.share / parents.length);
    } else {
      out.set(r.breedId, (out.get(r.breedId) ?? 0) + r.share);
    }
  }
  return [...out].map(([breedId, share]) => ({ breedId, share }));
}
