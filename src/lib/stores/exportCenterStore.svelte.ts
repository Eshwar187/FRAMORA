import {
	fetchUserExports,
	retryExportJob,
	cancelExportJob,
	type ExportJobSummary
} from '$lib/api/timelineClient';

export type ExportStatusFilter = 'all' | 'queued' | 'processing' | 'completed' | 'failed' | 'cancelled';

class ExportCenterStore {
	exports = $state<ExportJobSummary[]>([]);
	isLoading = $state(false);
	isActionInProgress = $state(false);
	error = $state<string | null>(null);

	// Filters
	statusFilter = $state<ExportStatusFilter>('all');
	searchQuery = $state('');

	// Active Preview Modal
	selectedExport = $state<ExportJobSummary | null>(null);
	isPreviewOpen = $state(false);

	private pollTimer: any = null;

	// Derived: Filtered Exports
	filteredExports = $derived.by(() => {
		let list = [...this.exports];

		if (this.statusFilter !== 'all') {
			list = list.filter((e) => {
				if (this.statusFilter === 'processing') {
					return e.status === 'processing' || e.status === 'running';
				}
				return e.status === this.statusFilter;
			});
		}

		if (this.searchQuery.trim()) {
			const q = this.searchQuery.trim().toLowerCase();
			list = list.filter(
				(e) =>
					e.title.toLowerCase().includes(q) ||
					e.project_name.toLowerCase().includes(q) ||
					e.filename.toLowerCase().includes(q)
			);
		}

		return list;
	});

	completedCount = $derived(this.exports.filter((e) => e.status === 'completed').length);
	processingCount = $derived(
		this.exports.filter((e) => e.status === 'processing' || e.status === 'running' || e.status === 'queued').length
	);
	failedCount = $derived(this.exports.filter((e) => e.status === 'failed').length);
	totalCount = $derived(this.exports.length);

	hasActiveJobs = $derived(
		this.exports.some((e) => e.status === 'queued' || e.status === 'processing' || e.status === 'running')
	);

	async loadExports(): Promise<void> {
		this.isLoading = true;
		this.error = null;
		try {
			const jobs = await fetchUserExports({
				status: this.statusFilter !== 'all' ? this.statusFilter : undefined
			});
			this.exports = jobs;
			this.checkPolling();
		} catch (err: any) {
			this.error = err.message || 'Failed to load export jobs';
		} finally {
			this.isLoading = false;
		}
	}

	async retry(jobId: string): Promise<void> {
		this.isActionInProgress = true;
		try {
			const updated = await retryExportJob(jobId);
			this.exports = this.exports.map((e) => (e.job_id === jobId ? updated : e));
			this.startPolling();
		} catch (err: any) {
			this.error = err.message || 'Failed to retry export job';
		} finally {
			this.isActionInProgress = false;
		}
	}

	async cancel(jobId: string): Promise<void> {
		this.isActionInProgress = true;
		try {
			await cancelExportJob(jobId);
			this.exports = this.exports.map((e) =>
				e.job_id === jobId ? { ...e, status: 'cancelled', current_stage: 'cancelled' } : e
			);
		} catch (err: any) {
			this.error = err.message || 'Failed to cancel export job';
		} finally {
			this.isActionInProgress = false;
		}
	}

	openPreview(job: ExportJobSummary): void {
		this.selectedExport = job;
		this.isPreviewOpen = true;
	}

	closePreview(): void {
		this.isPreviewOpen = false;
		this.selectedExport = null;
	}

	startPolling(intervalMs = 2500): void {
		if (this.pollTimer) return;
		this.pollTimer = setInterval(async () => {
			try {
				const jobs = await fetchUserExports();
				this.exports = jobs;
				if (!this.hasActiveJobs) {
					this.stopPolling();
				}
			} catch {
				// silent fail during poll
			}
		}, intervalMs);
	}

	stopPolling(): void {
		if (this.pollTimer) {
			clearInterval(this.pollTimer);
			this.pollTimer = null;
		}
	}

	private checkPolling(): void {
		if (this.hasActiveJobs) {
			this.startPolling();
		} else {
			this.stopPolling();
		}
	}
}

export const exportCenterStore = new ExportCenterStore();
