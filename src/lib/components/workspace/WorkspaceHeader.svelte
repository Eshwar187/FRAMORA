<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/stores';
	import { auth } from '$lib/stores/authStore.svelte';
	import { workspace } from '$lib/stores/workspaceStore.svelte';
	import Logo from '$lib/components/Logo.svelte';
	import {
		Search,
		Plus,
		FolderGit2,
		Layers,
		UploadCloud,
		Download,
		HardDrive,
		Settings,
		LogOut,
		ChevronDown,
		Sparkles
	} from 'lucide-svelte';

	let currentPath = $derived($page.url.pathname);
	let isUserMenuOpen = $state(false);

	function toggleUserMenu() {
		isUserMenuOpen = !isUserMenuOpen;
	}

	function closeUserMenu() {
		isUserMenuOpen = false;
	}

	async function handleLogout() {
		closeUserMenu();
		await auth.logout();
		goto('/login');
	}

	// Compute storage utilization percent
	let storagePercent = $derived.by(() => {
		if (!auth.user || !auth.user.storage_quota_bytes) return 0;
		return Math.min(
			100,
			Math.round((auth.user.used_storage_bytes / auth.user.storage_quota_bytes) * 100)
		);
	});
</script>

<header class="workspace-header">
	<div class="header-inner">
		<!-- Left: Brand Logo & Navigation Links -->
		<div class="header-left">
			<a href="/workspace" class="brand-link" aria-label="FRAMORA Workspace Home">
				<Logo size="sm" showWordmark={true} />
			</a>

			<nav class="workspace-nav" aria-label="Workspace Navigation">
				<a href="/workspace" class="nav-item" class:active={currentPath === '/workspace'}>
					<Layers size={15} />
					<span>Workspace</span>
				</a>
				<a href="/workspace#all-projects" class="nav-item">
					<FolderGit2 size={15} />
					<span>Projects</span>
				</a>
				<a href="/editor" class="nav-item" class:active={currentPath.startsWith('/editor')}>
					<Sparkles size={15} />
					<span>Editor</span>
				</a>
				<a href="/media" class="nav-item" class:active={currentPath.startsWith('/media')}>
					<UploadCloud size={15} />
					<span>Media Library</span>
				</a>
				<a href="/exports" class="nav-item" class:active={currentPath.startsWith('/exports')}>
					<Download size={15} />
					<span>Exports</span>
				</a>
			</nav>
		</div>

		<!-- Right: Quick Search, Storage Indicator, New Project CTA, User Profile -->
		<div class="header-right">
			<!-- Quick Search Bar -->
			<div class="search-box">
				<Search size={14} class="search-icon" />
				<input
					type="text"
					bind:value={workspace.searchQuery}
					placeholder="Search projects..."
					class="search-input"
					aria-label="Search Projects"
				/>
				{#if workspace.searchQuery}
					<button
						type="button"
						class="clear-search-btn"
						onclick={() => (workspace.searchQuery = '')}
						aria-label="Clear search"
					>
						&times;
					</button>
				{/if}
			</div>

			<!-- Storage Utilization Indicator -->
			<div
				class="storage-indicator"
				title="Storage: {auth.storageUsedFormatted} of {auth.storageQuotaFormatted} ({storagePercent}% used)"
			>
				<HardDrive size={14} class="storage-icon" />
				<div class="storage-meta">
					<div class="storage-text">
						<span class="storage-used">{auth.storageUsedFormatted}</span>
						<span class="storage-total">/ {auth.storageQuotaFormatted}</span>
					</div>
					<div class="storage-track">
						<div class="storage-fill" style="width: {Math.max(4, storagePercent)}%;"></div>
					</div>
				</div>
			</div>

			<!-- Primary Action: New Project -->
			<button
				type="button"
				class="new-project-btn"
				onclick={() => workspace.openNewProjectModal()}
			>
				<Plus size={15} strokeWidth={2.5} />
				<span>New Project</span>
			</button>

			<!-- Account / Profile Menu Trigger -->
			<div class="profile-container">
				<button
					type="button"
					class="profile-trigger"
					onclick={toggleUserMenu}
					aria-expanded={isUserMenuOpen}
					aria-label="User Account Menu"
				>
					<span class="avatar-pill">{auth.userInitials}</span>
					<span class="dropdown-chevron" class:rotated={isUserMenuOpen}>
						<ChevronDown size={14} />
					</span>
				</button>

				{#if isUserMenuOpen}
					<div
						class="user-dropdown-menu"
						role="menu"
						tabindex="-1"
					>
						<div class="dropdown-header">
							<div class="user-display-name">
								{auth.user?.full_name || 'Studio Creator'}
							</div>
							<div class="user-email">{auth.user?.email}</div>
						</div>

						<div class="dropdown-storage-section">
							<div class="d-storage-label">
								<span>NVMe Storage Quota</span>
								<span class="d-storage-val">{storagePercent}%</span>
							</div>
							<div class="d-storage-track">
								<div class="d-storage-fill" style="width: {Math.max(4, storagePercent)}%;"></div>
							</div>
							<div class="d-storage-meta">
								{auth.storageUsedFormatted} of {auth.storageQuotaFormatted} used
							</div>
						</div>

						<div class="dropdown-divider"></div>

						<a
							href="/settings"
							class="dropdown-item"
							onclick={closeUserMenu}
							role="menuitem"
						>
							<Settings size={15} />
							<span>Studio Settings</span>
						</a>

						<button
							type="button"
							class="dropdown-item danger"
							onclick={handleLogout}
							role="menuitem"
						>
							<LogOut size={15} />
							<span>Sign Out</span>
						</button>
					</div>
				{/if}
			</div>
		</div>
	</div>
</header>

<style>
	.workspace-header {
		width: 100%;
		height: 64px;
		background: #0d0d12;
		border-bottom: 1px solid rgba(255, 255, 255, 0.08);
		position: sticky;
		top: 0;
		z-index: 50;
	}

	.header-inner {
		max-width: 1440px;
		height: 100%;
		margin: 0 auto;
		padding: 0 28px;
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 20px;
	}

	.header-left {
		display: flex;
		align-items: center;
		gap: 32px;
	}

	.brand-link {
		display: inline-flex;
		align-items: center;
		text-decoration: none;
	}

	.workspace-nav {
		display: flex;
		align-items: center;
		gap: 4px;
	}

	.nav-item {
		display: inline-flex;
		align-items: center;
		gap: 8px;
		padding: 7px 12px;
		border-radius: 6px;
		font-family: var(--font-sans);
		font-size: 0.84rem;
		font-weight: 500;
		color: var(--text-secondary);
		text-decoration: none;
		transition: color 180ms, background 180ms;
	}

	.nav-item:hover {
		color: var(--text-primary);
		background: rgba(255, 255, 255, 0.04);
	}

	.nav-item.active {
		color: var(--text-primary);
		background: rgba(255, 255, 255, 0.07);
	}

	.header-right {
		display: flex;
		align-items: center;
		gap: 16px;
	}

	/* Search box */
	.search-box {
		position: relative;
		display: flex;
		align-items: center;
		width: 220px;
	}

	:global(.search-icon) {
		position: absolute;
		left: 11px;
		color: var(--text-muted);
		pointer-events: none;
	}

	.search-input {
		width: 100%;
		height: 34px;
		background: #14141c;
		border: 1px solid rgba(255, 255, 255, 0.09);
		border-radius: 6px;
		padding: 0 28px 0 32px;
		font-size: 0.82rem;
		color: var(--text-primary);
		font-family: var(--font-sans);
		transition: border-color 180ms, width 180ms;
	}

	.search-input:focus {
		outline: none;
		border-color: var(--color-lime);
		width: 260px;
	}

	.search-input::placeholder {
		color: var(--text-muted);
	}

	.clear-search-btn {
		position: absolute;
		right: 8px;
		background: transparent;
		border: none;
		color: var(--text-muted);
		cursor: pointer;
		font-size: 1rem;
		line-height: 1;
		padding: 2px 4px;
	}

	.clear-search-btn:hover {
		color: var(--text-primary);
	}

	/* Storage indicator */
	.storage-indicator {
		display: flex;
		align-items: center;
		gap: 9px;
		padding: 5px 10px;
		background: rgba(255, 255, 255, 0.03);
		border: 1px solid rgba(255, 255, 255, 0.06);
		border-radius: 6px;
		cursor: default;
	}

	:global(.storage-icon) {
		color: var(--text-muted);
		flex-shrink: 0;
	}

	.storage-meta {
		display: flex;
		flex-direction: column;
		gap: 3px;
	}

	.storage-text {
		display: flex;
		align-items: baseline;
		gap: 3px;
		font-size: 0.72rem;
		line-height: 1;
	}

	.storage-used {
		font-weight: 600;
		color: var(--text-primary);
	}

	.storage-total {
		color: var(--text-muted);
	}

	.storage-track {
		width: 72px;
		height: 3px;
		background: rgba(255, 255, 255, 0.08);
		border-radius: 2px;
		overflow: hidden;
	}

	.storage-fill {
		height: 100%;
		background: var(--color-lime);
		border-radius: 2px;
	}

	/* New Project Button */
	.new-project-btn {
		display: inline-flex;
		align-items: center;
		gap: 6px;
		height: 34px;
		padding: 0 14px;
		background: var(--color-lime);
		color: #050507;
		border: none;
		border-radius: 6px;
		font-family: var(--font-sans);
		font-size: 0.84rem;
		font-weight: 600;
		cursor: pointer;
		transition: background 180ms, transform 180ms;
	}

	.new-project-btn:hover {
		background: var(--color-lime-hover);
		transform: translateY(-1px);
	}

	/* Profile / User dropdown */
	.profile-container {
		position: relative;
	}

	.profile-trigger {
		display: flex;
		align-items: center;
		gap: 6px;
		background: transparent;
		border: 1px solid rgba(255, 255, 255, 0.08);
		border-radius: 20px;
		padding: 3px 8px 3px 3px;
		cursor: pointer;
		transition: border-color 180ms;
	}

	.profile-trigger:hover {
		border-color: rgba(255, 255, 255, 0.2);
	}

	.avatar-pill {
		width: 28px;
		height: 28px;
		border-radius: 50%;
		background: linear-gradient(135deg, #2b2b3a 0%, #151520 100%);
		border: 1px solid rgba(212, 255, 0, 0.35);
		color: var(--color-lime);
		font-size: 0.72rem;
		font-weight: 700;
		display: flex;
		align-items: center;
		justify-content: center;
	}

	.dropdown-chevron {
		color: var(--text-muted);
		display: flex;
		align-items: center;
		transition: transform 180ms;
	}

	.dropdown-chevron.rotated {
		transform: rotate(180deg);
	}

	/* Dropdown Menu */
	.user-dropdown-menu {
		position: absolute;
		right: 0;
		top: calc(100% + 8px);
		width: 250px;
		background: #111118;
		border: 1px solid rgba(255, 255, 255, 0.1);
		border-radius: 8px;
		box-shadow: 0 16px 36px rgba(0, 0, 0, 0.6);
		padding: 8px;
		display: flex;
		flex-direction: column;
		z-index: 100;
	}

	.dropdown-header {
		padding: 8px 10px;
	}

	.user-display-name {
		font-size: 0.88rem;
		font-weight: 600;
		color: var(--text-primary);
	}

	.user-email {
		font-size: 0.74rem;
		color: var(--text-muted);
		word-break: break-all;
		margin-top: 2px;
	}

	.dropdown-storage-section {
		padding: 10px;
		background: rgba(255, 255, 255, 0.03);
		border-radius: 6px;
		margin: 4px 0 8px;
		display: flex;
		flex-direction: column;
		gap: 6px;
	}

	.d-storage-label {
		display: flex;
		justify-content: space-between;
		font-size: 0.72rem;
		color: var(--text-secondary);
	}

	.d-storage-val {
		color: var(--color-lime);
		font-weight: 600;
	}

	.d-storage-track {
		height: 4px;
		background: rgba(255, 255, 255, 0.08);
		border-radius: 2px;
		overflow: hidden;
	}

	.d-storage-fill {
		height: 100%;
		background: var(--color-lime);
		border-radius: 2px;
	}

	.d-storage-meta {
		font-size: 0.68rem;
		color: var(--text-muted);
	}

	.dropdown-divider {
		height: 1px;
		background: rgba(255, 255, 255, 0.06);
		margin: 4px 0;
	}

	.dropdown-item {
		display: flex;
		align-items: center;
		gap: 10px;
		width: 100%;
		padding: 8px 10px;
		background: transparent;
		border: none;
		border-radius: 6px;
		font-family: var(--font-sans);
		font-size: 0.82rem;
		color: var(--text-secondary);
		cursor: pointer;
		text-align: left;
		transition: background 150ms, color 150ms;
	}

	.dropdown-item:hover {
		background: rgba(255, 255, 255, 0.05);
		color: var(--text-primary);
	}

	.dropdown-item.danger:hover {
		background: rgba(239, 68, 68, 0.1);
		color: #f87171;
	}

	/* Responsive rules */
	@media (max-width: 900px) {
		.workspace-nav {
			display: none;
		}
		.storage-indicator {
			display: none;
		}
		.search-box {
			width: 150px;
		}
		.search-input:focus {
			width: 170px;
		}
	}

	@media (max-width: 640px) {
		.header-inner {
			padding: 0 0.75rem;
			gap: 0.5rem;
		}
		.search-box {
			display: none;
		}
		.new-project-btn {
			padding: 0.45rem 0.65rem;
			font-size: 0.72rem;
		}
		.new-project-btn span {
			display: none;
		}
		.user-name {
			display: none;
		}
	}
</style>
