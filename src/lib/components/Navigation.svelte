<script lang="ts">
	import { BRAND } from '$lib/config/brand';
	import Logo from './Logo.svelte';
	import { ArrowUpRight, Menu, X, Play, Terminal } from 'lucide-svelte';

	let mobileMenuOpen = $state(false);
	let timecode = $state('00:00:00:00');

	// Real-time micro timecode counter for studio atmosphere
	$effect(() => {
		const interval = setInterval(() => {
			const now = new Date();
			const h = String(now.getHours()).padStart(2, '0');
			const m = String(now.getMinutes()).padStart(2, '0');
			const s = String(now.getSeconds()).padStart(2, '0');
			const f = String(Math.floor((now.getMilliseconds() / 1000) * 24)).padStart(2, '0');
			timecode = `${h}:${m}:${s}:${f}`;
		}, 41); // ~24fps simulation

		return () => clearInterval(interval);
	});
</script>

<header class="cutflow-nav">
	<div class="nav-inner">
		<!-- Brand & System Status -->
		<div class="brand-zone">
			<a href="/" class="brand-link" aria-label="{BRAND.name} Home">
				<Logo size="sm" interactive={true} />
			</a>
			<div class="status-badge" title="Core Engine Operational">
				<span class="pulse-dot"></span>
				<span class="badge-text">REC // 24FPS</span>
			</div>
			<div class="timecode-display" aria-label="System Timecode">
				{timecode}
			</div>
		</div>

		<!-- Desktop Navigation Links -->
		<nav class="desktop-nav" aria-label="Main Navigation">
			{#each BRAND.navigation as item}
				<a href={item.href} class="nav-link">
					<span class="link-label">{item.label}</span>
				</a>
			{/each}
		</nav>

		<!-- Actions -->
		<div class="nav-actions">
			<a href="/editor" class="btn-primary open-editor-btn">
				<span>Open Editor</span>
				<ArrowUpRight size={18} strokeWidth={2.4} />
			</a>

			<button
				type="button"
				class="mobile-toggle"
				onclick={() => (mobileMenuOpen = !mobileMenuOpen)}
				aria-label="Toggle navigation menu"
				aria-expanded={mobileMenuOpen}
			>
				{#if mobileMenuOpen}
					<X size={20} />
				{:else}
					<Menu size={20} />
				{/if}
			</button>
		</div>
	</div>

	<!-- Mobile Drawer -->
	{#if mobileMenuOpen}
		<div class="mobile-drawer" role="dialog" aria-modal="true">
			<div class="drawer-header">
				<span class="mono-tag">// NAVIGATION MATRIX</span>
				<span class="drawer-timecode">{timecode}</span>
			</div>
			<div class="drawer-links">
				{#each BRAND.navigation as item}
					<a
						href={item.href}
						class="drawer-link"
						onclick={() => (mobileMenuOpen = false)}
					>
						<span>{item.label}</span>
						<ArrowUpRight size={16} />
					</a>
				{/each}
			</div>
			<div class="drawer-footer">
				<a
					href="/editor"
					class="btn-primary drawer-editor-btn"
					onclick={() => (mobileMenuOpen = false)}
				>
					<span>Launch Creative Studio</span>
					<ArrowUpRight size={18} />
				</a>
			</div>
		</div>
	{/if}
</header>

<style>
	.cutflow-nav {
		position: fixed;
		top: 0;
		left: 0;
		right: 0;
		z-index: 1000;
		background: rgba(5, 5, 7, 0.85);
		backdrop-filter: blur(12px);
		-webkit-backdrop-filter: blur(12px);
		border-bottom: 1px solid var(--border-subtle);
		transition: background-color var(--duration-normal) var(--ease-editorial);
	}

	.nav-inner {
		max-width: 1440px;
		margin: 0 auto;
		height: 64px;
		padding: 0 1.5rem;
		display: flex;
		align-items: center;
		justify-content: space-between;
	}

	.brand-zone {
		display: flex;
		align-items: center;
		gap: 1.25rem;
	}

	.brand-link {
		display: flex;
		align-items: center;
		text-decoration: none;
		color: var(--text-primary);
	}

	.status-badge {
		display: flex;
		align-items: center;
		gap: 0.4rem;
		padding: 2px 7px;
		border: 1px solid rgba(255, 255, 255, 0.08);
		background: rgba(255, 255, 255, 0.02);
		border-radius: var(--radius-xs);
	}

	.pulse-dot {
		width: 6px;
		height: 6px;
		border-radius: 50%;
		background: var(--color-lime);
		box-shadow: 0 0 6px var(--color-lime);
		animation: pulse-glow 2s infinite ease-in-out;
	}

	@keyframes pulse-glow {
		0%, 100% { opacity: 1; transform: scale(1); }
		50% { opacity: 0.4; transform: scale(0.85); }
	}

	.badge-text {
		font-family: var(--font-mono);
		font-size: 0.625rem;
		color: var(--text-secondary);
		letter-spacing: 0.06em;
	}

	.timecode-display {
		font-family: var(--font-mono);
		font-size: 0.75rem;
		color: var(--text-muted);
		letter-spacing: 0.05em;
		padding-left: 0.5rem;
		border-left: 1px solid var(--border-subtle);
	}

	@media (max-width: 900px) {
		.timecode-display, .status-badge {
			display: none;
		}
	}

	.desktop-nav {
		display: flex;
		align-items: center;
		gap: 2rem;
	}

	@media (max-width: 840px) {
		.desktop-nav {
			display: none;
		}
	}

	.nav-link {
		position: relative;
		font-family: var(--font-mono);
		font-size: 0.8125rem;
		letter-spacing: 0.08em;
		text-transform: uppercase;
		color: var(--text-secondary);
		text-decoration: none;
		padding: 0.5rem 0;
		transition: color var(--duration-fast) var(--ease-editorial);
	}

	.nav-link:hover {
		color: var(--color-lime);
	}

	.nav-link::after {
		content: '';
		position: absolute;
		bottom: 0;
		left: 0;
		width: 0%;
		height: 1px;
		background: var(--color-lime);
		transition: width var(--duration-fast) var(--ease-editorial);
	}

	.nav-link:hover::after {
		width: 100%;
	}

	.nav-actions {
		display: flex;
		align-items: center;
		gap: 0.75rem;
	}

	.open-editor-btn {
		font-size: 0.95rem;
		padding: 0.5rem 1.15rem;
		letter-spacing: 0.06em;
	}

	.mobile-toggle {
		display: none;
		align-items: center;
		justify-content: center;
		width: 38px;
		height: 38px;
		background: var(--bg-surface);
		border: 1px solid var(--border-subtle);
		color: var(--text-primary);
		border-radius: var(--radius-xs);
		cursor: pointer;
	}

	@media (max-width: 840px) {
		.mobile-toggle {
			display: flex;
		}
		.open-editor-btn {
			display: none;
		}
	}

	/* Mobile Drawer */
	.mobile-drawer {
		position: absolute;
		top: 64px;
		left: 0;
		right: 0;
		background: var(--bg-surface);
		border-bottom: 1px solid var(--border-medium);
		padding: 1.5rem;
		display: flex;
		flex-direction: column;
		gap: 1.5rem;
	}

	.drawer-header {
		display: flex;
		justify-content: space-between;
		align-items: center;
		padding-bottom: 0.75rem;
		border-bottom: 1px solid var(--border-subtle);
	}

	.drawer-timecode {
		font-family: var(--font-mono);
		font-size: 0.75rem;
		color: var(--color-lime);
	}

	.drawer-links {
		display: flex;
		flex-direction: column;
		gap: 0.75rem;
	}

	.drawer-link {
		display: flex;
		align-items: center;
		justify-content: space-between;
		padding: 0.75rem 0;
		font-family: var(--font-display);
		font-size: 1.35rem;
		font-weight: 700;
		color: var(--text-primary);
		text-decoration: none;
		text-transform: uppercase;
		border-bottom: 1px solid var(--border-subtle);
	}

	.drawer-link:hover {
		color: var(--color-lime);
	}

	.drawer-editor-btn {
		width: 100%;
		padding: 0.85rem;
	}
</style>
