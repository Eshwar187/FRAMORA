import type {
	VideoClip,
	CaptionSegment,
	CaptionStyleSettings,
	CaptionPresetTemplate,
	FramingSettings,
	ExportSettings,
	EditorTool,
	HighlightClip,
	AspectRatioType
} from '$lib/types/editor';
import { SAMPLE_CAPTIONS_KARPATHY, SAMPLE_HIGHLIGHTS_KARPATHY, SAMPLE_LIBRARY_CLIPS } from '$lib/data/sampleClips';
import { DEFAULT_CAPTION_STYLE } from '$lib/data/captionPresets';
import { extractRealAudioWaveform } from '$lib/utils/audioWaveform';

class EditorState {
	// Active Loaded Media
	currentClip = $state<VideoClip | null>(null);
	libraryClips = $state<VideoClip[]>([...SAMPLE_LIBRARY_CLIPS]);
	highlights = $state<HighlightClip[]>([...SAMPLE_HIGHLIGHTS_KARPATHY]);

	// Playback State
	currentTime = $state<number>(0);
	duration = $state<number>(0);
	isPlaying = $state<boolean>(false);
	isMuted = $state<boolean>(false);
	volume = $state<number>(0.9);
	playbackRate = $state<number>(1.0);
	isFullscreen = $state<boolean>(false);

	// Navigation & Context Tool
	activeTool = $state<EditorTool>('select');
	activeInspectorTab = $state<'captions' | 'framing' | 'audio' | 'export'>('framing');
	isClipBinOpen = $state<boolean>(true);

	// Timeline Zoom & Metrics
	timelineZoom = $state<number>(35); // pixels per second
	timelineScrollLeft = $state<number>(0);

	// Captions
	captionSegments = $state<CaptionSegment[]>([...SAMPLE_CAPTIONS_KARPATHY]);
	selectedSegmentId = $state<string | null>('cap-1');
	captionStyle = $state<CaptionStyleSettings>({ ...DEFAULT_CAPTION_STYLE });

	// Framing & Crop
	framing = $state<FramingSettings>({
		aspectRatio: '9:16',
		panX: 0,
		panY: 0,
		scale: 1.0,
		autoTrackSpeaker: true,
		safeZoneOverlay: false,
		showGrid: false
	});

	// Tracked local object URLs for proper resource cleanup
	private createdObjectUrls = new Set<string>();

	// Export Configuration
	exportSettings = $state<ExportSettings>({
		resolution: '1080x1920',
		fps: 60,
		bitrate: 'auto',
		format: 'mp4',
		burnCaptions: true
	});

	// Active caption word derived from current playhead time
	get activeCaption(): { segment: CaptionSegment; activeWordIndex: number } | null {
		if (!this.captionSegments.length) return null;
		const seg = this.captionSegments.find(s => this.currentTime >= s.start && this.currentTime <= s.end);
		if (!seg) return null;

		let activeWordIndex = 0;
		if (seg.words && seg.words.length) {
			const idx = seg.words.findIndex(w => this.currentTime >= w.start && this.currentTime <= w.end);
			activeWordIndex = idx >= 0 ? idx : 0;
		}
		return { segment: seg, activeWordIndex };
	}

	// Load an imported or library clip
	loadClip(clip: VideoClip) {
		this.currentClip = clip;
		this.duration = clip.duration;
		this.currentTime = 0;
		this.isPlaying = false;

		// If waveform isn't extracted yet, extract real waveform
		if (clip.waveformState === 'idle' && typeof window !== 'undefined') {
			this.extractWaveformForClip(clip);
		}
	}

	async extractWaveformForClip(clip: VideoClip) {
		clip.waveformState = 'extracting';
		try {
			const res = await extractRealAudioWaveform(clip.url);
			if (res.success && res.waveform.length > 0) {
				clip.waveform = res.waveform;
				clip.waveformState = 'ready';
			} else {
				clip.waveformState = 'unavailable';
			}
		} catch (err) {
			clip.waveformState = 'unavailable';
		}
	}

	// Import a local video file from user device
	async importLocalFile(file: File) {
		const objectUrl = URL.createObjectURL(file);
		this.createdObjectUrls.add(objectUrl);
		
		// Create temporary video element to read exact metadata & duration
		const tempVideo = document.createElement('video');
		tempVideo.preload = 'metadata';
		tempVideo.src = objectUrl;

		await new Promise<void>((resolve) => {
			tempVideo.onloadedmetadata = () => resolve();
			tempVideo.onerror = () => resolve();
		});

		const realDuration = tempVideo.duration || 10;
		const realWidth = tempVideo.videoWidth || 1920;
		const realHeight = tempVideo.videoHeight || 1080;
		const sizeMB = (file.size / (1024 * 1024)).toFixed(1) + ' MB';

		const newClip: VideoClip = {
			id: `local-${Date.now()}`,
			name: file.name,
			url: objectUrl,
			duration: realDuration,
			width: realWidth,
			height: realHeight,
			fps: 60,
			fileSize: sizeMB,
			waveformState: 'extracting',
			isSample: false
		};

		this.libraryClips.unshift(newClip);
		this.loadClip(newClip);

		// Extract genuine audio waveform using Web Audio API
		const result = await extractRealAudioWaveform(file);
		if (result.success && result.waveform.length > 0) {
			newClip.waveform = result.waveform;
			newClip.waveformState = 'ready';
		} else {
			newClip.waveformState = 'unavailable';
		}
	}

	// Seek to timestamp
	seek(seconds: number) {
		this.currentTime = Math.max(0, Math.min(this.duration || 0, seconds));
	}

	// Step forward / backward by frames (e.g. 1/30s or 1s)
	stepFrames(deltaSeconds: number) {
		this.seek(this.currentTime + deltaSeconds);
	}

	togglePlay() {
		this.isPlaying = !this.isPlaying;
	}

	setAspect(ratio: AspectRatioType) {
		this.framing.aspectRatio = ratio;
	}

	setTool(tool: EditorTool) {
		this.activeTool = tool;
		if (tool === 'captions') this.activeInspectorTab = 'captions';
		if (tool === 'crop') this.activeInspectorTab = 'framing';
		if (tool === 'audio') this.activeInspectorTab = 'audio';
		if (tool === 'export') this.activeInspectorTab = 'export';
	}

	loadHighlight(hl: HighlightClip) {
		this.seek(hl.start);
	}

	applyCaptionPreset(template: CaptionPresetTemplate) {
		this.captionStyle = {
			...this.captionStyle,
			...template.style
		};
	}

	updateCaptionStyle(partial: Partial<CaptionStyleSettings>) {
		this.captionStyle = {
			...this.captionStyle,
			...partial
		};
	}

	// Time to pixel conversion
	timeToPixels(seconds: number): number {
		return seconds * this.timelineZoom;
	}

	// Pixel to time conversion
	pixelsToTime(pixels: number): number {
		return Math.max(0, pixels / this.timelineZoom);
	}

	// Framing & Zoom Helpers
	resetFraming() {
		this.framing.panX = 0;
		this.framing.panY = 0;
		this.framing.scale = 1.0;
	}

	setZoom(scale: number) {
		this.framing.scale = Math.max(1.0, Math.min(3.0, Number(scale.toFixed(2))));
	}

	adjustZoom(delta: number) {
		this.setZoom(this.framing.scale + delta);
	}

	setPan(panX: number, panY: number) {
		this.framing.panX = Math.max(-50, Math.min(50, Number(panX.toFixed(1))));
		this.framing.panY = Math.max(-50, Math.min(50, Number(panY.toFixed(1))));
	}

	toggleSafeZones() {
		this.framing.safeZoneOverlay = !this.framing.safeZoneOverlay;
	}

	toggleGrid() {
		this.framing.showGrid = !this.framing.showGrid;
	}

	toggleMute() {
		this.isMuted = !this.isMuted;
	}

	// Clean up tracked object URLs to prevent browser memory leaks
	cleanupMedia() {
		for (const url of this.createdObjectUrls) {
			try {
				URL.revokeObjectURL(url);
			} catch {
				// Ignore
			}
		}
		this.createdObjectUrls.clear();
	}

	// Revoke a specific URL
	revokeUrl(url: string) {
		if (this.createdObjectUrls.has(url)) {
			try {
				URL.revokeObjectURL(url);
			} catch {
				// Ignore
			}
			this.createdObjectUrls.delete(url);
		}
	}
}

export const editor = new EditorState();
