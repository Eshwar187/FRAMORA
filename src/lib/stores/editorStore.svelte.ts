import type {
	VideoClip,
	CaptionSegment,
	CaptionStyleSettings,
	CaptionPresetTemplate,
	FramingSettings,
	ExportSettings,
	EditorTool,
	HighlightClip,
	AspectRatioType,
	TimelineClip,
	TimelineTrack,
	TimelineSnapshot,
	TimelineTrackId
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

	// Timeline Tracks
	tracks = $state<TimelineTrack[]>([
		{ id: 'v1', name: 'V1 VIDEO', type: 'video', isLocked: false, isMuted: false },
		{ id: 'a1', name: 'A1 AUDIO', type: 'audio', isLocked: false, isMuted: false },
		{ id: 'cc', name: 'CC KINETIC', type: 'caption', isLocked: false, isMuted: false }
	]);

	// Timeline Clips & Selection
	timelineClips = $state<TimelineClip[]>([]);
	selectedClipId = $state<string | null>(null);
	isSnappingEnabled = $state<boolean>(true);
	activeSnapLine = $state<number | null>(null);

	// History Undo / Redo Stacks
	undoStack = $state<TimelineSnapshot[]>([]);
	redoStack = $state<TimelineSnapshot[]>([]);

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

	constructor() {
		// Auto-load default sample master clip if library clips exist
		if (this.libraryClips.length > 0) {
			this.loadClip(this.libraryClips[0]);
		}
	}

	// Derived: Can Undo / Can Redo
	get canUndo(): boolean {
		return this.undoStack.length > 0;
	}

	get canRedo(): boolean {
		return this.redoStack.length > 0;
	}

	// Derived: Currently Selected Clip
	get selectedClip(): TimelineClip | null {
		if (!this.selectedClipId) return null;
		return this.timelineClips.find(c => c.id === this.selectedClipId) || null;
	}

	// Derived: Active Video Clip on V1 at current playhead
	get activeVideoClip(): TimelineClip | null {
		return this.timelineClips.find(
			c => c.trackId === 'v1' && this.currentTime >= c.timelineStart && this.currentTime < c.timelineEnd
		) || null;
	}

	// Derived: Actual Source Media Timecode based on active video clip
	get activeSourceTime(): number {
		const clip = this.activeVideoClip;
		if (!clip) return this.currentTime;
		const offset = this.currentTime - clip.timelineStart;
		return clip.sourceStart + offset;
	}

	// Derived: Track Mute States
	get isVideoMuted(): boolean {
		return this.tracks.find(t => t.id === 'v1')?.isMuted ?? false;
	}

	get isAudioMuted(): boolean {
		return this.isMuted || (this.tracks.find(t => t.id === 'a1')?.isMuted ?? false);
	}

	get isCaptionsMuted(): boolean {
		return this.tracks.find(t => t.id === 'cc')?.isMuted ?? false;
	}

	// Active caption word derived from current playhead time & CC track
	get activeCaption(): { segment: CaptionSegment; activeWordIndex: number } | null {
		if (this.isCaptionsMuted) return null;

		// Find caption clip on CC track at current playhead time
		const ccClip = this.timelineClips.find(
			c => c.trackId === 'cc' && this.currentTime >= c.timelineStart && this.currentTime <= c.timelineEnd
		);

		if (!ccClip) return null;

		const seg: CaptionSegment = {
			id: ccClip.id,
			start: ccClip.timelineStart,
			end: ccClip.timelineEnd,
			text: ccClip.captionText || ccClip.name,
			words: ccClip.words || []
		};

		let activeWordIndex = 0;
		if (seg.words && seg.words.length) {
			const idx = seg.words.findIndex(w => this.currentTime >= w.start && this.currentTime <= w.end);
			activeWordIndex = idx >= 0 ? idx : 0;
		}
		return { segment: seg, activeWordIndex };
	}

	// Load an imported or library clip into multi-track timeline
	loadClip(clip: VideoClip) {
		this.currentClip = clip;
		this.duration = clip.duration;
		this.currentTime = 0;
		this.isPlaying = false;
		this.selectedClipId = null;

		// Video Clip Block on V1
		const videoClip: TimelineClip = {
			id: `clip-v1-${clip.id}`,
			trackId: 'v1',
			name: clip.name,
			type: 'video',
			timelineStart: 0,
			timelineEnd: clip.duration,
			sourceStart: 0,
			sourceEnd: clip.duration,
			sourceDuration: clip.duration,
			sourceUrl: clip.url
		};

		// Audio Waveform Clip Block on A1
		const audioClip: TimelineClip = {
			id: `clip-a1-${clip.id}`,
			trackId: 'a1',
			name: `${clip.name} (PCM Audio)`,
			type: 'audio',
			timelineStart: 0,
			timelineEnd: clip.duration,
			sourceStart: 0,
			sourceEnd: clip.duration,
			sourceDuration: clip.duration,
			sourceUrl: clip.url,
			waveform: clip.waveform,
			waveformState: clip.waveformState
		};

		// Caption Blocks on CC
		const captionClips: TimelineClip[] = this.captionSegments.map((seg, idx) => ({
			id: seg.id || `cap-${idx + 1}`,
			trackId: 'cc' as TimelineTrackId,
			name: seg.text.length > 28 ? `${seg.text.slice(0, 28)}...` : seg.text,
			type: 'caption' as const,
			timelineStart: seg.start,
			timelineEnd: seg.end,
			sourceStart: seg.start,
			sourceEnd: seg.end,
			sourceDuration: clip.duration,
			captionText: seg.text,
			words: seg.words
		}));

		this.timelineClips = [videoClip, audioClip, ...captionClips];
		this.undoStack = [];
		this.redoStack = [];

		// Extract audio waveform if idle
		if (clip.waveformState === 'idle' && typeof window !== 'undefined') {
			this.extractWaveformForClip(clip);
		}
	}

	async extractWaveformForClip(clip: VideoClip) {
		clip.waveformState = 'extracting';
		const aClip = this.timelineClips.find(c => c.trackId === 'a1');
		if (aClip) aClip.waveformState = 'extracting';

		try {
			const res = await extractRealAudioWaveform(clip.url);
			if (res.success && res.waveform.length > 0) {
				clip.waveform = res.waveform;
				clip.waveformState = 'ready';
				if (aClip) {
					aClip.waveform = res.waveform;
					aClip.waveformState = 'ready';
				}
			} else {
				clip.waveformState = 'unavailable';
				if (aClip) aClip.waveformState = 'unavailable';
			}
		} catch {
			clip.waveformState = 'unavailable';
			if (aClip) aClip.waveformState = 'unavailable';
		}
	}

	// Import local video file
	async importLocalFile(file: File) {
		const objectUrl = URL.createObjectURL(file);
		this.createdObjectUrls.add(objectUrl);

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
		const sizeMB = `${(file.size / (1024 * 1024)).toFixed(1)} MB`;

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

		const result = await extractRealAudioWaveform(file);
		if (result.success && result.waveform.length > 0) {
			newClip.waveform = result.waveform;
			newClip.waveformState = 'ready';
			const aClip = this.timelineClips.find(c => c.trackId === 'a1');
			if (aClip) {
				aClip.waveform = result.waveform;
				aClip.waveformState = 'ready';
			}
		} else {
			newClip.waveformState = 'unavailable';
			const aClip = this.timelineClips.find(c => c.trackId === 'a1');
			if (aClip) aClip.waveformState = 'unavailable';
		}
	}

	// --- Timeline State Operations & History ---

	pushUndoSnapshot() {
		const snapshot: TimelineSnapshot = {
			clips: JSON.parse(JSON.stringify(this.timelineClips)),
			tracks: JSON.parse(JSON.stringify(this.tracks)),
			duration: this.duration
		};
		this.undoStack.push(snapshot);
		if (this.undoStack.length > 40) {
			this.undoStack.shift();
		}
		this.redoStack = [];
	}

	undo() {
		if (this.undoStack.length === 0) return;
		const currentSnapshot: TimelineSnapshot = {
			clips: JSON.parse(JSON.stringify(this.timelineClips)),
			tracks: JSON.parse(JSON.stringify(this.tracks)),
			duration: this.duration
		};
		this.redoStack.push(currentSnapshot);

		const prev = this.undoStack.pop()!;
		this.timelineClips = prev.clips;
		this.tracks = prev.tracks;
		this.duration = prev.duration;

		if (this.selectedClipId && !this.timelineClips.some(c => c.id === this.selectedClipId)) {
			this.selectedClipId = null;
		}
		this.syncCaptionSegmentsFromClips();
	}

	redo() {
		if (this.redoStack.length === 0) return;
		const currentSnapshot: TimelineSnapshot = {
			clips: JSON.parse(JSON.stringify(this.timelineClips)),
			tracks: JSON.parse(JSON.stringify(this.tracks)),
			duration: this.duration
		};
		this.undoStack.push(currentSnapshot);

		const next = this.redoStack.pop()!;
		this.timelineClips = next.clips;
		this.tracks = next.tracks;
		this.duration = next.duration;

		if (this.selectedClipId && !this.timelineClips.some(c => c.id === this.selectedClipId)) {
			this.selectedClipId = null;
		}
		this.syncCaptionSegmentsFromClips();
	}

	selectClip(id: string | null) {
		this.selectedClipId = id;
		if (!id) return;

		const clip = this.timelineClips.find(c => c.id === id);
		if (clip && clip.trackId === 'cc') {
			this.selectedSegmentId = clip.id;
			this.setTool('captions');
		} else if (clip && clip.trackId === 'v1') {
			this.setTool('crop');
		} else if (clip && clip.trackId === 'a1') {
			this.setTool('audio');
		}
	}

	// Snapping Calculation
	findSnapPosition(candidateTime: number, excludeClipId?: string, tolerancePx = 10): { snappedTime: number; didSnap: boolean } {
		if (!this.isSnappingEnabled) {
			this.activeSnapLine = null;
			return { snappedTime: candidateTime, didSnap: false };
		}

		const toleranceSec = tolerancePx / this.timelineZoom;
		const targets: number[] = [0, this.currentTime];

		for (const clip of this.timelineClips) {
			if (clip.id === excludeClipId) continue;
			targets.push(clip.timelineStart);
			targets.push(clip.timelineEnd);
		}

		let closestTarget: number | null = null;
		let minDistance = Infinity;

		for (const target of targets) {
			const dist = Math.abs(target - candidateTime);
			if (dist <= toleranceSec && dist < minDistance) {
				minDistance = dist;
				closestTarget = target;
			}
		}

		if (closestTarget !== null) {
			this.activeSnapLine = closestTarget;
			return { snappedTime: closestTarget, didSnap: true };
		}

		this.activeSnapLine = null;
		return { snappedTime: candidateTime, didSnap: false };
	}

	clearSnapLine() {
		this.activeSnapLine = null;
	}

	// Move Clip along track
	moveClip(id: string, newStart: number) {
		const clip = this.timelineClips.find(c => c.id === id);
		if (!clip) return;
		const track = this.tracks.find(t => t.id === clip.trackId);
		if (track?.isLocked) return;

		const clipDuration = clip.timelineEnd - clip.timelineStart;
		let start = Math.max(0, newStart);

		// Check snap on start or end
		if (this.isSnappingEnabled) {
			const snapStart = this.findSnapPosition(start, clip.id);
			if (snapStart.didSnap) {
				start = snapStart.snappedTime;
			} else {
				const snapEnd = this.findSnapPosition(start + clipDuration, clip.id);
				if (snapEnd.didSnap) {
					start = Math.max(0, snapEnd.snappedTime - clipDuration);
				}
			}
		}

		clip.timelineStart = start;
		clip.timelineEnd = start + clipDuration;

		if (clip.timelineEnd > this.duration) {
			this.duration = clip.timelineEnd;
		}

		if (clip.trackId === 'cc') {
			this.syncCaptionSegmentsFromClips();
		}
	}

	commitMoveClip(id: string, newStart: number) {
		this.pushUndoSnapshot();
		this.moveClip(id, newStart);
		this.clearSnapLine();
	}

	// Trim Left Edge (In-Point)
	trimClipLeft(id: string, newStart: number) {
		const clip = this.timelineClips.find(c => c.id === id);
		if (!clip) return;
		const track = this.tracks.find(t => t.id === clip.trackId);
		if (track?.isLocked) return;

		let start = Math.max(0, newStart);
		if (this.isSnappingEnabled) {
			const snap = this.findSnapPosition(start, clip.id);
			if (snap.didSnap) start = snap.snappedTime;
		}

		// Ensure minimum duration of 0.2s
		if (clip.timelineEnd - start < 0.2) {
			start = clip.timelineEnd - 0.2;
		}

		// Adjust source start for video/audio
		if (clip.type !== 'caption') {
			const timelineDelta = start - clip.timelineStart;
			const newSourceStart = clip.sourceStart + timelineDelta;
			if (newSourceStart < 0) {
				start = clip.timelineStart - clip.sourceStart;
				clip.sourceStart = 0;
			} else if (newSourceStart >= clip.sourceEnd - 0.2) {
				return;
			} else {
				clip.sourceStart = newSourceStart;
			}
		}

		clip.timelineStart = start;
		if (clip.trackId === 'cc') {
			this.syncCaptionSegmentsFromClips();
		}
	}

	commitTrimClipLeft(id: string, newStart: number) {
		this.pushUndoSnapshot();
		this.trimClipLeft(id, newStart);
		this.clearSnapLine();
	}

	// Trim Right Edge (Out-Point)
	trimClipRight(id: string, newEnd: number) {
		const clip = this.timelineClips.find(c => c.id === id);
		if (!clip) return;
		const track = this.tracks.find(t => t.id === clip.trackId);
		if (track?.isLocked) return;

		let end = newEnd;
		if (this.isSnappingEnabled) {
			const snap = this.findSnapPosition(end, clip.id);
			if (snap.didSnap) end = snap.snappedTime;
		}

		// Ensure minimum duration of 0.2s
		if (end - clip.timelineStart < 0.2) {
			end = clip.timelineStart + 0.2;
		}

		// Adjust source end for video/audio
		if (clip.type !== 'caption') {
			const timelineDelta = end - clip.timelineEnd;
			const newSourceEnd = clip.sourceEnd + timelineDelta;
			if (newSourceEnd > clip.sourceDuration) {
				end = clip.timelineEnd + (clip.sourceDuration - clip.sourceEnd);
				clip.sourceEnd = clip.sourceDuration;
			} else if (newSourceEnd <= clip.sourceStart + 0.2) {
				return;
			} else {
				clip.sourceEnd = newSourceEnd;
			}
		}

		clip.timelineEnd = end;
		if (clip.timelineEnd > this.duration) {
			this.duration = clip.timelineEnd;
		}

		if (clip.trackId === 'cc') {
			this.syncCaptionSegmentsFromClips();
		}
	}

	commitTrimClipRight(id: string, newEnd: number) {
		this.pushUndoSnapshot();
		this.trimClipRight(id, newEnd);
		this.clearSnapLine();
	}

	// Split Clip at Playhead Time
	splitClip(id: string, splitTime?: number) {
		const clip = this.timelineClips.find(c => c.id === id);
		if (!clip) return;
		const track = this.tracks.find(t => t.id === clip.trackId);
		if (track?.isLocked) return;

		const time = splitTime ?? this.currentTime;
		if (time <= clip.timelineStart + 0.15 || time >= clip.timelineEnd - 0.15) {
			return; // Can't split too close to edges
		}

		this.pushUndoSnapshot();

		const offset = time - clip.timelineStart;
		const clipA: TimelineClip = {
			...clip,
			id: `clip-${clip.trackId}-${Date.now()}-a`,
			timelineStart: clip.timelineStart,
			timelineEnd: time,
			sourceStart: clip.sourceStart,
			sourceEnd: clip.sourceStart + offset
		};

		const clipB: TimelineClip = {
			...clip,
			id: `clip-${clip.trackId}-${Date.now()}-b`,
			timelineStart: time,
			timelineEnd: clip.timelineEnd,
			sourceStart: clip.sourceStart + offset,
			sourceEnd: clip.sourceEnd
		};

		// If caption clip, split words
		if (clip.words && clip.words.length) {
			clipA.words = clip.words.filter(w => w.end <= time);
			clipB.words = clip.words.filter(w => w.start >= time);
			clipA.captionText = clipA.words.map(w => w.word).join(' ');
			clipB.captionText = clipB.words.map(w => w.word).join(' ');
		}

		const index = this.timelineClips.findIndex(c => c.id === id);
		if (index !== -1) {
			this.timelineClips.splice(index, 1, clipA, clipB);
			this.selectedClipId = clipB.id;
		}

		this.syncCaptionSegmentsFromClips();
	}

	// Delete Selected Clip
	deleteClip(id: string) {
		const clip = this.timelineClips.find(c => c.id === id);
		if (!clip) return;
		const track = this.tracks.find(t => t.id === clip.trackId);
		if (track?.isLocked) return;

		this.pushUndoSnapshot();
		this.timelineClips = this.timelineClips.filter(c => c.id !== id);
		if (this.selectedClipId === id) {
			this.selectedClipId = null;
		}

		this.syncCaptionSegmentsFromClips();
	}

	// Track Management
	toggleTrackLock(trackId: TimelineTrackId) {
		const track = this.tracks.find(t => t.id === trackId);
		if (track) {
			track.isLocked = !track.isLocked;
		}
	}

	toggleTrackMute(trackId: TimelineTrackId) {
		const track = this.tracks.find(t => t.id === trackId);
		if (track) {
			track.isMuted = !track.isMuted;
		}
	}

	toggleSnapping() {
		this.isSnappingEnabled = !this.isSnappingEnabled;
		if (!this.isSnappingEnabled) {
			this.activeSnapLine = null;
		}
	}

	// Sync CC track clips to captionSegments for external components
	private syncCaptionSegmentsFromClips() {
		const ccClips = this.timelineClips.filter(c => c.trackId === 'cc');
		if (ccClips.length > 0) {
			this.captionSegments = ccClips.map(c => ({
				id: c.id,
				start: c.timelineStart,
				end: c.timelineEnd,
				text: c.captionText || c.name,
				words: c.words || []
			}));
		}
	}

	// --- Transport & Seek Controls ---

	seek(seconds: number) {
		this.currentTime = Math.max(0, Math.min(this.duration || 0, seconds));
	}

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
