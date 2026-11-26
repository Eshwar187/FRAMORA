<script lang="ts">
	import { BRAND } from '$lib/config/brand';
	import Logo from './Logo.svelte';
	import { ArrowUpRight, Menu, X, ChevronDown, Layers, Sparkles, Film, Type, Download, UploadCloud, Cpu, LogOut, HardDrive, User as UserIcon } from 'lucide-svelte';
	import { system } from '$lib/stores/systemStore.svelte';
	import { auth } from '$lib/stores/authStore.svelte';
	import HardwareModal from '$lib/components/system/HardwareModal.svelte';

	let mobileMenuOpen = $state(false);
	let studiosDropdownOpen = $state(false);
	let userMenuOpen = $state(false);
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

	function toggleStudios() {
		studiosDropdownOpen = !studiosDropdownOpen;
	}

	function closeStudios() {
		studiosDropdownOpen = false;
	}

	const studioIcons = [
		{ href: '/editor', icon: Film },
		{ href: '/review', icon: Sparkles },
		{ href: '/captions', icon: Type },
		{ href: '/export', icon: Download },
		{ href: '/ingest', icon: UploadCloud }
	];

	function getStudioIcon(href: string) {
		const found = studioIcons.find((s) => s.href === href);
		return found ? found.icon : Layers;
	}
</script>

<svelte:window onkeydown={(e) => { if (e.key === 'Escape') { studiosDropdownOpen = false; mobileMenuOpen = false; } }} />

<header class="cutflow-nav">
	<div class="nav-inner">
		<!-- Brand & System Status -->
		<div class="brand-zone">
			<a href="/" class="brand-link" aria-label="{BRAND.name} Home" onclick={closeStudios}>
				<Logo size="sm" interactive={true} />
			</a>
			<div class="status-badge" title="Core Engine Operational">
				<span class="pulse-dot"></span>
				<span class="badge-text">LIVE 24 FPS</span>
			</div>
			<div class="timecode-display" aria-label="System Timecode">
				{timecode}
			</div>
		</div>

		<!-- Desktop Clean Navigation -->
		<nav class="desktop-nav" aria-label="Main Navigation">
			<!-- Studios Dropdown -->
			<div
				class="studios-dropdown-wrapper"
				role="group"
				aria-label="Creative Studios Dropdown"
				onmouseenter={() => (studiosDropdownOpen = true)}
				onmouseleave={() => (studiosDropdownOpen = false)}
			>
				<button
					type="button"
					class="nav-link studios-btn"
					class:active={studiosDropdownOpen}
					onclick={toggleStudios}
					aria-expanded={studiosDropdownOpen}
					aria-haspopup="true"
				>
					<span class="link-label">STUDIOS</span>
					<span class="chevron-icon-wrapper" class:rotated={studiosDropdownOpen}>
						<ChevronDown size={14} />
					</span>
				</button>

				{#if studiosDropdownOpen}
					<div class="studios-popover" role="menu">
						<div class="popover-header">
							<span class="mono-label">CREATIVE SUITES</span>
							<span class="badge-count">5 WORKSPACES</span>
						</div>
						<div class="popover-list">
							{#each BRAND.studioTools ?? [] as tool}
								{@const IconComponent = getStudioIcon(tool.href)}
								<a
									href={tool.href}
									class="studio-menu-item"
									onclick={closeStudios}
									role="menuitem"
								>
									<div class="item-icon-box">
										<IconComponent size={15} />
									</div>
									<div class="item-text">
										<div class="item-header-row">
											<span class="item-title">{tool.label}</span>
											<span class="item-arrow-wrapper">
												<ArrowUpRight size={12} />
											</span>
										</div>
										<span class="item-desc">{tool.desc}</span>
									</div>
								</a>
							{/each}
						</div>
					</div>
				{/if}
			</div>

			<!-- Core Page Anchors -->
			{#each BRAND.navigation as item}
				<a href={item.href} class="nav-link" onclick={closeStudios}>
					<span class="link-label">{item.label}</span>
				</a>
			{/each}
		</nav>

		<!-- Actions -->
		<div class="nav-actions">
			<button
				type="button"
				class="hw-nav-badge"
				class:online={system.backendConnected}
				class:hw-accel={system.isHardwareAccelerated}
				onclick={() => system.openModal()}
				title="Inspect Real System Hardware & Codec Capabilities"
			>
				<span class="hw-dot"></span>
				<Cpu size={12} />
				<span class="hw-text">{system.encoderLabel}</span>
			</button>

			{#if auth.isAuthenticated}
				<div
					class="user-menu-wrapper"
					role="group"
					aria-label="User Account Menu"
					onmouseenter={() => (userMenuOpen = true)}
					onmouseleave={() => (userMenuOpen = false)}
				>
					<button
						type="button"
						class="user-badge-btn"
						onclick={() => (userMenuOpen = !userMenuOpen)}
						aria-expanded={userMenuOpen}
						aria-haspopup="true"
					>
						<span class="user-avatar">{auth.userInitials}</span>
						<span class="user-meta-name">{auth.user?.full_name || auth.user?.email.split('@')[0]}</span>
						<span class="chevron-icon-wrapper" class:rotated={userMenuOpen}>
							<ChevronDown size={13} />
						</span>
					</button>

					{#if userMenuOpen}
						<div class="user-popover" role="menu">
							<div class="user-popover-header">
								<span class="user-full-email">{auth.user?.email}</span>
								<div class="quota-row">
									<HardDrive size={12} class="quota-icon" />
									<span class="quota-text">Storage: {auth.storageUsedFormatted} / {auth.storageQuotaFormatted}</span>
								</div>
								<div class="quota-bar-track">
									<div class="quota-bar-fill" style="width: {Math.min(100, auth.user?.storage_usage_percent || 0)}%;"></div>
								</div>
							</div>
							<div class="user-popover-actions">
								<a href="/workspace" class="user-menu-item" onclick={() => (userMenuOpen = false)}>
									<Layers size={14} />
									<span>Workspace</span>
								</a>
								<a href="/editor" class="user-menu-item" onclick={() => (userMenuOpen = false)}>
									<Film size={14} />
									<span>Editor Studio</span>
								</a>
								<a href="/settings" class="user-menu-item" onclick={() => (userMenuOpen = false)}>
									<UserIcon size={14} />
									<span>Account Settings</span>
								</a>
								<button
									type="button"
									class="user-menu-item logout-btn"
									onclick={() => { userMenuOpen = false; auth.logout(); }}
								>
									<LogOut size={14} />
									<span>Sign Out</span>
								</button>
							</div>
						</div>
					{/if}
				</div>

				<a href="/editor" class="btn-primary open-editor-btn" onclick={closeStudios}>
					<span>Open Editor</span>
					<ArrowUpRight size={16} strokeWidth={2.4} />
				</a>
			{:else}
				<a href="/login" class="nav-signin-link" onclick={closeStudios}>
					<span>Sign In</span>
				</a>

				<a href="/register" class="btn-primary open-editor-btn" onclick={closeStudios}>
					<span>Create Account</span>
					<ArrowUpRight size={16} strokeWidth={2.4} />
				</a>
			{/if}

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
				<span class="mono-tag">FRAMORA NAVIGATION</span>
				<span class="drawer-timecode">{timecode}</span>
			</div>

			<!-- Studios Section -->
			<div class="drawer-section">
				<span class="drawer-section-title">CREATIVE STUDIOS</span>
				<div class="drawer-studios-grid">
					{#each BRAND.studioTools ?? [] as tool}
						{@const IconComponent = getStudioIcon(tool.href)}
						<a
							href={tool.href}
							class="drawer-studio-card"
							onclick={() => (mobileMenuOpen = false)}
						>
							<div class="drawer-studio-icon">
								<IconComponent size={16} />
							</div>
							<div class="drawer-studio-content">
								<span class="drawer-studio-name">{tool.label}</span>
								<span class="drawer-studio-desc">{tool.desc}</span>
							</div>
							<span class="drawer-card-arrow-wrapper">
								<ArrowUpRight size={14} />
							</span>
						</a>
					{/each}
				</div>
			</div>

			<!-- Platform Links -->
			<div class="drawer-section">
				<span class="drawer-section-title">PLATFORM</span>
				<div class="drawer-links">
					{#each BRAND.navigation as item}
						<a
							href={item.href}
							class="drawer-link"
							onclick={() => (mobileMenuOpen = false)}
						>
							<span>{item.label}</span>
							<ArrowUpRight size={14} />
						</a>
					{/each}
				</div>
			</div>

			<div class="drawer-footer">
				{#if auth.isAuthenticated}
					<div class="drawer-user-info">
						<span class="drawer-user-email">{auth.user?.email}</span>
						<button
							type="button"
							class="drawer-logout-btn"
							onclick={() => { mobileMenuOpen = false; auth.logout(); }}
						>
							<LogOut size={14} />
							<span>Sign Out</span>
						</button>
					</div>
					<a
						href="/editor"
						class="btn-primary drawer-editor-btn"
						onclick={() => (mobileMenuOpen = false)}
					>
						<span>Open Editor Studio</span>
						<ArrowUpRight size={16} />
					</a>
				{:else}
					<div class="drawer-auth-buttons">
						<a
							href="/login"
							class="drawer-signin-btn"
							onclick={() => (mobileMenuOpen = false)}
						>
							<span>Sign In</span>
						</a>
						<a
							href="/register"
							class="btn-primary drawer-editor-btn"
							onclick={() => (mobileMenuOpen = false)}
						>
							<span>Create Studio Account</span>
							<ArrowUpRight size={16} />
						</a>
					</div>
				{/if}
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
		background: rgba(5, 5, 7, 0.92);
		backdrop-filter: blur(16px);
		-webkit-backdrop-filter: blur(16px);
		border-bottom: 1px solid var(--border-subtle);
		transition: background-color var(--duration-normal) var(--ease-editorial);
	}

	.nav-inner {
		max-width: 1440px;
		margin: 0 auto;
		height: 60px;
		padding: 0 1.25rem;
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 0.75rem;
	}

	.brand-zone {
		display: flex;
		align-items: center;
		gap: 1rem;
		flex-shrink: 0;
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
		gap: 0.35rem;
		padding: 3px 8px;
		border: 1px solid rgba(255, 255, 255, 0.08);
		background: rgba(255, 255, 255, 0.03);
		border-radius: var(--radius-xs);
		white-space: nowrap;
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
		letter-spacing: 0.08em;
	}

	.timecode-display {
		font-family: var(--font-mono);
		font-size: 0.75rem;
		color: var(--text-muted);
		letter-spacing: 0.08em;
		padding-left: 0.75rem;
		border-left: 1px solid var(--border-subtle);
		white-space: nowrap;
	}

	@media (max-width: 1480px) {
		.timecode-display,
		.hw-nav-badge {
			display: none;
		}
	}

	@media (max-width: 900px) {
		.status-badge {
			display: none;
		}
	}

	/* Desktop Navigation */
	.desktop-nav {
		display: flex;
		align-items: center;
		gap: 1.5rem;
		flex: 1;
		justify-content: center;
	}

	@media (max-width: 860px) {
		.desktop-nav {
			display: none;
		}
	}

	.nav-link {
		position: relative;
		font-family: var(--font-mono);
		font-size: 0.78rem;
		letter-spacing: 0.08em;
		text-transform: uppercase;
		color: var(--text-secondary);
		text-decoration: none;
		padding: 0.4rem 0;
		display: inline-flex;
		align-items: center;
		gap: 0.35rem;
		background: none;
		border: none;
		cursor: pointer;
		white-space: nowrap;
		transition: color var(--duration-fast) var(--ease-editorial);
	}

	.nav-link:hover,
	.nav-link.active {
		color: var(--color-lime);
	}

	.chevron-icon-wrapper {
		display: inline-flex;
		align-items: center;
		transition: transform 0.2s ease, color 0.15s ease;
		color: var(--text-muted);
	}

	.chevron-icon-wrapper.rotated {
		transform: rotate(180deg);
		color: var(--color-lime);
	}

	.studios-btn:hover .chevron-icon-wrapper {
		color: var(--color-lime);
	}

	/* Studios Dropdown Popover */
	.studios-dropdown-wrapper {
		position: relative;
		display: inline-block;
	}

	.studios-popover {
		position: absolute;
		top: calc(100% + 12px);
		left: 50%;
		transform: translateX(-50%);
		width: 340px;
		background: #090a0d;
		border: 1px solid var(--border-medium);
		box-shadow: 0 16px 40px rgba(0, 0, 0, 0.7), 0 0 20px rgba(212, 255, 0, 0.04);
		border-radius: var(--radius-sm);
		padding: 0.75rem;
		z-index: 1050;
		animation: popover-fade 0.15s ease-out;
	}

	@keyframes popover-fade {
		from {
			opacity: 0;
			transform: translateX(-50%) translateY(-6px);
		}
		to {
			opacity: 1;
			transform: translateX(-50%) translateY(0);
		}
	}

	.popover-header {
		display: flex;
		align-items: center;
		justify-content: space-between;
		padding: 0.4rem 0.5rem 0.6rem;
		border-bottom: 1px solid var(--border-subtle);
		margin-bottom: 0.4rem;
	}

	.mono-label {
		font-family: var(--font-mono);
		font-size: 0.625rem;
		letter-spacing: 0.12em;
		color: var(--text-muted);
	}

	.badge-count {
		font-family: var(--font-mono);
		font-size: 0.58rem;
		padding: 1px 5px;
		background: rgba(212, 255, 0, 0.1);
		color: var(--color-lime);
		border: 1px solid rgba(212, 255, 0, 0.25);
		border-radius: 2px;
	}

	.popover-list {
		display: flex;
		flex-direction: column;
		gap: 0.25rem;
	}

	.studio-menu-item {
		display: flex;
		align-items: flex-start;
		gap: 0.75rem;
		padding: 0.55rem 0.65rem;
		border-radius: var(--radius-xs);
		text-decoration: none;
		border: 1px solid transparent;
		transition: all 0.15s ease;
	}

	.studio-menu-item:hover {
		background: rgba(255, 255, 255, 0.03);
		border-color: rgba(212, 255, 0, 0.2);
	}

	.item-icon-box {
		width: 28px;
		height: 28px;
		display: flex;
		align-items: center;
		justify-content: center;
		background: rgba(255, 255, 255, 0.03);
		border: 1px solid var(--border-subtle);
		border-radius: 4px;
		color: var(--text-secondary);
		flex-shrink: 0;
		margin-top: 2px;
		transition: all 0.15s ease;
	}

	.studio-menu-item:hover .item-icon-box {
		background: rgba(212, 255, 0, 0.1);
		border-color: var(--color-lime);
		color: var(--color-lime);
	}

	.item-text {
		display: flex;
		flex-direction: column;
		gap: 0.15rem;
		flex: 1;
		min-width: 0;
	}

	.item-header-row {
		display: flex;
		align-items: center;
		justify-content: space-between;
	}

	.item-title {
		font-family: var(--font-mono);
		font-size: 0.75rem;
		font-weight: 600;
		color: var(--text-primary);
		letter-spacing: 0.04em;
	}

	.studio-menu-item:hover .item-title {
		color: var(--color-lime);
	}

	.item-arrow-wrapper {
		display: inline-flex;
		align-items: center;
		color: var(--text-muted);
		opacity: 0;
		transform: translateX(-4px);
		transition: all 0.15s ease;
	}

	.studio-menu-item:hover .item-arrow-wrapper {
		opacity: 1;
		transform: translateX(0);
		color: var(--color-lime);
	}

	.item-desc {
		font-size: 0.68rem;
		color: var(--text-muted);
		line-height: 1.3;
	}

	/* Nav Actions */
	.nav-actions {
		display: flex;
		align-items: center;
		gap: 0.75rem;
		flex-shrink: 0;
	}

	.hw-nav-badge {
		display: inline-flex;
		align-items: center;
		gap: 0.4rem;
		padding: 4px 9px;
		background: rgba(255, 255, 255, 0.03);
		border: 1px solid var(--border-subtle);
		border-radius: var(--radius-xs);
		color: var(--text-secondary);
		font-family: var(--font-mono);
		font-size: 0.65rem;
		letter-spacing: 0.06em;
		cursor: pointer;
		transition: all 0.15s ease;
		white-space: nowrap;
	}

	.hw-nav-badge:hover {
		border-color: var(--border-medium);
		color: var(--text-primary);
		background: rgba(255, 255, 255, 0.06);
	}

	.hw-dot {
		width: 5px;
		height: 5px;
		border-radius: 50%;
		background: #888;
	}

	.hw-nav-badge.online .hw-dot {
		background: var(--color-lime);
		box-shadow: 0 0 6px var(--color-lime);
	}

	.hw-nav-badge.hw-accel {
		border-color: rgba(212, 255, 0, 0.3);
		color: var(--color-lime);
	}

	@media (max-width: 1080px) {
		.hw-nav-badge {
			display: none;
		}
	}

	.nav-signin-link {
		color: var(--text-secondary);
		text-decoration: none;
		font-family: var(--font-mono);
		font-size: 0.78rem;
		letter-spacing: 0.06em;
		padding: 6px 12px;
		border-radius: var(--radius-xs);
		transition: color var(--duration-fast);
	}

	.nav-signin-link:hover {
		color: var(--color-lime);
	}

	.user-menu-wrapper {
		position: relative;
	}

	.user-badge-btn {
		display: inline-flex;
		align-items: center;
		gap: 0.5rem;
		background: var(--bg-surface);
		border: 1px solid var(--border-medium);
		padding: 3px 8px 3px 4px;
		border-radius: var(--radius-xs);
		cursor: pointer;
		transition: border-color var(--duration-fast);
	}

	.user-badge-btn:hover {
		border-color: var(--color-lime);
	}

	.user-avatar {
		width: 24px;
		height: 24px;
		border-radius: 2px;
		background: var(--bg-surface-elevated);
		border: 1px solid var(--color-lime);
		color: var(--color-lime);
		font-family: var(--font-mono);
		font-size: 0.65rem;
		font-weight: 700;
		display: flex;
		align-items: center;
		justify-content: center;
	}

	.user-meta-name {
		font-family: var(--font-mono);
		font-size: 0.72rem;
		color: var(--text-primary);
		max-width: 110px;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	:global(.user-chevron) {
		color: var(--text-muted);
		transition: transform var(--duration-fast);
	}

	:global(.user-chevron.rotated) {
		transform: rotate(180deg);
	}

	.user-popover {
		position: absolute;
		top: calc(100% + 8px);
		right: 0;
		width: 230px;
		background: var(--bg-surface-elevated);
		border: 1px solid var(--border-medium);
		border-radius: var(--radius-xs);
		box-shadow: 0 12px 30px rgba(0, 0, 0, 0.7);
		z-index: 1001;
		overflow: hidden;
		animation: popover-fade 0.18s ease-out;
	}

	.user-popover-header {
		padding: var(--space-3) var(--space-4);
		border-bottom: 1px solid var(--border-subtle);
		display: flex;
		flex-direction: column;
		gap: 6px;
	}

	.user-full-email {
		font-family: var(--font-mono);
		font-size: 0.7rem;
		color: var(--text-secondary);
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.quota-row {
		display: flex;
		align-items: center;
		gap: 5px;
	}

	:global(.quota-icon) {
		color: var(--color-lime);
		flex-shrink: 0;
	}

	.quota-text {
		font-family: var(--font-mono);
		font-size: 0.64rem;
		color: var(--text-muted);
	}

	.quota-bar-track {
		width: 100%;
		height: 3px;
		background: var(--bg-surface);
		border-radius: 1px;
		overflow: hidden;
	}

	.quota-bar-fill {
		height: 100%;
		background: var(--color-lime);
	}

	.user-popover-actions {
		padding: 4px;
		display: flex;
		flex-direction: column;
		gap: 2px;
	}

	.user-menu-item {
		display: flex;
		align-items: center;
		gap: 8px;
		padding: 8px 10px;
		border-radius: var(--radius-xs);
		font-size: 0.78rem;
		color: var(--text-secondary);
		background: transparent;
		border: none;
		width: 100%;
		text-align: left;
		text-decoration: none;
		cursor: pointer;
		transition: background var(--duration-fast), color var(--duration-fast);
	}

	.user-menu-item:hover {
		background: var(--bg-surface);
		color: var(--text-primary);
	}

	.user-menu-item.logout-btn:hover {
		color: #ef4444;
	}

	.open-editor-btn {
		font-size: 0.82rem;
		padding: 0.45rem 1rem;
		letter-spacing: 0.05em;
		display: inline-flex;
		align-items: center;
		gap: 0.4rem;
	}

	.mobile-toggle {
		display: none;
		align-items: center;
		justify-content: center;
		width: 36px;
		height: 36px;
		background: var(--bg-surface);
		border: 1px solid var(--border-subtle);
		color: var(--text-primary);
		border-radius: var(--radius-xs);
		cursor: pointer;
	}

	@media (max-width: 860px) {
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
		top: 60px;
		left: 0;
		right: 0;
		max-height: calc(100vh - 60px);
		overflow-y: auto;
		background: #090a0d;
		border-bottom: 1px solid var(--border-medium);
		padding: 1.25rem;
		display: flex;
		flex-direction: column;
		gap: 1.25rem;
		box-shadow: 0 20px 40px rgba(0, 0, 0, 0.8);
	}

	.drawer-header {
		display: flex;
		justify-content: space-between;
		align-items: center;
		padding-bottom: 0.6rem;
		border-bottom: 1px solid var(--border-subtle);
	}

	.mono-tag {
		font-family: var(--font-mono);
		font-size: 0.65rem;
		letter-spacing: 0.1em;
		color: var(--text-muted);
	}

	.drawer-timecode {
		font-family: var(--font-mono);
		font-size: 0.75rem;
		color: var(--color-lime);
	}

	.drawer-section {
		display: flex;
		flex-direction: column;
		gap: 0.5rem;
	}

	.drawer-section-title {
		font-family: var(--font-mono);
		font-size: 0.65rem;
		letter-spacing: 0.12em;
		color: var(--color-lime);
		text-transform: uppercase;
	}

	.drawer-studios-grid {
		display: flex;
		flex-direction: column;
		gap: 0.4rem;
	}

	.drawer-studio-card {
		display: flex;
		align-items: center;
		gap: 0.75rem;
		padding: 0.6rem 0.75rem;
		background: rgba(255, 255, 255, 0.02);
		border: 1px solid var(--border-subtle);
		border-radius: var(--radius-xs);
		text-decoration: none;
		color: var(--text-primary);
	}

	.drawer-studio-card:active {
		border-color: var(--color-lime);
	}

	.drawer-studio-icon {
		color: var(--color-lime);
		flex-shrink: 0;
	}

	.drawer-studio-content {
		display: flex;
		flex-direction: column;
		flex: 1;
		min-width: 0;
	}

	.drawer-studio-name {
		font-family: var(--font-mono);
		font-size: 0.78rem;
		font-weight: 600;
	}

	.drawer-studio-desc {
		font-size: 0.68rem;
		color: var(--text-muted);
	}

	.drawer-card-arrow-wrapper {
		display: inline-flex;
		align-items: center;
		color: var(--text-muted);
	}

	.drawer-links {
		display: flex;
		flex-direction: column;
		gap: 0.35rem;
	}

	.drawer-link {
		display: flex;
		align-items: center;
		justify-content: space-between;
		padding: 0.5rem 0.25rem;
		font-family: var(--font-mono);
		font-size: 0.85rem;
		color: var(--text-secondary);
		text-decoration: none;
		border-bottom: 1px solid rgba(255, 255, 255, 0.04);
	}

	.drawer-link:active {
		color: var(--color-lime);
	}

	.drawer-footer {
		padding-top: 0.5rem;
	}

	.drawer-editor-btn {
		width: 100%;
		padding: 0.75rem;
		display: flex;
		align-items: center;
		justify-content: center;
		gap: 0.5rem;
		font-size: 0.85rem;
	}

	.drawer-user-info {
		display: flex;
		align-items: center;
		justify-content: space-between;
		padding: 0.5rem 0;
		margin-bottom: 0.5rem;
		border-bottom: 1px solid var(--border-subtle);
	}

	.drawer-user-email {
		font-family: var(--font-mono);
		font-size: 0.75rem;
		color: var(--text-secondary);
		overflow: hidden;
		text-overflow: ellipsis;
	}

	.drawer-logout-btn {
		background: transparent;
		border: 1px solid var(--border-medium);
		color: #ef4444;
		display: flex;
		align-items: center;
		gap: 4px;
		padding: 4px 8px;
		border-radius: var(--radius-xs);
		font-size: 0.75rem;
		cursor: pointer;
	}

	.drawer-auth-buttons {
		display: flex;
		flex-direction: column;
		gap: 0.5rem;
	}

	.drawer-signin-btn {
		width: 100%;
		padding: 0.7rem;
		display: flex;
		align-items: center;
		justify-content: center;
		border: 1px solid var(--border-medium);
		color: var(--text-primary);
		text-decoration: none;
		border-radius: var(--radius-xs);
		font-size: 0.85rem;
		font-family: var(--font-mono);
	}
</style>
