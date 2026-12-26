// Run: node scripts/tests/germanEdition.test.mjs
import assert from 'node:assert/strict';
import fs from 'node:fs';

const read = (name) => JSON.parse(fs.readFileSync(new URL(`../../src/${name}`, import.meta.url), 'utf8'));
const de = read('songs_de.json');
const en = read('songs_en.json');
const links = read('crossLanguageMap.json');

assert.equal(de.length, 271);
assert.deepEqual(de.map(s => s.song_number), en.map(s => s.song_number));
de.forEach((song) => {
	assert.ok(song.title.trim(), `hymn ${song.song_number} has a title`);
	assert.ok(song.verses.length > 0, `hymn ${song.song_number} has verses`);
	song.verses.forEach((verse) => {
		assert.ok(verse.trim().length > 10, `hymn ${song.song_number} has no empty verse`);
		assert.ok(!/^\(/.test(verse), `hymn ${song.song_number} keeps no translator note as a verse`);
	});
});
assert.ok(de[0].verses[0].startsWith('1. Wir nahn, o Gott'));
assert.equal(links['hymnes-rw:1'].de, 'hymnes-de:1');
assert.equal(links['hymnes-rw:271'].de, 'hymnes-de:271');
assert.equal(Object.values(links).filter(l => l.de).length, 271);

const library = fs.readFileSync(new URL('../../src/library.ts', import.meta.url), 'utf8');
assert.match(library, /id: 'hymnes-de'/);
assert.match(library, /LanguageCode = .*'de'/);

console.log('germanEdition tests passed');
