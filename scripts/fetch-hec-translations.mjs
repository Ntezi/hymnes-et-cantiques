#!/usr/bin/env node
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const FR_URL = 'https://www.cantiquest.org/HeC-Paroles/HeC-001a271_Paroles.htm';
const EN_URL = 'https://www.cantiquest.org/HeC-Paroles/ANO-HeC-Anglais.htm';
const DE_URL = 'https://www.cantiquest.org/HeC-Paroles/ANO-HeC-Allemand.htm';
// Swahili of East Africa (Biblafrique): the index page lists the 271 Swahili titles, the "paroles seules" page the lyrics.
const SW_INDEX_URL = 'http://www.biblafrique.org/Swahili_est/Swahili_est.htm';
const SW_URL = 'http://www.biblafrique.org/Swahili_est/Cantiques_Swahili_Est/Paroles_seules-Swahili_est.htm';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const projectRoot = path.resolve(__dirname, '..');
const srcDir = path.join(projectRoot, 'src');

const namedEntities = {
	'&nbsp;': ' ',
	'&amp;': '&',
	'&lt;': '<',
	'&gt;': '>',
	'&quot;': '"',
	'&apos;': "'",
	'&euro;': '€',
	'&laquo;': '«',
	'&raquo;': '»',
	'&lsquo;': "'",
	'&rsquo;': "'",
	'&ldquo;': '"',
	'&rdquo;': '"',
	'&ndash;': '-',
	'&mdash;': '-',
	'&hellip;': '…',
	'&copy;': '©',
};

const decodeHtmlEntities = (value) => {
	let decoded = value;
	Object.entries(namedEntities).forEach(([entity, replacement]) => {
		decoded = decoded.split(entity).join(replacement);
	});

	decoded = decoded.replace(/&#(\d+);/g, (_, code) => {
		const parsed = Number.parseInt(code, 10);
		return Number.isNaN(parsed) ? '' : String.fromCodePoint(parsed);
	});

	decoded = decoded.replace(/&#x([\da-fA-F]+);/g, (_, hex) => {
		const parsed = Number.parseInt(hex, 16);
		return Number.isNaN(parsed) ? '' : String.fromCodePoint(parsed);
	});

	return decoded;
};

const stripTags = (value) =>
	value
		.replace(/<br\s*\/?>/gi, '\n')
		.replace(/<[^>]+>/g, '');

const cleanText = (value) => {
	const decoded = decodeHtmlEntities(stripTags(value));
	return decoded
		.replace(/\u00a0/g, ' ')
		.replace(/\r/g, '')
		.replace(/[ \t]+/g, ' ')
		.replace(/\n{3,}/g, '\n\n')
		.trim();
};

const splitLineDashes = (line) =>
	line
		.replace(/\s+-\s+/g, '\n')
		.split('\n')
		.map((part) => part.trim())
		.filter(Boolean);

const getClassNameFromAttrs = (attrs) => {
	const match = attrs.match(/\bclass\s*=\s*['"]?([^\s'">]+)/i);
	return match ? match[1] : '';
};

const normalizeVerse = (lines) =>
	lines
		.map((line) => line.trim())
		.filter(Boolean)
		.join('\n')
		.trim();

const deriveTitleFromVerses = (verses, fallback) => {
	const firstLine = verses
		.flatMap((verse) => verse.split('\n'))
		.map((line) => line.trim())
		.find((line) => line.length > 0 && !/^refrain\b/i.test(line));

	if (!firstLine) {
		return fallback;
	}

	return firstLine
		.replace(/^\d+\.\s*/, '')
		.replace(/[;:,.!?…]+$/g, '')
		.slice(0, 90);
};

const parseFrenchSongs = (html) => {
	const tokenRegex = /<(h2|p)\b([^>]*)>([\s\S]*?)<\/\1>/gi;
	const songs = [];
	let currentSong = null;
	let currentVerseLines = [];
	let match;

	const flushVerse = () => {
		if (!currentSong || currentVerseLines.length === 0) {
			return;
		}

		const normalized = normalizeVerse(currentVerseLines);
		if (normalized.length > 0) {
			currentSong.verses.push(normalized);
		}
		currentVerseLines = [];
	};

	const flushSong = () => {
		if (!currentSong) {
			return;
		}
		flushVerse();
		if (currentSong.verses.length > 0) {
			currentSong.title = deriveTitleFromVerses(currentSong.verses, `Cantique ${currentSong.song_number}`);
			songs.push(currentSong);
		}
		currentSong = null;
	};

	while ((match = tokenRegex.exec(html)) !== null) {
		const tagName = match[1].toLowerCase();
		const attrs = match[2];
		const text = cleanText(match[3]);

		if (tagName === 'h2') {
			const numberMatch = text.match(/Cantique\s+(\d+)/i);
			if (!numberMatch) {
				continue;
			}

			flushSong();
			currentSong = {
				song_number: Number.parseInt(numberMatch[1], 10),
				title: '',
				sub_title: 'Hymnes et Cantiques - Edition 1991',
				verses: [],
			};
			continue;
		}

		if (!currentSong) {
			continue;
		}

		const className = getClassNameFromAttrs(attrs);
		if (className === 'Clustermoyen') {
			flushVerse();
			continue;
		}

		if (className !== 'posie' || text.length === 0) {
			continue;
		}

		if (/^retour/i.test(text)) {
			continue;
		}

		currentVerseLines.push(text);
	}

	flushSong();
	return songs.sort((a, b) => a.song_number - b.song_number);
};

const parseEnglishSongs = (html) => {
	const tokenRegex = /<p\b([^>]*)>([\s\S]*?)<\/p>/gi;
	const songs = [];
	let currentSong = null;
	let currentVerseLines = [];
	let match;

	const flushVerse = () => {
		if (!currentSong || currentVerseLines.length === 0) {
			return;
		}
		const normalized = normalizeVerse(currentVerseLines);
		if (normalized.length > 0) {
			currentSong.verses.push(normalized);
		}
		currentVerseLines = [];
	};

	const flushSong = () => {
		if (!currentSong) {
			return;
		}
		flushVerse();
		if (currentSong.verses.length > 0) {
			currentSong.title = deriveTitleFromVerses(currentSong.verses, `Hymn ${currentSong.song_number}`);
			songs.push(currentSong);
		}
		currentSong = null;
	};

	while ((match = tokenRegex.exec(html)) !== null) {
		const attrs = match[1];
		const className = getClassNameFromAttrs(attrs);
		const text = cleanText(match[2]);

		if (className === 'Titrefrancais') {
			const numberMatch = text.match(/^No\s+(\d+)/i);
			if (!numberMatch) {
				continue;
			}
			flushSong();
			currentSong = {
				song_number: Number.parseInt(numberMatch[1], 10),
				title: '',
				sub_title: 'Hymnes et Cantiques - English translation',
				verses: [],
			};
			continue;
		}

		if (!currentSong || className !== 'Usuel' || text.length === 0) {
			continue;
		}

		if (/^(premi[eè]re?\s+edition|first edition|©|isbn|en vente|to buy|let the word of christ|col\.)/i.test(text)) {
			continue;
		}

		if (/^\d+\./.test(text) && currentVerseLines.length > 0) {
			flushVerse();
		}

		splitLineDashes(text).forEach((line) => {
			currentVerseLines.push(line);
		});
	}

	flushSong();
	return songs.sort((a, b) => a.song_number - b.song_number);
};

const parseGermanSongs = (html) => {
	// Headings read "Lied N° 12 : <French title>" (class Clustermoyen, sometimes Usuel); the page has no
	// per-song German title, so the title is derived from the first verse line like the English edition.
	const tokenRegex = /<p\b([^>]*)>([\s\S]*?)<\/p>/gi;
	const songs = [];
	let currentSong = null;
	let currentVerseLines = [];
	let inNote = false;
	let match;

	const flushVerse = () => {
		if (!currentSong || currentVerseLines.length === 0) {
			return;
		}
		const normalized = normalizeVerse(currentVerseLines);
		if (normalized.length > 0) {
			currentSong.verses.push(normalized);
		}
		currentVerseLines = [];
	};

	const flushSong = () => {
		if (!currentSong) {
			return;
		}
		flushVerse();
		inNote = false;
		if (currentSong.verses.length > 0) {
			currentSong.title = deriveTitleFromVerses(currentSong.verses, `Lied ${currentSong.song_number}`);
			songs.push(currentSong);
		}
		currentSong = null;
	};

	while ((match = tokenRegex.exec(html)) !== null) {
		const text = cleanText(match[2]);

		// The page ends with a second title block and the book's table of contents ("Verzeichnis der
		// Textanfänge"): it must not become part of the last verse of hymn 271.
		if (currentSong && /^Deutsche Übersetzung des französischen/i.test(text)) {
			flushSong();
			break;
		}

		const headingMatch = text.match(/^Lied N°\s*(\d+)\b/i);
		if (headingMatch) {
			flushSong();
			currentSong = {
				song_number: Number.parseInt(headingMatch[1], 10),
				title: '',
				sub_title: 'Hymnes et Cantiques - Deutsche Übersetzung',
				verses: [],
			};
			continue;
		}

		if (!currentSong || text.length === 0) {
			continue;
		}

		// "(Melodie: Vgl. ...) (Text: Vgl. Lied N° 176)" cross-reference notes are not lyrics.
		// The same goes for any parenthesised translator note ("(Text: ...)", "(entspricht Lied 196 ...)",
		// "(Vgl. Psalm 1)") that opens a song before its first line of lyrics.
		if (/^\(melodie\b/i.test(text)) {
			continue;
		}
		if (inNote) {
			inNote = !text.includes(')');
			continue;
		}
		if (/^\(/.test(text) && !/^\(refrain/i.test(text) && currentSong.verses.length === 0 && currentVerseLines.length === 0) {
			inNote = !text.includes(')');
			continue;
		}

		// Verse numbers are followed by a run of spaces: "1             Wir nahn, o Gott, ..."
		const verseStart = text.match(/^(\d+)\s+(.*)$/);
		if (verseStart) {
			flushVerse();
			currentVerseLines.push(`${verseStart[1]}. ${verseStart[2]}`);
			continue;
		}

		currentVerseLines.push(text.replace(/^\(Refrain:\)$/i, 'Refrain:'));
	}

	flushSong();
	return songs.sort((a, b) => a.song_number - b.song_number);
};

const parseSwahiliTitles = (html) => {
	const titles = new Map();
	const rowRegex = /<tr><td class=numero>(\d+)<\/td><td>([\s\S]*?)<\/td>/gi;
	let match;
	while ((match = rowRegex.exec(html)) !== null) {
		titles.set(Number.parseInt(match[1], 10), cleanText(match[2]));
	}
	return titles;
};

// Errors on the Biblafrique source page, corrected here so that a re-fetch keeps the fixes.
// Hymn 104 carries hymn 105's words on the source page: left out (as if empty).
const SW_SKIP = new Set([104]);
// Index titles that are wrong: 130 is a Kinyarwanda title (its real first line is used), 111 is split in syllables.
const SW_TITLE_OVERRIDES = { 111: 'Neema yako kubwa', 130: 'Tunainua, ee Baba mpenzi' };

const parseSwahiliSongs = (html, titles) => {
	// Each hymn is an <h1> ("Wimbo N"); its verses are <h2> "Wimbo N — kipande K" blocks (a hymn without <h2> is one
	// block) made of <p> lines. A blank <p> only spaces a refrain from its verse. The page has no verse numbers.
	// 36 hymns are empty on this page (lyrics only in the PDF scores): they are skipped, never invented.
	const songs = [];
	const sections = html.split(/<h1\b/i).slice(1);
	sections.forEach((section) => {
		const numberMatch = section.match(/name=Cantique_(\d+)/i);
		if (!numberMatch) {
			return;
		}
		const songNumber = Number.parseInt(numberMatch[1], 10);
		if (SW_SKIP.has(songNumber)) {
			return;
		}
		const body = section.replace(/^[\s\S]*?<\/h1>/i, '');
		const blocks = body.split(/<h2\b[^>]*>[\s\S]*?<\/h2>/i);
		const verses = blocks
			.map((block) => {
				const lines = [];
				const lineRegex = /<p\b[^>]*>([\s\S]*?)<\/p>/gi;
				let lineMatch;
				while ((lineMatch = lineRegex.exec(block)) !== null) {
					lines.push(cleanText(lineMatch[1]).replace(/^Refrain\s*:\s*/i, 'Refrain: '));
				}
				return normalizeVerse(lines);
			})
			.filter((verse) => verse.length > 0);
		if (verses.length === 0) {
			return;
		}
		const numbered = verses.length > 1 ? verses.map((verse, index) => `${index + 1}. ${verse}`) : verses;
		const indexTitle = titles.get(songNumber);
		songs.push({
			song_number: songNumber,
			title: (SW_TITLE_OVERRIDES[songNumber] || indexTitle || deriveTitleFromVerses(numbered, `Wimbo ${songNumber}`)).trim(),
			sub_title: 'Hymnes et Cantiques - Tafsiri ya Kiswahili (Afrika Mashariki)',
			verses: numbered,
		});
	});
	return songs.sort((a, b) => a.song_number - b.song_number);
};

const buildCrossLanguageMap = (rwSongs, frSongs, enSongs, deSongs, swSongs) => {
	const frByNumber = new Map(frSongs.map((song) => [song.song_number, song]));
	const enByNumber = new Map(enSongs.map((song) => [song.song_number, song]));
	const deByNumber = new Map(deSongs.map((song) => [song.song_number, song]));
	const swByNumber = new Map(swSongs.map((song) => [song.song_number, song]));
	const map = {};

	rwSongs.forEach((song) => {
		const links = {};
		const number = song.song_number;
		if (frByNumber.has(number)) {
			links.fr = `hymnes-fr:${number}`;
		}
		if (enByNumber.has(number)) {
			links.en = `hymnes-en:${number}`;
		}

		if (deByNumber.has(number)) {
			links.de = `hymnes-de:${number}`;
		}

		if (swByNumber.has(number)) {
			links.sw = `hymnes-sw:${number}`;
		}

		// The Ewe edition (songs_ee.json) is maintained by hand and shares the numbering.
		links.ee = `hymnes-ee:${number}`;

		if (Object.keys(links).length > 0) {
			map[`hymnes-rw:${number}`] = links;
		}
	});

	return map;
};

const writeJson = (fileName, data) => {
	const targetPath = path.join(srcDir, fileName);
	fs.writeFileSync(targetPath, `${JSON.stringify(data, null, 2)}\n`, 'utf8');
	console.log(`Wrote ${fileName}:`, Array.isArray(data) ? data.length : Object.keys(data).length);
};

const main = async () => {
	const [frResponse, enResponse, deResponse, swResponse, swIndexResponse] = await Promise.all([
		fetch(FR_URL),
		fetch(EN_URL),
		fetch(DE_URL),
		fetch(SW_URL),
		fetch(SW_INDEX_URL),
	]);
	if (!frResponse.ok) {
		throw new Error(`Failed to fetch French source: ${frResponse.status} ${frResponse.statusText}`);
	}
	if (!enResponse.ok) {
		throw new Error(`Failed to fetch English source: ${enResponse.status} ${enResponse.statusText}`);
	}

	if (!deResponse.ok) {
		throw new Error(`Failed to fetch German source: ${deResponse.status} ${deResponse.statusText}`);
	}

	if (!swResponse.ok || !swIndexResponse.ok) {
		throw new Error(`Failed to fetch Swahili source: ${swResponse.status} / ${swIndexResponse.status}`);
	}

	const [frHtml, enHtml, deHtml, swHtml, swIndexHtml] = await Promise.all([
		frResponse.text(),
		enResponse.text(),
		deResponse.text(),
		swResponse.text(),
		swIndexResponse.text(),
	]);
	const rwSongs = JSON.parse(fs.readFileSync(path.join(srcDir, 'songs.json'), 'utf8'));
	const frSongs = parseFrenchSongs(frHtml);
	const enSongs = parseEnglishSongs(enHtml);
	const deSongs = parseGermanSongs(deHtml);
	const swSongs = parseSwahiliSongs(swHtml, parseSwahiliTitles(swIndexHtml));
	const crossLanguageMap = buildCrossLanguageMap(rwSongs, frSongs, enSongs, deSongs, swSongs);

	writeJson('songs_fr.json', frSongs);
	writeJson('songs_en.json', enSongs);
	writeJson('songs_de.json', deSongs);
	writeJson('songs_sw.json', swSongs);
	writeJson('crossLanguageMap.json', crossLanguageMap);

	console.log('French range:', frSongs[0]?.song_number, '-', frSongs[frSongs.length - 1]?.song_number);
	console.log('Swahili hymns:', swSongs.length, '(37 hymns left out: empty on the source page, plus 104)');
	console.log('German range:', deSongs[0]?.song_number, '-', deSongs[deSongs.length - 1]?.song_number);
	console.log('English range:', enSongs[0]?.song_number, '-', enSongs[enSongs.length - 1]?.song_number);
};

main().catch((error) => {
	console.error(error);
	process.exit(1);
});
