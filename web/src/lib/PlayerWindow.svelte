<script lang="ts">
	import type { Snippet } from 'svelte';
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
	import favicon from '#lib/assets/favicon.svg';
	import { player, youtubeSearch } from '#lib/player.svelte.ts';

	// Okno odtwarzacza wokół każdej strony: pasek tytułu, rząd zakładek, czarny „ekran”
	// z treścią i pasek z przyciskami ⏮ ▶ ⏭ na dole. Wygląd w duchu czarnych, błyszczących
	// odtwarzaczy z połowy lat 2000, ale własny: bez cudzych logo i nazw.

	interface Props {
		/** Czyje zakładki pokazać; null na starcie i w Duecie bez nicku: okno bez zakładek */
		nick: string | null;
		children: Snippet;
	}

	let { nick, children }: Props = $props();

	const route = $derived(page.route.id ?? '');
	// Duet (formularz, wynik pary i widok artysty) to jedna zakładka. Na jej stronach link
	// prowadzi do bieżącej pary, a z pozostałych zakładek do formularza z tą osobą
	const duetHref = $derived.by(() => {
		const pair = route.startsWith('/duet') ? page.url.searchParams.get('u') : null;
		const nicks = pair ? pair.split(',').map((n) => n.trim()) : [nick ?? ''];
		return `${resolve('/duet')}?u=${nicks.map(encodeURIComponent).join(',')}`;
	});

	interface Tab {
		label: string;
		/** „page” na samej zakładce, „true” na jej podstronie (widok artysty w Duecie) */
		current: 'page' | 'true' | undefined;
		href: string;
	}

	const tabs: Tab[] = $derived(
		nick === null
			? []
			: [
					{
						label: 'Profil',
						current: route === '/u/[nick]' ? 'page' : undefined,
						href: resolve('/u/[nick]', { nick })
					},
					{
						label: 'Ery',
						current: route === '/u/[nick]/ery' ? 'page' : undefined,
						href: resolve('/u/[nick]/ery', { nick })
					},
					{
						label: 'Odkrywaj',
						current: route === '/u/[nick]/odkrywaj' ? 'page' : undefined,
						href: resolve('/u/[nick]/odkrywaj', { nick })
					},
					{
						label: 'Duet',
						current: route === '/duet' ? 'page' : route.startsWith('/duet/') ? 'true' : undefined,
						href: duetHref
					}
				]
	);

	const current = $derived(tabs.findIndex((tab) => tab.current !== undefined));
	const previous = $derived(current > 0 ? tabs[current - 1] : null);
	const next = $derived(current >= 0 && current < tabs.length - 1 ? tabs[current + 1] : null);
	// Ozdobny suwak nad przyciskami stoi przy zakładce, na której jesteśmy (bez zakładek: na początku)
	const progress = $derived(current >= 0 ? ((current + 0.5) / tabs.length) * 100 : 0);

	// Status ustawia strona; strona, która go nie ustawia, dostaje zwykłe „Gotowe”
	const own = $derived(player.route === page.route.id);
	const status = $derived(own && player.status ? player.status : 'Gotowe');
	const counter = $derived(own ? player.counter : '');
	const listen = $derived(own ? player.listen : null);
</script>

<div class="window">
	<div class="titlebar">
		<img src={favicon} alt="" width="16" height="16" />
		<span class="title">Erafm</span>
		{#if nick}
			<a class="who" href={resolve('/')} aria-label="Zmień osobę (teraz {nick})">
				<span class="who-nick">{nick}</span>
				<span class="who-change" aria-hidden="true">zmień</span>
			</a>
		{/if}
		<span class="caption" aria-hidden="true">
			<span class="cap min"></span>
			<span class="cap max"></span>
			<span class="cap close"></span>
		</span>
	</div>

	{#if tabs.length > 0}
		<!-- Zakładki w poziomym rzędzie, przyklejone u góry przy przewijaniu -->
		<nav class="tabs" aria-label="Podstrony profilu">
			<!-- Adresy w `tabs` są z resolve(); Duet dokleja ?u=nick, czego reguła nie rozpoznaje -->
			<!-- eslint-disable svelte/no-navigation-without-resolve -->
			<ul>
				{#each tabs as tab (tab.label)}
					<li>
						<a href={tab.href} aria-current={tab.current}>{tab.label}</a>
					</li>
				{/each}
			</ul>
			<!-- eslint-enable svelte/no-navigation-without-resolve -->
		</nav>
	{/if}

	<main class="screen">
		<!-- Wizualizacja jak w odtwarzaczach: dwa rozmyte wiry kręcące się w przeciwne strony -->
		<div class="visual" aria-hidden="true">
			<span class="swirl mist"></span>
			<span class="swirl rays"></span>
		</div>
		{@render children()}
	</main>

	<div class="transport">
		<!-- Bez zakładek (start) linia jest pusta, jak w odtwarzaczu, w którym nic nie gra -->
		<div class="seek" aria-hidden="true" style:--progress="{progress}%">
			{#if current >= 0}
				<span class="fill"></span>
				<span class="thumb"></span>
			{/if}
		</div>

		<div class="controls">
			<!-- Wyświetlacz: co najczęściej grane, a pod spodem status strony i licznik; przyklejony
			     razem z przyciskami, więc np. procent importu widać bez przewijania -->
			<div class="info">
				{#if listen}
					<p class="now"><span class="soft">{listen.title}:</span> {listen.label}</p>
				{/if}
				<p class="display">
					<span class="status">{status}</span>
					{#if counter}<span class="counter">{counter}</span>{/if}
				</p>
			</div>

			<!-- Jak wyżej: poprzednia i następna to zakładki z `tabs` -->
			<!-- eslint-disable svelte/no-navigation-without-resolve -->
			<div class="capsule">
				{#if previous}
					<a
						class="round small"
						href={previous.href}
						aria-label="Poprzednia zakładka: {previous.label}"
					>
						<svg viewBox="0 0 16 16" aria-hidden="true"
							><rect x="2" y="3" width="2" height="10" /><path d="M14 3v10L5 8z" /></svg
						>
					</a>
				{:else}
					<button class="round small" type="button" disabled aria-label="Poprzednia zakładka">
						<svg viewBox="0 0 16 16" aria-hidden="true"
							><rect x="2" y="3" width="2" height="10" /><path d="M14 3v10L5 8z" /></svg
						>
					</button>
				{/if}

				{#if listen}
					<a
						class="round play"
						href={youtubeSearch(listen.query)}
						target="_blank"
						rel="external noopener noreferrer"
						aria-label="Posłuchaj na YouTube: {listen.label}"
					>
						<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M5 2.5v11L14 8z" /></svg>
					</a>
				{:else}
					<button class="round play" type="button" disabled aria-label="Posłuchaj">
						<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M5 2.5v11L14 8z" /></svg>
					</button>
				{/if}

				{#if next}
					<a class="round small" href={next.href} aria-label="Następna zakładka: {next.label}">
						<svg viewBox="0 0 16 16" aria-hidden="true"
							><path d="M2 3v10l9-5z" /><rect x="12" y="3" width="2" height="10" /></svg
						>
					</a>
				{:else}
					<button class="round small" type="button" disabled aria-label="Następna zakładka">
						<svg viewBox="0 0 16 16" aria-hidden="true"
							><path d="M2 3v10l9-5z" /><rect x="12" y="3" width="2" height="10" /></svg
						>
					</button>
				{/if}
			</div>
			<!-- eslint-enable svelte/no-navigation-without-resolve -->

			<div class="volume" aria-hidden="true">
				<svg viewBox="0 0 16 16"><path d="M2 6h3l4-3v10l-4-3H2z" /></svg>
				<span class="level"></span>
			</div>
		</div>
	</div>
</div>

<style>
	/* Okno wypełnia wysokość strony, więc przy krótkiej treści pasek z przyciskami i tak
	   stoi na dole, jak w prawdziwym odtwarzaczu */
	.window {
		display: flex;
		flex: 1;
		flex-direction: column;
		padding: 0 3px;
		border: 1px solid #3c4049;
		border-radius: 8px 8px 6px 6px;
		/* Boki okna: wąska rama z tego samego szkła co paski */
		background: linear-gradient(90deg, #17191d, #24272d 50%, #17191d);
		/* Cień i słaba poświata, jakby ekran rzucał na pulpit zielone i niebieskie światło */
		box-shadow:
			0 18px 40px rgb(0 0 0 / 0.7),
			-70px -30px 160px -30px rgb(60 232 60 / 0.18),
			70px 50px 180px -30px rgb(110 130 255 / 0.22);
		overflow: clip;
	}

	/* Pasek tytułu: ciemniejszy od zakładek, bez odbicia, żeby oba paski się nie zlewały */
	.titlebar {
		display: flex;
		align-items: center;
		gap: var(--space-2);
		min-height: 2rem;
		margin: 0 -3px;
		padding: 0 var(--space-2) 0 var(--space-3);
		border-bottom: 1px solid #000000;
		background: linear-gradient(#2a2d34, #15171b);
		color: var(--glass-text);
		font-family: var(--font-display);
		font-size: 0.875rem;
		font-weight: 700;
	}

	.title {
		flex: none;
	}

	/* Kto teraz jest w oknie; kliknięcie wraca do wpisywania nicku */
	.who {
		display: inline-flex;
		align-items: center;
		gap: var(--space-2);
		min-width: 0;
		margin-left: var(--space-1);
		padding: 1px var(--space-3);
		border: 1px solid var(--glass-edge);
		border-radius: 999px;
		background: linear-gradient(#2c2f36, #0f1013);
		box-shadow: inset 0 1px 0 rgb(255 255 255 / 0.12);
		color: var(--glass-text);
		font-family: var(--font-body);
		font-size: 0.8125rem;
		text-decoration: none;
		transition: var(--glow-transition);
	}

	.who:hover {
		border-color: var(--glow-line);
		box-shadow:
			inset 0 1px 0 rgb(255 255 255 / 0.12),
			0 0 8px var(--glow);
		color: #ffffff;
	}

	.who-nick {
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.who-change {
		flex: none;
		color: var(--glass-text-soft);
		font-weight: 400;
	}

	.who-change::after {
		content: ' ▾';
	}

	.caption {
		display: flex;
		flex: none;
		gap: 3px;
		margin-left: auto;
	}

	.cap {
		position: relative;
		width: 1.375rem;
		height: 1.125rem;
		border: 1px solid #50555f;
		border-radius: 4px;
		background: linear-gradient(#4a4e57, #2a2d33 50%, #16181c 51%, #23262c);
		box-shadow: inset 0 1px 0 rgb(255 255 255 / 0.15);
	}

	.cap.close {
		width: 1.875rem;
		border-color: #6e2416;
		background: linear-gradient(#d4705a, #a83420 50%, #811d0f 51%, #a32c1a);
	}

	.cap::before,
	.cap::after {
		position: absolute;
		content: '';
		background: #ffffff;
	}

	.min::before {
		bottom: 4px;
		left: 50%;
		width: 8px;
		height: 2px;
		translate: -50% 0;
	}

	.max::before {
		inset: 3px 5px;
		border: 1px solid #ffffff;
		border-top-width: 2px;
		background: none;
	}

	.close::before,
	.close::after {
		top: 50%;
		left: 50%;
		width: 10px;
		height: 2px;
		translate: -50% -50%;
		rotate: 45deg;
	}

	.close::after {
		rotate: -45deg;
	}

	/* Zakładki: rząd na czarnym szkle, aktywna świeci jak niebieska pigułka */
	.tabs {
		position: sticky;
		top: 0;
		z-index: 3;
		margin: 0 -3px;
		padding: 5px var(--space-3);
		border-top: 1px solid rgb(255 255 255 / 0.08);
		border-bottom: 1px solid #000000;
		background: var(--glass);
	}

	.tabs ul {
		display: flex;
		flex-wrap: wrap;
		gap: var(--space-1);
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.tabs a {
		display: block;
		padding: 5px var(--space-4);
		border-radius: 999px;
		color: var(--glass-text);
		font-size: 0.875rem;
		font-weight: 700;
		text-decoration: none;
		text-shadow: 0 1px 1px #000000;
		white-space: nowrap;
		transition: var(--glow-transition);
	}

	.tabs a:hover {
		background: rgb(255 255 255 / 0.08);
		box-shadow: inset 0 0 0 1px rgb(255 255 255 / 0.25);
		color: #ffffff;
	}

	.tabs a[aria-current] {
		background: var(--primary);
		box-shadow:
			inset 0 0 0 1px var(--primary-edge),
			inset 0 2px 0 -1px rgb(255 255 255 / 0.45),
			0 0 10px var(--glow);
		color: var(--on-primary);
		text-shadow: 0 1px 2px rgb(0 0 0 / 0.7);
	}

	/* Przy przejściu między zakładkami (wygląd w app.css) ekran się przenika, paski okna stoją,
	   a pigułka przejeżdża do nowej zakładki. Przy „ogranicz ruch” całe okno tylko się przenika */
	@media (prefers-reduced-motion: no-preference) {
		.tabs {
			view-transition-name: tabs;
		}

		.tabs a[aria-current] {
			view-transition-name: active-tab;
		}

		.transport {
			view-transition-name: transport;
		}
	}

	.screen {
		position: relative;
		isolation: isolate;
		flex: 1;
		min-height: 26rem;
		padding: var(--space-5);
		border: 1px solid #000000;
		border-top: none;
		background: var(--bg);
		container: screen / inline-size;
		/* Napisy u góry ekranu leżą na wizualizacji: ciemna otoczka wokół liter trzyma kontrast
		   (według WCAG szeroka otoczka liczy się jako tło tekstu). Dziedziczą ją wszystkie
		   napisy na ekranie, bo każda strona ma u góry co innego; na czerni otoczki nie widać,
		   a przyciski i chipy ustawiają własny cień */
		text-shadow:
			0 0 1px #000000,
			0 0 3px #000000,
			0 0 6px #000000,
			0 0 10px #000000,
			0 0 18px rgb(0 0 0 / 0.7);
	}

	/* Wszystko, co strona wstawia prosto na ekran (dane po załadowaniu, komunikat, formularz),
	   pojawia się łagodnie (animacja appear z app.css). :where() zeruje wagę tej reguły, więc
	   klasa ze strony, np. .loading z opóźnieniem, wygrywa */
	:where(.screen) > :global(*) {
		animation: appear 0.25s ease-out backwards;
	}

	/* Wizualizacja: przygaszona, u góry ekranu, zanika w czerń, zanim zaczną się wykresy */
	.visual {
		position: absolute;
		inset: 0 0 auto;
		z-index: -1;
		height: 22rem;
		overflow: hidden;
		opacity: 0.9;
		pointer-events: none;
		mask-image: linear-gradient(#000000 30%, transparent);
	}

	.swirl {
		position: absolute;
		top: 30%;
		left: 62%;
		width: min(50rem, 150cqi);
		aspect-ratio: 1;
		border-radius: 50%;
		translate: -50% -50%;
		animation: spin 60s linear infinite;
	}

	/* Jasne smugi wokół ciemnego środka */
	.rays {
		background: repeating-conic-gradient(
			rgb(175 190 255 / 0.75) 0deg 2deg,
			transparent 2deg 7deg,
			rgb(120 140 255 / 0.5) 7deg 9deg,
			transparent 9deg 16deg
		);
		filter: blur(5px);
		mask-image: radial-gradient(closest-side, transparent 18%, #000000 32% 52%, transparent 80%);
	}

	/* Zielono-niebieska mgła, która kręci się wolniej i w drugą stronę */
	.mist {
		background: conic-gradient(
			from 40deg,
			rgb(60 232 60 / 0.5),
			transparent 22%,
			rgb(90 130 255 / 0.5) 45%,
			transparent 63%,
			rgb(60 232 60 / 0.4) 82%,
			rgb(60 232 60 / 0.5)
		);
		filter: blur(40px);
		mask-image: radial-gradient(closest-side, transparent 12%, #000000 45%, transparent 92%);
		animation-duration: 95s;
		animation-direction: reverse;
	}

	@keyframes spin {
		to {
			rotate: 1turn;
		}
	}

	@media (prefers-reduced-motion: reduce) {
		.swirl {
			animation: none;
		}
	}

	/* Pasek z przyciskami: przyklejony do dołu widoku, gdy okno jest dłuższe niż ekran */
	.transport {
		--pad: var(--space-4);

		position: sticky;
		bottom: 0;
		z-index: 2;
		margin: 0 -3px;
		padding: 0 var(--pad) var(--space-2);
		background: var(--glass);
	}

	/* Cienka świecąca linia na całą szerokość, jak pasek przewijania utworu */
	.seek {
		position: relative;
		height: 4px;
		margin: 0 calc(-1 * var(--pad)) var(--space-2);
		background: #050608;
		box-shadow: 0 1px 0 rgb(255 255 255 / 0.08);
	}

	.fill {
		position: absolute;
		inset: 0 auto 0 0;
		width: var(--progress);
		background: linear-gradient(90deg, #0b4fc0, var(--glow-line));
		box-shadow: 0 0 6px var(--glow);
		transition: width 0.3s ease;
	}

	.thumb {
		position: absolute;
		top: 50%;
		left: var(--progress);
		width: 0.75rem;
		height: 0.75rem;
		border: 1px solid var(--primary-edge);
		border-radius: 50%;
		background: radial-gradient(circle at 50% 30%, #ffffff, #8cc8ff 45%, #2a74d8);
		box-shadow: 0 0 6px var(--glow);
		translate: -50% -50%;
		transition: left 0.3s ease;
	}

	/* Przy „ogranicz ruch” suwak przeskakuje do nowej zakładki zamiast jechać (reguła stoi po
	   .fill i .thumb, bo przy tej samej wadze wygrywa późniejsza) */
	@media (prefers-reduced-motion: reduce) {
		.fill,
		.thumb {
			transition: none;
		}
	}

	.controls {
		display: grid;
		grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr);
		align-items: center;
		gap: var(--space-4);
	}

	.info {
		min-width: 0;
		font-size: 0.8125rem;
		line-height: 1.4;
	}

	.now,
	.display {
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.now {
		color: var(--glass-text);
	}

	.soft,
	.counter {
		color: var(--glass-text-soft);
	}

	.display {
		font-variant-numeric: tabular-nums;
	}

	.status {
		color: var(--accent);
	}

	.counter {
		margin-left: var(--space-3);
	}

	/* Podłużna szklana kapsuła z ⏮ ▶ ⏭; duży ▶ wystaje nad nią i pod nią */
	.capsule {
		display: flex;
		align-items: center;
		gap: var(--space-2);
		padding: 3px var(--space-3);
		border: 1px solid #3c414a;
		border-radius: 999px;
		background: linear-gradient(#25282e, #0c0d10);
		box-shadow:
			inset 0 1px 0 rgb(255 255 255 / 0.1),
			0 1px 0 rgb(255 255 255 / 0.06);
	}

	.round {
		display: grid;
		place-items: center;
		padding: 0;
		border: 1px solid #50555f;
		border-radius: 50%;
		background: radial-gradient(circle at 50% 25%, #686e79, #2b2f36 55%, #131518);
		box-shadow:
			inset 0 1px 0 rgb(255 255 255 / 0.25),
			0 1px 2px rgb(0 0 0 / 0.6);
		color: var(--glass-text);
		cursor: pointer;
		/* filter: ▶ pod kursorem jaśnieje */
		transition:
			var(--glow-transition),
			filter 0.15s ease;
	}

	.round svg {
		fill: currentColor;
		filter: drop-shadow(0 1px 0 rgb(0 0 0 / 0.7));
	}

	.round.small {
		width: 2rem;
		height: 2rem;
	}

	.round.small svg {
		width: 0.875rem;
		height: 0.875rem;
	}

	/* Niebieska szklana kula: mały odblask nad ikoną (nie pod nią, żeby biel miała kontrast)
	   i światło od dołu */
	.round.play {
		width: 3rem;
		height: 3rem;
		margin-block: -0.625rem;
		border-color: var(--primary-edge);
		background:
			radial-gradient(ellipse 30% 17% at 50% 15%, rgb(255 255 255 / 0.7), rgb(255 255 255 / 0)),
			radial-gradient(circle at 50% 80%, #2b86ec, #1556c4 55%, #0a3486);
		box-shadow:
			0 0 12px var(--glow),
			0 2px 4px rgb(0 0 0 / 0.6);
		color: #ffffff;
	}

	.round.play svg {
		width: 1.375rem;
		height: 1.375rem;
		translate: 2px 0;
		/* Ciemny obrys trzyma kontrast ikony także na jaśniejszym odblasku */
		filter: drop-shadow(0 1px 1px rgb(0 15 60 / 0.9)) drop-shadow(0 0 2px rgb(0 15 60 / 0.6));
	}

	a.round:hover {
		border-color: var(--glow-line);
		box-shadow:
			inset 0 1px 0 rgb(255 255 255 / 0.25),
			0 0 10px var(--glow);
		color: #ffffff;
	}

	a.round.play:hover {
		filter: brightness(1.12);
		box-shadow:
			0 0 18px rgb(74 168 255 / 0.85),
			0 2px 4px rgb(0 0 0 / 0.6);
	}

	.round:disabled {
		border-color: #33373f;
		background: radial-gradient(circle at 50% 25%, #3c4048, #1d2025 60%, #111316);
		box-shadow: none;
		color: #5d636e;
		cursor: default;
	}

	.round:disabled svg {
		filter: none;
	}

	.volume {
		display: flex;
		align-items: center;
		justify-self: end;
		gap: var(--space-2);
		color: var(--glass-text-soft);
	}

	.volume svg {
		width: 1rem;
		height: 1rem;
		fill: currentColor;
	}

	.level {
		position: relative;
		width: 4.5rem;
		height: 4px;
		border-radius: 999px;
		background: linear-gradient(90deg, #0b4fc0, var(--glow-line) 70%, #050608 70%);
		box-shadow: 0 1px 0 rgb(255 255 255 / 0.08);
	}

	.level::after {
		position: absolute;
		top: 50%;
		left: 70%;
		width: 0.625rem;
		height: 0.625rem;
		border-radius: 50%;
		background: radial-gradient(circle at 50% 30%, #ffffff, #aab3c2);
		box-shadow: 0 1px 2px rgb(0 0 0 / 0.7);
		translate: -50% -50%;
		content: '';
	}

	/* Telefon: węższe marginesy, mniejsze przyciski, a status ma miejsce obok kapsuły */
	@media (max-width: 47.99rem) {
		.tabs {
			padding: 4px var(--space-2);
		}

		.tabs a {
			padding: 4px var(--space-3);
		}

		.screen {
			min-height: 20rem;
			padding: var(--space-4) var(--space-3);
		}

		.transport {
			--pad: var(--space-2);

			padding-bottom: var(--space-1);
		}

		.controls {
			grid-template-columns: minmax(0, 1fr) auto;
			gap: var(--space-3);
		}

		.round.small {
			width: 1.75rem;
			height: 1.75rem;
		}

		.round.play {
			width: 2.5rem;
			height: 2.5rem;
			margin-block: -0.375rem;
		}

		/* Licznik powtarza kafelek z treści, a na wąskim ekranie zabierałby miejsce statusowi */
		.now,
		.counter,
		.volume {
			display: none;
		}
	}
</style>
