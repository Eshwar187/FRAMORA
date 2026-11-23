<script lang="ts">
	import { goto } from '$app/navigation';
	import { auth } from '$lib/stores/authStore.svelte';
	import { workspace } from '$lib/stores/workspaceStore.svelte';
	import {
		X,
		Film,
		UploadCloud,
		Sparkles,
		Check,
		AlertCircle
	} from 'lucide-svelte';

	let title = $state('Master Short');
	let selectedFormat = $state<'9:16' | '16:9' | '1:1'>(
		(auth.preferences?.default_aspect_ratio as any) === '9:16' || (auth.preferences?.default_aspect_ratio as any) === '1:1'
			? (auth.preferences?.default_aspect_ratio as any)
			: '16:9'
	);
	let fps = $state<30 | 60>(auth.preferences?.default_fps === 60 ? 60 : 30);
	let isSubmitting = $state(false);
	let errorMessage = $state<string | null>(null);

	const formats = [
		{
			id: '9:16',
			label: 'Vertical Short',
			dims: '1080 × 1920',
			width: 1080,
			height: 1920,
			tag: 'Reels / Shorts / TikTok'
		},
		{
			id: '16:9',
			label: 'Cinema Landscape',
			dims: '1920 × 1080',
			width: 1920,
			height: 1080,
			tag: 'YouTube / Widescreen'
		},
		{
			id: '1:1',
			label: 'Square Format',
			dims: '1080 × 1080',
			width: 1080,
			height: 1080,
			tag: 'Feed / Square Post'
		}
	];

	function getActiveDimensions() {
		const f = formats.find((item) => item.id === selectedFormat);
		return f || formats[0];
	}

	async function handleCreateEmpty() {
		if (!title.trim()) {
			errorMessage = 'Please enter a project title.';
			return;
		}

		errorMessage = null;
		isSubmitting = true;
		const dim = getActiveDimensions();

		try {
			const project = await workspace.createNewProject({
				title: title.trim(),
				width: dim.width,
				height: dim.height,
				fpsNumerator: fps,
				fpsDenominator: 1
			});
			goto(`/editor?project=${project.id}`);
		} catch (err: any) {
			errorMessage = err?.message || 'Failed to create project.';
		} finally {
			isSubmitting = false;
		}
	}

	async function handleCreateWithUpload() {
		if (!title.trim()) {
			errorMessage = 'Please enter a project title.';
			return;
		}

		errorMessage = null;
		isSubmitting = true;
		const dim = getActiveDimensions();

		try {
			const project = await workspace.createNewProject({
				title: title.trim(),
				width: dim.width,
				height: dim.height,
				fpsNumerator: fps,
				fpsDenominator: 1
			});
			goto(`/ingest?project=${project.id}`);
		} catch (err: any) {
			errorMessage = err?.message || 'Failed to create project.';
		} finally {
			isSubmitting = false;
		}
	}

	function handleKeyDown(e: KeyboardEvent) {
		if (e.key === 'Escape') {
			workspace.closeNewProjectModal();
		}
	}
</script>

<svelte:window onkeydown={handleKeyDown} />

<!-- Modal Backdrop -->
<div
	class="modal-backdrop"
	role="dialog"
	aria-modal="true"
	aria-labelledby="modal-title"
	tabindex="-1"
	onkeydown={(e) => {
		if (e.key === 'Escape') workspace.closeNewProjectModal();
	}}
	onclick={(e) => {
		if (e.target === e.currentTarget) workspace.closeNewProjectModal();
	}}
>
	<div class="modal-card">
		<!-- Header -->
		<div class="modal-header">
			<div class="title-wrap">
				<h2 id="modal-title" class="modal-title">Create New Project</h2>
				<p class="modal-desc">Configure resolution and timeline dimensions for your video.</p>
			</div>
			<button
				type="button"
				class="close-btn"
				onclick={() => workspace.closeNewProjectModal()}
				aria-label="Close dialog"
			>
				<X size={18} />
			</button>
		</div>

		<!-- Body -->
		<div class="modal-body">
			{#if errorMessage}
				<div class="error-banner" role="alert">
					<AlertCircle size={15} class="err-icon" />
					<span>{errorMessage}</span>
				</div>
			{/if}

			<!-- Project Title Input -->
			<div class="field-group">
				<label for="project-title" class="field-label">Project Title</label>
				<input
					id="project-title"
					type="text"
					bind:value={title}
					placeholder="e.g. Summer Highlight Reel"
					class="text-input"
					disabled={isSubmitting}
				/>
			</div>

			<!-- Format Selector -->
			<div class="field-group">
				<div class="field-label-row">
					<label class="field-label" for="format-options">Aspect Ratio & Format</label>
					<span class="field-hint">Optimized for platform delivery</span>
				</div>

				<div class="format-options" id="format-options">
					{#each formats as f}
						<button
							type="button"
							class="format-card"
							class:active={selectedFormat === f.id}
							onclick={() => (selectedFormat = f.id as any)}
						>
							<div class="aspect-preview-box aspect-{f.id.replace(':', '-')}"></div>
							<div class="format-info">
								<div class="format-title-row">
									<span class="format-name">{f.label}</span>
									{#if selectedFormat === f.id}
										<Check size={14} class="check-icon" />
									{/if}
								</div>
								<div class="format-dims">{f.dims}</div>
								<div class="format-tag">{f.tag}</div>
							</div>
						</button>
					{/each}
				</div>
			</div>

			<!-- Framerate -->
			<div class="field-group">
				<label class="field-label" for="fps-selector">Frame Rate</label>
				<div class="fps-selector" id="fps-selector">
					<button
						type="button"
						class="fps-btn"
						class:active={fps === 30}
						onclick={() => (fps = 30)}
					>
						<span>30 FPS</span>
						<span class="fps-sub">Standard</span>
					</button>
					<button
						type="button"
						class="fps-btn"
						class:active={fps === 60}
						onclick={() => (fps = 60)}
					>
						<span>60 FPS</span>
						<span class="fps-sub">Smooth</span>
					</button>
				</div>
			</div>
		</div>

		<!-- Footer Actions -->
		<div class="modal-footer">
			<button
				type="button"
				class="cancel-btn"
				onclick={() => workspace.closeNewProjectModal()}
				disabled={isSubmitting}
			>
				Cancel
			</button>

			<div class="create-actions">
				<button
					type="button"
					class="upload-first-btn"
					onclick={handleCreateWithUpload}
					disabled={isSubmitting}
				>
					<UploadCloud size={15} />
					<span>Upload Video</span>
				</button>

				<button
					type="button"
					class="primary-create-btn"
					onclick={handleCreateEmpty}
					disabled={isSubmitting}
				>
					{#if isSubmitting}
						<span class="spinner"></span>
						<span>Creating…</span>
					{:else}
						<Sparkles size={15} />
						<span>Open Editor</span>
					{/if}
				</button>
			</div>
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
		max-width: 520px;
		background: #111118;
		border: 1px solid rgba(255, 255, 255, 0.1);
		border-radius: 12px;
		box-shadow: 0 24px 48px rgba(0, 0, 0, 0.6);
		display: flex;
		flex-direction: column;
		overflow: hidden;
	}

	/* Header */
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

	/* Body */
	.modal-body {
		padding: 20px 24px;
		display: flex;
		flex-direction: column;
		gap: 18px;
	}

	.error-banner {
		display: flex;
		align-items: center;
		gap: 8px;
		padding: 10px 12px;
		background: rgba(239, 68, 68, 0.1);
		border: 1px solid rgba(239, 68, 68, 0.25);
		border-radius: 6px;
		color: #fca5a5;
		font-size: 0.8rem;
	}

	.field-group {
		display: flex;
		flex-direction: column;
		gap: 7px;
	}

	.field-label-row {
		display: flex;
		justify-content: space-between;
		align-items: baseline;
	}

	.field-label {
		font-family: var(--font-sans);
		font-size: 0.82rem;
		font-weight: 600;
		color: var(--text-secondary);
	}

	.field-hint {
		font-size: 0.72rem;
		color: var(--text-muted);
	}

	.text-input {
		width: 100%;
		height: 40px;
		background: #0d0d13;
		border: 1px solid rgba(255, 255, 255, 0.1);
		border-radius: 6px;
		padding: 0 14px;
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

	/* Format cards */
	.format-options {
		display: grid;
		grid-template-columns: repeat(3, 1fr);
		gap: 10px;
	}

	.format-card {
		display: flex;
		flex-direction: column;
		align-items: center;
		padding: 14px 10px;
		background: #0d0d13;
		border: 1px solid rgba(255, 255, 255, 0.08);
		border-radius: 8px;
		cursor: pointer;
		text-align: center;
		transition: border-color 150ms, background 150ms;
	}

	.format-card:hover {
		border-color: rgba(255, 255, 255, 0.18);
		background: #14141d;
	}

	.format-card.active {
		border-color: var(--color-lime);
		background: rgba(212, 255, 0, 0.04);
	}

	.aspect-preview-box {
		background: rgba(255, 255, 255, 0.07);
		border: 1px solid rgba(255, 255, 255, 0.15);
		border-radius: 3px;
		margin-bottom: 10px;
	}

	.format-card.active .aspect-preview-box {
		border-color: var(--color-lime);
		background: rgba(212, 255, 0, 0.15);
	}

	.aspect-9-16 {
		width: 24px;
		height: 40px;
	}

	.aspect-16-9 {
		width: 40px;
		height: 24px;
	}

	.aspect-1-1 {
		width: 32px;
		height: 32px;
	}

	.format-info {
		display: flex;
		flex-direction: column;
		gap: 3px;
		width: 100%;
	}

	.format-title-row {
		display: flex;
		align-items: center;
		justify-content: center;
		gap: 4px;
	}

	.format-name {
		font-size: 0.78rem;
		font-weight: 600;
		color: var(--text-primary);
	}

	.check-icon {
		color: var(--color-lime);
	}

	.format-dims {
		font-size: 0.7rem;
		color: var(--text-secondary);
	}

	.format-tag {
		font-size: 0.65rem;
		color: var(--text-muted);
		margin-top: 2px;
	}

	/* FPS Selector */
	.fps-selector {
		display: flex;
		gap: 10px;
	}

	.fps-btn {
		flex: 1;
		padding: 10px;
		background: #0d0d13;
		border: 1px solid rgba(255, 255, 255, 0.08);
		border-radius: 6px;
		display: flex;
		align-items: center;
		justify-content: center;
		gap: 8px;
		cursor: pointer;
		color: var(--text-secondary);
		font-family: var(--font-sans);
		font-size: 0.82rem;
		font-weight: 600;
		transition: border-color 150ms, color 150ms;
	}

	.fps-btn:hover {
		border-color: rgba(255, 255, 255, 0.2);
		color: var(--text-primary);
	}

	.fps-btn.active {
		border-color: var(--color-lime);
		color: var(--color-lime);
		background: rgba(212, 255, 0, 0.04);
	}

	.fps-sub {
		font-size: 0.7rem;
		font-weight: 400;
		color: var(--text-muted);
	}

	/* Footer */
	.modal-footer {
		padding: 16px 24px;
		border-top: 1px solid rgba(255, 255, 255, 0.06);
		display: flex;
		align-items: center;
		justify-content: space-between;
		background: #0f0f15;
	}

	.cancel-btn {
		background: transparent;
		border: 1px solid rgba(255, 255, 255, 0.1);
		color: var(--text-secondary);
		padding: 8px 16px;
		border-radius: 6px;
		font-family: var(--font-sans);
		font-size: 0.82rem;
		cursor: pointer;
		transition: color 150ms, border-color 150ms;
	}

	.cancel-btn:hover {
		color: var(--text-primary);
		border-color: rgba(255, 255, 255, 0.2);
	}

	.create-actions {
		display: flex;
		align-items: center;
		gap: 10px;
	}

	.upload-first-btn {
		display: inline-flex;
		align-items: center;
		gap: 6px;
		padding: 9px 14px;
		background: rgba(255, 255, 255, 0.06);
		border: 1px solid rgba(255, 255, 255, 0.12);
		border-radius: 6px;
		color: var(--text-primary);
		font-family: var(--font-sans);
		font-size: 0.82rem;
		font-weight: 500;
		cursor: pointer;
		transition: background 150ms;
	}

	.upload-first-btn:hover:not(:disabled) {
		background: rgba(255, 255, 255, 0.1);
	}

	.primary-create-btn {
		display: inline-flex;
		align-items: center;
		gap: 6px;
		padding: 9px 16px;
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

	.primary-create-btn:hover:not(:disabled) {
		background: var(--color-lime-hover);
		transform: translateY(-1px);
	}

	.primary-create-btn:disabled,
	.upload-first-btn:disabled {
		opacity: 0.6;
		cursor: not-allowed;
	}

	.spinner {
		width: 14px;
		height: 14px;
		border: 2px solid rgba(5, 5, 7, 0.4);
		border-top-color: #050507;
		border-radius: 50%;
		animation: spin 0.75s linear infinite;
	}

	@keyframes spin {
		to { transform: rotate(360deg); }
	}
</style>
