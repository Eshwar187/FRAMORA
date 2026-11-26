<script lang="ts">
	import { BRAND } from '$lib/config/brand';
	import { system } from '$lib/stores/systemStore.svelte';
	import HeroComposition from './HeroComposition.svelte';
	import { ArrowRight, Terminal, Cpu, Play, Sparkles } from 'lucide-svelte';
</script>

<section class="hero-section" aria-labelledby="hero-headline">
	<!-- Ambient Stage Elements -->
	<div class="hero-ambient-glow" aria-hidden="true"></div>

	<div class="hero-container">
		<!-- Top Technical Eyebrow -->
		<div class="editorial-eyebrow">
			<div class="eyebrow-item">
				<span class="eyebrow-tag">AI CORE</span>
				<span class="eyebrow-text">MULTIMODAL SHORT ENGINE</span>
			</div>
			<div class="eyebrow-divider">•</div>
			<div class="eyebrow-item">
				<span class="eyebrow-text">4K / HD SOURCE INGEST</span>
			</div>
			<div class="eyebrow-divider">•</div>
			<div class="eyebrow-item highlight">
				<span class="live-dot"></span>
				<span class="eyebrow-text">DYNAMIC SPEAKER FRAMING</span>
			</div>
		</div>

		<!-- Main Editorial Headline -->
		<div class="headline-block">
			<h1 id="hero-headline" class="editorial-headline">
				<span class="headline-row row-1">TURN LONG VIDEOS</span>
				<span class="headline-row row-2">
					<span class="into-word">INTO</span>
					<span class="lime-emphasis">VIRAL SHORTS</span>
				</span>
			</h1>

			<p class="editorial-subtext">
				{BRAND.description}
			</p>
		</div>

		<!-- Call to Action Zone -->
		<div class="hero-actions-zone">
			<a href="/editor" class="btn-primary start-creating-btn">
				<span>Start Creating</span>
				<ArrowRight size={20} strokeWidth={2.4} />
			</a>

			<a href="#demo" class="btn-outline inspect-demo-btn">
				<Play size={16} fill="currentColor" />
				<span>Inspect Interactive Studio</span>
			</a>

			<div class="cta-telemetry">
				<span class="telemetry-pill">NO CREDIT CARD</span>
				<button
					type="button"
					class="telemetry-pill hw-detect-btn"
					onclick={() => system.openModal()}
					title="Click to inspect real hardware detection"
				>
					<span class="hw-mini-dot" class:lime={system.isHardwareAccelerated}></span>
					<span>{system.encoderLabel}</span>
				</button>
				<span class="telemetry-pill highlight">9:16 READY</span>
			</div>
		</div>

		<!-- Animated Hero Visual Composition -->
		<div class="hero-composition-anchor">
			<HeroComposition />
		</div>

		<!-- Engineering Specs Ticker Strip -->
		<div class="specs-ticker-strip">
			{#each BRAND.stats as stat}
				<div class="ticker-col">
					<div class="stat-top">
						<span class="stat-number">{stat.value}</span>
						<span class="stat-unit">{stat.unit}</span>
					</div>
					<div class="stat-label">{stat.label}</div>
					<div class="stat-detail">{stat.detail}</div>
				</div>
			{/each}
		</div>
	</div>
</section>

<style>
	.hero-section {
		position: relative;
		padding: 5.5rem 1.5rem 2.75rem;
		min-height: calc(100dvh - 4rem);
		display: flex;
		flex-direction: column;
		justify-content: center;
		overflow: hidden;
		border-bottom: 1px solid var(--border-subtle);
		background-color: var(--bg-void);
	}

	.hero-ambient-glow {
		position: absolute;
		top: 15%;
		left: 50%;
		transform: translateX(-50%);
		width: 70vw;
		max-width: 900px;
		height: 380px;
		background: radial-gradient(ellipse at center, rgba(212, 255, 0, 0.04) 0%, rgba(212, 255, 0, 0.01) 40%, transparent 70%);
		pointer-events: none;
		z-index: 0;
	}

	.hero-container {
		max-width: 1320px;
		margin: 0 auto;
		width: 100%;
		position: relative;
		z-index: 1;
		display: flex;
		flex-direction: column;
		gap: 2.25rem;
	}

	/* Editorial Eyebrow */
	.editorial-eyebrow {
		display: inline-flex;
		align-items: center;
		flex-wrap: wrap;
		gap: 0.65rem;
		font-family: var(--font-mono);
		font-size: 0.6875rem;
		letter-spacing: 0.08em;
		padding: 0.4rem 0.85rem;
		background: rgba(255, 255, 255, 0.02);
		border: 1px solid var(--border-subtle);
		border-radius: var(--radius-xs);
		align-self: flex-start;
	}

	.eyebrow-item {
		display: flex;
		align-items: center;
		gap: 0.4rem;
	}

	.eyebrow-tag {
		background: #1a1a24;
		color: var(--text-secondary);
		padding: 1px 5px;
		font-weight: 600;
	}

	.eyebrow-text {
		color: var(--text-secondary);
	}

	.eyebrow-divider {
		color: var(--text-dim);
	}

	.eyebrow-item.highlight {
		color: var(--color-lime);
	}

	.live-dot {
		width: 5px;
		height: 5px;
		background: var(--color-lime);
		border-radius: 50%;
		box-shadow: 0 0 6px var(--color-lime);
	}

	/* Headline Block */
	.headline-block {
		display: flex;
		flex-direction: column;
		gap: 1.25rem;
	}

	.editorial-headline {
		font-family: var(--font-display);
		font-size: clamp(3rem, 7.8vw, 6.75rem);
		font-weight: 900;
		line-height: 0.94;
		letter-spacing: -0.015em;
		text-transform: uppercase;
		color: var(--text-primary);
		display: flex;
		flex-direction: column;
	}

	.headline-row {
		display: block;
	}

	.row-2 {
		display: flex;
		flex-wrap: wrap;
		align-items: baseline;
		gap: 0.25em;
	}

	.into-word {
		color: var(--text-muted);
		font-weight: 800;
		letter-spacing: 0.02em;
	}

	.lime-emphasis {
		color: var(--color-lime);
		text-shadow: 0 0 35px rgba(212, 255, 0, 0.22);
		position: relative;
	}

	.editorial-subtext {
		max-width: 680px;
		font-size: clamp(1rem, 1.35vw, 1.2rem);
		line-height: 1.6;
		color: var(--text-secondary);
		font-weight: 400;
	}

	/* Actions Zone */
	.hero-actions-zone {
		display: flex;
		align-items: center;
		flex-wrap: wrap;
		gap: 1.25rem;
	}

	.start-creating-btn {
		font-size: 1.25rem;
		padding: 1rem 2.2rem;
		box-shadow: 0 0 30px var(--color-lime-glow);
	}

	.inspect-demo-btn {
		font-size: 1.1rem;
		padding: 1rem 1.75rem;
	}

	.cta-telemetry {
		display: flex;
		align-items: center;
		gap: 0.65rem;
		margin-left: 0.5rem;
	}

	.telemetry-pill {
		font-family: var(--font-mono);
		font-size: 0.625rem;
		color: var(--text-muted);
		border-left: 1px solid var(--border-subtle);
		padding-left: 0.65rem;
		letter-spacing: 0.06em;
	}

	.telemetry-pill.highlight {
		color: var(--color-lime);
	}

	.hw-detect-btn {
		background: none;
		border: none;
		border-left: 1px solid var(--border-subtle);
		padding: 0 0 0 0.65rem;
		cursor: pointer;
		display: inline-flex;
		align-items: center;
		gap: 0.35rem;
		transition: color 0.15s ease;
	}

	.hw-detect-btn:hover {
		color: var(--color-lime);
	}

	.hw-mini-dot {
		width: 4px;
		height: 4px;
		border-radius: 50%;
		background: #888;
	}

	.hw-mini-dot.lime {
		background: var(--color-lime);
		box-shadow: 0 0 4px var(--color-lime);
	}

	@media (max-width: 768px) {
		.hero-actions-zone {
			flex-direction: column;
			align-items: stretch;
		}
		.cta-telemetry {
			justify-content: center;
			margin-left: 0;
			margin-top: 0.5rem;
		}
	}

	/* Composition Anchor */
	.hero-composition-anchor {
		margin-top: 1rem;
		width: 100%;
	}

	/* Specs Ticker Strip */
	.specs-ticker-strip {
		display: grid;
		grid-template-columns: repeat(4, 1fr);
		gap: 1.5rem;
		padding-top: 2rem;
		border-top: 1px solid var(--border-subtle);
	}

	@media (max-width: 860px) {
		.specs-ticker-strip {
			grid-template-columns: repeat(2, 1fr);
			gap: 1.25rem;
		}
	}

	@media (max-width: 480px) {
		.specs-ticker-strip {
			grid-template-columns: 1fr;
		}
	}

	.ticker-col {
		display: flex;
		flex-direction: column;
		gap: 0.25rem;
		padding-left: 0.85rem;
		border-left: 1px solid var(--border-subtle);
		transition: border-color 0.2s ease;
	}

	.ticker-col:hover {
		border-left-color: var(--color-lime);
	}

	.stat-top {
		display: flex;
		align-items: baseline;
		gap: 0.4rem;
	}

	.stat-number {
		font-family: var(--font-display);
		font-size: 2.25rem;
		font-weight: 800;
		color: var(--text-primary);
		line-height: 1;
	}

	.stat-unit {
		font-family: var(--font-mono);
		font-size: 0.75rem;
		color: var(--color-lime);
		text-transform: uppercase;
	}

	.stat-label {
		font-family: var(--font-mono);
		font-size: 0.6875rem;
		letter-spacing: 0.06em;
		color: var(--text-muted);
		text-transform: uppercase;
	}

	.stat-detail {
		font-size: 0.75rem;
		color: var(--text-secondary);
	}
</style>
