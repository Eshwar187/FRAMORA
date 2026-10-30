<script lang="ts">
	import { review } from '$lib/stores/reviewStore.svelte';
	import type { ReviewSortKey } from '$lib/types/review';
	import { 
		SlidersHorizontal, Search, ArrowUpDown, ArrowUp, ArrowDown, 
		Layers, ShieldAlert, Sparkles, Check, X, Info, Flame, Clock
	} from 'lucide-svelte';

	let isFilterExpanded = $state(false);

	function handleSort(key: ReviewSortKey) {
		review.setSort(key);
	}
</script>

<div class="review-toolbar-container" aria-label="Review Filters & Sorting">
	<div class="toolbar-primary-bar">
		<!-- Left: Sort Options -->
		<div class="toolbar-group sort-group">
			<span class="group-label">SORT:</span>

			<button
				type="button"
				class="tool-btn"
				class:active={review.sortKey === 'rank'}
				onclick={() => handleSort('rank')}
				title="Sort by heuristic viral ranking"
			>
				<Flame size={12} class="tool-icon" />
				<span>Viral Intent</span>
				{#if review.sortKey === 'rank'}
					{#if review.sortOrder === 'desc'}
						<ArrowDown size={11} />
					{:else}
						<ArrowUp size={11} />
					{/if}
				{/if}
			</button>

			<button
				type="button"
				class="tool-btn"
				class:active={review.sortKey === 'duration'}
				onclick={() => handleSort('duration')}
				title="Sort by clip duration"
			>
				<Clock size={12} class="tool-icon" />
				<span>Duration</span>
				{#if review.sortKey === 'duration'}
					{#if review.sortOrder === 'desc'}
						<ArrowDown size={11} />
					{:else}
						<ArrowUp size={11} />
					{/if}
				{/if}
			</button>

			<button
				type="button"
				class="tool-btn"
				class:active={review.sortKey === 'timestamp'}
				onclick={() => handleSort('timestamp')}
				title="Sort by in-video timeline position"
			>
				<SlidersHorizontal size={12} class="tool-icon" />
				<span>Timeline</span>
				{#if review.sortKey === 'timestamp'}
					{#if review.sortOrder === 'asc'}
						<ArrowUp size={11} />
					{:else}
						<ArrowDown size={11} />
					{/if}
				{/if}
			</button>
		</div>

		<!-- Center: Search Input -->
		<div class="toolbar-group search-group">
			<div class="search-input-box">
				<Search size={13} class="search-icon" />
				<input
					type="text"
					placeholder="Search transcript or hook..."
					bind:value={review.filter.searchQuery}
					class="search-input"
				/>
				{#if review.filter.searchQuery}
					<button
						type="button"
						class="clear-search-btn"
						onclick={() => (review.filter.searchQuery = '')}
					>
						<X size={12} />
					</button>
				{/if}
			</div>
		</div>

		<!-- Right: Overlap Pruning & Batch Controls -->
		<div class="toolbar-group batch-group">
			<!-- Overlap Prune Action -->
			<button
				type="button"
				class="tool-btn prune-btn"
				class:has-conflicts={review.totalOverlapConflicts > 0}
				onclick={() => review.pruneOverlaps()}
				title="De-duplicate overlapping candidates by keeping only the highest-ranked moments"
			>
				<Layers size={13} class="tool-icon" />
				<span>Prune Overlaps</span>
				{#if review.totalOverlapConflicts > 0}
					<span class="overlap-count-badge">{review.totalOverlapConflicts}</span>
				{/if}
			</button>

			<!-- Select All / Clear -->
			<div class="btn-cluster">
				<button
					type="button"
					class="tool-btn cluster-btn"
					onclick={() => review.selectAll()}
					title="Select all candidate clips"
				>
					Select All
				</button>

				<button
					type="button"
					class="tool-btn cluster-btn"
					onclick={() => review.clearSelection()}
					title="Clear clip selection"
				>
					Clear
				</button>
			</div>

			<!-- Filter Drawer Toggle -->
			<button
				type="button"
				class="tool-btn toggle-filters-btn"
				class:active={isFilterExpanded}
				onclick={() => (isFilterExpanded = !isFilterExpanded)}
				title="Toggle duration and advanced filters"
			>
				<SlidersHorizontal size={12} />
				<span>Filter</span>
			</button>
		</div>
	</div>

	<!-- Secondary Drawer: Duration Sliders & Filters -->
	{#if isFilterExpanded}
		<div class="toolbar-secondary-drawer">
			<div class="drawer-inner">
				<div class="filter-metric-unit">
					<span class="filter-unit-label">DURATION BOUNDS (SEC):</span>
					<div class="range-inputs-pair">
						<label class="range-sublabel">
							<span>Min:</span>
							<input
								type="number"
								min="0"
								max={review.filter.maxDuration}
								step="1"
								bind:value={review.filter.minDuration}
								class="num-input"
							/>
							<span>s</span>
						</label>

						<span class="range-dash">—</span>

						<label class="range-sublabel">
							<span>Max:</span>
							<input
								type="number"
								min={review.filter.minDuration}
								max={Math.ceil(review.sourceDuration)}
								step="1"
								bind:value={review.filter.maxDuration}
								class="num-input"
							/>
							<span>s</span>
						</label>
					</div>
				</div>

				<div class="filter-toggles-unit">
					<label class="checkbox-label">
						<input
							type="checkbox"
							bind:checked={review.filter.showOnlySelected}
							class="custom-check"
						/>
						<span>Show Only Selected ({review.selectedCount})</span>
					</label>

					<label class="checkbox-label">
						<input
							type="checkbox"
							bind:checked={review.filter.hideOverlaps}
							class="custom-check"
						/>
						<span>Hide All Overlapping Moments</span>
					</label>
				</div>

				<!-- Honest AI Heuristic Explanation Pill -->
				<div class="heuristic-pill-box">
					<button
						type="button"
						class="heuristic-info-trigger"
						onclick={() => review.openRationale(review.activeCandidate || review.candidates[0])}
						title="How are candidate clips ranked?"
					>
						<Info size={12} />
						<span>Ranking Model: Acoustic Energy & Speech Velocity Heuristic</span>
					</button>
				</div>
			</div>
		</div>
	{/if}

	<!-- Prune notification banner -->
	{#if review.pruneNotification}
		<div class="prune-banner" role="status">
			<Sparkles size={14} class="banner-icon" />
			<span>{review.pruneNotification}</span>
			<button
				type="button"
				class="dismiss-banner-btn"
				onclick={() => (review.pruneNotification = null)}
			>
				<X size={12} />
			</button>
		</div>
	{/if}
</div>

<style>
	.review-toolbar-container {
		background: #09090e;
		border-bottom: 1px solid var(--border-medium);
		user-select: none;
	}

	.toolbar-primary-bar {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 0.75rem;
		padding: 0.5rem 1.25rem;
		flex-wrap: wrap;
	}

	.toolbar-group {
		display: flex;
		align-items: center;
		gap: 0.35rem;
	}

	.group-label {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		color: var(--text-muted);
		font-weight: 700;
		letter-spacing: 0.06em;
		margin-right: 0.25rem;
	}

	.tool-btn {
		background: #11111a;
		border: 1px solid var(--border-subtle);
		color: var(--text-secondary);
		font-family: var(--font-mono);
		font-size: 0.625rem;
		font-weight: 700;
		display: inline-flex;
		align-items: center;
		gap: 0.35rem;
		padding: 5px 9px;
		border-radius: 4px;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.tool-btn:hover {
		color: #fff;
		border-color: var(--border-medium);
		background: #171724;
	}

	.tool-btn.active {
		color: var(--color-lime);
		background: rgba(212, 255, 0, 0.08);
		border-color: rgba(212, 255, 0, 0.4);
	}

	.prune-btn.has-conflicts {
		border-color: rgba(255, 170, 0, 0.4);
		color: #ffaa00;
	}

	.overlap-count-badge {
		background: #ffaa00;
		color: #000;
		font-size: 0.5rem;
		font-weight: 800;
		padding: 1px 5px;
		border-radius: 8px;
	}

	.btn-cluster {
		display: flex;
		border: 1px solid var(--border-subtle);
		border-radius: 4px;
		overflow: hidden;
	}

	.cluster-btn {
		border: none;
		border-radius: 0;
		border-right: 1px solid var(--border-subtle);
	}

	.cluster-btn:last-child {
		border-right: none;
	}

	/* Search */
	.search-group {
		flex: 1;
		max-width: 320px;
		min-width: 180px;
	}

	.search-input-box {
		width: 100%;
		display: flex;
		align-items: center;
		gap: 0.4rem;
		background: #0d0d14;
		border: 1px solid var(--border-subtle);
		border-radius: 4px;
		padding: 4px 8px;
		transition: border-color 0.15s;
	}

	.search-input-box:focus-within {
		border-color: var(--color-lime);
	}

	:global(.search-icon) {
		color: var(--text-muted);
	}

	.search-input {
		width: 100%;
		background: transparent;
		border: none;
		outline: none;
		color: #fff;
		font-family: var(--font-mono);
		font-size: 0.6875rem;
	}

	.search-input::placeholder {
		color: var(--text-muted);
	}

	.clear-search-btn {
		background: transparent;
		border: none;
		color: var(--text-muted);
		cursor: pointer;
		display: flex;
		padding: 0;
	}

	.clear-search-btn:hover {
		color: #fff;
	}

	/* Secondary Drawer */
	.toolbar-secondary-drawer {
		background: #06060a;
		border-top: 1px solid var(--border-subtle);
		padding: 0.65rem 1.25rem;
	}

	.drawer-inner {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 1.5rem;
		flex-wrap: wrap;
	}

	.filter-metric-unit {
		display: flex;
		align-items: center;
		gap: 0.6rem;
		font-family: var(--font-mono);
		font-size: 0.625rem;
	}

	.filter-unit-label {
		color: var(--text-muted);
		font-weight: 700;
	}

	.range-inputs-pair {
		display: flex;
		align-items: center;
		gap: 0.4rem;
	}

	.range-sublabel {
		display: inline-flex;
		align-items: center;
		gap: 0.3rem;
		color: var(--text-secondary);
	}

	.num-input {
		width: 48px;
		background: #11111a;
		border: 1px solid var(--border-medium);
		color: var(--color-lime);
		font-family: var(--font-mono);
		font-size: 0.6875rem;
		font-weight: 700;
		padding: 3px 5px;
		border-radius: 3px;
		text-align: center;
	}

	.range-dash {
		color: var(--text-muted);
	}

	.filter-toggles-unit {
		display: flex;
		align-items: center;
		gap: 1.25rem;
	}

	.checkbox-label {
		display: inline-flex;
		align-items: center;
		gap: 0.4rem;
		font-family: var(--font-mono);
		font-size: 0.625rem;
		color: var(--text-secondary);
		cursor: pointer;
	}

	.custom-check {
		accent-color: var(--color-lime);
		cursor: pointer;
	}

	.heuristic-pill-box {
		margin-left: auto;
	}

	.heuristic-info-trigger {
		background: transparent;
		border: 1px dashed rgba(212, 255, 0, 0.3);
		color: var(--color-lime);
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		padding: 4px 8px;
		border-radius: 4px;
		display: inline-flex;
		align-items: center;
		gap: 0.4rem;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.heuristic-info-trigger:hover {
		background: rgba(212, 255, 0, 0.08);
		border-color: var(--color-lime);
	}

	/* Prune notification banner */
	.prune-banner {
		background: rgba(212, 255, 0, 0.1);
		border-top: 1px solid rgba(212, 255, 0, 0.3);
		color: var(--color-lime);
		font-family: var(--font-mono);
		font-size: 0.6875rem;
		padding: 6px 1.25rem;
		display: flex;
		align-items: center;
		justify-content: space-between;
	}

	:global(.banner-icon) {
		color: var(--color-lime);
		margin-right: 0.5rem;
	}

	.dismiss-banner-btn {
		background: transparent;
		border: none;
		color: var(--color-lime);
		cursor: pointer;
	}
</style>
