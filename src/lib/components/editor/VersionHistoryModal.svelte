<script lang="ts">
	import { editor } from '$lib/stores/editorStore.svelte';
	import { X, History, RotateCcw, ShieldCheck, Clock, CheckCircle2, AlertTriangle, Loader2 } from 'lucide-svelte';

	let isRestoring = $state(false);
	let restoringVersion = $state<number | null>(null);
	let errorMsg = $state<string | null>(null);

	function formatDate(isoString: string): string {
		try {
			const d = new Date(isoString);
			return d.toLocaleString(undefined, {
				month: 'short',
				day: 'numeric',
				hour: '2-digit',
				minute: '2-digit',
				second: '2-digit'
			});
		} catch {
			return isoString;
		}
	}

	async function handleRestore(versionNumber: number) {
		if (versionNumber === editor.backendVersionNumber) return;
		isRestoring = true;
		restoringVersion = versionNumber;
		errorMsg = null;

		try {
			const success = await editor.restoreVersionCheckpoint(versionNumber);
			if (!success) {
				errorMsg = editor.syncErrorMessage || 'Failed to restore checkpoint';
			}
		} catch (err: any) {
			errorMsg = err.message || 'Error restoring checkpoint';
		} finally {
			isRestoring = false;
			restoringVersion = null;
		}
	}
</script>

{#if editor.isVersionHistoryOpen}
	<!-- Backdrop -->
	<div
		class="modal-backdrop"
		role="dialog"
		aria-modal="true"
		aria-labelledby="version-history-title"
	>
		<div class="modal-card">
			<!-- Header -->
			<div class="modal-header">
				<div class="header-title-block">
					<div class="icon-bubble">
						<History size={18} class="text-indigo-400" />
					</div>
					<div>
						<h2 id="version-history-title" class="title-text">Project Version History</h2>
						<p class="subtitle-text">
							Immutable PostgreSQL checkpoints for <span class="font-mono text-zinc-300">{editor.projectName}</span>
						</p>
					</div>
				</div>
				<button
					type="button"
					class="close-btn"
					onclick={() => editor.closeVersionHistory()}
					aria-label="Close Version History"
				>
					<X size={18} />
				</button>
			</div>

			<!-- Notice banner -->
			<div class="notice-banner">
				<ShieldCheck size={16} class="text-emerald-400 shrink-0" />
				<span>
					Restoring an earlier checkpoint is non-destructive and safely appends a new version (Version {editor.backendVersionNumber + 1}) to preserve entire audit trail.
				</span>
			</div>

			{#if errorMsg}
				<div class="error-banner">
					<AlertTriangle size={16} class="text-rose-400 shrink-0" />
					<span>{errorMsg}</span>
				</div>
			{/if}

			<!-- Version List -->
			<div class="version-list-container">
				{#if editor.isLoadingVersions}
					<div class="loading-state">
						<Loader2 size={24} class="animate-spin text-indigo-400 mb-2" />
						<p class="text-xs text-zinc-400">Loading immutable checkpoints from database...</p>
					</div>
				{:else if editor.versionHistory.length === 0}
					<div class="empty-state">
						<History size={28} class="text-zinc-600 mb-2" />
						<p class="text-sm font-medium text-zinc-400">No checkpoints recorded yet</p>
						<p class="text-xs text-zinc-600">Saved operations and timeline states will appear here.</p>
					</div>
				{:else}
					<div class="version-items">
						{#each editor.versionHistory as ver (ver.id)}
							{@const isCurrent = ver.version_number === editor.backendVersionNumber}
							<div class="version-card" class:active-version={isCurrent}>
								<div class="card-left">
									<div class="version-badge" class:badge-current={isCurrent}>
										v{ver.version_number}
									</div>
									<div class="version-meta">
										<div class="flex items-center gap-2">
											<span class="change-summary font-medium text-zinc-200">
												{ver.change_summary || 'Timeline modification'}
											</span>
											{#if isCurrent}
												<span class="pill-active">
													<CheckCircle2 size={12} />
													ACTIVE
												</span>
											{/if}
										</div>
										<div class="flex items-center gap-3 text-[11px] text-zinc-500 mt-1">
											<span class="flex items-center gap-1">
												<Clock size={11} />
												{formatDate(ver.created_at)}
											</span>
											<span>•</span>
											<span>by <span class="text-zinc-400">{ver.created_by}</span></span>
										</div>
									</div>
								</div>

								<div class="card-right">
									{#if isCurrent}
										<span class="text-xs text-emerald-400 font-mono font-medium px-2 py-1 bg-emerald-500/10 rounded border border-emerald-500/20">
											Current
										</span>
									{:else}
										<button
											type="button"
											class="restore-btn"
											disabled={isRestoring}
											onclick={() => handleRestore(ver.version_number)}
										>
											{#if isRestoring && restoringVersion === ver.version_number}
												<Loader2 size={13} class="animate-spin" />
												<span>Restoring...</span>
											{:else}
												<RotateCcw size={13} />
												<span>Restore</span>
											{/if}
										</button>
									{/if}
								</div>
							</div>
						{/each}
					</div>
				{/if}
			</div>

			<!-- Footer -->
			<div class="modal-footer">
				<div class="text-[11px] text-zinc-500">
					Current project version: <span class="font-mono text-zinc-300 font-semibold">v{editor.backendVersionNumber}</span>
				</div>
				<button
					type="button"
					class="btn-secondary"
					onclick={() => editor.closeVersionHistory()}
				>
					Close
				</button>
			</div>
		</div>
	</div>
{/if}

<style>
	.modal-backdrop {
		position: fixed;
		inset: 0;
		background: rgba(0, 0, 0, 0.75);
		backdrop-filter: blur(8px);
		z-index: 1000;
		display: flex;
		align-items: center;
		justify-content: center;
		padding: 1.5rem;
	}

	.modal-card {
		background: #0d0e14;
		border: 1px solid rgba(255, 255, 255, 0.1);
		border-radius: 1rem;
		width: 100%;
		max-width: 620px;
		max-height: 85vh;
		display: flex;
		flex-direction: column;
		box-shadow: 0 25px 50px -12px rgba(0, 0, 0, 0.7), 0 0 40px rgba(99, 102, 241, 0.1);
		overflow: hidden;
	}

	.modal-header {
		padding: 1.25rem 1.5rem;
		display: flex;
		align-items: center;
		justify-content: space-between;
		border-bottom: 1px solid rgba(255, 255, 255, 0.06);
	}

	.header-title-block {
		display: flex;
		align-items: center;
		gap: 0.875rem;
	}

	.icon-bubble {
		width: 36px;
		height: 36px;
		border-radius: 0.625rem;
		background: rgba(99, 102, 241, 0.12);
		border: 1px solid rgba(99, 102, 241, 0.25);
		display: flex;
		align-items: center;
		justify-content: center;
	}

	.title-text {
		font-size: 1.05rem;
		font-weight: 600;
		color: #ffffff;
		letter-spacing: -0.01em;
	}

	.subtitle-text {
		font-size: 0.75rem;
		color: #71717a;
		margin-top: 0.125rem;
	}

	.close-btn {
		color: #71717a;
		padding: 0.5rem;
		border-radius: 0.5rem;
		transition: all 0.15s ease;
		background: transparent;
		border: none;
		cursor: pointer;
	}

	.close-btn:hover {
		color: #ffffff;
		background: rgba(255, 255, 255, 0.08);
	}

	.notice-banner {
		margin: 1rem 1.5rem 0.5rem 1.5rem;
		padding: 0.75rem 0.875rem;
		border-radius: 0.5rem;
		background: rgba(16, 185, 129, 0.08);
		border: 1px solid rgba(16, 185, 129, 0.2);
		display: flex;
		align-items: flex-start;
		gap: 0.625rem;
		font-size: 0.75rem;
		color: #a1a1aa;
		line-height: 1.4;
	}

	.error-banner {
		margin: 0.5rem 1.5rem;
		padding: 0.75rem 0.875rem;
		border-radius: 0.5rem;
		background: rgba(244, 63, 94, 0.08);
		border: 1px solid rgba(244, 63, 94, 0.2);
		display: flex;
		align-items: center;
		gap: 0.625rem;
		font-size: 0.75rem;
		color: #fda4af;
	}

	.version-list-container {
		flex: 1;
		overflow-y: auto;
		padding: 1rem 1.5rem;
		min-height: 240px;
	}

	.loading-state, .empty-state {
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		min-height: 200px;
		text-align: center;
	}

	.version-items {
		display: flex;
		flex-direction: column;
		gap: 0.625rem;
	}

	.version-card {
		padding: 0.875rem 1rem;
		background: rgba(255, 255, 255, 0.02);
		border: 1px solid rgba(255, 255, 255, 0.06);
		border-radius: 0.625rem;
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 1rem;
		transition: all 0.15s ease;
	}

	.version-card:hover {
		background: rgba(255, 255, 255, 0.04);
		border-color: rgba(255, 255, 255, 0.1);
	}

	.version-card.active-version {
		background: rgba(16, 185, 129, 0.05);
		border-color: rgba(16, 185, 129, 0.3);
	}

	.card-left {
		display: flex;
		align-items: center;
		gap: 0.875rem;
		min-width: 0;
	}

	.version-badge {
		font-size: 0.75rem;
		font-family: ui-monospace, monospace;
		font-weight: 700;
		padding: 0.25rem 0.5rem;
		border-radius: 0.375rem;
		background: rgba(255, 255, 255, 0.06);
		color: #a1a1aa;
		border: 1px solid rgba(255, 255, 255, 0.08);
	}

	.version-badge.badge-current {
		background: rgba(16, 185, 129, 0.15);
		color: #34d399;
		border-color: rgba(16, 185, 129, 0.3);
	}

	.pill-active {
		display: inline-flex;
		align-items: center;
		gap: 0.25rem;
		font-size: 0.65rem;
		font-weight: 700;
		color: #34d399;
		background: rgba(16, 185, 129, 0.15);
		padding: 0.125rem 0.375rem;
		border-radius: 9999px;
		letter-spacing: 0.04em;
	}

	.restore-btn {
		display: inline-flex;
		align-items: center;
		gap: 0.375rem;
		font-size: 0.75rem;
		font-weight: 500;
		color: #e4e4e7;
		background: rgba(255, 255, 255, 0.06);
		border: 1px solid rgba(255, 255, 255, 0.1);
		padding: 0.375rem 0.75rem;
		border-radius: 0.375rem;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.restore-btn:hover:not(:disabled) {
		background: rgba(99, 102, 241, 0.2);
		border-color: rgba(99, 102, 241, 0.4);
		color: #ffffff;
	}

	.restore-btn:disabled {
		opacity: 0.5;
		cursor: not-allowed;
	}

	.modal-footer {
		padding: 0.875rem 1.5rem;
		border-top: 1px solid rgba(255, 255, 255, 0.06);
		display: flex;
		align-items: center;
		justify-content: space-between;
		background: rgba(0, 0, 0, 0.2);
	}

	.btn-secondary {
		font-size: 0.75rem;
		font-weight: 500;
		color: #a1a1aa;
		background: rgba(255, 255, 255, 0.06);
		border: 1px solid rgba(255, 255, 255, 0.1);
		padding: 0.375rem 0.875rem;
		border-radius: 0.375rem;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.btn-secondary:hover {
		color: #ffffff;
		background: rgba(255, 255, 255, 0.1);
	}
</style>
