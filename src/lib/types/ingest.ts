import type { VideoClip, CaptionSegment, HighlightClip } from './editor';

export type IngestStageId =
	| 'uploading'
	| 'extracting_audio'
	| 'transcribing'
	| 'awaiting_transcription'
	| 'detecting_highlights'
	| 'preparing_previews'
	| 'ready';

export type IngestJobState =
	| 'idle'
	| 'uploading'
	| 'processing'
	| 'awaiting_transcription'
	| 'ready'
	| 'failed'
	| 'cancelled';

export interface StageDefinition {
	id: IngestStageId;
	index: number;
	title: string;
	description: string;
	subtitle: string;
}

export const INGEST_STAGES: StageDefinition[] = [
	{
		id: 'uploading',
		index: 1,
		title: 'Uploading Source Video',
		subtitle: 'Binary Stream Verification',
		description: 'Streaming raw video chunks to the ingestion server with container integrity validation.'
	},
	{
		id: 'extracting_audio',
		index: 2,
		title: 'Extracting Audio and Metadata',
		subtitle: '24-Bit PCM Audio Demux',
		description: 'Isolating audio track at 48kHz, analyzing container headers, color profiles, and frame rates.'
	},
	{
		id: 'transcribing',
		index: 3,
		title: 'Transcribing Speech with FRAMORA ASR',
		subtitle: 'Neural Phoneme Alignment',
		description: 'Running Whisper speech recognition with word-level timestamps when the ASR provider is active.'
	},
	{
		id: 'detecting_highlights',
		index: 4,
		title: 'Finding Candidate Highlights',
		subtitle: 'Multimodal Attention Peaks',
		description: 'Correlating speech velocity, acoustic inflection, and retention predictions to discover viral hooks.'
	},
	{
		id: 'preparing_previews',
		index: 5,
		title: 'Preparing Previews',
		subtitle: '9:16 Adaptive Framing',
		description: 'Calculating camera pan-and-scan focal paths, platform safe zones, and audio waveform vectors.'
	},
	{
		id: 'ready',
		index: 6,
		title: 'Ready for Review',
		subtitle: 'Studio Packaging Complete',
		description: 'All pipeline artifacts synthesized. Video ready for creative inspection, kinetic styling, and export.'
	}
];

export interface IngestLogEntry {
	timestamp: string;
	stage: string;
	message: string;
	level: 'info' | 'warn' | 'error' | 'success';
}

export interface IngestJobResult {
	clip: VideoClip;
	captions: CaptionSegment[];
	highlights: HighlightClip[];
}

export interface IngestJobStatus {
	job_id: string;
	file_name: string;
	file_size_bytes: number;
	status: 'processing' | 'awaiting_transcription' | 'ready' | 'failed' | 'cancelled';
	current_stage: IngestStageId;
	stage_index: number;
	total_stages: number;
	progress_percent: number;
	error?: string | null;
	created_at: number;
	elapsed_seconds: number;
	logs: IngestLogEntry[];
	result?: IngestJobResult | null;
}

export interface FileValidationResult {
	valid: boolean;
	error?: string;
	fileName?: string;
	fileSize?: number;
	fileSizeFormatted?: string;
	duration?: number;
	width?: number;
	height?: number;
	fps?: number;
}
