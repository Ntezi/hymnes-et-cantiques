// Run: node scripts/tests/scores.test.mjs
import assert from 'node:assert/strict';
import { getScoreSet, getScoreInfo } from '../../src/scores.ts';

const manifest = {
	baseUrl: 'https://example.org/scores/',
	sets: { rw: { pages: { 5: 2, 12: 1 } }, fr: { pages: { 5: 1, 7: 3 } }, sw: { pages: { 5: 1 } }, ee: { pages: { 5: 2, 9: 1 } } },
};
assert.deepEqual(getScoreSet('rw'), { set: 'rw', fromFrench: false });
assert.deepEqual(getScoreSet('sw'), { set: 'sw', fromFrench: false });
assert.deepEqual(getScoreSet('ee'), { set: 'ee', fromFrench: false });
for (const l of ['en', 'de']) assert.deepEqual(getScoreSet(l), { set: 'fr', fromFrench: true }, l);
assert.deepEqual(getScoreInfo(manifest, 'rw', '5').urls, [
	'https://example.org/scores/rw/005-1.jpg',
	'https://example.org/scores/rw/005-2.jpg',
]);
assert.equal(getScoreInfo(manifest, 'rw', 12).urls[0], 'https://example.org/scores/rw/012-1.jpg');
assert.equal(getScoreInfo(manifest, 'en', 7).fromFrench, true);
assert.equal(getScoreInfo(manifest, 'en', 7).urls.length, 3);
assert.deepEqual(getScoreInfo(manifest, 'ee', 5).urls, [
	'https://example.org/scores/ee/005-1.jpg',
	'https://example.org/scores/ee/005-2.jpg',
]);
assert.equal(getScoreInfo(manifest, 'ee', 5).fromFrench, false);
assert.equal(getScoreInfo(manifest, 'ee', 7), null, 'ee never falls back to fr');
assert.equal(getScoreInfo(manifest, 'rw', 7), null, 'no pages in rw set');
assert.equal(getScoreInfo(manifest, 'sw', 'abc'), null);
assert.equal(getScoreInfo(null, 'rw', 5), null);
assert.equal(getScoreInfo({ baseUrl: 'x', sets: {} }, 'rw', 5), null);
// Notes-only path: en/de get the French music without words plus their own verses below.
const notes = { baseUrl: 'https://example.org/scores', sets: { 'fr-notes': { pages: { 7: 2, 8: 1 } } } };
for (const l of ['en', 'de']) {
	const info = getScoreInfo(manifest, l, 7, notes);
	assert.equal(info.set, 'fr-notes', l);
	assert.equal(info.lyricsBelow, true, l);
	assert.equal(info.fromFrench, false, l);
	assert.deepEqual(info.urls, ['https://example.org/scores/fr-notes/007-1.jpg', 'https://example.org/scores/fr-notes/007-2.jpg']);
}
// editions with their own score (or French itself) never use notes-only
for (const l of ['fr', 'rw', 'sw', 'ee']) {
	const info = getScoreInfo(manifest, l, 7, notes);
	assert.ok(info === null || (info.set !== 'fr-notes' && !info.lyricsBelow), l);
}
// other languages never get notes-only, even if the hymn is listed
for (const l of ['it', 'es']) assert.equal(getScoreInfo(manifest, l, 7, notes).set, 'fr', l);
// notes-only hymn without a French score page still resolves
assert.equal(getScoreInfo(manifest, 'en', 8, notes).urls.length, 1);
// hymn missing from the notes manifest falls back to the French score with caption
assert.equal(getScoreInfo(manifest, 'de', 5, notes).set, 'fr');
assert.equal(getScoreInfo(manifest, 'de', 5, notes).fromFrench, true);
assert.equal(getScoreInfo(manifest, 'de', 5, notes).lyricsBelow, undefined);
// no notes manifest -> unchanged behaviour
assert.equal(getScoreInfo(manifest, 'de', 7, null).set, 'fr');
assert.equal(getScoreInfo(manifest, 'en', 7, { baseUrl: 'x', sets: {} }).set, 'fr');
// Full scores (en-full / de-full): real score with the edition's words, nothing else shown.
const full = { baseUrl: 'https://example.org/scores/', sets: { 'en-full': { pages: { 7: 2, 20: 1 } }, 'de-full': { pages: { 7: 1 } } } };
const enFull = getScoreInfo(manifest, 'en', 7, notes, full);
assert.equal(enFull.set, 'en-full');
assert.equal(enFull.lyricsBelow, false, 'full score never shows the normal lyrics body');
assert.equal(enFull.fromFrench, false);
assert.deepEqual(enFull.urls, ['https://example.org/scores/en-full/007-1.jpg', 'https://example.org/scores/en-full/007-2.jpg']);
assert.deepEqual(getScoreInfo(manifest, 'de', 7, notes, full).urls, ['https://example.org/scores/de-full/007-1.jpg']);
// en hymn only in full (no French page, no notes) still resolves
assert.equal(getScoreInfo(manifest, 'en', 20, null, full).set, 'en-full');
// de has no page 20 in de-full: en-full must not leak across languages
assert.equal(getScoreInfo(manifest, 'de', 20, null, full), null);
// hymn not in full falls back to the notes-only behaviour (verses below)
assert.equal(getScoreInfo(manifest, 'en', 8, notes, full).set, 'fr-notes');
assert.equal(getScoreInfo(manifest, 'en', 8, notes, full).lyricsBelow, true);
// other editions ignore the full manifest
for (const l of ['rw', 'fr', 'sw', 'ee']) {
	const i = getScoreInfo(manifest, l, 7, notes, full);
	assert.ok(i === null || !String(i.set).endsWith('-full'), l);
}
// empty / missing full manifest -> unchanged
assert.equal(getScoreInfo(manifest, 'en', 7, notes, { baseUrl: 'x', sets: {} }).set, 'fr-notes');
assert.equal(getScoreInfo(manifest, 'en', 7, notes, null).set, 'fr-notes');
// rule: the normal lyrics body is only rendered when the score has lyricsBelow
for (const info of [enFull, getScoreInfo(manifest, 'rw', 5), getScoreInfo(manifest, 'ee', 5)]) assert.ok(!info.lyricsBelow);
console.log('scores tests passed');
