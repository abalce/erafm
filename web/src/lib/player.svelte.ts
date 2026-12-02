// Stan paska statusu i przycisku ▶ w oknie odtwarzacza (PlayerWindow). Ustawia go strona
// w oknie; `route` mówi, która, więc po przejściu na stronę, która nic nie ustawia, okno
// nie pokazuje cudzego statusu.

export interface Listen {
	/** Skąd ten utwór na tym ekranie, np. „Najczęściej grane”, „Ostatnia era” */
	title: string;
	/** Co gra, np. „przemek.pro – Akropol” */
	label: string;
	/** Fraza do wyszukania na YouTube */
	query: string;
}

export interface PlayerState {
	route: string | null;
	/** Lewa strona paska statusu, np. „Gotowe”, „Importowanie… 45%” */
	status: string;
	/** Prawa strona paska statusu, np. „55 028 odsłuchów” */
	counter: string;
	listen: Listen | null;
}

export const player: PlayerState = $state({ route: null, status: '', counter: '', listen: null });

export function setPlayer(route: string | null, next: Omit<PlayerState, 'route'>) {
	player.route = route;
	player.status = next.status;
	player.counter = next.counter;
	player.listen = next.listen;
}

/** Pasek okna w trakcie pierwszego importu: procent w statusie, ▶ wyszarzone */
export const importingPlayer = (progress: number): Omit<PlayerState, 'route'> => ({
	status: `Pobieranie historii… ${progress}%`,
	counter: '',
	listen: null
});

export const youtubeSearch = (query: string) =>
	`https://www.youtube.com/results?search_query=${encodeURIComponent(query)}`;
