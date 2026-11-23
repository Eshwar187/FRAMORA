<script lang="ts">
	import type { ExportJobSummary } from '$lib/api/timelineClient';
	import { exportCenterStore } from '$lib/stores/exportCenterStore.svelte';
	import {
		Film,
		CheckCircle2,
		AlertCircle,
		Clock,
		RotateCw,
		XCircle,
		Download,
		Eye,
		FolderGit2,
		ExternalLink,
		Sliders,
		Loader2
	} from 'lucide-svelte';

	interface Props {
		job: ExportJobSummary;
	}

	let { job }: Props = $props();

	function handlePreview() {
		exportCenterStore.openPreview(job);
	}

	function handleRetry() {
		exportCenterStore.retry(job.job_id);
	}

	function handleCancel() {
		exportCenterStore.cancel(job.job_id);
	}

	let isProcessing = $derived(
		job.status === 'processing' || job.status === 'running' || job.status === 'queued'
	);
</script>

<div class="export-card {job.status}">
	<!-- Top Row: Project & Status -->
	<div class="card-top">
		<div class="project-pill">
			<FolderGit2 size={13} />
			<span class="project-title">{job.project_name}</span>
		</div>

		<!-- Status Pill -->
		<div class="status-badge {job.status}">
			{#if job.status === 'completed'}
				<CheckCircle2 size={12} />
				<span>Completed</span>
			{:else if job.status === 'processing' || job.status === 'running'}
				<Loader2 size={12} class="spinner" />
				<span>Rendering {job.progress}%</span>
			{:else if job.status === 'queued'}
				<Clock size={12} />
				<span>Queued</span>
			{:else if job.status === 'failed'}
				<AlertCircle size={12} />
				<span>Failed</span>
			{:else}
				<XCircle size={12} />
				<span>Cancelled</span>
			{/if}
		</div>
	</div>

	<!-- Title & Filename -->
	<div class="card-body">
		<h3 class="export-title" title={job.title}>{job.title}</h3>
		<span class="export-filename" title={job.filename}>{job.filename}</span>

		<!-- Progress Bar for Active Jobs -->
		{#if isProcessing}
			<div class="progress-section">
				<div class="progress-bar-wrap">
					<div class="progress-fill" style="width: {job.progress}%"></div>
				</div>
				<div class="progress-meta">
					<span class="stage-text">Stage: {job.current_stage.replace('_', ' ')}</span>
					<span class="percent-text">{job.progress}%</span>
				</div>
			</div>
		{/if}

		<!-- Error Message for Failed Jobs -->
		{#if job.status === 'failed' && job.error_message}
			<div class="error-banner">
				<AlertCircle size={14} class="flex-shrink-0" />
				<span class="error-text">{job.error_message}</span>
			</div>
		{/if}

		<!-- Specifications Grid -->
		<div class="specs-grid">
			<div class="spec-item">
				<span class="spec-label">Resolution</span>
				<span class="spec-value">{job.resolution}</span>
			</div>
			<div class="spec-item">
				<span class="spec-label">Aspect</span>
				<span class="spec-value">{job.aspect_ratio}</span>
			</div>
			<div class="spec-item">
				<span class="spec-label">FPS</span>
				<span class="spec-value">{job.fps} fps</span>
			</div>
			<div class="spec-item">
				<span class="spec-label">Duration</span>
				<span class="spec-value">{job.duration.toFixed(1)}s</span>
			</div>
			{#if job.actual_size_formatted}
				<div class="spec-item">
					<span class="spec-label">File Size</span>
					<span class="spec-value highlight-size">{job.actual_size_formatted}</span>
				</div>
			{/if}
		</div>
	</div>

	<!-- Bottom Action Bar -->
	<div class="card-footer">
		<div class="date-info">
			<Clock size={12} />
			<span>{new Date(job.created_at).toLocaleDateString(undefined, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })}</span>
		</div>

		<div class="actions-group">
			{#if job.project_id && job.project_id !== 'default'}
				<a href={`/editor?project=${job.project_id}`} class="project-btn" title="Open Originating Project">
					<ExternalLink size={13} />
				</a>
			{/if}

			{#if job.status === 'completed'}
				<button type="button" class="preview-btn" onclick={handlePreview} title="Preview Video">
					<Eye size={14} />
					<span>Preview</span>
				</button>
				<a
					href={job.download_url || `/api/render/download/${job.job_id}`}
					download={job.filename}
					class="download-btn"
					title="Download Rendered Master"
				>
					<Download size={14} />
					<span>Download</span>
				</a>
			{:else if job.status === 'failed' || job.status === 'cancelled'}
				<button type="button" class="retry-btn" onclick={handleRetry}>
					<RotateCw size={13} />
					<span>Retry Render</span>
				</button>
			{:else if isProcessing}
				<button type="button" class="cancel-btn" onclick={handleCancel}>
					<XCircle size={13} />
					<span>Cancel</span>
				</button>
			{/if}
		</div>
	</div>
</div>

<style>
	.export-card {
		background: #121316;
		border: 1px solid rgba(255, 255, 255, 0.08);
		border-radius: 10px;
		display: flex;
		flex-direction: column;
		overflow: hidden;
		transition: all 0.2s cubic-bezier(0.16, 1, 0.3, 1);
	}

	.export-card:hover {
		border-color: rgba(255, 255, 255, 0.16);
		transform: translateY(-2px);
		box-shadow: 0 12px 28px -10px rgba(0, 0, 0, 0.6);
	}

	.export-card.completed {
		border-left: 3px solid #10b981;
	}

	.export-card.processing,
	.export-card.running {
		border-left: 3px solid #d4ff00;
	}

	.export-card.failed {
		border-left: 3px solid #ef4444;
	}

	.export-card.cancelled {
		border-left: 3px solid #64748b;
	}

	.card-top {
		padding: 14px 16px 10px;
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 12px;
	}

	.project-pill {
		display: flex;
		align-items: center;
		gap: 6px;
		font-size: 12px;
		font-weight: 500;
		color: #94a3b8;
		background: #181a1f;
		padding: 3px 8px;
		border-radius: 4px;
		max-width: 220px;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.project-title {
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.status-badge {
		display: inline-flex;
		align-items: center;
		gap: 5px;
		font-size: 11px;
		font-weight: 600;
		padding: 3px 8px;
		border-radius: 4px;
	}

	.status-badge.completed {
		background: rgba(16, 185, 129, 0.12);
		color: #10b981;
		border: 1px solid rgba(16, 185, 129, 0.25);
	}

	.status-badge.processing,
	.status-badge.running {
		background: rgba(212, 255, 0, 0.12);
		color: #d4ff00;
		border: 1px solid rgba(212, 255, 0, 0.25);
	}

	.status-badge.queued {
		background: rgba(56, 189, 248, 0.12);
		color: #38bdf8;
		border: 1px solid rgba(56, 189, 248, 0.25);
	}

	.status-badge.failed {
		background: rgba(239, 68, 68, 0.12);
		color: #f87171;
		border: 1px solid rgba(239, 68, 68, 0.25);
	}

	.status-badge.cancelled {
		background: rgba(255, 255, 255, 0.05);
		color: #94a3b8;
		border: 1px solid rgba(255, 255, 255, 0.08);
	}

	.spinner {
		animation: spin 1s linear infinite;
	}

	@keyframes spin {
		from { transform: rotate(0deg); }
		to { transform: rotate(360deg); }
	}

	.card-body {
		padding: 0 16px 14px;
		display: flex;
		flex-direction: column;
		gap: 10px;
	}

	.export-title {
		font-size: 15px;
		font-weight: 600;
		color: #f8fafc;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.export-filename {
		font-size: 12px;
		color: #64748b;
		font-family: monospace;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.progress-section {
		display: flex;
		flex-direction: column;
		gap: 5px;
		margin-top: 4px;
	}

	.progress-bar-wrap {
		width: 100%;
		height: 6px;
		background: #181a1f;
		border-radius: 3px;
		overflow: hidden;
		border: 1px solid rgba(255, 255, 255, 0.06);
	}

	.progress-fill {
		height: 100%;
		background: #d4ff00;
		transition: width 0.3s ease;
	}

	.progress-meta {
		display: flex;
		align-items: center;
		justify-content: space-between;
		font-size: 11px;
	}

	.stage-text {
		color: #94a3b8;
		text-transform: capitalize;
	}

	.percent-text {
		color: #d4ff00;
		font-weight: 600;
	}

	.error-banner {
		padding: 8px 10px;
		background: rgba(239, 68, 68, 0.1);
		border: 1px solid rgba(239, 68, 68, 0.2);
		border-radius: 6px;
		display: flex;
		align-items: center;
		gap: 6px;
		color: #f87171;
		font-size: 11px;
	}

	.error-text {
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.specs-grid {
		display: grid;
		grid-template-columns: repeat(4, 1fr) auto;
		gap: 8px;
		padding: 10px;
		background: #0d0e11;
		border: 1px solid rgba(255, 255, 255, 0.05);
		border-radius: 6px;
		margin-top: 4px;
	}

	.spec-item {
		display: flex;
		flex-direction: column;
		gap: 2px;
	}

	.spec-label {
		font-size: 10px;
		color: #64748b;
		text-transform: uppercase;
		letter-spacing: 0.04em;
	}

	.spec-value {
		font-size: 12px;
		font-weight: 500;
		color: #cbd5e1;
		font-variant-numeric: tabular-nums;
	}

	.highlight-size {
		color: #10b981;
		font-weight: 600;
	}

	.card-footer {
		padding: 12px 16px;
		border-top: 1px solid rgba(255, 255, 255, 0.06);
		background: #0e0f12;
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 12px;
	}

	.date-info {
		display: flex;
		align-items: center;
		gap: 5px;
		font-size: 11px;
		color: #64748b;
	}

	.actions-group {
		display: flex;
		align-items: center;
		gap: 8px;
	}

	.project-btn {
		width: 30px;
		height: 30px;
		display: flex;
		align-items: center;
		justify-content: center;
		border-radius: 6px;
		background: #181a1f;
		border: 1px solid rgba(255, 255, 255, 0.08);
		color: #94a3b8;
		transition: all 0.15s ease;
	}

	.project-btn:hover {
		color: #f1f5f9;
		border-color: rgba(255, 255, 255, 0.2);
	}

	.preview-btn {
		display: flex;
		align-items: center;
		gap: 5px;
		padding: 6px 12px;
		border-radius: 6px;
		background: #1e2026;
		border: 1px solid rgba(255, 255, 255, 0.1);
		color: #cbd5e1;
		font-size: 12px;
		font-weight: 500;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.preview-btn:hover {
		background: #282c35;
		color: #f8fafc;
	}

	.download-btn {
		display: flex;
		align-items: center;
		gap: 5px;
		padding: 6px 12px;
		border-radius: 6px;
		background: #d4ff00;
		border: none;
		color: #000;
		font-size: 12px;
		font-weight: 600;
		text-decoration: none;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.download-btn:hover {
		background: #c3eb00;
		box-shadow: 0 4px 14px rgba(212, 255, 0, 0.25);
	}

	.retry-btn {
		display: flex;
		align-items: center;
		gap: 5px;
		padding: 6px 12px;
		border-radius: 6px;
		background: #1e2026;
		border: 1px solid rgba(255, 255, 255, 0.1);
		color: #cbd5e1;
		font-size: 12px;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.retry-btn:hover {
		background: #282c35;
		color: #f8fafc;
	}

	.cancel-btn {
		display: flex;
		align-items: center;
		gap: 5px;
		padding: 6px 12px;
		border-radius: 6px;
		background: rgba(239, 68, 68, 0.1);
		border: 1px solid rgba(239, 68, 68, 0.2);
		color: #f87171;
		font-size: 12px;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.cancel-btn:hover {
		background: rgba(239, 68, 68, 0.2);
		color: #fca5a5;
	}
</style>
