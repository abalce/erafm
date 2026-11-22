<script lang="ts">
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
	import favicon from '#lib/assets/favicon.svg';
	import '../app.css';
	import type { LayoutProps } from './$types';

	let { children }: LayoutProps = $props();

	// Podstrony profilu stoją w oknie odtwarzacza na ciemnym pulpicie: okno ma własny
	// pasek tytułu, więc logo w nagłówku znika
	const inWindow = $derived(page.route.id?.startsWith('/u/') ?? false);

	$effect(() => {
		document.body.classList.toggle('desktop', inWindow);
	});
</script>

<svelte:head>
	<title>Erafm</title>
	<link rel="icon" href={favicon} />
</svelte:head>

<div class="page" class:in-window={inWindow}>
	{#if !inWindow}
		<header>
			<a class="wordmark" href={resolve('/')}>era<span>fm</span></a>
		</header>
	{/if}

	<main>
		{@render children()}
	</main>

	<footer class="muted">
		Dane o odsłuchach pochodzą z <a href="https://www.last.fm" rel="external">Last.fm</a>.
	</footer>
</div>

<style>
	.page {
		position: relative;
		isolation: isolate;
		display: flex;
		flex-direction: column;
		min-height: 100vh;
		max-width: var(--page-width);
		margin: 0 auto;
		padding: 0 var(--space-4);
	}

	.page.in-window {
		max-width: 76rem;
		padding-top: var(--space-5);
	}

	header {
		padding: var(--space-5) 0;
	}

	.wordmark {
		font-family: var(--font-mono);
		font-size: 1.375rem;
		font-weight: 600;
		letter-spacing: -0.04em;
		color: var(--text);
		text-decoration: none;
	}

	.wordmark span {
		color: var(--accent);
	}

	main {
		flex: 1;
		padding-bottom: var(--space-7);
	}

	.in-window main {
		padding-bottom: var(--space-4);
	}

	footer {
		padding: var(--space-5) 0;
		border-top: 1px solid var(--border);
		font-size: 0.875rem;
	}

	/* Na ciemnym pulpicie: biały tekst zamiast szarego i zielonego */
	.in-window footer {
		padding-top: var(--space-2);
		border-top: none;
		color: #ffffff;
	}

	.in-window footer a {
		color: #ffffff;
	}

	@media (max-width: 47.99rem) {
		.page.in-window {
			padding: var(--space-2) var(--space-2) 0;
		}
	}
</style>
