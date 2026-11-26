import {
	INGEST_STAGES,
	type IngestJobState,
	type IngestStageId,
	type IngestLogEntry,
	type IngestJobResult,
	type FileValidationResult
} from '$lib/types/ingest';
import { IngestPipelineController, validateVideoFile } from '$lib/api/ingestClient';
import { editor } from './editorStore.svelte';
import { goto } from '$app/navigation';

class IngestStore {
	jobState = $state<IngestJobState>('idle');
	selectedFile = $state<File | null>(null);
	validation = $state<FileValidationResult | null>(null);

	// Upload Phase Metrics
	uploadPercent = $state<number>(0);
	loadedBytes = $state<number>(0);
	totalBytes = $state<number>(0);

	// Server Processing Phase Metrics
	currentStageId = $state<IngestStageId>('uploading');
	stageIndex = $state<number>(1);
	totalStages = $state<number>(6);
	processingPercent = $state<number>(0);

	// Terminal Activity Logs
	logs = $state<IngestLogEntry[]>([]);
	errorMessage = $state<string | null>(null);

	// Pipeline Result
	result = $state<IngestJobResult | null>(null);
	serverJobId = $state<string | null>(null);

	// Modal Visibility
	isModalOpen = $state<boolean>(false);

	private controller: IngestPipelineController | null = null;

	get currentStage() {
		return INGEST_STAGES.find((s) => s.id === this.currentStageId) || INGEST_STAGES[0];
	}

	get isWorking(): boolean {
		return this.jobState === 'uploading' || this.jobState === 'processing';
	}

	openModal() {
		this.isModalOpen = true;
	}

	closeModal() {
		if (this.isWorking) {
			if (!confirm('Video processing is currently in progress. Cancel ingestion?')) {
				return;
			}
			this.cancel();
		}
		this.isModalOpen = false;
	}

	async setFile(file: File) {
		this.selectedFile = file;
		this.errorMessage = null;
		this.result = null;
		this.jobState = 'idle';
		this.uploadPercent = 0;
		this.processingPercent = 0;
		this.logs = [];

		this.validation = await validateVideoFile(file);
		if (!this.validation.valid) {
			this.errorMessage = this.validation.error || 'Invalid video file.';
			this.jobState = 'failed';
		}
	}

	private buildCallbacks() {
		return {
			onUploadProgress: (pct: number, loaded: number, total: number) => {
				this.uploadPercent = pct;
				this.loadedBytes = loaded;
				this.totalBytes = total;
				if (pct >= 100 && this.jobState === 'uploading') {
					this.jobState = 'processing';
				}
			},
			onStageChange: (stage: IngestStageId, idx: number, progressPct: number) => {
				if (stage === 'awaiting_transcription') {
					this.jobState = 'awaiting_transcription';
					this.currentStageId = 'transcribing';
				} else {
					this.jobState = stage === 'ready' ? 'ready' : 'processing';
					this.currentStageId = stage;
				}
				this.stageIndex = idx;
				this.processingPercent = progressPct;
			},
			onLog: (entry: IngestLogEntry) => {
				this.logs = [...this.logs, entry];
			},
			onError: (err: string) => {
				this.jobState = 'failed';
				this.errorMessage = err;
				this.logs = [
					...this.logs,
					{
						timestamp: new Date().toTimeString().split(' ')[0],
						stage: this.currentStageId,
						message: `Pipeline halted: ${err}`,
						level: 'error'
					}
				];
			},
			onAwaitingTranscription: (jobId: string, res?: IngestJobResult | null) => {
				this.serverJobId = jobId;
				this.jobState = 'awaiting_transcription';
				this.currentStageId = 'transcribing';
				this.stageIndex = 3;
				this.processingPercent = 50;
				this.errorMessage = null;
				if (res) {
					this.result = res;
				}
			},
			onComplete: (res: IngestJobResult) => {
				this.jobState = 'ready';
				this.result = res;
				this.currentStageId = 'ready';
				this.stageIndex = 6;
				this.processingPercent = 100;
			}
		};
	}

	async startUpload() {
		if (!this.selectedFile) return;

		this.jobState = 'uploading';
		this.errorMessage = null;
		this.result = null;
		this.serverJobId = null;
		this.uploadPercent = 0;
		this.processingPercent = 0;
		this.currentStageId = 'uploading';
		this.stageIndex = 1;

		this.controller = new IngestPipelineController();

		await this.controller.startIngestion(this.selectedFile, this.buildCallbacks());
	}

	async cancel() {
		if (this.controller) {
			await this.controller.cancel();
			this.controller = null;
		}
		this.jobState = 'cancelled';
		this.logs = [
			...this.logs,
			{
				timestamp: new Date().toTimeString().split(' ')[0],
				stage: this.currentStageId,
				message: 'Ingestion cancelled by user.',
				level: 'warn'
			}
		];
	}

	async retry() {
		if (this.serverJobId && (this.jobState === 'awaiting_transcription' || this.jobState === 'failed')) {
			this.jobState = 'processing';
			this.errorMessage = null;
			this.controller = this.controller || new IngestPipelineController();
			await this.controller.resumeJob(this.serverJobId, this.buildCallbacks());
			return;
		}
		if (this.selectedFile) {
			await this.startUpload();
		}
	}

	reset() {
		if (this.isWorking) {
			this.cancel();
		}
		this.jobState = 'idle';
		this.selectedFile = null;
		this.validation = null;
		this.uploadPercent = 0;
		this.processingPercent = 0;
		this.logs = [];
		this.errorMessage = null;
		this.result = null;
	}

	applyResultToEditor() {
		if (!this.result) return;

		// 1. Load newly processed clip into editor store
		editor.libraryClips = [this.result.clip, ...editor.libraryClips];
		editor.loadClip(this.result.clip);

		// 2. Set extracted captions and highlights
		if (this.result.captions && this.result.captions.length > 0) {
			editor.captionSegments = this.result.captions;
			editor.selectedSegmentId = this.result.captions[0].id;
		}

		if (this.result.highlights && this.result.highlights.length > 0) {
			editor.highlights = this.result.highlights;
		}

		// 3. Close modal & navigate to editor
		this.isModalOpen = false;
		goto('/editor');
	}

	applyResultToReview() {
		if (!this.result) return;
		editor.libraryClips = [this.result.clip, ...editor.libraryClips];
		editor.loadClip(this.result.clip);

		if (this.result.captions && this.result.captions.length > 0) {
			editor.captionSegments = this.result.captions;
			editor.selectedSegmentId = this.result.captions[0].id;
		}

		if (this.result.highlights && this.result.highlights.length > 0) {
			editor.highlights = this.result.highlights;
		}

		this.isModalOpen = false;
		goto('/review');
	}
}

export const ingest = new IngestStore();
