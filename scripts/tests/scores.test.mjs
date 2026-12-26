// Run: node scripts/tests/scores.test.mjs
import assert from 'node:assert/strict';
import { getScoreSet, getScoreInfo } from '../../src/scores.ts';

const manifest = {
	baseUrl: 'https://example.org/scores/',
	sets: { rw: { pages: { 5: 2, 12: 1 } }, fr: { pages: { 5: 1, 7: 3 } }, sw: { pages: { 5: 1 } } },
};
assert.deepEqual(getScoreSet('rw'), { set: 'rw', fromFrench: false });
assert.deepEqual(getScoreSet('sw'), { set: 'sw', fromFrench: false });
for (const l of ['en', 'de', 'ee']) assert.deepEqual(getScoreSet(l), { set: 'fr', fromFrench: true }, l);
assert.deepEqual(getScoreInfo(manifest, 'rw', '5').urls, [
	'https://example.org/scores/rw/005-1.jpg',
	'https://example.org/scores/rw/005-2.jpg',
]);
assert.equal(getScoreInfo(manifest, 'rw', 12).urls[0], 'https://example.org/scores/rw/012-1.jpg');
assert.equal(getScoreInfo(manifest, 'en', 7).fromFrench, true);
assert.equal(getScoreInfo(manifest, 'en', 7).urls.length, 3);
assert.equal(getScoreInfo(manifest, 'rw', 7), null, 'no pages in rw set');
assert.equal(getScoreInfo(manifest, 'sw', 'abc'), null);
assert.equal(getScoreInfo(null, 'rw', 5), null);
assert.equal(getScoreInfo({ baseUrl: 'x', sets: {} }, 'rw', 5), null);
console.log('scores tests passed');
