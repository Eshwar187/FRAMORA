<script lang="ts">
	import { onDestroy } from 'svelte';
	import { editor } from '$lib/stores/editorStore.svelte';
	import { formatDuration, formatTimecode } from '$lib/utils/audioWaveform';
	import TimelineRuler from './TimelineRuler.svelte';
	import TimelinePlayhead from './TimelinePlayhead.svelte';
	import type { TimelineClip, TimelineTrackId } from '$lib/types/editor';
	import {
		Play, Pause, SkipBack, SkipForward, ZoomIn, ZoomOut,
		Volume2, VolumeX, Type, Video, Film, Eye, EyeOff,
		Scissors, Trash2, Magnet, Undo2, Redo2, Lock, Unlock,
		Sparkles, AlertCircle
	} from 'lucide-svelte';

	let tracksContainer = $state<HTMLDivElement | null>(null);
	let timelineScrollLeft = $state(0);
	let containerLeft = $state(0);

	// Dragging & Trimming State
	type DragMode = 'move' | 'trim-left' | 'trim-right' | null;
	let activeDragMode = $state<DragMode>(null);
	let draggingClipId = $state<string | null>(null);
	let dragStartX = $state(0);
	let initialClipStart = $state(0);
	let initialClipEnd = $state(0);

	// Derived Track Lookups
	let v1Track = $derived(editor.tracks.find(t => t.id === 'v1'));
	let a1Track = $derived(editor.tracks.find(t => t.id === 'a1'));
	let ccTrack = $derived(editor.tracks.find(t => t.id === 'cc'));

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
		const availableWidth = tracksContainer.clientWidth - 160;
		if (availableWidth > 200 && editor.duration > 0) {
			editor.timelineZoom = Math.max(12, Math.min(120, Math.floor(availableWidth / editor.duration)));
		}
	}

	// Canvas mouse wheel zoom (Ctrl/Alt + Wheel)
	function handleTimelineWheel(e: WheelEvent) {
		if (e.ctrlKey || e.altKey) {
			e.preventDefault();
			const zoomDelta = e.deltaY < 0 ? 4 : -4;
			editor.timelineZoom = Math.max(12, Math.min(120, editor.timelineZoom + zoomDelta));
		}
	}

	// --- Interactive Clip Dragging & Trimming ---

	function handleClipMouseDown(e: MouseEvent, clip: TimelineClip, mode: DragMode) {
		if (e.button !== 0) return; // Only primary mouse button
		const track = editor.tracks.find(t => t.id === clip.trackId);
		if (track?.isLocked) return;

		e.stopPropagation();
		editor.selectClip(clip.id);

		activeDragMode = mode;
		draggingClipId = clip.id;
		dragStartX = e.clientX;
		initialClipStart = clip.timelineStart;
		initialClipEnd = clip.timelineEnd;

		window.addEventListener('mousemove', onClipMouseMove);
		window.addEventListener('mouseup', onClipMouseUp);
	}

	function onClipMouseMove(e: MouseEvent) {
		if (!activeDragMode || !draggingClipId) return;
		const deltaX = e.clientX - dragStartX;
		const deltaTime = editor.pixelsToTime(deltaX);

		if (activeDragMode === 'move') {
			editor.moveClip(draggingClipId, initialClipStart + deltaTime);
		} else if (activeDragMode === 'trim-left') {
			editor.trimClipLeft(draggingClipId, initialClipStart + deltaTime);
			const c = editor.timelineClips.find(x => x.id === draggingClipId);
			if (c) editor.seek(c.timelineStart);
		} else if (activeDragMode === 'trim-right') {
			editor.trimClipRight(draggingClipId, initialClipEnd + deltaTime);
			const c = editor.timelineClips.find(x => x.id === draggingClipId);
			if (c) editor.seek(c.timelineEnd);
		}
	}

	function onClipMouseUp() {
		if (!activeDragMode || !draggingClipId) return;

		const clip = editor.timelineClips.find(c => c.id === draggingClipId);
		if (clip) {
			if (activeDragMode === 'move') {
				editor.commitMoveClip(clip.id, clip.timelineStart);
			} else if (activeDragMode === 'trim-left') {
				editor.commitTrimClipLeft(clip.id, clip.timelineStart);
			} else if (activeDragMode === 'trim-right') {
				editor.commitTrimClipRight(clip.id, clip.timelineEnd);
			}
		}

		activeDragMode = null;
		draggingClipId = null;
		editor.clearSnapLine();

		window.removeEventListener('mousemove', onClipMouseMove);
		window.removeEventListener('mouseup', onClipMouseUp);
	}

	// Split clip at current playhead position
	function splitSelectedClip() {
		if (!editor.selectedClipId) {
			// If no clip selected, check if there is an active video clip under playhead
			const activeClip = editor.activeVideoClip;
			if (activeClip) {
				editor.splitClip(activeClip.id, editor.currentTime);
			}
			return;
		}
		editor.splitClip(editor.selectedClipId, editor.currentTime);
	}

	// Delete selected clip
	function deleteSelectedClip() {
		if (editor.selectedClipId) {
			editor.deleteClip(editor.selectedClipId);
		}
	}

	// Check if current clip can be split at playhead
	let canSplitSelected = $derived.by(() => {
		const targetId = editor.selectedClipId || editor.activeVideoClip?.id;
		if (!targetId) return false;
		const clip = editor.timelineClips.find(c => c.id === targetId);
		if (!clip) return false;
		const track = editor.tracks.find(t => t.id === clip.trackId);
		if (track?.isLocked) return false;
		return editor.currentTime > clip.timelineStart + 0.15 && editor.currentTime < clip.timelineEnd - 0.15;
	});

	// Keyboard Controls for Editing, Playback & Seeking
	function handleKeyDown(e: KeyboardEvent) {
		const target = e.target as HTMLElement;
		// Ignore if user is typing in an input or textarea
		if (target.tagName === 'INPUT' || target.tagName === 'TEXTAREA' || target.isContentEditable) {
			return;
		}

		// Undo / Redo Shortcuts (Ctrl+Z, Ctrl+Shift+Z, Ctrl+Y, Cmd+Z, Cmd+Shift+Z)
		if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') {
			e.preventDefault();
			if (e.shiftKey) {
				editor.redo();
			} else {
				editor.undo();
			}
			return;
		}
		if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'y') {
			e.preventDefault();
			editor.redo();
			return;
		}

		// Save Timeline to Backend (Ctrl+S / Cmd+S)
		if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') {
			e.preventDefault();
			editor.saveToBackend();
			return;
		}

		// Delete Selected Clip
		if (e.code === 'Delete' || e.code === 'Backspace') {
			e.preventDefault();
			deleteSelectedClip();
			return;
		}

		// Split Clip at Playhead (S)
		if (e.code === 'KeyS' && !e.ctrlKey && !e.metaKey) {
			e.preventDefault();
			splitSelectedClip();
			return;
		}

		// Toggle Snapping (N)
		if (e.code === 'KeyN' && !e.ctrlKey && !e.metaKey) {
			e.preventDefault();
			editor.toggleSnapping();
			return;
		}

		// Transport Controls
		if (e.code === 'Space') {
			e.preventDefault();
			editor.togglePlay();
		} else if (e.code === 'ArrowLeft') {
			e.preventDefault();
			const fps = editor.currentClip?.fps || 30;
			const delta = e.shiftKey ? -1.0 : -(1 / fps);
			editor.stepFrames(delta);
		} else if (e.code === 'ArrowRight') {
			e.preventDefault();
			const fps = editor.currentClip?.fps || 30;
			const delta = e.shiftKey ? 1.0 : (1 / fps);
			editor.stepFrames(delta);
		} else if (e.code === 'Home') {
			e.preventDefault();
			editor.seek(0);
		} else if (e.code === 'End') {
			e.preventDefault();
			editor.seek(editor.duration);
		} else if (e.code === 'KeyM' && !e.ctrlKey && !e.metaKey) {
			e.preventDefault();
			editor.toggleMute();
		}
	}

	onDestroy(() => {
		if (typeof window !== 'undefined') {
			window.removeEventListener('mousemove', onClipMouseMove);
			window.removeEventListener('mouseup', onClipMouseUp);
		}
	});

	// Get Real Sliced Audio Waveform for a clip based on its source in/out points
	function getSlicedWaveform(clip: TimelineClip): number[] {
		if (!clip.waveform || clip.waveform.length === 0 || !clip.sourceDuration) {
			return [];
		}
		const totalSamples = clip.waveform.length;
		const startIdx = Math.max(0, Math.floor((clip.sourceStart / clip.sourceDuration) * totalSamples));
		const endIdx = Math.min(totalSamples, Math.ceil((clip.sourceEnd / clip.sourceDuration) * totalSamples));
		return clip.waveform.slice(startIdx, Math.max(startIdx + 1, endIdx));
	}
</script>

<svelte:window onkeydown={handleKeyDown} />

<section class="timeline-panel" aria-label="Master Multi-Track Timeline" data-tour="timeline">
	<!-- Top Controls Toolbar -->
	<div class="timeline-toolbar">
		<!-- Left: Transport Buttons & Timecode -->
		<div class="toolbar-left-cluster">
			<div class="transport-group">
				<button
					type="button"
					class="tool-btn"
					onclick={() => editor.seek(0)}
					title="Jump to Start (Home)"
					aria-label="Jump to Start"
				>
					<SkipBack size={13} />
				</button>

				<button
					type="button"
					class="play-main-btn"
					onclick={() => editor.togglePlay()}
					title={editor.isPlaying ? 'Pause (Space)' : 'Play (Space)'}
					aria-label={editor.isPlaying ? 'Pause' : 'Play'}
				>
					{#if editor.isPlaying}
						<Pause size={14} fill="var(--color-lime)" />
					{:else}
						<Play size={14} fill="var(--color-lime)" />
					{/if}
				</button>

				<button
					type="button"
					class="tool-btn"
					onclick={() => editor.seek(editor.duration)}
					title="Jump to End (End)"
					aria-label="Jump to End"
				>
					<SkipForward size={13} />
				</button>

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

			<div class="time-readout-strip">
				<span class="active-tc">{formatTimecode(editor.currentTime, 30)}</span>
				<span class="sep">/</span>
				<span class="total-tc">{formatTimecode(editor.duration, 30)}</span>
			</div>
		</div>

		<!-- Center: Professional Editing Action Tools -->
		<div class="toolbar-center-tools">
			<!-- Split Clip at Playhead Tool -->
			<button
				type="button"
				class="action-tool-btn"
				class:disabled={!canSplitSelected}
				disabled={!canSplitSelected}
				onclick={splitSelectedClip}
				title="Split Selected Clip at Playhead (S)"
			>
				<Scissors size={13} />
				<span class="btn-text">SPLIT (S)</span>
			</button>

			<!-- Delete Selected Clip Tool -->
			<button
				type="button"
				class="action-tool-btn delete-btn"
				class:disabled={!editor.selectedClipId}
				disabled={!editor.selectedClipId}
				onclick={deleteSelectedClip}
				title="Delete Selected Clip (Del / Backspace)"
			>
				<Trash2 size={13} />
				<span class="btn-text">DELETE</span>
			</button>

			<div class="tool-sep"></div>

			<!-- Magnetic Snapping Toggle -->
			<button
				type="button"
				class="action-tool-btn snap-btn"
				class:active={editor.isSnappingEnabled}
				onclick={() => editor.toggleSnapping()}
				title="Toggle Magnetic Snapping (N) • Snaps to playhead & clip edges"
			>
				<Magnet size={13} />
				<span class="btn-text">SNAP {editor.isSnappingEnabled ? 'ON' : 'OFF'}</span>
			</button>

			<div class="tool-sep"></div>

			<!-- Undo Action -->
			<button
				type="button"
				class="action-tool-btn history-btn"
				class:disabled={!editor.canUndo}
				disabled={!editor.canUndo}
				onclick={() => editor.undo()}
				title="Undo Edit (Ctrl+Z)"
				aria-label="Undo Edit"
			>
				<Undo2 size={13} />
			</button>

			<!-- Redo Action -->
			<button
				type="button"
				class="action-tool-btn history-btn"
				class:disabled={!editor.canRedo}
				disabled={!editor.canRedo}
				onclick={() => editor.redo()}
				title="Redo Edit (Ctrl+Shift+Z)"
				aria-label="Redo Edit"
			>
				<Redo2 size={13} />
			</button>
		</div>

		<!-- Right: Zoom & Viewport Sizing Controls -->
		<div class="zoom-controls">
			<button
				type="button"
				class="tool-btn"
				onclick={() => (editor.timelineZoom = Math.max(12, editor.timelineZoom - 8))}
				title="Zoom Out Timeline (-)"
				aria-label="Zoom Out"
			>
				<ZoomOut size={13} />
			</button>

			<input
				type="range"
				min="12"
				max="120"
				step="2"
				bind:value={editor.timelineZoom}
				class="zoom-range"
				aria-label="Timeline Zoom Level"
			/>

			<button
				type="button"
				class="tool-btn"
				onclick={() => (editor.timelineZoom = Math.min(120, editor.timelineZoom + 8))}
				title="Zoom In Timeline (+)"
				aria-label="Zoom In"
			>
				<ZoomIn size={13} />
			</button>

			<button
				type="button"
				class="fit-window-btn"
				onclick={fitTimelineToWindow}
				title="Fit Entire Timeline to Window Width"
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
			<div class="track-header-cell" class:locked={v1Track?.isLocked} class:muted={v1Track?.isMuted}>
				<div class="th-left">
					<Video size={13} class="th-icon" />
					<span class="th-title">V1 VIDEO</span>
				</div>
				<div class="th-actions">
					<button
						type="button"
						class="track-icon-btn"
						class:active={v1Track?.isMuted}
						onclick={() => editor.toggleTrackMute('v1')}
						title={v1Track?.isMuted ? 'Unmute Video Track' : 'Mute Video Track (Hide in Preview)'}
					>
						{#if v1Track?.isMuted}
							<EyeOff size={12} class="muted-icon" />
						{:else}
							<Eye size={12} />
						{/if}
					</button>

					<button
						type="button"
						class="track-icon-btn"
						class:active={v1Track?.isLocked}
						onclick={() => editor.toggleTrackLock('v1')}
						title={v1Track?.isLocked ? 'Unlock Track V1' : 'Lock Track V1 (Prevent moving/trimming)'}
					>
						{#if v1Track?.isLocked}
							<Lock size={12} class="locked-icon" />
						{:else}
							<Unlock size={12} />
						{/if}
					</button>
				</div>
			</div>

			<!-- Track A1 Header -->
			<div class="track-header-cell" class:locked={a1Track?.isLocked} class:muted={a1Track?.isMuted}>
				<div class="th-left">
					<Volume2 size={13} class="th-icon" />
					<span class="th-title">A1 AUDIO</span>
				</div>
				<div class="th-actions">
					<button
						type="button"
						class="track-icon-btn"
						class:active={a1Track?.isMuted}
						onclick={() => editor.toggleTrackMute('a1')}
						title={a1Track?.isMuted ? 'Unmute Audio Track' : 'Mute Audio Track'}
					>
						{#if a1Track?.isMuted}
							<VolumeX size={12} class="muted-icon" />
						{:else}
							<Volume2 size={12} />
						{/if}
					</button>

					<button
						type="button"
						class="track-icon-btn"
						class:active={a1Track?.isLocked}
						onclick={() => editor.toggleTrackLock('a1')}
						title={a1Track?.isLocked ? 'Unlock Track A1' : 'Lock Track A1'}
					>
						{#if a1Track?.isLocked}
							<Lock size={12} class="locked-icon" />
						{:else}
							<Unlock size={12} />
						{/if}
					</button>
				</div>
			</div>

			<!-- Track CC Header -->
			<div class="track-header-cell" class:locked={ccTrack?.isLocked} class:muted={ccTrack?.isMuted}>
				<div class="th-left">
					<Type size={13} class="th-icon" />
					<span class="th-title">CC KINETIC</span>
				</div>
				<div class="th-actions">
					<button
						type="button"
						class="track-icon-btn"
						class:active={ccTrack?.isMuted}
						onclick={() => editor.toggleTrackMute('cc')}
						title={ccTrack?.isMuted ? 'Unmute Subtitles Track' : 'Mute Subtitles Track (Hide Overlays)'}
					>
						{#if ccTrack?.isMuted}
							<EyeOff size={12} class="muted-icon" />
						{:else}
							<Eye size={12} />
						{/if}
					</button>

					<button
						type="button"
						class="track-icon-btn"
						class:active={ccTrack?.isLocked}
						onclick={() => editor.toggleTrackLock('cc')}
						title={ccTrack?.isLocked ? 'Unlock Subtitle Track' : 'Lock Subtitle Track'}
					>
						{#if ccTrack?.isLocked}
							<Lock size={12} class="locked-icon" />
						{:else}
							<Unlock size={12} />
						{/if}
					</button>
				</div>
			</div>
		</div>

		<!-- Right Tracks Area (Horizontally Scrollable) -->
		<!-- svelte-ignore a11y_no_static_element_interactions -->
		<!-- svelte-ignore a11y_click_events_have_key_events -->
		<div
			class="tracks-scroll-viewport"
			bind:this={tracksContainer}
			onscroll={handleScroll}
			onwheel={handleTimelineWheel}
			onclick={(e) => {
				// Deselect clip if clicking empty timeline canvas
				if ((e.target as HTMLElement).classList.contains('track-lane') || (e.target as HTMLElement).classList.contains('tracks-stage-canvas')) {
					editor.selectClip(null);
				}
			}}
		>
			<div class="tracks-stage-canvas" style="width: {Math.max(timelineTotalWidth + 240, 800)}px; min-width: 100%;">
				<!-- Time Ruler Track -->
				<TimelineRuler totalWidth={timelineTotalWidth} />

				<!-- Vertical Magnetic Snapping Guideline Overlay -->
				{#if editor.activeSnapLine !== null}
					<div
						class="timeline-snap-line"
						style="left: {editor.timeToPixels(editor.activeSnapLine)}px;"
						aria-hidden="true"
					></div>
				{/if}

				<!-- Track V1: Video Clip Blocks -->
				<div class="track-lane lane-video" class:lane-locked={v1Track?.isLocked} class:lane-muted={v1Track?.isMuted}>
					{#each editor.timelineClips.filter(c => c.trackId === 'v1') as clip (clip.id)}
						{@const clipX = editor.timeToPixels(clip.timelineStart)}
						{@const clipW = editor.timeToPixels(clip.timelineEnd - clip.timelineStart)}
						{@const isSelected = editor.selectedClipId === clip.id}
						<!-- svelte-ignore a11y_no_static_element_interactions -->
						<div
							class="timeline-clip-block video-clip-block"
							class:selected={isSelected}
							class:locked={v1Track?.isLocked}
							style="left: {clipX}px; width: {Math.max(clipW, 20)}px;"
							onmousedown={(e) => handleClipMouseDown(e, clip, 'move')}
							title="{clip.name} (Timeline: {formatDuration(clip.timelineStart)} - {formatDuration(clip.timelineEnd)} • Source In/Out: {formatDuration(clip.sourceStart)} - {formatDuration(clip.sourceEnd)})"
						>
							<!-- Left Trim Handle -->
							{#if !v1Track?.isLocked}
								<div
									class="trim-handle left"
									onmousedown={(e) => handleClipMouseDown(e, clip, 'trim-left')}
									title="Drag Left Handle to Trim In-Point"
								></div>
							{/if}

							<div class="clip-content-body">
								<div class="clip-header-row">
									<Film size={11} class="clip-icon" />
									<span class="clip-name-text">{clip.name}</span>
									<span class="clip-duration-badge">{formatDuration(clip.timelineEnd - clip.timelineStart)}</span>
								</div>

								<!-- Filmstrip Frame Ticks -->
								<div class="clip-frames-strip" aria-hidden="true">
									{#each Array(Math.min(10, Math.max(2, Math.floor((clip.timelineEnd - clip.timelineStart) / 3)))) as _, k}
										<div class="film-frame-box">
											<span class="frame-num">{(clip.sourceStart + k * 3).toFixed(0)}s</span>
										</div>
									{/each}
								</div>
							</div>

							<!-- Right Trim Handle -->
							{#if !v1Track?.isLocked}
								<div
									class="trim-handle right"
									onmousedown={(e) => handleClipMouseDown(e, clip, 'trim-right')}
									title="Drag Right Handle to Trim Out-Point"
								></div>
							{/if}
						</div>
					{/each}
				</div>

				<!-- Track A1: Audio Waveform Clip Blocks -->
				<div class="track-lane lane-audio" class:lane-locked={a1Track?.isLocked} class:lane-muted={a1Track?.isMuted}>
					{#each editor.timelineClips.filter(c => c.trackId === 'a1') as clip (clip.id)}
						{@const clipX = editor.timeToPixels(clip.timelineStart)}
						{@const clipW = editor.timeToPixels(clip.timelineEnd - clip.timelineStart)}
						{@const isSelected = editor.selectedClipId === clip.id}
						{@const slicedPeaks = getSlicedWaveform(clip)}
						<!-- svelte-ignore a11y_no_static_element_interactions -->
						<div
							class="timeline-clip-block audio-clip-block"
							class:selected={isSelected}
							class:locked={a1Track?.isLocked}
							style="left: {clipX}px; width: {Math.max(clipW, 20)}px;"
							onmousedown={(e) => handleClipMouseDown(e, clip, 'move')}
							title="{clip.name} ({formatDuration(clip.timelineStart)} - {formatDuration(clip.timelineEnd)})"
						>
							{#if !a1Track?.isLocked}
								<div
									class="trim-handle left"
									onmousedown={(e) => handleClipMouseDown(e, clip, 'trim-left')}
									title="Trim Audio In-Point"
								></div>
							{/if}

							<div class="clip-content-body audio-body">
								<div class="clip-header-row audio-header">
									<Volume2 size={11} class="clip-icon" />
									<span class="clip-name-text">{clip.name}</span>
									<span class="clip-duration-badge">{formatDuration(clip.timelineEnd - clip.timelineStart)}</span>
								</div>

								<!-- Genuine Audio Waveform Peaks -->
								{#if slicedPeaks.length > 0}
									<div class="real-pcm-waveform">
										{#each slicedPeaks as peak}
											<div
												class="pcm-bar"
												style="height: {Math.max(12, peak)}%;"
												title="Amplitude Peak: {peak}%"
											></div>
										{/each}
									</div>
								{:else if clip.waveformState === 'extracting'}
									<div class="waveform-status-row">
										<span class="mini-spinner"></span>
										<span>DECODING WEB AUDIO SAMPLES...</span>
									</div>
								{:else}
									<div class="waveform-status-row">
										<span>[ PCM AUDIO STREAM ]</span>
									</div>
								{/if}
							</div>

							{#if !a1Track?.isLocked}
								<div
									class="trim-handle right"
									onmousedown={(e) => handleClipMouseDown(e, clip, 'trim-right')}
									title="Trim Audio Out-Point"
								></div>
							{/if}
						</div>
					{/each}
				</div>

				<!-- Track CC: Caption Subtitle Blocks -->
				<div class="track-lane lane-captions" class:lane-locked={ccTrack?.isLocked} class:lane-muted={ccTrack?.isMuted}>
					{#each editor.timelineClips.filter(c => c.trackId === 'cc') as clip (clip.id)}
						{@const clipX = editor.timeToPixels(clip.timelineStart)}
						{@const clipW = editor.timeToPixels(clip.timelineEnd - clip.timelineStart)}
						{@const isSelected = editor.selectedClipId === clip.id}
						{@const isCurrentlyActive = editor.currentTime >= clip.timelineStart && editor.currentTime <= clip.timelineEnd}
						<!-- svelte-ignore a11y_no_static_element_interactions -->
						<div
							class="timeline-clip-block caption-clip-block"
							class:selected={isSelected}
							class:active-playback={isCurrentlyActive}
							class:locked={ccTrack?.isLocked}
							style="left: {clipX}px; width: {Math.max(clipW, 30)}px;"
							onmousedown={(e) => handleClipMouseDown(e, clip, 'move')}
							ondblclick={() => {
								editor.selectedSegmentId = clip.id;
								editor.seek(clip.timelineStart);
								editor.setTool('captions');
							}}
							title="{clip.captionText || clip.name} ({formatDuration(clip.timelineStart)} - {formatDuration(clip.timelineEnd)}) • Double click to edit"
						>
							{#if !ccTrack?.isLocked}
								<div
									class="trim-handle left"
									onmousedown={(e) => handleClipMouseDown(e, clip, 'trim-left')}
									title="Trim Caption Start"
								></div>
							{/if}

							<div class="clip-content-body caption-body">
								<span class="caption-text-content">{clip.captionText || clip.name}</span>
							</div>

							{#if !ccTrack?.isLocked}
								<div
									class="trim-handle right"
									onmousedown={(e) => handleClipMouseDown(e, clip, 'trim-right')}
									title="Trim Caption End"
								></div>
							{/if}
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
		height: clamp(195px, 28dvh, 260px);
		width: 100%;
		max-width: 100vw;
		min-width: 0;
		background: #060609;
		border-top: 1px solid var(--border-medium);
		display: flex;
		flex-direction: column;
		user-select: none;
		position: relative;
		z-index: 10;
		overflow: hidden;
		box-shadow: 0 -10px 30px rgba(0, 0, 0, 0.7);
	}

	/* Top Toolbar */
	.timeline-toolbar {
		height: 38px;
		overflow-x: auto;
		scrollbar-width: none;
		width: 100%;
		min-width: 0;
		background: #09090e;
		border-bottom: 1px solid var(--border-subtle);
		display: flex;
		align-items: center;
		justify-content: space-between;
		padding: 0 0.85rem;
		gap: 0.5rem;
		overflow: hidden;
	}

	.toolbar-left-cluster {
		display: flex;
		align-items: center;
		gap: 0.75rem;
	}

	.transport-group {
		display: flex;
		align-items: center;
		gap: 0.25rem;
	}

	.tool-btn {
		width: 26px;
		height: 26px;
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
		width: 28px;
		height: 28px;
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
		padding: 3px 6px;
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
		font-size: 0.75rem;
		padding-left: 0.25rem;
	}

	.active-tc {
		color: var(--color-lime);
		font-weight: 700;
	}

	.sep, .total-tc {
		color: var(--text-dim);
	}

	/* Center Editing Action Tools */
	.toolbar-center-tools {
		display: flex;
		align-items: center;
		gap: 0.35rem;
	}

	.action-tool-btn {
		display: inline-flex;
		align-items: center;
		gap: 0.35rem;
		background: rgba(255, 255, 255, 0.03);
		border: 1px solid var(--border-subtle);
		color: var(--text-secondary);
		font-family: var(--font-mono);
		font-size: 0.625rem;
		padding: 4px 8px;
		border-radius: var(--radius-xs);
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.action-tool-btn:hover:not(.disabled) {
		border-color: var(--border-medium);
		color: var(--text-primary);
	}

	.action-tool-btn.active {
		background: rgba(212, 255, 0, 0.12);
		border-color: var(--color-lime);
		color: var(--color-lime);
	}

	.action-tool-btn.delete-btn:hover:not(.disabled) {
		border-color: #ff5555;
		color: #ff5555;
		background: rgba(255, 85, 85, 0.08);
	}

	.action-tool-btn.disabled {
		opacity: 0.4;
		cursor: not-allowed;
		border-color: rgba(255, 255, 255, 0.05);
	}

	.history-btn {
		padding: 4px 6px;
	}

	.tool-sep {
		width: 1px;
		height: 16px;
		background: rgba(255, 255, 255, 0.08);
		margin: 0 0.15rem;
	}

	/* Right Zoom Controls */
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
		color: var(--color-lime);
		background: rgba(212, 255, 0, 0.08);
		border: 1px solid var(--color-lime-border);
		padding: 3px 6px;
		border-radius: var(--radius-xs);
		cursor: pointer;
	}

	.fit-window-btn:hover {
		background: var(--color-lime);
		color: #000;
	}

	/* Tracks Layout */
	.tracks-layout {
		flex: 1;
		display: flex;
		overflow: hidden;
		min-height: 0;
		min-width: 0;
		width: 100%;
	}

	/* Stationary Left Track Headers */
	.track-headers-column {
		width: 130px;
		background: #08080c;
		border-right: 1px solid var(--border-medium);
		display: flex;
		flex-direction: column;
		flex-shrink: 0;
		z-index: 15;
	}

	.header-ruler-spacer {
		height: 24px;
		background: #08080c;
		border-bottom: 1px solid var(--border-subtle);
		display: flex;
		align-items: center;
		padding: 0 0.6rem;
	}

	.mono-label {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		letter-spacing: 0.12em;
		color: var(--text-dim);
	}

	.track-header-cell {
		height: 58px;
		border-bottom: 1px solid var(--border-subtle);
		display: flex;
		align-items: center;
		justify-content: space-between;
		padding: 0 0.5rem;
		background: #09090e;
		transition: background 0.15s ease;
	}

	.track-header-cell.locked {
		background: repeating-linear-gradient(
			45deg,
			#08080c,
			#08080c 6px,
			#0d0d14 6px,
			#0d0d14 12px
		);
	}

	.track-header-cell.muted {
		opacity: 0.65;
	}

	.th-left {
		display: flex;
		align-items: center;
		gap: 0.35rem;
	}

	.th-title {
		font-family: var(--font-mono);
		font-size: 0.625rem;
		font-weight: 700;
		color: var(--text-secondary);
		letter-spacing: 0.04em;
	}

	.th-actions {
		display: flex;
		align-items: center;
		gap: 0.2rem;
	}

	.track-icon-btn {
		width: 20px;
		height: 20px;
		background: transparent;
		border: 1px solid transparent;
		color: var(--text-muted);
		border-radius: 2px;
		display: flex;
		align-items: center;
		justify-content: center;
		cursor: pointer;
		padding: 0;
	}

	.track-icon-btn:hover {
		color: var(--text-primary);
		border-color: var(--border-subtle);
	}

	.track-icon-btn.active {
		color: var(--color-lime);
	}

	:global(.locked-icon) {
		color: #ffaa00;
	}

	:global(.muted-icon) {
		color: #ff5555;
	}

	/* Scrollable Canvas */
	.tracks-scroll-viewport {
		flex: 1;
		min-width: 0;
		width: 100%;
		overflow-x: auto;
		overflow-y: hidden;
		position: relative;
		background: #040406;
	}

	.tracks-stage-canvas {
		height: 100%;
		position: relative;
		display: flex;
		flex-direction: column;
	}

	/* Magnetic Snapping Line */
	.timeline-snap-line {
		position: absolute;
		top: 0;
		bottom: 0;
		width: 1px;
		background: #fff;
		box-shadow: 0 0 8px var(--color-lime);
		z-index: 95;
		pointer-events: none;
	}

	.timeline-snap-line::after {
		content: 'SNAP';
		position: absolute;
		top: 24px;
		left: 3px;
		font-family: var(--font-mono);
		font-size: 0.5rem;
		color: var(--color-lime);
		font-weight: 700;
		background: #000;
		padding: 1px 3px;
		border-radius: 1px;
	}

	/* Track Lanes */
	.track-lane {
		height: 58px;
		border-bottom: 1px solid var(--border-subtle);
		position: relative;
		background: rgba(255, 255, 255, 0.01);
		display: flex;
		align-items: center;
	}

	.track-lane.lane-locked {
		background: repeating-linear-gradient(
			45deg,
			rgba(0, 0, 0, 0.2),
			rgba(0, 0, 0, 0.2) 8px,
			rgba(255, 255, 255, 0.015) 8px,
			rgba(255, 255, 255, 0.015) 16px
		);
	}

	.track-lane.lane-muted {
		opacity: 0.5;
	}

	/* Universal Clip Block Base */
	.timeline-clip-block {
		position: absolute;
		height: 48px;
		border-radius: var(--radius-xs);
		overflow: hidden;
		cursor: grab;
		display: flex;
		box-sizing: border-box;
		transition: border-color 0.1s ease, box-shadow 0.1s ease;
	}

	.timeline-clip-block:active {
		cursor: grabbing;
	}

	.timeline-clip-block.selected {
		outline: 1.5px solid var(--color-lime);
		box-shadow: 0 0 14px rgba(212, 255, 0, 0.3);
		z-index: 5;
	}

	.timeline-clip-block.locked {
		cursor: not-allowed;
	}

	/* Left & Right Trim Handles */
	.trim-handle {
		width: 7px;
		height: 100%;
		background: rgba(255, 255, 255, 0.15);
		position: absolute;
		top: 0;
		bottom: 0;
		z-index: 8;
		cursor: col-resize;
		transition: background 0.15s ease;
	}

	.trim-handle.left {
		left: 0;
		border-right: 1px solid rgba(0, 0, 0, 0.5);
	}

	.trim-handle.right {
		right: 0;
		border-left: 1px solid rgba(0, 0, 0, 0.5);
	}

	.timeline-clip-block:hover .trim-handle {
		background: rgba(212, 255, 0, 0.4);
	}

	.timeline-clip-block.selected .trim-handle {
		background: var(--color-lime);
	}

	/* Video Clip Styling */
	.video-clip-block {
		background: #10121a;
		border: 1px solid #1f2233;
	}

	.clip-content-body {
		flex: 1;
		display: flex;
		flex-direction: column;
		justify-content: space-between;
		padding: 3px 8px;
		overflow: hidden;
		pointer-events: none;
	}

	.clip-header-row {
		display: flex;
		align-items: center;
		gap: 0.35rem;
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		white-space: nowrap;
	}

	.clip-name-text {
		color: #e0e0e0;
		font-weight: 600;
		overflow: hidden;
		text-overflow: ellipsis;
	}

	.clip-duration-badge {
		color: var(--color-lime);
		margin-left: auto;
		background: rgba(0, 0, 0, 0.4);
		padding: 1px 4px;
		border-radius: 1px;
	}

	.clip-frames-strip {
		display: flex;
		gap: 2px;
		height: 22px;
		overflow: hidden;
		opacity: 0.7;
	}

	.film-frame-box {
		width: 32px;
		height: 100%;
		background: #090a10;
		border: 1px solid rgba(255, 255, 255, 0.05);
		display: flex;
		align-items: flex-end;
		padding: 1px 2px;
	}

	.frame-num {
		font-family: var(--font-mono);
		font-size: 0.45rem;
		color: var(--text-dim);
	}

	/* Audio Clip Styling & Waveform */
	.audio-clip-block {
		background: #0d1418;
		border: 1px solid #16262e;
	}

	.audio-body {
		justify-content: space-between;
	}

	.audio-header {
		color: #38bdf8;
	}

	.real-pcm-waveform {
		display: flex;
		align-items: center;
		gap: 1.5px;
		height: 26px;
		width: 100%;
		overflow: hidden;
	}

	.pcm-bar {
		width: 2px;
		background: #38bdf8;
		border-radius: 1px;
		min-height: 2px;
		flex-shrink: 0;
		opacity: 0.85;
	}

	.timeline-clip-block.selected .pcm-bar {
		background: var(--color-lime);
	}

	.waveform-status-row {
		display: flex;
		align-items: center;
		gap: 0.4rem;
		font-family: var(--font-mono);
		font-size: 0.5rem;
		color: #38bdf8;
		height: 26px;
	}

	.mini-spinner {
		width: 10px;
		height: 10px;
		border: 1.5px solid rgba(56, 189, 248, 0.2);
		border-top-color: #38bdf8;
		border-radius: 50%;
		animation: spin 0.8s linear infinite;
	}

	@keyframes spin {
		from { transform: rotate(0deg); }
		to { transform: rotate(360deg); }
	}

	/* Caption Clip Styling */
	.caption-clip-block {
		background: rgba(212, 255, 0, 0.08);
		border: 1px solid rgba(212, 255, 0, 0.3);
		align-items: center;
	}

	.caption-clip-block.active-playback {
		background: rgba(212, 255, 0, 0.2);
		border-color: var(--color-lime);
	}

	.caption-body {
		justify-content: center;
	}

	.caption-text-content {
		font-family: var(--font-mono);
		font-size: 0.625rem;
		font-weight: 600;
		color: var(--color-lime);
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.caption-clip-block.active-playback .caption-text-content {
		color: #fff;
		text-shadow: 0 0 8px var(--color-lime);
	}
</style>
