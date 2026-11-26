<script lang="ts">
	import { ingest } from '$lib/stores/ingestStore.svelte';
	import { INGEST_STAGES } from '$lib/types/ingest';
	import { formatBytes } from '$lib/api/ingestClient';
	import { 
		UploadCloud, Disc3, Mic, Flame, Layers, 
		CheckCircle, AlertCircle, RefreshCw, XCircle, ArrowRight
	} from 'lucide-svelte';

	const STAGE_ICONS = [UploadCloud, Disc3, Mic, Flame, Layers, CheckCircle];
</script>

<div class="processing-pipeline-container">
	<!-- Top Overview Header & Dual Phase Metrics -->
	<div class="pipeline-header">
		<div class="header-left">
			<span class="status-pill" class:complete={ingest.jobState === 'ready'} class:error={ingest.jobState === 'failed'} class:awaiting={ingest.jobState === 'awaiting_transcription'}>
				{#if ingest.jobState === 'uploading'}
					<span class="live-dot upload"></span>
					<span>PHASE 1: UPLOADING SOURCE MASTER</span>
				{:else if ingest.jobState === 'processing'}
					<span class="live-dot process"></span>
					<span>PHASE 2: SERVER PIPELINE PROCESSING</span>
				{:else if ingest.jobState === 'awaiting_transcription'}
					<span class="live-dot awaiting"></span>
					<span>AWAITING FRAMORA ASR MODEL</span>
				{:else if ingest.jobState === 'ready'}
					<span class="live-dot ready"></span>
					<span>SYNTHESIS COMPLETE: READY FOR REVIEW</span>
				{:else if ingest.jobState === 'failed'}
					<span class="live-dot failed"></span>
					<span>PROCESSING FAILED</span>
				{:else}
					<span>PIPELINE PAUSED</span>
				{/if}
			</span>
			<h3 class="pipeline-title">
				{#if ingest.jobState === 'uploading'}
					Uploading {ingest.selectedFile?.name || 'Master Video'}
				{:else if ingest.jobState === 'awaiting_transcription'}
					Media Processed — Awaiting Speech Model
				{:else if ingest.jobState === 'ready'}
					Master Ready: {ingest.result?.clip.name}
				{:else if ingest.jobState === 'failed'}
					Pipeline Error Encountered
				{:else}
					{ingest.currentStage.title}
				{/if}
			</h3>
		</div>

		<div class="header-right">
			{#if ingest.isWorking}
				<button
					type="button"
					class="btn-cancel-job"
					onclick={() => ingest.cancel()}
					title="Cancel Ingestion Pipeline"
				>
					<XCircle size={14} />
					<span>Cancel Job</span>
				</button>
			{:else if ingest.jobState === 'awaiting_transcription'}
				<button
					type="button"
					class="btn-retry-job"
					onclick={() => ingest.retry()}
				>
					<RefreshCw size={14} />
					<span>Resume Transcription</span>
				</button>
			{:else if ingest.jobState === 'failed'}
				<button
					type="button"
					class="btn-retry-job"
					onclick={() => ingest.retry()}
				>
					<RefreshCw size={14} />
					<span>Retry Pipeline</span>
				</button>
			{/if}
		</div>
	</div>

	<!-- Distinct Phase 1: Upload Byte Progress Bar -->
	<div class="progress-section-phase">
		<div class="metric-row">
			<span class="metric-label">
				{#if ingest.uploadPercent < 100}
					Source Byte Stream:
				{:else}
					Source Upload:
				{/if}
			</span>
			<span class="metric-val">
				{#if ingest.totalBytes > 0}
					{formatBytes(ingest.loadedBytes)} / {formatBytes(ingest.totalBytes)} ({ingest.uploadPercent}%)
				{:else}
					{ingest.uploadPercent}%
				{/if}
			</span>
		</div>
		<div class="dual-progress-bar upload-bar">
			<div class="bar-fill upload-fill" style="width: {ingest.uploadPercent}%;"></div>
		</div>
	</div>

	<!-- Distinct Phase 2: Pipeline Stage Progress Bar -->
	{#if ingest.uploadPercent >= 100 || ingest.jobState === 'processing' || ingest.jobState === 'awaiting_transcription' || ingest.jobState === 'ready'}
		<div class="progress-section-phase">
			<div class="metric-row">
				<span class="metric-label">Server Ingestion Stages:</span>
				<span class="metric-val lime-text">STAGE {ingest.stageIndex} OF {ingest.totalStages} ({ingest.processingPercent}%)</span>
			</div>
			<div class="dual-progress-bar processing-bar">
				<div class="bar-fill processing-fill" style="width: {ingest.processingPercent}%;"></div>
			</div>
		</div>
	{/if}

	<!-- 6-Stage Visual Stepper Chain -->
	<div class="stages-stepper-grid">
		{#each INGEST_STAGES as stage, idx}
			{@const Icon = STAGE_ICONS[idx]}
			{@const isCompleted = ingest.stageIndex > stage.index || ingest.jobState === 'ready'}
			{@const isCurrent = ingest.stageIndex === stage.index && ingest.jobState !== 'ready' && ingest.jobState !== 'failed'}
			{@const isPending = ingest.stageIndex < stage.index && ingest.jobState !== 'ready'}

			<div
				class="stage-card"
				class:completed={isCompleted}
				class:current={isCurrent}
				class:pending={isPending}
				class:failed={ingest.jobState === 'failed' && isCurrent}
			>
				<div class="stage-card-top">
					<div class="stage-icon-circle">
						{#if isCompleted}
							<CheckCircle size={16} class="check-icon" />
						{:else if isCurrent}
							<Icon size={16} class="active-stage-icon" />
						{:else}
							<Icon size={16} class="pending-stage-icon" />
						{/if}
					</div>

					<span class="stage-number">0{stage.index}</span>
				</div>

				<div class="stage-info">
					<span class="stage-name">{stage.title}</span>
					<span class="stage-sub">{stage.subtitle}</span>
				</div>

				{#if isCurrent}
					<div class="active-indicator-pulse">
						<span class="pulse-line"></span>
						<span class="pulse-text">ACTIVE RUNTIME</span>
					</div>
				{/if}
			</div>
		{/each}
	</div>

	<!-- Informational Banner if Awaiting FRAMORA ASR Model -->
	{#if ingest.jobState === 'awaiting_transcription'}
		<div class="pipeline-awaiting-box" role="status">
			<Mic size={18} class="awaiting-icon" />
			<div class="error-msg-wrap">
				<span class="awaiting-headline">Media processed successfully. Transcription is awaiting FRAMORA's AI speech model.</span>
				<span class="err-detail">
					Upload completed • Audio extraction completed • Transcription awaiting model • Highlights and subtitles pending
				</span>
			</div>
			<button type="button" class="btn-retry-inline" onclick={() => ingest.retry()}>
				Resume Transcription
			</button>
		</div>
	{/if}

	<!-- Error Alert Box if Failed -->
	{#if ingest.jobState === 'failed'}
		<div class="pipeline-error-box" role="alert">
			<AlertCircle size={18} class="error-icon" />
			<div class="error-msg-wrap">
				<span class="err-headline">Pipeline Interrupted</span>
				<span class="err-detail">{ingest.errorMessage || 'An unhandled exception occurred during video processing.'}</span>
			</div>
			<button type="button" class="btn-retry-inline" onclick={() => ingest.retry()}>
				Retry Stage
			</button>
		</div>
	{/if}
</div>

<style>
	.processing-pipeline-container {
		display: flex;
		flex-direction: column;
		gap: 0.85rem;
		background: #08080e;
		border: 1px solid var(--border-medium);
		border-radius: var(--radius-sm);
		padding: clamp(0.85rem, 2vw, 1.25rem);
		position: relative;
	}

	.pipeline-header {
		display: flex;
		align-items: flex-start;
		justify-content: space-between;
		flex-wrap: wrap;
		gap: 0.65rem;
	}

	.header-left {
		display: flex;
		flex-direction: column;
		gap: 0.4rem;
	}

	.status-pill {
		display: inline-flex;
		align-items: center;
		gap: 0.45rem;
		font-family: var(--font-mono);
		font-size: 0.65rem;
		font-weight: 700;
		background: #12121c;
		border: 1px solid var(--border-subtle);
		color: var(--text-secondary);
		padding: 3px 9px;
		border-radius: 9999px;
		width: fit-content;
	}

	.status-pill.complete {
		border-color: rgba(212, 255, 0, 0.4);
		color: var(--color-lime);
		background: rgba(212, 255, 0, 0.08);
	}

	.status-pill.error {
		border-color: rgba(255, 71, 87, 0.4);
		color: #ff6b81;
		background: rgba(255, 71, 87, 0.08);
	}

	.live-dot {
		width: 6px;
		height: 6px;
		border-radius: 50%;
	}

	.live-dot.upload {
		background: #00f0ff;
		box-shadow: 0 0 8px #00f0ff;
	}

	.live-dot.process {
		background: var(--color-lime);
		box-shadow: 0 0 8px var(--color-lime);
		animation: pulse-glow 1.5s infinite;
	}

	.live-dot.ready {
		background: var(--color-lime);
		box-shadow: 0 0 6px var(--color-lime);
	}

	.live-dot.failed {
		background: #ff4757;
		box-shadow: 0 0 6px #ff4757;
	}

	@keyframes pulse-glow {
		0%, 100% { transform: scale(1); opacity: 1; }
		50% { transform: scale(1.3); opacity: 0.7; }
	}

	.pipeline-title {
		font-family: var(--font-display);
		font-size: clamp(1rem, 2vw, 1.25rem);
		font-weight: 800;
		color: #fff;
		margin: 0;
		letter-spacing: 0.02em;
		word-break: break-word;
	}

	.header-right {
		display: flex;
		align-items: center;
		gap: 0.75rem;
	}

	.btn-cancel-job {
		display: inline-flex;
		align-items: center;
		gap: 0.35rem;
		background: rgba(255, 71, 87, 0.08);
		border: 1px solid rgba(255, 71, 87, 0.35);
		color: #ff6b81;
		font-family: var(--font-mono);
		font-size: 0.7rem;
		padding: 5px 11px;
		border-radius: var(--radius-xs);
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.btn-cancel-job:hover {
		background: #ff4757;
		color: #fff;
	}

	.btn-retry-job {
		display: inline-flex;
		align-items: center;
		gap: 0.35rem;
		background: rgba(212, 255, 0, 0.1);
		border: 1px solid var(--color-lime);
		color: var(--color-lime);
		font-family: var(--font-mono);
		font-size: 0.7rem;
		padding: 5px 12px;
		border-radius: var(--radius-xs);
		cursor: pointer;
	}

	/* Progress Sections */
	.progress-section-phase {
		display: flex;
		flex-direction: column;
		gap: 0.4rem;
	}

	.metric-row {
		display: flex;
		justify-content: space-between;
		font-family: var(--font-mono);
		font-size: 0.75rem;
	}

	.metric-label {
		color: var(--text-muted);
	}

	.metric-val {
		color: var(--text-secondary);
		font-weight: 600;
	}

	.lime-text {
		color: var(--color-lime);
	}

	.dual-progress-bar {
		width: 100%;
		height: 6px;
		background: #141420;
		border-radius: 9999px;
		overflow: hidden;
		position: relative;
	}

	.bar-fill {
		height: 100%;
		transition: width 0.3s cubic-bezier(0.16, 1, 0.3, 1);
	}

	.upload-fill {
		background: linear-gradient(90deg, #00b4d8, #00f0ff);
	}

	.processing-fill {
		background: linear-gradient(90deg, #84cc16, var(--color-lime));
		box-shadow: 0 0 12px var(--color-lime-glow);
	}

	/* 6-Stage Stepper Grid */
	.stages-stepper-grid {
		display: grid;
		grid-template-columns: repeat(3, minmax(0, 1fr));
		gap: 0.6rem;
		margin-top: 0.15rem;
	}

	@media (max-width: 860px) {
		.stages-stepper-grid {
			grid-template-columns: repeat(2, minmax(0, 1fr));
		}
	}

	@media (max-width: 560px) {
		.stages-stepper-grid {
			grid-template-columns: 1fr;
		}
	}

	.stage-card {
		background: #0d0d16;
		border: 1px solid var(--border-subtle);
		border-radius: var(--radius-xs);
		padding: 0.65rem 0.75rem;
		display: flex;
		flex-direction: column;
		gap: 0.35rem;
		position: relative;
		transition: all 0.2s ease;
	}

	.stage-card.current {
		border-color: var(--color-lime);
		background: rgba(212, 255, 0, 0.04);
		box-shadow: 0 0 20px rgba(212, 255, 0, 0.1);
	}

	.stage-card.completed {
		border-color: rgba(212, 255, 0, 0.25);
		background: #10101b;
	}

	.stage-card.pending {
		opacity: 0.55;
	}

	.stage-card.failed {
		border-color: #ff4757;
		background: rgba(255, 71, 87, 0.05);
	}

	.stage-card-top {
		display: flex;
		align-items: center;
		justify-content: space-between;
	}

	.stage-icon-circle {
		width: 28px;
		height: 28px;
		border-radius: 50%;
		background: #151522;
		border: 1px solid var(--border-subtle);
		display: flex;
		align-items: center;
		justify-content: center;
		color: var(--text-muted);
	}

	.stage-card.current .stage-icon-circle {
		border-color: var(--color-lime);
		color: var(--color-lime);
		box-shadow: 0 0 12px rgba(212, 255, 0, 0.3);
	}

	.stage-card.completed .stage-icon-circle {
		background: rgba(212, 255, 0, 0.15);
		border-color: var(--color-lime);
		color: var(--color-lime);
	}

	.stage-number {
		font-family: var(--font-mono);
		font-size: 0.75rem;
		font-weight: 700;
		color: var(--text-muted);
	}

	.stage-card.current .stage-number {
		color: var(--color-lime);
	}

	.stage-info {
		display: flex;
		flex-direction: column;
		gap: 0.15rem;
	}

	.stage-name {
		font-family: var(--font-display);
		font-size: clamp(0.82rem, 1.4vw, 0.92rem);
		font-weight: 700;
		color: #fff;
		letter-spacing: 0.03em;
	}

	.stage-sub {
		font-family: var(--font-mono);
		font-size: 0.65rem;
		color: var(--text-secondary);
	}

	.active-indicator-pulse {
		display: flex;
		align-items: center;
		gap: 0.4rem;
		margin-top: 0.25rem;
		font-family: var(--font-mono);
		font-size: 0.6rem;
		font-weight: 700;
		color: var(--color-lime);
	}

	.pulse-line {
		width: 6px;
		height: 6px;
		border-radius: 50%;
		background: var(--color-lime);
		box-shadow: 0 0 8px var(--color-lime);
		animation: pulse-glow 1.2s infinite;
	}

	/* Pipeline Awaiting ASR Box */
	.status-pill.awaiting {
		border-color: rgba(255, 193, 7, 0.45);
		color: #ffd166;
	}

	.live-dot.awaiting {
		background: #ffd166;
		box-shadow: 0 0 8px rgba(255, 209, 102, 0.6);
	}

	.pipeline-awaiting-box {
		display: flex;
		align-items: center;
		flex-wrap: wrap;
		gap: 0.75rem;
		background: rgba(255, 193, 7, 0.08);
		border: 1px solid rgba(255, 193, 7, 0.35);
		padding: 0.85rem 1rem;
		border-radius: var(--radius-xs);
		color: #fff;
	}

	:global(.awaiting-icon) {
		color: #ffd166;
		flex-shrink: 0;
	}

	.awaiting-headline {
		font-family: var(--font-mono);
		font-size: 0.78rem;
		font-weight: 700;
		color: #ffd166;
	}

	/* Pipeline Error Box */
	.pipeline-error-box {
		display: flex;
		align-items: center;
		flex-wrap: wrap;
		gap: 0.75rem;
		background: rgba(255, 71, 87, 0.08);
		border: 1px solid rgba(255, 71, 87, 0.4);
		padding: 0.75rem 1rem;
		border-radius: var(--radius-xs);
		color: #fff;
	}

	.error-msg-wrap {
		flex: 1;
		display: flex;
		flex-direction: column;
		gap: 0.15rem;
	}

	.err-headline {
		font-family: var(--font-mono);
		font-size: 0.75rem;
		font-weight: 700;
		color: #ff6b81;
	}

	.err-detail {
		font-size: 0.825rem;
		color: var(--text-secondary);
	}

	.btn-retry-inline {
		background: #ff4757;
		color: #fff;
		border: none;
		font-family: var(--font-mono);
		font-size: 0.7rem;
		font-weight: 600;
		padding: 5px 12px;
		border-radius: var(--radius-xs);
		cursor: pointer;
	}
</style>
