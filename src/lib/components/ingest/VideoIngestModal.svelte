<script lang="ts">
	import { ingest } from '$lib/stores/ingestStore.svelte';
	import DropzoneZone from './DropzoneZone.svelte';
	import ProcessingStageIndicator from './ProcessingStageIndicator.svelte';
	import ActivityLogTerminal from './ActivityLogTerminal.svelte';
	import ReadyReviewCard from './ReadyReviewCard.svelte';
	import Logo from '$lib/components/Logo.svelte';
	import { X, Sparkles, AlertTriangle } from 'lucide-svelte';

	function handleKeyDown(e: KeyboardEvent) {
		if (e.key === 'Escape' && ingest.isModalOpen) {
			ingest.closeModal();
		}
	}
</script>

<svelte:window onkeydown={handleKeyDown} />

{#if ingest.isModalOpen}
	<!-- svelte-ignore a11y_click_events_have_key_events -->
	<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
	<div
		class="ingest-modal-backdrop"
		onclick={() => ingest.closeModal()}
		role="dialog"
		aria-modal="true"
		tabindex="-1"
	>
		<!-- Modal Dialog Box -->
		<!-- svelte-ignore a11y_click_events_have_key_events -->
		<!-- svelte-ignore a11y_no_static_element_interactions -->
		<div
			class="ingest-modal-window"
			onclick={(e) => e.stopPropagation()}
		>
			<!-- Modal Header Bar -->
			<div class="modal-header-bar">
				<div class="header-brand-title">
					<Logo size="sm" showWordmark={true} />
					<span class="stage-tag">INGESTION & EXTRACTION WORKSTATION</span>
				</div>

				<button
					type="button"
					class="btn-close-modal"
					onclick={() => ingest.closeModal()}
					title="Close (Esc)"
					aria-label="Close modal"
				>
					<X size={16} />
				</button>
			</div>

			<!-- Modal Scrollable Content -->
			<div class="modal-scroll-body">
				<!-- Header Intro -->
				<div class="ingest-headline-zone">
					<h2 class="ingest-main-heading">
						IMPORT VIDEO & DISPATCH <span class="lime-text">AI PIPELINE</span>
					</h2>
					<p class="ingest-subtext">
						Upload any long-form video (up to 500MB). Our multimodal pipeline extracts acoustic phonemes, isolates active speakers, scores viral retention hooks, and formats 9:16 vertical shorts in under 90 seconds.
					</p>
				</div>

				<!-- Section A: Dropzone (Active when Idle or Failed) -->
				{#if ingest.jobState === 'idle' || (ingest.jobState === 'failed' && !ingest.isWorking)}
					<DropzoneZone />
				{/if}

				<!-- Section B: Processing Pipeline Stepper & Progress (Active during Upload or Processing or Failed) -->
				{#if ingest.jobState === 'uploading' || ingest.jobState === 'processing' || ingest.jobState === 'failed'}
					<ProcessingStageIndicator />
				{/if}

				<!-- Section C: Ready Review Card (When Ingestion Succeeded) -->
				{#if ingest.jobState === 'ready'}
					<ReadyReviewCard />
				{/if}

				<!-- Section D: Live Pipeline Activity Log (Visible when working, failed, or ready) -->
				{#if ingest.logs.length > 0}
					<ActivityLogTerminal />
				{/if}
			</div>
		</div>
	</div>
{/if}

<style>
	.ingest-modal-backdrop {
		position: fixed;
		inset: 0;
		background: rgba(3, 3, 6, 0.88);
		backdrop-filter: blur(12px);
		-webkit-backdrop-filter: blur(12px);
		z-index: 9999;
		display: flex;
		align-items: center;
		justify-content: center;
		padding: 1rem;
		user-select: none;
		animation: fadeIn 0.2s ease-out;
		overflow-y: auto;
	}

	@keyframes fadeIn {
		from { opacity: 0; }
		to { opacity: 1; }
	}

	.ingest-modal-window {
		width: 100%;
		max-width: 860px;
		max-height: calc(100vh - 2rem);
		height: fit-content;
		background: #090910;
		border: 1px solid var(--border-medium);
		border-radius: var(--radius-sm);
		box-shadow: 0 30px 80px rgba(0, 0, 0, 0.95), 0 0 40px rgba(212, 255, 0, 0.05);
		display: flex;
		flex-direction: column;
		overflow: hidden;
		animation: slideUp 0.25s cubic-bezier(0.16, 1, 0.3, 1);
		margin: auto;
	}

	@keyframes slideUp {
		from { transform: translateY(20px) scale(0.98); opacity: 0; }
		to { transform: translateY(0) scale(1); opacity: 1; }
	}

	.modal-header-bar {
		display: flex;
		align-items: center;
		justify-content: space-between;
		padding: 0.85rem 1.25rem;
		background: #0d0d16;
		border-bottom: 1px solid var(--border-subtle);
		flex-shrink: 0;
	}

	.header-brand-title {
		display: flex;
		align-items: center;
		gap: 0.85rem;
	}

	.stage-tag {
		font-family: var(--font-mono);
		font-size: 0.65rem;
		font-weight: 700;
		color: var(--text-muted);
		letter-spacing: 0.05em;
		padding-left: 0.75rem;
		border-left: 1px solid var(--border-subtle);
	}

	.btn-close-modal {
		background: #141420;
		border: 1px solid var(--border-subtle);
		color: var(--text-secondary);
		width: 32px;
		height: 32px;
		border-radius: var(--radius-xs);
		display: flex;
		align-items: center;
		justify-content: center;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.btn-close-modal:hover {
		background: #ff4757;
		color: #fff;
		border-color: #ff4757;
	}

	.modal-scroll-body {
		padding: 1.5rem 1.75rem;
		flex: 1 1 auto;
		min-height: 0;
		max-height: calc(100vh - 7rem);
		overflow-y: auto;
		overscroll-behavior: contain;
		display: flex;
		flex-direction: column;
		gap: 1.25rem;
	}

	.modal-scroll-body::-webkit-scrollbar {
		width: 6px;
	}
	.modal-scroll-body::-webkit-scrollbar-track {
		background: #090910;
	}
	.modal-scroll-body::-webkit-scrollbar-thumb {
		background: #232332;
		border-radius: 3px;
	}
	.modal-scroll-body::-webkit-scrollbar-thumb:hover {
		background: var(--color-lime);
	}

	.ingest-headline-zone {
		display: flex;
		flex-direction: column;
		gap: 0.5rem;
	}

	.ingest-main-heading {
		font-family: var(--font-display);
		font-size: 1.6rem;
		font-weight: 900;
		letter-spacing: 0.02em;
		color: #fff;
		margin: 0;
	}

	.lime-text {
		color: var(--color-lime);
	}

	.ingest-subtext {
		color: var(--text-secondary);
		font-size: 0.875rem;
		line-height: 1.5;
		margin: 0;
		max-width: 720px;
	}
</style>
