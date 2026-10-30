<script lang="ts">
	import type { ExportJobItem } from '$lib/types/export';
	import { exporter } from '$lib/stores/exportStore.svelte';
	import { formatDuration } from '$lib/utils/audioWaveform';
	import { 
		Film, CheckCircle2, AlertCircle, XCircle, Clock, 
		Download, RotateCcw, X, Layers, Cpu, Sparkles 
	} from 'lucide-svelte';

	interface Props {
		job: ExportJobItem;
	}

	let { job }: Props = $props();

	function handleDownload() {
		if (job.downloadUrl) {
			const a = document.createElement('a');
			a.href = job.downloadUrl;
			a.download = `${job.title}_${job.aspectRatio.replace(':', 'x')}.${job.format}`;
			document.body.appendChild(a);
			a.click();
			document.body.removeChild(a);
		}
	}
</script>

<div 
	class="job-card status-{job.status}"
	class:is-active={exporter.activeJobId === job.id}
	onclick={() => (exporter.activeJobId = job.id)}
	role="button"
	tabindex="0"
	onkeydown={(e) => e.key === 'Enter' && (exporter.activeJobId = job.id)}
>
	<!-- Col 1: Select Checkbox for Batch ZIP (if completed) -->
	<div class="col-select" onclick={(e) => e.stopPropagation()} role="presentation">
		{#if job.status === 'completed'}
			<input
				type="checkbox"
				checked={job.isSelectedForZip}
				onchange={() => exporter.toggleSelectForZip(job.id)}
				class="zip-checkbox"
				title="Select for batch ZIP download"
			/>
		{:else}
			<div class="placeholder-dot"></div>
		{/if}
	</div>

	<!-- Col 2: Thumbnail / Status Glyph -->
	<div class="col-thumb">
		<div class="thumb-box">
			<Film size={18} class="thumb-icon" />
			<span class="dur-badge">{formatDuration(job.duration)}</span>
		</div>
	</div>

	<!-- Col 3: Title, Stage & Progress Bar -->
	<div class="col-main">
		<div class="main-top">
			<div class="title-group">
				<h4 class="job-title" title={job.title}>{job.title}</h4>
				<span class="job-id-stamp">{job.id}</span>
			</div>

			<div class="status-indicator-badge">
				{#if job.status === 'completed'}
					<CheckCircle2 size={12} class="status-icon green" />
					<span class="status-text green">COMPLETED</span>
				{:else if job.status === 'processing'}
					<Cpu size={12} class="status-icon lime spin-pulse" />
					<span class="status-text lime">RENDERING {job.progress}%</span>
				{:else if job.status === 'queued'}
					<Clock size={12} class="status-icon yellow" />
					<span class="status-text yellow">QUEUED</span>
				{:else if job.status === 'failed'}
					<AlertCircle size={12} class="status-icon red" />
					<span class="status-text red">FAILED</span>
				{:else if job.status === 'cancelled'}
					<XCircle size={12} class="status-icon gray" />
					<span class="status-text gray">CANCELLED</span>
				{/if}
			</div>
		</div>

		<!-- Progress Bar for In-Flight Jobs -->
		{#if job.status === 'processing' || job.status === 'queued'}
			<div class="progress-track">
				<div class="progress-fill" style="width: {job.progress}%;"></div>
			</div>
			<div class="stage-sub-label">
				STAGE: {job.currentStage.replace(/_/g, ' ').toUpperCase()}
			</div>
		{/if}

		<!-- Failure reason message if failed -->
		{#if job.status === 'failed' && job.errorMessage}
			<div class="error-msg-box">
				{job.errorMessage}
			</div>
		{/if}

		<!-- Telemetry specs row -->
		<div class="meta-specs-row">
			<span class="spec-tag">{job.aspectRatio}</span>
			<span class="spec-tag">{job.resolution}</span>
			<span class="spec-tag">{job.fps} FPS</span>
			<span class="spec-tag">{job.format.toUpperCase()}</span>
			{#if job.burnCaptions}
				<span class="spec-tag lime">CAPTIONS BURNED</span>
			{/if}
			{#if job.actualSizeFormatted}
				<span class="spec-tag size">{job.actualSizeFormatted}</span>
			{:else if job.estimatedSizeBytes}
				<span class="spec-tag size">Est: ~{(job.estimatedSizeBytes / (1024 * 1024)).toFixed(1)} MB</span>
			{/if}
		</div>
	</div>

	<!-- Col 4: Action Buttons -->
	<div class="col-actions" onclick={(e) => e.stopPropagation()} role="presentation">
		{#if job.status === 'completed'}
			<button
				type="button"
				class="action-btn download-btn"
				onclick={handleDownload}
				title="Download MP4 Master"
			>
				<Download size={13} />
				<span>Download</span>
			</button>
		{:else if job.status === 'processing' || job.status === 'queued'}
			<button
				type="button"
				class="action-btn cancel-btn"
				onclick={() => exporter.cancel(job.id)}
				title="Cancel render job"
			>
				<X size={13} />
				<span>Cancel</span>
			</button>
		{:else if job.status === 'failed' || job.status === 'cancelled'}
			<button
				type="button"
				class="action-btn retry-btn"
				onclick={() => exporter.retry(job.id)}
				title="Retry render job"
			>
				<RotateCcw size={13} />
				<span>Retry</span>
			</button>
		{/if}
	</div>
</div>

<style>
	.job-card {
		background: #09090e;
		border: 1px solid var(--border-medium);
		border-radius: 4px;
		padding: 0.75rem 0.85rem;
		display: grid;
		grid-template-columns: 24px 70px 1fr auto;
		gap: 0.85rem;
		align-items: center;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.job-card:hover {
		background: #0e0e16;
		border-color: #333344;
	}

	.job-card.is-active {
		border-color: var(--color-lime);
		background: #0d0f14;
		box-shadow: inset 2px 0 0 var(--color-lime);
	}

	.col-select {
		display: flex;
		justify-content: center;
	}

	.zip-checkbox {
		width: 16px;
		height: 16px;
		accent-color: var(--color-lime);
		cursor: pointer;
	}

	.placeholder-dot {
		width: 4px;
		height: 4px;
		border-radius: 50%;
		background: #222;
	}

	/* Thumb */
	.thumb-box {
		width: 100%;
		height: 52px;
		background: #040407;
		border: 1px solid var(--border-subtle);
		border-radius: 3px;
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		position: relative;
	}

	:global(.thumb-icon) {
		color: var(--text-muted);
	}

	.dur-badge {
		position: absolute;
		bottom: 2px;
		right: 3px;
		font-family: var(--font-mono);
		font-size: 0.45rem;
		color: var(--color-lime);
		font-weight: 700;
	}

	/* Main */
	.col-main {
		display: flex;
		flex-direction: column;
		gap: 0.3rem;
	}

	.main-top {
		display: flex;
		align-items: center;
		justify-content: space-between;
	}

	.title-group {
		display: flex;
		align-items: baseline;
		gap: 0.5rem;
	}

	.job-title {
		font-family: var(--font-display);
		font-size: 0.875rem;
		font-weight: 700;
		color: #fff;
		margin: 0;
	}

	.job-id-stamp {
		font-family: var(--font-mono);
		font-size: 0.5rem;
		color: var(--text-muted);
	}

	.status-indicator-badge {
		display: inline-flex;
		align-items: center;
		gap: 0.3rem;
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		font-weight: 800;
	}

	.status-text.green {
		color: #22c55e;
	}
	:global(.status-icon.green) {
		color: #22c55e;
	}

	.status-text.lime {
		color: var(--color-lime);
	}
	:global(.status-icon.lime) {
		color: var(--color-lime);
	}

	.status-text.yellow {
		color: #f59e0b;
	}
	:global(.status-icon.yellow) {
		color: #f59e0b;
	}

	.status-text.red {
		color: #ef4444;
	}
	:global(.status-icon.red) {
		color: #ef4444;
	}

	.status-text.gray {
		color: #71717a;
	}
	:global(.status-icon.gray) {
		color: #71717a;
	}

	/* Progress */
	.progress-track {
		width: 100%;
		height: 4px;
		background: #14141f;
		border-radius: 2px;
		overflow: hidden;
	}

	.progress-fill {
		height: 100%;
		background: var(--color-lime);
		transition: width 0.3s ease;
	}

	.stage-sub-label {
		font-family: var(--font-mono);
		font-size: 0.5rem;
		color: var(--color-lime);
		font-weight: 700;
	}

	.error-msg-box {
		background: rgba(239, 68, 68, 0.1);
		border-left: 2px solid #ef4444;
		color: #fca5a5;
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		padding: 3px 6px;
	}

	.meta-specs-row {
		display: flex;
		align-items: center;
		gap: 0.35rem;
		flex-wrap: wrap;
	}

	.spec-tag {
		font-family: var(--font-mono);
		font-size: 0.5rem;
		background: #12121a;
		border: 1px solid var(--border-subtle);
		color: var(--text-muted);
		padding: 1px 5px;
		border-radius: 2px;
	}

	.spec-tag.lime {
		color: var(--color-lime);
		border-color: rgba(212, 255, 0, 0.3);
	}

	.spec-tag.size {
		color: #fff;
		font-weight: 700;
	}

	/* Actions */
	.col-actions {
		display: flex;
		align-items: center;
	}

	.action-btn {
		font-family: var(--font-mono);
		font-size: 0.625rem;
		font-weight: 800;
		padding: 6px 12px;
		border-radius: 3px;
		cursor: pointer;
		display: inline-flex;
		align-items: center;
		gap: 0.35rem;
		transition: all 0.15s ease;
	}

	.download-btn {
		background: var(--color-lime);
		color: #000;
		border: none;
	}

	.download-btn:hover {
		background: #bce600;
		box-shadow: 0 0 10px rgba(212, 255, 0, 0.3);
	}

	.cancel-btn {
		background: #181822;
		border: 1px solid var(--border-medium);
		color: var(--text-secondary);
	}

	.cancel-btn:hover {
		color: #ef4444;
		border-color: #ef4444;
	}

	.retry-btn {
		background: rgba(212, 255, 0, 0.1);
		border: 1px solid rgba(212, 255, 0, 0.3);
		color: var(--color-lime);
	}

	.retry-btn:hover {
		background: var(--color-lime);
		color: #000;
	}

	@media (max-width: 768px) {
		.job-card {
			grid-template-columns: 24px 1fr;
		}
		.col-thumb {
			display: none;
		}
		.col-actions {
			grid-column: 2;
			justify-content: flex-end;
		}
	}
</style>
