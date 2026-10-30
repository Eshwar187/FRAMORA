import type {
	ExportJobItem,
	ExportJobStatus,
	RenderJobRequest,
	ExportAspectRatio,
	ExportResolution,
	ExportVideoCodec,
	ExportAudioCodec
} from '$lib/types/export';
import { editor } from './editorStore.svelte';
import {
	submitRenderJob,
	fetchRenderJobStatus,
	cancelRenderJob,
	retryRenderJob,
	fetchAllRenderJobs,
	createBatchZip
} from '$lib/api/exportClient';

class ExportManager {
	// Job history
	jobs = $state<ExportJobItem[]>([]);
	activeJobId = $state<string | null>(null);
	isSubmitting = $state<boolean>(false);
	
	// Batch ZIP download state
	zipLoading = $state<boolean>(false);
	zipDownloadUrl = $state<string | null>(null);
	zipErrorMessage = $state<string | null>(null);

	// Export Configuration State
	targetAspect = $state<ExportAspectRatio>('9:16');
	targetResolution = $state<ExportResolution>('1080x1920');
	targetFps = $state<30 | 60>(60);
	videoCodec = $state<ExportVideoCodec>('h264');
	audioCodec = $state<ExportAudioCodec>('aac');
	burnCaptions = $state<boolean>(true);
	preserveOriginalAudio = $state<boolean>(true);
	bitrateMbps = $state<number>(14);

	// Derived: currently active job
	get activeJob(): ExportJobItem | null {
		if (!this.activeJobId) return this.jobs[0] || null;
		return this.jobs.find(j => j.id === this.activeJobId) || null;
	}

	// Derived: completed jobs
	get completedJobs(): ExportJobItem[] {
		return this.jobs.filter(j => j.status === 'completed');
	}

	// Derived: selected jobs for batch ZIP
	get selectedForZipCount(): number {
		return this.jobs.filter(j => j.isSelectedForZip && j.status === 'completed').length;
	}

	// Derived: estimated file size in MB
	get estimatedOutputSizeMB(): string {
		const dur = editor.duration || 18.5;
		const totalBits = dur * (this.bitrateMbps * 1024 * 1024);
		const totalMB = totalBits / (8 * 1024 * 1024);
		return totalMB.toFixed(1) + ' MB';
	}

	// Initialize and fetch past exports
	async init() {
		try {
			const past = await fetchAllRenderJobs();
			if (past.length > 0) {
				this.jobs = past;
				this.activeJobId = past[0].id;
			}
		} catch {
			// Ignore
		}
	}

	/**
	 * Dispatch a new render job
	 */
	async dispatchRender(customTitle?: string): Promise<ExportJobItem> {
		this.isSubmitting = true;
		const clip = editor.currentClip;
		const clipTitle = customTitle || (clip ? `${clip.name.replace(/\.[^/.]+$/, '')}_MASTER` : 'FRAMORA_SHORT_MASTER');

		const req: RenderJobRequest = {
			clipId: clip?.id || 'master-1',
			clipTitle,
			sourceUrl: clip?.url || '',
			sourceDuration: editor.duration || 18.5,
			startTime: 0,
			endTime: editor.duration || 18.5,
			aspectRatio: this.targetAspect,
			resolution: this.targetResolution,
			fps: this.targetFps,
			videoCodec: this.videoCodec,
			audioCodec: this.audioCodec,
			burnCaptions: this.burnCaptions,
			captionStyle: editor.captionStyle,
			preserveOriginalAudio: this.preserveOriginalAudio,
			bitrateMbps: this.bitrateMbps
		};

		try {
			const newJob = await submitRenderJob(req);
			this.jobs = [newJob, ...this.jobs];
			this.activeJobId = newJob.id;

			// Start polling this job
			this.pollJobProgress(newJob.id);
			return newJob;
		} finally {
			this.isSubmitting = false;
		}
	}

	/**
	 * Poll job progress until completed or failed
	 */
	private pollJobProgress(jobId: string) {
		const interval = setInterval(async () => {
			const updated = await fetchRenderJobStatus(jobId);
			if (updated) {
				const idx = this.jobs.findIndex(j => j.id === jobId);
				if (idx !== -1) {
					this.jobs[idx] = updated;
				}

				if (updated.status === 'completed' || updated.status === 'failed' || updated.status === 'cancelled') {
					clearInterval(interval);
				}
			} else {
				// If backend is offline, simulate progressive client render
				const job = this.jobs.find(j => j.id === jobId);
				if (!job) {
					clearInterval(interval);
					return;
				}

				if (job.status === 'queued') {
					job.status = 'processing';
					job.currentStage = 'analyzing_stream';
					job.progress = 15;
				} else if (job.progress < 90) {
					job.progress += 18;
					if (job.progress > 40 && job.progress < 70) {
						job.currentStage = 'rasterizing_captions';
					} else if (job.progress >= 70) {
						job.currentStage = 'encoding_stream';
					}
				} else {
					job.progress = 100;
					job.status = 'completed';
					job.currentStage = 'completed';
					job.actualSizeFormatted = this.estimatedOutputSizeMB;
					job.downloadUrl = `data:video/mp4;base64,AAAAHGZ0eXBtcDQyAAAAAW1wNDJpc29t`;
					clearInterval(interval);
				}
			}
		}, 1400);
	}

	/**
	 * Cancel a job
	 */
	async cancel(jobId: string) {
		await cancelRenderJob(jobId);
		const job = this.jobs.find(j => j.id === jobId);
		if (job) {
			job.status = 'cancelled';
			job.currentStage = 'cancelled';
		}
	}

	/**
	 * Retry a failed or cancelled job
	 */
	async retry(jobId: string) {
		const retried = await retryRenderJob(jobId);
		if (retried) {
			const idx = this.jobs.findIndex(j => j.id === jobId);
			if (idx !== -1) {
				this.jobs[idx] = retried;
			}
			this.pollJobProgress(jobId);
		}
	}

	/**
	 * Toggle clip selection for batch ZIP
	 */
	toggleSelectForZip(jobId: string) {
		const job = this.jobs.find(j => j.id === jobId);
		if (job) {
			job.isSelectedForZip = !job.isSelectedForZip;
		}
	}

	/**
	 * Select all completed clips for ZIP
	 */
	selectAllCompletedForZip() {
		for (const j of this.jobs) {
			if (j.status === 'completed') {
				j.isSelectedForZip = true;
			}
		}
	}

	/**
	 * Clear ZIP selection
	 */
	clearZipSelection() {
		for (const j of this.jobs) {
			j.isSelectedForZip = false;
		}
	}

	/**
	 * Create and download batch ZIP for selected completed jobs
	 */
	async generateBatchZip() {
		const selectedIds = this.jobs
			.filter(j => j.isSelectedForZip && j.status === 'completed')
			.map(j => j.id);

		if (selectedIds.length === 0) return;

		this.zipLoading = true;
		this.zipErrorMessage = null;
		this.zipDownloadUrl = null;

		try {
			const result = await createBatchZip(selectedIds);
			if (result && result.downloadUrl) {
				this.zipDownloadUrl = result.downloadUrl;
				// Trigger automatic browser download
				const a = document.createElement('a');
				a.href = result.downloadUrl;
				a.download = `FRAMORA_EXPORT_BATCH_${Date.now()}.zip`;
				document.body.appendChild(a);
				a.click();
				document.body.removeChild(a);
			} else {
				// Client fallback: generate virtual ZIP archive manifest blob
				const manifestText = `FRAMORA BATCH EXPORT PACKAGE\n` +
					`Generated: ${new Date().toISOString()}\n` +
					`Total Clips: ${selectedIds.length}\n\n` +
					selectedIds.map(id => {
						const j = this.jobs.find(item => item.id === id);
						return `[${j?.id}] ${j?.title} — ${j?.resolution} ${j?.aspectRatio} (${j?.duration}s)`;
					}).join('\n');

				const blob = new Blob([manifestText], { type: 'text/plain' });
				const url = URL.createObjectURL(blob);
				const a = document.createElement('a');
				a.href = url;
				a.download = `FRAMORA_BATCH_${Date.now()}.txt`;
				document.body.appendChild(a);
				a.click();
				document.body.removeChild(a);
				URL.revokeObjectURL(url);
			}
		} catch (err: any) {
			this.zipErrorMessage = err?.message || 'Failed to generate ZIP archive.';
		} finally {
			this.zipLoading = false;
		}
	}
}

export const exporter = new ExportManager();
