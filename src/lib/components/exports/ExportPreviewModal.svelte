<script lang="ts">
	import type { ExportJobSummary } from '$lib/api/timelineClient';
	import { X, Download, Film, CheckCircle2 } from 'lucide-svelte';

	interface Props {
		job: ExportJobSummary;
		onclose: () => void;
	}

	let { job, onclose }: Props = $props();

	let downloadUrl = $derived(job.download_url || `/api/render/download/${job.job_id}`);
</script>

<div
	class="modal-backdrop"
	role="dialog"
	aria-modal="true"
	aria-label="Export Video Preview"
	tabindex="-1"
	onkeydown={(e) => {
		if (e.key === 'Escape') onclose();
	}}
	onclick={(e) => {
		if (e.target === e.currentTarget) onclose();
	}}
>
	<div class="modal-panel">
		<!-- Header -->
		<div class="modal-header">
			<div class="header-info">
				<div class="icon-circle">
					<Film size={18} class="text-lime" />
				</div>
				<div class="titles">
					<h2 class="title">{job.title}</h2>
					<span class="subtitle">{job.project_name} • {job.resolution} ({job.aspect_ratio})</span>
				</div>
			</div>

			<button type="button" class="close-btn" onclick={onclose} aria-label="Close preview">
				<X size={18} />
			</button>
		</div>

		<!-- Body: Video Preview -->
		<div class="modal-body">
			<div class="video-wrapper">
				<video src={downloadUrl} controls autoplay playsinline class="preview-video">
					<track kind="captions" />
				</video>
			</div>

			<div class="meta-strip">
				<div class="meta-item">
					<span class="meta-label">STATUS</span>
					<span class="meta-val status-green">
						<CheckCircle2 size={12} />
						<span>Master Ready</span>
					</span>
				</div>
				<div class="meta-item">
					<span class="meta-label">FORMAT</span>
					<span class="meta-val">{job.format.toUpperCase()} (H.264 / AAC)</span>
				</div>
				<div class="meta-item">
					<span class="meta-label">FRAME RATE</span>
					<span class="meta-val">{job.fps} FPS</span>
				</div>
				{#if job.actual_size_formatted}
					<div class="meta-item">
						<span class="meta-label">SIZE</span>
						<span class="meta-val text-lime">{job.actual_size_formatted}</span>
					</div>
				{/if}
			</div>
		</div>

		<!-- Footer -->
		<div class="modal-footer">
			<button type="button" class="cancel-btn" onclick={onclose}>
				Close
			</button>
			<a href={downloadUrl} download={job.filename} class="download-cta">
				<Download size={15} />
				<span>Download Master Video</span>
			</a>
		</div>
	</div>
</div>

<style>
	.modal-backdrop {
		position: fixed;
		inset: 0;
		background: rgba(0, 0, 0, 0.8);
		backdrop-filter: blur(6px);
		z-index: 1200;
		display: flex;
		align-items: center;
		justify-content: center;
		padding: 20px;
		animation: fadeIn 0.2s ease;
	}

	.modal-panel {
		width: 100%;
		max-width: 820px;
		background: #111215;
		border: 1px solid rgba(255, 255, 255, 0.12);
		border-radius: 12px;
		overflow: hidden;
		box-shadow: 0 30px 80px rgba(0, 0, 0, 0.9);
		display: flex;
		flex-direction: column;
	}

	@keyframes fadeIn {
		from { opacity: 0; }
		to { opacity: 1; }
	}

	.modal-header {
		padding: 16px 20px;
		border-bottom: 1px solid rgba(255, 255, 255, 0.08);
		display: flex;
		align-items: center;
		justify-content: space-between;
	}

	.header-info {
		display: flex;
		align-items: center;
		gap: 12px;
		min-width: 0;
	}

	.icon-circle {
		width: 36px;
		height: 36px;
		border-radius: 8px;
		background: #191c22;
		display: flex;
		align-items: center;
		justify-content: center;
		flex-shrink: 0;
	}

	.text-lime {
		color: #d4ff00;
	}

	.titles {
		display: flex;
		flex-direction: column;
		gap: 2px;
		min-width: 0;
	}

	.title {
		font-size: 15px;
		font-weight: 600;
		color: #f8fafc;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.subtitle {
		font-size: 11px;
		color: #64748b;
	}

	.close-btn {
		width: 32px;
		height: 32px;
		border-radius: 6px;
		background: transparent;
		border: none;
		color: #94a3b8;
		display: flex;
		align-items: center;
		justify-content: center;
		cursor: pointer;
	}

	.close-btn:hover {
		color: #f8fafc;
		background: rgba(255, 255, 255, 0.08);
	}

	.modal-body {
		padding: 20px;
		display: flex;
		flex-direction: column;
		gap: 16px;
		background: #0b0c0e;
	}

	.video-wrapper {
		width: 100%;
		max-height: 480px;
		background: #000;
		border-radius: 8px;
		overflow: hidden;
		display: flex;
		align-items: center;
		justify-content: center;
		border: 1px solid rgba(255, 255, 255, 0.08);
	}

	.preview-video {
		width: 100%;
		max-height: 480px;
		display: block;
	}

	.meta-strip {
		display: grid;
		grid-template-columns: repeat(4, 1fr);
		gap: 12px;
		padding: 12px 16px;
		background: #14161a;
		border: 1px solid rgba(255, 255, 255, 0.06);
		border-radius: 8px;
	}

	.meta-item {
		display: flex;
		flex-direction: column;
		gap: 3px;
	}

	.meta-label {
		font-size: 10px;
		color: #64748b;
		letter-spacing: 0.04em;
	}

	.meta-val {
		font-size: 12px;
		font-weight: 500;
		color: #cbd5e1;
	}

	.status-green {
		display: flex;
		align-items: center;
		gap: 4px;
		color: #10b981;
		font-weight: 600;
	}

	.modal-footer {
		padding: 14px 20px;
		border-top: 1px solid rgba(255, 255, 255, 0.08);
		background: #111215;
		display: flex;
		align-items: center;
		justify-content: flex-end;
		gap: 12px;
	}

	.cancel-btn {
		padding: 8px 16px;
		font-size: 13px;
		color: #94a3b8;
		background: transparent;
		border: 1px solid rgba(255, 255, 255, 0.1);
		border-radius: 6px;
		cursor: pointer;
	}

	.cancel-btn:hover {
		color: #f1f5f9;
		background: rgba(255, 255, 255, 0.05);
	}

	.download-cta {
		display: flex;
		align-items: center;
		gap: 8px;
		padding: 8px 20px;
		font-size: 13px;
		font-weight: 600;
		background: #d4ff00;
		color: #000;
		border-radius: 6px;
		text-decoration: none;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.download-cta:hover {
		background: #c3eb00;
		box-shadow: 0 4px 16px rgba(212, 255, 0, 0.25);
	}
</style>
