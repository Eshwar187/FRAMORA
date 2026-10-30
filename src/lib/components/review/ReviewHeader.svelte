<script lang="ts">
	import { review } from '$lib/stores/reviewStore.svelte';
	import { BRAND } from '$lib/config/brand';
	import Logo from '$lib/components/Logo.svelte';
	import { formatDuration } from '$lib/utils/audioWaveform';
	import { 
		ArrowLeft, Sparkles, CheckSquare, Layers, 
		Film, Clock, ExternalLink, HelpCircle
	} from 'lucide-svelte';

	interface Props {
		onExportToEditor: () => void;
	}

	let { onExportToEditor }: Props = $props();
</script>

<header class="review-header" aria-label="Review Studio Header">
	<!-- Left: Back Navigation and Studio Identity -->
	<div class="header-left">
		<a href="/editor" class="nav-back-btn" title="Back to Video Editor">
			<ArrowLeft size={16} />
			<span>Studio Editor</span>
		</a>

		<div class="header-sep"></div>

		<div class="brand-zone">
			<Logo size="sm" showWordmark={true} />
			<span class="studio-badge">AI HIGHLIGHT REVIEW STUDIO</span>
		</div>
	</div>

	<!-- Center: Master Video Context Badge -->
	<div class="header-center">
		{#if review.sourceClip}
			<div class="source-video-chip">
				<Film size={13} class="chip-icon" />
				<span class="chip-name" title={review.sourceClip.name}>{review.sourceClip.name}</span>
				<span class="chip-meta">{review.sourceClip.width}×{review.sourceClip.height}</span>
				<span class="chip-dur">{formatDuration(review.sourceDuration)} Master</span>
			</div>
		{/if}
	</div>

	<!-- Right: Selection Telemetry & Timeline Export CTA -->
	<div class="header-right">
		<div class="selection-pill">
			<CheckSquare size={14} class="pill-icon" />
			<span class="pill-count">
				<strong>{review.selectedCount}</strong> / {review.totalCandidatesCount} Selected
			</span>
			<span class="pill-runtime">
				({formatDuration(review.totalSelectedDuration)} total)
			</span>
		</div>

		<button
			type="button"
			class="btn-primary export-timeline-btn"
			onclick={onExportToEditor}
			disabled={review.selectedCount === 0}
			title="Send selected candidate hooks to editor timeline"
		>
			<Sparkles size={15} />
			<span>Send to Timeline ({review.selectedCount})</span>
		</button>
	</div>
</header>

<style>
	.review-header {
		height: 52px;
		background: #08080c;
		border-bottom: 1px solid var(--border-medium);
		display: flex;
		align-items: center;
		justify-content: space-between;
		padding: 0 1.25rem;
		user-select: none;
		z-index: 30;
		position: sticky;
		top: 0;
	}

	.header-left {
		display: flex;
		align-items: center;
		gap: 0.85rem;
	}

	.nav-back-btn {
		display: inline-flex;
		align-items: center;
		gap: 0.4rem;
		color: var(--text-secondary);
		font-family: var(--font-mono);
		font-size: 0.75rem;
		font-weight: 600;
		text-decoration: none;
		padding: 5px 9px;
		border-radius: 4px;
		border: 1px solid var(--border-subtle);
		background: #0e0e16;
		transition: all 0.15s ease;
	}

	.nav-back-btn:hover {
		color: var(--color-lime);
		border-color: var(--border-active);
		background: #141420;
	}

	.header-sep {
		width: 1px;
		height: 20px;
		background: var(--border-subtle);
	}

	.brand-zone {
		display: flex;
		align-items: center;
		gap: 0.65rem;
	}

	.studio-badge {
		font-family: var(--font-mono);
		font-size: 0.625rem;
		letter-spacing: 0.08em;
		font-weight: 700;
		color: var(--color-lime);
		background: rgba(212, 255, 0, 0.08);
		border: 1px solid rgba(212, 255, 0, 0.25);
		padding: 2px 7px;
		border-radius: 3px;
	}

	.header-center {
		display: flex;
		align-items: center;
	}

	.source-video-chip {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		background: #0f0f18;
		border: 1px solid var(--border-subtle);
		padding: 4px 10px;
		border-radius: 4px;
		font-family: var(--font-mono);
		font-size: 0.6875rem;
	}

	:global(.chip-icon) {
		color: var(--color-lime);
	}

	.chip-name {
		color: var(--text-primary);
		max-width: 220px;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
		font-weight: 600;
	}

	.chip-meta {
		color: var(--text-muted);
	}

	.chip-dur {
		color: var(--color-lime);
		font-weight: 700;
	}

	.header-right {
		display: flex;
		align-items: center;
		gap: 0.85rem;
	}

	.selection-pill {
		display: flex;
		align-items: center;
		gap: 0.4rem;
		background: #0e0e16;
		border: 1px solid var(--border-medium);
		padding: 5px 10px;
		border-radius: 4px;
		font-family: var(--font-mono);
		font-size: 0.6875rem;
		color: var(--text-secondary);
	}

	:global(.pill-icon) {
		color: var(--color-lime);
	}

	.pill-count strong {
		color: #fff;
	}

	.pill-runtime {
		color: var(--color-lime);
	}

	.export-timeline-btn {
		display: inline-flex;
		align-items: center;
		gap: 0.45rem;
		background: var(--color-lime);
		color: #000;
		border: none;
		font-family: var(--font-mono);
		font-size: 0.6875rem;
		font-weight: 800;
		letter-spacing: 0.05em;
		padding: 7px 14px;
		border-radius: 4px;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.export-timeline-btn:hover:not(:disabled) {
		background: #bce600;
		box-shadow: 0 0 16px rgba(212, 255, 0, 0.4);
		transform: translateY(-1px);
	}

	.export-timeline-btn:disabled {
		opacity: 0.4;
		cursor: not-allowed;
		background: #333;
		color: #777;
	}

	@media (max-width: 900px) {
		.header-center {
			display: none;
		}
		.studio-badge {
			display: none;
		}
	}
</style>
