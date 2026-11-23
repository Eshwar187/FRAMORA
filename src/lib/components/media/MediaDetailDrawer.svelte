<script lang="ts">
	import type { UserMediaAsset } from '$lib/api/timelineClient';
	import { mediaLibraryStore } from '$lib/stores/mediaLibraryStore.svelte';
	import {
		X,
		Film,
		Music,
		Image as ImageIcon,
		Copy,
		Check,
		ExternalLink,
		Trash2,
		FolderGit2,
		Layers,
		CheckCircle2,
		Clock,
		Hash,
		Maximize2
	} from 'lucide-svelte';

	interface Props {
		asset: UserMediaAsset;
		onclose: () => void;
	}

	let { asset, onclose }: Props = $props();

	let copiedUrl = $state(false);
	let copiedId = $state(false);
	let copiedHash = $state(false);

	async function copyToClipboard(text: string, type: 'url' | 'id' | 'hash') {
		await navigator.clipboard.writeText(text);
		if (type === 'url') copiedUrl = true;
		if (type === 'id') copiedId = true;
		if (type === 'hash') copiedHash = true;

		setTimeout(() => {
			if (type === 'url') copiedUrl = false;
			if (type === 'id') copiedId = false;
			if (type === 'hash') copiedHash = false;
		}, 2000);
	}

	let streamFullUrl = $derived(
		`${window.location.origin}${asset.stream_url || `/storage/${asset.original_filename}`}`
	);
</script>

<div
	class="drawer-backdrop"
	onclick={(e) => { if (e.target === e.currentTarget) onclose(); }}
	role="dialog"
	aria-modal="true"
	aria-label="Asset Details"
	tabindex="-1"
	onkeydown={(e) => { if (e.key === 'Escape') onclose(); }}
>
	<div
		class="drawer-panel"
		role="document"
	>
		<!-- Header -->
		<div class="drawer-header">
			<div class="header-title-box">
				<div class="type-icon-wrapper {asset.media_type}">
					{#if asset.media_type === 'video'}
						<Film size={18} />
					{:else if asset.media_type === 'audio'}
						<Music size={18} />
					{:else}
						<ImageIcon size={18} />
					{/if}
				</div>
				<div class="header-titles">
					<h2 class="asset-title" title={asset.original_filename}>{asset.original_filename}</h2>
					<span class="asset-subtitle">{asset.media_type.toUpperCase()} • {asset.file_size_formatted}</span>
				</div>
			</div>
			<button type="button" class="close-btn" onclick={onclose} aria-label="Close drawer">
				<X size={18} />
			</button>
		</div>

		<!-- Body -->
		<div class="drawer-body">
			<!-- Media Preview Section -->
			<div class="preview-section">
				{#if asset.media_type === 'video'}
					<video
						src={asset.stream_url || `/storage/${asset.original_filename}`}
						controls
						playsinline
						class="media-player"
					>
						<track kind="captions" />
					</video>
				{:else if asset.media_type === 'audio'}
					<div class="audio-container">
						<Music size={40} class="text-sky" />
						<audio
							src={asset.stream_url || `/storage/${asset.original_filename}`}
							controls
							class="audio-player"
						></audio>
					</div>
				{:else}
					<div class="image-container">
						<img
							src={asset.stream_url || `/storage/${asset.original_filename}`}
							alt={asset.original_filename}
							class="image-preview"
						/>
					</div>
				{/if}
			</div>

			<!-- Quick Actions Toolbar -->
			<div class="quick-actions">
				<button
					type="button"
					class="quick-btn"
					onclick={() => copyToClipboard(streamFullUrl, 'url')}
				>
					{#if copiedUrl}
						<Check size={14} class="text-lime" />
						<span class="text-lime">URL Copied!</span>
					{:else}
						<Copy size={14} />
						<span>Copy Stream URL</span>
					{/if}
				</button>

				<button
					type="button"
					class="quick-btn"
					onclick={() => copyToClipboard(asset.id, 'id')}
				>
					{#if copiedId}
						<Check size={14} class="text-lime" />
						<span class="text-lime">Asset ID Copied!</span>
					{:else}
						<Hash size={14} />
						<span>Copy Asset ID</span>
					{/if}
				</button>
			</div>

			<!-- Project References Section -->
			<div class="section-card">
				<div class="section-card-header">
					<FolderGit2 size={16} />
					<h3>Project References</h3>
				</div>
				{#if asset.referencing_projects && asset.referencing_projects.length > 0}
					<p class="section-desc">This media asset is currently in use across the following active project timelines:</p>
					<div class="projects-list">
						{#each asset.referencing_projects as ref}
							<div class="project-ref-item">
								<div class="ref-info">
									<span class="ref-title">{ref.project_name}</span>
									<span class="ref-meta">{ref.clip_count} clip placement{ref.clip_count > 1 ? 's' : ''}</span>
								</div>
								<a href={`/editor?project=${ref.project_id}`} class="ref-link" title="Open in Video Editor">
									<span>Open Editor</span>
									<ExternalLink size={12} />
								</a>
							</div>
						{/each}
					</div>
				{:else}
					<div class="empty-refs">
						<span class="empty-badge">Unreferenced</span>
						<p>No active project timelines are currently using this asset. Safe to delete.</p>
					</div>
				{/if}
			</div>

			<!-- Technical Specifications -->
			<div class="section-card">
				<div class="section-card-header">
					<Layers size={16} />
					<h3>Technical Metadata</h3>
				</div>
				<div class="specs-grid">
					<div class="spec-row">
						<span class="spec-label">Format / Type</span>
						<span class="spec-val capitalize">{asset.media_type}</span>
					</div>
					{#if asset.width && asset.height}
						<div class="spec-row">
							<span class="spec-label">Dimensions</span>
							<span class="spec-val">{asset.width} x {asset.height} px</span>
						</div>
					{/if}
					{#if asset.duration_seconds > 0}
						<div class="spec-row">
							<span class="spec-label">Duration</span>
							<span class="spec-val">{asset.duration_formatted} ({asset.duration_seconds.toFixed(2)}s)</span>
						</div>
					{/if}
					{#if asset.fps_num}
						<div class="spec-row">
							<span class="spec-label">Frame Rate</span>
							<span class="spec-val">{asset.fps_num / (asset.fps_den || 1)} fps</span>
						</div>
					{/if}
					<div class="spec-row">
						<span class="spec-label">File Size</span>
						<span class="spec-val">{asset.file_size_formatted} ({asset.file_size_bytes.toLocaleString()} bytes)</span>
					</div>
					<div class="spec-row">
						<span class="spec-label">Indexing Status</span>
						<span class="spec-val status-pill {asset.indexing_status}">
							<CheckCircle2 size={12} />
							<span>{asset.indexing_status}</span>
						</span>
					</div>
					<div class="spec-row">
						<span class="spec-label">Uploaded</span>
						<span class="spec-val">{new Date(asset.created_at).toLocaleString()}</span>
					</div>
					<div class="spec-row hash-row">
						<span class="spec-label">SHA-256</span>
						<button
							type="button"
							class="hash-val"
							onclick={() => copyToClipboard(asset.content_sha256, 'hash')}
							title="Click to copy hash"
						>
							<span>{asset.content_sha256.slice(0, 16)}...{asset.content_sha256.slice(-8)}</span>
							{#if copiedHash}
								<Check size={12} class="text-lime" />
							{:else}
								<Copy size={12} />
							{/if}
						</button>
					</div>
				</div>
			</div>

			<!-- Representations Card -->
			{#if asset.representations && asset.representations.length > 0}
				<div class="section-card">
					<div class="section-card-header">
						<Maximize2 size={16} />
						<h3>Asset Representations</h3>
					</div>
					<div class="representations-list">
						{#each asset.representations as rep}
							<div class="rep-item">
								<span class="rep-type">{rep.representation_type.toUpperCase()}</span>
								<span class="rep-size">{(rep.file_size_bytes / (1024 * 1024)).toFixed(1)} MB</span>
								<span class="rep-ready {rep.is_ready ? 'ready' : 'processing'}">
									{rep.is_ready ? 'Ready' : 'Processing'}
								</span>
							</div>
						{/each}
					</div>
				</div>
			{/if}
		</div>

		<!-- Footer -->
		<div class="drawer-footer">
			<button
				type="button"
				class="delete-btn"
				onclick={() => {
					mediaLibraryStore.promptDelete(asset);
				}}
			>
				<Trash2 size={15} />
				<span>Delete Asset</span>
			</button>
			<button type="button" class="done-btn" onclick={onclose}>
				Done
			</button>
		</div>
	</div>
</div>

<style>
	.drawer-backdrop {
		position: fixed;
		inset: 0;
		background: rgba(0, 0, 0, 0.65);
		backdrop-filter: blur(4px);
		z-index: 1000;
		display: flex;
		justify-content: flex-end;
		animation: fadeIn 0.2s ease;
	}

	.drawer-panel {
		width: 100%;
		max-width: 520px;
		height: 100%;
		background: #111215;
		border-left: 1px solid rgba(255, 255, 255, 0.1);
		display: flex;
		flex-direction: column;
		box-shadow: -20px 0 50px rgba(0, 0, 0, 0.8);
		animation: slideInRight 0.25s cubic-bezier(0.16, 1, 0.3, 1);
	}

	@keyframes fadeIn {
		from { opacity: 0; }
		to { opacity: 1; }
	}

	@keyframes slideInRight {
		from { transform: translateX(100%); }
		to { transform: translateX(0); }
	}

	.drawer-header {
		padding: 18px 20px;
		border-bottom: 1px solid rgba(255, 255, 255, 0.08);
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 16px;
	}

	.header-title-box {
		display: flex;
		align-items: center;
		gap: 12px;
		min-width: 0;
	}

	.type-icon-wrapper {
		width: 36px;
		height: 36px;
		border-radius: 8px;
		background: #1c1e24;
		color: #94a3b8;
		display: flex;
		align-items: center;
		justify-content: center;
		flex-shrink: 0;
	}

	.type-icon-wrapper.audio {
		color: #38bdf8;
		background: rgba(56, 189, 248, 0.12);
	}

	.type-icon-wrapper.image {
		color: #d4ff00;
		background: rgba(212, 255, 0, 0.12);
	}

	.header-titles {
		display: flex;
		flex-direction: column;
		min-width: 0;
	}

	.asset-title {
		font-size: 15px;
		font-weight: 600;
		color: #f8fafc;
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
	}

	.asset-subtitle {
		font-size: 11px;
		color: #64748b;
		font-weight: 500;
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

	.drawer-body {
		flex: 1;
		overflow-y: auto;
		padding: 20px;
		display: flex;
		flex-direction: column;
		gap: 20px;
	}

	.preview-section {
		border-radius: 8px;
		overflow: hidden;
		background: #08090a;
		border: 1px solid rgba(255, 255, 255, 0.06);
	}

	.media-player {
		width: 100%;
		max-height: 280px;
		display: block;
		background: #000;
	}

	.audio-container {
		padding: 30px 20px;
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 16px;
		background: linear-gradient(180deg, #16181d 0%, #0d0e11 100%);
	}

	.text-sky {
		color: #38bdf8;
	}

	.audio-player {
		width: 100%;
	}

	.image-container {
		display: flex;
		align-items: center;
		justify-content: center;
		max-height: 280px;
		overflow: hidden;
	}

	.image-preview {
		max-width: 100%;
		max-height: 280px;
		object-fit: contain;
	}

	.quick-actions {
		display: grid;
		grid-template-columns: 1fr 1fr;
		gap: 10px;
	}

	.quick-btn {
		display: flex;
		align-items: center;
		justify-content: center;
		gap: 8px;
		padding: 9px 14px;
		background: #181a1f;
		border: 1px solid rgba(255, 255, 255, 0.08);
		border-radius: 6px;
		color: #cbd5e1;
		font-size: 12px;
		font-weight: 500;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.quick-btn:hover {
		border-color: rgba(255, 255, 255, 0.2);
		background: #1f2229;
		color: #f8fafc;
	}

	.text-lime {
		color: #d4ff00 !important;
	}

	.section-card {
		background: #15171c;
		border: 1px solid rgba(255, 255, 255, 0.06);
		border-radius: 8px;
		padding: 16px;
		display: flex;
		flex-direction: column;
		gap: 12px;
	}

	.section-card-header {
		display: flex;
		align-items: center;
		gap: 8px;
		color: #f1f5f9;
		font-size: 13px;
		font-weight: 600;
	}

	.section-desc {
		font-size: 12px;
		color: #94a3b8;
		line-height: 1.4;
	}

	.projects-list {
		display: flex;
		flex-direction: column;
		gap: 8px;
	}

	.project-ref-item {
		display: flex;
		align-items: center;
		justify-content: space-between;
		padding: 10px 12px;
		background: #1a1d24;
		border: 1px solid rgba(255, 255, 255, 0.06);
		border-radius: 6px;
	}

	.ref-info {
		display: flex;
		flex-direction: column;
		gap: 2px;
	}

	.ref-title {
		font-size: 13px;
		font-weight: 600;
		color: #f1f5f9;
	}

	.ref-meta {
		font-size: 11px;
		color: #38bdf8;
	}

	.ref-link {
		display: flex;
		align-items: center;
		gap: 5px;
		font-size: 12px;
		font-weight: 500;
		color: #d4ff00;
		text-decoration: none;
		padding: 4px 8px;
		border-radius: 4px;
		background: rgba(212, 255, 0, 0.08);
		border: 1px solid rgba(212, 255, 0, 0.2);
		transition: all 0.15s ease;
	}

	.ref-link:hover {
		background: rgba(212, 255, 0, 0.18);
	}

	.empty-refs {
		padding: 12px;
		background: rgba(255, 255, 255, 0.02);
		border-radius: 6px;
		font-size: 12px;
		color: #64748b;
		display: flex;
		flex-direction: column;
		gap: 6px;
	}

	.empty-badge {
		font-size: 10px;
		font-weight: 600;
		text-transform: uppercase;
		color: #10b981;
		width: fit-content;
	}

	.specs-grid {
		display: flex;
		flex-direction: column;
		gap: 8px;
	}

	.spec-row {
		display: flex;
		align-items: center;
		justify-content: space-between;
		font-size: 12px;
		padding: 6px 0;
		border-bottom: 1px solid rgba(255, 255, 255, 0.04);
	}

	.spec-label {
		color: #64748b;
	}

	.spec-val {
		color: #e2e8f0;
		font-weight: 500;
	}

	.spec-val.capitalize {
		text-transform: capitalize;
	}

	.status-pill {
		display: inline-flex;
		align-items: center;
		gap: 4px;
		color: #10b981;
		text-transform: capitalize;
	}

	.hash-row {
		border-bottom: none;
	}

	.hash-val {
		background: #1a1d24;
		border: 1px solid rgba(255, 255, 255, 0.08);
		border-radius: 4px;
		padding: 3px 6px;
		font-family: monospace;
		font-size: 11px;
		color: #94a3b8;
		cursor: pointer;
		display: flex;
		align-items: center;
		gap: 5px;
	}

	.hash-val:hover {
		color: #f1f5f9;
		border-color: rgba(255, 255, 255, 0.2);
	}

	.representations-list {
		display: flex;
		flex-direction: column;
		gap: 6px;
	}

	.rep-item {
		display: flex;
		align-items: center;
		justify-content: space-between;
		font-size: 12px;
		padding: 8px 10px;
		background: #1a1d24;
		border-radius: 6px;
	}

	.rep-type {
		font-weight: 600;
		color: #cbd5e1;
	}

	.rep-size {
		color: #64748b;
	}

	.rep-ready.ready {
		color: #10b981;
		font-size: 11px;
	}

	.rep-ready.processing {
		color: #f59e0b;
		font-size: 11px;
	}

	.drawer-footer {
		padding: 16px 20px;
		border-top: 1px solid rgba(255, 255, 255, 0.08);
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 12px;
	}

	.delete-btn {
		display: flex;
		align-items: center;
		gap: 6px;
		padding: 8px 14px;
		border-radius: 6px;
		background: rgba(239, 68, 68, 0.1);
		border: 1px solid rgba(239, 68, 68, 0.25);
		color: #f87171;
		font-size: 12px;
		font-weight: 500;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.delete-btn:hover {
		background: rgba(239, 68, 68, 0.2);
		color: #fca5a5;
	}

	.done-btn {
		padding: 8px 18px;
		border-radius: 6px;
		background: #1e2026;
		border: 1px solid rgba(255, 255, 255, 0.1);
		color: #f1f5f9;
		font-size: 13px;
		font-weight: 500;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.done-btn:hover {
		background: #282c35;
	}
</style>
