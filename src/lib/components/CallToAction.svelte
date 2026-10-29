<script lang="ts">
	import { BRAND } from '$lib/config/brand';
	import { ArrowRight, Terminal, Sparkles, CheckCircle2 } from 'lucide-svelte';
</script>

<section class="cta-section" aria-labelledby="cta-heading">
	<!-- Background grid & spotlight glow -->
	<div class="cta-ambient" aria-hidden="true"></div>

	<div class="cta-container">
		<div class="cta-box">
			<div class="cta-telemetry">
				<div class="telemetry-item">
					<span class="live-dot"></span>
					<span>PRODUCTION WORKSTATION READY</span>
				</div>
				<div class="telemetry-hash">NODE: US-EAST-01</div>
			</div>

			<div class="cta-content">
				<span class="cta-kicker">ZERO WAITLIST • INSTANT ACCESS</span>
				<h2 id="cta-heading" class="cta-title">
					READY TO TRANSFORM YOUR <span class="lime-text">ARCHIVE?</span>
				</h2>

				<p class="cta-desc">
					Drop any 4K master, interview, keynote, or podcast reel into {BRAND.name}. Extract your first viral short with frame-locked captions in under 90 seconds.
				</p>

				<div class="cta-actions">
					<a href="/editor" class="btn-primary cta-launch-btn">
						<span>Start Creating Now</span>
						<ArrowRight size={20} />
					</a>
					<a href="#specs" class="btn-outline">
						<span>Read Architecture Specs</span>
					</a>
				</div>

				<div class="guarantee-row">
					<div class="guarantee-item">
						<CheckCircle2 size={13} class="check-icon" />
						<span>No credit card required</span>
					</div>
					<div class="guarantee-item">
						<CheckCircle2 size={13} class="check-icon" />
						<span>Full ProRes & RAW ingest</span>
					</div>
					<div class="guarantee-item">
						<CheckCircle2 size={13} class="check-icon" />
						<span>Export without watermarks</span>
					</div>
				</div>
			</div>
		</div>
	</div>
</section>

<style>
	.cta-section {
		padding: 7rem 1.5rem;
		background: #040406;
		position: relative;
		overflow: hidden;
	}

	.cta-ambient {
		position: absolute;
		top: 50%;
		left: 50%;
		transform: translate(-50%, -50%);
		width: 75vw;
		max-width: 900px;
		height: 400px;
		background: radial-gradient(ellipse at center, rgba(212, 255, 0, 0.05) 0%, transparent 65%);
		pointer-events: none;
	}

	.cta-container {
		max-width: 1100px;
		margin: 0 auto;
		position: relative;
		z-index: 2;
	}

	.cta-box {
		background: #09090f;
		border: 1px solid var(--border-medium);
		border-radius: var(--radius-sm);
		padding: 4rem 3rem;
		text-align: center;
		position: relative;
		box-shadow: 0 30px 80px rgba(0, 0, 0, 0.8), 0 0 60px rgba(212, 255, 0, 0.04);
	}

	@media (max-width: 640px) {
		.cta-box {
			padding: 2.5rem 1.5rem;
		}
	}

	.cta-telemetry {
		display: flex;
		justify-content: space-between;
		align-items: center;
		padding-bottom: 1.5rem;
		border-bottom: 1px solid var(--border-subtle);
		margin-bottom: 2.5rem;
		font-family: var(--font-mono);
		font-size: 0.6875rem;
	}

	.telemetry-item {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		color: var(--color-lime);
	}

	.live-dot {
		width: 6px;
		height: 6px;
		background: var(--color-lime);
		border-radius: 50%;
		box-shadow: 0 0 8px var(--color-lime);
	}

	.telemetry-hash {
		color: var(--text-dim);
	}

	.cta-content {
		max-width: 760px;
		margin: 0 auto;
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 1.25rem;
	}

	.cta-kicker {
		font-family: var(--font-mono);
		font-size: 0.75rem;
		letter-spacing: 0.12em;
		color: var(--color-lime);
		background: var(--color-lime-dim);
		padding: 3px 8px;
		border: 1px solid var(--color-lime-border);
		border-radius: var(--radius-xs);
	}

	.cta-title {
		font-family: var(--font-display);
		font-size: clamp(2.5rem, 5.5vw, 4.5rem);
		font-weight: 900;
		line-height: 0.98;
		letter-spacing: 0.01em;
		text-transform: uppercase;
		color: var(--text-primary);
	}

	.lime-text {
		color: var(--color-lime);
		text-shadow: 0 0 35px var(--color-lime-glow);
	}

	.cta-desc {
		font-size: 1.1rem;
		color: var(--text-secondary);
		line-height: 1.6;
		max-width: 580px;
	}

	.cta-actions {
		display: flex;
		gap: 1rem;
		flex-wrap: wrap;
		justify-content: center;
		margin-top: 1rem;
	}

	.cta-launch-btn {
		font-size: 1.2rem;
		padding: 1rem 2.25rem;
	}

	.guarantee-row {
		display: flex;
		gap: 1.75rem;
		margin-top: 1.5rem;
		flex-wrap: wrap;
		justify-content: center;
	}

	.guarantee-item {
		display: flex;
		align-items: center;
		gap: 0.4rem;
		font-family: var(--font-mono);
		font-size: 0.6875rem;
		color: var(--text-muted);
	}

	:global(.check-icon) {
		color: var(--color-lime);
	}
</style>
