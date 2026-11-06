<script lang="ts">
	import { tour } from '$lib/stores/tourStore.svelte';
	import { 
		Sparkles, ArrowRight, ArrowLeft, X, Check, 
		Lightbulb, Compass, MessageSquare, Bot
	} from 'lucide-svelte';

	let bubbleTop = $state(100);
	let bubbleLeft = $state(100);

	// Calculate intelligent card position based on target element bounding rect
	$effect(() => {
		if (!tour.isActive || !tour.targetRect) return;
		const rect = tour.targetRect;
		const step = tour.currentStep;
		const cardWidth = 380;
		const cardHeight = 260;
		const padding = 16;

		let top = rect.bottom + padding;
		let left = rect.left;

		if (step?.placement === 'top') {
			top = rect.top - cardHeight - padding;
		} else if (step?.placement === 'left') {
			left = rect.left - cardWidth - padding;
			top = rect.top;
		} else if (step?.placement === 'right') {
			left = rect.right + padding;
			top = rect.top;
		} else if (step?.placement === 'bottom') {
			top = rect.bottom + padding;
			left = rect.left;
		}

		// Prevent overflowing right/bottom/top/left of viewport
		const maxLeft = Math.max(16, window.innerWidth - cardWidth - 24);
		left = Math.max(16, Math.min(left, maxLeft));

		const maxTop = Math.max(16, window.innerHeight - cardHeight - 24);
		top = Math.max(16, Math.min(top, maxTop));

		bubbleTop = top;
		bubbleLeft = left;
	});

	function handleKeyDown(e: KeyboardEvent) {
		if (!tour.isActive) return;
		if (e.key === 'Escape') {
			tour.skipTour();
		} else if (e.key === 'ArrowRight' || e.key === 'Enter') {
			tour.nextStep();
		} else if (e.key === 'ArrowLeft') {
			tour.prevStep();
		}
	}
</script>

<svelte:window onkeydown={handleKeyDown} onresize={() => tour.updateTargetRect()} />

{#if tour.isActive && tour.currentStep}
	<!-- Background Dimmer & Spotlight Hole -->
	<!-- svelte-ignore a11y_click_events_have_key_events -->
	<!-- svelte-ignore a11y_no_static_element_interactions -->
	<div class="tour-backdrop-overlay" onclick={() => tour.skipTour()}>
		{#if tour.targetRect}
			<!-- Spotlight Cutout Box over the Target UI Element -->
			<div
				class="target-spotlight-box"
				style="
					top: {Math.max(0, tour.targetRect.top - 6)}px;
					left: {Math.max(0, tour.targetRect.left - 6)}px;
					width: {tour.targetRect.width + 12}px;
					height: {tour.targetRect.height + 12}px;
				"
			>
				<span class="spotlight-corner tl"></span>
				<span class="spotlight-corner tr"></span>
				<span class="spotlight-corner bl"></span>
				<span class="spotlight-corner br"></span>
			</div>
		{/if}
	</div>

	<!-- Floating Interactive Bot Card -->
	<!-- svelte-ignore a11y_click_events_have_key_events -->
	<!-- svelte-ignore a11y_no_static_element_interactions -->
	<div
		class="bot-card-container"
		style="top: {bubbleTop}px; left: {bubbleLeft}px;"
		onclick={(e) => e.stopPropagation()}
	>
		<!-- Animated Aperture AI Bot Avatar -->
		<div class="bot-avatar-zone">
			<div class="bot-iris-orb">
				<div class="iris-core">
					<div class="aperture-shutter"></div>
					<div class="pupil-dot"></div>
				</div>
				<div class="voice-wave-ring"></div>
			</div>
			<div class="bot-nameplate">
				<span class="bot-title">FRAMORA AI GUIDE</span>
				<span class="bot-status">ASSISTING CREATOR</span>
			</div>
			<button
				type="button"
				class="btn-close-tour"
				onclick={() => tour.skipTour()}
				title="Exit Tour (Esc)"
				aria-label="Close tour"
			>
				<X size={14} />
			</button>
		</div>

		<!-- Step Message Content -->
		<div class="bot-dialogue-body">
			<h4 class="step-title">{tour.currentStep.title}</h4>
			<p class="step-desc">{tour.currentStep.description}</p>

			{#if tour.currentStep.actionHint}
				<div class="action-hint-banner">
					<Lightbulb size={14} class="hint-icon" />
					<span>{tour.currentStep.actionHint}</span>
				</div>
			{/if}
		</div>

		<!-- Step Progress & Nav Actions -->
		<div class="bot-card-footer">
			<div class="step-progress-indicator">
				<span class="step-counter">STEP {tour.currentStepIndex + 1} OF {tour.totalSteps}</span>
				<div class="progress-mini-bar">
					<div class="mini-bar-fill" style="width: {tour.progressPercent}%;"></div>
				</div>
			</div>

			<div class="nav-actions-group">
				{#if tour.currentStepIndex > 0}
					<button
						type="button"
						class="btn-nav-back"
						onclick={() => tour.prevStep()}
					>
						<ArrowLeft size={13} />
						<span>Back</span>
					</button>
				{/if}

				<button
					type="button"
					class="btn-primary btn-nav-next"
					onclick={() => tour.nextStep()}
				>
					{#if tour.currentStepIndex === tour.totalSteps - 1}
						<span>Finish Tour</span>
						<Check size={14} />
					{:else}
						<span>Next</span>
						<ArrowRight size={14} />
					{/if}
				</button>
			</div>
		</div>
	</div>
{/if}

<style>
	/* Dimmer & Cutout */
	.tour-backdrop-overlay {
		position: fixed;
		inset: 0;
		width: 100vw;
		height: 100vh;
		background: rgba(0, 0, 0, 0.72);
		z-index: 9990;
		cursor: pointer;
		overflow: hidden;
		backdrop-filter: blur(2px);
		-webkit-backdrop-filter: blur(2px);
	}

	.target-spotlight-box {
		position: fixed;
		border: 2px solid var(--color-lime);
		border-radius: var(--radius-xs);
		box-shadow: 0 0 0 9999px rgba(0, 0, 0, 0.75), 0 0 25px var(--color-lime-glow);
		pointer-events: none;
		z-index: 9995;
		transition: all 0.25s cubic-bezier(0.16, 1, 0.3, 1);
	}

	.spotlight-corner {
		position: absolute;
		width: 10px;
		height: 10px;
		border-color: var(--color-lime);
		border-style: solid;
	}
	.spotlight-corner.tl { top: -2px; left: -2px; border-width: 2px 0 0 2px; }
	.spotlight-corner.tr { top: -2px; right: -2px; border-width: 2px 2px 0 0; }
	.spotlight-corner.bl { bottom: -2px; left: -2px; border-width: 0 0 2px 2px; }
	.spotlight-corner.br { bottom: -2px; right: -2px; border-width: 0 2px 2px 0; }

	/* Bot Dialogue Bubble */
	.bot-card-container {
		position: fixed;
		width: 380px;
		background: #0d0d14;
		border: 1px solid var(--border-medium);
		border-radius: var(--radius-sm);
		box-shadow: 0 24px 60px rgba(0, 0, 0, 0.9), 0 0 30px rgba(212, 255, 0, 0.08);
		z-index: 10000;
		display: flex;
		flex-direction: column;
		overflow: hidden;
		transition: top 0.22s ease-out, left 0.22s ease-out;
		cursor: default;
	}

	/* Bot Avatar Zone */
	.bot-avatar-zone {
		padding: 0.85rem 1.15rem;
		background: #12121a;
		border-bottom: 1px solid var(--border-subtle);
		display: flex;
		align-items: center;
		gap: 0.75rem;
	}

	.bot-iris-orb {
		width: 32px;
		height: 32px;
		background: #000;
		border: 1.5px solid var(--color-lime);
		border-radius: 50%;
		display: flex;
		align-items: center;
		justify-content: center;
		position: relative;
		box-shadow: 0 0 10px var(--color-lime-glow);
	}

	.iris-core {
		width: 14px;
		height: 14px;
		background: var(--color-lime);
		border-radius: 50%;
		display: flex;
		align-items: center;
		justify-content: center;
		animation: pulse-iris 2.2s infinite ease-in-out;
	}

	.pupil-dot {
		width: 5px;
		height: 5px;
		background: #000;
		border-radius: 50%;
	}

	.voice-wave-ring {
		position: absolute;
		inset: -4px;
		border: 1px dashed rgba(212, 255, 0, 0.35);
		border-radius: 50%;
		animation: spin-ring 8s linear infinite;
	}

	@keyframes pulse-iris {
		0%, 100% { transform: scale(0.95); opacity: 0.9; }
		50% { transform: scale(1.15); opacity: 1; }
	}

	@keyframes spin-ring {
		from { transform: rotate(0deg); }
		to { transform: rotate(360deg); }
	}

	.bot-nameplate {
		display: flex;
		flex-direction: column;
		line-height: 1.15;
		flex: 1;
	}

	.bot-title {
		font-family: var(--font-display);
		font-size: 1.05rem;
		font-weight: 800;
		color: var(--text-primary);
		letter-spacing: 0.05em;
	}

	.bot-status {
		font-family: var(--font-mono);
		font-size: 0.5rem;
		color: var(--color-lime);
		letter-spacing: 0.08em;
	}

	.btn-close-tour {
		width: 22px;
		height: 22px;
		background: transparent;
		border: 1px solid var(--border-subtle);
		color: var(--text-muted);
		border-radius: var(--radius-xs);
		display: flex;
		align-items: center;
		justify-content: center;
		cursor: pointer;
	}

	.btn-close-tour:hover {
		color: var(--text-primary);
		border-color: var(--border-medium);
	}

	/* Dialogue Body */
	.bot-dialogue-body {
		padding: 1.25rem 1.15rem;
		display: flex;
		flex-direction: column;
		gap: 0.65rem;
	}

	.step-title {
		font-family: var(--font-display);
		font-size: 1.35rem;
		font-weight: 800;
		color: var(--color-lime);
		text-transform: uppercase;
		letter-spacing: 0.02em;
		line-height: 1.1;
	}

	.step-desc {
		font-size: 0.875rem;
		color: var(--text-secondary);
		line-height: 1.5;
	}

	.action-hint-banner {
		display: flex;
		align-items: center;
		gap: 0.45rem;
		background: rgba(212, 255, 0, 0.05);
		border: 1px solid var(--color-lime-border);
		padding: 0.45rem 0.65rem;
		border-radius: var(--radius-xs);
		font-family: var(--font-mono);
		font-size: 0.6875rem;
		color: var(--color-lime);
		margin-top: 0.25rem;
	}

	:global(.hint-icon) {
		color: var(--color-lime);
		flex-shrink: 0;
	}

	/* Footer */
	.bot-card-footer {
		padding: 0.75rem 1.15rem;
		background: #09090e;
		border-top: 1px solid var(--border-subtle);
		display: flex;
		align-items: center;
		justify-content: space-between;
	}

	.step-progress-indicator {
		display: flex;
		flex-direction: column;
		gap: 4px;
	}

	.step-counter {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		color: var(--text-dim);
		letter-spacing: 0.06em;
	}

	.progress-mini-bar {
		width: 70px;
		height: 3px;
		background: rgba(255, 255, 255, 0.08);
		border-radius: 2px;
		overflow: hidden;
	}

	.mini-bar-fill {
		height: 100%;
		background: var(--color-lime);
		transition: width 0.2s ease;
	}

	.nav-actions-group {
		display: flex;
		gap: 0.5rem;
	}

	.btn-nav-back {
		display: inline-flex;
		align-items: center;
		gap: 0.35rem;
		background: #14141c;
		border: 1px solid var(--border-subtle);
		color: var(--text-secondary);
		font-family: var(--font-mono);
		font-size: 0.6875rem;
		padding: 0.35rem 0.75rem;
		border-radius: var(--radius-xs);
		cursor: pointer;
	}

	.btn-nav-back:hover {
		color: var(--text-primary);
		border-color: var(--border-medium);
	}

	.btn-nav-next {
		font-size: 0.8125rem;
		padding: 0.35rem 0.85rem;
	}
</style>
