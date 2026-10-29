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

export type CaptionAnimationPreset = 'karaoke' | 'spring' | 'word' | 'fade' | 'box';

export interface CaptionStyleSettings {
	fontFamily: string;
	fontSize: number; // in px
	fontWeight: number;
	letterSpacing: string;
	textTransform: 'uppercase' | 'none';
	color: string;
	highlightColor: string;
	positionY: number; // 10% to 90%
	animationPreset: CaptionAnimationPreset;
	boxBackground?: string;
	textShadow: boolean;
}

export interface FramingSettings {
	aspectRatio: AspectRatioType;
	panX: number; // -50% to +50%
	scale: number; // 1.0 to 2.5
	autoTrackSpeaker: boolean;
	safeZoneOverlay: boolean;
}

export interface ExportSettings {
	resolution: '1080x1920' | '2160x3840' | '1080x1080' | '1920x1080';
	fps: 30 | 60;
	bitrate: 'auto' | '14mbps' | '28mbps' | '50mbps';
	format: 'mp4' | 'webm' | 'prores';
	burnCaptions: boolean;
}

export type EditorTool = 'select' | 'crop' | 'captions' | 'audio' | 'export';

export interface HighlightClip {
	id: string;
	title: string;
	start: number;
	end: number;
	viralScore: number;
	hookText: string;
	retentionReason: string;
}
