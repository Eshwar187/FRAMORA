<script lang="ts">
	import { editor } from '$lib/stores/editorStore.svelte';
	import { formatTimecode } from '$lib/utils/audioWaveform';

	interface Props {
		timelineScrollLeft: number;
		containerLeft: number;
	}

	let { timelineScrollLeft, containerLeft }: Props = $props();

	let isDragging = $state(false);
	let playheadPixelX = $derived(editor.timeToPixels(editor.currentTime));

	function handleMouseDown(e: MouseEvent) {
		e.stopPropagation();
		e.preventDefault();
		isDragging = true;

		function onMouseMove(moveEvent: MouseEvent) {
			if (!isDragging) return;
			const targetX = moveEvent.clientX - containerLeft + timelineScrollLeft;
			let newSeconds = editor.pixelsToTime(targetX);
			if (editor.isSnappingEnabled) {
				const snap = editor.findSnapPosition(newSeconds);
				if (snap.didSnap) {
					newSeconds = snap.snappedTime;
				}
			}
			editor.seek(newSeconds);
		}

		function onMouseUp() {
			isDragging = false;
			editor.clearSnapLine();
			window.removeEventListener('mousemove', onMouseMove);
			window.removeEventListener('mouseup', onMouseUp);
		}

		window.addEventListener('mousemove', onMouseMove);
		window.addEventListener('mouseup', onMouseUp);
	}
</script>

<div
	class="playhead-component"
	class:dragging={isDragging}
	style="left: {playheadPixelX}px;"
>
	<!-- Draggable Playhead Header Tag -->
	<!-- svelte-ignore a11y_no_static_element_interactions -->
	<div
		class="playhead-handle"
		onmousedown={handleMouseDown}
		title="Drag to Scrub Playhead (Snaps to clip boundaries when snapping is active)"
	>
		<div class="handle-flag">
			<span>{formatTimecode(editor.currentTime, 30)}</span>
		</div>
		<div class="handle-pointer"></div>
	</div>

	<!-- Vertical Razor Needle Line Through All Tracks -->
	<div class="playhead-needle-line"></div>
</div>

<style>
	.playhead-component {
		position: absolute;
		top: 0;
		bottom: 0;
		width: 1px;
		z-index: 100;
		pointer-events: none;
		transform: translateX(-50%);
	}

	.playhead-handle {
		position: absolute;
		top: -1px;
		left: 50%;
		transform: translateX(-50%);
		display: flex;
		flex-direction: column;
		align-items: center;
		cursor: ew-resize;
		pointer-events: auto;
		z-index: 102;
	}

	.handle-flag {
		background: var(--color-lime);
		color: #000;
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		font-weight: 700;
		padding: 1px 4px;
		border-radius: 1px;
		white-space: nowrap;
		box-shadow: 0 2px 6px rgba(0, 0, 0, 0.8);
		user-select: none;
	}

	.handle-pointer {
		width: 0;
		height: 0;
		border-left: 4px solid transparent;
		border-right: 4px solid transparent;
		border-top: 5px solid var(--color-lime);
	}

	.playhead-needle-line {
		position: absolute;
		top: 22px;
		bottom: 0;
		left: 50%;
		width: 1.5px;
		background: var(--color-lime);
		box-shadow: 0 0 6px rgba(212, 255, 0, 0.6);
	}

	.playhead-component.dragging .playhead-needle-line {
		background: #fff;
		box-shadow: 0 0 10px rgba(212, 255, 0, 0.9);
	}
</style>
