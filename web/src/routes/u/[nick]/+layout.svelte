<script lang="ts">
	import { page } from '$app/state';
	import PlayerWindow from '#lib/PlayerWindow.svelte';
	import type { LayoutProps } from './$types';

	let { children }: LayoutProps = $props();

	const nick = $derived(page.params.nick ?? '');
</script>

<PlayerWindow {nick}>
	{@render children()}
</PlayerWindow>
