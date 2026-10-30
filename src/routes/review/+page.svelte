<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { BRAND } from '$lib/config/brand';
	import { review } from '$lib/stores/reviewStore.svelte';
	import { editor } from '$lib/stores/editorStore.svelte';
	import ReviewHeader from '$lib/components/review/ReviewHeader.svelte';
	import ReviewToolbar from '$lib/components/review/ReviewToolbar.svelte';
	import CandidateFilmstripRow from '$lib/components/review/CandidateFilmstripRow.svelte';
	import ReviewPreviewPlayer from '$lib/components/review/ReviewPreviewPlayer.svelte';
	import AiRationaleModal from '$lib/components/review/AiRationaleModal.svelte';
	import { 
		Sparkles, Film, ArrowRight, Layers, SlidersHorizontal, 
		Flame, Check, RotateCcw, Search, AlertCircle
	} from 'lucide-svelte';

	let toastMessage = $state<string | null>(null);

	onMount(() => {
		// Initialize candidates if not already populated
		if (review.candidates.length === 0) {
			review.initialize(editor.currentClip || editor.libraryClips[0]);
		}
	});

	function handleExportToEditor() {
		const count = review.sendSelectedToEditor();
		if (count > 0) {
			toastMessage = `Transferred ${count} viral hooks to editor timeline!`;
			setTimeout(() => {
				goto('/editor');
			}, 900);
		}
	}

	function handleResetFilters() {
		review.filter.searchQuery = '';
		review.filter.minDuration = 0;
		review.filter.maxDuration = Math.ceil(review.sourceDuration);
		review.filter.showOnlySelected = false;
		review.filter.hideOverlaps = false;
	}
</script>

<svelte:head>
	<title>{BRAND.name} — AI Highlight Review Studio</title>
	<meta
		name="description"
		content="Review, trim, de-duplicate, and preview AI-extracted viral hooks from long-form video masters."
	/>
</svelte:head>

<div class="review-studio-page">
	<!-- Top Editorial Header -->
	<ReviewHeader onExportToEditor={handleExportToEditor} />

	<!-- Secondary Filter and Batch Action Toolbar -->
	<ReviewToolbar />

	<!-- Main Asymmetrical Studio Stage -->
	<main class="review-main-workspace">
		<!-- Left Editorial Candidates Feed -->
		<section class="candidates-column" aria-label="Candidate Viral Clips Feed">
			<div class="column-header">
				<div class="feed-summary">
					<span class="feed-kicker">CANDIDATE MOMENTS</span>
					<span class="feed-count">
						Showing {review.filteredCandidates.length} of {review.totalCandidatesCount} hooks
					</span>
				</div>

				{#if review.totalOverlapConflicts > 0}
					<button
						type="button"
						class="quick-prune-pill"
						onclick={() => review.pruneOverlaps()}
						title="De-duplicate overlapping candidates"
					>
						<Layers size={11} />
						<span>{review.totalOverlapConflicts} Overlaps Detected • Click to Prune</span>
					</button>
				{/if}
			</div>

			<!-- Candidates Feed List -->
			{#if review.filteredCandidates.length > 0}
				<div class="candidates-feed-stack">
					{#each review.filteredCandidates as candidate, idx (candidate.id)}
						<CandidateFilmstripRow {candidate} index={idx} />
					{/each}
				</div>
			{:else}
				<!-- Empty Search/Filter State -->
				<div class="empty-feed-card">
					<AlertCircle size={28} class="empty-icon" />
					<h3 class="empty-title">No candidate clips match the current filters</h3>
					<p class="empty-desc">
						Try adjusting the minimum/maximum duration sliders, clearing the search query, or unchecking "Show Only Selected".
					</p>
					<button
						type="button"
						class="btn-primary reset-filters-btn"
						onclick={handleResetFilters}
					>
						<RotateCcw size={13} />
						<span>Reset All Filters</span>
					</button>
				</div>
			{/if}
		</section>

		<!-- Right Dedicated Preview Player Stage -->
		<aside class="player-stage-column" aria-label="Synchronized Preview Player">
			<ReviewPreviewPlayer />

			<!-- Contextual Clip Inspector Sidebar -->
			{#if review.activeCandidate}
				{@const c = review.activeCandidate}
				<div class="active-clip-details-card">
					<div class="details-top">
						<span class="details-kicker">ACTIVE SELECTION INSPECTION</span>
						{#if c.viralScore !== undefined}
							<div class="viral-tag">
								<Flame size={12} class="flame-icon" />
								<span>{c.viralScore}% VIRAL INTENT</span>
							</div>
						{/if}
					</div>

					<h4 class="details-title">{c.title}</h4>
					<p class="details-hook">"{c.hookText}"</p>

					<div class="details-metrics-grid">
						<div class="metric-cell">
							<span class="cell-label">IN POINT</span>
							<span class="cell-val">{c.start.toFixed(1)}s</span>
						</div>
						<div class="metric-cell">
							<span class="cell-label">OUT POINT</span>
							<span class="cell-val">{c.end.toFixed(1)}s</span>
						</div>
						<div class="metric-cell">
							<span class="cell-label">RUNTIME</span>
							<span class="cell-val lime">{c.duration.toFixed(1)}s</span>
						</div>
						<div class="metric-cell">
							<span class="cell-label">STATUS</span>
							<span class="cell-val">{c.isSelected ? 'SELECTED' : 'UNCHECKED'}</span>
						</div>
					</div>

					<div class="details-rationale-box">
						<span class="rat-kicker">ACOUSTIC & VELOCITY RATIONALE:</span>
						<p class="rat-text">{c.rankingRationale}</p>
					</div>

					<div class="details-actions-row">
						<button
							type="button"
							class="btn-outline toggle-select-btn"
							onclick={() => review.toggleSelect(c.id)}
						>
							{#if c.isSelected}
								<Check size={13} />
								<span>Deselect Clip</span>
							{:else}
								<span>Select for Timeline</span>
							{/if}
						</button>

						<button
							type="button"
							class="btn-primary jump-editor-btn"
							onclick={handleExportToEditor}
						>
							<Sparkles size={13} />
							<span>Send to Timeline</span>
						</button>
					</div>
				</div>
			{/if}
		</aside>
	</main>

	<!-- AI Rationale Modal -->
	<AiRationaleModal />

	<!-- Toast Notification Banner -->
	{#if toastMessage}
		<div class="toast-notification-banner" role="status">
			<Sparkles size={16} class="toast-icon" />
			<span>{toastMessage}</span>
		</div>
	{/if}
</div>

<style>
	.review-studio-page {
		min-height: 100vh;
		background: #040407;
		color: #fff;
		display: flex;
		flex-direction: column;
		position: relative;
	}

	.review-main-workspace {
		flex: 1;
		display: grid;
		grid-template-columns: 1fr 420px;
		gap: 1.25rem;
		padding: 1.25rem;
		max-width: 1680px;
		width: 100%;
		margin: 0 auto;
		box-sizing: border-box;
	}

	@media (max-width: 1150px) {
		.review-main-workspace {
			grid-template-columns: 1fr 340px;
			gap: 1rem;
			padding: 1rem;
		}
	}

	@media (max-width: 960px) {
		.review-main-workspace {
			grid-template-columns: 1fr;
		}
	}

	/* Left Candidates Feed */
	.candidates-column {
		display: flex;
		flex-direction: column;
		gap: 0.75rem;
	}

	.column-header {
		display: flex;
		align-items: center;
		justify-content: space-between;
		padding-bottom: 0.4rem;
		border-bottom: 1px solid var(--border-subtle);
	}

	.feed-summary {
		display: flex;
		align-items: baseline;
		gap: 0.6rem;
	}

	.feed-kicker {
		font-family: var(--font-mono);
		font-size: 0.625rem;
		color: var(--color-lime);
		font-weight: 800;
		letter-spacing: 0.08em;
	}

	.feed-count {
		font-family: var(--font-mono);
		font-size: 0.6875rem;
		color: var(--text-muted);
	}

	.quick-prune-pill {
		background: rgba(255, 170, 0, 0.1);
		border: 1px solid rgba(255, 170, 0, 0.35);
		color: #ffaa00;
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		font-weight: 700;
		padding: 3px 8px;
		border-radius: 4px;
		display: inline-flex;
		align-items: center;
		gap: 0.35rem;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.quick-prune-pill:hover {
		background: rgba(255, 170, 0, 0.2);
	}

	.candidates-feed-stack {
		display: flex;
		flex-direction: column;
		gap: 0.65rem;
	}

	/* Empty State */
	.empty-feed-card {
		background: #09090f;
		border: 1px dashed var(--border-medium);
		border-radius: 6px;
		padding: 3rem 2rem;
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		text-align: center;
		gap: 0.75rem;
	}

	:global(.empty-icon) {
		color: var(--text-muted);
	}

	.empty-title {
		font-family: var(--font-display);
		font-size: 1.125rem;
		color: #fff;
		margin: 0;
	}

	.empty-desc {
		font-family: var(--font-body);
		font-size: 0.8125rem;
		color: var(--text-secondary);
		max-width: 440px;
		margin: 0;
		line-height: 1.5;
	}

	.reset-filters-btn {
		display: inline-flex;
		align-items: center;
		gap: 0.4rem;
		background: var(--color-lime);
		color: #000;
		border: none;
		font-family: var(--font-mono);
		font-size: 0.6875rem;
		font-weight: 800;
		padding: 8px 16px;
		border-radius: 4px;
		cursor: pointer;
		margin-top: 0.5rem;
	}

	.reset-filters-btn:hover {
		background: #bce600;
	}

	/* Right Player Stage Column */
	.player-stage-column {
		display: flex;
		flex-direction: column;
		gap: 1rem;
	}

	.active-clip-details-card {
		background: #08080d;
		border: 1px solid var(--border-medium);
		border-radius: 6px;
		padding: 1rem;
		display: flex;
		flex-direction: column;
		gap: 0.75rem;
	}

	.details-top {
		display: flex;
		align-items: center;
		justify-content: space-between;
	}

	.details-kicker {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		color: var(--text-muted);
		font-weight: 700;
		letter-spacing: 0.06em;
	}

	.viral-tag {
		display: inline-flex;
		align-items: center;
		gap: 0.3rem;
		background: rgba(212, 255, 0, 0.1);
		border: 1px solid rgba(212, 255, 0, 0.3);
		color: var(--color-lime);
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		font-weight: 800;
		padding: 2px 6px;
		border-radius: 3px;
	}

	:global(.flame-icon) {
		color: var(--color-lime);
	}

	.details-title {
		font-family: var(--font-display);
		font-size: 1rem;
		font-weight: 700;
		color: #fff;
		margin: 0;
	}

	.details-hook {
		font-family: var(--font-body);
		font-size: 0.8125rem;
		color: var(--color-lime);
		margin: 0;
		line-height: 1.4;
	}

	.details-metrics-grid {
		display: grid;
		grid-template-columns: repeat(4, 1fr);
		gap: 0.4rem;
		background: #0d0d14;
		border: 1px solid var(--border-subtle);
		padding: 0.5rem;
		border-radius: 4px;
	}

	.metric-cell {
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 0.2rem;
	}

	.cell-label {
		font-family: var(--font-mono);
		font-size: 0.5rem;
		color: var(--text-muted);
	}

	.cell-val {
		font-family: var(--font-mono);
		font-size: 0.6875rem;
		font-weight: 700;
		color: #fff;
	}

	.cell-val.lime {
		color: var(--color-lime);
	}

	.details-rationale-box {
		background: #0d0f14;
		border-left: 2px solid var(--color-lime);
		padding: 0.6rem 0.8rem;
		display: flex;
		flex-direction: column;
		gap: 0.25rem;
	}

	.rat-kicker {
		font-family: var(--font-mono);
		font-size: 0.5rem;
		color: var(--text-muted);
		font-weight: 700;
	}

	.rat-text {
		font-family: var(--font-mono);
		font-size: 0.625rem;
		color: var(--text-secondary);
		margin: 0;
		line-height: 1.4;
	}

	.details-actions-row {
		display: flex;
		gap: 0.5rem;
		margin-top: 0.25rem;
	}

	.toggle-select-btn {
		flex: 1;
		background: #111118;
		border: 1px solid var(--border-medium);
		color: var(--text-secondary);
		font-family: var(--font-mono);
		font-size: 0.625rem;
		font-weight: 700;
		padding: 7px;
		border-radius: 4px;
		cursor: pointer;
		display: inline-flex;
		align-items: center;
		justify-content: center;
		gap: 0.35rem;
		transition: all 0.15s ease;
	}

	.toggle-select-btn:hover {
		color: #fff;
		border-color: #444;
	}

	.jump-editor-btn {
		flex: 1.2;
		background: var(--color-lime);
		color: #000;
		border: none;
		font-family: var(--font-mono);
		font-size: 0.625rem;
		font-weight: 800;
		padding: 7px;
		border-radius: 4px;
		cursor: pointer;
		display: inline-flex;
		align-items: center;
		justify-content: center;
		gap: 0.35rem;
		transition: all 0.15s ease;
	}

	.jump-editor-btn:hover {
		background: #bce600;
	}

	/* Toast Notification */
	.toast-notification-banner {
		position: fixed;
		bottom: 24px;
		right: 24px;
		background: #0e0e16;
		border: 1px solid var(--color-lime);
		color: var(--color-lime);
		font-family: var(--font-mono);
		font-size: 0.75rem;
		font-weight: 700;
		padding: 10px 16px;
		border-radius: 4px;
		box-shadow: 0 8px 24px rgba(0, 0, 0, 0.7), 0 0 16px rgba(212, 255, 0, 0.2);
		display: flex;
		align-items: center;
		gap: 0.6rem;
		z-index: 200;
	}

	:global(.toast-icon) {
		color: var(--color-lime);
	}
</style>
