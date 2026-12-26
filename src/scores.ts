// Sheet-music ("notes") lookup. Pure logic, no React, so it runs in node tests.
export type ScoreSet = 'rw' | 'fr' | 'sw' | 'ee';

export interface ScoresManifest {
	baseUrl: string;
	sets: Partial<Record<ScoreSet, { pages: Record<string, number> }>>;
}

export interface ScoreInfo {
	set: ScoreSet | NotesOnlySet;
	// True when the edition has no score of its own and shows the French one.
	fromFrench: boolean;
	urls: string[];
	// True for a notes-only score (French words removed): the edition's own verses are shown below it.
	lyricsBelow?: boolean;
}

// TRIAL: notes-only images (music of the French score, lyrics removed) for editions without a score.
export type NotesOnlySet = 'fr-notes';
export interface NotesManifest {
	baseUrl: string;
	sets: Partial<Record<NotesOnlySet, { pages: Record<string, number> }>>;
}
export const NOTES_ONLY_LANGUAGES = ['en', 'de'];

const pageUrls = (baseUrl: string, set: string, n: number, count: number): string[] => {
	const base = baseUrl.replace(/\/+$/, '');
	const padded = String(n).padStart(3, '0');
	const urls: string[] = [];
	for (let page = 1; page <= count; page += 1) {
		urls.push(`${base}/${set}/${padded}-${page}.jpg`);
	}
	return urls;
};

// Editions without their own score show the French one (same melodies).
export const getScoreSet = (languageCode: string): { set: ScoreSet; fromFrench: boolean } => {
	if (languageCode === 'rw' || languageCode === 'fr' || languageCode === 'sw' || languageCode === 'ee') {
		return { set: languageCode, fromFrench: false };
	}
	return { set: 'fr', fromFrench: true };
};

export const getScoreInfo = (
	manifest: ScoresManifest | null | undefined,
	languageCode: string,
	songNumber: string | number,
	notesManifest?: NotesManifest | null
): ScoreInfo | null => {
	if (!manifest || !manifest.sets) {
		return null;
	}
	const n = Number(songNumber);
	if (!Number.isInteger(n) || n <= 0) {
		return null;
	}
	const notesCount = notesManifest?.sets?.['fr-notes']?.pages?.[String(n)];
	if (notesManifest && notesCount && notesCount > 0 && NOTES_ONLY_LANGUAGES.includes(languageCode)) {
		return { set: 'fr-notes', fromFrench: false, lyricsBelow: true, urls: pageUrls(notesManifest.baseUrl, 'fr-notes', n, notesCount) };
	}
	const { set, fromFrench } = getScoreSet(languageCode);
	const count = manifest.sets[set]?.pages?.[String(n)];
	if (!count || count < 1) {
		return null;
	}
	return { set, fromFrench, urls: pageUrls(manifest.baseUrl, set, n, count) };
};
