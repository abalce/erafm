<script lang="ts">
	// Mały wykres odsłuchów miesiąc po miesiącu: pole, kropka w najlepszym miesiącu
	// i przygaszone tło od ostatniego odsłuchu do końca historii („cisza”).
	// Rysowany w pikselach według szerokości kontenera, żeby kropka zostawała okrągła.

	interface Props {
		values: number[];
		/** Opis dla czytników ekranu */
		label: string;
		height?: number;
	}

	let { values, label, height = 48 }: Props = $props();

	let width = $state(0);
	const PAD = 4;

	const max = $derived(Math.max(1, ...values));
	const peak = $derived(values.indexOf(max));
	const last = $derived(values.findLastIndex((v) => v > 0));
	const step = $derived(values.length > 1 ? width / (values.length - 1) : 0);
	const x = (i: number) => i * step;
	const y = (v: number) => height - PAD - (v / max) * (height - 2 * PAD);

	const line = $derived(values.map((v, i) => `${i === 0 ? 'M' : 'L'}${x(i)},${y(v)}`).join(''));
	const area = $derived(`${line}L${x(values.length - 1)},${height}L0,${height}Z`);
</script>

<div class="sparkline draw" bind:clientWidth={width}>
	{#if width > 0 && values.length > 1}
		<svg {width} {height} role="img" aria-label={label}>
			{#if last >= 0 && last < values.length - 1}
				<rect class="silence" x={x(last)} y="0" width={width - x(last)} {height} />
			{/if}
			<path class="area" d={area} />
			<path class="line" d={line} />
			<circle class="peak" cx={x(peak)} cy={y(max)} r="3.5" />
		</svg>
	{/if}
</div>

<style>
	.sparkline {
		width: 100%;
		min-height: 1px;
	}

	svg {
		display: block;
		overflow: visible;
	}

	.silence {
		fill: var(--surface-raised);
	}

	.area {
		fill: var(--accent);
		opacity: 0.2;
	}

	.line {
		fill: none;
		stroke: var(--accent);
		stroke-width: 1.5;
		stroke-linejoin: round;
	}

	.peak {
		fill: var(--accent-strong);
	}
</style>
