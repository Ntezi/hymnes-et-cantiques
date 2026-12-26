import songsRwData from './songs.json';
import songsFrData from './songs_fr.json';
import songsEnData from './songs_en.json';
import songsEeData from './songs_ee.json';
import songsDeData from './songs_de.json';
import songsSwData from './songs_sw.json';

export type SongTypeId = 'hymn' | 'praise' | 'worship' | 'chorus' | 'other';
export type LanguageCode = 'rw' | 'ee' | 'en' | 'fr' | 'de' | 'sw' | 'multi';

interface BaseSong {
	song_number: number;
	title: string;
	sub_title?: string;
	verses: string[];
}

export interface AppSong extends BaseSong {
	song_id: string;
	collection_id: string;
	collection_name: string;
	library_name: string;
	language_code: LanguageCode;
	language_label: string;
	song_type_id: SongTypeId;
	song_type_label: string;
}

export interface CollectionItem {
	id: string;
	name: string;
	library_name: string;
	description: string;
	language_code: LanguageCode;
	language_label: string;
	song_types: SongTypeId[];
	songs: AppSong[];
}

export const SONG_TYPE_LABELS: Record<SongTypeId, string> = {
	hymn: 'Hymn',
	praise: 'Praise',
	worship: 'Worship',
	chorus: 'Chorus',
	other: 'Other',
};

export const DEFAULT_COLLECTION_ID = 'hymnes-rw';
export const ENABLE_COLLECTION_CATALOG = true;
export const ENABLE_COLLECTION_FILTERS = false;

const buildSongId = (collectionId: string, songNumber: number) => `${collectionId}:${songNumber}`;

const buildCollectionSongs = (
	songs: BaseSong[],
	collectionId: string,
	collectionName: string,
	libraryName: string,
	languageCode: LanguageCode,
	languageLabel: string
): AppSong[] => songs.map((song) => ({
	...song,
	song_id: buildSongId(collectionId, song.song_number),
	collection_id: collectionId,
	collection_name: collectionName,
	library_name: libraryName,
	language_code: languageCode,
	language_label: languageLabel,
	song_type_id: 'hymn',
	song_type_label: SONG_TYPE_LABELS.hymn,
}));

const hymnesRwSongs: AppSong[] = buildCollectionSongs(
	songsRwData as BaseSong[],
	'hymnes-rw',
	'Hymnes et Cantiques',
	'Hymnes et Cantiques',
	'rw',
	'Kinyarwanda'
);

const hymnesFrSongs: AppSong[] = buildCollectionSongs(
	songsFrData as BaseSong[],
	'hymnes-fr',
	'Hymnes et Cantiques',
	'Hymnes et Cantiques',
	'fr',
	'French'
);

const hymnesEnSongs: AppSong[] = buildCollectionSongs(
	songsEnData as BaseSong[],
	'hymnes-en',
	'Hymns for the Little Flock',
	'Hymns for the Little Flock',
	'en',
	'English'
);

const hymnesEeSongs: AppSong[] = buildCollectionSongs(
	songsEeData as BaseSong[],
	'hymnes-ee',
	'Hymnes et Cantiques',
	'Hymnes et Cantiques',
	'ee',
	'Eʋegbe'
);

const hymnesDeSongs: AppSong[] = buildCollectionSongs(
	songsDeData as BaseSong[],
	'hymnes-de',
	'Hymnes et Cantiques',
	'Hymnes et Cantiques',
	'de',
	'Deutsch'
);

const hymnesSwSongs: AppSong[] = buildCollectionSongs(
	songsSwData as BaseSong[],
	'hymnes-sw',
	'Hymnes et Cantiques',
	'Hymnes et Cantiques',
	'sw',
	'Kiswahili'
);

export const COLLECTION_CATALOG: CollectionItem[] = [
	{
		id: 'hymnes-rw',
		name: 'Hymnes et Cantiques (RW)',
		library_name: 'Hymnes et Cantiques',
		description: 'Kinyarwanda collection',
		language_code: 'rw',
		language_label: 'Kinyarwanda',
		song_types: ['hymn'],
		songs: hymnesRwSongs,
	},
	{
		id: 'hymnes-fr',
		name: 'Hymnes et Cantiques (FR 1991)',
		library_name: 'Hymnes et Cantiques',
		description: 'French edition 1991',
		language_code: 'fr',
		language_label: 'French',
		song_types: ['hymn'],
		songs: hymnesFrSongs,
	},
	{
		id: 'hymnes-en',
		name: 'Little Flock (EN 1881)',
		library_name: 'Hymns for the Little Flock',
		description: 'English Little Flock edition',
		language_code: 'en',
		language_label: 'English',
		song_types: ['hymn'],
		songs: hymnesEnSongs,
	},
	{
		id: 'hymnes-ee',
		name: 'Hymnes et Cantiques (EE)',
		library_name: 'Hymnes et Cantiques',
		description: 'Ewe edition (Togo)',
		language_code: 'ee',
		language_label: 'Eʋegbe',
		song_types: ['hymn'],
		songs: hymnesEeSongs,
	},
	{
		id: 'hymnes-de',
		name: 'Hymnes et Cantiques (DE)',
		library_name: 'Hymnes et Cantiques',
		description: 'German edition (Deutsch)',
		language_code: 'de',
		language_label: 'Deutsch',
		song_types: ['hymn'],
		songs: hymnesDeSongs,
	},
	{
		id: 'hymnes-sw',
		name: 'Hymnes et Cantiques (SW)',
		library_name: 'Hymnes et Cantiques',
		description: 'Swahili edition (Kiswahili, East Africa)',
		language_code: 'sw',
		language_label: 'Kiswahili',
		song_types: ['hymn'],
		songs: hymnesSwSongs,
	},
];

export const getCollections = (): CollectionItem[] =>
	ENABLE_COLLECTION_CATALOG
		? COLLECTION_CATALOG.filter(collection => collection.songs.length > 0)
		: COLLECTION_CATALOG.filter(collection => collection.id === DEFAULT_COLLECTION_ID);

export const getCollectionById = (collectionId: string): CollectionItem | undefined =>
	getCollections().find(collection => collection.id === collectionId);

export const getAllSongs = (): AppSong[] =>
	getCollections().flatMap(collection => collection.songs);

export const getSongById = (songId: string): AppSong | undefined =>
	getAllSongs().find(song => song.song_id === songId);

export const getLanguageNavOptions = () =>
	getCollections().map(collection => ({
		language_code: collection.language_code,
		language_label: collection.language_label,
		collection_id: collection.id,
	}));

export const getSongTypeOptions = (collectionId: string) => {
	const collection = getCollectionById(collectionId);
	if (!collection) {
		return [];
	}

	return collection.song_types.map(songTypeId => ({
		id: songTypeId,
		label: SONG_TYPE_LABELS[songTypeId],
	}));
};
