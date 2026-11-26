<script lang="ts">
	import { BRAND } from '$lib/config/brand';
	import { editor } from '$lib/stores/editorStore.svelte';
	import Logo from '$lib/components/Logo.svelte';
	import CaptionInspectorPanel from '$lib/components/captions/CaptionInspectorPanel.svelte';
	import AnimatedCaptionOverlay from '$lib/components/captions/AnimatedCaptionOverlay.svelte';
	import SafeZoneGuides from '$lib/components/captions/SafeZoneGuides.svelte';
	import { formatTimecode, formatDuration } from '$lib/utils/audioWaveform';
	import { 
		ArrowLeft, Sparkles, Play, Pause, Volume2, VolumeX, 
		Smartphone, Monitor, RotateCcw, Clock, Type, Check,
		ShieldCheck, FastForward, Gauge, Film
	} from 'lucide-svelte';

	let videoElement = $state<HTMLVideoElement | null>(null);
	let playbackSpeed = $state<number>(1.0);

	const currentMedia = $derived(editor.currentClip || editor.libraryClips[0]);
	const activeCaptionData = $derived(editor.activeCaption);

	// Synchronize HTML5 video with editor playback state
	$effect(() => {
		if (!videoElement) return;
		if (editor.isPlaying && videoElement.paused) {
			videoElement.play().catch(() => (editor.isPlaying = false));
		} else if (!editor.isPlaying && !videoElement.paused) {
			videoElement.pause();
		}
	});

	$effect(() => {
		if (videoElement) {
			videoElement.playbackRate = playbackSpeed;
		}
	});

	function handleTimeUpdate() {
		if (videoElement) {
			editor.currentTime = videoElement.currentTime;
		}
	}

	function handleLoadedMetadata() {
		if (videoElement && !editor.duration) {
			editor.duration = videoElement.duration;
		}
	}

	function handleScrub(e: Event) {
		const target = e.target as HTMLInputElement;
		const val = parseFloat(target.value);
		editor.seek(val);
		if (videoElement) {
			videoElement.currentTime = val;
		}
	}

	function handleSpeedChange(rate: number) {
		playbackSpeed = rate;
		if (videoElement) {
			videoElement.playbackRate = rate;
		}
	}

	function handleWordClick(startTime: number) {
		editor.seek(startTime);
		if (videoElement) {
			videoElement.currentTime = startTime;
		}
	}
</script>

<svelte:head>
	<title>{BRAND.name} — Animated Caption Design Studio</title>
	<meta
		name="description"
		content="Dedicated kinetic caption design studio. Sub-frame phoneme synchronization, dynamic word entrance animations, and social safe-area compliance."
	/>
</svelte:head>

<div class="caption-studio-page">
	<!-- Studio Header -->
	<header class="caption-studio-header">
		<div class="header-left">
			<a href="/editor" class="nav-back-btn" title="Return to Editor">
				<ArrowLeft size={16} />
				<span>Studio Editor</span>
			</a>
			<div class="header-sep"></div>
			<Logo size="sm" showWordmark={true} />
			<span class="studio-pill">ANIMATED CAPTION DESIGN STUDIO</span>
		</div>

		<div class="header-center">
			{#if currentMedia}
				<div class="media-telemetry-chip">
					<Film size={13} class="chip-icon" />
					<span class="media-name">{currentMedia.name}</span>
					<span class="media-dur">{formatDuration(editor.duration || currentMedia.duration)}</span>
				</div>
			{/if}
		</div>

		<div class="header-right">
			<div class="sync-verified-pill">
				<ShieldCheck size={14} class="pill-icon" />
				<span>STATUS: {editor.captionStatus.toUpperCase()}</span>
			</div>

			<button type="button" class="nav-back-btn" onclick={() => editor.undo()} disabled={!editor.canUndo} title="Undo">Undo</button>
			<button type="button" class="nav-back-btn" onclick={() => editor.redo()} disabled={!editor.canRedo} title="Redo">Redo</button>
			<button type="button" class="nav-back-btn" onclick={() => editor.exportSubtitles('srt')} disabled={editor.isExportingSubtitles}>SRT</button>
			<button type="button" class="nav-back-btn" onclick={() => editor.exportSubtitles('vtt')} disabled={editor.isExportingSubtitles}>VTT</button>
			<button type="button" class="nav-back-btn" onclick={() => editor.exportSubtitles('ass')} disabled={editor.isExportingSubtitles}>ASS</button>

			<a href="/editor" class="btn-primary open-editor-btn">
				<Sparkles size={14} />
				<span>Return to Timeline</span>
			</a>
		</div>
	</header>

	<!-- Main 2-Column Split Workspace -->
	<main class="caption-workspace-grid">
		<!-- Left: Controls & Typography Inspector -->
		<aside class="controls-column" aria-label="Caption Typography Controls">
			<CaptionInspectorPanel />
		</aside>

		<!-- Right: Canvas Stage, Scrub Controls, and Subtitle Words Timeline -->
		<section class="stage-column" aria-label="Live Video Preview & Word Timeline">
			<!-- Top Preview Toolbar -->
			<div class="stage-top-toolbar">
				<div class="aspect-toggle-group">
					<button
						type="button"
						class="aspect-btn"
						class:active={editor.framing.aspectRatio === '9:16'}
						onclick={() => editor.setAspect('9:16')}
					>
						<Smartphone size={13} />
						<span>9:16 Vertical Short</span>
					</button>

					<button
						type="button"
						class="aspect-btn"
						class:active={editor.framing.aspectRatio === '16:9'}
						onclick={() => editor.setAspect('16:9')}
					>
						<Monitor size={13} />
						<span>16:9 Master View</span>
					</button>
				</div>

				<div class="speed-selector-group">
					<Gauge size={13} class="speed-icon" />
					<span class="speed-label">Speed:</span>
					{#each [0.5, 0.75, 1.0, 1.25, 1.5] as rate}
						<button
							type="button"
							class="speed-chip"
							class:active={playbackSpeed === rate}
							onclick={() => handleSpeedChange(rate)}
						>
							{rate}x
						</button>
					{/each}
				</div>
			</div>

			<!-- Center HTML5 Video Stage with Real-Time Caption Overlay -->
			<div 
				class="video-preview-stage"
				class:aspect-vertical={editor.framing.aspectRatio === '9:16'}
			>
				{#if currentMedia}
					<video
						bind:this={videoElement}
						src={currentMedia.url}
						ontimeupdate={handleTimeUpdate}
						onloadedmetadata={handleLoadedMetadata}
						muted={editor.isMuted}
						playsinline
						class="html5-stage-video"
						onclick={() => editor.togglePlay()}
					>
						<track kind="captions" />
					</video>

					<!-- Platform Safe Area Guides -->
					{#if editor.captionStyle.safeAreaGuides || editor.framing.safeZoneOverlay}
						<SafeZoneGuides captionPositionY={editor.captionStyle.positionY} />
					{/if}

					<!-- Real-Time Synchronized Dynamic Animated Caption Overlay -->
					{#if activeCaptionData}
						<AnimatedCaptionOverlay
							caption={activeCaptionData}
							style={editor.captionStyle}
							currentTime={editor.currentTime}
						/>
					{/if}
				{:else}
					<div class="empty-stage-state">
						<Type size={32} class="empty-icon" />
						<p>No video media loaded in workspace</p>
					</div>
				{/if}
			</div>

			<!-- Playback Scrubber & Deck Controls -->
			<div class="stage-controls-deck">
				<div class="scrub-row">
					<input
						type="range"
						min="0"
						max={editor.duration || 20}
						step="0.05"
						value={editor.currentTime}
						oninput={handleScrub}
						class="stage-scrubber"
						aria-label="Seek Video Timeline"
					/>
					<div class="scrub-timecodes">
						<span class="tc-current">{formatTimecode(editor.currentTime)}</span>
						<span class="tc-divider">/</span>
						<span class="tc-duration">{formatTimecode(editor.duration)}</span>
					</div>
				</div>

				<div class="deck-actions-bar">
					<div class="deck-left">
						<button
							type="button"
							class="deck-btn play-btn"
							onclick={() => editor.togglePlay()}
							title={editor.isPlaying ? 'Pause (Space)' : 'Play (Space)'}
						>
							{#if editor.isPlaying}
								<Pause size={16} />
							{:else}
								<Play size={16} class="play-offset" />
							{/if}
						</button>

						<button
							type="button"
							class="deck-btn"
							onclick={() => editor.stepFrames(-1)}
							title="Step back 1 second"
						>
							-1s
						</button>

						<button
							type="button"
							class="deck-btn"
							onclick={() => editor.stepFrames(1)}
							title="Step forward 1 second"
						>
							+1s
						</button>

						<button
							type="button"
							class="deck-btn"
							onclick={() => (editor.isMuted = !editor.isMuted)}
							title={editor.isMuted ? 'Unmute Audio' : 'Mute Audio'}
						>
							{#if editor.isMuted}
								<VolumeX size={15} class="text-alert" />
							{:else}
								<Volume2 size={15} />
							{/if}
						</button>
					</div>

					<div class="deck-right">
						<div class="active-preset-badge">
							<span class="badge-label">PRESET:</span>
							<span class="badge-val">{editor.captionStyle.animationPreset.toUpperCase()}</span>
						</div>
					</div>
				</div>
			</div>

			<!-- Subtitle Segments & Word Token Timeline Deck -->
			<div class="subtitles-segments-deck">
				<div class="deck-header">
					<span class="deck-title">TRANSCRIPT TIMESTAMPS & WORD TOKENS</span>
					<span class="deck-meta">Click any word to jump playhead</span>
				</div>

				<div class="segments-list">
					{#each editor.captionSegments as seg}
						{@const isCurrentSeg = editor.currentTime >= seg.start && editor.currentTime <= seg.end}
						<div class="segment-row" class:is-active-seg={isCurrentSeg}>
							<div class="seg-time-tag">
								{seg.start.toFixed(1)}s → {seg.end.toFixed(1)}s
							</div>

							<div class="seg-words-flow">
								{#each seg.words as w}
									{@const isCurrentWord = isCurrentSeg && editor.currentTime >= w.start && editor.currentTime <= w.end}
									<button
										type="button"
										class="word-token-chip"
										class:active={isCurrentWord}
										onclick={() => handleWordClick(w.start)}
										title="{w.word} ({w.start.toFixed(2)}s - {w.end.toFixed(2)}s)"
									>
										{w.word}
									</button>
								{/each}
							</div>
						</div>
					{/each}
				</div>
			</div>
		</section>
	</main>
</div>

<style>
	.caption-studio-page {
		min-height: 100vh;
		background: #040407;
		color: #fff;
		display: flex;
		flex-direction: column;
		position: relative;
	}

	.caption-studio-header {
		height: 52px;
		background: #08080c;
		border-bottom: 1px solid var(--border-medium);
		padding: 0 1.25rem;
		display: flex;
		align-items: center;
		justify-content: space-between;
		user-select: none;
		position: sticky;
		top: 0;
		z-index: 30;
	}

	.header-left {
		display: flex;
		align-items: center;
		gap: 0.85rem;
	}

	.nav-back-btn {
		display: inline-flex;
		align-items: center;
		gap: 0.4rem;
		color: var(--text-secondary);
		font-family: var(--font-mono);
		font-size: 0.75rem;
		font-weight: 600;
		text-decoration: none;
		padding: 5px 9px;
		border-radius: 4px;
		border: 1px solid var(--border-subtle);
		background: #0e0e16;
		transition: all 0.15s ease;
	}

	.nav-back-btn:hover {
		color: var(--color-lime);
		border-color: var(--border-active);
		background: #141420;
	}

	.header-sep {
		width: 1px;
		height: 20px;
		background: var(--border-subtle);
	}

	.studio-pill {
		font-family: var(--font-mono);
		font-size: 0.625rem;
		letter-spacing: 0.08em;
		font-weight: 700;
		color: var(--color-lime);
		background: rgba(212, 255, 0, 0.08);
		border: 1px solid rgba(212, 255, 0, 0.25);
		padding: 2px 7px;
		border-radius: 3px;
	}

	.media-telemetry-chip {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		background: #0f0f18;
		border: 1px solid var(--border-subtle);
		padding: 4px 10px;
		border-radius: 4px;
		font-family: var(--font-mono);
		font-size: 0.6875rem;
	}

	:global(.chip-icon) {
		color: var(--color-lime);
	}

	.media-name {
		color: var(--text-primary);
		max-width: 220px;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
		font-weight: 600;
	}

	.media-dur {
		color: var(--color-lime);
		font-weight: 700;
	}

	.header-right {
		display: flex;
		align-items: center;
		gap: 0.85rem;
	}

	.sync-verified-pill {
		display: flex;
		align-items: center;
		gap: 0.4rem;
		background: rgba(212, 255, 0, 0.08);
		border: 1px solid rgba(212, 255, 0, 0.25);
		color: var(--color-lime);
		padding: 5px 9px;
		border-radius: 4px;
		font-family: var(--font-mono);
		font-size: 0.625rem;
		font-weight: 700;
	}

	:global(.pill-icon) {
		color: var(--color-lime);
	}

	.open-editor-btn {
		display: inline-flex;
		align-items: center;
		gap: 0.45rem;
		background: var(--color-lime);
		color: #000;
		font-family: var(--font-mono);
		font-size: 0.6875rem;
		font-weight: 800;
		padding: 7px 14px;
		border-radius: 4px;
		text-decoration: none;
		transition: all 0.15s ease;
	}

	.open-editor-btn:hover {
		background: #bce600;
		box-shadow: 0 0 16px rgba(212, 255, 0, 0.35);
	}

	/* Workspace Grid */
	.caption-workspace-grid {
		flex: 1;
		display: grid;
		grid-template-columns: 360px 1fr;
		gap: 1.25rem;
		padding: 1.25rem;
		max-width: 1720px;
		width: 100%;
		margin: 0 auto;
		box-sizing: border-box;
	}

	@media (max-width: 1080px) {
		.caption-workspace-grid {
			grid-template-columns: 320px 1fr;
		}
	}

	@media (max-width: 900px) {
		.caption-workspace-grid {
			grid-template-columns: 1fr;
		}
		.header-center {
			display: none;
		}
	}

	/* Left Column */
	.controls-column {
		overflow-y: auto;
		max-height: calc(100vh - 76px);
		padding-right: 0.35rem;
	}

	/* Right Stage Column */
	.stage-column {
		display: flex;
		flex-direction: column;
		gap: 0.85rem;
	}

	.stage-top-toolbar {
		display: flex;
		align-items: center;
		justify-content: space-between;
		background: #09090f;
		border: 1px solid var(--border-medium);
		padding: 0.5rem 0.85rem;
		border-radius: 4px;
		flex-wrap: wrap;
		gap: 0.5rem;
	}

	.aspect-toggle-group {
		display: flex;
		gap: 0.35rem;
	}

	.aspect-btn {
		background: #11111a;
		border: 1px solid var(--border-subtle);
		color: var(--text-secondary);
		font-family: var(--font-mono);
		font-size: 0.625rem;
		font-weight: 700;
		padding: 4px 8px;
		border-radius: 3px;
		display: inline-flex;
		align-items: center;
		gap: 0.35rem;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.aspect-btn:hover {
		color: #fff;
		border-color: var(--border-medium);
	}

	.aspect-btn.active {
		color: var(--color-lime);
		background: rgba(212, 255, 0, 0.1);
		border-color: var(--color-lime);
	}

	.speed-selector-group {
		display: flex;
		align-items: center;
		gap: 0.35rem;
		font-family: var(--font-mono);
		font-size: 0.625rem;
	}

	:global(.speed-icon) {
		color: var(--text-muted);
	}

	.speed-label {
		color: var(--text-muted);
	}

	.speed-chip {
		background: #111118;
		border: 1px solid var(--border-subtle);
		color: var(--text-secondary);
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		padding: 2px 6px;
		border-radius: 2px;
		cursor: pointer;
	}

	.speed-chip.active {
		background: var(--color-lime);
		color: #000;
		font-weight: 800;
		border-color: var(--color-lime);
	}

	/* Video Stage */
	.video-preview-stage {
		width: 100%;
		height: 480px;
		background: #000;
		border: 1px solid var(--border-medium);
		border-radius: 6px;
		position: relative;
		overflow: hidden;
		display: flex;
		align-items: center;
		justify-content: center;
	}

	.video-preview-stage.aspect-vertical {
		height: 520px;
	}

	.html5-stage-video {
		width: 100%;
		height: 100%;
		object-fit: cover;
		cursor: pointer;
	}

	.video-preview-stage:not(.aspect-vertical) .html5-stage-video {
		object-fit: contain;
	}

	.empty-stage-state {
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 0.5rem;
		color: var(--text-muted);
		font-family: var(--font-mono);
		font-size: 0.75rem;
	}

	/* Controls Deck */
	.stage-controls-deck {
		background: #09090f;
		border: 1px solid var(--border-medium);
		border-radius: 4px;
		padding: 0.75rem 1rem;
		display: flex;
		flex-direction: column;
		gap: 0.65rem;
	}

	.scrub-row {
		display: flex;
		align-items: center;
		gap: 0.85rem;
	}

	.stage-scrubber {
		flex: 1;
		accent-color: var(--color-lime);
		cursor: pointer;
	}

	.scrub-timecodes {
		font-family: var(--font-mono);
		font-size: 0.6875rem;
		display: flex;
		gap: 0.25rem;
	}

	.tc-current {
		color: var(--color-lime);
		font-weight: 700;
	}

	.tc-divider {
		color: var(--text-muted);
	}

	.tc-duration {
		color: var(--text-secondary);
	}

	.deck-actions-bar {
		display: flex;
		align-items: center;
		justify-content: space-between;
	}

	.deck-left {
		display: flex;
		align-items: center;
		gap: 0.45rem;
	}

	.deck-btn {
		background: #11111a;
		border: 1px solid var(--border-subtle);
		color: #fff;
		border-radius: 4px;
		padding: 5px 9px;
		font-family: var(--font-mono);
		font-size: 0.625rem;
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

	.play-btn {
		background: var(--color-lime);
		color: #000;
		border-color: var(--color-lime);
		font-weight: 800;
	}

	.play-btn:hover {
		background: #bce600;
	}

	:global(.play-offset) {
		margin-left: 2px;
	}

	.active-preset-badge {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		display: flex;
		align-items: center;
		gap: 0.3rem;
		background: #11111a;
		border: 1px solid var(--border-subtle);
		padding: 3px 8px;
		border-radius: 3px;
	}

	.badge-label {
		color: var(--text-muted);
	}

	.badge-val {
		color: var(--color-lime);
		font-weight: 800;
	}

	/* Subtitles Deck */
	.subtitles-segments-deck {
		background: #09090f;
		border: 1px solid var(--border-medium);
		border-radius: 4px;
		padding: 0.75rem 1rem;
		display: flex;
		flex-direction: column;
		gap: 0.5rem;
	}

	.deck-header {
		display: flex;
		align-items: center;
		justify-content: space-between;
		border-bottom: 1px solid var(--border-subtle);
		padding-bottom: 0.4rem;
	}

	.deck-title {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		font-weight: 800;
		color: var(--color-lime);
		letter-spacing: 0.08em;
	}

	.deck-meta {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		color: var(--text-muted);
	}

	.segments-list {
		display: flex;
		flex-direction: column;
		gap: 0.4rem;
		max-height: 180px;
		overflow-y: auto;
	}

	.segment-row {
		display: flex;
		align-items: center;
		gap: 0.75rem;
		background: #0d0d14;
		border: 1px solid var(--border-subtle);
		padding: 4px 8px;
		border-radius: 3px;
		transition: border-color 0.15s ease;
	}

	.segment-row.is-active-seg {
		border-color: var(--color-lime);
		background: #0e1118;
	}

	.seg-time-tag {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		color: var(--text-muted);
		width: 90px;
		flex-shrink: 0;
	}

	.segment-row.is-active-seg .seg-time-tag {
		color: var(--color-lime);
		font-weight: 700;
	}

	.seg-words-flow {
		display: flex;
		align-items: center;
		gap: 0.35rem;
		flex-wrap: wrap;
	}

	.word-token-chip {
		background: #14141f;
		border: 1px solid var(--border-subtle);
		color: var(--text-secondary);
		font-family: var(--font-mono);
		font-size: 0.625rem;
		padding: 2px 5px;
		border-radius: 2px;
		cursor: pointer;
		transition: all 0.1s ease;
	}

	.word-token-chip:hover {
		color: #fff;
		border-color: var(--border-medium);
	}

	.word-token-chip.active {
		background: var(--color-lime);
		color: #000;
		font-weight: 800;
		border-color: var(--color-lime);
		transform: scale(1.08);
	}

	:global(.text-alert) {
		color: #ff5555;
	}
</style>
