<script lang="ts">
	import WorkspaceHeader from '$lib/components/workspace/WorkspaceHeader.svelte';
	import ExportJobCard from '$lib/components/exports/ExportJobCard.svelte';
	import ExportPreviewModal from '$lib/components/exports/ExportPreviewModal.svelte';
	import {
		exportCenterStore,
		type ExportStatusFilter
	} from '$lib/stores/exportCenterStore.svelte';
	import {
		SlidersHorizontal,
		RotateCw,
		Search,
		CheckCircle2,
		AlertCircle,
		Clock,
		Film,
		ExternalLink,
		Sparkles
	} from 'lucide-svelte';

	$effect(() => {
		exportCenterStore.loadExports();
		return () => {
			exportCenterStore.stopPolling();
		};
	});

	function handleStatusFilter(filter: ExportStatusFilter) {
		exportCenterStore.statusFilter = filter;
		exportCenterStore.loadExports();
	}
</script>

<svelte:head>
	<title>Export Center — FRAMORA</title>
</svelte:head>

<div class="exports-page">
	<WorkspaceHeader />

	<main class="page-content">
		<!-- Top Bar & Title -->
		<div class="page-header">
			<div class="header-titles">
				<div class="title-with-pill">
					<h1 class="page-title">Export Center</h1>
					{#if exportCenterStore.hasActiveJobs}
						<div class="live-pulse-pill" title="Live rendering worker active">
							<span class="pulse-dot"></span>
							<span>Worker Active</span>
						</div>
					{/if}
				</div>
				<p class="page-subtitle">Track, master, preview, and download your rendered video exports</p>
			</div>

			<div class="header-actions">
				<button
					type="button"
					class="refresh-btn"
					onclick={() => exportCenterStore.loadExports()}
					disabled={exportCenterStore.isLoading}
					title="Refresh Render Jobs"
				>
					<RotateCw size={15} class={exportCenterStore.isLoading ? 'spinner' : ''} />
					<span>Refresh</span>
				</button>
			</div>
		</div>

		<!-- Toolbar: Status Filter Tabs & Search -->
		<div class="toolbar">
			<!-- Filter Tabs -->
			<div class="filter-tabs">
				<button
					type="button"
					class="tab-btn"
					class:active={exportCenterStore.statusFilter === 'all'}
					onclick={() => handleStatusFilter('all')}
				>
					<span>All Renders</span>
					<span class="tab-count">{exportCenterStore.totalCount}</span>
				</button>

				<button
					type="button"
					class="tab-btn"
					class:active={exportCenterStore.statusFilter === 'processing'}
					onclick={() => handleStatusFilter('processing')}
				>
					<RotateCw size={12} class={exportCenterStore.processingCount > 0 ? 'spinner' : ''} />
					<span>In Progress</span>
					{#if exportCenterStore.processingCount > 0}
						<span class="tab-count highlight-lime">{exportCenterStore.processingCount}</span>
					{/if}
				</button>

				<button
					type="button"
					class="tab-btn"
					class:active={exportCenterStore.statusFilter === 'completed'}
					onclick={() => handleStatusFilter('completed')}
				>
					<CheckCircle2 size={12} />
					<span>Completed</span>
					<span class="tab-count">{exportCenterStore.completedCount}</span>
				</button>

				<button
					type="button"
					class="tab-btn"
					class:active={exportCenterStore.statusFilter === 'failed'}
					onclick={() => handleStatusFilter('failed')}
				>
					<AlertCircle size={12} />
					<span>Failed</span>
					{#if exportCenterStore.failedCount > 0}
						<span class="tab-count highlight-red">{exportCenterStore.failedCount}</span>
					{/if}
				</button>

				<button
					type="button"
					class="tab-btn"
					class:active={exportCenterStore.statusFilter === 'cancelled'}
					onclick={() => handleStatusFilter('cancelled')}
				>
					<span>Cancelled</span>
				</button>
			</div>

			<!-- Search -->
			<div class="search-box">
				<Search size={14} class="search-icon" />
				<input
					type="text"
					placeholder="Search by title, project, or file..."
					bind:value={exportCenterStore.searchQuery}
					class="search-input"
				/>
			</div>
		</div>

		<!-- Main List / Cards -->
		{#if exportCenterStore.isLoading && exportCenterStore.exports.length === 0}
			<div class="loading-state">
				<RotateCw size={28} class="spinner" />
				<span>Loading render jobs and export artifacts...</span>
			</div>
		{:else if exportCenterStore.error}
			<div class="error-state">
				<AlertCircle size={24} />
				<span>{exportCenterStore.error}</span>
				<button type="button" class="retry-btn" onclick={() => exportCenterStore.loadExports()}>
					Retry
				</button>
			</div>
		{:else if exportCenterStore.filteredExports.length === 0}
			<div class="empty-state">
				<div class="empty-icon-circle">
					<SlidersHorizontal size={30} />
				</div>
				<h3>No export jobs found</h3>
				<p>
					{#if exportCenterStore.searchQuery}
						No render jobs matched "{exportCenterStore.searchQuery}".
					{:else}
						When you export a sequence from the video editor, your FFmpeg render jobs will appear here with progress, preview, and download options.
					{/if}
				</p>
				<a href="/editor" class="empty-cta-btn">
					<Sparkles size={15} />
					<span>Go to Editor to Export</span>
				</a>
			</div>
		{:else}
			<div class="exports-grid">
				{#each exportCenterStore.filteredExports as job (job.job_id)}
					<ExportJobCard {job} />
				{/each}
			</div>
		{/if}
	</main>

	<!-- Preview Modal -->
	{#if exportCenterStore.isPreviewOpen && exportCenterStore.selectedExport}
		<ExportPreviewModal
			job={exportCenterStore.selectedExport}
			onclose={() => exportCenterStore.closePreview()}
		/>
	{/if}
</div>

<style>
	.exports-page {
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

	.title-with-pill {
		display: flex;
		align-items: center;
		gap: 12px;
	}

	.page-title {
		font-size: 24px;
		font-weight: 700;
		color: #f8fafc;
		letter-spacing: -0.02em;
	}

	.live-pulse-pill {
		display: flex;
		align-items: center;
		gap: 6px;
		padding: 3px 10px;
		background: rgba(212, 255, 0, 0.1);
		border: 1px solid rgba(212, 255, 0, 0.3);
		border-radius: 20px;
		font-size: 11px;
		font-weight: 600;
		color: #d4ff00;
	}

	.pulse-dot {
		width: 6px;
		height: 6px;
		border-radius: 50%;
		background: #d4ff00;
		box-shadow: 0 0 8px #d4ff00;
		animation: pulse 1.5s ease-in-out infinite;
	}

	@keyframes pulse {
		0%, 100% { opacity: 1; transform: scale(1); }
		50% { opacity: 0.4; transform: scale(0.85); }
	}

	.page-subtitle {
		font-size: 13px;
		color: #64748b;
	}

	.header-actions {
		display: flex;
		align-items: center;
		gap: 12px;
	}

	.refresh-btn {
		display: flex;
		align-items: center;
		gap: 6px;
		padding: 8px 14px;
		background: #14161a;
		border: 1px solid rgba(255, 255, 255, 0.08);
		border-radius: 6px;
		color: #cbd5e1;
		font-size: 12px;
		font-weight: 500;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.refresh-btn:hover:not(:disabled) {
		background: #1e2026;
		color: #f8fafc;
		border-color: rgba(255, 255, 255, 0.16);
	}

	.refresh-btn:disabled {
		opacity: 0.6;
		cursor: not-allowed;
	}

	.toolbar {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 16px;
		flex-wrap: wrap;
	}

	.filter-tabs {
		display: flex;
		align-items: center;
		gap: 6px;
		background: #131418;
		padding: 4px;
		border-radius: 8px;
		border: 1px solid rgba(255, 255, 255, 0.06);
		flex-wrap: wrap;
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
		padding: 1px 6px;
		border-radius: 10px;
		background: rgba(255, 255, 255, 0.08);
		color: #cbd5e1;
	}

	.tab-count.highlight-lime {
		background: rgba(212, 255, 0, 0.15);
		color: #d4ff00;
	}

	.tab-count.highlight-red {
		background: rgba(239, 68, 68, 0.15);
		color: #f87171;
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
		width: 260px;
		transition: all 0.15s ease;
	}

	.search-input:focus {
		outline: none;
		border-color: rgba(212, 255, 0, 0.4);
		background: #16181d;
	}

	.exports-grid {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(360px, 1fr));
		gap: 16px;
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
		max-width: 440px;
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
		border-radius: 6px;
		text-decoration: none;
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
