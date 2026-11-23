<script lang="ts">
	import { goto } from '$app/navigation';
	import { auth } from '$lib/stores/authStore.svelte';
	import { workspace, type ProjectSortOption } from '$lib/stores/workspaceStore.svelte';
	import WorkspaceHeader from '$lib/components/workspace/WorkspaceHeader.svelte';
	import ProjectCard from '$lib/components/workspace/ProjectCard.svelte';
	import NewProjectModal from '$lib/components/workspace/NewProjectModal.svelte';
	import RenameProjectModal from '$lib/components/workspace/RenameProjectModal.svelte';
	import DeleteProjectModal from '$lib/components/workspace/DeleteProjectModal.svelte';
	import AccountSettingsModal from '$lib/components/workspace/AccountSettingsModal.svelte';
	import {
		Plus,
		UploadCloud,
		FolderPlus,
		Film,
		SlidersHorizontal,
		RotateCw,
		AlertCircle,
		Sparkles,
		Clock,
		Search,
		Grid,
		List
	} from 'lucide-svelte';

	// Load projects on page mount
	$effect(() => {
		workspace.loadProjects();
	});

	// Get friendly time-based greeting
	let greeting = $derived.by(() => {
		const hour = new Date().getHours();
		if (hour < 12) return 'Good morning';
		if (hour < 18) return 'Good afternoon';
		return 'Good evening';
	});

	let creatorName = $derived.by(() => {
		if (auth.user?.full_name) {
			return auth.user.full_name.trim().split(/\s+/)[0];
		}
		return 'Creator';
	});

	function handleSortChange(e: Event) {
		const target = e.target as HTMLSelectElement;
		workspace.sortBy = target.value as ProjectSortOption;
		workspace.loadProjects();
	}
</script>

<svelte:head>
	<title>Workspace — FRAMORA Creative Studio</title>
	<meta name="description" content="Manage your creative video editing projects, AI Shorts pipelines, and studio assets in FRAMORA." />
</svelte:head>

<div class="workspace-screen">
	<!-- Workspace Navigation Header -->
	<WorkspaceHeader />

	<main class="workspace-main">
		<div class="workspace-content">
			<!-- Greeting & Studio Quick Actions Hero -->
			<section class="welcome-hero">
				<div class="welcome-text-col">
					<div class="greeting-row">
						<span class="greeting-prefix">{greeting},</span>
						<h1 class="creator-name">{creatorName}</h1>
					</div>
					<p class="welcome-subtitle">
						Produce high-impact AI Shorts, master multi-track timelines, and publish with precision.
					</p>
				</div>

				<div class="hero-actions">
					<a href="/ingest" class="hero-upload-btn">
						<UploadCloud size={16} />
						<span>Upload Footage</span>
					</a>
					<button
						type="button"
						class="hero-create-btn"
						onclick={() => workspace.openNewProjectModal()}
					>
						<Plus size={16} strokeWidth={2.5} />
						<span>New Project</span>
					</button>
				</div>
			</section>

			<!-- Loading Skeleton Shimmer -->
			{#if workspace.isLoading && workspace.projects.length === 0}
				<div class="loading-state">
					<div class="skeleton-header"></div>
					<div class="skeleton-grid">
						{#each Array(4) as _}
							<div class="skeleton-card">
								<div class="skeleton-thumb"></div>
								<div class="skeleton-info">
									<div class="skeleton-line full"></div>
									<div class="skeleton-line half"></div>
								</div>
							</div>
						{/each}
					</div>
				</div>
			{:else if workspace.error && workspace.projects.length === 0}
				<!-- Error Banner -->
				<div class="error-panel">
					<AlertCircle size={24} class="error-icon" />
					<div class="error-content">
						<h3 class="error-title">Unable to connect to Studio Project Service</h3>
						<p class="error-desc">{workspace.error}</p>
					</div>
					<button
						type="button"
						class="retry-btn"
						onclick={() => workspace.loadProjects()}
					>
						<RotateCw size={14} />
						<span>Retry Connection</span>
					</button>
				</div>
			{:else if workspace.projects.length === 0}
				<!-- Helpful Onboarding Empty State -->
				<section class="empty-workspace-card">
					<div class="empty-glow"></div>
					<div class="empty-icon-wrap">
						<Film size={36} class="empty-icon" />
					</div>
					<h2 class="empty-title">Your creative studio is ready</h2>
					<p class="empty-desc">
						Create your first project or drop in raw video footage to let FRAMORA generate automated shorts, dynamic kinetic captions, and intelligent reframing.
					</p>
					<div class="empty-actions">
						<button
							type="button"
							class="empty-primary-btn"
							onclick={() => workspace.openNewProjectModal()}
						>
							<FolderPlus size={16} />
							<span>Create Your First Project</span>
						</button>
						<a href="/ingest" class="empty-secondary-btn">
							<UploadCloud size={16} />
							<span>Upload Video Footage</span>
						</a>
					</div>
				</section>
			{:else}
				<!-- Section 1: Recent Projects (top 4) -->
				{#if workspace.recentProjects.length > 0 && !workspace.searchQuery}
					<section class="projects-section">
						<div class="section-header">
							<div class="section-title-wrap">
								<Clock size={16} class="section-icon" />
								<h2 class="section-title">Jump Back In</h2>
							</div>
							<span class="section-meta">Recent timelines</span>
						</div>

						<div class="recent-projects-grid">
							{#each workspace.recentProjects as project (project.id)}
								<ProjectCard {project} isRecent={true} />
							{/each}
						</div>
					</section>
				{/if}

				<!-- Section 2: All Projects (with search, sort, filter) -->
				<section class="projects-section" id="all-projects">
					<div class="section-header">
						<div class="section-title-wrap">
							<h2 class="section-title">All Projects</h2>
							<span class="count-pill">{workspace.filteredProjects.length}</span>
						</div>

						<!-- Controls: Search filter & Sorting -->
						<div class="section-controls">
							<div class="sort-select-wrap">
								<SlidersHorizontal size={14} class="sort-icon" />
								<select
									class="sort-select"
									value={workspace.sortBy}
									onchange={handleSortChange}
									aria-label="Sort projects by"
								>
									<option value="updated_at">Last edited</option>
									<option value="created_at">Date created</option>
									<option value="title">Project name</option>
								</select>
							</div>

							<div class="view-toggle">
								<button
									type="button"
									class="view-btn"
									class:active={workspace.viewMode === 'grid'}
									onclick={() => (workspace.viewMode = 'grid')}
									aria-label="Grid view"
								>
									<Grid size={15} />
								</button>
								<button
									type="button"
									class="view-btn"
									class:active={workspace.viewMode === 'list'}
									onclick={() => (workspace.viewMode = 'list')}
									aria-label="List view"
								>
									<List size={15} />
								</button>
							</div>
						</div>
					</div>

					<!-- No matching search query -->
					{#if workspace.filteredProjects.length === 0 && workspace.searchQuery}
						<div class="no-results-panel">
							<Search size={28} class="no-results-icon" />
							<h3 class="no-results-title">No projects match "{workspace.searchQuery}"</h3>
							<p class="no-results-desc">Try searching for a different keyword or clear your filter.</p>
							<button
								type="button"
								class="clear-filter-btn"
								onclick={() => (workspace.searchQuery = '')}
							>
								Clear Search Filter
							</button>
						</div>
					{:else}
						<!-- Grid View of Projects -->
						<div class="all-projects-grid" class:list-layout={workspace.viewMode === 'list'}>
							{#each workspace.filteredProjects as project (project.id)}
								<ProjectCard {project} />
							{/each}
						</div>
					{/if}
				</section>
			{/if}
		</div>
	</main>
</div>

<!-- Dialog Modals -->
{#if workspace.isNewProjectModalOpen}
	<NewProjectModal />
{/if}

{#if workspace.isRenameModalOpen}
	<RenameProjectModal />
{/if}

{#if workspace.isDeleteModalOpen}
	<DeleteProjectModal />
{/if}

{#if workspace.isSettingsModalOpen}
	<AccountSettingsModal />
{/if}

<style>
	.workspace-screen {
		min-height: 100vh;
		width: 100%;
		background-color: #09090d;
		display: flex;
		flex-direction: column;
		position: relative;
	}

	.workspace-main {
		flex: 1;
		width: 100%;
		padding: 36px 28px 64px;
	}

	.workspace-content {
		max-width: 1440px;
		margin: 0 auto;
		display: flex;
		flex-direction: column;
		gap: 40px;
	}

	/* Welcome Hero */
	.welcome-hero {
		display: flex;
		align-items: flex-end;
		justify-content: space-between;
		gap: 24px;
		padding-bottom: 24px;
		border-bottom: 1px solid rgba(255, 255, 255, 0.07);
	}

	.welcome-text-col {
		display: flex;
		flex-direction: column;
		gap: 6px;
	}

	.greeting-row {
		display: flex;
		align-items: baseline;
		gap: 8px;
	}

	.greeting-prefix {
		font-family: var(--font-sans);
		font-size: 1.5rem;
		font-weight: 400;
		color: var(--text-secondary);
	}

	.creator-name {
		font-family: var(--font-sans);
		font-size: 1.85rem;
		font-weight: 700;
		color: var(--text-primary);
		margin: 0;
		letter-spacing: -0.01em;
	}

	.welcome-subtitle {
		font-size: 0.9rem;
		color: var(--text-muted);
		margin: 0;
		max-width: 580px;
		line-height: 1.5;
	}

	.hero-actions {
		display: flex;
		align-items: center;
		gap: 12px;
		flex-shrink: 0;
	}

	.hero-upload-btn {
		display: inline-flex;
		align-items: center;
		gap: 8px;
		height: 40px;
		padding: 0 16px;
		background: rgba(255, 255, 255, 0.05);
		border: 1px solid rgba(255, 255, 255, 0.12);
		border-radius: 8px;
		color: var(--text-primary);
		text-decoration: none;
		font-family: var(--font-sans);
		font-size: 0.86rem;
		font-weight: 500;
		transition: background 180ms, border-color 180ms;
	}

	.hero-upload-btn:hover {
		background: rgba(255, 255, 255, 0.09);
		border-color: rgba(255, 255, 255, 0.2);
	}

	.hero-create-btn {
		display: inline-flex;
		align-items: center;
		gap: 8px;
		height: 40px;
		padding: 0 18px;
		background: var(--color-lime);
		border: none;
		border-radius: 8px;
		color: #050507;
		font-family: var(--font-sans);
		font-size: 0.88rem;
		font-weight: 600;
		cursor: pointer;
		transition: background 180ms, transform 180ms, box-shadow 180ms;
	}

	.hero-create-btn:hover {
		background: var(--color-lime-hover);
		transform: translateY(-1px);
		box-shadow: 0 6px 20px rgba(212, 255, 0, 0.25);
	}

	/* Section Styling */
	.projects-section {
		display: flex;
		flex-direction: column;
		gap: 18px;
	}

	.section-header {
		display: flex;
		align-items: center;
		justify-content: space-between;
	}

	.section-title-wrap {
		display: flex;
		align-items: center;
		gap: 10px;
	}

	.section-title-wrap :global(.section-icon) {
		color: var(--color-lime);
	}

	.section-title {
		font-family: var(--font-sans);
		font-size: 1.18rem;
		font-weight: 700;
		color: var(--text-primary);
		margin: 0;
	}

	.section-meta {
		font-size: 0.78rem;
		color: var(--text-muted);
	}

	.count-pill {
		font-family: var(--font-sans);
		font-size: 0.72rem;
		font-weight: 600;
		color: var(--text-secondary);
		background: rgba(255, 255, 255, 0.07);
		border-radius: 12px;
		padding: 2px 8px;
	}

	.section-controls {
		display: flex;
		align-items: center;
		gap: 12px;
	}

	.sort-select-wrap {
		position: relative;
		display: flex;
		align-items: center;
	}

	.sort-select-wrap :global(.sort-icon) {
		position: absolute;
		left: 10px;
		color: var(--text-muted);
		pointer-events: none;
	}

	.sort-select {
		height: 32px;
		background: #14141c;
		border: 1px solid rgba(255, 255, 255, 0.09);
		border-radius: 6px;
		padding: 0 12px 0 30px;
		font-size: 0.78rem;
		color: var(--text-secondary);
		font-family: var(--font-sans);
		cursor: pointer;
		appearance: none;
	}

	.sort-select:focus {
		outline: none;
		border-color: var(--color-lime);
	}

	.view-toggle {
		display: flex;
		background: #14141c;
		border: 1px solid rgba(255, 255, 255, 0.09);
		border-radius: 6px;
		padding: 2px;
	}

	.view-btn {
		width: 28px;
		height: 28px;
		background: transparent;
		border: none;
		border-radius: 4px;
		color: var(--text-muted);
		display: flex;
		align-items: center;
		justify-content: center;
		cursor: pointer;
		transition: background 150ms, color 150ms;
	}

	.view-btn:hover {
		color: var(--text-primary);
	}

	.view-btn.active {
		background: rgba(255, 255, 255, 0.1);
		color: var(--text-primary);
	}

	/* Grids */
	.recent-projects-grid {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
		gap: 18px;
	}

	.all-projects-grid {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(270px, 1fr));
		gap: 18px;
	}

	.all-projects-grid.list-layout {
		grid-template-columns: 1fr;
	}

	/* Empty Onboarding Card */
	.empty-workspace-card {
		background: linear-gradient(145deg, #101017 0%, #0c0c11 100%);
		border: 1px solid rgba(255, 255, 255, 0.08);
		border-radius: 16px;
		padding: 64px 32px;
		display: flex;
		flex-direction: column;
		align-items: center;
		text-align: center;
		position: relative;
		overflow: hidden;
		margin-top: 12px;
	}

	.empty-glow {
		position: absolute;
		width: 400px;
		height: 400px;
		background: radial-gradient(circle, rgba(212, 255, 0, 0.04) 0%, transparent 70%);
		top: -100px;
		pointer-events: none;
	}

	.empty-icon-wrap {
		width: 72px;
		height: 72px;
		border-radius: 18px;
		background: rgba(212, 255, 0, 0.06);
		border: 1px solid rgba(212, 255, 0, 0.2);
		display: flex;
		align-items: center;
		justify-content: center;
		margin-bottom: 20px;
	}

	.empty-icon-wrap :global(.empty-icon) {
		color: var(--color-lime);
	}

	.empty-title {
		font-family: var(--font-sans);
		font-size: 1.45rem;
		font-weight: 700;
		color: var(--text-primary);
		margin: 0 0 10px;
	}

	.empty-desc {
		font-size: 0.92rem;
		color: var(--text-secondary);
		max-width: 520px;
		line-height: 1.6;
		margin: 0 0 28px;
	}

	.empty-actions {
		display: flex;
		align-items: center;
		gap: 14px;
		flex-wrap: wrap;
		justify-content: center;
	}

	.empty-primary-btn {
		display: inline-flex;
		align-items: center;
		gap: 8px;
		height: 42px;
		padding: 0 20px;
		background: var(--color-lime);
		color: #050507;
		border: none;
		border-radius: 8px;
		font-family: var(--font-sans);
		font-size: 0.88rem;
		font-weight: 600;
		cursor: pointer;
		transition: background 180ms, transform 180ms;
	}

	.empty-primary-btn:hover {
		background: var(--color-lime-hover);
		transform: translateY(-1px);
	}

	.empty-secondary-btn {
		display: inline-flex;
		align-items: center;
		gap: 8px;
		height: 42px;
		padding: 0 20px;
		background: rgba(255, 255, 255, 0.06);
		border: 1px solid rgba(255, 255, 255, 0.12);
		border-radius: 8px;
		color: var(--text-primary);
		text-decoration: none;
		font-family: var(--font-sans);
		font-size: 0.88rem;
		font-weight: 500;
		transition: background 180ms;
	}

	.empty-secondary-btn:hover {
		background: rgba(255, 255, 255, 0.1);
	}

	/* Loading Skeleton */
	.loading-state {
		display: flex;
		flex-direction: column;
		gap: 20px;
	}

	.skeleton-header {
		width: 180px;
		height: 24px;
		background: rgba(255, 255, 255, 0.05);
		border-radius: 4px;
	}

	.skeleton-grid {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(270px, 1fr));
		gap: 18px;
	}

	.skeleton-card {
		background: #111118;
		border: 1px solid rgba(255, 255, 255, 0.06);
		border-radius: 10px;
		overflow: hidden;
		display: flex;
		flex-direction: column;
	}

	.skeleton-thumb {
		height: 180px;
		background: rgba(255, 255, 255, 0.03);
		position: relative;
		overflow: hidden;
	}

	.skeleton-info {
		padding: 16px;
		display: flex;
		flex-direction: column;
		gap: 8px;
	}

	.skeleton-line {
		height: 14px;
		background: rgba(255, 255, 255, 0.05);
		border-radius: 3px;
	}

	.skeleton-line.full {
		width: 80%;
	}

	.skeleton-line.half {
		width: 45%;
	}

	/* Error Panel */
	.error-panel {
		background: rgba(239, 68, 68, 0.08);
		border: 1px solid rgba(239, 68, 68, 0.25);
		border-radius: 12px;
		padding: 24px;
		display: flex;
		align-items: center;
		gap: 16px;
	}

	.error-panel :global(.error-icon) {
		color: #ef4444;
		flex-shrink: 0;
	}

	.error-content {
		flex: 1;
	}

	.error-title {
		font-size: 0.95rem;
		font-weight: 600;
		color: #fca5a5;
		margin: 0;
	}

	.error-desc {
		font-size: 0.82rem;
		color: var(--text-secondary);
		margin: 4px 0 0;
	}

	.retry-btn {
		display: inline-flex;
		align-items: center;
		gap: 6px;
		padding: 8px 14px;
		background: rgba(239, 68, 68, 0.15);
		border: 1px solid rgba(239, 68, 68, 0.35);
		border-radius: 6px;
		color: #fca5a5;
		font-family: var(--font-sans);
		font-size: 0.82rem;
		cursor: pointer;
	}

	.retry-btn:hover {
		background: rgba(239, 68, 68, 0.25);
	}

	/* No Results Panel */
	.no-results-panel {
		padding: 48px 24px;
		display: flex;
		flex-direction: column;
		align-items: center;
		text-align: center;
		background: #111118;
		border: 1px dashed rgba(255, 255, 255, 0.1);
		border-radius: 10px;
	}

	.no-results-panel :global(.no-results-icon) {
		color: var(--text-muted);
		margin-bottom: 12px;
	}

	.no-results-title {
		font-size: 1.05rem;
		font-weight: 600;
		color: var(--text-primary);
		margin: 0 0 6px;
	}

	.no-results-desc {
		font-size: 0.84rem;
		color: var(--text-muted);
		margin: 0 0 16px;
	}

	.clear-filter-btn {
		background: rgba(255, 255, 255, 0.08);
		border: 1px solid rgba(255, 255, 255, 0.15);
		border-radius: 6px;
		color: var(--text-primary);
		padding: 7px 14px;
		font-size: 0.8rem;
		cursor: pointer;
	}

	@media (max-width: 768px) {
		.welcome-hero {
			flex-direction: column;
			align-items: flex-start;
		}
		.hero-actions {
			width: 100%;
		}
		.hero-upload-btn, .hero-create-btn {
			flex: 1;
			justify-content: center;
		}
	}
</style>
