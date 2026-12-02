<script lang="ts">
	import { watchImport } from '#lib/importWatch.ts';

	// Ekran z danymi osoby, której historii jeszcze nie ma (404 not_imported) albo która się
	// właśnie pobiera (409 import_in_progress): zleca import tak jak profil, pokazuje postęp,
	// a gdy historia jest gotowa, oddaje stronie znak, żeby pobrała swoje dane

	interface Props {
		nick: string;
		/** Każda zmiana procentu, np. do paska okna */
		onprogress: (progress: number) => void;
		onready: () => void;
		/** Import się nie udał (np. nie ma takiego konta): kod błędu z API */
		onerror: (code: string) => void;
	}

	let { nick, onprogress, onready, onerror }: Props = $props();
	let progress = $state(0);

	$effect(() =>
		watchImport(nick, (state) => {
			if (state.kind === 'importing') {
				progress = state.progress;
				onprogress(state.progress);
			} else if (state.kind === 'ready') {
				onready();
			} else if (state.kind === 'error') {
				onerror(state.code);
			}
		})
	);
</script>

<section class="importing">
	<p class="lead">Pobieramy historię odsłuchów z Last.fm.</p>
	<div class="progress-row">
		<progress max="100" value={progress} aria-label="Postęp importu"></progress>
		<span class="percent" role="status">{progress}%</span>
	</div>
	<p class="muted">
		Cała historia to zwykle kilka minut. Ten widok pokaże się sam, gdy będzie gotowa.
	</p>
</section>

<style>
	/* Ten sam pasek co na profilu i w Duecie */
	.importing {
		max-width: 36rem;
	}

	.lead {
		margin-top: var(--space-3);
		font-size: 1.125rem;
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

	progress::-webkit-progress-value {
		background: repeating-linear-gradient(90deg, var(--accent) 0 8px, transparent 8px 10px);
		transition: width 0.4s ease;
	}

	progress::-moz-progress-bar {
		background: repeating-linear-gradient(90deg, var(--accent) 0 8px, transparent 8px 10px);
	}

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
</style>
