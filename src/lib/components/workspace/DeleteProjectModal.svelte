<script lang="ts">
	import { workspace } from '$lib/stores/workspaceStore.svelte';
	import { X, AlertTriangle, Trash2 } from 'lucide-svelte';

	let isSubmitting = $state(false);
	let errorMessage = $state<string | null>(null);

	async function handleDelete() {
		if (!workspace.selectedProject) return;
		isSubmitting = true;
		errorMessage = null;

		try {
			await workspace.deleteCurrentProject(workspace.selectedProject.id);
		} catch (err: any) {
			errorMessage = err?.message || 'Failed to delete project.';
		} finally {
			isSubmitting = false;
		}
	}

	function handleKeyDown(e: KeyboardEvent) {
		if (e.key === 'Escape') {
			workspace.closeDeleteModal();
		}
	}
</script>

<svelte:window onkeydown={handleKeyDown} />

<div
	class="modal-backdrop"
	role="dialog"
	aria-modal="true"
	aria-labelledby="delete-title"
	tabindex="-1"
	onkeydown={(e) => {
		if (e.key === 'Escape') workspace.closeDeleteModal();
	}}
	onclick={(e) => {
		if (e.target === e.currentTarget) workspace.closeDeleteModal();
	}}
>
	<div class="modal-card">
		<div class="modal-header">
			<div class="header-icon-wrap">
				<AlertTriangle size={20} class="warn-icon" />
			</div>
			<div class="title-wrap">
				<h2 id="delete-title" class="modal-title">Delete Project</h2>
				<p class="modal-desc">This action cannot be undone.</p>
			</div>
			<button
				type="button"
				class="close-btn"
				onclick={() => workspace.closeDeleteModal()}
				aria-label="Close"
			>
				<X size={18} />
			</button>
		</div>

		<div class="modal-body">
			{#if errorMessage}
				<div class="error-banner" role="alert">
					<span>{errorMessage}</span>
				</div>
			{/if}

			<p class="delete-msg">
				Are you sure you want to delete
				<strong class="highlight-title">"{workspace.selectedProject?.title}"</strong>?
				The timeline state, tracks, and version checkpoints will be removed from your studio workspace.
			</p>
		</div>

		<div class="modal-footer">
			<button
				type="button"
				class="cancel-btn"
				onclick={() => workspace.closeDeleteModal()}
				disabled={isSubmitting}
			>
				Cancel
			</button>

			<button
				type="button"
				class="danger-btn"
				onclick={handleDelete}
				disabled={isSubmitting}
			>
				{#if isSubmitting}
					<span class="spinner"></span>
					<span>Deleting…</span>
				{:else}
					<Trash2 size={14} />
					<span>Delete Project</span>
				{/if}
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
		max-width: 440px;
		background: #111118;
		border: 1px solid rgba(239, 68, 68, 0.25);
		border-radius: 12px;
		box-shadow: 0 24px 48px rgba(0, 0, 0, 0.6);
		display: flex;
		flex-direction: column;
		overflow: hidden;
	}

	.modal-header {
		padding: 20px 20px 14px;
		display: flex;
		align-items: flex-start;
		gap: 12px;
		border-bottom: 1px solid rgba(255, 255, 255, 0.06);
	}

	.header-icon-wrap {
		width: 36px;
		height: 36px;
		border-radius: 8px;
		background: rgba(239, 68, 68, 0.12);
		border: 1px solid rgba(239, 68, 68, 0.25);
		display: flex;
		align-items: center;
		justify-content: center;
		flex-shrink: 0;
	}

	:global(.warn-icon) {
		color: #ef4444;
	}

	.title-wrap {
		flex: 1;
	}

	.modal-title {
		font-family: var(--font-sans);
		font-size: 1.15rem;
		font-weight: 700;
		color: var(--text-primary);
		margin: 0;
	}

	.modal-desc {
		font-size: 0.78rem;
		color: #f87171;
		margin: 2px 0 0;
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
		padding: 20px;
		display: flex;
		flex-direction: column;
		gap: 12px;
	}

	.error-banner {
		padding: 8px 12px;
		background: rgba(239, 68, 68, 0.15);
		border: 1px solid rgba(239, 68, 68, 0.3);
		border-radius: 6px;
		color: #fca5a5;
		font-size: 0.8rem;
	}

	.delete-msg {
		font-size: 0.86rem;
		color: var(--text-secondary);
		line-height: 1.5;
		margin: 0;
	}

	.highlight-title {
		color: var(--text-primary);
	}

	.modal-footer {
		padding: 14px 20px;
		border-top: 1px solid rgba(255, 255, 255, 0.06);
		display: flex;
		align-items: center;
		justify-content: flex-end;
		gap: 10px;
		background: #0f0f15;
	}

	.cancel-btn {
		background: transparent;
		border: 1px solid rgba(255, 255, 255, 0.1);
		color: var(--text-secondary);
		padding: 8px 14px;
		border-radius: 6px;
		font-family: var(--font-sans);
		font-size: 0.82rem;
		cursor: pointer;
		transition: color 150ms;
	}

	.cancel-btn:hover {
		color: var(--text-primary);
	}

	.danger-btn {
		display: inline-flex;
		align-items: center;
		gap: 6px;
		padding: 8px 16px;
		background: #dc2626;
		border: none;
		border-radius: 6px;
		color: #ffffff;
		font-family: var(--font-sans);
		font-size: 0.84rem;
		font-weight: 600;
		cursor: pointer;
		transition: background 150ms;
	}

	.danger-btn:hover:not(:disabled) {
		background: #ef4444;
	}

	.danger-btn:disabled {
		opacity: 0.6;
		cursor: not-allowed;
	}

	.spinner {
		width: 13px;
		height: 13px;
		border: 2px solid rgba(255, 255, 255, 0.4);
		border-top-color: #ffffff;
		border-radius: 50%;
		animation: spin 0.75s linear infinite;
	}

	@keyframes spin {
		to { transform: rotate(360deg); }
	}
</style>
