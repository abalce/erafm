<script lang="ts">
	import { page } from '$app/state';
	import favicon from '#lib/assets/favicon.svg';
	import PlayerWindow from '#lib/PlayerWindow.svelte';
	import { isValidUsername } from '#lib/username.ts';
	import '../app.css';
	import type { LayoutProps } from './$types';

	let { children }: LayoutProps = $props();

	// Każda strona stoi w jednym oknie odtwarzacza, więc przy przejściu między zakładkami okno
	// się nie przebudowuje. Okno pokazuje zakładki osoby z adresu: profilu (/u/nick/…) albo
	// pierwszej osoby z Duetu (/duet?u=nick1,nick2). Na starcie i w Duecie bez nicku nikogo
	const nick = $derived.by(() => {
		if (page.params.nick) return page.params.nick;
		if (!page.route.id?.startsWith('/duet')) return null;
		const first = page.url.searchParams.get('u')?.split(',')[0].trim().toLowerCase() ?? '';
		return isValidUsername(first) ? first : null;
	});
</script>

<svelte:head>
	<title>Erafm</title>
	<link rel="icon" href={favicon} />
</svelte:head>

<div class="page">
	<PlayerWindow {nick}>
		{@render children()}
	</PlayerWindow>

	<footer>
		Dane o odsłuchach pochodzą z <a href="https://www.last.fm" rel="external">Last.fm</a>.
	</footer>
</div>

<style>
	.page {
		display: flex;
		flex-direction: column;
		min-height: 100vh;
		max-width: 76rem;
		margin: 0 auto;
		padding: var(--space-5) var(--space-4) 0;
	}

	/* Pod oknem, na ciemnym pulpicie: biały tekst zamiast szarego i niebieskiego */
	footer {
		padding: var(--space-5) 0;
		color: #ffffff;
		font-size: 0.875rem;
	}

	footer a {
		color: #ffffff;
	}

	@media (max-width: 47.99rem) {
		.page {
			padding: var(--space-2) var(--space-2) 0;
		}
	}
</style>
