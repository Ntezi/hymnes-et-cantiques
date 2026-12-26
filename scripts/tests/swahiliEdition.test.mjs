// Run: node scripts/tests/swahiliEdition.test.mjs
import assert from 'node:assert/strict';
import fs from 'node:fs';

const read = (name) => JSON.parse(fs.readFileSync(new URL(`../../src/${name}`, import.meta.url), 'utf8'));
const text = (name) => fs.readFileSync(new URL(`../../src/${name}`, import.meta.url), 'utf8');
const sw = read('songs_sw.json');
const rw = read('songs.json');
const links = read('crossLanguageMap.json');

// The East-African Swahili page has lyrics for 235 of the 271 hymns; 36 are empty there (PDF scores only) and hymn 104
// repeats hymn 105's words. These 37 are left out rather than invented.
const MISSING = [51, 52, 53, 54, 55, 58, 59, 66, 68, 69, 71, 73, 74, 77, 79, 82, 84, 86, 87, 88, 90, 93, 95, 171, 191, 192, 193, 196, 197, 199, 205, 207, 209, 210, 257, 258, 104];
assert.equal(sw.length, 271 - MISSING.length);
const rwNumbers = new Set(rw.map((s) => s.song_number));
const numbers = sw.map((s) => s.song_number);
assert.equal(new Set(numbers).size, numbers.length, 'no duplicate hymn numbers');
numbers.forEach((n) => assert.ok(rwNumbers.has(n), `hymn ${n} exists in the Kinyarwanda numbering`));
assert.deepEqual([...rwNumbers].filter((n) => !numbers.includes(n)).sort((a, b) => a - b), [...MISSING].sort((a, b) => a - b));

sw.forEach((song) => {
	assert.ok(song.title.trim(), `hymn ${song.song_number} has a title`);
	assert.ok(song.verses.length > 0, `hymn ${song.song_number} has verses`);
	song.verses.forEach((verse) => {
		assert.ok(verse.trim().length > 10, `hymn ${song.song_number} has no empty verse`);
		assert.ok(!/^\(/.test(verse), `hymn ${song.song_number} keeps no translator note as a verse`);
	});
});
sw.forEach((song) => {
	assert.equal(song.title, song.title.trim(), `hymn ${song.song_number} title is trimmed`);
	song.verses.forEach((verse) => assert.ok(!/Refrain :/.test(verse), `hymn ${song.song_number} refrain is normalised`));
});
const byNumber = new Map(sw.map((s) => [s.song_number, s]));
assert.equal(byNumber.get(130).title, 'Tunainua, ee Baba mpenzi');
assert.ok(byNumber.get(130).verses[0].includes('Tunainua, ee Baba mpenzi'));
assert.equal(byNumber.get(111).title, 'Neema yako kubwa');
assert.equal(byNumber.get(150).title, 'Wokovu, salama');
assert.ok(JSON.parse(fs.readFileSync(new URL('../../src/textNotes.json', import.meta.url), 'utf8'))['hymnes-sw']['122']);
assert.equal(sw[0].title, 'Twakuabudu Baba Mungu');
assert.ok(sw[0].verses[0].startsWith('1. Tunakuabudu Baba Mungu'));

assert.equal(links['hymnes-rw:1'].sw, 'hymnes-sw:1');
assert.equal(links['hymnes-rw:271'].sw, 'hymnes-sw:271');
assert.equal(links['hymnes-rw:51'].sw, undefined);
assert.equal(Object.values(links).filter((l) => l.sw).length, sw.length);
Object.entries(links).forEach(([key, l]) => {
	if (l.sw) assert.ok(numbers.includes(Number(l.sw.split(':')[1])), `${key} links an existing Swahili hymn`);
});

assert.match(text('library.ts'), /id: 'hymnes-sw'/);
assert.match(text('library.ts'), /LanguageCode = .*'sw'/);
assert.match(text('crossLanguageMap.ts'), /'hymnes-sw': 'sw'/);
assert.match(text('appState.tsx'), /sw: 'hymnes-sw'/);

console.log('swahiliEdition tests passed');
