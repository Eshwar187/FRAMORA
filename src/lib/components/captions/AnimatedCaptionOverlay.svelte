<script lang="ts">
	import type { CaptionStyleSettings, CaptionSegment } from '$lib/types/editor';
	import { getChunkedWords } from '$lib/data/captionPresets';

	interface Props {
		caption: {
			segment: CaptionSegment;
			activeWordIndex: number;
		};
		style: CaptionStyleSettings;
		currentTime: number;
	}

	let { caption, style, currentTime }: Props = $props();

	// Calculate words to display based on maxWordsPerGroup
	const chunkInfo = $derived.by(() => {
		const words = caption.segment.words || [];
		return getChunkedWords(words, caption.activeWordIndex, style.maxWordsPerGroup);
	});

	// Normalize animation preset (supporting legacy aliases)
	const activePreset = $derived.by(() => {
		const p = style.animationPreset;
		if (p === 'karaoke') return 'word-highlight';
		if (p === 'spring') return 'kinetic-word';
		if (p === 'box') return 'bold-emphasis';
		return p || 'word-highlight';
	});

	// Compute CSS text-stroke style
	const strokeStyle = $derived.by(() => {
		if (!style.strokeWidth || style.strokeWidth <= 0) return 'none';
		return `${style.strokeWidth}px ${style.strokeColor || '#000000'}`;
	});

	// Compute CSS text-shadow style
	const shadowStyle = $derived.by(() => {
		if (!style.textShadow) return 'none';
		const blur = style.shadowBlur ?? 12;
		const dist = style.shadowDistance ?? 2;
		const color = style.shadowColor || '#000000';
		const op = style.shadowOpacity ?? 0.85;
		// Hex to rgba if hex
		let rgba = color;
		if (color.startsWith('#') && color.length === 7) {
			const r = parseInt(color.slice(1, 3), 16);
			const g = parseInt(color.slice(3, 5), 16);
			const b = parseInt(color.slice(5, 7), 16);
			rgba = `rgba(${r}, ${g}, ${b}, ${op})`;
		}
		return `0 ${dist}px ${blur}px ${rgba}, 0 0 18px rgba(0,0,0,0.5)`;
	});

	const boxBgStyle = $derived.by(() => {
		const bg = (style.boxBackground || '').trim();
		if (!bg || bg === 'transparent' || bg === 'none') return 'transparent';
		const op = style.backgroundOpacity ?? 0.7;
		if (op <= 0) return 'transparent';
		if (bg.startsWith('#') && bg.length === 7) {
			const r = parseInt(bg.slice(1, 3), 16);
			const g = parseInt(bg.slice(3, 5), 16);
			const b = parseInt(bg.slice(5, 7), 16);
			return `rgba(${r}, ${g}, ${b}, ${op})`;
		}
		return bg;
	});

	// Typewriter cursor blink
	let cursorVisible = $state(true);
	$effect(() => {
		if (activePreset !== 'typewriter') return;
		const timer = setInterval(() => {
			cursorVisible = !cursorVisible;
		}, 400);
		return () => clearInterval(timer);
	});
</script>

<div
	class="animated-caption-container"
	style="
		top: {style.positionY}%;
		left: {style.positionX ?? 50}%;
		transform: translate(-50%, -50%);
		justify-content: {style.textAlign === 'left' ? 'flex-start' : style.textAlign === 'right' ? 'flex-end' : 'center'};
	"
	aria-live="polite"
>
	<div
		class="caption-frame preset-{activePreset}"
		style="
			font-family: {style.fontFamily};
			font-size: {style.fontSize}px;
			font-weight: {style.fontWeight};
			letter-spacing: {style.letterSpacing};
			line-height: {style.lineHeight ?? 1.15};
			text-transform: {style.textTransform};
			text-align: {style.textAlign};
			background: {boxBgStyle};
			padding: {boxBgStyle !== 'transparent' ? '0.28em 0.65em' : '0'};
			border-radius: {boxBgStyle !== 'transparent' ? '0.35em' : '0'};
			-webkit-text-stroke: {strokeStyle};
			text-shadow: {shadowStyle};
		"
	>
		{#if chunkInfo.words.length > 0}
			<!-- Words Rendering with Distinct Animation Treatments -->
			{#each chunkInfo.words as w, idx}
				{@const isCurrentWord = idx === chunkInfo.activeWordInGroupIndex}
				{@const isPastWord = idx < chunkInfo.activeWordInGroupIndex}
				{@const isFutureWord = idx > chunkInfo.activeWordInGroupIndex}

				<!-- 1. Preset: Word Highlight -->
				{#if activePreset === 'word-highlight'}
					<span
						class="token token-highlight"
						class:active={isCurrentWord}
						style="
							color: {isCurrentWord ? style.highlightColor : style.color};
							transform: {isCurrentWord ? 'scale(1.10)' : 'scale(1.0)'};
						"
					>
						{w.word}{' '}
					</span>

				<!-- 2. Preset: Kinetic Word Entrance -->
				{:else if activePreset === 'kinetic-word'}
					<span
						class="token token-kinetic"
						class:active={isCurrentWord}
						class:past={isPastWord}
						class:future={isFutureWord}
						style="
							color: {isCurrentWord ? style.highlightColor : style.color};
						"
					>
						{w.word}{' '}
					</span>

				<!-- 3. Preset: Bold Emphasis (Box Badge) -->
				{:else if activePreset === 'bold-emphasis'}
					<span
						class="token token-emphasis"
						class:active={isCurrentWord}
						style="
							background: {isCurrentWord ? style.highlightColor : 'transparent'};
							color: {isCurrentWord ? '#000000' : style.color};
							-webkit-text-stroke: {isCurrentWord ? '0px' : strokeStyle};
						"
					>
						{w.word}{' '}
					</span>

				<!-- 4. Preset: Clean Subtitles (Broadcast Minimal) -->
				{:else if activePreset === 'clean-subtitles'}
					<span
						class="token token-clean"
						class:active={isCurrentWord}
						style="
							color: {isCurrentWord ? style.highlightColor : style.color};
							opacity: {isCurrentWord ? 1 : 0.75};
						"
					>
						{w.word}{' '}
					</span>

				<!-- 5. Preset: Typewriter Reveal -->
				{:else if activePreset === 'typewriter'}
					{#if !isFutureWord}
						<span
							class="token token-typewriter"
							class:active={isCurrentWord}
							style="
								color: {isCurrentWord ? style.highlightColor : style.color};
							"
						>
							{w.word}
							{#if isCurrentWord && cursorVisible}
								<span class="typewriter-cursor" style="color: {style.highlightColor};">█</span>
							{/if}
							{' '}
						</span>
					{/if}
				{/if}
			{/each}
		{:else}
			<!-- Fallback when segment has no word breakdown -->
			<span style="color: {style.highlightColor};">
				{caption.segment.text}
			</span>
		{/if}
	</div>
</div>

<style>
	.animated-caption-container {
		position: absolute;
		left: 0;
		right: 0;
		transform: translateY(-50%);
		display: flex;
		padding: 0 1.25rem;
		pointer-events: none;
		z-index: 10;
		transition: top 0.15s ease-out;
	}

	.caption-frame {
		max-width: 90%;
		line-height: 1.15;
		word-break: break-word;
		position: relative;
	}

	.token {
		display: inline-block;
		padding: 0 2px;
		vertical-align: baseline;
	}

	/* Preset 1: Word Highlight */
	.token-highlight {
		transition: transform 0.12s cubic-bezier(0.16, 1, 0.3, 1), color 0.12s ease-out;
	}

	.token-highlight.active {
		filter: drop-shadow(0 0 10px rgba(212, 255, 0, 0.4));
	}

	/* Preset 2: Kinetic Word Entrance */
	.token-kinetic {
		transition: all 0.24s cubic-bezier(0.34, 1.56, 0.64, 1);
	}

	.token-kinetic.future {
		opacity: 0;
		transform: translateY(16px) scale(0.85);
		filter: blur(4px);
	}

	.token-kinetic.active {
		opacity: 1;
		transform: translateY(0) scale(1.18) rotate(-1deg);
		filter: blur(0);
	}

	.token-kinetic.past {
		opacity: 0.9;
		transform: translateY(0) scale(1.0);
		filter: blur(0);
	}

	/* Preset 3: Bold Emphasis */
	.preset-bold-emphasis {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: center;
		gap: 4px;
	}

	.token-emphasis {
		border-radius: 4px;
		padding: 2px 6px;
		transition: all 0.12s cubic-bezier(0.16, 1, 0.3, 1);
	}

	.token-emphasis.active {
		transform: scale(1.12);
		box-shadow: 0 4px 16px rgba(0, 0, 0, 0.8);
		font-weight: 900;
	}

	/* Preset 4: Clean Subtitles (Frosted broadcast backing) */
	.preset-clean-subtitles {
		background: rgba(0, 0, 0, 0.72);
		backdrop-filter: blur(12px);
		border: 1px solid rgba(255, 255, 255, 0.12);
		padding: 8px 18px;
		border-radius: 6px;
		box-shadow: 0 8px 24px rgba(0, 0, 0, 0.6);
	}

	.token-clean {
		transition: color 0.15s ease, opacity 0.15s ease;
	}

	.token-clean.active {
		text-decoration: underline;
		text-decoration-thickness: 2px;
		text-underline-offset: 4px;
	}

	/* Preset 5: Typewriter Reveal */
	.preset-typewriter {
		background: rgba(5, 5, 10, 0.85);
		border: 1px solid rgba(0, 240, 255, 0.3);
		padding: 8px 14px;
		border-radius: 4px;
		box-shadow: 0 0 20px rgba(0, 240, 255, 0.15);
	}

	.token-typewriter {
		letter-spacing: 0.05em;
	}

	.typewriter-cursor {
		display: inline-block;
		margin-left: 2px;
		font-size: 0.85em;
		vertical-align: baseline;
	}
</style>
