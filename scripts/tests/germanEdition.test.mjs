// Run: node scripts/tests/germanEdition.test.mjs
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { searchSongs } from '../../src/searchUtils.ts';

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

// Search regression on the real editions. The counts below are what master (before any German work) returns:
// the German spellings must never widen results in the other editions.
const count = (file, query, german = false) => searchSongs(read(file), query, { german }).length;
assert.equal(count('songs_ee.json', 'yesue'), 1);
assert.equal(count('songs_fr.json', 'loue'), 9);
assert.equal(count('songs_fr.json', 'joue'), 0);
assert.equal(count('songs_en.json', 'true'), 18);
assert.equal(count('songs_en.json', 'true', true) >= 18, true);
assert.equal(count('songs.json', 'ue'), 3);

// German edition: written-out and typed umlauts meet, but "neue"/"treue" do not flood.
const numbers = (query) => searchSongs(de, query, { german: true }).map(r => r.song.song_number);
const withText = (re) => de.filter(s => re.test(s.title + ' ' + s.verses.join(' '))).map(s => s.song_number);
const big = numbers('größe');
assert.ok(big.length > 0);
assert.ok(numbers('grosse').length >= big.length);
assert.ok(numbers('groesse').length >= withText(/gr(ö|oe)ße/i).length);
assert.equal(numbers('neue').length, count('songs_de.json', 'neue'), 'neue: German pass adds nothing');
assert.ok(numbers('neue').length <= withText(/neue/i).length);
assert.ok(numbers('treue').length <= withText(/treue/i).length);
// the written-out spelling only works with the german option
assert.ok(count('songs_de.json', 'groesse', true) > count('songs_de.json', 'groesse'));

console.log('germanEdition tests passed');
