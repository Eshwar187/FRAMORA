<script lang="ts">
	import { mediaLibraryStore } from '$lib/stores/mediaLibraryStore.svelte';
	import {
		AlertTriangle,
		FolderGit2,
		X,
		Trash2,
		ShieldAlert
	} from 'lucide-svelte';

	interface Props {
		onclose: () => void;
	}

	let { onclose }: Props = $props();

	let asset = $derived(
		mediaLibraryStore.deleteConflict?.asset || mediaLibraryStore.selectedAsset
	);
	let references = $derived(
		mediaLibraryStore.deleteConflict?.referencingProjects || asset?.referencing_projects || []
	);
	let hasConflict = $derived(references.length > 0);

	let isDeleting = $state(false);

	async function confirmDelete(force = false) {
		if (!asset) return;
		isDeleting = true;
		try {
			const success = await mediaLibraryStore.deleteAsset(asset.id, force);
			if (success) {
				onclose();
			}
		} finally {
			isDeleting = false;
		}
	}
</script>

<div
	class="modal-backdrop"
	role="dialog"
	aria-modal="true"
	aria-label="Confirm Asset Deletion"
	tabindex="-1"
	onkeydown={(e) => {
		if (e.key === 'Escape') onclose();
	}}
	onclick={(e) => {
		if (e.target === e.currentTarget) onclose();
	}}
>
	<div class="modal-panel">
		<!-- Header -->
		<div class="modal-header {hasConflict ? 'warning-header' : ''}">
			<div class="header-icon-box">
				{#if hasConflict}
					<ShieldAlert size={22} class="icon-warning" />
				{:else}
					<Trash2 size={22} class="icon-danger" />
				{/if}
			</div>
			<div class="header-titles">
				<h2 class="modal-title">
					{#if hasConflict}
						Asset In Use — Confirm Force Deletion
					{:else}
						Delete Media Asset
					{/if}
				</h2>
				<span class="modal-subtitle">{asset?.original_filename}</span>
			</div>
			<button type="button" class="close-btn" onclick={onclose} aria-label="Close">
				<X size={18} />
			</button>
		</div>

		<!-- Body -->
		<div class="modal-body">
			{#if hasConflict}
				<div class="warning-box">
					<div class="warning-title-row">
						<AlertTriangle size={16} />
						<span>Timeline Dependency Guard</span>
					</div>
					<p>
						This media asset is currently placed on active sequences in
						<strong>{references.length} project{references.length > 1 ? 's' : ''}</strong>. Deleting it will result in media offline placeholders for editors working on these timelines.
					</p>

					<div class="referenced-projects-list">
						{#each references as ref}
							<div class="ref-row">
								<div class="ref-project-name">
									<FolderGit2 size={14} />
									<span>{ref.project_name}</span>
								</div>
								<span class="ref-clips-count">{ref.clip_count} clip{ref.clip_count > 1 ? 's' : ''}</span>
							</div>
						{/each}
					</div>
				</div>
			{:else}
				<p class="normal-confirm-text">
					Are you sure you want to delete <strong>{asset?.original_filename}</strong> from your media library? This action cannot be undone.
				</p>
			{/if}
		</div>

		<!-- Footer -->
		<div class="modal-footer">
			<button type="button" class="cancel-btn" onclick={onclose} disabled={isDeleting}>
				Cancel
			</button>

			{#if hasConflict}
				<button
					type="button"
					class="force-delete-btn"
					onclick={() => confirmDelete(true)}
					disabled={isDeleting}
				>
					<Trash2 size={15} />
					<span>{isDeleting ? 'Deleting...' : 'Force Delete Anyway'}</span>
				</button>
			{:else}
				<button
					type="button"
					class="delete-btn"
					onclick={() => confirmDelete(false)}
					disabled={isDeleting}
				>
					<Trash2 size={15} />
					<span>{isDeleting ? 'Deleting...' : 'Delete Asset'}</span>
				</button>
			{/if}
		</div>
	</div>
</div>

<style>
	.modal-backdrop {
		position: fixed;
		inset: 0;
		background: rgba(0, 0, 0, 0.75);
		backdrop-filter: blur(4px);
		z-index: 1200;
		display: flex;
		align-items: center;
		justify-content: center;
		padding: 20px;
		animation: fadeIn 0.2s ease;
	}

	.modal-panel {
		width: 100%;
		max-width: 480px;
		background: #121316;
		border: 1px solid rgba(255, 255, 255, 0.1);
		border-radius: 12px;
		overflow: hidden;
		box-shadow: 0 25px 60px rgba(0, 0, 0, 0.85);
		display: flex;
		flex-direction: column;
	}

	@keyframes fadeIn {
		from { opacity: 0; }
		to { opacity: 1; }
	}

	.modal-header {
		padding: 18px 22px;
		border-bottom: 1px solid rgba(255, 255, 255, 0.08);
		display: flex;
		align-items: center;
		gap: 14px;
	}

	.header-icon-box {
		width: 40px;
		height: 40px;
		border-radius: 8px;
		background: #1a1d24;
		display: flex;
		align-items: center;
		justify-content: center;
		flex-shrink: 0;
	}

	:global(.icon-warning) {
		color: #f59e0b;
	}

	:global(.icon-danger) {
		color: #f87171;
	}

	.header-titles {
		flex: 1;
		display: flex;
		flex-direction: column;
		gap: 3px;
		min-width: 0;
	}

	.modal-title {
		font-size: 15px;
		font-weight: 600;
		color: #f8fafc;
	}

	.modal-subtitle {
		font-size: 12px;
		color: #64748b;
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
	}

	.close-btn {
		width: 32px;
		height: 32px;
		border-radius: 6px;
		background: transparent;
		border: none;
		color: #94a3b8;
		display: flex;
		align-items: center;
		justify-content: center;
		cursor: pointer;
	}

	.close-btn:hover {
		color: #f8fafc;
		background: rgba(255, 255, 255, 0.08);
	}

	.modal-body {
		padding: 22px;
		display: flex;
		flex-direction: column;
		gap: 14px;
	}

	.normal-confirm-text {
		font-size: 13px;
		color: #cbd5e1;
		line-height: 1.5;
	}

	.warning-box {
		padding: 16px;
		background: rgba(245, 158, 11, 0.08);
		border: 1px solid rgba(245, 158, 11, 0.25);
		border-radius: 8px;
		display: flex;
		flex-direction: column;
		gap: 10px;
	}

	.warning-title-row {
		display: flex;
		align-items: center;
		gap: 8px;
		color: #f59e0b;
		font-size: 13px;
		font-weight: 600;
	}

	.warning-box p {
		font-size: 12px;
		color: #e2e8f0;
		line-height: 1.45;
		margin: 0;
	}

	.referenced-projects-list {
		display: flex;
		flex-direction: column;
		gap: 6px;
		margin-top: 4px;
	}

	.ref-row {
		display: flex;
		align-items: center;
		justify-content: space-between;
		padding: 8px 10px;
		background: rgba(0, 0, 0, 0.3);
		border-radius: 6px;
		border: 1px solid rgba(255, 255, 255, 0.05);
	}

	.ref-project-name {
		display: flex;
		align-items: center;
		gap: 8px;
		font-size: 12px;
		font-weight: 500;
		color: #f1f5f9;
	}

	.ref-clips-count {
		font-size: 11px;
		color: #f59e0b;
		font-weight: 600;
	}

	.modal-footer {
		padding: 16px 22px;
		border-top: 1px solid rgba(255, 255, 255, 0.08);
		display: flex;
		align-items: center;
		justify-content: flex-end;
		gap: 12px;
		background: #0f1013;
	}

	.cancel-btn {
		padding: 9px 16px;
		font-size: 13px;
		font-weight: 500;
		color: #94a3b8;
		background: transparent;
		border: 1px solid rgba(255, 255, 255, 0.1);
		border-radius: 6px;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.cancel-btn:hover {
		color: #f1f5f9;
		background: rgba(255, 255, 255, 0.05);
	}

	.delete-btn {
		display: flex;
		align-items: center;
		gap: 6px;
		padding: 9px 18px;
		font-size: 13px;
		font-weight: 600;
		background: #ef4444;
		color: #fff;
		border: none;
		border-radius: 6px;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.delete-btn:hover:not(:disabled) {
		background: #dc2626;
	}

	.force-delete-btn {
		display: flex;
		align-items: center;
		gap: 6px;
		padding: 9px 18px;
		font-size: 13px;
		font-weight: 600;
		background: #d97706;
		color: #fff;
		border: none;
		border-radius: 6px;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.force-delete-btn:hover:not(:disabled) {
		background: #b45309;
	}
</style>
