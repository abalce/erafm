<script lang="ts">
	import type { YearArtist, YearCompat } from '#lib/api.ts';
	import { formatPercent } from '#lib/format.ts';

	let { years, first, second }: { years: YearCompat[]; first: string; second: string } = $props();

	// Od najnowszego roku: to ten, o który zwykle chodzi
	const rows = $derived([...years].reverse());
</script>

{#snippet top(artist: YearArtist | null, share: 'share_first' | 'share_second')}
	{#if artist}
		<span class="name">{artist.name}</span>
		<span class="share">{formatPercent(artist[share])}</span>
	{:else}
		<span class="share">—</span>
	{/if}
{/snippet}

<table class="years" aria-label="Rok po roku: najczęściej słuchani artyści i artysta łączący">
	<thead>
		<tr>
			<th scope="col">Rok</th>
			<th scope="col">Najczęściej u {first}</th>
			<th scope="col">Najczęściej u {second}</th>
			<th scope="col">Łączący artysta</th>
		</tr>
	</thead>
	<tbody>
		{#each rows as year (year.year)}
			<tr>
				<th scope="row">
					{year.year}
					<span class="share">{formatPercent(year.similarity)} zgodności</span>
				</th>
				<td data-label="Najczęściej u {first}">{@render top(year.top_first, 'share_first')}</td>
				<td data-label="Najczęściej u {second}">{@render top(year.top_second, 'share_second')}</td>
				<td data-label="Łączący artysta">
					{#if year.connecting}
						<span class="name">{year.connecting.name}</span>
						<span class="share">
							{formatPercent(year.connecting.share_first)} i {formatPercent(
								year.connecting.share_second
							)}
						</span>
					{:else}
						<span class="share">brak wspólnych</span>
					{/if}
				</td>
			</tr>
		{/each}
	</tbody>
</table>
<p class="muted note">
	Procent przy artyście to jego udział w odsłuchach osoby w danym roku. Łączący artysta to ten,
	którego obie osoby słuchały najwięcej, licząc po tej, która słuchała go mniej; przy nim najpierw
	udział u {first}, potem u {second}.
</p>

<style>
	.years {
		width: 100%;
		margin-top: var(--space-4);
		border-collapse: collapse;
		table-layout: fixed;
	}

	th,
	td {
		padding: var(--space-2);
		border-bottom: 1px solid var(--border);
		text-align: left;
		vertical-align: top;
		overflow-wrap: anywhere;
	}

	thead th {
		color: var(--text-muted);
		font-size: 0.8125rem;
		font-weight: 600;
	}

	th:first-child {
		width: 7rem;
		padding-left: 0;
	}

	tbody th {
		font-weight: 700;
	}

	.name {
		display: block;
		font-weight: 600;
	}

	.share {
		display: block;
		color: var(--text-muted);
		font-size: 0.8125rem;
		font-weight: 400;
	}

	.note {
		margin-top: var(--space-3);
		font-size: 0.875rem;
	}

	/* Na telefonie cztery kolumny się nie mieszczą: każdy rok to blok z podpisanymi polami */
	@media (max-width: 560px) {
		thead {
			display: none;
		}

		tr,
		th,
		td {
			display: block;
		}

		tr {
			padding: var(--space-2) 0;
			border-bottom: 1px solid var(--border);
		}

		th,
		td {
			width: auto;
			padding: var(--space-1) 0;
			border: 0;
		}

		th:first-child {
			width: auto;
		}

		td {
			display: grid;
			grid-template-columns: 9rem 1fr;
			column-gap: var(--space-2);
		}

		td::before {
			content: attr(data-label);
			grid-row: span 2;
			color: var(--text-muted);
			font-size: 0.8125rem;
		}
	}
</style>
