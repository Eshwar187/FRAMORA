<script lang="ts">
	import type { UserMediaAsset } from '$lib/api/timelineClient';
	import { mediaLibraryStore } from '$lib/stores/mediaLibraryStore.svelte';
	import {
		Film,
		Music,
		Image as ImageIcon,
		MoreHorizontal,
		FolderGit2,
		Trash2,
		Eye,
		Copy,
		Check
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

	function handleRowClick() {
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
	class="media-row"
	role="row"
	tabindex="0"
	onclick={handleRowClick}
	onkeydown={(e) => e.key === 'Enter' && handleRowClick()}
>
	<!-- Thumbnail & Name -->
	<div class="col-name">
		<div class="row-icon-box {asset.media_type}">
			{#if asset.media_type === 'video'}
				<Film size={16} />
			{:else if asset.media_type === 'audio'}
				<Music size={16} />
			{:else}
				<ImageIcon size={16} />
			{/if}
		</div>
		<div class="name-info">
			<span class="filename" title={asset.original_filename}>{asset.original_filename}</span>
			<span class="file-hash">SHA-256: {asset.content_sha256.slice(0, 10)}...</span>
		</div>
	</div>

	<!-- Media Type -->
	<div class="col-type">
		<span class="type-pill {asset.media_type}">{asset.media_type}</span>
	</div>

	<!-- Duration -->
	<div class="col-duration">
		{#if asset.duration_formatted && asset.duration_formatted !== '00:00'}
			<span>{asset.duration_formatted}</span>
		{:else}
			<span class="text-muted">—</span>
		{/if}
	</div>

	<!-- Dimensions / Spec -->
	<div class="col-spec">
		{#if asset.width && asset.height && asset.media_type === 'video'}
			<span>{asset.width}x{asset.height} ({asset.fps_num}fps)</span>
		{:else if asset.width && asset.height}
			<span>{asset.width}x{asset.height}</span>
		{:else}
			<span class="text-muted">Audio Stream</span>
		{/if}
	</div>

	<!-- Size -->
	<div class="col-size">
		<span>{asset.file_size_formatted}</span>
	</div>

	<!-- Project Usage -->
	<div class="col-projects">
		{#if asset.referencing_projects && asset.referencing_projects.length > 0}
			<span class="usage-pill active" title={`Used in: ${asset.referencing_projects.map((p) => p.project_name).join(', ')}`}>
				<FolderGit2 size={12} />
				<span>{asset.referencing_projects.length} project{asset.referencing_projects.length > 1 ? 's' : ''}</span>
			</span>
		{:else}
			<span class="usage-pill unused">Unused</span>
		{/if}
	</div>

	<!-- Date -->
	<div class="col-date">
		<span>{new Date(asset.created_at).toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' })}</span>
	</div>

	<!-- Actions -->
	<div class="col-actions">
		<div class="menu-container">
			<button
				type="button"
				class="action-btn"
				onclick={toggleMenu}
				aria-label="Actions"
			>
				<MoreHorizontal size={16} />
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
</div>

<style>
	.media-row {
		display: grid;
		grid-template-columns: 2.5fr 1fr 1fr 1.2fr 1fr 1.5fr 1.2fr 48px;
		align-items: center;
		padding: 10px 16px;
		background: #121316;
		border: 1px solid rgba(255, 255, 255, 0.05);
		border-radius: 8px;
		cursor: pointer;
		transition: all 0.15s ease;
		margin-bottom: 6px;
		font-size: 13px;
	}

	.media-row:hover {
		background: #17191e;
		border-color: rgba(212, 255, 0, 0.25);
	}

	.col-name {
		display: flex;
		align-items: center;
		gap: 12px;
		min-width: 0;
	}

	.row-icon-box {
		width: 32px;
		height: 32px;
		border-radius: 6px;
		display: flex;
		align-items: center;
		justify-content: center;
		background: #1e2025;
		color: #94a3b8;
		flex-shrink: 0;
	}

	.row-icon-box.audio {
		color: #38bdf8;
		background: rgba(56, 189, 248, 0.12);
	}

	.row-icon-box.image {
		color: #d4ff00;
		background: rgba(212, 255, 0, 0.12);
	}

	.name-info {
		display: flex;
		flex-direction: column;
		min-width: 0;
	}

	.filename {
		font-weight: 600;
		color: #f1f5f9;
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
	}

	.file-hash {
		font-size: 11px;
		color: #64748b;
		font-family: monospace;
	}

	.type-pill {
		display: inline-block;
		text-transform: capitalize;
		font-size: 11px;
		font-weight: 500;
		color: #94a3b8;
	}

	.type-pill.audio {
		color: #38bdf8;
	}

	.type-pill.image {
		color: #d4ff00;
	}

	.col-duration,
	.col-spec,
	.col-size,
	.col-date {
		color: #cbd5e1;
		font-variant-numeric: tabular-nums;
	}

	.text-muted {
		color: #64748b;
	}

	.usage-pill {
		display: inline-flex;
		align-items: center;
		gap: 4px;
		font-size: 11px;
		font-weight: 500;
		padding: 2px 7px;
		border-radius: 4px;
	}

	.usage-pill.active {
		background: rgba(56, 189, 248, 0.1);
		color: #38bdf8;
		border: 1px solid rgba(56, 189, 248, 0.2);
	}

	.usage-pill.unused {
		background: rgba(255, 255, 255, 0.04);
		color: #64748b;
	}

	.menu-container {
		position: relative;
	}

	.action-btn {
		width: 28px;
		height: 28px;
		border-radius: 6px;
		background: transparent;
		border: 1px solid transparent;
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
		border-color: rgba(255, 255, 255, 0.15);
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
</style>
