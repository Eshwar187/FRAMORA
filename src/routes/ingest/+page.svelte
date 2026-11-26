<script lang="ts">
	import { BRAND } from '$lib/config/brand';
	import { ingest } from '$lib/stores/ingestStore.svelte';
	import Logo from '$lib/components/Logo.svelte';
	import DropzoneZone from '$lib/components/ingest/DropzoneZone.svelte';
	import ProcessingStageIndicator from '$lib/components/ingest/ProcessingStageIndicator.svelte';
	import ActivityLogTerminal from '$lib/components/ingest/ActivityLogTerminal.svelte';
	import ReadyReviewCard from '$lib/components/ingest/ReadyReviewCard.svelte';
	import { ArrowLeft, ArrowUpRight, Sparkles, ShieldCheck, Cpu } from 'lucide-svelte';
</script>

<svelte:head>
	<title>{BRAND.name} — Video Ingestion & Processing Workstation</title>
	<meta
		name="description"
		content="High-velocity video ingestion, Whisper transcription, and multimodal viral hook extraction station."
	/>
</svelte:head>

<div class="ingest-page-container">
	<!-- Top Navigation Header -->
	<header class="ingest-nav-header">
		<div class="nav-left">
			<a href="/editor" class="back-link" title="Return to Editor">
				<ArrowLeft size={16} />
				<span>Return to Studio</span>
			</a>
			<div class="header-divider"></div>
			<Logo size="sm" showWordmark={true} />
		</div>

		<div class="nav-right">
			<div class="telemetry-pill">
				<Cpu size={13} class="pill-icon" />
				<span>INGEST ENGINE v1.0 • WHISPER & TRANSFORMER</span>
			</div>

			<a href="/editor" class="btn-primary open-editor-btn">
				<span>Editor Workspace</span>
				<ArrowUpRight size={14} />
			</a>
		</div>
	</header>

	<!-- Main Workstation Body -->
	<main class="ingest-main-stage">
		<div class="stage-center-column">
			<!-- Section Title & Kicker -->
			<div class="stage-kicker-zone">
				<span class="eyebrow-pill">MULTIMODAL INGESTION WORKSTATION</span>
				<h1 class="stage-main-title">
					UPLOAD VIDEO & EXTRACT <span class="lime-text">VIRAL SHORTS</span>
				</h1>
				<p class="stage-desc">
					Drop any 4K master, interview, or long-form video. The ingestion engine automatically validates container headers, demuxes audio, performs sub-frame Whisper phoneme transcription, identifies retention peaks, and pre-renders 9:16 vertical shorts.
				</p>
			</div>

			<!-- Component 1: Dropzone (Active when Idle or Failed) -->
			{#if ingest.jobState === 'idle' || (ingest.jobState === 'failed' && !ingest.isWorking)}
				<DropzoneZone />
			{/if}

			<!-- Component 2: Dual-Phase Stepper & Progress (Active during Upload, Processing, Awaiting ASR, or Failed) -->
			{#if ingest.jobState === 'uploading' || ingest.jobState === 'processing' || ingest.jobState === 'awaiting_transcription' || ingest.jobState === 'failed'}
				<ProcessingStageIndicator />
			{/if}

			<!-- Component 3: Ready Review Card (When Ingestion Succeeded) -->
			{#if ingest.jobState === 'ready'}
				<ReadyReviewCard />
			{/if}

			<!-- Component 4: Live Pipeline Activity Log (Visible when working, failed, or ready) -->
			{#if ingest.logs.length > 0}
				<ActivityLogTerminal />
			{/if}
		</div>
	</main>
</div>

<style>
	.ingest-page-container {
		min-height: 100vh;
		background: #040407;
		display: flex;
		flex-direction: column;
		color: #fff;
		position: relative;
		overflow-x: hidden;
	}

	.ingest-nav-header {
		height: 52px;
		background: #09090f;
		border-bottom: 1px solid var(--border-medium);
		padding: 0 1.5rem;
		display: flex;
		align-items: center;
		justify-content: space-between;
		user-select: none;
		z-index: 10;
	}

	.nav-left {
		display: flex;
		align-items: center;
		gap: 1rem;
	}

	.back-link {
		display: flex;
		align-items: center;
		gap: 0.45rem;
		color: var(--text-secondary);
		text-decoration: none;
		font-family: var(--font-mono);
		font-size: 0.75rem;
		padding: 4px 8px;
		background: #111118;
		border: 1px solid var(--border-subtle);
		border-radius: var(--radius-xs);
		transition: all 0.15s ease;
	}

	.back-link:hover {
		color: var(--color-lime);
		border-color: var(--color-lime);
	}

	.header-divider {
		width: 1px;
		height: 20px;
		background: var(--border-subtle);
	}

	.nav-right {
		display: flex;
		align-items: center;
		gap: 1rem;
	}

	.telemetry-pill {
		display: inline-flex;
		align-items: center;
		gap: 0.4rem;
		font-family: var(--font-mono);
		font-size: 0.65rem;
		color: var(--text-muted);
		background: #0d0d15;
		padding: 3px 9px;
		border-radius: 9999px;
		border: 1px solid var(--border-subtle);
	}

	:global(.pill-icon) {
		color: var(--color-lime);
	}

	.open-editor-btn {
		font-size: 0.75rem;
		padding: 0.4rem 0.9rem;
		display: flex;
		align-items: center;
		gap: 0.4rem;
	}

	.ingest-main-stage {
		flex: 1;
		display: flex;
		justify-content: center;
		padding: 3rem 1.5rem 5rem;
	}

	.stage-center-column {
		width: 100%;
		max-width: 860px;
		display: flex;
		flex-direction: column;
		gap: 1.75rem;
	}

	.stage-kicker-zone {
		display: flex;
		flex-direction: column;
		gap: 0.6rem;
		margin-bottom: 0.5rem;
	}

	.eyebrow-pill {
		font-family: var(--font-mono);
		font-size: 0.65rem;
		font-weight: 700;
		color: var(--color-lime);
		letter-spacing: 0.08em;
	}

	.stage-main-title {
		font-family: var(--font-display);
		font-size: 2.2rem;
		font-weight: 900;
		letter-spacing: 0.02em;
		color: #fff;
		margin: 0;
		line-height: 1.15;
	}

	.lime-text {
		color: var(--color-lime);
	}

	.stage-desc {
		color: var(--text-secondary);
		font-size: 0.95rem;
		line-height: 1.6;
		margin: 0;
		max-width: 740px;
	}

	@media (max-width: 768px) {
		.telemetry-pill {
			display: none;
		}

		.stage-main-title {
			font-size: 1.75rem;
		}
	}
</style>
