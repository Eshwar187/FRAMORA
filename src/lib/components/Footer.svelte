<script lang="ts">
	import { BRAND } from '$lib/config/brand';
	import Logo from './Logo.svelte';
	import { ArrowUpRight } from 'lucide-svelte';
</script>

<footer class="cutflow-footer">
	<div class="footer-inner">
		<!-- Main Footer Content -->
		<div class="footer-top-grid">
			<div class="footer-brand-col">
				<div class="brand-row">
					<Logo size="md" showTagline={true} />
				</div>
				<p class="brand-tagline">
					High-velocity multimodal AI video creation platform. Built for elite creative studios, directors, and independent media publishers.
				</p>
				<div class="status-indicator-box">
					<span class="pulse-dot"></span>
					<span class="status-text">ALL CLUSTER ENGINES OPERATIONAL // 14ms LATENCY</span>
				</div>
			</div>

			<div class="footer-links-col">
				<span class="col-heading">// PLATFORM</span>
				<ul class="links-list">
					{#each BRAND.navigation as item}
						<li>
							<a href={item.href} class="footer-link">
								<span>{item.label}</span>
							</a>
						</li>
					{/each}
					<li>
						<a href="/editor" class="footer-link highlight">
							<span>Creative Studio</span>
							<ArrowUpRight size={12} />
						</a>
					</li>
				</ul>
			</div>

			<div class="footer-links-col">
				<span class="col-heading">// CONNECT & RESOURCES</span>
				<ul class="links-list">
					{#each BRAND.socials as social}
						<li>
							<a href={social.href} class="footer-link" target="_blank" rel="noopener noreferrer">
								<span>{social.label}</span>
								<ArrowUpRight size={12} />
							</a>
						</li>
					{/each}
				</ul>
			</div>

			<div class="footer-specs-col">
				<span class="col-heading">// RUNTIME METRICS</span>
				<div class="metrics-stack">
					<div class="metric-row">
						<span class="m-label">ENGINE BUILD:</span>
						<span class="m-val">{BRAND.buildHash}</span>
					</div>
					<div class="metric-row">
						<span class="m-label">ACTIVE VERSION:</span>
						<span class="m-val accent">{BRAND.version}</span>
					</div>
					<div class="metric-row">
						<span class="m-label">RENDER CLUSTER:</span>
						<span class="m-val">US-EAST (H100 NVLINK)</span>
					</div>
					<div class="metric-row">
						<span class="m-label">COLOR SPACE:</span>
						<span class="m-val">DCI-P3 / ACEScc</span>
					</div>
				</div>
			</div>
		</div>

		<!-- Film Perforation Border Divider -->
		<div class="perforation-divider" aria-hidden="true"></div>

		<!-- Bottom Legal Row -->
		<div class="footer-bottom-row">
			<div class="legal-left">
				<span class="copyright">© 2026 {BRAND.name.toUpperCase()} INC. ALL RIGHTS RESERVED.</span>
				<span class="editorial-credit">ART-DIRECTED FOR NEXT-GEN CREATIVE WORKFLOWS.</span>
			</div>
			<div class="legal-right">
				<span class="mono-tag">DESIGN SYSTEM // ACID CINEMA v1.0</span>
			</div>
		</div>
	</div>
</footer>

<style>
	.cutflow-footer {
		background: #030305;
		border-top: 1px solid var(--border-medium);
		padding: 5rem 1.5rem 3rem;
		position: relative;
	}

	.footer-inner {
		max-width: 1320px;
		margin: 0 auto;
		display: flex;
		flex-direction: column;
		gap: 3.5rem;
	}

	.footer-top-grid {
		display: grid;
		grid-template-columns: 1.8fr 1fr 1fr 1.2fr;
		gap: 3rem;
	}

	@media (max-width: 960px) {
		.footer-top-grid {
			grid-template-columns: 1fr 1fr;
			gap: 2.5rem;
		}
	}

	@media (max-width: 600px) {
		.footer-top-grid {
			grid-template-columns: 1fr;
		}
	}

	.footer-brand-col {
		display: flex;
		flex-direction: column;
		gap: 1.25rem;
	}

	.brand-row {
		display: flex;
		align-items: center;
		gap: 0.75rem;
	}

	.brand-tagline {
		font-size: 0.875rem;
		color: var(--text-secondary);
		line-height: 1.6;
		max-width: 380px;
	}

	.status-indicator-box {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		padding: 4px 10px;
		background: rgba(255, 255, 255, 0.02);
		border: 1px solid var(--border-subtle);
		border-radius: var(--radius-xs);
		width: fit-content;
	}

	.pulse-dot {
		width: 6px;
		height: 6px;
		background: var(--color-lime);
		border-radius: 50%;
		box-shadow: 0 0 6px var(--color-lime);
	}

	.status-text {
		font-family: var(--font-mono);
		font-size: 0.5625rem;
		color: var(--text-muted);
		letter-spacing: 0.06em;
	}

	.col-heading {
		font-family: var(--font-mono);
		font-size: 0.6875rem;
		color: var(--text-muted);
		letter-spacing: 0.08em;
		display: block;
		margin-bottom: 1.25rem;
	}

	.links-list {
		list-style: none;
		display: flex;
		flex-direction: column;
		gap: 0.75rem;
	}

	.footer-link {
		font-family: var(--font-mono);
		font-size: 0.8125rem;
		color: var(--text-secondary);
		text-decoration: none;
		display: inline-flex;
		align-items: center;
		gap: 0.35rem;
		transition: color var(--duration-fast) var(--ease-editorial);
	}

	.footer-link:hover {
		color: var(--color-lime);
	}

	.footer-link.highlight {
		color: var(--color-lime);
		font-weight: 600;
	}

	.metrics-stack {
		display: flex;
		flex-direction: column;
		gap: 0.65rem;
		font-family: var(--font-mono);
		font-size: 0.6875rem;
	}

	.metric-row {
		display: flex;
		justify-content: space-between;
		padding-bottom: 0.4rem;
		border-bottom: 1px solid var(--border-subtle);
	}

	.m-label {
		color: var(--text-dim);
	}

	.m-val {
		color: var(--text-secondary);
	}

	.m-val.accent {
		color: var(--color-lime);
	}

	/* Film Perforation Divider */
	.perforation-divider {
		height: 12px;
		background-image: radial-gradient(circle, rgba(255, 255, 255, 0.15) 1.5px, transparent 2px);
		background-size: 16px 12px;
		opacity: 0.4;
	}

	/* Legal Bottom */
	.footer-bottom-row {
		display: flex;
		justify-content: space-between;
		align-items: center;
		font-family: var(--font-mono);
		font-size: 0.6875rem;
		color: var(--text-dim);
		flex-wrap: wrap;
		gap: 1rem;
	}

	.legal-left {
		display: flex;
		gap: 1.25rem;
		flex-wrap: wrap;
	}

	.editorial-credit {
		color: var(--text-muted);
	}
</style>
