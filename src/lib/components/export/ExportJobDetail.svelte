<script lang="ts">
	import { exporter } from '$lib/stores/exportStore.svelte';
	import { formatDuration } from '$lib/utils/audioWaveform';
	import { 
		Terminal, Cpu, CheckCircle2, AlertTriangle, 
		Clock, Film, Download, Shield 
	} from 'lucide-svelte';

	const active = $derived(exporter.activeJob);
</script>

{#if active}
	<div class="job-detail-panel">
		<div class="panel-header">
			<div class="header-left">
				<Terminal size={14} class="term-icon" />
				<span class="panel-title">TELEMETRY & HARDWARE RENDER LOGS</span>
			</div>
			<span class="job-stamp">ID: {active.id}</span>
		</div>

		<!-- Target Snapshot -->
		<div class="snapshot-card">
			<div class="snap-title-row">
				<h4 class="snap-title">{active.title}</h4>
				<span class="snap-status status-{active.status}">{active.status.toUpperCase()}</span>
			</div>

			<div class="metrics-grid">
				<div class="metric-unit">
					<span class="m-lbl">TARGET ASPECT</span>
					<span class="m-val lime">{active.aspectRatio}</span>
				</div>
				<div class="metric-unit">
					<span class="m-lbl">RESOLUTION</span>
					<span class="m-val">{active.resolution}</span>
				</div>
				<div class="metric-unit">
					<span class="m-lbl">FRAME RATE</span>
					<span class="m-val">{active.fps} FPS</span>
				</div>
				<div class="metric-unit">
					<span class="m-lbl">RUNTIME</span>
					<span class="m-val">{formatDuration(active.duration)}</span>
				</div>
			</div>
		</div>

		<!-- Terminal Activity Logs -->
		<div class="terminal-box">
			<div class="term-bar">
				<span class="term-dot red"></span>
				<span class="term-dot yellow"></span>
				<span class="term-dot green"></span>
				<span class="term-label">FFMPEG_NVENC_PIPELINE.LOG</span>
			</div>

			<div class="term-output">
				{#if active.logs.length > 0}
					{#each active.logs as log}
						<div class="log-line level-{log.level}">
							<span class="log-time">[{log.timestamp}]</span>
							<span class="log-stage">[{log.stage}]</span>
							<span class="log-msg">{log.message}</span>
						</div>
					{/each}
				{:else}
					<div class="log-line">
						<span class="log-msg">Pipeline initialized. Waiting for dispatch buffer...</span>
					</div>
				{/if}
			</div>
		</div>

		<!-- Direct Download Action if completed -->
		{#if active.status === 'completed' && active.downloadUrl}
			<div class="ready-download-banner">
				<div class="banner-left">
					<CheckCircle2 size={16} class="check-icon" />
					<div class="banner-text">
						<span class="b-head">Artifact Ready for Local Ingest</span>
						<span class="b-sub">{active.actualSizeFormatted || 'Ready for download'}</span>
					</div>
				</div>

				<a
					href={active.downloadUrl}
					download={`${active.title}.${active.format}`}
					class="btn-primary direct-dl-btn"
				>
					<Download size={14} />
					<span>Download MP4</span>
				</a>
			</div>
		{/if}
	</div>
{:else}
	<div class="empty-detail-placeholder">
		<Film size={28} class="empty-icon" />
		<span>Select any render job from history to view live telemetry</span>
	</div>
{/if}

<style>
	.job-detail-panel {
		background: #08080d;
		border: 1px solid var(--border-medium);
		border-radius: 6px;
		padding: 1rem;
		display: flex;
		flex-direction: column;
		gap: 0.85rem;
		user-select: none;
	}

	.panel-header {
		display: flex;
		align-items: center;
		justify-content: space-between;
		border-bottom: 1px solid var(--border-subtle);
		padding-bottom: 0.4rem;
	}

	.header-left {
		display: flex;
		align-items: center;
		gap: 0.4rem;
	}

	:global(.term-icon) {
		color: var(--color-lime);
	}

	.panel-title {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		font-weight: 800;
		color: var(--color-lime);
		letter-spacing: 0.08em;
	}

	.job-stamp {
		font-family: var(--font-mono);
		font-size: 0.5rem;
		color: var(--text-muted);
	}

	/* Snapshot */
	.snapshot-card {
		background: #0d0d14;
		border: 1px solid var(--border-subtle);
		border-radius: 4px;
		padding: 0.75rem;
		display: flex;
		flex-direction: column;
		gap: 0.5rem;
	}

	.snap-title-row {
		display: flex;
		align-items: center;
		justify-content: space-between;
	}

	.snap-title {
		font-family: var(--font-display);
		font-size: 0.875rem;
		font-weight: 700;
		color: #fff;
		margin: 0;
	}

	.snap-status {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		font-weight: 800;
		padding: 2px 6px;
		border-radius: 3px;
	}

	.snap-status.status-completed {
		background: rgba(34, 197, 94, 0.15);
		color: #22c55e;
	}

	.snap-status.status-processing {
		background: rgba(212, 255, 0, 0.15);
		color: var(--color-lime);
	}

	.snap-status.status-failed {
		background: rgba(239, 68, 68, 0.15);
		color: #ef4444;
	}

	.metrics-grid {
		display: grid;
		grid-template-columns: repeat(4, 1fr);
		gap: 0.4rem;
	}

	.metric-unit {
		display: flex;
		flex-direction: column;
		gap: 0.15rem;
	}

	.m-lbl {
		font-family: var(--font-mono);
		font-size: 0.45rem;
		color: var(--text-muted);
	}

	.m-val {
		font-family: var(--font-mono);
		font-size: 0.625rem;
		font-weight: 700;
		color: #fff;
	}

	.m-val.lime {
		color: var(--color-lime);
	}

	/* Terminal Box */
	.terminal-box {
		background: #040407;
		border: 1px solid var(--border-subtle);
		border-radius: 4px;
		overflow: hidden;
		display: flex;
		flex-direction: column;
	}

	.term-bar {
		height: 24px;
		background: #09090f;
		border-bottom: 1px solid var(--border-subtle);
		display: flex;
		align-items: center;
		padding: 0 0.5rem;
		gap: 0.35rem;
	}

	.term-dot {
		width: 6px;
		height: 6px;
		border-radius: 50%;
	}

	.term-dot.red { background: #ff5f56; }
	.term-dot.yellow { background: #ffbd2e; }
	.term-dot.green { background: #27c93f; }

	.term-label {
		font-family: var(--font-mono);
		font-size: 0.5rem;
		color: var(--text-muted);
		margin-left: 0.4rem;
	}

	.term-output {
		padding: 0.65rem 0.75rem;
		max-height: 160px;
		overflow-y: auto;
		display: flex;
		flex-direction: column;
		gap: 0.3rem;
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		line-height: 1.4;
	}

	.log-line {
		display: flex;
		gap: 0.4rem;
	}

	.log-time {
		color: var(--text-muted);
	}

	.log-stage {
		color: var(--color-lime);
	}

	.log-msg {
		color: var(--text-secondary);
	}

	.log-line.level-error .log-msg {
		color: #f87171;
	}

	.log-line.level-success .log-msg {
		color: #4ade80;
	}

	/* Download Banner */
	.ready-download-banner {
		background: rgba(212, 255, 0, 0.08);
		border: 1px solid rgba(212, 255, 0, 0.3);
		border-radius: 4px;
		padding: 0.65rem 0.85rem;
		display: flex;
		align-items: center;
		justify-content: space-between;
	}

	.banner-left {
		display: flex;
		align-items: center;
		gap: 0.45rem;
	}

	:global(.check-icon) {
		color: var(--color-lime);
	}

	.banner-text {
		display: flex;
		flex-direction: column;
	}

	.b-head {
		font-family: var(--font-mono);
		font-size: 0.625rem;
		font-weight: 700;
		color: #fff;
	}

	.b-sub {
		font-family: var(--font-mono);
		font-size: 0.5rem;
		color: var(--color-lime);
	}

	.direct-dl-btn {
		background: var(--color-lime);
		color: #000;
		font-family: var(--font-mono);
		font-size: 0.625rem;
		font-weight: 800;
		padding: 6px 12px;
		border-radius: 3px;
		text-decoration: none;
		display: inline-flex;
		align-items: center;
		gap: 0.35rem;
	}

	.direct-dl-btn:hover {
		background: #bce600;
	}

	.empty-detail-placeholder {
		background: #09090e;
		border: 1px dashed var(--border-medium);
		border-radius: 6px;
		padding: 2.5rem 1rem;
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		gap: 0.5rem;
		color: var(--text-muted);
		font-family: var(--font-mono);
		font-size: 0.625rem;
		text-align: center;
	}

	:global(.empty-icon) {
		color: var(--text-muted);
	}
</style>
