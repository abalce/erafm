<script lang="ts">
	import { untrack } from 'svelte';
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
	import { SvelteSet } from 'svelte/reactivity';
	import { ApiError, getForgotten, setHidden, type Forgotten } from '#lib/api.ts';
	import {
		formatCount,
		formatDate,
		formatMonthRange,
		formatNumber,
		formatPlays
	} from '#lib/format.ts';
	import ImportProgress from '#lib/ImportProgress.svelte';
	import { canRetry, errorMessage, waitsForImport } from '#lib/messages.ts';
	import {
		importingPlayer,
		setPlayer,
		youtubeSearch,
		type PlayerState
	} from '#lib/player.svelte.ts';
	import Sparkline from '#lib/Sparkline.svelte';

	interface Props {
		nick: string;
	}

	let { nick }: Props = $props();

	type View =
		| { kind: 'loading' }
		| { kind: 'importing'; progress: number }
		| { kind: 'ready'; data: Forgotten }
		| { kind: 'error'; code: string };

	let view = $state<View>({ kind: 'loading' });
	let attempt = $state(0);
	// Ukryci w tej wizycie: w miejscu karty zostaje pasek z „Cofnij”
	const hiddenNow = new SvelteSet<number>();
	// Błąd ukrywania albo przywracania, pokazywany nad listą
	let actionError = $state<string | null>(null);

	$effect(() => {
		const current = nick;
		void attempt;
		let cancelled = false;
		view = { kind: 'loading' };
		// untrack: czyszczenie zbioru nie może uruchamiać efektu od nowa
		untrack(() => hiddenNow.clear());
		getForgotten(current)
			.then((data) => {
				if (!cancelled) view = { kind: 'ready', data };
			})
			.catch((error: unknown) => {
				if (cancelled) return;
				const code = error instanceof ApiError ? error.code : 'unknown_error';
				view = waitsForImport(code) ? { kind: 'importing', progress: 0 } : { kind: 'error', code };
			});
		return () => {
			cancelled = true;
		};
	});

	const codeOf = (error: unknown) => (error instanceof ApiError ? error.code : 'unknown_error');

	async function hide(artistId: number) {
		actionError = null;
		hiddenNow.add(artistId);
		try {
			await setHidden(nick, artistId, true);
		} catch (error) {
			hiddenNow.delete(artistId);
			actionError = errorMessage(codeOf(error));
		}
	}

	async function undo(artistId: number) {
		actionError = null;
		try {
			await setHidden(nick, artistId, false);
			hiddenNow.delete(artistId);
		} catch (error) {
			actionError = errorMessage(codeOf(error));
		}
	}

	// Przywrócony z sekcji „Ukryci” wraca na swoje miejsce w rankingu, więc pobieramy listę
	// od nowa (bez stanu „Ładowanie…”, żeby strona nie skakała)
	async function restore(artistId: number) {
		actionError = null;
		try {
			await setHidden(nick, artistId, false);
			const data = await getForgotten(nick);
			// Świeża lista z serwera już nie zawiera ukrytych w tej wizycie (są w „Ukrytych”)
			hiddenNow.clear();
			view = { kind: 'ready', data };
		} catch (error) {
			actionError = errorMessage(codeOf(error));
		}
	}

	// Wyszukiwanie artysty z jego najczęściej granym utworem: prosto do piosenki z tamtych czasów
	const listenQuery = (name: string, track: string | undefined) =>
		track ? `${name} ${track}` : name;

	// Pasek okna (w widoku „Zapomniani” ustawia go ta lista): ▶ gra pierwszego
	// zapomnianego, którego nie ukryto w tej wizycie
	function playerState(): Omit<PlayerState, 'route'> {
		if (view.kind === 'loading') return { status: 'Ładowanie…', counter: '', listen: null };
		if (view.kind === 'importing') return importingPlayer(view.progress);
		if (view.kind === 'error') return { status: 'Błąd', counter: '', listen: null };
		const first = view.data.items.find((item) => !hiddenNow.has(item.artist_id));
		const track = first?.top_tracks[0]?.name;
		return {
			status: 'Gotowe',
			counter: first
				? formatCount(view.data.candidates - hiddenNow.size, ['artysta', 'artystów', 'artystów'])
				: '',
			listen: first
				? {
						title: 'Zapomniany ulubieniec',
						label: track ? `${first.name} – ${track}` : first.name,
						query: listenQuery(first.name, track)
					}
				: null
		};
	}

	$effect(() => {
		setPlayer(page.route.id, playerState());
	});

	const year = (month: string) => month.slice(0, 4);
</script>

{#if view.kind === 'loading'}
	<p class="muted loading" role="status">Ładowanie…</p>
{:else if view.kind === 'importing'}
	<ImportProgress
		{nick}
		onprogress={(progress) => (view = { kind: 'importing', progress })}
		onready={() => attempt++}
		onerror={(code) => (view = { kind: 'error', code })}
	/>
{:else if view.kind === 'error'}
	<section class="problem">
		<p class="lead" role="alert">{errorMessage(view.code)}</p>
		<div class="actions">
			{#if canRetry(view.code)}
				<button class="button" type="button" onclick={() => attempt++}>Spróbuj ponownie</button>
			{/if}
		</div>
	</section>
{:else}
	{@const data = view.data}
	{@const count = data.candidates - hiddenNow.size}
	<section>
		{#if data.items.length > 0}
			<p class="summary">
				{formatCount(count, ['artysta', 'artystów', 'artystów'])} z dawnym szczytem i co najmniej pół
				roku przerwy{count > data.items.length
					? `, poniżej ${data.items.length} najmocniejszych przypadków`
					: ''}.
			</p>
		{:else}
			<p class="lead">Nikt tu jeszcze nie pasuje.</p>
			<p class="muted">
				Zapomniany ulubieniec to ktoś, kogo słuchano co najmniej 20 razy w 4 tygodnie, a potem przez
				pół roku aktywnego scrobblowania ani razu.
			</p>
		{/if}

		{#if actionError}
			<p class="error" role="alert">{actionError}</p>
		{/if}

		<ol class="cards">
			{#each data.items as item (item.artist_id)}
				{#if hiddenNow.has(item.artist_id)}
					<li class="hidden-bar">
						<span>Ukryto {item.name}</span>
						<button type="button" class="link" onclick={() => undo(item.artist_id)}>Cofnij</button>
					</li>
				{:else}
					<li class="card">
						<h3>{item.name}</h3>
						<p>
							Nie słuchane od {formatCount(item.days_since, ['dnia', 'dni', 'dni'])}
							<span class="muted">(ostatnio {formatDate(item.last_at)})</span>
						</p>
						<p class="muted">
							Szczyt: {formatMonthRange(item.peak_start, item.peak_end)}, {formatPlays(
								item.peak_plays
							)} w 4 tygodnie; razem {formatNumber(item.total_plays)}
						</p>

						<div class="chart">
							<Sparkline
								values={item.monthly}
								label="Odsłuchy {item.name} miesiąc po miesiącu: najwięcej {formatMonthRange(
									item.peak_start,
									item.peak_end
								)}, potem przerwa"
							/>
							<div class="years muted" aria-hidden="true">
								<span>{year(data.months[0])}</span>
								<span>{year(data.months[data.months.length - 1])}</span>
							</div>
						</div>

						{#if item.top_tracks.length > 0}
							<ol class="tracks">
								{#each item.top_tracks as track (track.name)}
									<li>
										<span class="track">{track.name}</span>
										<span class="muted">{formatPlays(track.plays)}</span>
									</li>
								{/each}
							</ol>
						{/if}

						<div class="buttons">
							<a
								href={youtubeSearch(listenQuery(item.name, item.top_tracks[0]?.name))}
								target="_blank"
								rel="external noopener noreferrer">Posłuchaj</a
							>
							<button type="button" class="link quiet" onclick={() => hide(item.artist_id)}
								>Nie pokazuj</button
							>
						</div>
					</li>
				{/if}
			{/each}
		</ol>

		{#if data.items.length > 0}
			<p class="dig">
				<a href="{resolve('/u/[nick]/odkrywaj', { nick })}?ziarna=zapomniani"
					>Odkryj nowych podobnych do tych artystów →</a
				>
			</p>
		{/if}

		{#if data.hidden.length > 0}
			<details class="hidden-list">
				<summary>Ukryci ({data.hidden.length})</summary>
				<ul>
					{#each data.hidden as artist (artist.artist_id)}
						<li>
							<span>{artist.name}</span>
							<button type="button" class="link" onclick={() => restore(artist.artist_id)}
								>Pokaż znowu</button
							>
						</li>
					{/each}
				</ul>
			</details>
		{/if}
	</section>
{/if}

<style>
	section {
		padding-top: var(--space-5);
	}

	.lead {
		font-size: 1.125rem;
	}

	.problem {
		max-width: 36rem;
	}

	.actions {
		margin-top: var(--space-5);
	}

	.summary {
		color: var(--text-muted);
	}

	.error {
		margin-top: var(--space-3);
		color: var(--danger);
	}

	/* dwie kolumny na komputerze, jedna na telefonie */
	.cards {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(min(100%, 22rem), 1fr));
		gap: var(--space-4);
		margin: var(--space-4) 0 0;
		padding: 0;
		list-style: none;
	}

	.card {
		display: flex;
		flex-direction: column;
		gap: var(--space-2);
		padding: var(--space-4);
		border: 1px solid var(--border);
		border-radius: var(--radius);
		background: var(--surface);
	}

	.card h3 {
		font-size: 1.25rem;
		overflow-wrap: anywhere;
	}

	.card p {
		font-size: 0.9375rem;
	}

	.chart {
		margin-top: var(--space-2);
	}

	.years {
		display: flex;
		justify-content: space-between;
		margin-top: var(--space-1);
		font-size: 0.75rem;
		font-variant-numeric: tabular-nums;
	}

	.tracks {
		margin: 0;
		padding: 0;
		list-style: none;
		font-size: 0.875rem;
	}

	.tracks li {
		display: flex;
		justify-content: space-between;
		gap: var(--space-3);
		padding: var(--space-1) 0;
	}

	.track {
		min-width: 0;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.tracks .muted {
		flex: none;
	}

	.buttons {
		display: flex;
		justify-content: space-between;
		align-items: center;
		margin-top: auto;
		padding-top: var(--space-2);
		font-size: 0.9375rem;
	}

	.link {
		padding: 0;
		border: none;
		background: none;
		color: var(--link);
		font: inherit;
		text-decoration: underline;
		cursor: pointer;
	}

	.link:hover {
		color: var(--link-hover);
	}

	.link.quiet {
		color: var(--text-muted);
	}

	.link.quiet:hover {
		color: var(--text);
	}

	.hidden-bar {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: var(--space-3);
		align-self: start;
		padding: var(--space-3) var(--space-4);
		border: 1px dashed var(--border);
		border-radius: var(--radius);
		color: var(--text-muted);
	}

	.dig {
		margin-top: var(--space-5);
		font-weight: 600;
	}

	.hidden-list {
		margin-top: var(--space-5);
		color: var(--text-muted);
	}

	.hidden-list summary {
		cursor: pointer;
	}

	.hidden-list ul {
		margin: var(--space-2) 0 0;
		padding: 0;
		list-style: none;
	}

	.hidden-list li {
		display: flex;
		gap: var(--space-3);
		padding: var(--space-1) 0;
	}
</style>
