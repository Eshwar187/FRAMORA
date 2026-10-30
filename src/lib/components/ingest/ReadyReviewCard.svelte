<script lang="ts">
	import { ingest } from '$lib/stores/ingestStore.svelte';
	import { formatDuration } from '$lib/utils/audioWaveform';
	import { 
		Film, CheckCircle2, ArrowRight, Type, Flame, 
		Sparkles, Volume2, Video
	} from 'lucide-svelte';

	const result = $derived(ingest.result);
</script>

{#if result}
	<div class="ready-review-card">
		<div class="card-header">
			<div class="header-badge">
				<CheckCircle2 size={16} class="check-icon" />
				<span>INGESTION PIPELINE COMPLETE</span>
			</div>
			<span class="header-id">{result.clip.id}</span>
		</div>

		<div class="card-body">
			<!-- Video Master Snapshot Meta -->
			<div class="master-meta-row">
				<div class="clip-avatar">
					<Video size={24} class="clip-icon" />
				</div>

				<div class="clip-text-col">
					<h4 class="clip-title" title={result.clip.name}>{result.clip.name}</h4>
					<div class="clip-tags-row">
						<span class="tag-pill">{result.clip.width}×{result.clip.height}</span>
						<span class="tag-pill">{result.clip.fps} FPS</span>
						<span class="tag-pill">{result.clip.fileSize}</span>
						<span class="tag-pill duration">{formatDuration(result.clip.duration)}</span>
					</div>
				</div>
			</div>

			<!-- Pipeline Artifacts Stats Grid -->
			<div class="artifacts-stats-grid">
				<div class="stat-box">
					<div class="stat-top">
						<Type size={14} class="stat-icon" />
						<span class="stat-label">Captions Synchronized</span>
					</div>
					<div class="stat-val">{result.captions.length} Segments</div>
					<div class="stat-sub">Phoneme lip-sync locked</div>
				</div>

				<div class="stat-box">
					<div class="stat-top">
						<Flame size={14} class="stat-icon flame" />
						<span class="stat-label">AI Hooks Extracted</span>
					</div>
					<div class="stat-val">
						{result.highlights.length} Clips
						{#if result.highlights[0]}
							<span class="score-tag">({result.highlights[0].viralScore}% Hook)</span>
						{/if}
					</div>
					<div class="stat-sub">High semantic retention</div>
				</div>

				<div class="stat-box">
					<div class="stat-top">
						<Volume2 size={14} class="stat-icon" />
						<span class="stat-label">Audio Waveform</span>
					</div>
					<div class="stat-val">{result.clip.waveform?.length || 60} Peaks</div>
					<div class="stat-sub">24-bit 48kHz PCM Buffer</div>
				</div>
			</div>

			<!-- Highlight Hook Preview Quote -->
			{#if result.highlights && result.highlights[0]}
				<div class="hook-preview-banner">
					<span class="hook-kicker">PRIMARY RETENTION HOOK:</span>
					<p class="hook-quote">"{result.highlights[0].hookText}"</p>
					<span class="hook-reason">{result.highlights[0].retentionReason}</span>
				</div>
			{/if}
		</div>

		<!-- Bottom Action Call to Action -->
		<div class="card-footer">
			<button
				type="button"
				class="btn-outline btn-new-ingest"
				onclick={() => ingest.reset()}
			>
				Ingest Another Video
			</button>

			<button
				type="button"
				class="btn-outline btn-review-hooks"
				onclick={() => ingest.applyResultToReview()}
			>
				<Flame size={15} class="flame-icon" />
				<span>Review Highlights Studio</span>
			</button>

			<button
				type="button"
				class="btn-primary btn-open-editor"
				onclick={() => ingest.applyResultToEditor()}
			>
				<Sparkles size={16} />
				<span>Open in Studio Editor</span>
				<ArrowRight size={16} />
			</button>
		</div>
	</div>
{/if}

<style>
	.ready-review-card {
		background: #08080f;
		border: 1px solid rgba(212, 255, 0, 0.4);
		border-radius: var(--radius-sm);
		padding: 1.5rem;
		display: flex;
		flex-direction: column;
		gap: 1.25rem;
		box-shadow: 0 0 40px rgba(212, 255, 0, 0.08);
	}

	.card-header {
		display: flex;
		align-items: center;
		justify-content: space-between;
		padding-bottom: 0.75rem;
		border-bottom: 1px solid var(--border-subtle);
	}

	.header-badge {
		display: inline-flex;
		align-items: center;
		gap: 0.45rem;
		background: rgba(212, 255, 0, 0.12);
		border: 1px solid rgba(212, 255, 0, 0.4);
		color: var(--color-lime);
		font-family: var(--font-mono);
		font-size: 0.65rem;
		font-weight: 700;
		padding: 3px 9px;
		border-radius: 9999px;
	}

	:global(.check-icon) {
		color: var(--color-lime);
	}

	.header-id {
		font-family: var(--font-mono);
		font-size: 0.7rem;
		color: var(--text-muted);
	}

	.card-body {
		display: flex;
		flex-direction: column;
		gap: 1.25rem;
	}

	.master-meta-row {
		display: flex;
		align-items: center;
		gap: 1rem;
		background: #0d0d16;
		padding: 1rem 1.25rem;
		border-radius: var(--radius-xs);
		border: 1px solid var(--border-subtle);
	}

	.clip-avatar {
		width: 48px;
		height: 48px;
		background: #141422;
		border: 1px solid rgba(212, 255, 0, 0.3);
		border-radius: var(--radius-xs);
		display: flex;
		align-items: center;
		justify-content: center;
		color: var(--color-lime);
		flex-shrink: 0;
	}

	.clip-text-col {
		flex: 1;
		min-width: 0;
		display: flex;
		flex-direction: column;
		gap: 0.4rem;
	}

	.clip-title {
		font-family: var(--font-mono);
		font-size: 0.95rem;
		font-weight: 600;
		color: #fff;
		margin: 0;
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
	}

	.clip-tags-row {
		display: flex;
		flex-wrap: wrap;
		gap: 0.4rem;
	}

	.tag-pill {
		font-family: var(--font-mono);
		font-size: 0.65rem;
		background: #161622;
		border: 1px solid var(--border-subtle);
		color: var(--text-secondary);
		padding: 2px 7px;
		border-radius: 2px;
	}

	.tag-pill.duration {
		border-color: rgba(212, 255, 0, 0.3);
		color: var(--color-lime);
	}

	/* Artifacts Stats Grid */
	.artifacts-stats-grid {
		display: grid;
		grid-template-columns: repeat(3, 1fr);
		gap: 0.75rem;
	}

	@media (max-width: 768px) {
		.artifacts-stats-grid {
			grid-template-columns: 1fr;
		}
	}

	.stat-box {
		background: #0d0d16;
		border: 1px solid var(--border-subtle);
		padding: 0.85rem 1rem;
		border-radius: var(--radius-xs);
		display: flex;
		flex-direction: column;
		gap: 0.25rem;
	}

	.stat-top {
		display: flex;
		align-items: center;
		gap: 0.4rem;
		color: var(--text-muted);
		font-family: var(--font-mono);
		font-size: 0.65rem;
	}

	:global(.stat-icon.flame) {
		color: #ff9f1c;
	}

	.stat-val {
		font-family: var(--font-display);
		font-size: 1.15rem;
		font-weight: 700;
		color: #fff;
	}

	.score-tag {
		font-size: 0.75rem;
		color: var(--color-lime);
		font-family: var(--font-mono);
	}

	.stat-sub {
		font-family: var(--font-sans);
		font-size: 0.7rem;
		color: var(--text-muted);
	}

	/* Hook Preview Banner */
	.hook-preview-banner {
		background: rgba(212, 255, 0, 0.04);
		border-left: 2px solid var(--color-lime);
		padding: 0.85rem 1rem;
		display: flex;
		flex-direction: column;
		gap: 0.35rem;
	}

	.hook-kicker {
		font-family: var(--font-mono);
		font-size: 0.6rem;
		font-weight: 700;
		color: var(--color-lime);
		letter-spacing: 0.05em;
	}

	.hook-quote {
		font-family: var(--font-display);
		font-size: 1.05rem;
		font-weight: 700;
		color: #fff;
		margin: 0;
		line-height: 1.35;
	}

	.hook-reason {
		font-size: 0.75rem;
		color: var(--text-secondary);
	}

	/* Card Footer */
	.card-footer {
		display: flex;
		align-items: center;
		justify-content: flex-end;
		gap: 0.85rem;
		padding-top: 0.75rem;
		border-top: 1px solid var(--border-subtle);
		flex-wrap: wrap;
	}

	.btn-review-hooks {
		display: inline-flex;
		align-items: center;
		gap: 0.45rem;
		background: rgba(212, 255, 0, 0.08);
		border: 1px solid rgba(212, 255, 0, 0.3);
		color: var(--color-lime);
		font-family: var(--font-mono);
		font-size: 0.6875rem;
		font-weight: 700;
		padding: 0.65rem 1rem;
		border-radius: var(--radius-xs);
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.btn-review-hooks:hover {
		background: rgba(212, 255, 0, 0.18);
		border-color: var(--color-lime);
	}

	.btn-open-editor {
		display: flex;
		align-items: center;
		gap: 0.6rem;
		font-size: 0.9rem;
		padding: 0.65rem 1.4rem;
		font-weight: 700;
	}
</style>
