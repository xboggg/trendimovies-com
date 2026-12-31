// node --test scripts/ops/test-same-words.mjs   (Node 22.18+ reads the .ts file itself)
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { andPattern, hasAnd, spellOut, spellings } from '../../src/lib/same-words.ts';

const finds = (typed, title, o) => new RegExp(andPattern(typed, o), 'i').test(title);

test('both spellings find each other', () => {
  for (const [a, b] of [['fast and furious', 'Fast & Furious'], ['fast & furious', 'The Fast and Furious'], ['Q&A', 'Q & A'], ['r and b', 'R&B'],
    ['the good, the bad & the ugly', 'The Good, the Bad and the Ugly'], ['and just like that', 'And Just Like That...'], ['fast and', 'Fast & Furious'], ['fast &', 'Fast and Loose'],
    ['birds of prey (& the', 'Birds of Prey (and the Fantabulous'], ['rock-and-roll', 'Rock-and-Roll High']])
    assert.ok(finds(a, b), `${a} -> ${b}`);
});
test('it does not reach into other words', () => {
  for (const t of ['sandy', 'band of brothers', 'Android', 'Alexander', '&', 'and', ' and & ', '', 'candy land']) {
    assert.equal(hasAnd(t), false, t);
    assert.deepEqual(spellings(t), [t]);
  }
  assert.ok(!finds('r and b', 'Brandband'));
  assert.ok(!finds('you & me', 'You and Me Too', { whole: true }));
});
test('signs are matched as typed', () => {
  assert.ok(finds('mr. and mrs. smith (2005)', 'Mr. & Mrs. Smith (2005)'));
  assert.ok(!finds('mr. & mrs', 'Mrx and Mrs'));
  assert.ok(finds('ginny georgia & x*', 'Ginny and Georgia and X*', { gap: '.*' }));
});
test('spellings', () => {
  assert.deepEqual(spellings('Tom & Jerry'), ['Tom & Jerry', 'Tom and Jerry']);
  assert.deepEqual(spellings('Tom and Jerry'), ['Tom and Jerry', 'Tom & Jerry']);
  assert.equal(spellOut('Q&A'), 'Q and A');
});
test('every title search in the code uses the shared rule', () => {
  const root = new URL('../../src/', import.meta.url);
  const allowed = { 'lib/admin-queries.ts': 2, 'pages/api/requests.ts': 4, 'lib/local-search.ts': 1 };
  const found = {};
  for (const f of readdirSync(root, { recursive: true })) {
    const name = f.replaceAll('\\', '/');
    if (!/\.(ts|astro|svelte|js)$/.test(name)) continue;
    const n = readFileSync(new URL(name, root), 'utf8').split('\n')
      .filter((l) => !/^\s*(\/\/|\*)/.test(l) && /[=.`]ilike\.|\['ilike'|'ilike'|rpc\/search_local/.test(l)).length;
    if (n) found[name] = n;
  }
  assert.deepEqual(found, allowed, 'A title search was added or removed: use same-words.ts / local-search.ts, then update this list');
});
