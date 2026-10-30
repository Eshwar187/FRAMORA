<script lang="ts">
	import { review } from '$lib/stores/reviewStore.svelte';
	import { Flame, X, ShieldCheck, Activity, Cpu, Volume2, Sparkles } from 'lucide-svelte';

	const clip = $derived(review.activeRationaleClip);
</script>

{#if review.isRationaleModalOpen && clip}
	<div 
		class="modal-backdrop" 
		onclick={() => review.closeRationale()}
		role="presentation"
	>
		<div 
			class="modal-card" 
			onclick={(e) => e.stopPropagation()}
			onkeydown={(e) => e.key === 'Escape' && review.closeRationale()}
			role="dialog"
			tabindex="-1"
			aria-modal="true"
			aria-labelledby="rationale-modal-title"
		>
			<div class="modal-header">
				<div class="header-left">
					<Flame size={18} class="flame-icon" />
					<h3 id="rationale-modal-title" class="modal-title">AI Hook Discovery & Ranking Rationale</h3>
				</div>
				<button 
					type="button" 
					class="close-btn" 
					onclick={() => review.closeRationale()}
					aria-label="Close dialog"
				>
					<X size={16} />
				</button>
			</div>

			<div class="modal-body">
				<!-- Clip Target Header -->
				<div class="clip-highlight-banner">
					<span class="clip-label">TARGET CANDIDATE MOMENT:</span>
					<h4 class="clip-name">{clip.title}</h4>
					<p class="clip-quote">"{clip.hookText}"</p>
					<div class="clip-meta-pills">
						<span class="pill">{clip.start.toFixed(1)}s — {clip.end.toFixed(1)}s</span>
						<span class="pill duration">{clip.duration.toFixed(1)}s Duration</span>
						{#if clip.viralScore !== undefined}
							<span class="pill score">{clip.viralScore}% VIRAL INTENT</span>
						{/if}
					</div>
				</div>

				<!-- Honest Methodology Disclosure -->
				<div class="methodology-card">
					<div class="methodology-header">
						<Cpu size={15} class="method-icon" />
						<span class="method-title">TRANSPARENT METHODOLOGY SPECIFICATION</span>
					</div>
					<p class="method-text">
						FRAMORA does not disguise simple word-count heuristics as proprietary deep neural models.
						Candidate hooks are identified using an acoustic phoneme alignment pipeline coupled with multi-signal speech velocity heuristics:
					</p>

					<div class="signals-grid">
						<div class="signal-item">
							<div class="signal-title-row">
								<Volume2 size={13} class="signal-icon" />
								<span>Acoustic Energy Burst</span>
							</div>
							<p class="signal-desc">
								Detects rapid decibel volume surges and pitch inflection variance in the speaker's voice (> +12dB delta).
							</p>
						</div>

						<div class="signal-item">
							<div class="signal-title-row">
								<Activity size={13} class="signal-icon" />
								<span>Speech Velocity Spikes</span>
							</div>
							<p class="signal-desc">
								Identifies phrases exceeding 210 words per minute where key contrarian or emphatic words are delivered.
							</p>
						</div>

						<div class="signal-item">
							<div class="signal-title-row">
								<ShieldCheck size={13} class="signal-icon" />
								<span>Syntactic Boundary Safety</span>
							</div>
							<p class="signal-desc">
								Whisper phoneme timestamps prevent mid-sentence or mid-breath cuts, ensuring coherent start/end points.
							</p>
						</div>
					</div>
				</div>

				<!-- Specific Clip Rationale -->
				<div class="specific-rationale-section">
					<span class="section-label">ANALYSIS FOR THIS SPECIFIC MOMENT:</span>
					<div class="rationale-callout">
						{clip.rankingRationale}
					</div>
				</div>
			</div>

			<div class="modal-footer">
				<button
					type="button"
					class="btn-primary done-btn"
					onclick={() => review.closeRationale()}
				>
					Got It
				</button>
			</div>
		</div>
	</div>
{/if}

<style>
	.modal-backdrop {
		position: fixed;
		inset: 0;
		background: rgba(0, 0, 0, 0.85);
		backdrop-filter: blur(6px);
		z-index: 100;
		display: flex;
		align-items: center;
		justify-content: center;
		padding: 1rem;
	}

	.modal-card {
		background: #09090f;
		border: 1px solid var(--border-medium);
		border-radius: 6px;
		width: 100%;
		max-width: 580px;
		box-shadow: 0 24px 48px rgba(0, 0, 0, 0.8);
		display: flex;
		flex-direction: column;
		overflow: hidden;
	}

	.modal-header {
		height: 48px;
		background: #0d0d16;
		border-bottom: 1px solid var(--border-subtle);
		display: flex;
		align-items: center;
		justify-content: space-between;
		padding: 0 1.25rem;
	}

	.header-left {
		display: flex;
		align-items: center;
		gap: 0.5rem;
	}

	.modal-title {
		font-family: var(--font-display);
		font-size: 0.875rem;
		font-weight: 700;
		color: #fff;
		margin: 0;
	}

	:global(.flame-icon) {
		color: var(--color-lime);
	}

	.close-btn {
		background: transparent;
		border: none;
		color: var(--text-muted);
		cursor: pointer;
		display: flex;
		padding: 4px;
	}

	.close-btn:hover {
		color: #fff;
	}

	.modal-body {
		padding: 1.25rem;
		display: flex;
		flex-direction: column;
		gap: 1rem;
		max-height: 75vh;
		overflow-y: auto;
	}

	.clip-highlight-banner {
		background: #0e0e18;
		border: 1px solid var(--border-subtle);
		border-radius: 4px;
		padding: 0.85rem;
		display: flex;
		flex-direction: column;
		gap: 0.3rem;
	}

	.clip-label {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		color: var(--text-muted);
		font-weight: 700;
		letter-spacing: 0.06em;
	}

	.clip-name {
		font-family: var(--font-display);
		font-size: 0.9375rem;
		font-weight: 700;
		color: #fff;
		margin: 0;
	}

	.clip-quote {
		font-family: var(--font-body);
		font-size: 0.8125rem;
		color: var(--color-lime);
		margin: 0;
	}

	.clip-meta-pills {
		display: flex;
		gap: 0.4rem;
		margin-top: 0.25rem;
	}

	.pill {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		background: #141420;
		border: 1px solid var(--border-subtle);
		color: var(--text-secondary);
		padding: 2px 6px;
		border-radius: 3px;
	}

	.pill.duration {
		color: #fff;
	}

	.pill.score {
		background: rgba(212, 255, 0, 0.1);
		border-color: rgba(212, 255, 0, 0.3);
		color: var(--color-lime);
		font-weight: 700;
	}

	/* Methodology Card */
	.methodology-card {
		background: #050508;
		border: 1px solid var(--border-subtle);
		border-radius: 4px;
		padding: 0.85rem;
		display: flex;
		flex-direction: column;
		gap: 0.6rem;
	}

	.methodology-header {
		display: flex;
		align-items: center;
		gap: 0.4rem;
		font-family: var(--font-mono);
		font-size: 0.625rem;
		color: var(--color-lime);
		font-weight: 800;
		letter-spacing: 0.05em;
	}

	.method-text {
		font-family: var(--font-body);
		font-size: 0.75rem;
		line-height: 1.5;
		color: var(--text-secondary);
		margin: 0;
	}

	.signals-grid {
		display: grid;
		grid-template-columns: 1fr;
		gap: 0.5rem;
		margin-top: 0.25rem;
	}

	.signal-item {
		background: #0a0a10;
		border: 1px solid var(--border-subtle);
		padding: 0.5rem 0.7rem;
		border-radius: 3px;
		display: flex;
		flex-direction: column;
		gap: 0.2rem;
	}

	.signal-title-row {
		display: flex;
		align-items: center;
		gap: 0.35rem;
		font-family: var(--font-mono);
		font-size: 0.625rem;
		font-weight: 700;
		color: #fff;
	}

	:global(.signal-icon) {
		color: var(--color-lime);
	}

	.signal-desc {
		font-family: var(--font-body);
		font-size: 0.6875rem;
		color: var(--text-muted);
		margin: 0;
		line-height: 1.35;
	}

	/* Specific Callout */
	.specific-rationale-section {
		display: flex;
		flex-direction: column;
		gap: 0.3rem;
	}

	.section-label {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		color: var(--text-muted);
		font-weight: 700;
	}

	.rationale-callout {
		background: #0c0e14;
		border-left: 3px solid var(--color-lime);
		padding: 0.65rem 0.85rem;
		font-family: var(--font-mono);
		font-size: 0.6875rem;
		line-height: 1.4;
		color: var(--text-secondary);
	}

	.modal-footer {
		height: 48px;
		background: #0d0d16;
		border-top: 1px solid var(--border-subtle);
		display: flex;
		align-items: center;
		justify-content: flex-end;
		padding: 0 1.25rem;
	}

	.done-btn {
		background: var(--color-lime);
		color: #000;
		border: none;
		font-family: var(--font-mono);
		font-size: 0.6875rem;
		font-weight: 800;
		padding: 6px 16px;
		border-radius: 4px;
		cursor: pointer;
	}

	.done-btn:hover {
		background: #bce600;
	}
</style>
