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
			const newSeconds = editor.pixelsToTime(targetX);
			editor.seek(newSeconds);
		}

		function onMouseUp() {
			isDragging = false;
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
		title="Drag to Scrub Playhead"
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
	}

	.handle-pointer {
		width: 0;
		height: 0;
		border-left: 4px solid transparent;
		border-right: 4px solid transparent;
		border-top: 5px solid var(--color-lime);
	}

	.playhead-needle-line {
		width: 1.5px;
		height: 100%;
		background: var(--color-lime);
		box-shadow: 0 0 8px var(--color-lime);
	}

	.playhead-component.dragging .playhead-needle-line {
		background: #ffffff;
		box-shadow: 0 0 12px #ffffff;
	}
</style>
