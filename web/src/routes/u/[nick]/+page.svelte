<script lang="ts">
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
	import { ApiError, getStats, type UserStats } from '#lib/api.ts';
	import { formatDate, formatNumber, formatPlays } from '#lib/format.ts';
	import { watchImport } from '#lib/importWatch.ts';
	import { canRetry, errorMessage } from '#lib/messages.ts';
	import MonthlyChart from '#lib/MonthlyChart.svelte';
	import OnThisDay from '#lib/OnThisDay.svelte';
	import { setPlayer, type PlayerState } from '#lib/player.svelte.ts';
	import TopList from '#lib/TopList.svelte';

	type View =
		| { kind: 'loading' }
		| { kind: 'importing'; progress: number }
		| { kind: 'ready'; stats: UserStats; refreshing: boolean; refreshFailed: boolean }
		| { kind: 'error'; code: string };

	const nick = $derived(page.params.nick ?? '');
	let view: View = $state({ kind: 'loading' });
	// Zwiększenie licznika uruchamia całą ścieżkę od nowa (przycisk „Spróbuj ponownie”)
	let attempt = $state(0);

	$effect(() => {
		const current = nick;
		void attempt;

		let cancelled = false;
		let statsShown = false;
		// Statystyki pobieramy po każdym stanie `ready`; numer odrzuca odpowiedź, która
		// przyszła po nowszej (np. sprzed zakończenia odświeżania)
		let request = 0;
		view = { kind: 'loading' };

		const stop = watchImport(current, async (state) => {
			if (state.kind === 'importing') {
				view = { kind: 'importing', progress: state.progress };
			} else if (state.kind === 'error') {
				view = { kind: 'error', code: state.code };
			} else if (state.kind === 'ready') {
				const mine = ++request;
				try {
					const stats = await getStats(current);
					if (cancelled || mine !== request) return;
					statsShown = true;
					view = {
						kind: 'ready',
						stats,
						refreshing: state.refreshing,
						refreshFailed: state.refreshFailed
					};
				} catch (error) {
					// Gdy dane są już na ekranie, nieudane pobranie ich nie zasłania
					if (cancelled || statsShown) return;
					view = { kind: 'error', code: error instanceof ApiError ? error.code : 'unknown_error' };
				}
			}
		});

		return () => {
			cancelled = true;
			stop();
		};
	});

	// Pasek statusu okna i przycisk ▶ (najczęściej grany utwór)
	function playerState(view: View): Omit<PlayerState, 'route'> {
		switch (view.kind) {
			case 'loading':
				return { status: 'Łączenie z Last.fm…', counter: '', listen: null };
			case 'importing':
				return { status: `Pobieranie historii… ${view.progress}%`, counter: '', listen: null };
			case 'error':
				return { status: 'Błąd', counter: '', listen: null };
			case 'ready': {
				const top = view.stats.top_tracks[0];
				return {
					status: view.refreshing
						? 'Sprawdzanie nowych odsłuchów…'
						: view.refreshFailed
							? 'Dane z ostatniego udanego pobrania'
							: 'Gotowe',
					counter: formatPlays(view.stats.totals.scrobbles),
					listen: top
						? {
								title: 'Najczęściej grane',
								label: `${top.artist_name} – ${top.name}`,
								query: `${top.artist_name} ${top.name}`
							}
						: null
				};
			}
		}
	}

	$effect(() => {
		setPlayer(page.route.id, playerState(view));
	});
</script>

<svelte:head>
	<title>{nick} · Erafm</title>
</svelte:head>

{#if view.kind === 'loading'}
	<p class="muted loading" role="status">Ładowanie…</p>
{:else if view.kind === 'importing'}
	<section class="importing">
		<h1>{nick}</h1>
		<p class="lead">Pobieramy historię odsłuchów z Last.fm.</p>
		<div class="progress-row">
			<progress max="100" value={view.progress} aria-label="Postęp importu"></progress>
			<span class="percent" role="status">{view.progress}%</span>
		</div>
		<p class="muted">
			Cała historia to zwykle kilka minut. Możesz zostawić tę kartę otwartą albo wrócić później pod
			ten sam adres.
		</p>
	</section>
{:else if view.kind === 'ready'}
	{@const stats = view.stats}
	{@const totals = stats.totals}
	<div class="layout" class:solo={totals.scrobbles === 0}>
		<div class="main">
			<header>
				<p class="eyebrow">Profil Last.fm</p>
				<h1>{stats.display_name}</h1>
				{#if view.refreshing}
					<p class="muted note" role="status">Sprawdzamy, czy doszły nowe odsłuchy…</p>
				{:else if view.refreshFailed}
					<p class="muted note" role="status">
						Nie udało się pobrać najnowszych odsłuchów. Pokazujemy dane z ostatniego udanego
						pobrania.
					</p>
				{/if}
			</header>

			<dl class="totals">
				<div class="stat">
					<dt class="eyebrow">Odsłuchy</dt>
					<dd>{formatNumber(totals.scrobbles)}</dd>
				</div>
				<div class="stat">
					<dt class="eyebrow">Artyści</dt>
					<dd>{formatNumber(totals.artists)}</dd>
				</div>
				<div class="stat">
					<dt class="eyebrow">Utwory</dt>
					<dd>{formatNumber(totals.tracks)}</dd>
				</div>
				<div class="stat">
					<dt class="eyebrow">Pierwszy odsłuch</dt>
					<dd class="date">
						{totals.first_scrobble_at ? formatDate(totals.first_scrobble_at) : 'brak'}
					</dd>
				</div>
			</dl>

			{#if totals.scrobbles === 0}
				<p class="muted">To konto nie ma jeszcze żadnych odsłuchów na Last.fm.</p>
			{:else}
				<!-- ?date=RRRR-MM-DD w adresie pokazuje inny dzień, np. na pokaz -->
				<OnThisDay {nick} date={page.url.searchParams.get('date')} />

				<section>
					<h2>Odsłuchy miesiąc po miesiącu</h2>
					<MonthlyChart data={stats.monthly} />
				</section>
			{/if}
		</div>

		{#if totals.scrobbles > 0}
			<!-- Panel jak lista utworów w odtwarzaczu: na komputerze po prawej, na telefonie pod treścią -->
			<aside class="playlist" aria-label="Najczęściej słuchane">
				<section>
					<h2>Najczęściej słuchani artyści</h2>
					<TopList
						items={stats.top_artists.map((artist) => ({
							id: artist.id,
							name: artist.name,
							plays: artist.plays,
							imageUrl: artist.image_url
						}))}
					/>
				</section>
				<section>
					<h2>Najczęściej słuchane utwory</h2>
					<TopList
						items={stats.top_tracks.map((track) => ({
							id: track.id,
							name: track.name,
							detail: track.artist_name,
							plays: track.plays
						}))}
					/>
				</section>
			</aside>
		{/if}
	</div>
{:else}
	<section class="problem">
		<h1>{nick}</h1>
		<p class="lead" role="alert">{errorMessage(view.code)}</p>
		<div class="actions">
			{#if canRetry(view.code)}
				<button class="button" type="button" onclick={() => attempt++}>Spróbuj ponownie</button>
			{/if}
			<a href={resolve('/')}>Wpisz inny nick</a>
		</div>
	</section>
{/if}

<style>
	h1 {
		font-size: clamp(1.75rem, 6cqi, 2.75rem);
		overflow-wrap: anywhere;
	}

	h2 {
		margin-bottom: var(--space-4);
		font-size: 1.25rem;
	}

	/* Treść i panel z listami obok siebie, gdy ekran jest szeroki */
	.layout {
		display: grid;
		grid-template-columns: minmax(0, 1fr) 20rem;
		gap: var(--space-5);
		align-items: start;
	}

	.layout.solo {
		grid-template-columns: minmax(0, 1fr);
	}

	@container screen (max-width: 46rem) {
		.layout {
			grid-template-columns: minmax(0, 1fr);
		}
	}

	.main section {
		padding-top: var(--space-5);
	}

	.note {
		margin-top: var(--space-2);
	}

	.playlist {
		display: flex;
		flex-direction: column;
		gap: var(--space-5);
		padding: var(--space-3);
		border: 1px solid #2a2e36;
		border-radius: var(--radius);
		/* Góra lekko przejrzysta: prześwituje przez nią wizualizacja okna */
		background: linear-gradient(rgb(20 22 28 / 0.75), #0a0b0e 24rem);
	}

	/* Nagłówek listy jak błyszczący pasek nad playlistą */
	.playlist h2 {
		margin-bottom: var(--space-2);
		padding: var(--space-1) var(--space-3);
		border: 1px solid var(--glass-edge);
		border-radius: 3px;
		background: var(--glass);
		color: var(--glass-text);
		font-family: var(--font-body);
		font-size: 0.875rem;
		text-shadow: 0 1px 1px #000000;
	}

	.lead {
		margin-top: var(--space-3);
		font-size: 1.125rem;
	}

	.importing,
	.problem {
		max-width: 36rem;
	}

	.progress-row {
		display: flex;
		align-items: center;
		gap: var(--space-4);
		margin: var(--space-5) 0 var(--space-4);
	}

	progress {
		flex: 1;
		height: 0.875rem;
		border: 1px solid var(--border-strong);
		border-radius: 3px;
		background: var(--surface-raised);
		overflow: hidden;
		appearance: none;
	}

	progress::-webkit-progress-bar {
		background: var(--surface-raised);
	}

	/* Zielone kratki jak pasek postępu z tamtych lat */
	progress::-webkit-progress-value {
		background: repeating-linear-gradient(90deg, var(--accent) 0 8px, transparent 8px 10px);
		transition: width 0.4s ease;
	}

	progress::-moz-progress-bar {
		background: repeating-linear-gradient(90deg, var(--accent) 0 8px, transparent 8px 10px);
	}

	/* Przy „ogranicz ruch” pasek przeskakuje do nowego procentu zamiast płynąć */
	@media (prefers-reduced-motion: reduce) {
		progress::-webkit-progress-value {
			transition: none;
		}
	}

	.percent {
		min-width: 3.5ch;
		font-variant-numeric: tabular-nums;
		font-weight: 700;
		text-align: right;
	}

	.totals {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(8rem, 1fr));
		gap: var(--space-3);
		margin: var(--space-5) 0 0;
	}

	.stat {
		display: flex;
		flex-direction: column;
		gap: var(--space-1);
		padding: var(--space-3);
		border: 1px solid var(--border);
		border-radius: var(--radius);
		/* Przyciemnione szkło nad wizualizacją okna */
		background: rgb(11 17 32 / 0.62);
		box-shadow: inset 0 1px 0 rgb(255 255 255 / 0.07);
	}

	dd {
		margin: 0;
		font-size: 1.75rem;
		font-weight: 700;
		font-variant-numeric: tabular-nums;
		line-height: 1.15;
	}

	dd.date {
		font-size: 0.9375rem;
		line-height: 1.3;
	}

	.actions {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: var(--space-5);
		margin-top: var(--space-5);
	}
</style>
