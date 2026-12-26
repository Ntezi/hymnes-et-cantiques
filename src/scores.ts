// Sheet-music ("notes") lookup. Pure logic, no React, so it runs in node tests.
export type ScoreSet = 'rw' | 'fr' | 'sw';

export interface ScoresManifest {
	baseUrl: string;
	sets: Partial<Record<ScoreSet, { pages: Record<string, number> }>>;
}

export interface ScoreInfo {
	set: ScoreSet;
	// True when the edition has no score of its own and shows the French one.
	fromFrench: boolean;
	urls: string[];
}

// Editions without their own score show the French one (same melodies).
export const getScoreSet = (languageCode: string): { set: ScoreSet; fromFrench: boolean } => {
	if (languageCode === 'rw' || languageCode === 'fr' || languageCode === 'sw') {
		return { set: languageCode, fromFrench: false };
	}
	return { set: 'fr', fromFrench: true };
};

export const getScoreInfo = (
	manifest: ScoresManifest | null | undefined,
	languageCode: string,
	songNumber: string | number
): ScoreInfo | null => {
	if (!manifest || !manifest.sets) {
		return null;
	}
	const n = Number(songNumber);
	if (!Number.isInteger(n) || n <= 0) {
		return null;
	}
	const { set, fromFrench } = getScoreSet(languageCode);
	const count = manifest.sets[set]?.pages?.[String(n)];
	if (!count || count < 1) {
		return null;
	}
	const base = manifest.baseUrl.replace(/\/+$/, '');
	const padded = String(n).padStart(3, '0');
	const urls: string[] = [];
	for (let page = 1; page <= count; page += 1) {
		urls.push(`${base}/${set}/${padded}-${page}.jpg`);
	}
	return { set, fromFrench, urls };
};
