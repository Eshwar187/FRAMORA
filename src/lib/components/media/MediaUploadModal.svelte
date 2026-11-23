<script lang="ts">
	import { mediaLibraryStore } from '$lib/stores/mediaLibraryStore.svelte';
	import {
		X,
		UploadCloud,
		FileVideo,
		FileAudio,
		FileImage,
		AlertCircle,
		CheckCircle2,
		Loader2
	} from 'lucide-svelte';

	interface Props {
		onclose: () => void;
	}

	let { onclose }: Props = $props();

	let fileInput = $state<HTMLInputElement>();
	let isDragging = $state(false);
	let selectedFile = $state<File | null>(null);

	function handleDragOver(e: DragEvent) {
		e.preventDefault();
		isDragging = true;
	}

	function handleDragLeave() {
		isDragging = false;
	}

	function handleDrop(e: DragEvent) {
		e.preventDefault();
		isDragging = false;
		if (e.dataTransfer && e.dataTransfer.files.length > 0) {
			selectedFile = e.dataTransfer.files[0];
		}
	}

	function handleFileSelected(e: Event) {
		const target = e.target as HTMLInputElement;
		if (target.files && target.files.length > 0) {
			selectedFile = target.files[0];
		}
	}

	async function handleSubmit() {
		if (!selectedFile) return;
		try {
			await mediaLibraryStore.uploadFile(selectedFile);
			onclose();
		} catch {
			// Error managed in store
		}
	}
</script>

<div
	class="modal-backdrop"
	role="dialog"
	aria-modal="true"
	aria-label="Upload Media"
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
		<div class="modal-header">
			<div class="header-titles">
				<h2 class="modal-title">Upload Media Asset</h2>
				<span class="modal-subtitle">Add video, audio, or image sources to your workspace studio</span>
			</div>
			<button type="button" class="close-btn" onclick={onclose} aria-label="Close modal">
				<X size={18} />
			</button>
		</div>

		<!-- Body -->
		<div class="modal-body">
			{#if mediaLibraryStore.uploadError}
				<div class="error-banner">
					<AlertCircle size={16} />
					<span>{mediaLibraryStore.uploadError}</span>
				</div>
			{/if}

			{#if mediaLibraryStore.isUploading}
				<!-- Upload Progress View -->
				<div class="uploading-state">
					<Loader2 size={36} class="spinner" />
					<h3>Uploading & Processing Media...</h3>
					<span class="uploading-filename">{selectedFile?.name}</span>

					<div class="progress-bar-wrap">
						<div class="progress-fill" style="width: {mediaLibraryStore.uploadProgress}%"></div>
					</div>
					<span class="progress-percent">{mediaLibraryStore.uploadProgress}% Completed</span>
					<p class="processing-note">Validating container magic bytes, generating proxy stream, and registering source timebases.</p>
				</div>
			{:else}
				<!-- Dropzone -->
				<div
					class="dropzone"
					class:dragging={isDragging}
					class:has-file={selectedFile !== null}
					ondragover={handleDragOver}
					ondragleave={handleDragLeave}
					ondrop={handleDrop}
					onclick={() => fileInput?.click()}
					role="button"
					tabindex="0"
					onkeydown={(e) => e.key === 'Enter' && fileInput?.click()}
				>
					<input
						bind:this={fileInput}
						type="file"
						accept="video/mp4,video/quicktime,video/webm,audio/mpeg,audio/wav,audio/aac,image/png,image/jpeg,image/webp"
						onchange={handleFileSelected}
						class="file-input-hidden"
					/>

					{#if selectedFile}
						<div class="selected-file-box">
							<CheckCircle2 size={36} class="text-lime" />
							<span class="file-name">{selectedFile.name}</span>
							<span class="file-size">{(selectedFile.size / (1024 * 1024)).toFixed(1)} MB</span>
							<button
								type="button"
								class="change-btn"
								onclick={(e) => {
									e.stopPropagation();
									selectedFile = null;
								}}
							>
								Select different file
							</button>
						</div>
					{:else}
						<div class="drop-prompt">
							<div class="upload-icon-circle">
								<UploadCloud size={28} />
							</div>
							<h3>Drag and drop your media file here</h3>
							<p>or click to browse from your computer</p>

							<div class="format-badges">
								<span class="fmt-pill"><FileVideo size={12} /> MP4, MOV, WebM</span>
								<span class="fmt-pill"><FileAudio size={12} /> MP3, WAV, AAC</span>
								<span class="fmt-pill"><FileImage size={12} /> PNG, JPG, WebP</span>
							</div>
						</div>
					{/if}
				</div>

				<div class="quota-hint">
					<span>Authoritative Resumable Ingest • Max upload size 500 MB</span>
				</div>
			{/if}
		</div>

		<!-- Footer -->
		{#if !mediaLibraryStore.isUploading}
			<div class="modal-footer">
				<button type="button" class="cancel-btn" onclick={onclose}>
					Cancel
				</button>
				<button
					type="button"
					class="submit-btn"
					disabled={!selectedFile}
					onclick={handleSubmit}
				>
					<UploadCloud size={16} />
					<span>Upload Media</span>
				</button>
			</div>
		{/if}
	</div>
</div>

<style>
	.modal-backdrop {
		position: fixed;
		inset: 0;
		background: rgba(0, 0, 0, 0.7);
		backdrop-filter: blur(4px);
		z-index: 1100;
		display: flex;
		align-items: center;
		justify-content: center;
		padding: 20px;
		animation: fadeIn 0.2s ease;
	}

	.modal-panel {
		width: 100%;
		max-width: 520px;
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
		justify-content: space-between;
	}

	.header-titles {
		display: flex;
		flex-direction: column;
		gap: 3px;
	}

	.modal-title {
		font-size: 16px;
		font-weight: 600;
		color: #f8fafc;
	}

	.modal-subtitle {
		font-size: 12px;
		color: #64748b;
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
		transition: all 0.15s ease;
	}

	.close-btn:hover {
		color: #f8fafc;
		background: rgba(255, 255, 255, 0.08);
	}

	.modal-body {
		padding: 22px;
		display: flex;
		flex-direction: column;
		gap: 16px;
	}

	.error-banner {
		padding: 10px 14px;
		border-radius: 6px;
		background: rgba(239, 68, 68, 0.12);
		border: 1px solid rgba(239, 68, 68, 0.25);
		color: #f87171;
		font-size: 12px;
		display: flex;
		align-items: center;
		gap: 8px;
	}

	.dropzone {
		border: 2px dashed rgba(255, 255, 255, 0.12);
		border-radius: 10px;
		padding: 36px 20px;
		background: #0d0e11;
		text-align: center;
		cursor: pointer;
		transition: all 0.2s ease;
	}

	.dropzone:hover,
	.dropzone.dragging {
		border-color: #d4ff00;
		background: rgba(212, 255, 0, 0.03);
	}

	.dropzone.has-file {
		border-color: rgba(212, 255, 0, 0.4);
		background: rgba(212, 255, 0, 0.02);
	}

	.file-input-hidden {
		display: none;
	}

	.drop-prompt {
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 8px;
	}

	.upload-icon-circle {
		width: 52px;
		height: 52px;
		border-radius: 50%;
		background: #181a1f;
		border: 1px solid rgba(255, 255, 255, 0.08);
		color: #d4ff00;
		display: flex;
		align-items: center;
		justify-content: center;
		margin-bottom: 6px;
	}

	.drop-prompt h3 {
		font-size: 14px;
		font-weight: 600;
		color: #f1f5f9;
	}

	.drop-prompt p {
		font-size: 12px;
		color: #64748b;
	}

	.format-badges {
		display: flex;
		align-items: center;
		justify-content: center;
		gap: 8px;
		margin-top: 10px;
		flex-wrap: wrap;
	}

	.fmt-pill {
		display: inline-flex;
		align-items: center;
		gap: 4px;
		font-size: 11px;
		color: #94a3b8;
		background: #16181d;
		padding: 3px 8px;
		border-radius: 4px;
		border: 1px solid rgba(255, 255, 255, 0.06);
	}

	.selected-file-box {
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 8px;
	}

	:global(.text-lime) {
		color: #d4ff00;
	}

	.file-name {
		font-size: 14px;
		font-weight: 600;
		color: #f8fafc;
	}

	.file-size {
		font-size: 12px;
		color: #64748b;
	}

	.change-btn {
		font-size: 11px;
		color: #94a3b8;
		background: transparent;
		border: none;
		text-decoration: underline;
		cursor: pointer;
		margin-top: 4px;
	}

	.quota-hint {
		font-size: 11px;
		color: #64748b;
		text-align: center;
	}

	.uploading-state {
		display: flex;
		flex-direction: column;
		align-items: center;
		text-align: center;
		padding: 24px 10px;
		gap: 10px;
	}

	:global(.spinner) {
		color: #d4ff00;
		animation: spin 1s linear infinite;
	}

	@keyframes spin {
		from { transform: rotate(0deg); }
		to { transform: rotate(360deg); }
	}

	.uploading-filename {
		font-size: 13px;
		font-weight: 500;
		color: #94a3b8;
	}

	.progress-bar-wrap {
		width: 100%;
		height: 8px;
		background: #181a1f;
		border-radius: 4px;
		overflow: hidden;
		margin-top: 10px;
		border: 1px solid rgba(255, 255, 255, 0.06);
	}

	.progress-fill {
		height: 100%;
		background: #d4ff00;
		transition: width 0.2s ease;
	}

	.progress-percent {
		font-size: 12px;
		font-weight: 600;
		color: #d4ff00;
	}

	.processing-note {
		font-size: 11px;
		color: #64748b;
		line-height: 1.4;
		max-width: 380px;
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

	.submit-btn {
		display: flex;
		align-items: center;
		gap: 8px;
		padding: 9px 20px;
		font-size: 13px;
		font-weight: 600;
		background: #d4ff00;
		color: #000;
		border: none;
		border-radius: 6px;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.submit-btn:hover:not(:disabled) {
		background: #c3eb00;
		box-shadow: 0 4px 16px rgba(212, 255, 0, 0.25);
	}

	.submit-btn:disabled {
		opacity: 0.4;
		cursor: not-allowed;
	}
</style>
