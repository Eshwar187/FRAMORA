<script lang="ts">
	import type { UserMediaAsset } from '$lib/api/timelineClient';
	import { mediaLibraryStore } from '$lib/stores/mediaLibraryStore.svelte';
	import {
		Film,
		Music,
		Image as ImageIcon,
		MoreVertical,
		FolderGit2,
		Trash2,
		Eye,
		Copy,
		Check,
		ExternalLink
	} from 'lucide-svelte';

	interface Props {
		asset: UserMediaAsset;
	}

	let { asset }: Props = $props();

	let isMenuOpen = $state(false);
	let copied = $state(false);

	function toggleMenu(e: MouseEvent) {
		e.stopPropagation();
		isMenuOpen = !isMenuOpen;
	}

	function closeMenu() {
		isMenuOpen = false;
	}

	async function copyUrl(e: MouseEvent) {
		e.stopPropagation();
		closeMenu();
		const url = `${window.location.origin}${asset.stream_url || `/storage/${asset.original_filename}`}`;
		await navigator.clipboard.writeText(url);
		copied = true;
		setTimeout(() => {
			copied = false;
		}, 2000);
	}

	function handleCardClick() {
		mediaLibraryStore.openDetail(asset);
	}

	function handleDelete(e: MouseEvent) {
		e.stopPropagation();
		closeMenu();
		mediaLibraryStore.promptDelete(asset);
	}
</script>

<svelte:window onclick={closeMenu} />

<div
	class="media-card"
	role="button"
	tabindex="0"
	onclick={handleCardClick}
	onkeydown={(e) => e.key === 'Enter' && handleCardClick()}
>
	<!-- Thumbnail Container -->
	<div class="thumbnail-wrapper">
		{#if asset.media_type === 'image'}
			<img src={asset.stream_url || `/storage/${asset.original_filename}`} alt={asset.original_filename} class="media-thumb" loading="lazy" />
		{:else if asset.media_type === 'video'}
			<div class="video-preview-box">
				<Film size={32} class="media-icon video-icon" />
				{#if asset.duration_formatted && asset.duration_formatted !== '00:00'}
					<span class="duration-badge">{asset.duration_formatted}</span>
				{/if}
				{#if asset.width && asset.height}
					<span class="resolution-badge">{asset.width}x{asset.height}</span>
				{/if}
			</div>
		{:else}
			<div class="audio-preview-box">
				<Music size={32} class="media-icon audio-icon" />
				{#if asset.duration_formatted && asset.duration_formatted !== '00:00'}
					<span class="duration-badge">{asset.duration_formatted}</span>
				{/if}
			</div>
		{/if}

		<!-- Type Pill Overlay -->
		<div class="type-badge {asset.media_type}">
			{#if asset.media_type === 'video'}
				<Film size={11} />
				<span>Video</span>
			{:else if asset.media_type === 'audio'}
				<Music size={11} />
				<span>Audio</span>
			{:else}
				<ImageIcon size={11} />
				<span>Image</span>
			{/if}
		</div>

		<!-- Menu Trigger -->
		<div class="menu-container">
			<button
				type="button"
				class="action-btn"
				onclick={toggleMenu}
				aria-label="Media asset actions"
				aria-expanded={isMenuOpen}
			>
				<MoreVertical size={16} />
			</button>

			{#if isMenuOpen}
				<div class="action-dropdown" role="menu">
					<button
						type="button"
						class="dropdown-item"
						role="menuitem"
						onclick={(e) => {
							e.stopPropagation();
							closeMenu();
							mediaLibraryStore.openDetail(asset);
						}}
					>
						<Eye size={14} />
						<span>Inspect & Preview</span>
					</button>

					<button
						type="button"
						class="dropdown-item"
						role="menuitem"
						onclick={copyUrl}
					>
						{#if copied}
							<Check size={14} class="text-lime" />
							<span class="text-lime">URL Copied!</span>
						{:else}
							<Copy size={14} />
							<span>Copy Stream URL</span>
						{/if}
					</button>

					<div class="dropdown-divider"></div>

					<button
						type="button"
						class="dropdown-item danger"
						role="menuitem"
						onclick={handleDelete}
					>
						<Trash2 size={14} />
						<span>Delete Asset</span>
					</button>
				</div>
			{/if}
		</div>
	</div>

	<!-- Info Content -->
	<div class="card-content">
		<h3 class="filename" title={asset.original_filename}>
			{asset.original_filename}
		</h3>

		<div class="card-meta">
			<span class="meta-item">{asset.file_size_formatted}</span>
			{#if asset.width && asset.height && asset.media_type === 'video'}
				<span class="meta-sep">•</span>
				<span class="meta-item">{asset.fps_num} fps</span>
			{/if}
			<span class="meta-sep">•</span>
			<span class="meta-item date">{new Date(asset.created_at).toLocaleDateString(undefined, { month: 'short', day: 'numeric' })}</span>
		</div>

		<!-- Project Usage Pill -->
		<div class="project-usage">
			{#if asset.referencing_projects && asset.referencing_projects.length > 0}
				<div class="usage-badge active" title={`Used in ${asset.referencing_projects.map((p) => p.project_name).join(', ')}`}>
					<FolderGit2 size={12} />
					<span>Used in {asset.referencing_projects.length} project{asset.referencing_projects.length > 1 ? 's' : ''}</span>
				</div>
			{:else}
				<div class="usage-badge unused">
					<span>Unused</span>
				</div>
			{/if}
		</div>
	</div>
</div>

<style>
	.media-card {
		background: #121316;
		border: 1px solid rgba(255, 255, 255, 0.08);
		border-radius: 10px;
		overflow: hidden;
		display: flex;
		flex-direction: column;
		cursor: pointer;
		transition: all 0.2s cubic-bezier(0.16, 1, 0.3, 1);
		position: relative;
		text-align: left;
	}

	.media-card:hover {
		border-color: rgba(212, 255, 0, 0.3);
		transform: translateY(-2px);
		box-shadow: 0 12px 28px -10px rgba(0, 0, 0, 0.6);
	}

	.thumbnail-wrapper {
		height: 150px;
		background: #0a0b0d;
		position: relative;
		overflow: hidden;
		display: flex;
		align-items: center;
		justify-content: center;
	}

	.media-thumb {
		width: 100%;
		height: 100%;
		object-fit: cover;
	}

	.video-preview-box,
	.audio-preview-box {
		width: 100%;
		height: 100%;
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		background: linear-gradient(145deg, #16181d 0%, #0d0e11 100%);
	}

	.media-icon {
		opacity: 0.6;
		margin-bottom: 6px;
	}

	.video-icon {
		color: #94a3b8;
	}

	.audio-icon {
		color: #38bdf8;
	}

	.duration-badge {
		position: absolute;
		bottom: 8px;
		right: 8px;
		background: rgba(0, 0, 0, 0.85);
		color: #f1f5f9;
		font-size: 11px;
		font-weight: 600;
		font-variant-numeric: tabular-nums;
		padding: 2px 6px;
		border-radius: 4px;
		border: 1px solid rgba(255, 255, 255, 0.1);
	}

	.resolution-badge {
		position: absolute;
		bottom: 8px;
		left: 8px;
		background: rgba(0, 0, 0, 0.85);
		color: #94a3b8;
		font-size: 10px;
		font-weight: 500;
		padding: 2px 6px;
		border-radius: 4px;
	}

	.type-badge {
		position: absolute;
		top: 8px;
		left: 8px;
		display: flex;
		align-items: center;
		gap: 4px;
		font-size: 10px;
		font-weight: 600;
		text-transform: uppercase;
		letter-spacing: 0.04em;
		padding: 3px 7px;
		border-radius: 4px;
		background: rgba(0, 0, 0, 0.75);
		backdrop-filter: blur(8px);
		border: 1px solid rgba(255, 255, 255, 0.08);
	}

	.type-badge.video {
		color: #e2e8f0;
	}

	.type-badge.audio {
		color: #38bdf8;
		border-color: rgba(56, 189, 248, 0.2);
	}

	.type-badge.image {
		color: #d4ff00;
		border-color: rgba(212, 255, 0, 0.2);
	}

	.menu-container {
		position: absolute;
		top: 8px;
		right: 8px;
		z-index: 10;
	}

	.action-btn {
		width: 28px;
		height: 28px;
		border-radius: 6px;
		background: rgba(18, 19, 22, 0.85);
		backdrop-filter: blur(8px);
		border: 1px solid rgba(255, 255, 255, 0.1);
		color: #94a3b8;
		display: flex;
		align-items: center;
		justify-content: center;
		cursor: pointer;
		transition: all 0.15s ease;
	}

	.action-btn:hover {
		color: #f8fafc;
		background: #1e2025;
		border-color: rgba(255, 255, 255, 0.25);
	}

	.action-dropdown {
		position: absolute;
		top: calc(100% + 4px);
		right: 0;
		width: 175px;
		background: #16181d;
		border: 1px solid rgba(255, 255, 255, 0.12);
		border-radius: 8px;
		box-shadow: 0 14px 30px rgba(0, 0, 0, 0.65);
		padding: 4px;
		display: flex;
		flex-direction: column;
		z-index: 50;
	}

	.dropdown-item {
		display: flex;
		align-items: center;
		gap: 8px;
		padding: 8px 10px;
		font-size: 12px;
		color: #cbd5e1;
		border: none;
		background: transparent;
		border-radius: 6px;
		cursor: pointer;
		transition: all 0.12s ease;
		width: 100%;
		text-align: left;
	}

	.dropdown-item:hover {
		background: rgba(255, 255, 255, 0.06);
		color: #f8fafc;
	}

	.dropdown-item.danger {
		color: #f87171;
	}

	.dropdown-item.danger:hover {
		background: rgba(239, 68, 68, 0.15);
		color: #fca5a5;
	}

	.dropdown-divider {
		height: 1px;
		background: rgba(255, 255, 255, 0.08);
		margin: 4px 0;
	}

	.text-lime {
		color: #d4ff00 !important;
	}

	.card-content {
		padding: 12px;
		display: flex;
		flex-direction: column;
		gap: 6px;
	}

	.filename {
		font-size: 13px;
		font-weight: 600;
		color: #f1f5f9;
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
		line-height: 1.3;
	}

	.card-meta {
		display: flex;
		align-items: center;
		gap: 5px;
		font-size: 11px;
		color: #64748b;
	}

	.meta-sep {
		opacity: 0.5;
	}

	.project-usage {
		margin-top: 4px;
	}

	.usage-badge {
		display: inline-flex;
		align-items: center;
		gap: 5px;
		font-size: 11px;
		font-weight: 500;
		padding: 2px 8px;
		border-radius: 4px;
	}

	.usage-badge.active {
		background: rgba(56, 189, 248, 0.12);
		color: #38bdf8;
		border: 1px solid rgba(56, 189, 248, 0.25);
	}

	.usage-badge.unused {
		background: rgba(255, 255, 255, 0.04);
		color: #64748b;
		border: 1px solid rgba(255, 255, 255, 0.05);
	}
</style>
