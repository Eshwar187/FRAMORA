<script lang="ts">
	import { editor } from '$lib/stores/editorStore.svelte';
	import { formatDuration } from '$lib/utils/audioWaveform';

	interface Props {
		totalWidth: number;
	}

	let { totalWidth }: Props = $props();

	// Calculate tick intervals based on zoom level (pixels per second)
	let majorIntervalSeconds = $derived.by(() => {
		if (editor.timelineZoom >= 80) return 1; // tick every second
		if (editor.timelineZoom >= 35) return 2; // tick every 2 seconds
		if (editor.timelineZoom >= 15) return 5; // tick every 5 seconds
		return 10; // tick every 10 seconds
	});

	let numTicks = $derived(Math.ceil((editor.duration || 30) / majorIntervalSeconds) + 2);

	function handleRulerClick(e: MouseEvent) {
		const rect = (e.currentTarget as HTMLElement).getBoundingClientRect();
		const clickX = e.clientX - rect.left;
		const targetSeconds = editor.pixelsToTime(clickX);
		editor.seek(targetSeconds);
	}
</script>

<!-- svelte-ignore a11y_click_events_have_key_events -->
<!-- svelte-ignore a11y_no_static_element_interactions -->
<div
	class="timeline-ruler"
	style="width: {Math.max(totalWidth, 1200)}px;"
	onclick={handleRulerClick}
>
	{#each Array(numTicks) as _, i}
		{@const sec = i * majorIntervalSeconds}
		{@const xPos = editor.timeToPixels(sec)}
		{#if xPos <= totalWidth + 100}
			<div class="ruler-major-tick" style="left: {xPos}px;">
				<span class="tick-mark"></span>
				<span class="tick-label">{formatDuration(sec)}</span>
			</div>
			<!-- Minor sub-ticks -->
			{#if majorIntervalSeconds > 1}
				<div class="ruler-minor-tick" style="left: {editor.timeToPixels(sec + majorIntervalSeconds / 2)}px;">
					<span class="minor-mark"></span>
				</div>
			{/if}
		{/if}
	{/each}
</div>

<style>
	.timeline-ruler {
		height: 24px;
		background: #08080c;
		border-bottom: 1px solid var(--border-subtle);
		position: relative;
		cursor: pointer;
		user-select: none;
	}

	.ruler-major-tick {
		position: absolute;
		top: 0;
		bottom: 0;
		display: flex;
		flex-direction: column;
		justify-content: flex-end;
		pointer-events: none;
	}

	.tick-mark {
		width: 1px;
		height: 8px;
		background: var(--text-dim);
	}

	.tick-label {
		position: absolute;
		top: 3px;
		left: 4px;
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		color: var(--text-muted);
		white-space: nowrap;
	}

	.ruler-minor-tick {
		position: absolute;
		bottom: 0;
		pointer-events: none;
	}

	.minor-mark {
		display: block;
		width: 1px;
		height: 4px;
		background: rgba(255, 255, 255, 0.08);
	}
</style>
