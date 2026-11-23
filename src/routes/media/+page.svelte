<script lang="ts">
	import WorkspaceHeader from '$lib/components/workspace/WorkspaceHeader.svelte';
	import MediaAssetCard from '$lib/components/media/MediaAssetCard.svelte';
	import MediaAssetRow from '$lib/components/media/MediaAssetRow.svelte';
	import MediaDetailDrawer from '$lib/components/media/MediaDetailDrawer.svelte';
	import MediaUploadModal from '$lib/components/media/MediaUploadModal.svelte';
	import MediaDeleteGuardModal from '$lib/components/media/MediaDeleteGuardModal.svelte';
	import {
		mediaLibraryStore,
		type MediaTypeFilter,
		type MediaSortOption,
		type SortDirection
	} from '$lib/stores/mediaLibraryStore.svelte';
	import {
		UploadCloud,
		Search,
		Grid,
		List,
		Film,
		Music,
		Image as ImageIcon,
		HardDrive,
		RotateCw,
		AlertCircle
	} from 'lucide-svelte';

	$effect(() => {
		mediaLibraryStore.loadMedia();
	});

	function handleTypeFilter(filter: MediaTypeFilter) {
		mediaLibraryStore.mediaTypeFilter = filter;
	}

	function handleSortChange(e: Event) {
		const target = e.target as HTMLSelectElement;
		mediaLibraryStore.sortBy = target.value as MediaSortOption;
	}

	function toggleSortDirection() {
		mediaLibraryStore.sortDir = mediaLibraryStore.sortDir === 'desc' ? 'asc' : 'desc';
	}
</script>

<svelte:head>
	<title>Media Library — FRAMORA</title>
</svelte:head>

<div class="media-page">
	<WorkspaceHeader />

	<main class="page-content">
		<!-- Top Bar & Title -->
		<div class="page-header">
			<div class="header-titles">
				<h1 class="page-title">Media Library</h1>
				<p class="page-subtitle">Unified studio assets across all editing projects</p>
			</div>

			<div class="header-actions">
				<!-- Storage Telemetry Pill -->
				{#if mediaLibraryStore.storageMetrics}
					<div class="storage-pill" title="Total workspace media storage">
						<HardDrive size={14} class="text-lime" />
						<span class="storage-text">
							{(mediaLibraryStore.storageMetrics.total_used_bytes / (1024 * 1024)).toFixed(1)} MB / {(mediaLibraryStore.storageMetrics.quota_bytes / (1024 * 1024 * 1024)).toFixed(0)} GB
						</span>
						<span class="storage-pct">({mediaLibraryStore.storageMetrics.usage_percent}%)</span>
					</div>
				{/if}

				<button
					type="button"
					class="upload-btn"
					onclick={() => {
						mediaLibraryStore.isUploadModalOpen = true;
					}}
				>
					<UploadCloud size={16} />
					<span>Upload Media</span>
				</button>
			</div>
		</div>

		<!-- Filter & Controls Toolbar -->
		<div class="toolbar">
			<!-- Filter Tabs -->
			<div class="filter-tabs">
				<button
					type="button"
					class="tab-btn"
					class:active={mediaLibraryStore.mediaTypeFilter === 'all'}
					onclick={() => handleTypeFilter('all')}
				>
					<span>All Assets</span>
					<span class="tab-count">{mediaLibraryStore.totalCount}</span>
				</button>

				<button
					type="button"
					class="tab-btn"
					class:active={mediaLibraryStore.mediaTypeFilter === 'video'}
					onclick={() => handleTypeFilter('video')}
				>
					<Film size={13} />
					<span>Videos</span>
					<span class="tab-count">{mediaLibraryStore.videoCount}</span>
				</button>

				<button
					type="button"
					class="tab-btn"
					class:active={mediaLibraryStore.mediaTypeFilter === 'audio'}
					onclick={() => handleTypeFilter('audio')}
				>
					<Music size={13} />
					<span>Audio</span>
					<span class="tab-count">{mediaLibraryStore.audioCount}</span>
				</button>

				<button
					type="button"
					class="tab-btn"
					class:active={mediaLibraryStore.mediaTypeFilter === 'image'}
					onclick={() => handleTypeFilter('image')}
				>
					<ImageIcon size={13} />
					<span>Images</span>
					<span class="tab-count">{mediaLibraryStore.imageCount}</span>
				</button>
			</div>

			<!-- Right Controls: Search, Sort, View Toggle -->
			<div class="toolbar-controls">
				<!-- Search Input -->
				<div class="search-box">
					<Search size={14} class="search-icon" />
					<input
						type="text"
						placeholder="Search by filename..."
						bind:value={mediaLibraryStore.searchQuery}
						class="search-input"
					/>
				</div>

				<!-- Sort Dropdown -->
				<div class="sort-box">
					<select
						value={mediaLibraryStore.sortBy}
						onchange={handleSortChange}
						class="sort-select"
						aria-label="Sort assets"
					>
						<option value="created_at">Date Added</option>
						<option value="original_filename">Filename</option>
						<option value="file_size_bytes">File Size</option>
						<option value="duration_seconds">Duration</option>
					</select>

					<button
						type="button"
						class="sort-dir-btn"
						onclick={toggleSortDirection}
						title={`Sort ${mediaLibraryStore.sortDir === 'desc' ? 'Ascending' : 'Descending'}`}
					>
						{mediaLibraryStore.sortDir === 'desc' ? '↓' : '↑'}
					</button>
				</div>

				<!-- View Mode Toggle -->
				<div class="view-toggle">
					<button
						type="button"
						class="view-btn"
						class:active={mediaLibraryStore.viewMode === 'grid'}
						onclick={() => (mediaLibraryStore.viewMode = 'grid')}
						title="Grid View"
						aria-label="Grid view"
					>
						<Grid size={15} />
					</button>
					<button
						type="button"
						class="view-btn"
						class:active={mediaLibraryStore.viewMode === 'list'}
						onclick={() => (mediaLibraryStore.viewMode = 'list')}
						title="List View"
						aria-label="List view"
					>
						<List size={15} />
					</button>
				</div>
			</div>
		</div>

		<!-- Content View -->
		{#if mediaLibraryStore.isLoading && mediaLibraryStore.assets.length === 0}
			<div class="loading-state">
				<RotateCw size={28} class="spinner" />
				<span>Loading studio media assets...</span>
			</div>
		{:else if mediaLibraryStore.error}
			<div class="error-state">
				<AlertCircle size={24} />
				<span>{mediaLibraryStore.error}</span>
				<button type="button" class="retry-btn" onclick={() => mediaLibraryStore.loadMedia()}>
					Retry
				</button>
			</div>
		{:else if mediaLibraryStore.filteredAssets.length === 0}
			<div class="empty-state">
				<div class="empty-icon-circle">
					<UploadCloud size={32} />
				</div>
				<h3>No media assets found</h3>
				<p>
					{#if mediaLibraryStore.searchQuery}
						No assets matched "{mediaLibraryStore.searchQuery}". Try a different search term.
					{:else}
						Upload video footage, audio tracks, or images to begin assembling timelines.
					{/if}
				</p>
				<button
					type="button"
					class="empty-cta-btn"
					onclick={() => {
						mediaLibraryStore.isUploadModalOpen = true;
					}}
				>
					<UploadCloud size={16} />
					<span>Upload First Asset</span>
				</button>
			</div>
		{:else}
			{#if mediaLibraryStore.viewMode === 'grid'}
				<div class="assets-grid">
					{#each mediaLibraryStore.filteredAssets as asset (asset.id)}
						<MediaAssetCard {asset} />
					{/each}
				</div>
			{:else}
				<div class="assets-list">
					<div class="list-header">
						<span>NAME</span>
						<span>TYPE</span>
						<span>DURATION</span>
						<span>SPEC</span>
						<span>SIZE</span>
						<span>PROJECT USAGE</span>
						<span>UPLOADED</span>
						<span>ACTIONS</span>
					</div>
					{#each mediaLibraryStore.filteredAssets as asset (asset.id)}
						<MediaAssetRow {asset} />
					{/each}
				</div>
			{/if}
		{/if}
	</main>

	<!-- Detail Drawer -->
	{#if mediaLibraryStore.isDetailDrawerOpen && mediaLibraryStore.selectedAsset}
		<MediaDetailDrawer
			asset={mediaLibraryStore.selectedAsset}
			onclose={() => mediaLibraryStore.closeDetail()}
		/>
	{/if}

	<!-- Upload Modal -->
	{#if mediaLibraryStore.isUploadModalOpen}
		<MediaUploadModal onclose={() => (mediaLibraryStore.isUploadModalOpen = false)} />
	{/if}

	<!-- Delete Guard Modal -->
	{#if mediaLibraryStore.isDeleteConfirmOpen}
		<MediaDeleteGuardModal onclose={() => (mediaLibraryStore.isDeleteConfirmOpen = false)} />
	{/if}
</div>

<style>
	.media-page {
		min-height: 100vh;
		background: #0b0c0e;
		color: #f1f5f9;
		display: flex;
		flex-direction: column;
	}

	.page-content {
		max-width: 1380px;
		width: 100%;
		margin: 0 auto;
		padding: 32px 24px 60px;
		display: flex;
		flex-direction: column;
		gap: 24px;
	}

	.page-header {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 20px;
		flex-wrap: wrap;
	}

	.header-titles {
		display: flex;
		flex-direction: column;
		gap: 4px;
	}

	.page-title {
		font-size: 24px;
		font-weight: 700;
		color: #f8fafc;
		letter-spacing: -0.02em;
	}

	.page-subtitle {
		font-size: 13px;
		color: #64748b;
	}

	.header-actions {
		display: flex;
		align-items: center;
		gap: 14px;
	}

	.storage-pill {
		display: flex;
		align-items: center;
		gap: 7px;
		padding: 7px 12px;
		background: #14161a;
		border: 1px solid rgba(255, 255, 255, 0.08);
		border-radius: 6px;
		font-size: 12px;
		color: #cbd5e1;
	}

	:global(.text-lime) {
		color: #d4ff00;
	}

	.storage-pct {
		color: #64748b;
		font-size: 11px;
	}

	.upload-btn {
		display: flex;
		align-items: center;
		gap: 8px;
		padding: 8px 18px;
		background: #d4ff00;
		color: #000;
		font-size: 13px;
		font-weight: 600;
		border: none;
		border-radius: 6px;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.upload-btn:hover {
		background: #c3eb00;
		box-shadow: 0 4px 16px rgba(212, 255, 0, 0.25);
	}

	.toolbar {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 16px;
		flex-wrap: wrap;
		padding-bottom: 4px;
	}

	.filter-tabs {
		display: flex;
		align-items: center;
		gap: 6px;
		background: #131418;
		padding: 4px;
		border-radius: 8px;
		border: 1px solid rgba(255, 255, 255, 0.06);
	}

	.tab-btn {
		display: flex;
		align-items: center;
		gap: 6px;
		padding: 6px 12px;
		font-size: 12px;
		font-weight: 500;
		color: #94a3b8;
		background: transparent;
		border: none;
		border-radius: 6px;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.tab-btn:hover {
		color: #f1f5f9;
	}

	.tab-btn.active {
		background: #1e2026;
		color: #f8fafc;
		border: 1px solid rgba(255, 255, 255, 0.08);
	}

	.tab-count {
		font-size: 10px;
		padding: 1px 5px;
		border-radius: 10px;
		background: rgba(255, 255, 255, 0.08);
		color: #cbd5e1;
	}

	.toolbar-controls {
		display: flex;
		align-items: center;
		gap: 10px;
		flex-wrap: wrap;
	}

	.search-box {
		position: relative;
		display: flex;
		align-items: center;
	}

	:global(.search-icon) {
		position: absolute;
		left: 10px;
		color: #64748b;
		pointer-events: none;
	}

	.search-input {
		padding: 7px 12px 7px 32px;
		background: #131418;
		border: 1px solid rgba(255, 255, 255, 0.08);
		border-radius: 6px;
		color: #f1f5f9;
		font-size: 12px;
		width: 220px;
		transition: all 0.15s ease;
	}

	.search-input:focus {
		outline: none;
		border-color: rgba(212, 255, 0, 0.4);
		background: #16181d;
	}

	.sort-box {
		display: flex;
		align-items: center;
		background: #131418;
		border: 1px solid rgba(255, 255, 255, 0.08);
		border-radius: 6px;
		overflow: hidden;
	}

	.sort-select {
		padding: 7px 10px;
		background: transparent;
		border: none;
		color: #cbd5e1;
		font-size: 12px;
		cursor: pointer;
		outline: none;
	}

	.sort-dir-btn {
		padding: 7px 10px;
		background: transparent;
		border: none;
		border-left: 1px solid rgba(255, 255, 255, 0.08);
		color: #94a3b8;
		font-size: 12px;
		cursor: pointer;
	}

	.sort-dir-btn:hover {
		color: #f8fafc;
	}

	.view-toggle {
		display: flex;
		align-items: center;
		background: #131418;
		border: 1px solid rgba(255, 255, 255, 0.08);
		border-radius: 6px;
		padding: 2px;
	}

	.view-btn {
		width: 28px;
		height: 28px;
		display: flex;
		align-items: center;
		justify-content: center;
		border: none;
		background: transparent;
		color: #64748b;
		border-radius: 4px;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.view-btn:hover {
		color: #cbd5e1;
	}

	.view-btn.active {
		background: #1e2026;
		color: #d4ff00;
	}

	.assets-grid {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
		gap: 16px;
	}

	.assets-list {
		display: flex;
		flex-direction: column;
	}

	.list-header {
		display: grid;
		grid-template-columns: 2.5fr 1fr 1fr 1.2fr 1fr 1.5fr 1.2fr 48px;
		padding: 8px 16px;
		font-size: 11px;
		font-weight: 600;
		color: #64748b;
		letter-spacing: 0.04em;
	}

	.loading-state,
	.empty-state,
	.error-state {
		padding: 70px 20px;
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		text-align: center;
		gap: 14px;
	}

	:global(.spinner) {
		color: #d4ff00;
		animation: spin 1s linear infinite;
	}

	@keyframes spin {
		from { transform: rotate(0deg); }
		to { transform: rotate(360deg); }
	}

	.empty-icon-circle {
		width: 64px;
		height: 64px;
		border-radius: 50%;
		background: #14161a;
		border: 1px solid rgba(255, 255, 255, 0.08);
		color: #64748b;
		display: flex;
		align-items: center;
		justify-content: center;
	}

	.empty-state h3 {
		font-size: 16px;
		font-weight: 600;
		color: #f1f5f9;
	}

	.empty-state p {
		font-size: 13px;
		color: #64748b;
		max-width: 400px;
	}

	.empty-cta-btn {
		display: flex;
		align-items: center;
		gap: 8px;
		padding: 9px 20px;
		background: #d4ff00;
		color: #000;
		font-size: 13px;
		font-weight: 600;
		border: none;
		border-radius: 6px;
		cursor: pointer;
		margin-top: 8px;
		transition: all 0.15s ease;
	}

	.empty-cta-btn:hover {
		background: #c3eb00;
	}

	.error-state {
		color: #f87171;
	}

	.retry-btn {
		padding: 6px 14px;
		background: #1e2026;
		border: 1px solid rgba(255, 255, 255, 0.1);
		color: #f1f5f9;
		border-radius: 6px;
		cursor: pointer;
	}
</style>
