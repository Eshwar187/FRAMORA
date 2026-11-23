<script lang="ts">
	import { workspace } from '$lib/stores/workspaceStore.svelte';
	import { X, Edit3, AlertCircle } from 'lucide-svelte';

	let newTitle = $state(workspace.selectedProject?.title || '');
	let isSubmitting = $state(false);
	let errorMessage = $state<string | null>(null);

	// Synchronize when selectedProject changes
	$effect(() => {
		if (workspace.selectedProject) {
			newTitle = workspace.selectedProject.title;
			errorMessage = null;
		}
	});

	async function handleSubmit(e: SubmitEvent) {
		e.preventDefault();
		if (!workspace.selectedProject) return;
		if (!newTitle.trim()) {
			errorMessage = 'Project title cannot be empty.';
			return;
		}

		errorMessage = null;
		isSubmitting = true;
		try {
			await workspace.renameCurrentProject(workspace.selectedProject.id, newTitle.trim());
		} catch (err: any) {
			errorMessage = err?.message || 'Failed to rename project.';
		} finally {
			isSubmitting = false;
		}
	}

	function handleKeyDown(e: KeyboardEvent) {
		if (e.key === 'Escape') {
			workspace.closeRenameModal();
		}
	}
</script>

<svelte:window onkeydown={handleKeyDown} />

<div
	class="modal-backdrop"
	role="dialog"
	aria-modal="true"
	aria-labelledby="rename-title"
	tabindex="-1"
	onkeydown={(e) => {
		if (e.key === 'Escape') workspace.closeRenameModal();
	}}
	onclick={(e) => {
		if (e.target === e.currentTarget) workspace.closeRenameModal();
	}}
>
	<div class="modal-card">
		<div class="modal-header">
			<div class="title-wrap">
				<h2 id="rename-title" class="modal-title">Rename Project</h2>
				<p class="modal-desc">Update the title of your project across the studio.</p>
			</div>
			<button
				type="button"
				class="close-btn"
				onclick={() => workspace.closeRenameModal()}
				aria-label="Close"
			>
				<X size={18} />
			</button>
		</div>

		<form onsubmit={handleSubmit} class="modal-form">
			<div class="modal-body">
				{#if errorMessage}
					<div class="error-banner" role="alert">
						<AlertCircle size={15} class="err-icon" />
						<span>{errorMessage}</span>
					</div>
				{/if}

				<div class="field-group">
					<label for="rename-input" class="field-label">Project Title</label>
					<input
						id="rename-input"
						type="text"
						bind:value={newTitle}
						placeholder="Enter project title"
						class="text-input"
						disabled={isSubmitting}
					/>
				</div>
			</div>

			<div class="modal-footer">
				<button
					type="button"
					class="cancel-btn"
					onclick={() => workspace.closeRenameModal()}
					disabled={isSubmitting}
				>
					Cancel
				</button>

				<button
					type="submit"
					class="save-btn"
					disabled={isSubmitting || !newTitle.trim()}
				>
					{#if isSubmitting}
						<span class="spinner"></span>
						<span>Saving…</span>
					{:else}
						<Edit3 size={14} />
						<span>Save Title</span>
					{/if}
				</button>
			</div>
		</form>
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
		border: 1px solid rgba(255, 255, 255, 0.1);
		border-radius: 12px;
		box-shadow: 0 24px 48px rgba(0, 0, 0, 0.6);
		display: flex;
		flex-direction: column;
		overflow: hidden;
	}

	.modal-header {
		padding: 18px 20px 14px;
		display: flex;
		align-items: flex-start;
		justify-content: space-between;
		border-bottom: 1px solid rgba(255, 255, 255, 0.06);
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
		color: var(--text-secondary);
		margin: 3px 0 0;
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

	.modal-form {
		display: flex;
		flex-direction: column;
	}

	.modal-body {
		padding: 18px 20px;
		display: flex;
		flex-direction: column;
		gap: 14px;
	}

	.error-banner {
		display: flex;
		align-items: center;
		gap: 8px;
		padding: 9px 12px;
		background: rgba(239, 68, 68, 0.1);
		border: 1px solid rgba(239, 68, 68, 0.25);
		border-radius: 6px;
		color: #fca5a5;
		font-size: 0.8rem;
	}

	.field-group {
		display: flex;
		flex-direction: column;
		gap: 6px;
	}

	.field-label {
		font-size: 0.8rem;
		font-weight: 600;
		color: var(--text-secondary);
	}

	.text-input {
		width: 100%;
		height: 38px;
		background: #0d0d13;
		border: 1px solid rgba(255, 255, 255, 0.1);
		border-radius: 6px;
		padding: 0 12px;
		color: var(--text-primary);
		font-family: var(--font-sans);
		font-size: 0.88rem;
		transition: border-color 150ms;
	}

	.text-input:focus {
		outline: none;
		border-color: var(--color-lime);
		box-shadow: 0 0 0 2px rgba(212, 255, 0, 0.1);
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

	.save-btn {
		display: inline-flex;
		align-items: center;
		gap: 6px;
		padding: 8px 16px;
		background: var(--color-lime);
		border: none;
		border-radius: 6px;
		color: #050507;
		font-family: var(--font-sans);
		font-size: 0.84rem;
		font-weight: 600;
		cursor: pointer;
		transition: background 150ms, transform 150ms;
	}

	.save-btn:hover:not(:disabled) {
		background: var(--color-lime-hover);
		transform: translateY(-1px);
	}

	.save-btn:disabled {
		opacity: 0.55;
		cursor: not-allowed;
	}

	.spinner {
		width: 13px;
		height: 13px;
		border: 2px solid rgba(5, 5, 7, 0.4);
		border-top-color: #050507;
		border-radius: 50%;
		animation: spin 0.75s linear infinite;
	}

	@keyframes spin {
		to { transform: rotate(360deg); }
	}
</style>
