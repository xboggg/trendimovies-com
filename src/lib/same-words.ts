// "&" and "and" are the same word to a person, so every title search treats
// them the same. This is the ONE place the rule lives: do not write it again
// in a page or an endpoint. A search holding neither word is not touched.
// Tests: node --test scripts/ops/test-same-words.mjs

const WORD = /\s*&\s*|(?<![\p{L}\p{N}])and(?![\p{L}\p{N}])/iu;
const WORDS = new RegExp(WORD.source, 'giu');
const tidy = (text: string) => text.replace(/\s+/g, ' ').trim();

/** True when the text holds "&" or the word "and" next to another word. */
export function hasAnd(text: string): boolean {
  return WORD.test(text) && tidy(text.replace(WORDS, ' ')) !== '';
}

/** "Tom & Jerry" -> "Tom and Jerry". For comparing two titles. */
export function spellOut(text: string): string {
  return tidy(text.replace(/&/g, ' and '));
}

/** The text as typed, then the other spelling when there is one. */
export function spellings(text: string): string[] {
  if (!hasAnd(text)) return [text];
  const other = text.includes('&') ? spellOut(text) : tidy(text.replace(WORDS, ' & '));
  return [text, other];
}

/**
 * A PostgREST "imatch" pattern that finds both spellings. Everything else in
 * the text is matched as typed.
 *   gap    what may stand between two other words (default: one space)
 *   whole  the title must be exactly this text, not just contain it
 */
export function andPattern(text: string, { gap = ' ', whole = false } = {}): string {
  const parts = tidy(text).split(WORDS).map((part) =>
    tidy(part).split(' ').map((w) => w.replace(/[\\^$.*+?()[\]{}|]/g, '\\$&')).join(gap));
  const last = parts.length - 1;
  let out = parts[0];
  for (let i = 1; i <= last; i++) {
    // "and" needs a space next to a letter or number, not next to a sign: "Prey (and the".
    const before = /[\p{L}\p{N}]$/u.test(parts[i - 1]) ? '\\s+' : '\\s*';
    const after = /^[\p{L}\p{N}]/u.test(parts[i]) ? '\\s+' : '\\s*';
    out += `(\\s*&\\s*|${before}and${after})` + parts[i];
  }
  return whole ? `^${out}$` : out;
}
