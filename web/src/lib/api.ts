import { PUBLIC_API_URL } from '$app/env/public';

// Kształty odpowiedzi API; ich źródłem są modele Pydantic w backendzie
// (backend/src/backend/importer.py, stats.py, eras.py, today.py, duet.py, infection.py,
// compat.py, artist.py, friends.py, recommend.py, genre_eras.py i forgotten.py)

export type ImportState = 'pending' | 'running' | 'done' | 'failed';

export interface ImportStatus {
	username: string;
	display_name: string;
	status: ImportState;
	/** Procent zapisanych stron, 0-100 */
	progress: number;
	/** Kod błędu, gdy status to `failed` */
	error: string | null;
	/** Niepuste, gdy historia osoby jest już w bazie (nawet jeśli właśnie się odświeża) */
	last_synced_at: string | null;
}

export interface Totals {
	scrobbles: number;
	artists: number;
	tracks: number;
	first_scrobble_at: string | null;
}

export interface TopArtist {
	id: number;
	name: string;
	plays: number;
	image_url: string | null;
}

export interface TopTrack {
	id: number;
	name: string;
	artist_name: string;
	plays: number;
}

export interface MonthlyPlays {
	/** Pierwszy dzień miesiąca, np. `2024-03-01` */
	month: string;
	plays: number;
}

export interface UserStats {
	username: string;
	display_name: string;
	totals: Totals;
	top_artists: TopArtist[];
	top_tracks: TopTrack[];
	monthly: MonthlyPlays[];
}

export interface EraTrack {
	name: string;
	plays: number;
}

export interface FirstPlay {
	track_name: string;
	played_at: string;
}

/** Era albo epizod: okres, w którym jeden artysta przeważał nad resztą */
export interface Era {
	artist_id: number;
	artist_name: string;
	image_url: string | null;
	/** Poniedziałek pierwszego tygodnia, np. `2024-05-27` */
	start: string;
	/** Niedziela ostatniego tygodnia */
	end: string;
	plays: number;
	/** Udział artysty we wszystkich odsłuchach okresu, 0-1 */
	share: number;
	/** Pierwszy i ostatni odsłuch artysty w tym okresie (znaczniki czasu) */
	first_play_at: string;
	last_play_at: string;
	/** Do pięciu utworów, od najczęściej granego */
	top_tracks: EraTrack[];
	/** Pierwszy odsłuch artysty w całej historii */
	artist_first: FirstPlay;
}

/** Co najmniej kilka tygodni prawie bez słuchania */
export interface Silence {
	start: string;
	end: string;
}

export interface StreamArtist {
	id: number;
	name: string;
}

/** Udziały artystów tydzień po tygodniu (streamgraph pod osią er) */
export interface Streams {
	/** Kolejność wyznacza kolory: najpierw artyści z er, potem najczęściej słuchani */
	artists: StreamArtist[];
	/** Poniedziałki kolejnych tygodni */
	weeks: string[];
	/** `shares[artysta][tydzień]`, wygładzone, 0-1 */
	shares: number[][];
}

export interface UserEras {
	username: string;
	/** Zakres osi: od tygodnia pierwszego odsłuchu do bieżącego; null, gdy brak odsłuchów */
	start: string | null;
	end: string | null;
	/** Próg udziału użyty dla tej osoby */
	threshold: number;
	eras: Era[];
	episodes: Era[];
	silences: Silence[];
	streams: Streams;
}

export interface DayArtist {
	name: string;
	plays: number;
}

/** Ten sam dzień kalendarzowy w jednym z poprzednich lat */
export interface YearAgo {
	year: number;
	years_ago: number;
	/** np. `2023-11-20`; 29 lutego w roku nieprzestępnym to 28 lutego */
	day: string;
	plays: number;
	top_artists: DayArtist[];
	top_track: { name: string; artist_name: string; plays: number };
}

/** Artysta poznany w tym tygodniu kalendarzowym kilka lat temu */
export interface Anniversary {
	artist_id: number;
	artist_name: string;
	first_at: string;
	years_ago: number;
	first_track: string;
	total_plays: number;
}

export interface OnThisDay {
	username: string;
	date: string;
	/** Od najbliższego roku; tylko lata z odsłuchami */
	years: YearAgo[];
	anniversaries: Anniversary[];
}

/** Prawdopodobne zarażenie: `source` słuchał(a) artysty tuż przed pierwszym odsłuchem `target` */
export interface Infection {
	artist_id: number;
	artist_name: string;
	listeners: number | null;
	/** Waga niszowości: mniej znani artyści ważą więcej */
	weight: number;
	source_first_at: string;
	/** Odsłuchy zarażającej osoby w 90 dniach przed pierwszym odsłuchem zarażonej */
	source_plays: number;
	target_first_at: string;
	target_plays: number;
}

export interface InfectionSide {
	source: string;
	target: string;
	infections: Infection[];
	/** Suma wag */
	balance: number;
}

/** Artysta w jednym roku z udziałami w odsłuchach obu osób (0-1) */
export interface YearArtist {
	artist_id: number;
	name: string;
	share_first: number;
	share_second: number;
}

export interface YearCompat {
	year: number;
	/** 0-1 */
	similarity: number;
	shared_artists: number;
	plays_first: number;
	plays_second: number;
	/** Najczęściej słuchany artysta każdej osoby w tym roku */
	top_first: YearArtist | null;
	top_second: YearArtist | null;
	/** Artysta, który najbardziej łączył obie osoby; null, gdy nie było wspólnych */
	connecting: YearArtist | null;
}

export interface SharedArtist {
	artist_id: number;
	name: string;
	plays_first: number;
	plays_second: number;
}

export interface DisputedArtist {
	artist_id: number;
	name: string;
	plays: number;
	other_plays: number;
}

export interface Compatibility {
	first: string;
	second: string;
	/** Początek wspólnego okresu; null, gdy któraś osoba nie ma odsłuchów */
	since: string | null;
	similarity: number;
	shared_artists: number;
	years: YearCompat[];
	/** Od najbardziej łączącego */
	connecting: SharedArtist[];
	disputed_first: DisputedArtist[];
	disputed_second: DisputedArtist[];
}

export interface Duet {
	/** W kolejności z adresu */
	people: { username: string; display_name: string }[];
	/** Najpierw pierwsza → druga osoba, potem odwrotnie */
	infections: { sides: InfectionSide[] };
	compatibility: Compatibility;
}

/** Historia jednego artysty u jednej osoby */
export interface ArtistHistory {
	username: string;
	artist_id: number;
	name: string;
	listeners: number | null;
	image_url: string | null;
	/** 0, gdy osoba nie słuchała tego artysty */
	total_plays: number;
	first_at: string | null;
	last_at: string | null;
	first_track: string | null;
	/** Tylko tygodnie z odsłuchami (poniedziałki), od najstarszego */
	weeks: { week: string; plays: number }[];
}

/** Znajomy z Last.fm podpowiadany w formularzu duetu */
export interface FriendSuggestion {
	/** Małymi literami, gotowy do adresu */
	username: string;
	/** Pisownia z Last.fm */
	display_name: string;
	image_url: string | null;
	/** Historia jest już w bazie, więc duet otworzy się bez importu */
	in_erafm: boolean;
}

/** Pozycje suwaka „mainstream–nisza” w API */
export type Popularity = 'known' | 'all' | 'lesser' | 'niche';

/** Z czego liczone są rekomendacje: ostatnio słuchani albo zapomniani ulubieńcy („odkop stare”) */
export type SeedSource = 'recent' | 'forgotten';

export interface Recommendation {
	artist_id: number;
	name: string;
	listeners: number | null;
	score: number;
	/** Ziarna o największym wkładzie, od największego */
	because: string[];
}

export interface Recommendations {
	username: string;
	source: SeedSource;
	popularity: Popularity;
	tag: string | null;
	/** Ilu ostatnio słuchanych artystów służy za ziarna */
	seeds: number;
	/** Ile ziaren czeka jeszcze na pobranie podobnych artystów */
	pending: number;
	/** Kandydaci bez danych z Last.fm: widać ich tylko bez filtrów */
	missing_data: number;
	/** Najczęstsze tagi gatunkowe w puli kandydatów */
	tags: string[];
	items: Recommendation[];
}

/** Era gatunkowa: okres, w którym przeważał jeden gatunek (tag Last.fm) */
export interface GenreEra {
	tag: string;
	start: string;
	end: string;
	/** Odsłuchy przypisane gatunkowi w okresie (po ważeniu tagów) */
	plays: number;
	share: number;
	/** Artyści, którzy w tym okresie najbardziej „robili” ten gatunek */
	top_artists: { artist_id: number; name: string; plays: number }[];
}

export interface UserGenreEras {
	username: string;
	start: string | null;
	end: string | null;
	threshold: number;
	eras: GenreEra[];
	episodes: GenreEra[];
	silences: Silence[];
}

export interface ForgottenArtist {
	artist_id: number;
	name: string;
	image_url: string | null;
	total_plays: number;
	/** Odsłuchy w najlepszych 4 kolejnych tygodniach */
	peak_plays: number;
	/** Poniedziałek pierwszego tygodnia szczytu, w którym artysta grał */
	peak_start: string;
	/** Niedziela ostatniego tygodnia szczytu */
	peak_end: string;
	/** Ostatni odsłuch (znacznik czasu) */
	last_at: string;
	/** Dni kalendarzowe od ostatniego odsłuchu do ostatniego scrobbla osoby */
	days_since: number;
	score: number;
	top_tracks: { name: string; plays: number }[];
	/** Odsłuchy w miesiącach z `Forgotten.months`, ten sam indeks */
	monthly: number[];
}

/** Artyści, których kiedyś katowano, a od dawna się ich nie słucha */
export interface Forgotten {
	username: string;
	last_scrobble_at: string | null;
	/** Pierwsze dni miesięcy od pierwszego do ostatniego scrobbla osoby */
	months: string[];
	/** Wszyscy spełniający progi, bez ukrytych */
	candidates: number;
	items: ForgottenArtist[];
	/** Ukryci przez „Nie pokazuj”, od ostatnio ukrytego */
	hidden: { artist_id: number; name: string }[];
}

/** Błąd z API. `code` to kod w snake_case z backendu; polskie teksty są w `messages.ts`. */
export class ApiError extends Error {
	readonly code: string;
	readonly status: number;

	constructor(code: string, status: number) {
		super(code);
		this.code = code;
		this.status = status;
	}
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
	let response: Response;
	try {
		response = await fetch(`${PUBLIC_API_URL}/api${path}`, init);
	} catch {
		// fetch rzuca tylko wtedy, gdy nie udało się w ogóle połączyć
		throw new ApiError('api_unavailable', 0);
	}
	if (!response.ok) {
		let code = 'unknown_error';
		try {
			const body: unknown = await response.json();
			if (body && typeof body === 'object' && 'detail' in body && typeof body.detail === 'string') {
				code = body.detail;
			}
		} catch {
			// odpowiedź bez JSON-a: zostaje kod ogólny
		}
		throw new ApiError(code, response.status);
	}
	// 204: odpowiedź bez treści (np. ukrycie artysty)
	if (response.status === 204) return undefined as T;
	return (await response.json()) as T;
}

function userPath(nick: string): string {
	return `/users/${encodeURIComponent(nick)}`;
}

/** Zleca import albo odświeżenie historii i zwraca jego stan. Bezpieczne do wielokrotnego wołania. */
export function startSync(nick: string): Promise<ImportStatus> {
	return request(`${userPath(nick)}/sync`, { method: 'POST' });
}

export function getStatus(nick: string): Promise<ImportStatus> {
	return request(`${userPath(nick)}/status`);
}

export function getStats(nick: string): Promise<UserStats> {
	return request(`${userPath(nick)}/stats`);
}

export function getEras(nick: string): Promise<UserEras> {
	return request(`${userPath(nick)}/eras`);
}

/** „Tego dnia” na dziś albo na podany dzień (`RRRR-MM-DD`) */
export function getToday(nick: string, date?: string | null): Promise<OnThisDay> {
	const query = date ? `?date=${encodeURIComponent(date)}` : '';
	return request(`${userPath(nick)}/today${query}`);
}

export function getDuet(first: string, second: string): Promise<Duet> {
	return request(`/duet?u=${encodeURIComponent(`${first},${second}`)}`);
}

export function getArtist(nick: string, artistId: number): Promise<ArtistHistory> {
	return request(`${userPath(nick)}/artists/${artistId}`);
}

/** Znajomi osoby z Last.fm; najpierw osoby już w Erafm */
export function getFriends(nick: string): Promise<FriendSuggestion[]> {
	return request(`${userPath(nick)}/friends`);
}

export function getRecommendations(
	nick: string,
	popularity: Popularity,
	tag: string | null,
	seeds: SeedSource = 'recent'
): Promise<Recommendations> {
	const query = new URLSearchParams({ popularity, seeds });
	if (tag) query.set('tag', tag);
	return request(`${userPath(nick)}/recommendations?${query}`);
}

export function getGenreEras(nick: string): Promise<UserGenreEras> {
	return request(`${userPath(nick)}/genre-eras`);
}

export function getForgotten(nick: string): Promise<Forgotten> {
	return request(`${userPath(nick)}/forgotten`);
}

/** „Nie pokazuj” (`hidden: true`) albo jego cofnięcie */
export function setHidden(nick: string, artistId: number, hidden: boolean): Promise<void> {
	return request(`${userPath(nick)}/hidden-artists/${artistId}`, {
		method: hidden ? 'POST' : 'DELETE'
	});
}
