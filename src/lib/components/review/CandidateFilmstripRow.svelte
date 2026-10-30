<script lang="ts">
	import type { CandidateClip } from '$lib/types/review';
	import { review } from '$lib/stores/reviewStore.svelte';
	import { formatDuration } from '$lib/utils/audioWaveform';
	import { 
		Play, Pause, Flame, Clock, Scissors, AlertTriangle, 
		RotateCcw, Sparkles, Check, ChevronRight, HelpCircle
	} from 'lucide-svelte';

	interface Props {
		candidate: CandidateClip;
		index: number;
	}

	let { candidate, index }: Props = $props();

	const isCurrentPreview = $derived(review.activePreviewId === candidate.id);
	const isPlaying = $derived(isCurrentPreview && review.isPreviewPlaying);

	let isTrimExpanded = $state(false);

	function formatSecondsPrecise(sec: number): string {
		const m = Math.floor(sec / 60);
		const s = (sec % 60).toFixed(1);
		const mm = m < 10 ? `0${m}` : `${m}`;
		const ss = parseFloat(s) < 10 ? `0${s}` : `${s}`;
		return `${mm}:${ss}`;
	}

	function handlePreviewToggle(e: MouseEvent) {
		e.stopPropagation();
		if (isCurrentPreview) {
			review.togglePreviewPlay();
		} else {
			review.setPreviewCandidate(candidate.id, true);
		}
	}

	function handleStartStep(delta: number) {
		review.adjustClipBounds(candidate.id, candidate.start + delta, candidate.end);
	}

	function handleEndStep(delta: number) {
		review.adjustClipBounds(candidate.id, candidate.start, candidate.end + delta);
	}

	function handleStartRange(e: Event) {
		const target = e.target as HTMLInputElement;
		const val = parseFloat(target.value);
		review.adjustClipBounds(candidate.id, val, candidate.end);
	}

	function handleEndRange(e: Event) {
		const target = e.target as HTMLInputElement;
		const val = parseFloat(target.value);
		review.adjustClipBounds(candidate.id, candidate.start, val);
	}
</script>

<!-- Filmstrip Candidate Row -->
<div 
	class="candidate-row"
	class:is-active-preview={isCurrentPreview}
	class:is-selected={candidate.isSelected}
	class:has-overlap={candidate.overlapWithIds.length > 0}
	onclick={() => review.setPreviewCandidate(candidate.id, false)}
	role="button"
	tabindex="0"
	onkeydown={(e) => e.key === 'Enter' && review.setPreviewCandidate(candidate.id, false)}
>
	<!-- Column 1: Checkbox Selection -->
	<div class="col-select" onclick={(e) => e.stopPropagation()} role="presentation">
		<input
			type="checkbox"
			checked={candidate.isSelected}
			onchange={() => review.toggleSelect(candidate.id)}
			class="selection-checkbox"
			aria-label="Select clip for timeline export"
		/>
	</div>

	<!-- Column 2: Filmstrip Thumbnail & Quick Play Action -->
	<div class="col-thumbnail">
		<div class="thumbnail-aspect-box">
			<!-- Video Frame Preview / Filmstrip representation -->
			<div class="filmstrip-sprockets top"></div>
			<div class="filmstrip-canvas">
				<div class="filmstrip-inner-glow"></div>
				<!-- Play Overlay -->
				<button
					type="button"
					class="thumb-play-btn"
					class:active={isPlaying}
					onclick={handlePreviewToggle}
					title={isPlaying ? 'Pause preview' : 'Play preview'}
					aria-label={isPlaying ? 'Pause preview' : 'Play preview'}
				>
					{#if isPlaying}
						<Pause size={14} />
					{:else}
						<Play size={14} class="play-icon-offset" />
					{/if}
				</button>
				<!-- Index number -->
				<span class="clip-index-stamp">#{index + 1}</span>
			</div>
			<div class="filmstrip-sprockets bottom"></div>
		</div>
	</div>

	<!-- Column 3: Primary Content & Editorial Transcripts -->
	<div class="col-content">
		<!-- Top Badges Row -->
		<div class="content-header-row">
			<div class="title-and-rank">
				<h3 class="candidate-title">{candidate.title}</h3>

				<!-- Ranking Score Badge -->
				{#if candidate.viralScore !== undefined}
					<button
						type="button"
						class="viral-score-pill"
						onclick={(e) => {
							e.stopPropagation();
							review.openRationale(candidate);
						}}
						title="Click to view AI rationale"
					>
						<Flame size={12} class="flame-icon" />
						<span class="score-digits">{candidate.viralScore}%</span>
						<span class="score-type">VIRAL INTENT</span>
						<HelpCircle size={10} class="info-icon" />
					</button>
				{:else}
					<span class="unranked-pill">UNRANKED</span>
				{/if}

				<!-- Overlap Flag Warning -->
				{#if candidate.overlapWithIds.length > 0}
					<div class="overlap-warning-pill" title="This candidate shares temporal range with other clips">
						<AlertTriangle size={11} />
						<span>Overlaps ({candidate.overlapWithIds.length})</span>
					</div>
				{/if}

				<!-- Adjusted Boundaries Pill -->
				{#if candidate.isAdjusted}
					<span class="adjusted-pill" title="Trim points manually modified">
						MODIFIED
					</span>
				{/if}
			</div>

			<!-- Time Range Telemetry -->
			<div class="time-telemetry-box">
				<span class="time-range-text">
					{formatSecondsPrecise(candidate.start)} → {formatSecondsPrecise(candidate.end)}
				</span>
				<span class="duration-badge">{candidate.duration.toFixed(1)}s</span>
			</div>
		</div>

		<!-- Hook Quote Quote & Transcript Excerpt -->
		<div class="quote-container">
			<p class="hook-statement">"{candidate.hookText}"</p>
			<p class="transcript-excerpt">{candidate.transcriptExcerpt}</p>
		</div>

		<!-- Rationale Brief Snippet -->
		<div class="rationale-line">
			<span class="rationale-kicker">WHY IDENTIFIED:</span>
			<span class="rationale-text">{candidate.rankingRationale}</span>
		</div>

		<!-- Interactive In/Out Trim Sliders Drawer -->
		{#if isTrimExpanded}
			<div class="trim-editor-drawer" onclick={(e) => e.stopPropagation()} role="presentation">
				<div class="trim-header">
					<span class="trim-title">FINE-TUNE CLIP BOUNDARIES (SOURCE DURATION: {review.sourceDuration.toFixed(1)}s)</span>
					{#if candidate.isAdjusted}
						<button
							type="button"
							class="reset-bounds-btn"
							onclick={() => review.resetClipBounds(candidate.id)}
							title="Restore model's original timestamps"
						>
							<RotateCcw size={11} />
							<span>Reset to Model Output</span>
						</button>
					{/if}
				</div>

				<div class="trim-controls-grid">
					<!-- In Point (Start) -->
					<div class="trim-point-control">
						<div class="point-label-row">
							<span class="point-name">IN POINT (START)</span>
							<span class="point-val">{formatSecondsPrecise(candidate.start)}</span>
						</div>
						<div class="stepper-row">
							<button type="button" class="step-btn" onclick={() => handleStartStep(-0.5)}>-0.5s</button>
							<button type="button" class="step-btn" onclick={() => handleStartStep(-0.1)}>-0.1s</button>
							<input
								type="range"
								min="0"
								max={candidate.end - 1.0}
								step="0.1"
								value={candidate.start}
								oninput={handleStartRange}
								class="trim-range-slider"
							/>
							<button type="button" class="step-btn" onclick={() => handleStartStep(0.1)}>+0.1s</button>
							<button type="button" class="step-btn" onclick={() => handleStartStep(0.5)}>+0.5s</button>
						</div>
					</div>

					<!-- Out Point (End) -->
					<div class="trim-point-control">
						<div class="point-label-row">
							<span class="point-name">OUT POINT (END)</span>
							<span class="point-val">{formatSecondsPrecise(candidate.end)}</span>
						</div>
						<div class="stepper-row">
							<button type="button" class="step-btn" onclick={() => handleEndStep(-0.5)}>-0.5s</button>
							<button type="button" class="step-btn" onclick={() => handleEndStep(-0.1)}>-0.1s</button>
							<input
								type="range"
								min={candidate.start + 1.0}
								max={review.sourceDuration}
								step="0.1"
								value={candidate.end}
								oninput={handleEndRange}
								class="trim-range-slider"
							/>
							<button type="button" class="step-btn" onclick={() => handleEndStep(0.1)}>+0.1s</button>
							<button type="button" class="step-btn" onclick={() => handleEndStep(0.5)}>+0.5s</button>
						</div>
					</div>
				</div>
			</div>
		{/if}
	</div>

	<!-- Column 4: Quick Action Utilities -->
	<div class="col-actions" onclick={(e) => e.stopPropagation()} role="presentation">
		<button
			type="button"
			class="action-pill-btn"
			class:active={isTrimExpanded}
			onclick={() => (isTrimExpanded = !isTrimExpanded)}
			title="Adjust in/out boundaries"
		>
			<Scissors size={12} />
			<span>{isTrimExpanded ? 'Done' : 'Trim'}</span>
		</button>

		<button
			type="button"
			class="action-pill-btn preview-trigger-btn"
			class:active={isCurrentPreview}
			onclick={handlePreviewToggle}
			title={isPlaying ? 'Pause preview' : 'Preview clip in player'}
		>
			{#if isPlaying}
				<Pause size={12} />
				<span>Playing</span>
			{:else}
				<Play size={12} />
				<span>Preview</span>
			{/if}
		</button>
	</div>
</div>

<style>
	.candidate-row {
		display: grid;
		grid-template-columns: 36px 90px 1fr auto;
		gap: 0.85rem;
		align-items: flex-start;
		background: #09090e;
		border: 1px solid var(--border-medium);
		border-radius: 4px;
		padding: 0.85rem;
		transition: all 0.15s ease;
		cursor: pointer;
		position: relative;
	}

	.candidate-row:hover {
		background: #0d0d14;
		border-color: #333344;
	}

	.candidate-row.is-active-preview {
		border-color: var(--color-lime);
		background: #0d0f14;
		box-shadow: inset 2px 0 0 var(--color-lime), 0 0 16px rgba(212, 255, 0, 0.06);
	}

	.candidate-row.is-selected {
		border-left: 3px solid var(--color-lime);
	}

	/* Col 1: Selection */
	.col-select {
		display: flex;
		justify-content: center;
		padding-top: 0.25rem;
	}

	.selection-checkbox {
		width: 17px;
		height: 17px;
		accent-color: var(--color-lime);
		cursor: pointer;
	}

	/* Col 2: Filmstrip Thumbnail */
	.col-thumbnail {
		width: 90px;
	}

	.thumbnail-aspect-box {
		width: 100%;
		height: 80px;
		background: #000;
		border-radius: 3px;
		overflow: hidden;
		display: flex;
		flex-direction: column;
		border: 1px solid var(--border-subtle);
		position: relative;
	}

	.filmstrip-sprockets {
		height: 7px;
		background-image: repeating-linear-gradient(
			90deg,
			#1a1a24 0px,
			#1a1a24 5px,
			#050508 5px,
			#050508 10px
		);
	}

	.filmstrip-canvas {
		flex: 1;
		background: linear-gradient(135deg, #151522 0%, #0a0a10 100%);
		display: flex;
		align-items: center;
		justify-content: center;
		position: relative;
	}

	.filmstrip-inner-glow {
		position: absolute;
		inset: 0;
		background: radial-gradient(circle at center, rgba(212, 255, 0, 0.08) 0%, transparent 70%);
	}

	.thumb-play-btn {
		width: 30px;
		height: 30px;
		border-radius: 50%;
		background: rgba(0, 0, 0, 0.7);
		border: 1px solid rgba(255, 255, 255, 0.2);
		color: #fff;
		display: flex;
		align-items: center;
		justify-content: center;
		cursor: pointer;
		z-index: 2;
		transition: all 0.15s ease;
	}

	.thumb-play-btn:hover,
	.thumb-play-btn.active {
		background: var(--color-lime);
		border-color: var(--color-lime);
		color: #000;
		transform: scale(1.08);
	}

	:global(.play-icon-offset) {
		margin-left: 2px;
	}

	.clip-index-stamp {
		position: absolute;
		bottom: 2px;
		left: 4px;
		font-family: var(--font-mono);
		font-size: 0.5rem;
		font-weight: 800;
		color: var(--text-muted);
		z-index: 2;
	}

	/* Col 3: Content */
	.col-content {
		display: flex;
		flex-direction: column;
		gap: 0.4rem;
	}

	.content-header-row {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 0.75rem;
		flex-wrap: wrap;
	}

	.title-and-rank {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		flex-wrap: wrap;
	}

	.candidate-title {
		font-family: var(--font-display);
		font-size: 0.9375rem;
		font-weight: 700;
		color: #fff;
		margin: 0;
	}

	.viral-score-pill {
		display: inline-flex;
		align-items: center;
		gap: 0.3rem;
		background: rgba(212, 255, 0, 0.1);
		border: 1px solid rgba(212, 255, 0, 0.3);
		color: var(--color-lime);
		font-family: var(--font-mono);
		font-size: 0.625rem;
		font-weight: 800;
		padding: 2px 7px;
		border-radius: 3px;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.viral-score-pill:hover {
		background: rgba(212, 255, 0, 0.2);
		border-color: var(--color-lime);
	}

	:global(.flame-icon) {
		color: var(--color-lime);
	}

	.score-type {
		font-size: 0.5rem;
		opacity: 0.8;
	}

	:global(.info-icon) {
		opacity: 0.6;
		margin-left: 2px;
	}

	.unranked-pill {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		color: var(--text-muted);
		border: 1px solid var(--border-subtle);
		padding: 1px 6px;
		border-radius: 3px;
	}

	.overlap-warning-pill {
		display: inline-flex;
		align-items: center;
		gap: 0.3rem;
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		font-weight: 700;
		color: #ffaa00;
		background: rgba(255, 170, 0, 0.1);
		border: 1px solid rgba(255, 170, 0, 0.35);
		padding: 2px 6px;
		border-radius: 3px;
	}

	.adjusted-pill {
		font-family: var(--font-mono);
		font-size: 0.5rem;
		font-weight: 800;
		color: #60a5fa;
		background: rgba(96, 165, 250, 0.1);
		border: 1px solid rgba(96, 165, 250, 0.3);
		padding: 1px 5px;
		border-radius: 3px;
	}

	.time-telemetry-box {
		display: flex;
		align-items: center;
		gap: 0.45rem;
		font-family: var(--font-mono);
		font-size: 0.6875rem;
	}

	.time-range-text {
		color: var(--text-secondary);
	}

	.duration-badge {
		color: var(--color-lime);
		background: #0f1218;
		border: 1px solid var(--border-medium);
		padding: 2px 6px;
		border-radius: 3px;
		font-weight: 700;
	}

	/* Quotes & Transcripts */
	.quote-container {
		display: flex;
		flex-direction: column;
		gap: 0.2rem;
	}

	.hook-statement {
		font-family: var(--font-display);
		font-size: 0.8125rem;
		color: var(--color-lime);
		font-weight: 600;
		margin: 0;
	}

	.transcript-excerpt {
		font-family: var(--font-body);
		font-size: 0.75rem;
		line-height: 1.4;
		color: var(--text-secondary);
		margin: 0;
	}

	.rationale-line {
		font-family: var(--font-mono);
		font-size: 0.625rem;
		color: var(--text-muted);
		display: flex;
		align-items: center;
		gap: 0.4rem;
	}

	.rationale-kicker {
		font-weight: 700;
		color: #777788;
	}

	.rationale-text {
		color: #aaaaaa;
	}

	/* Trim Controls Drawer */
	.trim-editor-drawer {
		background: #050508;
		border: 1px solid var(--border-subtle);
		border-radius: 4px;
		padding: 0.65rem 0.85rem;
		margin-top: 0.4rem;
		display: flex;
		flex-direction: column;
		gap: 0.5rem;
	}

	.trim-header {
		display: flex;
		align-items: center;
		justify-content: space-between;
	}

	.trim-title {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		color: var(--text-muted);
		font-weight: 700;
		letter-spacing: 0.06em;
	}

	.reset-bounds-btn {
		background: transparent;
		border: 1px solid var(--border-subtle);
		color: var(--text-secondary);
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		display: inline-flex;
		align-items: center;
		gap: 0.3rem;
		padding: 2px 6px;
		border-radius: 3px;
		cursor: pointer;
	}

	.reset-bounds-btn:hover {
		color: var(--color-lime);
		border-color: var(--color-lime);
	}

	.trim-controls-grid {
		display: grid;
		grid-template-columns: 1fr 1fr;
		gap: 0.85rem;
	}

	.trim-point-control {
		display: flex;
		flex-direction: column;
		gap: 0.25rem;
	}

	.point-label-row {
		display: flex;
		justify-content: space-between;
		font-family: var(--font-mono);
		font-size: 0.5625rem;
	}

	.point-name {
		color: var(--text-muted);
	}

	.point-val {
		color: var(--color-lime);
		font-weight: 700;
	}

	.stepper-row {
		display: flex;
		align-items: center;
		gap: 0.3rem;
	}

	.step-btn {
		background: #11111a;
		border: 1px solid var(--border-subtle);
		color: var(--text-secondary);
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		padding: 3px 6px;
		border-radius: 3px;
		cursor: pointer;
	}

	.step-btn:hover {
		color: #fff;
		border-color: var(--border-medium);
	}

	.trim-range-slider {
		flex: 1;
		accent-color: var(--color-lime);
		cursor: pointer;
	}

	/* Col 4: Action Buttons */
	.col-actions {
		display: flex;
		flex-direction: column;
		gap: 0.4rem;
		align-items: flex-end;
	}

	.action-pill-btn {
		background: #111118;
		border: 1px solid var(--border-subtle);
		color: var(--text-secondary);
		font-family: var(--font-mono);
		font-size: 0.625rem;
		font-weight: 700;
		padding: 4px 8px;
		border-radius: 4px;
		display: inline-flex;
		align-items: center;
		gap: 0.35rem;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.action-pill-btn:hover {
		color: #fff;
		border-color: var(--border-medium);
	}

	.action-pill-btn.active {
		color: var(--color-lime);
		background: rgba(212, 255, 0, 0.1);
		border-color: var(--color-lime);
	}

	@media (max-width: 768px) {
		.candidate-row {
			grid-template-columns: 28px 70px 1fr;
		}
		.col-actions {
			grid-column: 3;
			flex-direction: row;
			justify-content: flex-end;
		}
		.trim-controls-grid {
			grid-template-columns: 1fr;
		}
	}
</style>
