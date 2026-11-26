import type { CaptionStyleSettings, CaptionSegment, AspectRatioType } from './editor';

export type ExportJobStatus = 'queued' | 'processing' | 'completed' | 'failed' | 'cancelled';
export type ExportAspectRatio = '9:16' | '16:9' | 'source';
export type ExportResolution = '1080x1920' | '2160x3840' | '1920x1080' | '3840x2160' | 'source';
export type ExportVideoCodec = 'h264' | 'hevc' | 'prores';
export type ExportAudioCodec = 'aac' | 'copy' | 'pcm_s16le';

export interface RenderJobRequest {
	clipId: string;
	projectId?: string;
	clipTitle: string;
	sourceUrl: string;
	sourceDuration: number;
	startTime?: number; // trim in-point
	endTime?: number;   // trim out-point
	aspectRatio: ExportAspectRatio;
	resolution: ExportResolution;
	fps: 30 | 60;
	videoCodec: ExportVideoCodec;
	audioCodec: ExportAudioCodec;
	burnCaptions: boolean;
	captionStyle?: CaptionStyleSettings;
	captionSegments?: CaptionSegment[];
	preserveOriginalAudio: boolean;
	bitrateMbps: number;
}

export interface RenderLogEntry {
	timestamp: string;
	stage: string;
	message: string;
	level: 'info' | 'warn' | 'error' | 'success';
}

export interface ExportJobItem {
	id: string;
	clipId: string;
	title: string;
	status: ExportJobStatus;
	progress: number; // 0 to 100
	currentStage: string;
	aspectRatio: ExportAspectRatio;
	resolution: string;
	fps: number;
	format: 'mp4' | 'mov';
	burnCaptions: boolean;
	captionPreset?: string;
	duration: number; // in seconds
	estimatedSizeBytes?: number;
	actualSizeBytes?: number;
	actualSizeFormatted?: string;
	thumbnailUrl?: string;
	downloadUrl?: string;
	errorMessage?: string;
	createdAt: number;
	completedAt?: number;
	logs: RenderLogEntry[];
	isSelectedForZip?: boolean;
}

export interface ExportBatchState {
	jobs: ExportJobItem[];
	activeJobId: string | null;
	isSubmitting: boolean;
	zipProgress: number | null; // null when not creating ZIP
	zipDownloadUrl: string | null;
}
