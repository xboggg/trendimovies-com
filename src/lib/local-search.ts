import { spellings } from './same-words';

const POSTGREST_URL = import.meta.env.PUBLIC_SUPABASE_URL || 'http://localhost:3001';

/**
 * Our own catalogue through search_local(), best match first. A search with
 * "&" or "and" is asked both ways and every title keeps its better score.
 */
export async function searchLocal(query: string, type: string, limit: number, signal?: AbortSignal): Promise<any[]> {
  const lists = await Promise.all(spellings(query).map(async (text) => {
    const res = await fetch(`${POSTGREST_URL}/rpc/search_local`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Accept-Profile': 'public' },
      body: JSON.stringify({ search_query: text, search_type: type, result_limit: limit }),
      signal,
    });
    const rows = res.ok ? await res.json() : [];
    return Array.isArray(rows) ? rows : [];
  }));
  if (lists.length === 1) return lists[0];

  const best = new Map<string, any>();
  for (const row of lists.flat()) {
    const key = `${row.media_type}:${row.id}`;
    if (!best.has(key) || row.sim > best.get(key).sim) best.set(key, row);
  }
  return [...best.values()].sort((a, b) => b.sim - a.sim).slice(0, limit);
}
