<script lang="ts">
	import { onDestroy } from 'svelte';
	import { editor } from '$lib/stores/editorStore.svelte';
	import { formatTimecode } from '$lib/utils/audioWaveform';
	import { calculateFfmpegFraming } from '$lib/utils/ffmpegFraming';
	import type { AspectRatioType } from '$lib/types/editor';
	import {
		Play, Pause, Volume2, Volume1, VolumeX, Maximize2, Minimize2,
		UploadCloud, Film, Sparkles, RefreshCw, Grid, Shield,
		ZoomIn, ZoomOut, RotateCcw, AlertTriangle, Check, Move,
		SkipBack, SkipForward, ChevronDown
	} from 'lucide-svelte';
	import AnimatedCaptionOverlay from '$lib/components/captions/AnimatedCaptionOverlay.svelte';
	import SafeZoneGuides from '$lib/components/captions/SafeZoneGuides.svelte';

	let videoElement = $state<HTMLVideoElement | null>(null);
	let previewWrapper = $state<HTMLDivElement | null>(null);
	let stageFrameElement = $state<HTMLDivElement | null>(null);
	let scrubberElement = $state<HTMLDivElement | null>(null);

	// Internal player & viewport states
	let isBuffering = $state(false);
	let isLoading = $state(false);
	let hasError = $state(false);
	let errorMessage = $state('');
	let isHoveringStage = $state(false);
	let isScrubbing = $state(false);
	let hoverScrubTime = $state<number | null>(null);
	let hoverScrubX = $state<number>(0);
	let isDragOverFile = $state(false);
	let showFfmpegDetail = $state(false);

	// Interactive 2D Framing (Pan X & Pan Y)
	let isDraggingPan = $state(false);
	let dragStartX = $state(0);
	let dragStartY = $state(0);
	let initialPanX = $state(0);
	let initialPanY = $state(0);

	// Derived FFmpeg Framing Matrix
	const ffmpegMatrix = $derived.by(() => {
		return calculateFfmpegFraming(editor.currentClip, editor.framing);
	});

	// Synchronize store isPlaying with video element
	$effect(() => {
		if (!videoElement) return;
		if (editor.isPlaying && videoElement.paused) {
			videoElement.play().catch((err) => {
				console.warn('Playback request prevented or waiting for user interaction:', err);
				editor.isPlaying = false;
			});
		} else if (!editor.isPlaying && !videoElement.paused) {
			videoElement.pause();
		}
	});

	// Synchronize store currentTime seek using active source time
	$effect(() => {
		if (!videoElement) return;
		const targetTime = editor.activeSourceTime;
		const tolerance = editor.isPlaying ? 0.25 : 0.005;
		if (Math.abs(videoElement.currentTime - targetTime) > tolerance) {
			videoElement.currentTime = targetTime;
		}
	});

	// Synchronize store audio settings & playback speed with track mute
	$effect(() => {
		if (!videoElement) return;
		videoElement.volume = Math.max(0, Math.min(1, editor.volume));
		videoElement.muted = editor.isAudioMuted;
		videoElement.playbackRate = editor.playbackRate;
	});

	// Video element event listeners
	function handleLoadedMetadata() {
		if (!videoElement) return;
		isLoading = false;
		hasError = false;
		if (videoElement.duration && !isNaN(videoElement.duration)) {
			editor.duration = videoElement.duration;
		}
		if (videoElement.videoWidth && videoElement.videoHeight && editor.currentClip) {
			editor.currentClip.width = videoElement.videoWidth;
			editor.currentClip.height = videoElement.videoHeight;
		}
	}

	function handleTimeUpdate() {
		if (!videoElement || isScrubbing) return;
		const activeClip = editor.activeVideoClip;
		if (activeClip) {
			const sourceOffset = videoElement.currentTime - activeClip.sourceStart;
			editor.currentTime = activeClip.timelineStart + sourceOffset;
			if (videoElement.currentTime >= activeClip.sourceEnd) {
				const nextClip = editor.timelineClips.find(
					(c) => c.trackId === 'v1' && c.timelineStart >= activeClip.timelineEnd
				);
				if (nextClip) {
					editor.seek(nextClip.timelineStart);
				} else {
					editor.isPlaying = false;
				}
			}
		} else {
			editor.currentTime = videoElement.currentTime;
		}
	}

	function handleWaiting() {
		isBuffering = true;
	}

	function handlePlaying() {
		isBuffering = false;
		isLoading = false;
		hasError = false;
	}

	function handleCanPlay() {
		isBuffering = false;
		isLoading = false;
	}

	function handleVideoError() {
		isBuffering = false;
		isLoading = false;
		hasError = true;
		if (videoElement?.error) {
			const code = videoElement.error.code;
			switch (code) {
				case 1:
					errorMessage = 'Video loading aborted by user.';
					break;
				case 2:
					errorMessage = 'Network error while loading video stream.';
					break;
				case 3:
					errorMessage = 'Video decode failed. The media may be corrupted.';
					break;
				case 4:
					errorMessage = 'Format or codec not supported in this browser.';
					break;
				default:
					errorMessage = 'Unknown media error encountered.';
			}
		} else {
			errorMessage = 'Unable to decode active video source.';
		}
	}

	function handleEnded() {
		editor.isPlaying = false;
	}

	// Fullscreen API Handling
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

	function handleFullscreenChange() {
		editor.isFullscreen = !!document.fullscreenElement;
	}

	// Interactive 2D Panning (Draggable framing controls)
	function startStagePan(e: MouseEvent) {
		// Only initiate drag on primary click
		if (e.button !== 0 || !stageFrameElement) return;
		isDraggingPan = true;
		dragStartX = e.clientX;
		dragStartY = e.clientY;
		initialPanX = editor.framing.panX;
		initialPanY = editor.framing.panY;

		window.addEventListener('mousemove', onStagePanMove);
		window.addEventListener('mouseup', stopStagePan);
	}

	function onStagePanMove(e: MouseEvent) {
		if (!isDraggingPan || !stageFrameElement) return;
		const rect = stageFrameElement.getBoundingClientRect();
		// Compute normalized delta relative to stage frame dimensions
		const deltaX = ((e.clientX - dragStartX) / rect.width) * 100;
		const deltaY = ((e.clientY - dragStartY) / rect.height) * 100;

		// Update both Pan X and Pan Y, clamped to valid -50% to +50% range
		editor.framing.panX = Math.max(-50, Math.min(50, initialPanX + deltaX));
		editor.framing.panY = Math.max(-50, Math.min(50, initialPanY + deltaY));
	}

	function stopStagePan() {
		if (!isDraggingPan) return;
		isDraggingPan = false;
		window.removeEventListener('mousemove', onStagePanMove);
		window.removeEventListener('mouseup', stopStagePan);
	}

	// Wheel Zoom support on preview stage (Ctrl/Alt + Wheel or smooth wheel)
	function handleStageWheel(e: WheelEvent) {
		e.preventDefault();
		const zoomDelta = e.deltaY < 0 ? 0.05 : -0.05;
		editor.adjustZoom(zoomDelta);
	}

	// Scrubber timeline interactions
	function startScrub(e: MouseEvent) {
		if (!scrubberElement || !editor.duration) return;
		isScrubbing = true;
		updateScrubPosition(e);
		window.addEventListener('mousemove', onScrubMove);
		window.addEventListener('mouseup', stopScrub);
	}

	function updateScrubPosition(e: MouseEvent) {
		if (!scrubberElement || !editor.duration) return;
		const rect = scrubberElement.getBoundingClientRect();
		const ratio = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
		const targetTime = ratio * editor.duration;
		editor.seek(targetTime);
		if (videoElement) {
			videoElement.currentTime = targetTime;
		}
	}

	function onScrubMove(e: MouseEvent) {
		if (!isScrubbing) return;
		updateScrubPosition(e);
	}

	function stopScrub() {
		if (!isScrubbing) return;
		isScrubbing = false;
		window.removeEventListener('mousemove', onScrubMove);
		window.removeEventListener('mouseup', stopScrub);
	}

	function handleScrubberMouseMove(e: MouseEvent) {
		if (!scrubberElement || !editor.duration) return;
		const rect = scrubberElement.getBoundingClientRect();
		const ratio = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
		hoverScrubTime = ratio * editor.duration;
		hoverScrubX = e.clientX - rect.left;
	}

	function handleScrubberMouseLeave() {
		hoverScrubTime = null;
	}

	// Local file import and dropzone
	function handleFileInput(e: Event) {
		const target = e.target as HTMLInputElement;
		if (target.files && target.files[0]) {
			isLoading = true;
			hasError = false;
			editor.importLocalFile(target.files[0]);
		}
	}

	function handleFileDrop(e: DragEvent) {
		e.preventDefault();
		isDragOverFile = false;
		if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0]) {
			const file = e.dataTransfer.files[0];
			if (file.type.startsWith('video/')) {
				isLoading = true;
				hasError = false;
				editor.importLocalFile(file);
			}
		}
	}

	function handleDragOver(e: DragEvent) {
		e.preventDefault();
		isDragOverFile = true;
	}

	function handleDragLeave(e: DragEvent) {
		e.preventDefault();
		isDragOverFile = false;
	}

	// Cleanup video resources on destroy
	onDestroy(() => {
		if (typeof window !== 'undefined') {
			window.removeEventListener('mousemove', onStagePanMove);
			window.removeEventListener('mouseup', stopStagePan);
			window.removeEventListener('mousemove', onScrubMove);
			window.removeEventListener('mouseup', stopScrub);
		}
		if (videoElement) {
			videoElement.pause();
			videoElement.removeAttribute('src');
			videoElement.load();
		}
	});
</script>

<svelte:document onfullscreenchange={handleFullscreenChange} />

<div
	class="preview-viewport {isDragOverFile ? 'drag-over' : ''}"
	bind:this={previewWrapper}
	ondragover={handleDragOver}
	ondragleave={handleDragLeave}
	ondrop={handleFileDrop}
	role="region"
	aria-label="FRAMORA Video Preview Workstation"
	data-tour="video-preview"
>
	{#if editor.currentClip}
		<!-- Top Aperture HUD: Aspect Ratio Selector & Fast Framing Tools -->
		<div class="aperture-hud-header">
			<div class="hud-aspect-group" role="group" aria-label="Target Aspect Ratio">
				{#each (['9:16', '16:9', '1:1', '4:5'] as AspectRatioType[]) as ratio}
					<button
						type="button"
						class="aspect-chip"
						class:active={editor.framing.aspectRatio === ratio}
						onclick={() => editor.setAspect(ratio)}
						title="Set Aspect Ratio to {ratio}"
					>
						<span>{ratio}</span>
					</button>
				{/each}
			</div>

			<div class="hud-framing-tools">
				<!-- Safe Zone Guides Toggle -->
				<button
					type="button"
					class="tool-chip"
					class:active={editor.framing.safeZoneOverlay}
					onclick={() => editor.toggleSafeZones()}
					title="Toggle Platform Safe Area Guides"
				>
					<Shield size={13} />
					<span class="tool-label">SAFE ZONES</span>
				</button>

				<!-- 3x3 Composition Grid Toggle -->
				<button
					type="button"
					class="tool-chip"
					class:active={editor.framing.showGrid}
					onclick={() => editor.toggleGrid()}
					title="Toggle Rule-of-Thirds 3x3 Composition Grid"
				>
					<Grid size={13} />
					<span class="tool-label">GRID</span>
				</button>

				<!-- Reset Framing Position & Zoom -->
				<button
					type="button"
					class="tool-chip"
					onclick={() => editor.resetFraming()}
					title="Reset Pan & Zoom to Default Center (0,0, 1.0x)"
				>
					<RotateCcw size={12} />
					<span class="tool-label">RESET</span>
				</button>

				<!-- FFmpeg Pipeline Alignment Pill -->
				<button
					type="button"
					class="tool-chip ffmpeg-chip"
					class:active={showFfmpegDetail}
					onclick={() => (showFfmpegDetail = !showFfmpegDetail)}
					title="View FFmpeg Production Filter Matrix"
				>
					<span class="matrix-dot"></span>
					<span class="matrix-text">FFMPEG: {ffmpegMatrix.cropWidth}×{ffmpegMatrix.cropHeight}</span>
					<ChevronDown size={11} class="chevron {showFfmpegDetail ? 'rotated' : ''}" />
				</button>
			</div>
		</div>

		<!-- Collapsible FFmpeg Alignment Matrix Drawer -->
		{#if showFfmpegDetail}
			<div class="ffmpeg-matrix-drawer" role="region" aria-label="FFmpeg Matrix Telemetry">
				<div class="matrix-row">
					<span class="matrix-label">FFMPEG FILTER CHAIN:</span>
					<code class="matrix-code">{ffmpegMatrix.ffmpegFilterString}</code>
				</div>
				<div class="matrix-grid">
					<span>SRC: {ffmpegMatrix.sourceWidth}×{ffmpegMatrix.sourceHeight}</span>
					<span>CROP OFFSET: X:{ffmpegMatrix.cropX}px Y:{ffmpegMatrix.cropY}px</span>
					<span>SCALE: {ffmpegMatrix.scale.toFixed(2)}x</span>
					<span>TARGET: {ffmpegMatrix.exportResolution}</span>
				</div>
			</div>
		{/if}

		<!-- Center Stage Area -->
		<div
			class="stage-container"
			onmouseenter={() => (isHoveringStage = true)}
			onmouseleave={() => (isHoveringStage = false)}
			role="presentation"
		>
			<!-- Dynamic Aspect-Ratio Video Frame -->
			<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
			<div
				class="video-stage-frame aspect-{editor.framing.aspectRatio.replace(':', '-')} {isDraggingPan ? 'dragging' : ''}"
				bind:this={stageFrameElement}
				onmousedown={startStagePan}
				onwheel={handleStageWheel}
				role="region"
				aria-label="Interactive Video Frame Viewport"
			>
				<!-- Real HTML5 Video Player -->
				<video
					bind:this={videoElement}
					src={editor.currentClip.url}
					class="html5-video-player"
					playsinline
					onloadedmetadata={handleLoadedMetadata}
					ontimeupdate={handleTimeUpdate}
					onwaiting={handleWaiting}
					onplaying={handlePlaying}
					oncanplay={handleCanPlay}
					onerror={handleVideoError}
					onended={handleEnded}
					onclick={() => editor.togglePlay()}
					style="
						transform: scale({editor.framing.scale}) translate({editor.framing.panX}%, {editor.framing.panY}%);
						object-fit: {editor.framing.aspectRatio === '16:9' ? 'contain' : 'cover'};
					"
				>
					<track kind="captions" />
				</video>

				<!-- Composition Rule-of-Thirds Grid Overlay -->
				{#if editor.framing.showGrid}
					<div class="composition-grid-overlay" aria-hidden="true">
						<div class="grid-line vertical line-v1"></div>
						<div class="grid-line vertical line-v2"></div>
						<div class="grid-line horizontal line-h1"></div>
						<div class="grid-line horizontal line-h2"></div>
						<div class="center-crosshair"></div>
					</div>
				{/if}

				<!-- Platform Safe Zone Guides Overlay -->
				{#if editor.framing.safeZoneOverlay || editor.captionStyle.safeAreaGuides}
					<SafeZoneGuides captionPositionY={editor.captionStyle.positionY} />
				{/if}

				<!-- Synchronized Real-Time Dynamic Animated Caption Overlay -->
				{#if editor.activeCaption}
					<AnimatedCaptionOverlay
						caption={editor.activeCaption}
						style={editor.captionStyle}
						currentTime={editor.currentTime}
					/>
				{/if}

				<!-- Precision Corner Bracket Crop Guides -->
				<div class="bracket-guide corner-tl"></div>
				<div class="bracket-guide corner-tr"></div>
				<div class="bracket-guide corner-bl"></div>
				<div class="bracket-guide corner-br"></div>

				<!-- Live Drag-and-Pan Coordinates HUD Overlay -->
				{#if isDraggingPan}
					<div class="pan-telemetry-hud" aria-live="assertive">
						<div class="telemetry-pill">
							<Move size={12} class="pulse-lime" />
							<span>PAN X: {editor.framing.panX > 0 ? '+' : ''}{editor.framing.panX.toFixed(1)}%</span>
							<span class="sep">•</span>
							<span>PAN Y: {editor.framing.panY > 0 ? '+' : ''}{editor.framing.panY.toFixed(1)}%</span>
							<span class="sep">•</span>
							<span>ZOOM: {editor.framing.scale.toFixed(2)}x</span>
						</div>
					</div>
				{/if}

				<!-- Buffering Indicator Overlay -->
				{#if isBuffering}
					<div class="buffering-overlay" aria-label="Buffering Media Stream">
						<div class="buffering-spinner"></div>
						<span class="buffering-text">BUFFERING HIGH-BITRATE STREAM...</span>
					</div>
				{/if}

				<!-- Loading State Spinner -->
				{#if isLoading}
					<div class="loading-overlay" aria-label="Loading Media Source">
						<RefreshCw size={28} class="spin-slow lime-icon" />
						<span class="loading-text">LOADING VIDEO MASTER...</span>
					</div>
				{/if}

				<!-- Play Prompt Glass Button when Paused -->
				{#if !editor.isPlaying && !isLoading && !hasError}
					<button
						type="button"
						class="center-play-button"
						onclick={() => editor.togglePlay()}
						aria-label="Play video"
					>
						<div class="play-icon-disc">
							<Play size={24} fill="var(--color-lime)" />
						</div>
						<span class="play-label">CLICK TO PLAY</span>
					</button>
				{/if}

				<!-- Video Error State -->
				{#if hasError}
					<div class="video-error-card" role="alert">
						<AlertTriangle size={32} class="error-alert-icon" />
						<h4 class="error-title">PLAYBACK STREAM ERROR</h4>
						<p class="error-description">{errorMessage}</p>
						<div class="error-actions">
							<button
								type="button"
								class="btn-primary error-retry-btn"
								onclick={() => {
									hasError = false;
									errorMessage = '';
									isLoading = true;
									if (videoElement) {
										videoElement.load();
									}
								}}
							>
								<RefreshCw size={14} />
								<span>Retry Playback</span>
							</button>
							<button
								type="button"
								class="btn-outline error-sample-btn"
								onclick={() => {
									hasError = false;
									errorMessage = '';
									isLoading = false;
									editor.loadClip(editor.libraryClips[0]);
								}}
							>
								<Sparkles size={14} />
								<span>Load Sample Master</span>
							</button>
						</div>
					</div>
				{/if}
			</div>
		</div>

		<!-- Viewport Bottom HUD Control Bar -->
		<div class="viewport-hud-bar">
			<!-- Integrated Seek Bar / Scrubber -->
			<!-- svelte-ignore a11y_no_static_element_interactions -->
			<div
				class="preview-scrubber"
				bind:this={scrubberElement}
				onmousedown={startScrub}
				onmousemove={handleScrubberMouseMove}
				onmouseleave={handleScrubberMouseLeave}
				onkeydown={(e) => {
					if (e.key === 'ArrowLeft') {
						editor.stepFrames(-1);
					} else if (e.key === 'ArrowRight') {
						editor.stepFrames(1);
					}
				}}
				tabindex={0}
				role="slider"
				aria-label="Video Playhead Scrubber"
				aria-valuemin={0}
				aria-valuemax={editor.duration}
				aria-valuenow={editor.currentTime}
			>
				<div class="scrubber-track-bg"></div>
				<div
					class="scrubber-played-bar"
					style="width: {editor.duration > 0 ? (editor.currentTime / editor.duration) * 100 : 0}%;"
				></div>
				<div
					class="scrubber-playhead-thumb"
					style="left: {editor.duration > 0 ? (editor.currentTime / editor.duration) * 100 : 0}%;"
				></div>

				<!-- Hover time preview indicator -->
				{#if hoverScrubTime !== null}
					<div
						class="scrubber-hover-pill"
						style="left: {hoverScrubX}px;"
					>
						{formatTimecode(hoverScrubTime, editor.currentClip.fps)}
					</div>
				{/if}
			</div>

			<!-- Controls Row -->
			<div class="hud-controls-row">
				<!-- Left: Transport Controls & Timecode -->
				<div class="hud-left">
					<button
						type="button"
						class="hud-btn"
						onclick={() => editor.stepFrames(-1)}
						title="Step Back 1 Second (J)"
						aria-label="Step Back 1 Second"
					>
						<SkipBack size={13} />
					</button>

					<button
						type="button"
						class="hud-btn play-pause-btn"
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
						class="hud-btn"
						onclick={() => editor.stepFrames(1)}
						title="Step Forward 1 Second (L)"
						aria-label="Step Forward 1 Second"
					>
						<SkipForward size={13} />
					</button>

					<div class="hud-timecode">
						<span class="tc-now">{formatTimecode(editor.currentTime, editor.currentClip.fps)}</span>
						<span class="tc-sep">/</span>
						<span class="tc-total">{formatTimecode(editor.duration, editor.currentClip.fps)}</span>
						<span class="hud-quality-pill" title="Active Preview Quality Preset">{editor.previewQuality.toUpperCase()}</span>
					</div>
				</div>

				<!-- Center: Interactive Zoom / Framing Quick Slider -->
				<div class="hud-center">
					<div class="zoom-controls-cluster">
						<button
							type="button"
							class="zoom-btn"
							onclick={() => editor.adjustZoom(-0.1)}
							title="Zoom Out (-)"
							aria-label="Zoom Out"
						>
							<ZoomOut size={13} />
						</button>
						<input
							type="range"
							min="1.0"
							max="3.0"
							step="0.05"
							bind:value={editor.framing.scale}
							class="zoom-range"
							aria-label="Interactive Framing Zoom"
						/>
						<button
							type="button"
							class="zoom-btn"
							onclick={() => editor.adjustZoom(0.1)}
							title="Zoom In (+)"
							aria-label="Zoom In"
						>
							<ZoomIn size={13} />
						</button>
						<span class="zoom-value-tag">{editor.framing.scale.toFixed(2)}x</span>
					</div>
				</div>

				<!-- Right: Volume, Speed & Fullscreen -->
				<div class="hud-right">
					<!-- Audio Volume Control -->
					<div class="volume-slider-group">
						<button
							type="button"
							class="hud-icon-btn"
							onclick={() => editor.toggleMute()}
							title={editor.isMuted ? 'Unmute (M)' : 'Mute (M)'}
							aria-label="Toggle Mute"
						>
							{#if editor.isMuted || editor.volume === 0}
								<VolumeX size={15} class="lime-tint" />
							{:else if editor.volume < 0.5}
								<Volume1 size={15} />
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
							aria-label="Audio Volume Gain"
						/>
					</div>

					<!-- Playback Speed Dropdown -->
					<select
						bind:value={editor.playbackRate}
						class="speed-select"
						aria-label="Playback Rate Speed"
					>
						<option value={0.5}>0.5x</option>
						<option value={1.0}>1.0x</option>
						<option value={1.25}>1.25x</option>
						<option value={1.5}>1.5x</option>
						<option value={2.0}>2.0x</option>
					</select>

					<!-- Fullscreen Toggle -->
					<button
						type="button"
						class="hud-icon-btn"
						onclick={toggleFullscreen}
						title="Toggle Fullscreen (F)"
						aria-label="Toggle Fullscreen"
					>
						{#if editor.isFullscreen}
							<Minimize2 size={15} />
						{:else}
							<Maximize2 size={15} />
						{/if}
					</button>
				</div>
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
				Drop any video file directly onto this preview, import a local master, or load a curated 4K test reel to begin precision vertical re-framing.
			</p>

			<div class="empty-actions">
				<label class="btn-primary import-label">
					<UploadCloud size={18} />
					<span>Import Local Master</span>
					<input
						type="file"
						accept="video/*"
						class="file-input-hidden"
						onchange={handleFileInput}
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
				<span>SUPPORTED: PRORES 422, H.264, H.265 (HEVC), AV1 • UP TO 4K UHD 60FPS • DRAG & DROP ENABLED</span>
			</div>
		</div>
	{/if}

	<!-- Drag Over Dropzone Indicator -->
	{#if isDragOverFile}
		<div class="drag-over-overlay" aria-hidden="true">
			<div class="drag-drop-card">
				<UploadCloud size={48} class="lime-icon pulse-lime" />
				<span class="drop-title">DROP VIDEO MASTER TO IMPORT</span>
				<span class="drop-sub">ACCELERATED IMPORT & PROCESSING PIPELINE</span>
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
		justify-content: space-between;
		overflow: hidden;
		user-select: none;
		padding: 0.75rem 1rem 0.75rem;
		box-sizing: border-box;
		border-left: 1px solid var(--border-subtle);
		border-right: 1px solid var(--border-subtle);
		transition: border-color 0.2s ease;
	}

	.preview-viewport.drag-over {
		border-color: var(--color-lime);
	}

	/* Top Aperture HUD Bar */
	.aperture-hud-header {
		width: 100%;
		max-width: 960px;
		display: flex;
		align-items: center;
		justify-content: space-between;
		padding: 0.4rem 0.85rem;
		background: rgba(10, 10, 14, 0.85);
		backdrop-filter: blur(12px);
		border: 1px solid var(--border-subtle);
		border-radius: var(--radius-xs);
		z-index: 20;
		gap: 1rem;
	}

	.hud-aspect-group {
		display: flex;
		align-items: center;
		gap: 0.3rem;
	}

	.aspect-chip {
		background: rgba(255, 255, 255, 0.03);
		border: 1px solid var(--border-subtle);
		color: var(--text-secondary);
		font-family: var(--font-mono);
		font-size: 0.6875rem;
		font-weight: 600;
		padding: 3px 8px;
		border-radius: 2px;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.aspect-chip:hover {
		border-color: rgba(212, 255, 0, 0.3);
		color: var(--text-primary);
	}

	.aspect-chip.active {
		background: var(--color-lime);
		color: #000;
		border-color: var(--color-lime);
		font-weight: 700;
	}

	.hud-framing-tools {
		display: flex;
		align-items: center;
		gap: 0.4rem;
	}

	.tool-chip {
		display: inline-flex;
		align-items: center;
		gap: 0.35rem;
		background: rgba(255, 255, 255, 0.03);
		border: 1px solid var(--border-subtle);
		color: var(--text-secondary);
		font-family: var(--font-mono);
		font-size: 0.625rem;
		padding: 3px 7px;
		border-radius: 2px;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.tool-chip:hover {
		border-color: var(--border-medium);
		color: var(--text-primary);
	}

	.tool-chip.active {
		background: rgba(212, 255, 0, 0.1);
		border-color: var(--color-lime);
		color: var(--color-lime);
	}

	.ffmpeg-chip {
		background: rgba(0, 0, 0, 0.4);
		border-color: rgba(255, 255, 255, 0.1);
	}

	.matrix-dot {
		width: 5px;
		height: 5px;
		border-radius: 50%;
		background: var(--color-lime);
		box-shadow: 0 0 5px var(--color-lime);
	}

	.matrix-text {
		letter-spacing: 0.04em;
	}

	.chevron {
		transition: transform 0.2s ease;
	}

	:global(.chevron.rotated) {
		transform: rotate(180deg);
	}

	/* FFmpeg Alignment Matrix Drawer */
	.ffmpeg-matrix-drawer {
		width: 100%;
		max-width: 960px;
		background: #08080c;
		border: 1px solid var(--border-medium);
		border-radius: var(--radius-xs);
		padding: 0.6rem 0.85rem;
		display: flex;
		flex-direction: column;
		gap: 0.4rem;
		z-index: 19;
		margin-top: 0.25rem;
		box-shadow: 0 10px 30px rgba(0, 0, 0, 0.8);
		animation: drawer-fade 0.15s ease-out;
	}

	@keyframes drawer-fade {
		from { opacity: 0; transform: translateY(-4px); }
		to { opacity: 1; transform: translateY(0); }
	}

	.matrix-row {
		display: flex;
		align-items: center;
		gap: 0.6rem;
		font-family: var(--font-mono);
		font-size: 0.65rem;
	}

	.matrix-label {
		color: var(--color-lime);
		font-weight: 700;
	}

	.matrix-code {
		color: #e0e0e0;
		background: rgba(255, 255, 255, 0.04);
		padding: 2px 6px;
		border-radius: 2px;
		word-break: break-all;
	}

	.matrix-grid {
		display: flex;
		flex-wrap: wrap;
		gap: 1.25rem;
		font-family: var(--font-mono);
		font-size: 0.58rem;
		color: var(--text-dim);
		border-top: 1px solid rgba(255, 255, 255, 0.05);
		padding-top: 0.35rem;
	}

	/* Center Stage Viewport */
	.stage-container {
		flex: 1;
		width: 100%;
		display: flex;
		align-items: center;
		justify-content: center;
		position: relative;
		overflow: hidden;
		min-height: 0;
	}

	.video-stage-frame {
		position: relative;
		overflow: hidden;
		background: #000;
		box-shadow: 0 20px 60px rgba(0, 0, 0, 0.95);
		border: 1.5px solid #1a1a24;
		border-radius: var(--radius-xs);
		display: flex;
		align-items: center;
		justify-content: center;
		cursor: grab;
		transition: border-color 0.15s ease;
	}

	.video-stage-frame:hover {
		border-color: rgba(212, 255, 0, 0.4);
	}

	.video-stage-frame.dragging {
		cursor: grabbing;
		border-color: var(--color-lime);
	}

	/* Aspect-Ratio Stage Dimensions */
	.aspect-9-16 {
		height: min(580px, 92%);
		aspect-ratio: 9 / 16;
	}

	.aspect-16-9 {
		height: min(440px, 92%);
		aspect-ratio: 16 / 9;
	}

	.aspect-1-1 {
		height: min(500px, 92%);
		aspect-ratio: 1 / 1;
	}

	.aspect-4-5 {
		height: min(540px, 92%);
		aspect-ratio: 4 / 5;
	}

	.html5-video-player {
		width: 100%;
		height: 100%;
		display: block;
		transition: transform 0.05s ease-out;
		pointer-events: auto;
	}

	/* Rule of Thirds Composition Grid */
	.composition-grid-overlay {
		position: absolute;
		inset: 0;
		pointer-events: none;
		z-index: 4;
	}

	.grid-line {
		position: absolute;
		background: rgba(255, 255, 255, 0.12);
	}

	.grid-line.vertical {
		top: 0;
		bottom: 0;
		width: 1px;
	}

	.line-v1 { left: 33.333%; }
	.line-v2 { left: 66.666%; }

	.grid-line.horizontal {
		left: 0;
		right: 0;
		height: 1px;
	}

	.line-h1 { top: 33.333%; }
	.line-h2 { top: 66.666%; }

	.center-crosshair {
		position: absolute;
		top: 50%;
		left: 50%;
		width: 16px;
		height: 16px;
		transform: translate(-50%, -50%);
		border: 1px dashed rgba(212, 255, 0, 0.35);
		border-radius: 50%;
	}

	/* Precision Corner Bracket Crop Guides */
	.bracket-guide {
		position: absolute;
		width: 12px;
		height: 12px;
		pointer-events: none;
		z-index: 6;
		border-color: rgba(212, 255, 0, 0.6);
		border-style: solid;
	}

	.corner-tl { top: 8px; left: 8px; border-width: 2px 0 0 2px; }
	.corner-tr { top: 8px; right: 8px; border-width: 2px 2px 0 0; }
	.corner-bl { bottom: 8px; left: 8px; border-width: 0 0 2px 2px; }
	.corner-br { bottom: 8px; right: 8px; border-width: 0 2px 2px 0; }

	/* Live Pan Telemetry HUD */
	.pan-telemetry-hud {
		position: absolute;
		top: 14px;
		left: 50%;
		transform: translateX(-50%);
		pointer-events: none;
		z-index: 10;
	}

	.telemetry-pill {
		display: inline-flex;
		align-items: center;
		gap: 0.5rem;
		background: rgba(5, 5, 8, 0.92);
		border: 1px solid var(--color-lime);
		color: var(--color-lime);
		font-family: var(--font-mono);
		font-size: 0.625rem;
		font-weight: 600;
		padding: 4px 12px;
		border-radius: 9999px;
		box-shadow: 0 4px 20px rgba(0, 0, 0, 0.8), 0 0 10px rgba(212, 255, 0, 0.2);
	}

	.telemetry-pill .sep {
		color: rgba(255, 255, 255, 0.2);
	}

	/* Buffering & Loading Overlays */
	.buffering-overlay,
	.loading-overlay {
		position: absolute;
		inset: 0;
		background: rgba(0, 0, 0, 0.65);
		backdrop-filter: blur(4px);
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		gap: 0.75rem;
		z-index: 9;
		pointer-events: none;
	}

	.buffering-spinner {
		width: 38px;
		height: 38px;
		border-radius: 50%;
		border: 2px solid rgba(255, 255, 255, 0.1);
		border-top-color: var(--color-lime);
		animation: spin 0.8s linear infinite;
	}

	.buffering-text,
	.loading-text {
		font-family: var(--font-mono);
		font-size: 0.6875rem;
		letter-spacing: 0.08em;
		color: var(--color-lime);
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
		background: rgba(8, 8, 12, 0.75);
		backdrop-filter: blur(10px);
		border: 1.5px solid rgba(212, 255, 0, 0.4);
		padding: 1.25rem 1.75rem;
		border-radius: var(--radius-sm);
		cursor: pointer;
		z-index: 8;
		transition: transform 0.2s cubic-bezier(0.16, 1, 0.3, 1), background 0.2s, border-color 0.2s;
	}

	.center-play-button:hover {
		transform: translate(-50%, -50%) scale(1.06);
		background: rgba(14, 14, 20, 0.9);
		border-color: var(--color-lime);
		box-shadow: 0 0 25px rgba(212, 255, 0, 0.25);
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
		font-size: 0.8125rem;
		font-weight: 700;
		letter-spacing: 0.08em;
		color: #fff;
	}

	/* Error State */
	.video-error-card {
		position: absolute;
		inset: 1.5rem;
		background: rgba(18, 12, 14, 0.95);
		border: 1.5px solid rgba(255, 80, 80, 0.4);
		border-radius: var(--radius-xs);
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		gap: 0.75rem;
		padding: 2rem;
		text-align: center;
		z-index: 12;
	}

	.error-title {
		font-family: var(--font-display);
		font-size: 1.15rem;
		font-weight: 700;
		color: #ff5555;
		margin: 0;
	}

	.error-description {
		font-size: 0.8125rem;
		color: var(--text-secondary);
		max-width: 380px;
		line-height: 1.4;
		margin: 0;
	}

	.error-actions {
		display: flex;
		gap: 0.6rem;
		margin-top: 0.5rem;
	}

	.error-retry-btn,
	.error-sample-btn {
		font-size: 0.75rem;
		padding: 0.45rem 0.85rem;
		display: inline-flex;
		align-items: center;
		gap: 0.4rem;
	}

	/* HUD Control Bar at Bottom */
	.viewport-hud-bar {
		width: 100%;
		max-width: 960px;
		background: rgba(11, 11, 16, 0.95);
		backdrop-filter: blur(14px);
		border: 1px solid var(--border-medium);
		border-radius: var(--radius-xs);
		display: flex;
		flex-direction: column;
		z-index: 20;
		box-shadow: 0 12px 36px rgba(0, 0, 0, 0.85);
		overflow: hidden;
	}

	/* Integrated Scrubber Bar */
	.preview-scrubber {
		position: relative;
		width: 100%;
		height: 10px;
		cursor: pointer;
		display: flex;
		align-items: center;
		background: rgba(255, 255, 255, 0.04);
		transition: height 0.15s ease;
	}

	.preview-scrubber:hover {
		height: 12px;
	}

	.scrubber-track-bg {
		position: absolute;
		inset: 0;
		background: rgba(255, 255, 255, 0.08);
	}

	.scrubber-played-bar {
		position: absolute;
		top: 0;
		bottom: 0;
		left: 0;
		background: var(--color-lime);
		pointer-events: none;
	}

	.scrubber-playhead-thumb {
		position: absolute;
		top: 50%;
		width: 10px;
		height: 10px;
		background: #fff;
		border: 2px solid #000;
		border-radius: 50%;
		transform: translate(-50%, -50%);
		pointer-events: none;
		box-shadow: 0 0 6px rgba(212, 255, 0, 0.8);
		transition: transform 0.1s ease;
	}

	.preview-scrubber:hover .scrubber-playhead-thumb {
		transform: translate(-50%, -50%) scale(1.3);
	}

	.scrubber-hover-pill {
		position: absolute;
		bottom: 16px;
		transform: translateX(-50%);
		background: #000;
		border: 1px solid var(--border-medium);
		color: var(--color-lime);
		font-family: var(--font-mono);
		font-size: 0.625rem;
		padding: 2px 6px;
		border-radius: 2px;
		pointer-events: none;
		white-space: nowrap;
	}

	/* Controls Row */
	.hud-controls-row {
		display: flex;
		align-items: center;
		justify-content: space-between;
		padding: 0.35rem 0.85rem;
		gap: 0.75rem;
	}

	.hud-left,
	.hud-center,
	.hud-right {
		display: flex;
		align-items: center;
		gap: 0.5rem;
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
		align-items: center;
		gap: 0.3rem;
		padding-left: 0.25rem;
	}

	.hud-quality-pill {
		font-size: 0.5rem;
		font-weight: 700;
		color: var(--color-lime);
		background: rgba(212, 255, 0, 0.08);
		border: 1px solid rgba(212, 255, 0, 0.25);
		padding: 1px 4px;
		border-radius: 2px;
		margin-left: 4px;
		letter-spacing: 0.04em;
	}

	.tc-now {
		color: var(--color-lime);
		font-weight: 700;
	}

	.tc-sep, .tc-total {
		color: var(--text-dim);
	}

	/* Zoom Controls Cluster */
	.zoom-controls-cluster {
		display: flex;
		align-items: center;
		gap: 0.35rem;
		background: rgba(255, 255, 255, 0.02);
		padding: 2px 6px;
		border-radius: 2px;
		border: 1px solid var(--border-subtle);
	}

	.zoom-btn {
		background: transparent;
		border: none;
		color: var(--text-muted);
		cursor: pointer;
		display: flex;
		align-items: center;
		justify-content: center;
		padding: 1px;
	}

	.zoom-btn:hover {
		color: var(--color-lime);
	}

	.zoom-range {
		width: 60px;
		height: 3px;
		accent-color: var(--color-lime);
		cursor: pointer;
	}

	.zoom-value-tag {
		font-family: var(--font-mono);
		font-size: 0.625rem;
		color: var(--color-lime);
		font-weight: 600;
		min-width: 32px;
		text-align: right;
	}

	/* Volume & Speed Controls */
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
		color: var(--color-lime);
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

	.speed-select:hover {
		border-color: var(--color-lime);
		color: var(--text-primary);
	}

	/* Empty State Aperture */
	.empty-stage-state {
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		gap: 1.25rem;
		text-align: center;
		max-width: 540px;
		padding: 2.5rem;
		background: #09090f;
		border: 1px solid var(--border-medium);
		border-radius: var(--radius-sm);
		box-shadow: 0 20px 60px rgba(0, 0, 0, 0.8);
		margin: auto;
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
		margin: 0;
	}

	.empty-description {
		font-size: 0.875rem;
		color: var(--text-secondary);
		line-height: 1.5;
		margin: 0;
	}

	.empty-actions {
		display: flex;
		gap: 0.75rem;
		flex-wrap: wrap;
		justify-content: center;
		margin-top: 0.25rem;
	}

	.import-label {
		cursor: pointer;
		display: inline-flex;
		align-items: center;
		gap: 0.5rem;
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
		letter-spacing: 0.05em;
	}

	/* Drag-Over Dropzone Overlay */
	.drag-over-overlay {
		position: absolute;
		inset: 0;
		background: rgba(5, 5, 8, 0.9);
		backdrop-filter: blur(8px);
		display: flex;
		align-items: center;
		justify-content: center;
		z-index: 100;
		pointer-events: none;
	}

	.drag-drop-card {
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 0.75rem;
		padding: 3rem 4rem;
		border: 2px dashed var(--color-lime);
		border-radius: var(--radius-sm);
		background: rgba(212, 255, 0, 0.05);
	}

	.drop-title {
		font-family: var(--font-display);
		font-size: 1.35rem;
		font-weight: 800;
		color: #fff;
		letter-spacing: 0.06em;
	}

	.drop-sub {
		font-family: var(--font-mono);
		font-size: 0.75rem;
		color: var(--color-lime);
		letter-spacing: 0.1em;
	}

	/* Helpers */
	:global(.lime-icon) {
		color: var(--color-lime);
	}

	:global(.lime-tint) {
		color: var(--color-lime);
	}

	:global(.error-alert-icon) {
		color: #ff5555;
	}

	:global(.pulse-lime) {
		animation: pulse-dot 1.5s infinite ease-in-out;
	}

	:global(.spin-slow) {
		animation: spin 3s linear infinite;
	}

	@keyframes spin {
		from { transform: rotate(0deg); }
		to { transform: rotate(360deg); }
	}

	@keyframes pulse-dot {
		0%, 100% { opacity: 1; transform: scale(1); }
		50% { opacity: 0.5; transform: scale(0.9); }
	}
</style>
