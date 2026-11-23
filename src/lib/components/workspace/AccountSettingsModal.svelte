<script lang="ts">
	import { goto } from '$app/navigation';
	import { auth } from '$lib/stores/authStore.svelte';
	import { workspace } from '$lib/stores/workspaceStore.svelte';
	import { X, User, Mail, HardDrive, ShieldCheck, LogOut } from 'lucide-svelte';

	let isLoggingOut = $state(false);

	async function handleLogout() {
		isLoggingOut = true;
		try {
			await auth.logout();
			workspace.closeSettingsModal();
			goto('/login');
		} finally {
			isLoggingOut = false;
		}
	}

	let storagePercent = $derived.by(() => {
		if (!auth.user || !auth.user.storage_quota_bytes) return 0;
		return Math.min(
			100,
			Math.round((auth.user.used_storage_bytes / auth.user.storage_quota_bytes) * 100)
		);
	});

	function handleKeyDown(e: KeyboardEvent) {
		if (e.key === 'Escape') {
			workspace.closeSettingsModal();
		}
	}
</script>

<svelte:window onkeydown={handleKeyDown} />

<div
	class="modal-backdrop"
	role="dialog"
	aria-modal="true"
	aria-labelledby="settings-title"
	tabindex="-1"
	onkeydown={(e) => {
		if (e.key === 'Escape') workspace.closeSettingsModal();
	}}
	onclick={(e) => {
		if (e.target === e.currentTarget) workspace.closeSettingsModal();
	}}
>
	<div class="modal-card">
		<div class="modal-header">
			<div class="title-wrap">
				<h2 id="settings-title" class="modal-title">Studio Account Settings</h2>
				<p class="modal-desc">Identity, storage quotas, and security configuration.</p>
			</div>
			<button
				type="button"
				class="close-btn"
				onclick={() => workspace.closeSettingsModal()}
				aria-label="Close"
			>
				<X size={18} />
			</button>
		</div>

		<div class="modal-body">
			<!-- User Profile Info -->
			<div class="info-card">
				<div class="info-row">
					<div class="info-label">
						<User size={15} class="info-icon" />
						<span>Creator / Studio Name</span>
					</div>
					<div class="info-val">{auth.user?.full_name || 'Individual Creator'}</div>
				</div>

				<div class="info-divider"></div>

				<div class="info-row">
					<div class="info-label">
						<Mail size={15} class="info-icon" />
						<span>Studio Email</span>
					</div>
					<div class="info-val">{auth.user?.email}</div>
				</div>
			</div>

			<!-- Storage Telemetry -->
			<div class="storage-card">
				<div class="sc-header">
					<div class="sc-title-row">
						<HardDrive size={16} class="sc-icon" />
						<span class="sc-title">NVMe Storage Quota</span>
					</div>
					<span class="sc-percent">{storagePercent}%</span>
				</div>

				<div class="sc-track">
					<div class="sc-fill" style="width: {Math.max(4, storagePercent)}%;"></div>
				</div>

				<div class="sc-footer">
					<span>{auth.storageUsedFormatted} used</span>
					<span>{auth.storageQuotaFormatted} total limit</span>
				</div>
			</div>

			<!-- Security Affirmation -->
			<div class="security-card">
				<ShieldCheck size={18} class="sec-icon" />
				<div class="sec-text">
					<div class="sec-headline">Enterprise Security Active</div>
					<div class="sec-sub">
						Argon2id credential hashing, single-use JWT refresh token rotation with replay detection, and tenant-isolated project storage.
					</div>
				</div>
			</div>
		</div>

		<div class="modal-footer">
			<a
				href="/settings"
				class="manage-settings-btn"
				onclick={() => workspace.closeSettingsModal()}
			>
				<span>Open Full Studio Settings</span>
			</a>

			<button
				type="button"
				class="logout-action-btn"
				onclick={handleLogout}
				disabled={isLoggingOut}
			>
				<LogOut size={15} />
				<span>{isLoggingOut ? 'Signing out…' : 'Sign Out'}</span>
			</button>
		</div>
	</div>
</div>

<style>
	.modal-backdrop {
		position: fixed;
		inset: 0;
		background: rgba(5, 5, 7, 0.75);
		backdrop-filter: blur(4px);
		display: flex;
		align-items: center;
		justify-content: center;
		padding: 20px;
		z-index: 1000;
	}

	.modal-card {
		width: 100%;
		max-width: 480px;
		background: #111118;
		border: 1px solid rgba(255, 255, 255, 0.1);
		border-radius: 12px;
		box-shadow: 0 24px 48px rgba(0, 0, 0, 0.6);
		display: flex;
		flex-direction: column;
		overflow: hidden;
	}

	.modal-header {
		padding: 20px 24px 16px;
		display: flex;
		align-items: flex-start;
		justify-content: space-between;
		border-bottom: 1px solid rgba(255, 255, 255, 0.06);
	}

	.modal-title {
		font-family: var(--font-sans);
		font-size: 1.25rem;
		font-weight: 700;
		color: var(--text-primary);
		margin: 0;
	}

	.modal-desc {
		font-size: 0.8rem;
		color: var(--text-secondary);
		margin: 4px 0 0;
	}

	.close-btn {
		background: transparent;
		border: none;
		color: var(--text-muted);
		cursor: pointer;
		padding: 4px;
		border-radius: 4px;
		display: flex;
		align-items: center;
		transition: color 150ms;
	}

	.close-btn:hover {
		color: var(--text-primary);
	}

	.modal-body {
		padding: 20px 24px;
		display: flex;
		flex-direction: column;
		gap: 16px;
	}

	.info-card {
		background: #0d0d13;
		border: 1px solid rgba(255, 255, 255, 0.08);
		border-radius: 8px;
		padding: 14px 16px;
		display: flex;
		flex-direction: column;
		gap: 12px;
	}

	.info-row {
		display: flex;
		justify-content: space-between;
		align-items: center;
	}

	.info-label {
		display: flex;
		align-items: center;
		gap: 8px;
		font-size: 0.8rem;
		color: var(--text-muted);
	}

	.info-val {
		font-size: 0.84rem;
		font-weight: 600;
		color: var(--text-primary);
	}

	.info-divider {
		height: 1px;
		background: rgba(255, 255, 255, 0.06);
	}

	.storage-card {
		background: #0d0d13;
		border: 1px solid rgba(255, 255, 255, 0.08);
		border-radius: 8px;
		padding: 14px 16px;
		display: flex;
		flex-direction: column;
		gap: 10px;
	}

	.sc-header {
		display: flex;
		justify-content: space-between;
		align-items: center;
	}

	.sc-title-row {
		display: flex;
		align-items: center;
		gap: 8px;
	}

	.sc-title {
		font-size: 0.84rem;
		font-weight: 600;
		color: var(--text-primary);
	}

	:global(.sc-icon) {
		color: var(--color-lime);
	}

	.sc-percent {
		font-size: 0.82rem;
		font-weight: 700;
		color: var(--color-lime);
	}

	.sc-track {
		height: 6px;
		background: rgba(255, 255, 255, 0.08);
		border-radius: 3px;
		overflow: hidden;
	}

	.sc-fill {
		height: 100%;
		background: var(--color-lime);
		border-radius: 3px;
	}

	.sc-footer {
		display: flex;
		justify-content: space-between;
		font-size: 0.74rem;
		color: var(--text-muted);
	}

	.security-card {
		display: flex;
		gap: 12px;
		padding: 12px 14px;
		background: rgba(212, 255, 0, 0.04);
		border: 1px solid rgba(212, 255, 0, 0.15);
		border-radius: 8px;
	}

	:global(.sec-icon) {
		color: var(--color-lime);
		flex-shrink: 0;
		margin-top: 2px;
	}

	.sec-headline {
		font-size: 0.82rem;
		font-weight: 600;
		color: var(--text-primary);
	}

	.sec-sub {
		font-size: 0.72rem;
		color: var(--text-secondary);
		line-height: 1.4;
		margin-top: 2px;
	}

	.modal-footer {
		padding: 16px 24px;
		border-top: 1px solid rgba(255, 255, 255, 0.06);
		display: flex;
		align-items: center;
		justify-content: space-between;
		background: #0f0f15;
	}

	.logout-action-btn {
		display: inline-flex;
		align-items: center;
		gap: 8px;
		background: transparent;
		border: 1px solid rgba(239, 68, 68, 0.3);
		color: #f87171;
		padding: 8px 14px;
		border-radius: 6px;
		font-family: var(--font-sans);
		font-size: 0.82rem;
		cursor: pointer;
		transition: background 150ms;
	}

	.logout-action-btn:hover:not(:disabled) {
		background: rgba(239, 68, 68, 0.1);
	}

	.manage-settings-btn {
		display: inline-flex;
		align-items: center;
		background: var(--color-lime);
		color: #050507;
		text-decoration: none;
		border: none;
		padding: 8px 18px;
		border-radius: 6px;
		font-family: var(--font-sans);
		font-size: 0.84rem;
		font-weight: 600;
		cursor: pointer;
		transition: background 150ms;
	}

	.manage-settings-btn:hover {
		background: var(--color-lime-hover);
	}
</style>
