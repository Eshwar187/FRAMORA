import {
	fetchProjects,
	createProject,
	renameProject,
	duplicateProject,
	deleteProject,
	type BackendProject
} from '$lib/api/timelineClient';

export type ProjectSortOption = 'updated_at' | 'created_at' | 'title';
export type SortDirection = 'desc' | 'asc';
export type ViewMode = 'grid' | 'list';

class WorkspaceStore {
	projects = $state<BackendProject[]>([]);
	isLoading = $state(false);
	isActionInProgress = $state(false);
	error = $state<string | null>(null);

	// Filter & Sort State
	searchQuery = $state('');
	sortBy = $state<ProjectSortOption>('updated_at');
	sortDir = $state<SortDirection>('desc');
	viewMode = $state<ViewMode>('grid');

	// Modal State
	isNewProjectModalOpen = $state(false);
	isRenameModalOpen = $state(false);
	isDeleteModalOpen = $state(false);
	isSettingsModalOpen = $state(false);
	selectedProject = $state<BackendProject | null>(null);

	// Derived: Filtered & Sorted Projects
	filteredProjects = $derived.by(() => {
		let list = [...this.projects];

		// Client-side quick filter
		if (this.searchQuery.trim()) {
			const q = this.searchQuery.trim().toLowerCase();
			list = list.filter((p) => p.title.toLowerCase().includes(q));
		}

		// Client-side sort
		list.sort((a, b) => {
			let comp = 0;
			if (this.sortBy === 'title') {
				comp = a.title.localeCompare(b.title);
			} else if (this.sortBy === 'created_at') {
				comp = new Date(a.created_at).getTime() - new Date(b.created_at).getTime();
			} else {
				// default: updated_at
				comp = new Date(a.updated_at).getTime() - new Date(b.updated_at).getTime();
			}
			return this.sortDir === 'asc' ? comp : -comp;
		});

		return list;
	});

	// Derived: Top 4 most recently edited projects
	recentProjects = $derived.by(() => {
		const sorted = [...this.projects].sort(
			(a, b) => new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime()
		);
		return sorted.slice(0, 4);
	});

	totalCount = $derived(this.projects.length);

	/**
	 * Loads all projects for the authenticated user from the backend.
	 */
	async loadProjects(): Promise<void> {
		this.isLoading = true;
		this.error = null;
		try {
			const res = await fetchProjects({
				search: this.searchQuery.trim() || undefined,
				sort_by: this.sortBy,
				sort_dir: this.sortDir
			});
			this.projects = res;
		} catch (err: any) {
			console.error('Failed to load workspace projects:', err);
			this.error = err?.message || 'Failed to fetch projects. Please check your connection.';
		} finally {
			this.isLoading = false;
		}
	}

	/**
	 * Creates a new canonical project and adds it to the list.
	 */
	async createNewProject(opts: {
		title: string;
		width?: number;
		height?: number;
		fpsNumerator?: number;
		fpsDenominator?: number;
	}): Promise<BackendProject> {
		this.isActionInProgress = true;
		this.error = null;
		try {
			const cleanTitle = opts.title.trim() || 'Untitled Project';
			const created = await createProject(
				cleanTitle,
				opts.fpsNumerator ?? 30,
				opts.fpsDenominator ?? 1,
				opts.width ?? 1080,
				opts.height ?? 1920
			);

			// Prepend newly created project
			this.projects = [created, ...this.projects];

			if (typeof window !== 'undefined') {
				localStorage.setItem('framora_current_project_id', created.id);
			}
			this.isNewProjectModalOpen = false;
			return created;
		} catch (err: any) {
			this.error = err?.message || 'Failed to create project.';
			throw err;
		} finally {
			this.isActionInProgress = false;
		}
	}

	/**
	 * Renames an active project.
	 */
	async renameCurrentProject(projectId: string, newTitle: string): Promise<BackendProject> {
		this.isActionInProgress = true;
		this.error = null;
		try {
			const cleanTitle = newTitle.trim();
			if (!cleanTitle) {
				throw new Error('Project title cannot be empty.');
			}
			const updated = await renameProject(projectId, cleanTitle);
			this.projects = this.projects.map((p) => (p.id === projectId ? updated : p));
			this.isRenameModalOpen = false;
			this.selectedProject = null;
			return updated;
		} catch (err: any) {
			this.error = err?.message || 'Failed to rename project.';
			throw err;
		} finally {
			this.isActionInProgress = false;
		}
	}

	/**
	 * Duplicates an existing project.
	 */
	async duplicateCurrentProject(projectId: string): Promise<BackendProject> {
		this.isActionInProgress = true;
		this.error = null;
		try {
			const cloned = await duplicateProject(projectId);
			this.projects = [cloned, ...this.projects];
			return cloned;
		} catch (err: any) {
			this.error = err?.message || 'Failed to duplicate project.';
			throw err;
		} finally {
			this.isActionInProgress = false;
		}
	}

	/**
	 * Soft-deletes a project and removes it from local state.
	 */
	async deleteCurrentProject(projectId: string): Promise<void> {
		this.isActionInProgress = true;
		this.error = null;
		try {
			await deleteProject(projectId);
			this.projects = this.projects.filter((p) => p.id !== projectId);
			if (typeof window !== 'undefined') {
				const current = localStorage.getItem('framora_current_project_id');
				if (current === projectId) {
					localStorage.removeItem('framora_current_project_id');
				}
			}
			this.isDeleteModalOpen = false;
			this.selectedProject = null;
		} catch (err: any) {
			this.error = err?.message || 'Failed to delete project.';
			throw err;
		} finally {
			this.isActionInProgress = false;
		}
	}

	// Modal Openers
	openNewProjectModal() {
		this.isNewProjectModalOpen = true;
	}

	closeNewProjectModal() {
		this.isNewProjectModalOpen = false;
	}

	openRenameModal(project: BackendProject) {
		this.selectedProject = project;
		this.isRenameModalOpen = true;
	}

	closeRenameModal() {
		this.isRenameModalOpen = false;
		this.selectedProject = null;
	}

	openDeleteModal(project: BackendProject) {
		this.selectedProject = project;
		this.isDeleteModalOpen = true;
	}

	closeDeleteModal() {
		this.isDeleteModalOpen = false;
		this.selectedProject = null;
	}

	openSettingsModal() {
		this.isSettingsModalOpen = true;
	}

	closeSettingsModal() {
		this.isSettingsModalOpen = false;
	}
}

export const workspace = new WorkspaceStore();
