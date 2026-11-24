<script lang="ts">
	import { PUBLIC_DEMO_USERS } from '$app/env/public';
	import { goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
	import { setPlayer } from '#lib/player.svelte.ts';
	import { isValidUsername } from '#lib/username.ts';

	let nick = $state('');
	let invalid = $state(false);

	function openProfile(event: SubmitEvent) {
		event.preventDefault();
		// Małe litery: Last.fm nie rozróżnia wielkości, a adres profilu ma być jeden
		const trimmed = nick.trim().toLowerCase();
		if (!isValidUsername(trimmed)) {
			invalid = true;
			return;
		}
		goto(resolve('/u/[nick]', { nick: trimmed }));
	}

	// Pasek okna: nikt jeszcze nie jest wybrany, więc przyciski są wyszarzone
	$effect(() => {
		setPlayer(page.route.id, { status: 'Wpisz nick Last.fm', counter: '', listen: null });
	});
</script>

<section class="hero">
	<h1>Twoja historia słuchania, rozłożona na ery</h1>
	<p class="lead muted">
		Wpisz nick z Last.fm. Pobierzemy całą historię odsłuchów i pokażemy, co z niej wynika.
	</p>

	<form onsubmit={openProfile} novalidate>
		<label class="eyebrow" for="nick">Nick Last.fm</label>
		<div class="row">
			<input
				id="nick"
				name="nick"
				type="text"
				autocomplete="off"
				autocapitalize="none"
				spellcheck="false"
				placeholder="np. rj"
				aria-invalid={invalid}
				aria-describedby={invalid ? 'nick-error' : undefined}
				bind:value={nick}
				oninput={() => (invalid = false)}
			/>
			<button class="button" type="submit">Pokaż profil</button>
		</div>
		{#if invalid}
			<p id="nick-error" class="error">Wpisz nick bez spacji i ukośników.</p>
		{/if}
	</form>
</section>

{#if PUBLIC_DEMO_USERS.length > 0}
	<section class="demo">
		<h2>Albo zobacz gotowy profil</h2>
		<ul>
			{#each PUBLIC_DEMO_USERS as demoNick (demoNick)}
				<li>
					<a class="tile" href={resolve('/u/[nick]', { nick: demoNick })}>
						<span class="tile-name">{demoNick}</span>
						<span class="muted">profil demo</span>
					</a>
				</li>
			{/each}
			{#if PUBLIC_DEMO_USERS.length >= 2}
				{@const [a, b] = PUBLIC_DEMO_USERS}
				<li>
					<a
						class="tile"
						href="{resolve('/duet')}?u={encodeURIComponent(a)},{encodeURIComponent(b)}"
					>
						<span class="tile-name">{a} i {b}</span>
						<span class="muted">duet demo</span>
					</a>
				</li>
			{/if}
		</ul>
	</section>
{/if}

<style>
	.hero {
		padding: var(--space-5) 0;
		max-width: 38rem;
	}

	h1 {
		font-size: clamp(2rem, 6vw, 3.25rem);
	}

	.lead {
		margin-top: var(--space-4);
		font-size: 1.125rem;
	}

	form {
		margin-top: var(--space-6);
	}

	label {
		display: block;
		margin-bottom: var(--space-2);
	}

	.row {
		display: flex;
		flex-wrap: wrap;
		gap: var(--space-3);
	}

	/* Wygląd pola (ciemne pole wyszukiwania) jest wspólny, w app.css */
	input {
		flex: 1 1 14rem;
		min-width: 0;
	}

	.error {
		margin-top: var(--space-2);
		color: var(--danger);
		font-size: 0.875rem;
	}

	.demo {
		margin-top: var(--space-6);
	}

	h2 {
		font-size: 1.25rem;
	}

	ul {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(13rem, 1fr));
		gap: var(--space-3);
		margin: var(--space-4) 0 0;
		padding: 0;
		list-style: none;
	}

	/* Szklane kafelki jak liczby na profilu; po najechaniu świecą na niebiesko, bo da się
	   je kliknąć */
	.tile {
		display: flex;
		flex-direction: column;
		gap: var(--space-1);
		padding: var(--space-4);
		border: 1px solid var(--border);
		border-radius: var(--radius);
		background: rgb(11 17 32 / 0.62);
		box-shadow: inset 0 1px 0 rgb(255 255 255 / 0.07);
		color: var(--text);
		text-decoration: none;
	}

	.tile:hover {
		border-color: var(--glow-line);
		box-shadow:
			inset 0 1px 0 rgb(255 255 255 / 0.07),
			0 0 10px var(--glow);
		color: var(--text);
	}

	.tile-name {
		font-weight: 600;
		overflow-wrap: anywhere;
	}
</style>
