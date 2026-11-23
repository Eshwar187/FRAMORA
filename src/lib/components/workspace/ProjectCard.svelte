<script lang="ts">
	import { goto } from '$app/navigation';
	import type { BackendProject } from '$lib/api/timelineClient';
	import { workspace } from '$lib/stores/workspaceStore.svelte';
	import {
		MoreVertical,
		Play,
		Edit3,
		Copy,
		Trash2,
		Film,
		Clock
	} from 'lucide-svelte';

	interface Props {
		project: BackendProject;
		isRecent?: boolean;
	}

	let { project, isRecent = false }: Props = $props();

	let isMenuOpen = $state(false);

	function toggleMenu(e: MouseEvent) {
		e.stopPropagation();
		isMenuOpen = !isMenuOpen;
	}

	function closeMenu() {
		isMenuOpen = false;
	}

	function handleOpenProject() {
		closeMenu();
		if (typeof window !== 'undefined') {
			localStorage.setItem('framora_current_project_id', project.id);
		}
		goto(`/editor?project=${project.id}`);
	}

	function handleRename(e: MouseEvent) {
		e.stopPropagation();
		closeMenu();
		workspace.openRenameModal(project);
	}

	function handleDuplicate(e: MouseEvent) {
		e.stopPropagation();
		closeMenu();
		workspace.duplicateCurrentProject(project.id);
	}

	function handleDelete(e: MouseEvent) {
		e.stopPropagation();
		closeMenu();
		workspace.openDeleteModal(project);
	}

	// Format last updated relative time
	function formatTimeAgo(dateStr: string): string {
		const date = new Date(dateStr);
		const now = new Date();
		const diffSeconds = Math.floor((now.getTime() - date.getTime()) / 1000);

		if (diffSeconds < 60) return 'Just now';
		const diffMinutes = Math.floor(diffSeconds / 60);
		if (diffMinutes < 60) return `${diffMinutes}m ago`;
		const diffHours = Math.floor(diffMinutes / 60);
		if (diffHours < 24) return `${diffHours}h ago`;
		const diffDays = Math.floor(diffHours / 24);
		if (diffDays === 1) return 'Yesterday';
		if (diffDays < 7) return `${diffDays}d ago`;

		return date.toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
	}

	// Format duration from sequence snapshot frames & fps
	let durationFormatted = $derived.by(() => {
		if (!project.sequence || !project.sequence.duration_frames) return null;
		const fpsNum = project.sequence.fps_numerator || 30;
		const fpsDen = project.sequence.fps_denominator || 1;
		const fps = fpsNum / fpsDen;
		const totalSeconds = Math.round(project.sequence.duration_frames / fps);

		const mins = Math.floor(totalSeconds / 60);
		const secs = totalSeconds % 60;
		return `${mins}:${secs < 10 ? '0' : ''}${secs}`;
	});

	// Determine aspect ratio tag
	let isVertical = $derived.by(() => {
		if (!project.sequence) return true;
		return (project.sequence.height || 1920) > (project.sequence.width || 1080);
	});
</script>

<div
	class="project-card"
	class:recent-card={isRecent}
	role="button"
	tabindex="0"
	onclick={handleOpenProject}
	onkeydown={(e) => {
		if (e.key === 'Enter' || e.key === ' ') {
			e.preventDefault();
			handleOpenProject();
		}
	}}
>
	<!-- Card Thumbnail Preview Area -->
	<div class="card-thumbnail" class:vertical-thumb={isVertical}>
		<div class="thumb-ambient-bg">
			<div class="thumb-pattern"></div>
		</div>

		<!-- Play / Open Hover Overlay -->
		<div class="thumb-hover-overlay">
			<span class="play-action-circle">
				<Play size={18} fill="#050507" class="play-icon" />
			</span>
			<span class="open-label">Open Editor</span>
		</div>

		<!-- Badges: Version & Aspect Ratio -->
		<div class="thumb-top-badges">
			<span class="badge version-badge">v{project.current_version_number}</span>
			<span class="badge aspect-badge">
				{#if isVertical}9:16 Short{:else}16:9 Cinema{/if}
			</span>
		</div>

		<!-- Duration Badge -->
		{#if durationFormatted}
			<div class="duration-badge">
				<Clock size={11} />
				<span>{durationFormatted}</span>
			</div>
		{/if}
	</div>

	<!-- Card Information Row -->
	<div class="card-info">
		<div class="title-meta-col">
			<div class="project-title-row">
				<h3 class="project-title" title={project.title}>{project.title}</h3>
			</div>
			<div class="project-meta-row">
				<span class="meta-date">{formatTimeAgo(project.updated_at)}</span>
				<span class="meta-dot">&bull;</span>
				<span class="meta-spec">
					{project.sequence?.width || 1080}&times;{project.sequence?.height || 1920}
				</span>
			</div>
		</div>

		<!-- Context Menu Trigger -->
		<div class="menu-container">
			<button
				type="button"
				class="menu-trigger-btn"
				onclick={toggleMenu}
				aria-label="Project Actions"
			>
				<MoreVertical size={16} />
			</button>

			{#if isMenuOpen}
				<div
					class="context-dropdown-menu"
					role="menu"
					tabindex="-1"
				>
					<button
						type="button"
						class="ctx-item"
						onclick={(e) => {
							e.stopPropagation();
							handleOpenProject();
						}}
						role="menuitem"
					>
						<Film size={14} />
						<span>Open in Editor</span>
					</button>

					<button
						type="button"
						class="ctx-item"
						onclick={handleDuplicate}
						role="menuitem"
					>
						<Copy size={14} />
						<span>Duplicate</span>
					</button>

					<button
						type="button"
						class="ctx-item"
						onclick={handleRename}
						role="menuitem"
					>
						<Edit3 size={14} />
						<span>Rename</span>
					</button>

					<div class="ctx-divider"></div>

					<button
						type="button"
						class="ctx-item danger"
						onclick={handleDelete}
						role="menuitem"
					>
						<Trash2 size={14} />
						<span>Delete Project</span>
					</button>
				</div>
			{/if}
		</div>
	</div>
</div>

<style>
	.project-card {
		background: #111118;
		border: 1px solid rgba(255, 255, 255, 0.08);
		border-radius: 10px;
		overflow: hidden;
		display: flex;
		flex-direction: column;
		cursor: pointer;
		position: relative;
		transition: transform 180ms ease, border-color 180ms ease, box-shadow 180ms ease;
		user-select: none;
	}

	.project-card:hover {
		transform: translateY(-2px);
		border-color: rgba(255, 255, 255, 0.2);
		box-shadow: 0 12px 32px rgba(0, 0, 0, 0.45);
	}

	.project-card:focus-visible {
		outline: none;
		border-color: var(--color-lime);
		box-shadow: 0 0 0 2px rgba(212, 255, 0, 0.2);
	}

	/* Card Thumbnail */
	.card-thumbnail {
		width: 100%;
		height: 180px;
		background: #151520;
		position: relative;
		overflow: hidden;
		display: flex;
		align-items: center;
		justify-content: center;
	}

	.recent-card .card-thumbnail {
		height: 200px;
	}

	.thumb-ambient-bg {
		position: absolute;
		inset: 0;
		background: radial-gradient(circle at 50% 30%, rgba(212, 255, 0, 0.06) 0%, rgba(13, 13, 18, 0.95) 75%);
		display: flex;
		align-items: center;
		justify-content: center;
	}

	.thumb-pattern {
		position: absolute;
		inset: 0;
		background-image: linear-gradient(rgba(255, 255, 255, 0.02) 1px, transparent 1px),
			linear-gradient(90deg, rgba(255, 255, 255, 0.02) 1px, transparent 1px);
		background-size: 20px 20px;
		opacity: 0.6;
	}

	/* Hover Overlay */
	.thumb-hover-overlay {
		position: absolute;
		inset: 0;
		background: rgba(13, 13, 18, 0.75);
		backdrop-filter: blur(2px);
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		gap: 8px;
		opacity: 0;
		transition: opacity 180ms ease;
		z-index: 2;
	}

	.project-card:hover .thumb-hover-overlay {
		opacity: 1;
	}

	.play-action-circle {
		width: 42px;
		height: 42px;
		border-radius: 50%;
		background: var(--color-lime);
		display: flex;
		align-items: center;
		justify-content: center;
		box-shadow: 0 4px 16px rgba(212, 255, 0, 0.35);
		transform: scale(0.9);
		transition: transform 180ms ease;
	}

	.play-action-circle :global(.play-icon) {
		color: #050507;
		margin-left: 2px;
	}

	.project-card:hover .play-action-circle {
		transform: scale(1);
	}

	.open-label {
		font-family: var(--font-sans);
		font-size: 0.76rem;
		font-weight: 600;
		color: var(--text-primary);
		letter-spacing: 0.02em;
	}

	/* Badges */
	.thumb-top-badges {
		position: absolute;
		top: 10px;
		left: 10px;
		right: 10px;
		display: flex;
		align-items: center;
		justify-content: space-between;
		pointer-events: none;
		z-index: 3;
	}

	.badge {
		font-family: var(--font-sans);
		font-size: 0.68rem;
		font-weight: 600;
		padding: 3px 7px;
		border-radius: 4px;
		background: rgba(13, 13, 18, 0.85);
		border: 1px solid rgba(255, 255, 255, 0.09);
		backdrop-filter: blur(4px);
	}

	.version-badge {
		color: var(--color-lime);
		border-color: rgba(212, 255, 0, 0.25);
	}

	.aspect-badge {
		color: var(--text-secondary);
	}

	.duration-badge {
		position: absolute;
		bottom: 10px;
		right: 10px;
		display: flex;
		align-items: center;
		gap: 4px;
		background: rgba(13, 13, 18, 0.85);
		border: 1px solid rgba(255, 255, 255, 0.08);
		padding: 3px 6px;
		border-radius: 4px;
		font-size: 0.68rem;
		color: var(--text-secondary);
		z-index: 3;
	}

	/* Card Info */
	.card-info {
		padding: 14px 16px;
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 12px;
		background: #111118;
	}

	.title-meta-col {
		display: flex;
		flex-direction: column;
		gap: 4px;
		min-width: 0;
	}

	.project-title {
		font-family: var(--font-sans);
		font-size: 0.92rem;
		font-weight: 600;
		color: var(--text-primary);
		margin: 0;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.project-meta-row {
		display: flex;
		align-items: center;
		gap: 6px;
		font-size: 0.74rem;
		color: var(--text-muted);
	}

	.meta-dot {
		color: var(--text-muted);
		opacity: 0.6;
	}

	/* Menu container */
	.menu-container {
		position: relative;
		flex-shrink: 0;
	}

	.menu-trigger-btn {
		background: transparent;
		border: none;
		color: var(--text-muted);
		width: 28px;
		height: 28px;
		border-radius: 4px;
		display: flex;
		align-items: center;
		justify-content: center;
		cursor: pointer;
		transition: background 150ms, color 150ms;
	}

	.menu-trigger-btn:hover {
		background: rgba(255, 255, 255, 0.08);
		color: var(--text-primary);
	}

	/* Context Dropdown */
	.context-dropdown-menu {
		position: absolute;
		right: 0;
		bottom: calc(100% + 6px);
		width: 170px;
		background: #151520;
		border: 1px solid rgba(255, 255, 255, 0.12);
		border-radius: 8px;
		box-shadow: 0 12px 28px rgba(0, 0, 0, 0.65);
		padding: 6px;
		display: flex;
		flex-direction: column;
		z-index: 50;
	}

	.ctx-item {
		display: flex;
		align-items: center;
		gap: 9px;
		width: 100%;
		padding: 7px 9px;
		background: transparent;
		border: none;
		border-radius: 5px;
		font-family: var(--font-sans);
		font-size: 0.78rem;
		color: var(--text-secondary);
		cursor: pointer;
		text-align: left;
		transition: background 150ms, color 150ms;
	}

	.ctx-item:hover {
		background: rgba(255, 255, 255, 0.06);
		color: var(--text-primary);
	}

	.ctx-item.danger:hover {
		background: rgba(239, 68, 68, 0.12);
		color: #f87171;
	}

	.ctx-divider {
		height: 1px;
		background: rgba(255, 255, 255, 0.08);
		margin: 4px 0;
	}
</style>
