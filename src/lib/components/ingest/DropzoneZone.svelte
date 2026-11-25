<script lang="ts">
	import { ingest } from '$lib/stores/ingestStore.svelte';
	import { formatBytes, SUPPORTED_EXTENSIONS, MAX_UPLOAD_SIZE_MB } from '$lib/api/ingestClient';
	import { 
		UploadCloud, Film, AlertTriangle, FileVideo, CheckCircle2, 
		Clock, ArrowRight, Sparkles 
	} from 'lucide-svelte';

	let isDragging = $state(false);
	let fileInputRef = $state<HTMLInputElement | null>(null);

	function handleDragOver(e: DragEvent) {
		e.preventDefault();
		isDragging = true;
	}

	function handleDragLeave(e: DragEvent) {
		e.preventDefault();
		isDragging = false;
	}

	function handleDrop(e: DragEvent) {
		e.preventDefault();
		isDragging = false;
		if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0]) {
			ingest.setFile(e.dataTransfer.files[0]);
		}
	}

	function handleFileChange(e: Event) {
		const target = e.target as HTMLInputElement;
		if (target.files && target.files[0]) {
			ingest.setFile(target.files[0]);
		}
	}

	function triggerFilePicker() {
		if (fileInputRef) {
			fileInputRef.click();
		}
	}
</script>

<div class="dropzone-wrapper">
	<!-- Drag and Drop Active Target Area -->
	<!-- svelte-ignore a11y_click_events_have_key_events -->
	<!-- svelte-ignore a11y_no_static_element_interactions -->
	<div
		class="dropzone-box"
		class:dragging={isDragging}
		class:has-file={!!ingest.selectedFile && ingest.validation?.valid}
		class:has-error={!!ingest.errorMessage}
		ondragover={handleDragOver}
		ondragleave={handleDragLeave}
		ondrop={handleDrop}
		onclick={triggerFilePicker}
		role="button"
		tabindex="0"
	>
		<input
			bind:this={fileInputRef}
			type="file"
			accept="video/*,.mp4,.mov,.webm,.mkv,.avi"
			class="hidden-file-input"
			onchange={handleFileChange}
		/>

		<!-- Background Film Grain Ambience -->
		<div class="dropzone-corner tl"></div>
		<div class="dropzone-corner tr"></div>
		<div class="dropzone-corner bl"></div>
		<div class="dropzone-corner br"></div>

		{#if !ingest.selectedFile}
			<!-- Empty Drop State -->
			<div class="drop-empty-content">
				<div class="icon-disc">
					<UploadCloud size={32} class="upload-icon" />
				</div>
				<h3 class="drop-title">DRAG & DROP MASTER VIDEO</h3>
				<p class="drop-sub">
					Drop any 4K master, podcast, interview, or landscape video here, or <span class="highlight-link">browse files</span>.
				</p>

				<div class="format-badges-row">
					{#each SUPPORTED_EXTENSIONS as ext}
						<span class="fmt-pill">{ext.replace('.', '').toUpperCase()}</span>
					{/each}
					<span class="fmt-pill max-size">UP TO {MAX_UPLOAD_SIZE_MB}MB</span>
				</div>
			</div>
		{:else if ingest.validation?.valid}
			<!-- Valid Selected File Preview Card -->
			<div class="file-preview-card" onclick={(e) => e.stopPropagation()}>
				<div class="card-icon-col">
					<FileVideo size={36} class="video-file-icon" />
				</div>

				<div class="card-details-col">
					<div class="file-name-row">
						<span class="file-name" title={ingest.selectedFile.name}>{ingest.selectedFile.name}</span>
						<span class="valid-badge">
							<CheckCircle2 size={13} />
							<span>VALIDATED</span>
						</span>
					</div>

					<div class="file-meta-pills">
						<span class="meta-pill">{ingest.validation.fileSizeFormatted}</span>
						{#if ingest.validation.width && ingest.validation.height}
							<span class="meta-pill">{ingest.validation.width}×{ingest.validation.height}</span>
						{/if}
						{#if ingest.validation.fps}
							<span class="meta-pill">{ingest.validation.fps} FPS</span>
						{/if}
						{#if ingest.validation.duration && ingest.validation.duration > 0}
							<span class="meta-pill">
								<Clock size={11} />
								<span>{Math.round(ingest.validation.duration)}s</span>
							</span>
						{/if}
					</div>

					<div class="card-actions-row">
						<button
							type="button"
							class="change-file-btn"
							onclick={triggerFilePicker}
						>
							Choose Different File
						</button>
					</div>
				</div>
			</div>
		{/if}
	</div>

	<!-- Error Message Banner (if validation failed) -->
	{#if ingest.errorMessage && ingest.jobState !== 'uploading' && ingest.jobState !== 'processing'}
		<div class="validation-error-banner" role="alert">
			<AlertTriangle size={16} class="alert-icon" />
			<div class="error-text-block">
				<span class="error-title">Validation Error</span>
				<span class="error-msg">{ingest.errorMessage}</span>
			</div>
			<button
				type="button"
				class="btn-retry-pick"
				onclick={triggerFilePicker}
			>
				Try Another File
			</button>
		</div>
	{/if}

	<!-- Dispatch Actions Bar (When valid file is selected and waiting to start) -->
	{#if ingest.selectedFile && ingest.validation?.valid && ingest.jobState === 'idle'}
		<div class="dispatch-bar">
			<button
				type="button"
				class="btn-outline btn-reset"
				onclick={() => ingest.reset()}
			>
				Clear Selection
			</button>

			<button
				type="button"
				class="btn-primary btn-dispatch-pipeline"
				onclick={() => ingest.startUpload()}
			>
				<Sparkles size={16} />
				<span>Start Video Ingestion Pipeline</span>
				<ArrowRight size={16} />
			</button>
		</div>
	{/if}
</div>

<style>
	.dropzone-wrapper {
		display: flex;
		flex-direction: column;
		gap: 1.25rem;
		width: 100%;
	}

	.dropzone-box {
		position: relative;
		border: 1.5px dashed rgba(255, 255, 255, 0.18);
		background: #09090f;
		border-radius: var(--radius-sm);
		padding: 2.75rem 2rem;
		text-align: center;
		cursor: pointer;
		transition: all 0.22s cubic-bezier(0.16, 1, 0.3, 1);
		overflow: hidden;
		user-select: none;
	}

	.dropzone-box:hover, .dropzone-box.dragging {
		border-color: var(--color-lime);
		background: rgba(212, 255, 0, 0.03);
		box-shadow: 0 0 35px rgba(212, 255, 0, 0.1);
	}

	.dropzone-box.has-file {
		border-style: solid;
		border-color: rgba(212, 255, 0, 0.4);
		background: #0d0d16;
		padding: 1.75rem;
		cursor: default;
	}

	.dropzone-box.has-error {
		border-color: #ff4757;
		background: rgba(255, 71, 87, 0.04);
	}

	.hidden-file-input {
		display: none;
	}

	/* Corner Aesthetic Accents */
	.dropzone-corner {
		position: absolute;
		width: 10px;
		height: 10px;
		border-color: rgba(255, 255, 255, 0.3);
		border-style: solid;
		pointer-events: none;
		transition: border-color 0.2s;
	}

	.dropzone-box:hover .dropzone-corner, .dropzone-box.dragging .dropzone-corner {
		border-color: var(--color-lime);
	}

	.dropzone-corner.tl { top: -1px; left: -1px; border-width: 2px 0 0 2px; }
	.dropzone-corner.tr { top: -1px; right: -1px; border-width: 2px 2px 0 0; }
	.dropzone-corner.bl { bottom: -1px; left: -1px; border-width: 0 0 2px 2px; }
	.dropzone-corner.br { bottom: -1px; right: -1px; border-width: 0 2px 2px 0; }

	.drop-empty-content {
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 0.75rem;
	}

	.icon-disc {
		width: 52px;
		height: 52px;
		border-radius: 50%;
		background: #11111a;
		border: 1px solid var(--border-medium);
		display: flex;
		align-items: center;
		justify-content: center;
		color: var(--color-lime);
		margin-bottom: 0.25rem;
		transition: transform 0.2s cubic-bezier(0.16, 1, 0.3, 1), border-color 0.2s;
	}

	.dropzone-box:hover .icon-disc {
		transform: scale(1.08) translateY(-2px);
		border-color: var(--color-lime);
		box-shadow: 0 0 20px rgba(212, 255, 0, 0.25);
	}

	.drop-title {
		font-family: var(--font-display);
		font-size: clamp(1.05rem, 2vw, 1.25rem);
		font-weight: 800;
		letter-spacing: 0.05em;
		color: #fff;
		margin: 0;
	}

	.drop-sub {
		color: var(--text-secondary);
		font-size: 0.875rem;
		max-width: 440px;
		line-height: 1.5;
		margin: 0;
	}

	.highlight-link {
		color: var(--color-lime);
		text-decoration: underline;
		cursor: pointer;
	}

	.format-badges-row {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: center;
		gap: 0.4rem;
		margin-top: 1rem;
	}

	.fmt-pill {
		font-family: var(--font-mono);
		font-size: 0.65rem;
		background: #12121c;
		border: 1px solid var(--border-subtle);
		color: var(--text-muted);
		padding: 3px 8px;
		border-radius: 3px;
	}

	.fmt-pill.max-size {
		border-color: rgba(212, 255, 0, 0.3);
		color: var(--color-lime);
	}

	/* Valid File Card Preview */
	.file-preview-card {
		display: flex;
		align-items: center;
		gap: 1.25rem;
		text-align: left;
	}

	.card-icon-col {
		width: 56px;
		height: 56px;
		background: #151522;
		border: 1px solid rgba(212, 255, 0, 0.35);
		border-radius: var(--radius-xs);
		display: flex;
		align-items: center;
		justify-content: center;
		color: var(--color-lime);
		flex-shrink: 0;
	}

	.card-details-col {
		flex: 1;
		min-width: 0;
		display: flex;
		flex-direction: column;
		gap: 0.5rem;
	}

	.file-name-row {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 0.75rem;
	}

	.file-name {
		font-family: var(--font-mono);
		font-size: 0.95rem;
		font-weight: 600;
		color: #fff;
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
	}

	.valid-badge {
		display: inline-flex;
		align-items: center;
		gap: 0.3rem;
		background: rgba(212, 255, 0, 0.12);
		border: 1px solid rgba(212, 255, 0, 0.4);
		color: var(--color-lime);
		font-family: var(--font-mono);
		font-size: 0.65rem;
		font-weight: 700;
		padding: 2px 7px;
		border-radius: 2px;
		flex-shrink: 0;
	}

	.file-meta-pills {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.5rem;
	}

	.meta-pill {
		display: inline-flex;
		align-items: center;
		gap: 0.3rem;
		font-family: var(--font-mono);
		font-size: 0.7rem;
		background: #151522;
		color: var(--text-secondary);
		padding: 2px 8px;
		border-radius: 2px;
		border: 1px solid var(--border-subtle);
	}

	.card-actions-row {
		margin-top: 0.25rem;
	}

	.change-file-btn {
		background: transparent;
		border: none;
		color: var(--text-muted);
		font-family: var(--font-sans);
		font-size: 0.75rem;
		text-decoration: underline;
		cursor: pointer;
		padding: 0;
	}

	.change-file-btn:hover {
		color: var(--color-lime);
	}

	/* Validation Error Banner */
	.validation-error-banner {
		display: flex;
		align-items: center;
		gap: 0.85rem;
		background: rgba(255, 71, 87, 0.08);
		border: 1px solid rgba(255, 71, 87, 0.4);
		padding: 0.85rem 1.25rem;
		border-radius: var(--radius-xs);
		color: #fff;
	}

	:global(.alert-icon) {
		color: #ff4757;
		flex-shrink: 0;
	}

	.error-text-block {
		flex: 1;
		display: flex;
		flex-direction: column;
		gap: 0.15rem;
	}

	.error-title {
		font-family: var(--font-mono);
		font-size: 0.75rem;
		font-weight: 700;
		color: #ff6b81;
	}

	.error-msg {
		font-size: 0.825rem;
		color: var(--text-secondary);
	}

	.btn-retry-pick {
		background: #1c1318;
		border: 1px solid rgba(255, 71, 87, 0.5);
		color: #ff6b81;
		font-family: var(--font-mono);
		font-size: 0.7rem;
		padding: 5px 10px;
		border-radius: 3px;
		cursor: pointer;
		flex-shrink: 0;
	}

	.btn-retry-pick:hover {
		background: #ff4757;
		color: #fff;
	}

	/* Dispatch Action Bar */
	.dispatch-bar {
		display: flex;
		align-items: center;
		justify-content: flex-end;
		gap: 0.85rem;
		padding-top: 0.5rem;
	}

	.btn-dispatch-pipeline {
		display: flex;
		align-items: center;
		gap: 0.6rem;
		font-size: 0.9rem;
		padding: 0.65rem 1.4rem;
		font-weight: 700;
	}
</style>
