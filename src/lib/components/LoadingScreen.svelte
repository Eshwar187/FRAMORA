<script lang="ts">
	import { BRAND } from '$lib/config/brand';
	import Logo from './Logo.svelte';

	let progress = $state(0);
	let isVisible = $state(true);
	let isFading = $state(false);
	let statusText = $state('INITIALIZING OPTICAL NEURAL PIPELINE...');

	$effect(() => {
		const steps = [
			{ pct: 25, msg: 'LOADING ACOUSTIC SPEECH CHECKPOINTS...' },
			{ pct: 55, msg: 'CALIBRATING 9:16 KINETIC CROPPING MATRIX...' },
			{ pct: 85, msg: 'SYNCHRONIZING GPU NVENC ACCELERATORS...' },
			{ pct: 100, msg: 'FRAMORA STUDIO ENGINE // READY' }
		];

		let currentStep = 0;
		const interval = setInterval(() => {
			if (progress < 100) {
				progress = Math.min(100, progress + 4);
				const matched = steps.find(s => progress >= s.pct);
				if (matched) {
					statusText = matched.msg;
				}
			} else {
				clearInterval(interval);
				setTimeout(() => {
					isFading = true;
					setTimeout(() => {
						isVisible = false;
					}, 450);
				}, 250);
			}
		}, 28);

		return () => clearInterval(interval);
	});

	function dismiss() {
		isFading = true;
		setTimeout(() => {
			isVisible = false;
		}, 200);
	}
</script>

{#if isVisible}
	<!-- svelte-ignore a11y_click_events_have_key_events -->
	<!-- svelte-ignore a11y_no_static_element_interactions -->
	<div
		class="framora-loading-screen"
		class:fading={isFading}
		onclick={dismiss}
		aria-live="polite"
		aria-busy={progress < 100}
	>
		<!-- Background Film Grain Grid -->
		<div class="loader-backdrop">
			<div class="loader-ambient-flare"></div>
			<div class="loader-grid-lines"></div>
		</div>

		<!-- Central Classic Logo & Aperture Lockup -->
		<div class="loader-center-block">
			<div class="emblem-wrapper">
				<div class="aperture-ring"></div>
				<Logo size="xl" showWordmark={true} showTagline={true} />
			</div>

			<!-- Loading Progress Bar -->
			<div class="loader-progress-track">
				<div class="loader-progress-fill" style="width: {progress}%"></div>
			</div>

			<!-- Telemetry Readout -->
			<div class="loader-telemetry">
				<div class="status-row">
					<span class="live-dot"></span>
					<span class="status-msg">{statusText}</span>
				</div>
				<div class="progress-number">
					<span>{progress}%</span>
				</div>
			</div>

			<div class="loader-meta-strip">
				<span>EST. {BRAND.established}</span>
				<span>//</span>
				<span>BUILD {BRAND.buildHash}</span>
				<span>//</span>
				<span>35MM RATIO</span>
			</div>
		</div>

		<!-- Bottom skip hint -->
		<div class="skip-hint">
			<span>CLICK ANYWHERE TO ENTER STUDIO</span>
		</div>
	</div>
{/if}

<style>
	.framora-loading-screen {
		position: fixed;
		inset: 0;
		z-index: 10000;
		background: #030305;
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		color: var(--text-primary);
		transition: opacity 0.45s cubic-bezier(0.16, 1, 0.3, 1), transform 0.45s cubic-bezier(0.16, 1, 0.3, 1);
		user-select: none;
		cursor: pointer;
	}

	.framora-loading-screen.fading {
		opacity: 0;
		transform: scale(1.02);
		pointer-events: none;
	}

	.loader-backdrop {
		position: absolute;
		inset: 0;
		overflow: hidden;
		pointer-events: none;
	}

	.loader-ambient-flare {
		position: absolute;
		top: 50%;
		left: 50%;
		transform: translate(-50%, -50%);
		width: 500px;
		height: 500px;
		background: radial-gradient(circle, rgba(212, 255, 0, 0.08) 0%, transparent 65%);
	}

	.loader-grid-lines {
		position: absolute;
		inset: 0;
		background-image: 
			linear-gradient(rgba(255, 255, 255, 0.02) 1px, transparent 1px),
			linear-gradient(90deg, rgba(255, 255, 255, 0.02) 1px, transparent 1px);
		background-size: 40px 40px;
	}

	.loader-center-block {
		position: relative;
		z-index: 2;
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 1.75rem;
		max-width: 440px;
		width: 90%;
		text-align: center;
	}

	.emblem-wrapper {
		position: relative;
		display: flex;
		align-items: center;
		justify-content: center;
	}

	.aperture-ring {
		position: absolute;
		width: 130px;
		height: 130px;
		border: 1px dashed rgba(212, 255, 0, 0.25);
		border-radius: 50%;
		animation: spin-aperture 12s linear infinite;
	}

	@keyframes spin-aperture {
		from { transform: rotate(0deg); }
		to { transform: rotate(360deg); }
	}

	.loader-progress-track {
		width: 100%;
		height: 3px;
		background: rgba(255, 255, 255, 0.08);
		border-radius: 2px;
		overflow: hidden;
		position: relative;
	}

	.loader-progress-fill {
		height: 100%;
		background: var(--color-lime);
		box-shadow: 0 0 12px var(--color-lime);
		transition: width 0.08s linear;
	}

	.loader-telemetry {
		width: 100%;
		display: flex;
		justify-content: space-between;
		align-items: center;
		font-family: var(--font-mono);
		font-size: 0.6875rem;
	}

	.status-row {
		display: flex;
		align-items: center;
		gap: 0.5rem;
	}

	.live-dot {
		width: 6px;
		height: 6px;
		border-radius: 50%;
		background: var(--color-lime);
		box-shadow: 0 0 8px var(--color-lime);
	}

	.status-msg {
		color: var(--text-secondary);
		letter-spacing: 0.06em;
	}

	.progress-number {
		color: var(--color-lime);
		font-weight: 700;
	}

	.loader-meta-strip {
		display: flex;
		gap: 0.75rem;
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		color: var(--text-dim);
		letter-spacing: 0.1em;
	}

	.skip-hint {
		position: absolute;
		bottom: 2rem;
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		color: var(--text-dim);
		letter-spacing: 0.12em;
	}

	@media (prefers-reduced-motion: reduce) {
		.aperture-ring {
			animation: none;
		}
		.framora-loading-screen {
			transition: opacity 0.05s ease;
		}
	}
</style>
