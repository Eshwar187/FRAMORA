<script lang="ts">
	import { editor } from '$lib/stores/editorStore.svelte';
	import { Download, Check, X, Sparkles, Film, ArrowRight } from 'lucide-svelte';

	interface Props {
		isOpen: boolean;
		onClose: () => void;
	}

	let { isOpen, onClose }: Props = $props();

	let progress = $state(0);
	let isRendering = $state(false);
	let isComplete = $state(false);

	function startRendering() {
		isRendering = true;
		progress = 0;
		isComplete = false;

		const interval = setInterval(() => {
			progress += 10;
			if (progress >= 100) {
				progress = 100;
				isRendering = false;
				isComplete = true;
				clearInterval(interval);
			}
		}, 140);
	}

	$effect(() => {
		if (isOpen && !isComplete && !isRendering) {
			startRendering();
		}
	});

	function handleDownload() {
		// Create sample blob download
		const dummyText = `FRAMORA RENDER MANIFEST\nClip: ${editor.currentClip?.name || 'Untitled'}\nAspect: ${editor.framing.aspectRatio}\nResolution: ${editor.exportSettings.resolution}\nFPS: ${editor.exportSettings.fps}\nTimestamp: ${new Date().toISOString()}`;
		const blob = new Blob([dummyText], { type: 'text/plain' });
		const url = URL.createObjectURL(blob);
		const a = document.createElement('a');
		a.href = url;
		a.download = `FRAMORA_${editor.framing.aspectRatio.replace(':', 'x')}_MASTER.mp4`;
		a.click();
		URL.revokeObjectURL(url);
		onClose();
	}
</script>

{#if isOpen}
	<!-- svelte-ignore a11y_click_events_have_key_events -->
	<!-- svelte-ignore a11y_no_static_element_interactions -->
	<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
	<div class="modal-backdrop" onclick={onClose} role="dialog" aria-modal="true" tabindex="-1">
		<div class="modal-dialog" onclick={(e) => e.stopPropagation()}>
			<!-- Dialog Header -->
			<div class="dialog-header">
				<div class="header-tag">
					<span class="mono-label">// NVENC RENDER DISPATCHER</span>
				</div>
				<button type="button" class="close-icon-btn" onclick={onClose}>
					<X size={15} />
				</button>
			</div>

			<!-- Dialog Body -->
			<div class="dialog-body">
				<div class="dialog-title-row">
					<Film size={22} class="film-icon" />
					<div class="title-meta">
						<h3 class="dialog-title">
							{#if isComplete}
								SHORT MASTER RENDERED // READY
							{:else}
								RENDERING 9:16 VERTICAL SHORT...
							{/if}
						</h3>
						<span class="dialog-sub">Target: {editor.framing.aspectRatio} • {editor.exportSettings.resolution} • {editor.exportSettings.fps}fps</span>
					</div>
				</div>

				<!-- Progress bar -->
				<div class="progress-container">
					<div class="progress-bar-track">
						<div class="progress-bar-fill" style="width: {progress}%;"></div>
					</div>
					<div class="progress-readout">
						<span>STAGE: {progress < 40 ? 'Cropping 9:16 Pan-Scan' : progress < 80 ? 'Rasterizing Vector Captions' : 'Muxing MP4 Stream'}</span>
						<span class="pct-text">{progress}%</span>
					</div>
				</div>

				<!-- Specs Summary Grid -->
				<div class="export-specs-matrix">
					<div class="matrix-cell">
						<span class="cell-k">COLOR MATRIX</span>
						<span class="cell-v">BT.709 DCI-P3</span>
					</div>
					<div class="matrix-cell">
						<span class="cell-k">ENCODER</span>
						<span class="cell-v">NVENC H.265 / HEVC</span>
					</div>
					<div class="matrix-cell">
						<span class="cell-k">AUDIO</span>
						<span class="cell-v">48kHz 24-bit PCM</span>
					</div>
					<div class="matrix-cell">
						<span class="cell-k">SUBTITLES</span>
						<span class="cell-v">{editor.captionStyle.animationPreset.toUpperCase()} BURN-IN</span>
					</div>
				</div>
			</div>

			<!-- Dialog Footer -->
			<div class="dialog-footer">
				{#if isComplete}
					<button
						type="button"
						class="btn-primary download-btn"
						onclick={handleDownload}
					>
						<Download size={16} />
						<span>Download Master File (.mp4)</span>
					</button>
				{:else}
					<button
						type="button"
						class="btn-outline"
						onclick={onClose}
					>
						<span>Cancel Render</span>
					</button>
				{/if}
			</div>
		</div>
	</div>
{/if}

<style>
	.modal-backdrop {
		position: fixed;
		inset: 0;
		background: rgba(0, 0, 0, 0.88);
		backdrop-filter: blur(12px);
		display: flex;
		align-items: center;
		justify-content: center;
		z-index: 1000;
		padding: 1.5rem;
		user-select: none;
	}

	.modal-dialog {
		width: 100%;
		max-width: 520px;
		background: #09090f;
		border: 1px solid var(--border-medium);
		border-radius: var(--radius-xs);
		box-shadow: 0 24px 80px rgba(0, 0, 0, 0.95), 0 0 40px rgba(212, 255, 0, 0.05);
		display: flex;
		flex-direction: column;
		overflow: hidden;
	}

	.dialog-header {
		padding: 0.85rem 1.25rem;
		background: #0d0d14;
		border-bottom: 1px solid var(--border-subtle);
		display: flex;
		justify-content: space-between;
		align-items: center;
	}

	.mono-label {
		font-family: var(--font-mono);
		font-size: 0.625rem;
		color: var(--color-lime);
		letter-spacing: 0.08em;
	}

	.close-icon-btn {
		background: transparent;
		border: none;
		color: var(--text-secondary);
		cursor: pointer;
		display: flex;
		align-items: center;
		justify-content: center;
	}

	.close-icon-btn:hover {
		color: var(--text-primary);
	}

	.dialog-body {
		padding: 1.5rem;
		display: flex;
		flex-direction: column;
		gap: 1.25rem;
	}

	.dialog-title-row {
		display: flex;
		align-items: flex-start;
		gap: 0.85rem;
	}

	:global(.film-icon) {
		color: var(--color-lime);
		flex-shrink: 0;
		margin-top: 2px;
	}

	.dialog-title {
		font-family: var(--font-display);
		font-size: 1.45rem;
		font-weight: 800;
		color: var(--text-primary);
		text-transform: uppercase;
		line-height: 1.1;
	}

	.dialog-sub {
		font-family: var(--font-mono);
		font-size: 0.625rem;
		color: var(--text-muted);
	}

	.progress-container {
		display: flex;
		flex-direction: column;
		gap: 0.4rem;
	}

	.progress-bar-track {
		height: 4px;
		background: #181824;
		border-radius: 2px;
		overflow: hidden;
	}

	.progress-bar-fill {
		height: 100%;
		background: var(--color-lime);
		box-shadow: 0 0 10px var(--color-lime);
		transition: width 0.1s linear;
	}

	.progress-readout {
		display: flex;
		justify-content: space-between;
		font-family: var(--font-mono);
		font-size: 0.625rem;
		color: var(--text-muted);
	}

	.pct-text {
		color: var(--color-lime);
		font-weight: 700;
	}

	.export-specs-matrix {
		display: grid;
		grid-template-columns: 1fr 1fr;
		gap: 0.5rem;
		background: #040407;
		border: 1px solid var(--border-subtle);
		padding: 0.75rem;
		border-radius: var(--radius-xs);
	}

	.matrix-cell {
		display: flex;
		flex-direction: column;
		gap: 2px;
		font-family: var(--font-mono);
	}

	.cell-k {
		font-size: 0.5rem;
		color: var(--text-dim);
	}

	.cell-v {
		font-size: 0.625rem;
		color: var(--text-secondary);
		font-weight: 600;
	}

	.dialog-footer {
		padding: 1rem 1.5rem;
		background: #060609;
		border-top: 1px solid var(--border-subtle);
		display: flex;
		justify-content: flex-end;
		gap: 0.75rem;
	}

	.download-btn {
		width: 100%;
		font-size: 0.95rem;
	}
</style>
