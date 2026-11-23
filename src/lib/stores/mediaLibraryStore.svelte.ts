import {
	fetchUserMediaAssets,
	fetchUserMediaAssetDetail,
	deleteUserMediaAsset,
	uploadMediaAsset,
	fetchUserStorageMetrics,
	type UserMediaAsset,
	type UserStorageMetrics
} from '$lib/api/timelineClient';

export type MediaSortOption = 'created_at' | 'original_filename' | 'file_size_bytes' | 'duration_seconds';
export type SortDirection = 'desc' | 'asc';
export type MediaTypeFilter = 'all' | 'video' | 'audio' | 'image';
export type ViewMode = 'grid' | 'list';

class MediaLibraryStore {
	assets = $state<UserMediaAsset[]>([]);
	isLoading = $state(false);
	isActionInProgress = $state(false);
	error = $state<string | null>(null);

	// Filters, sort & view
	searchQuery = $state('');
	mediaTypeFilter = $state<MediaTypeFilter>('all');
	sortBy = $state<MediaSortOption>('created_at');
	sortDir = $state<SortDirection>('desc');
	viewMode = $state<ViewMode>('grid');

	// Telemetry
	storageMetrics = $state<UserStorageMetrics | null>(null);

	// Selection & Modals
	selectedAsset = $state<UserMediaAsset | null>(null);
	isDetailDrawerOpen = $state(false);
	isUploadModalOpen = $state(false);
	isDeleteConfirmOpen = $state(false);
	deleteConflict = $state<{
		asset: UserMediaAsset;
		referencingProjects: Array<{ project_id: string; project_name: string; clip_count: number }>;
	} | null>(null);

	// Upload State
	isUploading = $state(false);
	uploadProgress = $state(0);
	uploadError = $state<string | null>(null);

	// Derived: Filtered & Sorted Assets
	filteredAssets = $derived.by(() => {
		let list = [...this.assets];

		// Type filter
		if (this.mediaTypeFilter !== 'all') {
			list = list.filter((a) => a.media_type === this.mediaTypeFilter);
		}

		// Text search
		if (this.searchQuery.trim()) {
			const q = this.searchQuery.trim().toLowerCase();
			list = list.filter((a) => a.original_filename.toLowerCase().includes(q));
		}

		// Client sort
		list.sort((a, b) => {
			let comp = 0;
			if (this.sortBy === 'original_filename') {
				comp = a.original_filename.localeCompare(b.original_filename);
			} else if (this.sortBy === 'file_size_bytes') {
				comp = a.file_size_bytes - b.file_size_bytes;
			} else if (this.sortBy === 'duration_seconds') {
				comp = a.duration_seconds - b.duration_seconds;
			} else {
				// created_at
				comp = new Date(a.created_at).getTime() - new Date(b.created_at).getTime();
			}
			return this.sortDir === 'asc' ? comp : -comp;
		});

		return list;
	});

	videoCount = $derived(this.assets.filter((a) => a.media_type === 'video').length);
	audioCount = $derived(this.assets.filter((a) => a.media_type === 'audio').length);
	imageCount = $derived(this.assets.filter((a) => a.media_type === 'image').length);
	totalCount = $derived(this.assets.length);

	async loadMedia(): Promise<void> {
		this.isLoading = true;
		this.error = null;
		try {
			const [assets, metrics] = await Promise.all([
				fetchUserMediaAssets({
					search: this.searchQuery,
					media_type: this.mediaTypeFilter,
					sort_by: this.sortBy,
					sort_dir: this.sortDir
				}),
				fetchUserStorageMetrics().catch(() => null)
			]);
			this.assets = assets;
			if (metrics) {
				this.storageMetrics = metrics;
			}
		} catch (err: any) {
			this.error = err.message || 'Failed to load media assets';
		} finally {
			this.isLoading = false;
		}
	}

	async loadMetrics(): Promise<void> {
		try {
			this.storageMetrics = await fetchUserStorageMetrics();
		} catch {
			// ignore
		}
	}

	async uploadFile(file: File, projectId?: string): Promise<UserMediaAsset> {
		this.isUploading = true;
		this.uploadProgress = 0;
		this.uploadError = null;
		try {
			const asset = await uploadMediaAsset(file, projectId, (pct) => {
				this.uploadProgress = pct;
			});
			this.assets = [asset, ...this.assets];
			await this.loadMetrics();
			this.isUploadModalOpen = false;
			return asset;
		} catch (err: any) {
			this.uploadError = err.message || 'Upload failed';
			throw err;
		} finally {
			this.isUploading = false;
		}
	}

	async deleteAsset(assetId: string, force = false): Promise<boolean> {
		this.isActionInProgress = true;
		this.error = null;
		try {
			await deleteUserMediaAsset(assetId, force);
			this.assets = this.assets.filter((a) => a.id !== assetId);
			if (this.selectedAsset?.id === assetId) {
				this.selectedAsset = null;
				this.isDetailDrawerOpen = false;
			}
			this.deleteConflict = null;
			this.isDeleteConfirmOpen = false;
			await this.loadMetrics();
			return true;
		} catch (err: any) {
			if (err.status === 409 && err.data?.referencing_projects) {
				const asset = this.assets.find((a) => a.id === assetId);
				if (asset) {
					this.deleteConflict = {
						asset,
						referencingProjects: err.data.referencing_projects
					};
					this.isDeleteConfirmOpen = true;
				}
			} else {
				this.error = err.message || 'Failed to delete media asset';
			}
			return false;
		} finally {
			this.isActionInProgress = false;
		}
	}

	openDetail(asset: UserMediaAsset): void {
		this.selectedAsset = asset;
		this.isDetailDrawerOpen = true;
		// Refresh detail with project references
		fetchUserMediaAssetDetail(asset.id).then((fresh) => {
			if (this.selectedAsset?.id === fresh.id) {
				this.selectedAsset = fresh;
			}
		}).catch(() => {});
	}

	closeDetail(): void {
		this.isDetailDrawerOpen = false;
		this.selectedAsset = null;
	}

	promptDelete(asset: UserMediaAsset): void {
		if (asset.referencing_projects && asset.referencing_projects.length > 0) {
			this.deleteConflict = {
				asset,
				referencingProjects: asset.referencing_projects
			};
		} else {
			this.deleteConflict = null;
			this.selectedAsset = asset;
		}
		this.isDeleteConfirmOpen = true;
	}
}

export const mediaLibraryStore = new MediaLibraryStore();
