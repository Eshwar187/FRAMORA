export interface VideoClip {
	id: string;
	name: string;
	url: string;
	duration: number; // in seconds
	width: number;
	height: number;
	fps: number;
	fileSize: string;
	thumbnailUrl?: string;
	waveform?: number[];
	waveformState: 'idle' | 'extracting' | 'ready' | 'unavailable';
	isSample?: boolean;
}

export interface CaptionWord {
	word: string;
	start: number; // in seconds
	end: number;
	emphasis?: boolean;
}

export interface CaptionSegment {
	id: string;
	start: number;
	end: number;
	text: string;
	words: CaptionWord[];
	speaker?: string;
}

export type AspectRatioType = '9:16' | '16:9' | '1:1' | '4:5';

export type CaptionAnimationPreset =
	| 'word-highlight'
	| 'kinetic-word'
	| 'bold-emphasis'
	| 'clean-subtitles'
	| 'typewriter'
	| 'karaoke' // backward compat alias for word-highlight
	| 'spring'  // backward compat alias for kinetic-word
	| 'box';    // backward compat alias for bold-emphasis

export type CaptionPlacementAlign = 'left' | 'center' | 'right';

export interface CaptionStyleSettings {
	fontFamily: string;
	fontSize: number; // in px (18 to 72)
	fontWeight: number; // 400 to 900
	letterSpacing: string; // e.g. '0.02em'
	textTransform: 'uppercase' | 'none';
	color: string; // primary text color e.g. '#FFFFFF'
	highlightColor: string; // active-word color e.g. '#D4FF00'
	positionY: number; // 10% to 90% (vertical placement from top)
	textAlign: CaptionPlacementAlign; // horizontal alignment: left | center | right
	maxWordsPerGroup: number; // 1, 2, 3, 4, 6, 0 (0 = full phrase)
	animationPreset: CaptionAnimationPreset;
	// Outline / Stroke
	strokeWidth: number; // 0px to 6px
	strokeColor: string; // e.g. '#000000'
	// Shadow
	textShadow: boolean;
	shadowBlur: number; // in px
	shadowDistance: number; // in px
	shadowColor: string; // e.g. '#000000'
	shadowOpacity: number; // 0 to 1
	// Box / Background
	boxBackground?: string;
	backgroundOpacity?: number; // 0 to 1
	lineHeight?: number; // e.g. 1.15
	positionX?: number; // 10% to 90% (horizontal placement)
	safeAreaGuides: boolean; // overlay for vertical 9:16 safe zones
}

export type CaptionStudioStatus =
	| 'not_generated'
	| 'queued'
	| 'transcribing'
	| 'segmenting'
	| 'ready'
	| 'failed'
	| 'awaiting_transcription';

export interface CaptionPresetTemplate {
	id: string;
	name: string;
	category: string;
	description: string;
	style: Partial<CaptionStyleSettings>;
}

export interface FramingSettings {
	aspectRatio: AspectRatioType;
	panX: number; // -50% to +50%
	panY: number; // -50% to +50%
	scale: number; // 1.0 to 3.0
	autoTrackSpeaker: boolean;
	safeZoneOverlay: boolean;
	showGrid?: boolean;
}

export interface ExportSettings {
	resolution: '1080x1920' | '2160x3840' | '1080x1080' | '1920x1080';
	fps: 30 | 60;
	bitrate: 'auto' | '14mbps' | '28mbps' | '50mbps';
	format: 'mp4' | 'webm' | 'prores';
	burnCaptions: boolean;
}

export type EditorTool = 'select' | 'crop' | 'captions' | 'audio' | 'export';

export type PreviewQualityType = 'full' | 'half' | 'quarter';

export interface HighlightClip {
	id: string;
	title: string;
	start: number;
	end: number;
	viralScore: number;
	hookText: string;
	retentionReason: string;
}

export type TimelineTrackType = 'video' | 'audio' | 'caption' | 'graphics';
export type TimelineTrackId = 'v1' | 'a1' | 'cc' | string;

export type TimelineSyncStatus = 'idle' | 'synced' | 'saving' | 'dirty' | 'conflict' | 'error';

export interface TimelineTrack {
	id: TimelineTrackId;
	name: string;
	type: TimelineTrackType;
	isLocked: boolean;
	isMuted: boolean;
	height?: number;
}

export interface TimelineClip {
	id: string;
	trackId: TimelineTrackId;
	name: string;
	type: TimelineTrackType;
	// Timeline placement in seconds
	timelineStart: number;
	timelineEnd: number;
	// Source media bounds in seconds
	sourceStart: number;
	sourceEnd: number;
	sourceDuration: number;
	sourceUrl?: string;
	// Optional caption data
	captionText?: string;
	words?: CaptionWord[];
	// Real waveform peaks (0-100)
	waveform?: number[];
	waveformState?: 'idle' | 'extracting' | 'ready' | 'unavailable';
	color?: string;
	// Canonical Phase 2 linkage
	assetId?: string | null;
	volumeDb?: number;
	transform?: {
		panX?: number;
		panY?: number;
		scale?: number;
		rotationDeg?: number;
		opacity?: number;
		blendMode?: string;
	};
}

export interface TimelineSnapshot {
	clips: TimelineClip[];
	tracks: TimelineTrack[];
	duration: number;
	versionNumber?: number;
}
