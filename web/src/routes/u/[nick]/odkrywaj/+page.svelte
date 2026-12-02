<script lang="ts">
	import { untrack } from 'svelte';
	import { goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
	import {
		ApiError,
		getRecommendations,
		type Popularity,
		type Recommendations,
		type SeedSource
	} from '#lib/api.ts';
	import ForgottenList from '#lib/ForgottenList.svelte';
	import { formatCount, formatList, formatListeners } from '#lib/format.ts';
	import ImportProgress from '#lib/ImportProgress.svelte';
	import { canRetry, errorMessage, waitsForImport } from '#lib/messages.ts';
	import {
		importingPlayer,
		setPlayer,
		youtubeSearch,
		type PlayerState
	} from '#lib/player.svelte.ts';

	// Co ile pytamy ponownie, gdy worker jeszcze pobiera podobnych artystów
	const POLL_MS = 3000;

	// Pozycje suwaka: polska nazwa w adresie, wartość w API i opis pasma
	const POSITIONS: { slug: string; value: Popularity; label: string; hint: string }[] = [
		{ slug: 'znani', value: 'known', label: 'Znani', hint: 'ponad 1 mln słuchaczy na Last.fm' },
		{ slug: 'wszyscy', value: 'all', label: 'Wszyscy', hint: 'bez względu na popularność' },
		{
			slug: 'mniej-znani',
			value: 'lesser',
			label: 'Mniej znani',
			hint: 'do 300 tys. słuchaczy na Last.fm'
		},
		{ slug: 'nisza', value: 'niche', label: 'Nisza', hint: 'do 100 tys. słuchaczy na Last.fm' }
	];

	const nick = $derived(page.params.nick ?? '');
	// Widok żyje w adresie (?widok=zapomniani), więc „wstecz” wraca do rekomendacji
	const mode = $derived(page.url.searchParams.get('widok') === 'zapomniani' ? 'forgotten' : 'new');
	// Wybór żyje w adresie: link można komuś wysłać, a „wstecz” cofa zmianę filtra
	const position = $derived(
		POSITIONS.find((p) => p.slug === page.url.searchParams.get('popularnosc')) ?? POSITIONS[1]
	);
	const tag = $derived(page.url.searchParams.get('tag')?.trim().toLowerCase() || null);
	// „Odkop stare”: rekomendacje z zapomnianych ulubieńców zamiast z ostatnich 90 dni
	const source: SeedSource = $derived(
		page.url.searchParams.get('ziarna') === 'zapomniani' ? 'forgotten' : 'recent'
	);

	type View =
		| { kind: 'loading' }
		| { kind: 'importing'; progress: number }
		| { kind: 'ready'; data: Recommendations; refreshing: boolean }
		| { kind: 'error'; code: string };

	let view = $state<View>({ kind: 'loading' });
	let attempt = $state(0);

	$effect(() => {
		// Zapomnianych pobiera ich własny komponent
		if (mode === 'forgotten') return;
		const current = nick;
		const popularity = position.value;
		const currentTag = tag;
		const seeds = source;
		void attempt;
		let cancelled = false;
		let timer: ReturnType<typeof setTimeout> | undefined;
		// Przy zmianie filtra stara lista zostaje na ekranie, przygaszona, do nowej odpowiedzi.
		// untrack: odczyt bieżącego widoku nie może uruchamiać efektu od nowa
		untrack(() => {
			view = view.kind === 'ready' ? { ...view, refreshing: true } : { kind: 'loading' };
		});

		async function load() {
			try {
				const data = await getRecommendations(current, popularity, currentTag, seeds);
				if (cancelled) return;
				view = { kind: 'ready', data, refreshing: false };
				// Worker dociąga podobnych artystów: lista dojdzie sama
				if (data.pending > 0) timer = setTimeout(load, POLL_MS);
			} catch (error) {
				if (cancelled) return;
				const code = error instanceof ApiError ? error.code : 'unknown_error';
				view = waitsForImport(code) ? { kind: 'importing', progress: 0 } : { kind: 'error', code };
			}
		}
		void load();

		return () => {
			cancelled = true;
			clearTimeout(timer);
		};
	});

	function choose(slug: string, nextTag: string | null, nextSource: SeedSource = source) {
		const parts = [];
		if (nextSource === 'forgotten') parts.push('ziarna=zapomniani');
		if (slug !== 'wszyscy') parts.push(`popularnosc=${slug}`);
		if (nextTag) parts.push(`tag=${encodeURIComponent(nextTag)}`);
		const suffix = parts.length > 0 ? `?${parts.join('&')}` : '';
		// resolve() zna tylko ścieżki, a wybór żyje w parametrach adresu, więc dokładamy je ręcznie;
		// reset: false zostawia przewinięcie i fokus na klikniętym przycisku
		// eslint-disable-next-line svelte/no-navigation-without-resolve
		goto(`${resolve('/u/[nick]/odkrywaj', { nick })}${suffix}`, { reset: false });
	}

	function showMode(next: 'new' | 'forgotten') {
		// Filtry rekomendacji nie dotyczą zapomnianych, więc przełączenie je zeruje
		const suffix = next === 'forgotten' ? '?widok=zapomniani' : '';
		// eslint-disable-next-line svelte/no-navigation-without-resolve
		goto(`${resolve('/u/[nick]/odkrywaj', { nick })}${suffix}`, { reset: false });
	}

	// Pasek okna: ▶ gra pierwszą propozycję. Zapomnianych obsługuje ich własny komponent
	function playerState(view: View): Omit<PlayerState, 'route'> {
		if (view.kind === 'loading') return { status: 'Ładowanie…', counter: '', listen: null };
		if (view.kind === 'importing') return importingPlayer(view.progress);
		if (view.kind === 'error') return { status: 'Błąd', counter: '', listen: null };
		const { items, pending } = view.data;
		const first = items[0];
		return {
			status: view.refreshing
				? 'Ładowanie…'
				: pending > 0
					? 'Szukamy podobnych artystów…'
					: 'Gotowe',
			counter:
				items.length > 0
					? formatCount(items.length, ['propozycja', 'propozycje', 'propozycji'])
					: '',
			listen: first ? { title: 'Polecane', label: first.name, query: first.name } : null
		};
	}

	$effect(() => {
		if (mode === 'new') setPlayer(page.route.id, playerState(view));
	});
</script>

<svelte:head>
	<title>Odkrywaj · {nick} · Erafm</title>
</svelte:head>

<section>
	<h1>{nick}</h1>
	<p class="lead">
		{mode === 'forgotten'
			? 'Artyści, których kiedyś słuchano bez przerwy, a potem przestano.'
			: source === 'forgotten'
				? 'Nowi artyści podobni do dawnych, zapomnianych ulubieńców tej osoby.'
				: 'Nowi artyści podobni do tego, czego ta osoba słucha ostatnio.'}
	</p>
	<div class="modes segmented" role="group" aria-label="Co odkrywać">
		<button type="button" aria-pressed={mode === 'new'} onclick={() => showMode('new')}>Nowi</button
		>
		<button type="button" aria-pressed={mode === 'forgotten'} onclick={() => showMode('forgotten')}
			>Zapomniani</button
		>
	</div>
</section>

{#if mode === 'forgotten'}
	<ForgottenList {nick} />
{:else if view.kind === 'loading'}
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
	<section class="controls">
		<!-- Inne ziarna to inna pula kandydatów, więc zmiana źródła zeruje filtr tagu -->
		<div class="sources" role="group" aria-label="Podobni do">
			<span class="muted">Podobni do:</span>
			<button
				type="button"
				class="chip"
				aria-pressed={source === 'recent'}
				onclick={() => choose(position.slug, null, 'recent')}>ostatnich 90 dni</button
			>
			<button
				type="button"
				class="chip"
				aria-pressed={source === 'forgotten'}
				onclick={() => choose(position.slug, null, 'forgotten')}>zapomnianych ulubieńców</button
			>
		</div>

		<div class="positions segmented" role="group" aria-label="Popularność artystów">
			{#each POSITIONS as option (option.slug)}
				<button
					type="button"
					aria-pressed={option.slug === position.slug}
					onclick={() => choose(option.slug, tag)}>{option.label}</button
				>
			{/each}
		</div>
		<p class="muted hint">{position.hint}</p>

		{#if data.tags.length > 0 || tag}
			<div class="tags" role="group" aria-label="Gatunek">
				<button
					type="button"
					class="chip"
					aria-pressed={tag === null}
					onclick={() => choose(position.slug, null)}>Wszystkie gatunki</button
				>
				{#each tag && !data.tags.includes(tag) ? [tag, ...data.tags] : data.tags as name (name)}
					<button
						type="button"
						class="chip"
						aria-pressed={name === tag}
						onclick={() => choose(position.slug, name === tag ? null : name)}>{name}</button
					>
				{/each}
			</div>
		{/if}
	</section>

	{#if data.pending > 0}
		<p class="muted" role="status">
			Szukamy podobnych do {data.pending} z {data.seeds}
			{source === 'forgotten' ? 'zapomnianych ulubieńców' : 'ostatnio słuchanych artystów'}. Lista
			uzupełni się sama.
		</p>
	{/if}

	<section class:refreshing={view.refreshing} aria-busy={view.refreshing}>
		{#if data.items.length > 0}
			<ol class="items">
				{#each data.items as item, i (item.artist_id)}
					<li class="appear">
						<span class="rank">{i + 1}</span>
						<div class="text">
							<p class="name">{item.name}</p>
							<p class="muted">
								{#if item.listeners !== null}
									<span>{formatListeners(item.listeners)}</span>
									<span aria-hidden="true">·</span>
								{/if}
								<span>podobny do: {formatList(item.because)}</span>
							</p>
						</div>
						<a
							class="listen"
							href={youtubeSearch(item.name)}
							target="_blank"
							rel="external noopener noreferrer">Posłuchaj</a
						>
					</li>
				{/each}
			</ol>
		{:else if source === 'forgotten' && data.seeds === 0}
			<p class="lead">
				Ta osoba nie ma jeszcze zapomnianych ulubieńców, więc nie ma czego odkopywać.
			</p>
		{:else if data.pending === 0}
			<p class="lead">Nic nie pasuje do tych filtrów.</p>
			{#if data.missing_data > 0}
				<p class="muted">
					Części artystów brakuje jeszcze danych z Last.fm (liczby słuchaczy i tagów). Zajrzyj za
					kwadrans.
				</p>
			{/if}
		{/if}
	</section>
{/if}

<style>
	section {
		padding-top: var(--space-5);
	}

	h1 {
		font-size: clamp(2rem, 6vw, 3rem);
		overflow-wrap: anywhere;
	}

	.lead {
		margin-top: var(--space-3);
		font-size: 1.125rem;
	}

	.problem {
		max-width: 36rem;
	}

	/* Wygląd przełączników i chipów jest wspólny, w app.css */
	.modes {
		margin-top: var(--space-4);
	}

	.actions {
		margin-top: var(--space-5);
	}

	.sources {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: var(--space-2);
		margin-bottom: var(--space-4);
	}

	/* cztery równe pola w jednym rzędzie, także na telefonie */
	.positions {
		display: grid;
		grid-template-columns: repeat(4, 1fr);
		max-width: 32rem;
	}

	.positions button {
		padding-inline: var(--space-1);
		font-size: 0.9375rem;
		white-space: nowrap;
	}

	.hint {
		margin-top: var(--space-2);
		font-size: 0.875rem;
	}

	.tags {
		display: flex;
		flex-wrap: wrap;
		gap: var(--space-2);
		margin-top: var(--space-4);
	}

	.refreshing {
		opacity: 0.5;
		transition: opacity 0.2s ease;
	}

	.items {
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.items li {
		display: flex;
		align-items: center;
		gap: var(--space-3);
		padding: var(--space-3) 0;
		border-bottom: 1px solid var(--border);
	}

	.rank {
		flex: none;
		width: 1.75rem;
		color: var(--text-muted);
		font-variant-numeric: tabular-nums;
		text-align: right;
	}

	.text {
		flex: 1;
		min-width: 0;
	}

	.name {
		font-weight: 600;
		overflow-wrap: anywhere;
	}

	.text .muted {
		font-size: 0.875rem;
		overflow-wrap: anywhere;
	}

	.listen {
		flex: none;
		font-size: 0.875rem;
	}
</style>
