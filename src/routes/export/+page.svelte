<script lang="ts">
	import { onMount } from 'svelte';
	import { BRAND } from '$lib/config/brand';
	import { exporter } from '$lib/stores/exportStore.svelte';
	import { editor } from '$lib/stores/editorStore.svelte';
	import { system } from '$lib/stores/systemStore.svelte';
	import Logo from '$lib/components/Logo.svelte';
	import ExportConfigPanel from '$lib/components/export/ExportConfigPanel.svelte';
	import ExportJobRow from '$lib/components/export/ExportJobRow.svelte';
	import ExportJobDetail from '$lib/components/export/ExportJobDetail.svelte';
	import { formatDuration } from '$lib/utils/audioWaveform';
	import { 
		ArrowLeft, Download, Layers, Sparkles, Film, 
		CheckSquare, Square, AlertCircle, RotateCcw, 
		Archive, Cpu, Clock 
	} from 'lucide-svelte';

	let activeTab = $state<'all' | 'completed' | 'processing'>('all');

	onMount(() => {
		exporter.init();
	});

	const displayedJobs = $derived.by(() => {
		if (activeTab === 'completed') {
			return exporter.jobs.filter(j => j.status === 'completed');
		}
		if (activeTab === 'processing') {
			return exporter.jobs.filter(j => j.status === 'processing' || j.status === 'queued');
		}
		return exporter.jobs;
	});

	function handleDispatchNotification() {
		// Switch view to active jobs
		activeTab = 'all';
	}
</script>

<svelte:head>
	<title>{BRAND.name} — Hardware Export & Delivery Suite</title>
	<meta
		name="description"
		content="Multi-pass FFmpeg hardware encoder workstation. Individual MP4 downloads, batch ZIP archives, NVENC acceleration, and vector caption burn-in."
	/>
</svelte:head>

<div class="delivery-center-page">
	<!-- Top Navigation Header -->
	<header class="delivery-header">
		<div class="header-left">
			<a href="/editor" class="nav-back-btn" title="Return to Studio Editor">
				<ArrowLeft size={16} />
				<span>Studio Editor</span>
			</a>
			<div class="header-sep"></div>
			<Logo size="sm" showWordmark={true} />
			<span class="suite-pill">HARDWARE EXPORT & DELIVERY SUITE</span>
		</div>

		<div class="header-center">
			<button
				type="button"
				class="hardware-spec-chip"
				class:hw-accel={system.isHardwareAccelerated}
				onclick={() => system.openModal()}
				title="Click to inspect real hardware detection matrix"
			>
				<Cpu size={13} class="chip-icon" />
				<span>{system.encoderLabel} • {system.isHardwareAccelerated ? 'GPU ACCELERATED' : 'SOFTWARE PIPELINE'}</span>
			</button>
		</div>

		<div class="header-right">
			<!-- Batch ZIP Download Action -->
			<button
				type="button"
				class="batch-zip-btn"
				class:has-selection={exporter.selectedForZipCount > 0}
				onclick={() => exporter.generateBatchZip()}
				disabled={exporter.selectedForZipCount === 0 || exporter.zipLoading}
				title="Create and download ZIP archive of all selected completed renders"
			>
				<Archive size={14} />
				<span>
					{#if exporter.zipLoading}
						PACKAGING ZIP...
					{:else}
						DOWNLOAD BATCH ZIP ({exporter.selectedForZipCount})
					{/if}
				</span>
			</button>

			<a href="/editor" class="btn-primary open-editor-btn">
				<Sparkles size={14} />
				<span>Editor Timeline</span>
			</a>
		</div>
	</header>

	<!-- Main 2-Column Suite Body -->
	<main class="delivery-main-grid">
		<!-- Left: Master Export Dispatch Configuration -->
		<aside class="config-column" aria-label="Export Master Settings">
			<ExportConfigPanel onDispatch={handleDispatchNotification} />

			<!-- Job Details & Telemetry Terminal -->
			<ExportJobDetail />
		</aside>

		<!-- Right: Render Job Queue & Export History -->
		<section class="queue-column" aria-label="Render Queue and Export History">
			<!-- Queue Control Header -->
			<div class="queue-header-bar">
				<div class="queue-filter-tabs">
					<button
						type="button"
						class="filter-tab"
						class:active={activeTab === 'all'}
						onclick={() => (activeTab = 'all')}
					>
						<span>All Renders ({exporter.jobs.length})</span>
					</button>

					<button
						type="button"
						class="filter-tab"
						class:active={activeTab === 'completed'}
						onclick={() => (activeTab = 'completed')}
					>
						<span>Completed ({exporter.completedJobs.length})</span>
					</button>

					<button
						type="button"
						class="filter-tab"
						class:active={activeTab === 'processing'}
						onclick={() => (activeTab = 'processing')}
					>
						<span>In-Flight ({exporter.jobs.filter(j => j.status === 'processing' || j.status === 'queued').length})</span>
					</button>
				</div>

				<!-- Batch Selection Controls -->
				<div class="batch-select-cluster">
					<button
						type="button"
						class="batch-sel-btn"
						onclick={() => exporter.selectAllCompletedForZip()}
						title="Select all completed jobs for ZIP package"
					>
						Select All Completed
					</button>

					<button
						type="button"
						class="batch-sel-btn"
						onclick={() => exporter.clearZipSelection()}
						title="Clear selection"
					>
						Clear Selection
					</button>
				</div>
			</div>

			<!-- Render Job Feed List -->
			{#if displayedJobs.length > 0}
				<div class="job-feed-stack">
					{#each displayedJobs as job (job.id)}
						<ExportJobRow {job} />
					{/each}
				</div>
			{:else}
				<div class="empty-queue-card">
					<Clock size={32} class="empty-icon" />
					<h3 class="empty-title">No Render Jobs in this Queue</h3>
					<p class="empty-desc">
						Configure your target aspect ratio, resolution, and caption burn-in on the left and click "DISPATCH FFMPEG RENDER JOB".
					</p>
				</div>
			{/if}
		</section>
	</main>
</div>

<style>
	.delivery-center-page {
		min-height: 100vh;
		background: #040407;
		color: #fff;
		display: flex;
		flex-direction: column;
		position: relative;
	}

	.delivery-header {
		height: 52px;
		background: #08080c;
		border-bottom: 1px solid var(--border-medium);
		padding: 0 1.25rem;
		display: flex;
		align-items: center;
		justify-content: space-between;
		user-select: none;
		position: sticky;
		top: 0;
		z-index: 30;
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

	.suite-pill {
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

	.hardware-spec-chip {
		display: flex;
		align-items: center;
		gap: 0.45rem;
		background: #0f0f18;
		border: 1px solid var(--border-subtle);
		padding: 4px 10px;
		border-radius: 4px;
		font-family: var(--font-mono);
		font-size: 0.625rem;
		color: var(--text-secondary);
	}

	:global(.chip-icon) {
		color: var(--color-lime);
	}

	.header-right {
		display: flex;
		align-items: center;
		gap: 0.75rem;
	}

	.batch-zip-btn {
		background: #111118;
		border: 1px solid var(--border-medium);
		color: var(--text-muted);
		font-family: var(--font-mono);
		font-size: 0.625rem;
		font-weight: 700;
		padding: 6px 12px;
		border-radius: 4px;
		display: inline-flex;
		align-items: center;
		gap: 0.4rem;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.batch-zip-btn.has-selection {
		background: rgba(212, 255, 0, 0.1);
		border-color: var(--color-lime);
		color: var(--color-lime);
	}

	.batch-zip-btn.has-selection:hover {
		background: var(--color-lime);
		color: #000;
		box-shadow: 0 0 14px rgba(212, 255, 0, 0.35);
	}

	.batch-zip-btn:disabled {
		opacity: 0.4;
		cursor: not-allowed;
	}

	.open-editor-btn {
		display: inline-flex;
		align-items: center;
		gap: 0.45rem;
		background: var(--color-lime);
		color: #000;
		font-family: var(--font-mono);
		font-size: 0.6875rem;
		font-weight: 800;
		padding: 7px 14px;
		border-radius: 4px;
		text-decoration: none;
		transition: all 0.15s ease;
	}

	.open-editor-btn:hover {
		background: #bce600;
		box-shadow: 0 0 16px rgba(212, 255, 0, 0.35);
	}

	/* Suite Main Grid */
	.delivery-main-grid {
		flex: 1;
		display: grid;
		grid-template-columns: 460px 1fr;
		gap: 1.25rem;
		padding: 1.25rem;
		max-width: 1720px;
		width: 100%;
		margin: 0 auto;
		box-sizing: border-box;
	}

	@media (max-width: 1100px) {
		.delivery-main-grid {
			grid-template-columns: 380px 1fr;
		}
	}

	@media (max-width: 900px) {
		.delivery-main-grid {
			grid-template-columns: 1fr;
		}
		.header-center {
			display: none;
		}
	}

	/* Columns */
	.config-column {
		display: flex;
		flex-direction: column;
		gap: 1rem;
	}

	.queue-column {
		display: flex;
		flex-direction: column;
		gap: 0.85rem;
	}

	/* Queue Header Bar */
	.queue-header-bar {
		display: flex;
		align-items: center;
		justify-content: space-between;
		background: #09090f;
		border: 1px solid var(--border-medium);
		padding: 0.5rem 0.85rem;
		border-radius: 4px;
		flex-wrap: wrap;
		gap: 0.5rem;
	}

	.queue-filter-tabs {
		display: flex;
		gap: 0.25rem;
	}

	.filter-tab {
		background: transparent;
		border: none;
		border-bottom: 2px solid transparent;
		color: var(--text-secondary);
		font-family: var(--font-mono);
		font-size: 0.625rem;
		font-weight: 700;
		padding: 4px 8px;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.filter-tab:hover {
		color: #fff;
	}

	.filter-tab.active {
		color: var(--color-lime);
		border-bottom-color: var(--color-lime);
	}

	.batch-select-cluster {
		display: flex;
		gap: 0.35rem;
	}

	.batch-sel-btn {
		background: #111118;
		border: 1px solid var(--border-subtle);
		color: var(--text-secondary);
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		padding: 4px 8px;
		border-radius: 3px;
		cursor: pointer;
	}

	.batch-sel-btn:hover {
		color: #fff;
		border-color: var(--border-medium);
	}

	/* Job Feed Stack */
	.job-feed-stack {
		display: flex;
		flex-direction: column;
		gap: 0.65rem;
	}

	/* Empty State */
	.empty-queue-card {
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
</style>
