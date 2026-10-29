<script lang="ts">
	import { editor } from '$lib/stores/editorStore.svelte';
	import { formatDuration, formatTimecode } from '$lib/utils/audioWaveform';
	import TimelineRuler from './TimelineRuler.svelte';
	import TimelinePlayhead from './TimelinePlayhead.svelte';
	import { 
		Play, Pause, SkipBack, SkipForward, ZoomIn, ZoomOut, 
		Maximize, Volume2, Type, Video, Film, Eye, Scissors
	} from 'lucide-svelte';

	let tracksContainer = $state<HTMLDivElement | null>(null);
	let timelineScrollLeft = $state(0);
	let containerLeft = $state(0);

	// Total width of the timeline canvas based on duration and zoom
	let timelineTotalWidth = $derived.by(() => {
		const dur = Math.max(editor.duration || 0, 30);
		return editor.timeToPixels(dur);
	});

	function handleScroll(e: Event) {
		const target = e.target as HTMLElement;
		timelineScrollLeft = target.scrollLeft;
	}

	function updateContainerBounds() {
		if (tracksContainer) {
			const rect = tracksContainer.getBoundingClientRect();
			containerLeft = rect.left;
		}
	}

	$effect(() => {
		updateContainerBounds();
		window.addEventListener('resize', updateContainerBounds);
		return () => window.removeEventListener('resize', updateContainerBounds);
	});

	// Zoom fit to container width
	function fitTimelineToWindow() {
		if (!tracksContainer || !editor.duration) return;
		const availableWidth = tracksContainer.clientWidth - 120;
		if (availableWidth > 200 && editor.duration > 0) {
			editor.timelineZoom = Math.max(12, Math.min(100, Math.floor(availableWidth / editor.duration)));
		}
	}

	// Keyboard Controls for Playback & Seeking
	function handleKeyDown(e: KeyboardEvent) {
		const target = e.target as HTMLElement;
		// Ignore if user is typing in an input or textarea
		if (target.tagName === 'INPUT' || target.tagName === 'TEXTAREA' || target.isContentEditable) {
			return;
		}

		if (e.code === 'Space') {
			e.preventDefault();
			editor.togglePlay();
		} else if (e.code === 'ArrowLeft') {
			e.preventDefault();
			// 1 frame with Shift, 1 second normally
			const delta = e.shiftKey ? -0.033 : -1.0;
			editor.stepFrames(delta);
		} else if (e.code === 'ArrowRight') {
			e.preventDefault();
			const delta = e.shiftKey ? 0.033 : 1.0;
			editor.stepFrames(delta);
		} else if (e.code === 'Home') {
			e.preventDefault();
			editor.seek(0);
		} else if (e.code === 'End') {
			e.preventDefault();
			editor.seek(editor.duration);
		} else if (e.code === 'KeyM') {
			e.preventDefault();
			editor.isMuted = !editor.isMuted;
		}
	}
</script>

<svelte:window onkeydown={handleKeyDown} />

<section class="timeline-panel" aria-label="Master Multi-Track Timeline" data-tour="timeline">
	<!-- Top Controls Toolbar -->
	<div class="timeline-toolbar">
		<!-- Transport Buttons -->
		<div class="transport-group">
			<button
				type="button"
				class="tool-btn"
				onclick={() => editor.seek(0)}
				title="Jump to Start (Home)"
				aria-label="Jump to Start"
			>
				<SkipBack size={14} />
			</button>

			<button
				type="button"
				class="play-main-btn"
				onclick={() => editor.togglePlay()}
				title={editor.isPlaying ? 'Pause (Space)' : 'Play (Space)'}
				aria-label={editor.isPlaying ? 'Pause' : 'Play'}
			>
				{#if editor.isPlaying}
					<Pause size={15} fill="var(--color-lime)" />
				{:else}
					<Play size={15} fill="var(--color-lime)" />
				{/if}
			</button>

			<button
				type="button"
				class="tool-btn"
				onclick={() => editor.seek(editor.duration)}
				title="Jump to End (End)"
				aria-label="Jump to End"
			>
				<SkipForward size={14} />
			</button>

			<!-- Step 1s backwards / forwards -->
			<button
				type="button"
				class="step-btn"
				onclick={() => editor.stepFrames(-1)}
				title="Step -1s (Left Arrow)"
			>
				-1s
			</button>
			<button
				type="button"
				class="step-btn"
				onclick={() => editor.stepFrames(1)}
				title="Step +1s (Right Arrow)"
			>
				+1s
			</button>
		</div>

		<!-- Timecode Readout -->
		<div class="time-readout-strip">
			<span class="active-tc">{formatTimecode(editor.currentTime, 30)}</span>
			<span class="sep">/</span>
			<span class="total-tc">{formatTimecode(editor.duration, 30)}</span>
		</div>

		<!-- Zoom & Viewport Sizing Controls -->
		<div class="zoom-controls">
			<button
				type="button"
				class="tool-btn"
				onclick={() => (editor.timelineZoom = Math.max(12, editor.timelineZoom - 8))}
				title="Zoom Out Timeline"
				aria-label="Zoom Out"
			>
				<ZoomOut size={14} />
			</button>

			<input
				type="range"
				min="12"
				max="100"
				step="2"
				bind:value={editor.timelineZoom}
				class="zoom-range"
				aria-label="Timeline Zoom Level"
			/>

			<button
				type="button"
				class="tool-btn"
				onclick={() => (editor.timelineZoom = Math.min(100, editor.timelineZoom + 8))}
				title="Zoom In Timeline"
				aria-label="Zoom In"
			>
				<ZoomIn size={14} />
			</button>

			<button
				type="button"
				class="fit-window-btn"
				onclick={fitTimelineToWindow}
				title="Fit Entire Timeline to Window"
			>
				FIT
			</button>
		</div>
	</div>

	<!-- Tracks Section Split Layout -->
	<div class="tracks-layout">
		<!-- Left Track Headers (Stationary) -->
		<div class="track-headers-column">
			<!-- Ruler Spacer -->
			<div class="header-ruler-spacer">
				<span class="mono-label">TRACKS</span>
			</div>

			<!-- Track V1 Header -->
			<div class="track-header-cell">
				<div class="th-left">
					<Video size={13} class="th-icon" />
					<span class="th-title">V1 VIDEO</span>
				</div>
				<span class="th-tag">MASTER</span>
			</div>

			<!-- Track A1 Header -->
			<div class="track-header-cell">
				<div class="th-left">
					<Volume2 size={13} class="th-icon" />
					<span class="th-title">A1 AUDIO</span>
				</div>
				<span class="th-tag">WAVE</span>
			</div>

			<!-- Track CC Header -->
			<div class="track-header-cell">
				<div class="th-left">
					<Type size={13} class="th-icon" />
					<span class="th-title">CC KINETIC</span>
				</div>
				<span class="th-tag accent">SUBTITLES</span>
			</div>
		</div>

		<!-- Right Tracks Area (Horizontally Scrollable) -->
		<div
			class="tracks-scroll-viewport"
			bind:this={tracksContainer}
			onscroll={handleScroll}
		>
			<div class="tracks-stage-canvas" style="width: {Math.max(timelineTotalWidth + 200, 1400)}px;">
				<!-- Time Ruler Track -->
				<TimelineRuler totalWidth={timelineTotalWidth} />

				<!-- Track V1: Video Clip Blocks -->
				<div class="track-lane lane-video">
					{#if editor.currentClip}
						<div
							class="video-clip-block"
							style="
								left: 0px;
								width: {editor.timeToPixels(editor.duration)}px;
							"
						>
							<div class="clip-block-header">
								<Film size={12} />
								<span class="clip-name">{editor.currentClip.name}</span>
								<span class="clip-dur">{formatDuration(editor.duration)}</span>
							</div>

							<!-- Visual simulated film keyframe strip -->
							<div class="clip-thumbnails-strip">
								{#each Array(Math.min(12, Math.max(3, Math.floor(editor.duration / 3)))) as _, k}
									<div class="thumb-frame">
										<span class="thumb-tc">{k * 3}s</span>
									</div>
								{/each}
							</div>
						</div>
					{:else}
						<div class="empty-track-placeholder">
							<span>NO VIDEO MEDIA IMPORTED — DROP A FILE OR SELECT A SAMPLE FROM MEDIA BIN</span>
						</div>
					{/if}
				</div>

				<!-- Track A1: Real Audio Waveform Visualization -->
				<div class="track-lane lane-audio">
					{#if editor.currentClip}
						{#if editor.currentClip.waveformState === 'ready' && editor.currentClip.waveform}
							<!-- Real Web Audio Decoded Waveform Bars -->
							<div
								class="real-waveform-wrapper"
								style="width: {editor.timeToPixels(editor.duration)}px;"
							>
								{#each editor.currentClip.waveform as peak, pIdx}
									<div
										class="waveform-sample-bar"
										style="height: {peak}%;"
										title="Decoded peak amplitude: {peak}%"
									></div>
								{/each}
							</div>
						{:else if editor.currentClip.waveformState === 'extracting'}
							<div class="waveform-status-box extracting">
								<span class="pulse-ring"></span>
								<span>DECODING WEB AUDIO SAMPLES FROM MEDIA BUFFER...</span>
							</div>
						{:else}
							<div class="waveform-status-box unavailable">
								<span>[ NO AUDIBLE PCM AUDIO TRACK DETECTED IN THIS CONTAINER ]</span>
							</div>
						{/if}
					{:else}
						<div class="empty-track-placeholder">
							<span>AWAITING AUDIO STREAM</span>
						</div>
					{/if}
				</div>

				<!-- Track CC: Caption Subtitle Blocks -->
				<div class="track-lane lane-captions">
					{#each editor.captionSegments as segment}
						{@const segX = editor.timeToPixels(segment.start)}
						{@const segWidth = editor.timeToPixels(segment.end - segment.start)}
						{@const isSelected = editor.selectedSegmentId === segment.id}
						<!-- svelte-ignore a11y_click_events_have_key_events -->
						<!-- svelte-ignore a11y_no_static_element_interactions -->
						<div
							class="caption-segment-block"
							class:selected={isSelected}
							style="left: {segX}px; width: {Math.max(segWidth, 40)}px;"
							onclick={() => {
								editor.selectedSegmentId = segment.id;
								editor.seek(segment.start);
								editor.setTool('captions');
							}}
							title="{segment.text} ({formatDuration(segment.start)} - {formatDuration(segment.end)})"
						>
							<div class="cap-handle left"></div>
							<div class="cap-content">
								<span class="cap-text">{segment.text}</span>
							</div>
							<div class="cap-handle right"></div>
						</div>
					{/each}
				</div>

				<!-- Draggable Playhead Component -->
				<TimelinePlayhead
					timelineScrollLeft={timelineScrollLeft}
					containerLeft={containerLeft}
				/>
			</div>
		</div>
	</div>
</section>

<style>
	.timeline-panel {
		height: 230px;
		background: #060609;
		border-top: 1px solid var(--border-medium);
		display: flex;
		flex-direction: column;
		user-select: none;
		position: relative;
		z-index: 10;
	}

	/* Top Toolbar */
	.timeline-toolbar {
		height: 38px;
		background: #0b0b10;
		border-bottom: 1px solid var(--border-subtle);
		display: flex;
		align-items: center;
		justify-content: space-between;
		padding: 0 1rem;
	}

	.transport-group {
		display: flex;
		align-items: center;
		gap: 0.35rem;
	}

	.tool-btn {
		width: 28px;
		height: 28px;
		background: #12121a;
		border: 1px solid var(--border-subtle);
		color: var(--text-secondary);
		border-radius: var(--radius-xs);
		display: flex;
		align-items: center;
		justify-content: center;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.tool-btn:hover {
		border-color: var(--border-medium);
		color: var(--text-primary);
	}

	.play-main-btn {
		width: 32px;
		height: 32px;
		background: #171722;
		border: 1px solid var(--color-lime-border);
		color: var(--color-lime);
		border-radius: var(--radius-xs);
		display: flex;
		align-items: center;
		justify-content: center;
		cursor: pointer;
		box-shadow: 0 0 10px var(--color-lime-dim);
	}

	.step-btn {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		background: #111118;
		border: 1px solid var(--border-subtle);
		color: var(--text-muted);
		padding: 4px 6px;
		border-radius: var(--radius-xs);
		cursor: pointer;
	}

	.step-btn:hover {
		color: var(--text-primary);
		border-color: var(--border-medium);
	}

	.time-readout-strip {
		display: flex;
		align-items: baseline;
		gap: 0.35rem;
		font-family: var(--font-mono);
		font-size: 0.8125rem;
	}

	.active-tc {
		color: var(--color-lime);
		font-weight: 700;
	}

	.sep, .total-tc {
		color: var(--text-dim);
	}

	.zoom-controls {
		display: flex;
		align-items: center;
		gap: 0.4rem;
	}

	.zoom-range {
		width: 70px;
		height: 3px;
		accent-color: var(--color-lime);
		cursor: pointer;
	}

	.fit-window-btn {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		font-weight: 700;
		background: #14141d;
		border: 1px solid var(--border-subtle);
		color: var(--text-secondary);
		padding: 3px 6px;
		border-radius: var(--radius-xs);
		cursor: pointer;
	}

	.fit-window-btn:hover {
		border-color: var(--color-lime);
		color: var(--color-lime);
	}

	/* Tracks Layout */
	.tracks-layout {
		flex: 1;
		display: flex;
		overflow: hidden;
		position: relative;
	}

	/* Left Stationary Track Headers */
	.track-headers-column {
		width: 120px;
		background: #09090e;
		border-right: 1px solid var(--border-medium);
		display: flex;
		flex-direction: column;
		flex-shrink: 0;
		z-index: 20;
	}

	.header-ruler-spacer {
		height: 24px;
		background: #07070a;
		border-bottom: 1px solid var(--border-subtle);
		display: flex;
		align-items: center;
		padding: 0 0.5rem;
	}

	.mono-label {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		color: var(--text-dim);
	}

	.track-header-cell {
		height: 52px;
		border-bottom: 1px solid var(--border-subtle);
		padding: 0 0.5rem;
		display: flex;
		align-items: center;
		justify-content: space-between;
		background: #0c0c12;
	}

	.th-left {
		display: flex;
		align-items: center;
		gap: 0.35rem;
	}

	:global(.th-icon) {
		color: var(--text-muted);
	}

	.th-title {
		font-family: var(--font-mono);
		font-size: 0.625rem;
		font-weight: 700;
		color: var(--text-secondary);
	}

	.th-tag {
		font-family: var(--font-mono);
		font-size: 0.45rem;
		background: rgba(255, 255, 255, 0.04);
		color: var(--text-dim);
		padding: 1px 4px;
		border-radius: 1px;
	}

	.th-tag.accent {
		background: var(--color-lime-dim);
		color: var(--color-lime);
	}

	/* Right Scrollable Viewport */
	.tracks-scroll-viewport {
		flex: 1;
		overflow-x: auto;
		overflow-y: hidden;
		background: #040407;
		position: relative;
	}

	.tracks-stage-canvas {
		position: relative;
		min-height: 100%;
	}

	.track-lane {
		height: 52px;
		border-bottom: 1px solid rgba(255, 255, 255, 0.04);
		position: relative;
		background: rgba(255, 255, 255, 0.01);
		display: flex;
		align-items: center;
	}

	.lane-video {
		background: rgba(14, 14, 20, 0.6);
	}

	.lane-audio {
		background: rgba(8, 8, 12, 0.9);
	}

	.lane-captions {
		background: rgba(12, 12, 18, 0.6);
	}

	/* Video Clip Block */
	.video-clip-block {
		position: absolute;
		top: 4px;
		bottom: 4px;
		background: #181824;
		border: 1px solid #333345;
		border-radius: var(--radius-xs);
		overflow: hidden;
		display: flex;
		flex-direction: column;
	}

	.clip-block-header {
		height: 18px;
		background: #202030;
		padding: 0 0.4rem;
		display: flex;
		align-items: center;
		gap: 0.35rem;
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		color: var(--text-secondary);
		border-bottom: 1px solid rgba(255, 255, 255, 0.05);
	}

	.clip-name {
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
		flex: 1;
	}

	.clip-dur {
		color: var(--text-dim);
	}

	.clip-thumbnails-strip {
		flex: 1;
		display: flex;
		gap: 2px;
		padding: 2px;
		background: #0d0d14;
	}

	.thumb-frame {
		flex: 1;
		min-width: 38px;
		height: 100%;
		background: #12121a;
		border: 1px solid rgba(255, 255, 255, 0.04);
		border-radius: 1px;
		display: flex;
		align-items: flex-end;
		padding: 2px;
	}

	.thumb-tc {
		font-family: var(--font-mono);
		font-size: 0.45rem;
		color: var(--text-dim);
	}

	/* Real Audio Waveform Visualization */
	.real-waveform-wrapper {
		height: 40px;
		display: flex;
		align-items: center;
		gap: 1.5px;
		padding: 0 4px;
	}

	.waveform-sample-bar {
		flex: 1;
		background: #00F0FF;
		opacity: 0.75;
		border-radius: 1px;
		min-height: 2px;
		transition: height 0.1s ease;
	}

	.waveform-status-box {
		padding-left: 1rem;
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		display: flex;
		align-items: center;
		gap: 0.5rem;
	}

	.waveform-status-box.extracting {
		color: var(--color-lime);
	}

	.pulse-ring {
		width: 6px;
		height: 6px;
		border-radius: 50%;
		background: var(--color-lime);
		box-shadow: 0 0 6px var(--color-lime);
	}

	.waveform-status-box.unavailable {
		color: var(--text-dim);
	}

	/* Caption Track Segments */
	.caption-segment-block {
		position: absolute;
		top: 6px;
		bottom: 6px;
		background: #182210;
		border: 1px solid rgba(212, 255, 0, 0.4);
		border-radius: var(--radius-xs);
		display: flex;
		align-items: center;
		cursor: pointer;
		overflow: hidden;
		transition: all 0.15s ease;
	}

	.caption-segment-block:hover {
		border-color: var(--color-lime);
		background: #213014;
	}

	.caption-segment-block.selected {
		border-color: var(--color-lime);
		background: rgba(212, 255, 0, 0.22);
		box-shadow: 0 0 10px var(--color-lime-dim);
	}

	.cap-content {
		padding: 0 6px;
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
		flex: 1;
	}

	.cap-text {
		font-family: var(--font-mono);
		font-size: 0.625rem;
		color: var(--color-lime);
		font-weight: 600;
	}

	.cap-handle {
		width: 4px;
		height: 100%;
		background: rgba(212, 255, 0, 0.5);
	}

	.empty-track-placeholder {
		padding-left: 1rem;
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		color: var(--text-dim);
		letter-spacing: 0.05em;
	}
</style>
