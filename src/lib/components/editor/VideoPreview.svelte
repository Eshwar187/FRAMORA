<script lang="ts">
	import { editor } from '$lib/stores/editorStore.svelte';
	import { formatTimecode } from '$lib/utils/audioWaveform';
	import { 
		Play, Pause, Volume2, VolumeX, Maximize2, Minimize2, 
		UploadCloud, Film, Sparkles, Flame, Eye, RefreshCw
	} from 'lucide-svelte';

	let videoElement = $state<HTMLVideoElement | null>(null);
	let previewWrapper = $state<HTMLDivElement | null>(null);

	// Synchronize store isPlaying with videoElement
	$effect(() => {
		if (!videoElement) return;
		if (editor.isPlaying && videoElement.paused) {
			videoElement.play().catch(() => {
				editor.isPlaying = false;
			});
		} else if (!editor.isPlaying && !videoElement.paused) {
			videoElement.pause();
		}
	});

	// Synchronize store currentTime seek
	$effect(() => {
		if (!videoElement) return;
		if (Math.abs(videoElement.currentTime - editor.currentTime) > 0.3) {
			videoElement.currentTime = editor.currentTime;
		}
	});

	// Synchronize store volume and mute
	$effect(() => {
		if (!videoElement) return;
		videoElement.volume = editor.volume;
		videoElement.muted = editor.isMuted;
		videoElement.playbackRate = editor.playbackRate;
	});

	function handleTimeUpdate() {
		if (!videoElement) return;
		editor.currentTime = videoElement.currentTime;
	}

	function handleLoadedMetadata() {
		if (!videoElement) return;
		if (videoElement.duration && !isNaN(videoElement.duration)) {
			editor.duration = videoElement.duration;
		}
	}

	function handleEnded() {
		editor.isPlaying = false;
	}

	function toggleFullscreen() {
		if (!previewWrapper) return;
		if (!document.fullscreenElement) {
			previewWrapper.requestFullscreen().then(() => {
				editor.isFullscreen = true;
			}).catch(console.warn);
		} else {
			document.exitFullscreen().then(() => {
				editor.isFullscreen = false;
			}).catch(console.warn);
		}
	}

	function handleFileSelect(e: Event) {
		const target = e.target as HTMLInputElement;
		if (target.files && target.files[0]) {
			editor.importLocalFile(target.files[0]);
		}
	}

	// Interactive camera pan drag
	let isPanning = $state(false);
	let panStartX = $state(0);

	function startPan(e: MouseEvent) {
		if (editor.activeTool !== 'crop') return;
		isPanning = true;
		panStartX = e.clientX;
	}

	function onPanMove(e: MouseEvent) {
		if (!isPanning) return;
		const deltaX = e.clientX - panStartX;
		panStartX = e.clientX;
		editor.framing.panX = Math.max(-50, Math.min(50, editor.framing.panX + deltaX * 0.25));
	}

	function stopPan() {
		isPanning = false;
	}
</script>

<!-- svelte-ignore a11y_no_static_element_interactions -->
<div
	class="preview-viewport"
	bind:this={previewWrapper}
	onmousemove={onPanMove}
	onmouseup={stopPan}
	onmouseleave={stopPan}
>
	{#if editor.currentClip}
		<!-- Main Video Frame Container -->
		<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
		<div
			class="video-stage-frame aspect-{editor.framing.aspectRatio.replace(':', '-')}"
			onmousedown={startPan}
			role="region"
			aria-label="Video Stage Viewport"
			data-tour="video-preview"
		>
			<!-- Real HTML5 Video Player -->
			<video
				bind:this={videoElement}
				src={editor.currentClip.url}
				class="html5-video-player"
				playsinline
				ontimeupdate={handleTimeUpdate}
				onloadedmetadata={handleLoadedMetadata}
				onended={handleEnded}
				onclick={() => editor.togglePlay()}
				style="
					transform: scale({editor.framing.scale}) translateX({editor.framing.panX}%);
					object-fit: {editor.framing.aspectRatio === '16:9' ? 'contain' : 'cover'};
				"
			>
				<track kind="captions" />
			</video>

			<!-- Play prompt when paused -->
			{#if !editor.isPlaying}
				<button
					type="button"
					class="center-play-button"
					onclick={() => editor.togglePlay()}
					aria-label="Play video"
				>
					<div class="play-icon-disc">
						<Play size={22} fill="var(--color-lime)" />
					</div>
					<span class="play-label">CLICK TO PLAY</span>
				</button>
			{/if}

			<!-- Platform Safe Zone Overlay Guides (Subtle & Non-Obtrusive) -->
			{#if editor.framing.safeZoneOverlay}
				<div class="safe-zones-overlay" aria-hidden="true">
					<div class="guide-top">
						<span class="safe-badge">Safe Zone (Top 12%)</span>
					</div>
					<div class="guide-right">
						<span class="safe-badge">Action Zone</span>
					</div>
					<div class="guide-bottom">
						<span class="safe-badge">Captions Zone</span>
					</div>
				</div>
			{/if}

			<!-- Synchronized Real-Time Caption Overlay -->
			{#if editor.activeCaption}
				{@const cap = editor.activeCaption}
				<div
					class="caption-overlay-container"
					style="
						top: {editor.captionStyle.positionY}%;
						font-family: {editor.captionStyle.fontFamily};
						font-size: {editor.captionStyle.fontSize}px;
						font-weight: {editor.captionStyle.fontWeight};
						letter-spacing: {editor.captionStyle.letterSpacing};
						text-transform: {editor.captionStyle.textTransform};
					"
				>
					<div
						class="caption-card preset-{editor.captionStyle.animationPreset}"
						class:with-shadow={editor.captionStyle.textShadow}
					>
						{#if cap.segment.words && cap.segment.words.length > 0}
							{#each cap.segment.words as w, idx}
								{@const isActive = idx === cap.activeWordIndex}
								<span
									class="word-token"
									class:word-active={isActive}
									style="color: {isActive ? editor.captionStyle.highlightColor : editor.captionStyle.color};"
								>
									{w.word}
								</span>
							{/each}
						{:else}
							<span style="color: {editor.captionStyle.highlightColor};">
								{cap.segment.text}
							</span>
						{/if}
					</div>
				</div>
			{/if}

			<!-- Pan-and-Scan Active Tool Gentle HUD -->
			{#if editor.activeTool === 'crop'}
				<div class="crop-hud-overlay">
					<div class="hud-reframe-pill">
						<RefreshCw size={12} class="spin-slow" />
						<span>Drag horizontally to center speaker ({editor.framing.panX > 0 ? '+' : ''}{editor.framing.panX.toFixed(0)}%)</span>
					</div>
				</div>
			{/if}
		</div>

		<!-- Viewport Bottom HUD Control Bar -->
		<div class="viewport-hud-bar">
			<div class="hud-left">
				<button
					type="button"
					class="hud-btn play-pause-btn"
					onclick={() => editor.togglePlay()}
					title={editor.isPlaying ? 'Pause (Space)' : 'Play (Space)'}
					aria-label={editor.isPlaying ? 'Pause' : 'Play'}
				>
					{#if editor.isPlaying}
						<Pause size={16} fill="var(--color-lime)" />
					{:else}
						<Play size={16} fill="var(--color-lime)" />
					{/if}
				</button>

				<div class="hud-timecode">
					<span class="tc-now">{formatTimecode(editor.currentTime, editor.currentClip.fps)}</span>
					<span class="tc-sep">/</span>
					<span class="tc-total">{formatTimecode(editor.duration, editor.currentClip.fps)}</span>
				</div>
			</div>

			<div class="hud-center">
				<div class="aspect-indicator-badge">
					<span>VIEWPORT: {editor.framing.aspectRatio}</span>
				</div>
			</div>

			<div class="hud-right">
				<!-- Volume Control -->
				<div class="volume-slider-group">
					<button
						type="button"
						class="hud-icon-btn"
						onclick={() => (editor.isMuted = !editor.isMuted)}
						title={editor.isMuted ? 'Unmute (M)' : 'Mute (M)'}
					>
						{#if editor.isMuted || editor.volume === 0}
							<VolumeX size={15} />
						{:else}
							<Volume2 size={15} />
						{/if}
					</button>
					<input
						type="range"
						min="0"
						max="1"
						step="0.05"
						bind:value={editor.volume}
						class="volume-range"
						aria-label="Audio Volume"
					/>
				</div>

				<!-- Playback Speed -->
				<select
					bind:value={editor.playbackRate}
					class="speed-select"
					aria-label="Playback Speed"
				>
					<option value={0.5}>0.5x</option>
					<option value={1.0}>1.0x</option>
					<option value={1.5}>1.5x</option>
					<option value={2.0}>2.0x</option>
				</select>

				<!-- Fullscreen -->
				<button
					type="button"
					class="hud-icon-btn"
					onclick={toggleFullscreen}
					title="Toggle Fullscreen"
					aria-label="Toggle Fullscreen"
				>
					<Maximize2 size={15} />
				</button>
			</div>
		</div>
	{:else}
		<!-- Clear, Art-Directed Empty State -->
		<div class="empty-stage-state">
			<div class="empty-aperture-box">
				<Film size={44} class="empty-film-icon" />
			</div>

			<h3 class="empty-headline">NO MEDIA IN ACTIVE WORKSPACE</h3>
			<p class="empty-description">
				Import a video master (MP4, MOV, ProRes, WebM) or load a curated 4K test reel to begin precision vertical re-framing.
			</p>

			<div class="empty-actions">
				<label class="btn-primary import-label">
					<UploadCloud size={18} />
					<span>Import Local Master</span>
					<input
						type="file"
						accept="video/*"
						class="file-input-hidden"
						onchange={handleFileSelect}
					/>
				</label>

				<button
					type="button"
					class="btn-outline"
					onclick={() => editor.loadClip(editor.libraryClips[0])}
				>
					<Sparkles size={16} />
					<span>Load Sample Master (Karpathy 4K)</span>
				</button>
			</div>

			<div class="empty-telemetry-note">
				<span>SUPPORTED: PRORES 422, H.264, H.265 (HEVC), AV1 • UP TO 8K 120FPS</span>
			</div>
		</div>
	{/if}
</div>

<style>
	.preview-viewport {
		flex: 1;
		background: #030305;
		position: relative;
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		overflow: hidden;
		user-select: none;
	}

	/* Aspect-Ratio Frame Containers */
	.video-stage-frame {
		position: relative;
		overflow: hidden;
		background: #000;
		box-shadow: 0 20px 60px rgba(0, 0, 0, 0.95);
		border: 1.5px solid #1a1a24;
		border-radius: var(--radius-xs);
		max-height: calc(100% - 64px);
		max-width: calc(100% - 48px);
		display: flex;
		align-items: center;
		justify-content: center;
		transition: width 0.25s cubic-bezier(0.16, 1, 0.3, 1), height 0.25s cubic-bezier(0.16, 1, 0.3, 1);
	}

	.aspect-9-16 {
		height: min(540px, calc(100% - 70px));
		aspect-ratio: 9 / 16;
	}

	.aspect-16-9 {
		height: min(460px, calc(100% - 70px));
		aspect-ratio: 16 / 9;
	}

	.aspect-1-1 {
		height: min(480px, calc(100% - 70px));
		aspect-ratio: 1 / 1;
	}

	.aspect-4-5 {
		height: min(500px, calc(100% - 70px));
		aspect-ratio: 4 / 5;
	}

	.html5-video-player {
		width: 100%;
		height: 100%;
		display: block;
		cursor: pointer;
		transition: transform 0.15s ease-out;
	}

	/* Safe Zone Overlays (Clean, subtle, non-distracting) */
	.safe-zones-overlay {
		position: absolute;
		inset: 0;
		pointer-events: none;
		z-index: 5;
	}

	.guide-top {
		position: absolute;
		top: 10px;
		left: 12px;
		right: 12px;
		border-bottom: 1px dashed rgba(255, 255, 255, 0.2);
		display: flex;
		justify-content: flex-end;
		padding-bottom: 4px;
	}

	.guide-right {
		position: absolute;
		right: 8px;
		top: 25%;
		bottom: 25%;
		width: 32px;
		border-left: 1px dashed rgba(255, 255, 255, 0.15);
		display: flex;
		align-items: center;
		justify-content: center;
	}

	.guide-bottom {
		position: absolute;
		bottom: 24px;
		left: 16px;
		right: 16px;
		border-top: 1px dashed rgba(212, 255, 0, 0.25);
		display: flex;
		justify-content: center;
		padding-top: 4px;
	}

	.safe-badge {
		font-family: var(--font-mono);
		font-size: 0.55rem;
		background: rgba(0, 0, 0, 0.7);
		color: rgba(255, 255, 255, 0.7);
		border: 1px solid rgba(255, 255, 255, 0.15);
		padding: 2px 6px;
		border-radius: 2px;
		letter-spacing: 0.05em;
	}

	.guide-bottom .safe-badge {
		color: var(--color-lime);
		border-color: rgba(212, 255, 0, 0.3);
	}

	/* Center Play Prompt */
	.center-play-button {
		position: absolute;
		top: 50%;
		left: 50%;
		transform: translate(-50%, -50%);
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 0.75rem;
		background: rgba(8, 8, 12, 0.65);
		backdrop-filter: blur(8px);
		border: 1px solid rgba(212, 255, 0, 0.35);
		padding: 1.25rem 1.75rem;
		border-radius: var(--radius-sm);
		cursor: pointer;
		z-index: 8;
		transition: transform 0.2s cubic-bezier(0.16, 1, 0.3, 1), background 0.2s, border-color 0.2s;
	}

	.center-play-button:hover {
		transform: translate(-50%, -50%) scale(1.06);
		background: rgba(14, 14, 20, 0.85);
		border-color: var(--color-lime);
		box-shadow: 0 0 25px rgba(212, 255, 0, 0.2);
	}

	.play-icon-disc {
		width: 48px;
		height: 48px;
		border-radius: 50%;
		background: #000;
		border: 1.5px solid var(--color-lime);
		display: flex;
		align-items: center;
		justify-content: center;
		padding-left: 3px;
	}

	.play-label {
		font-family: var(--font-display);
		font-size: 0.85rem;
		font-weight: 700;
		letter-spacing: 0.08em;
		color: #fff;
	}

	/* Dynamic Captions Overlay */
	.caption-overlay-container {
		position: absolute;
		left: 0;
		right: 0;
		transform: translateY(-50%);
		display: flex;
		justify-content: center;
		padding: 0 1.25rem;
		pointer-events: none;
		z-index: 10;
	}

	.caption-card {
		text-align: center;
		line-height: 1.15;
		word-break: break-word;
	}

	.caption-card.with-shadow {
		text-shadow: 0 2px 8px rgba(0, 0, 0, 0.95), 0 0 18px rgba(0, 0, 0, 0.8);
	}

	.word-token {
		display: inline-block;
		padding: 0 3px;
		transition: transform 0.12s ease-out, color 0.12s ease-out;
	}

	.word-active {
		transform: scale(1.15);
		text-shadow: 0 0 16px var(--color-lime-glow);
	}

	/* Preset animation treatments */
	.preset-box {
		background: rgba(0, 0, 0, 0.85);
		padding: 4px 10px;
		border-radius: var(--radius-xs);
	}

	.preset-spring .word-active {
		transform: scale(1.22) rotate(-1deg);
	}

	/* Crop Re-frame Gentle HUD */
	.crop-hud-overlay {
		position: absolute;
		inset: 0;
		pointer-events: none;
		display: flex;
		align-items: flex-start;
		justify-content: center;
		padding-top: 1rem;
		z-index: 6;
		background: radial-gradient(circle, transparent 60%, rgba(0, 0, 0, 0.4) 100%);
	}

	.hud-reframe-pill {
		display: inline-flex;
		align-items: center;
		gap: 0.4rem;
		background: rgba(10, 10, 15, 0.85);
		border: 1px solid var(--color-lime);
		color: var(--color-lime);
		font-family: var(--font-mono);
		font-size: 0.65rem;
		padding: 4px 10px;
		border-radius: 9999px;
		box-shadow: 0 4px 16px rgba(0, 0, 0, 0.6);
	}

	:global(.spin-slow) {
		animation: spin 6s linear infinite;
	}

	@keyframes spin {
		from { transform: rotate(0deg); }
		to { transform: rotate(360deg); }
	}

	/* HUD Control Bar */
	.viewport-hud-bar {
		position: absolute;
		bottom: 12px;
		left: 24px;
		right: 24px;
		height: 38px;
		background: rgba(11, 11, 16, 0.92);
		backdrop-filter: blur(12px);
		border: 1px solid var(--border-medium);
		border-radius: var(--radius-xs);
		display: flex;
		align-items: center;
		justify-content: space-between;
		padding: 0 0.85rem;
		z-index: 20;
		box-shadow: 0 10px 30px rgba(0, 0, 0, 0.8);
	}

	.hud-left, .hud-right {
		display: flex;
		align-items: center;
		gap: 0.75rem;
	}

	.hud-btn {
		width: 26px;
		height: 26px;
		background: #191924;
		border: 1px solid var(--border-subtle);
		color: var(--text-primary);
		border-radius: var(--radius-xs);
		display: flex;
		align-items: center;
		justify-content: center;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.hud-btn:hover {
		border-color: var(--color-lime);
		color: var(--color-lime);
	}

	.hud-timecode {
		font-family: var(--font-mono);
		font-size: 0.6875rem;
		display: flex;
		gap: 0.3rem;
	}

	.tc-now {
		color: var(--color-lime);
		font-weight: 700;
	}

	.tc-sep, .tc-total {
		color: var(--text-dim);
	}

	.aspect-indicator-badge {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		color: var(--text-muted);
		background: rgba(255, 255, 255, 0.03);
		padding: 2px 6px;
		border-radius: 1px;
	}

	.volume-slider-group {
		display: flex;
		align-items: center;
		gap: 0.35rem;
	}

	.hud-icon-btn {
		background: transparent;
		border: none;
		color: var(--text-secondary);
		cursor: pointer;
		display: flex;
		align-items: center;
		justify-content: center;
		padding: 2px;
	}

	.hud-icon-btn:hover {
		color: var(--text-primary);
	}

	.volume-range {
		width: 50px;
		height: 3px;
		accent-color: var(--color-lime);
		cursor: pointer;
	}

	.speed-select {
		background: #14141d;
		border: 1px solid var(--border-subtle);
		color: var(--text-secondary);
		font-family: var(--font-mono);
		font-size: 0.625rem;
		padding: 2px 4px;
		border-radius: var(--radius-xs);
		cursor: pointer;
	}

	/* Empty State */
	.empty-stage-state {
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		gap: 1.25rem;
		text-align: center;
		max-width: 520px;
		padding: 2.5rem;
		background: #09090f;
		border: 1px solid var(--border-medium);
		border-radius: var(--radius-sm);
		box-shadow: 0 20px 60px rgba(0, 0, 0, 0.8);
	}

	.empty-aperture-box {
		width: 80px;
		height: 80px;
		border: 1.5px dashed var(--border-strong);
		border-radius: 50%;
		display: flex;
		align-items: center;
		justify-content: center;
		background: #040406;
	}

	:global(.empty-film-icon) {
		color: var(--color-lime);
	}

	.empty-headline {
		font-family: var(--font-display);
		font-size: 1.75rem;
		font-weight: 800;
		text-transform: uppercase;
		color: var(--text-primary);
		line-height: 1;
	}

	.empty-description {
		font-size: 0.875rem;
		color: var(--text-secondary);
		line-height: 1.5;
	}

	.empty-actions {
		display: flex;
		gap: 0.75rem;
		flex-wrap: wrap;
		justify-content: center;
		margin-top: 0.5rem;
	}

	.import-label {
		cursor: pointer;
	}

	.file-input-hidden {
		display: none;
	}

	.empty-telemetry-note {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		color: var(--text-dim);
		border-top: 1px solid var(--border-subtle);
		padding-top: 0.75rem;
		width: 100%;
	}
</style>
