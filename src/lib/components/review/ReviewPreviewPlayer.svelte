<script lang="ts">
	import { review } from '$lib/stores/reviewStore.svelte';
	import { editor } from '$lib/stores/editorStore.svelte';
	import { formatDuration } from '$lib/utils/audioWaveform';
	import { 
		Play, Pause, Volume2, VolumeX, RotateCcw, 
		Maximize2, Check, Flame, Clock, Scissors, Smartphone, Monitor
	} from 'lucide-svelte';

	let videoElement = $state<HTMLVideoElement | null>(null);

	const activeClip = $derived(review.activeCandidate);
	const mediaUrl = $derived(review.sourceClip?.url || editor.currentClip?.url || 'https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/BigBuckBunny.mp4');

	// Active caption word calculation based on review.previewCurrentTime
	const currentCaption = $derived.by(() => {
		if (!editor.captionSegments.length) return null;
		const t = review.previewCurrentTime;
		const seg = editor.captionSegments.find(s => t >= s.start && t <= s.end);
		if (!seg) return null;

		let activeWordIdx = 0;
		if (seg.words && seg.words.length) {
			const idx = seg.words.findIndex(w => t >= w.start && t <= w.end);
			activeWordIdx = idx >= 0 ? idx : 0;
		}
		return { segment: seg, activeWordIndex: activeWordIdx };
	});

	// Keep HTML5 video playback strictly constrained inside [activeClip.start, activeClip.end]
	function handleTimeUpdate() {
		if (!videoElement || !activeClip) return;

		const cur = videoElement.currentTime;
		review.previewCurrentTime = cur;

		// Check if we hit or exceeded clip end point
		if (cur >= activeClip.end) {
			// Seamless loop back to clip start
			videoElement.currentTime = activeClip.start;
			review.previewCurrentTime = activeClip.start;
		} else if (cur < activeClip.start) {
			videoElement.currentTime = activeClip.start;
			review.previewCurrentTime = activeClip.start;
		}
	}

	// Synchronize play/pause state from review store to HTML5 video element
	$effect(() => {
		if (!videoElement || !activeClip) return;

		if (review.isPreviewPlaying) {
			// Ensure video is within bounds before playing
			if (videoElement.currentTime < activeClip.start || videoElement.currentTime >= activeClip.end) {
				videoElement.currentTime = activeClip.start;
			}
			videoElement.play().catch(() => {
				// Autoplay might require user gesture
				review.isPreviewPlaying = false;
			});
		} else {
			videoElement.pause();
		}
	});

	// When active clip changes, jump video to clip start
	$effect(() => {
		if (videoElement && activeClip) {
			videoElement.currentTime = activeClip.start;
			review.previewCurrentTime = activeClip.start;
		}
	});

	function handleScrub(e: Event) {
		const target = e.target as HTMLInputElement;
		const val = parseFloat(target.value);
		if (videoElement) {
			videoElement.currentTime = val;
		}
		review.seekPreview(val);
	}

	function togglePlay() {
		review.togglePreviewPlay();
	}

	function toggleMute() {
		review.isPreviewMuted = !review.isPreviewMuted;
		if (videoElement) {
			videoElement.muted = review.isPreviewMuted;
		}
	}
</script>

<div class="review-player-card" aria-label="Candidate Video Preview Player">
	<!-- Player Header -->
	<div class="player-top-header">
		<div class="aspect-switch-group">
			<button
				type="button"
				class="aspect-btn"
				class:active={review.previewAspect === '9:16'}
				onclick={() => (review.previewAspect = '9:16')}
				title="Vertical 9:16 Social Framing"
			>
				<Smartphone size={12} />
				<span>9:16 Short</span>
			</button>

			<button
				type="button"
				class="aspect-btn"
				class:active={review.previewAspect === '16:9'}
				onclick={() => (review.previewAspect = '16:9')}
				title="Cinema 16:9 Master View"
			>
				<Monitor size={12} />
				<span>16:9 Master</span>
			</button>
		</div>

		{#if activeClip}
			<button
				type="button"
				class="select-toggle-chip"
				class:is-selected={activeClip.isSelected}
				onclick={() => review.toggleSelect(activeClip.id)}
			>
				<Check size={12} />
				<span>{activeClip.isSelected ? 'Selected for Export' : 'Click to Select'}</span>
			</button>
		{/if}
	</div>

	<!-- Screen Stage & Real Video Player -->
	<div class="player-viewport-stage" class:aspect-vertical={review.previewAspect === '9:16'}>
		{#if activeClip}
			<video
				bind:this={videoElement}
				src={mediaUrl}
				ontimeupdate={handleTimeUpdate}
				muted={review.isPreviewMuted}
				playsinline
				class="html5-video"
			>
				<track kind="captions" />
			</video>

			<!-- Synchronized Kinetic Caption Overlay -->
			{#if currentCaption}
				<div class="caption-overlay-container">
					<div class="kinetic-caption-bubble">
						{#each currentCaption.segment.words as w, i}
							<span
								class="word-token"
								class:active={i === currentCaption.activeWordIndex}
								class:emphasis={w.emphasis}
							>
								{w.word}{' '}
							</span>
						{/each}
					</div>
				</div>
			{/if}

			<!-- In/Out Loop Boundary Stamp Overlay -->
			<div class="loop-range-hud">
				<span>LOOP: {activeClip.start.toFixed(1)}s — {activeClip.end.toFixed(1)}s</span>
			</div>
		{:else}
			<div class="empty-player-state">
				<p>Select a candidate clip to preview</p>
			</div>
		{/if}
	</div>

	<!-- Player Controls & Scrubbing Bar -->
	{#if activeClip}
		<div class="player-controls-deck">
			<!-- Visual Scrub Slider bounded strictly to clip -->
			<div class="scrub-container">
				<input
					type="range"
					min={activeClip.start}
					max={activeClip.end}
					step="0.05"
					value={review.previewCurrentTime}
					oninput={handleScrub}
					class="preview-scrubber"
					aria-label="Seek candidate clip"
				/>
				<div class="scrub-bounds-row">
					<span>{activeClip.start.toFixed(1)}s</span>
					<span class="current-tc">{review.previewCurrentTime.toFixed(1)}s</span>
					<span>{activeClip.end.toFixed(1)}s</span>
				</div>
			</div>

			<!-- Main Buttons -->
			<div class="controls-action-row">
				<div class="action-left">
					<button
						type="button"
						class="deck-btn play-main-btn"
						onclick={togglePlay}
						title={review.isPreviewPlaying ? 'Pause (Space)' : 'Play (Space)'}
					>
						{#if review.isPreviewPlaying}
							<Pause size={15} />
						{:else}
							<Play size={15} class="deck-play-offset" />
						{/if}
					</button>

					<button
						type="button"
						class="deck-btn mute-btn"
						onclick={toggleMute}
						title={review.isPreviewMuted ? 'Unmute' : 'Mute'}
					>
						{#if review.isPreviewMuted}
							<VolumeX size={14} class="alert-text" />
						{:else}
							<Volume2 size={14} />
						{/if}
					</button>

					<span class="clip-duration-tag">{activeClip.duration.toFixed(1)}s total</span>
				</div>

				<div class="action-right">
					{#if activeClip.viralScore !== undefined}
						<div class="deck-viral-pill">
							<Flame size={12} class="flame-icon" />
							<span>{activeClip.viralScore}% VIRAL INTENT</span>
						</div>
					{/if}
				</div>
			</div>
		</div>
	{/if}
</div>

<style>
	.review-player-card {
		background: #08080d;
		border: 1px solid var(--border-medium);
		border-radius: 6px;
		overflow: hidden;
		display: flex;
		flex-direction: column;
		position: sticky;
		top: 64px;
		user-select: none;
	}

	.player-top-header {
		height: 38px;
		background: #0c0c14;
		border-bottom: 1px solid var(--border-subtle);
		display: flex;
		align-items: center;
		justify-content: space-between;
		padding: 0 0.75rem;
	}

	.aspect-switch-group {
		display: flex;
		gap: 0.25rem;
	}

	.aspect-btn {
		background: #12121b;
		border: 1px solid var(--border-subtle);
		color: var(--text-secondary);
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		font-weight: 700;
		padding: 3px 7px;
		border-radius: 3px;
		display: inline-flex;
		align-items: center;
		gap: 0.3rem;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.aspect-btn:hover {
		color: #fff;
		border-color: var(--border-medium);
	}

	.aspect-btn.active {
		color: var(--color-lime);
		border-color: var(--color-lime);
		background: rgba(212, 255, 0, 0.08);
	}

	.select-toggle-chip {
		background: #111118;
		border: 1px solid var(--border-subtle);
		color: var(--text-secondary);
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		font-weight: 700;
		padding: 3px 8px;
		border-radius: 3px;
		display: inline-flex;
		align-items: center;
		gap: 0.3rem;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.select-toggle-chip.is-selected {
		background: rgba(212, 255, 0, 0.12);
		border-color: var(--color-lime);
		color: var(--color-lime);
	}

	/* Screen Stage */
	.player-viewport-stage {
		width: 100%;
		height: 340px;
		background: #000;
		display: flex;
		align-items: center;
		justify-content: center;
		position: relative;
		overflow: hidden;
	}

	.player-viewport-stage.aspect-vertical {
		height: 380px;
	}

	.html5-video {
		width: 100%;
		height: 100%;
		object-fit: cover;
		pointer-events: none;
	}

	.player-viewport-stage:not(.aspect-vertical) .html5-video {
		object-fit: contain;
	}

	/* Captions */
	.caption-overlay-container {
		position: absolute;
		bottom: 14%;
		left: 0;
		right: 0;
		display: flex;
		justify-content: center;
		padding: 0 1rem;
		pointer-events: none;
		z-index: 5;
	}

	.kinetic-caption-bubble {
		background: rgba(0, 0, 0, 0.75);
		backdrop-filter: blur(8px);
		border: 1px solid rgba(255, 255, 255, 0.15);
		padding: 6px 12px;
		border-radius: 4px;
		font-family: var(--font-display);
		font-size: 0.9375rem;
		font-weight: 800;
		text-transform: uppercase;
		text-align: center;
		line-height: 1.3;
	}

	.word-token {
		color: rgba(255, 255, 255, 0.7);
		transition: color 0.1s ease;
	}

	.word-token.active {
		color: var(--color-lime);
		text-shadow: 0 0 10px rgba(212, 255, 0, 0.6);
	}

	.word-token.emphasis {
		font-weight: 900;
	}

	.loop-range-hud {
		position: absolute;
		top: 8px;
		right: 8px;
		background: rgba(0, 0, 0, 0.6);
		border: 1px solid rgba(255, 255, 255, 0.15);
		color: var(--color-lime);
		font-family: var(--font-mono);
		font-size: 0.5rem;
		font-weight: 800;
		padding: 2px 6px;
		border-radius: 3px;
		z-index: 4;
	}

	.empty-player-state {
		color: var(--text-muted);
		font-family: var(--font-mono);
		font-size: 0.75rem;
	}

	/* Controls Deck */
	.player-controls-deck {
		background: #09090e;
		border-top: 1px solid var(--border-subtle);
		padding: 0.65rem 0.85rem;
		display: flex;
		flex-direction: column;
		gap: 0.5rem;
	}

	.scrub-container {
		display: flex;
		flex-direction: column;
		gap: 0.25rem;
	}

	.preview-scrubber {
		width: 100%;
		accent-color: var(--color-lime);
		cursor: pointer;
		height: 4px;
	}

	.scrub-bounds-row {
		display: flex;
		justify-content: space-between;
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		color: var(--text-muted);
	}

	.current-tc {
		color: var(--color-lime);
		font-weight: 800;
	}

	.controls-action-row {
		display: flex;
		align-items: center;
		justify-content: space-between;
	}

	.action-left {
		display: flex;
		align-items: center;
		gap: 0.45rem;
	}

	.deck-btn {
		background: #11111a;
		border: 1px solid var(--border-subtle);
		color: #fff;
		border-radius: 4px;
		padding: 5px 8px;
		cursor: pointer;
		display: inline-flex;
		align-items: center;
		justify-content: center;
		transition: all 0.15s ease;
	}

	.deck-btn:hover {
		background: #171724;
		border-color: var(--border-medium);
	}

	.play-main-btn {
		background: var(--color-lime);
		color: #000;
		border-color: var(--color-lime);
	}

	.play-main-btn:hover {
		background: #bce600;
	}

	:global(.deck-play-offset) {
		margin-left: 2px;
	}

	.clip-duration-tag {
		font-family: var(--font-mono);
		font-size: 0.625rem;
		color: var(--text-secondary);
	}

	.deck-viral-pill {
		display: inline-flex;
		align-items: center;
		gap: 0.3rem;
		background: rgba(212, 255, 0, 0.1);
		border: 1px solid rgba(212, 255, 0, 0.3);
		color: var(--color-lime);
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		font-weight: 800;
		padding: 3px 6px;
		border-radius: 3px;
	}

	:global(.alert-text) {
		color: #ff5555;
	}
</style>
