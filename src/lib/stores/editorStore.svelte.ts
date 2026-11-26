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
	TimelineTrackId,
	TimelineSyncStatus,
	PreviewQualityType,
	CaptionStudioStatus
} from '$lib/types/editor';
import {
	generateProjectCaptions,
	exportProjectSubtitles,
	downloadProjectSubtitles
} from '$lib/api/captionClient';
import { SAMPLE_CAPTIONS_KARPATHY, SAMPLE_HIGHLIGHTS_KARPATHY, SAMPLE_LIBRARY_CLIPS } from '$lib/data/sampleClips';
import { DEFAULT_CAPTION_STYLE } from '$lib/data/captionPresets';
import { extractRealAudioWaveform } from '$lib/utils/audioWaveform';
import {
	scheduleProjectAutosave,
	loadSerializedProject,
	clearSerializedProject,
	persistMediaBlob,
	retrieveMediaBlob,
	type SerializedProjectState
} from '$lib/utils/persistence';
import {
	fetchProjects,
	createProject,
	AuthSessionError,
	fetchProject,
	fetchTimeline,
	saveTimeline,
	applyOperations,
	fetchVersions,
	restoreVersion,
	backendSnapshotToFrontend,
	frontendToBackendSnapshot,
	secondsToFrames,
	framesToSeconds,
	secondsToPts,
	ptsToSeconds,
	ProjectWebSocketClient,
	fetchSupportedIntents,
	generateEditPlan,
	reviseEditPlan,
	applyEditPlan,
	undoEditPlan,
	fetchAnalysisScenes,
	fetchAnalysisStatus,
	fetchAudioIntelligence,
	searchScenes,
	searchFootage,
	searchTranscript,
	generateWorkflowShorts,
	materializeWorkflowShort,
	detectWorkflowSilence,
	evaluateWorkflowHooks,
	suggestWorkflowBRoll,
	applyWorkflowBRoll,
	analyzeBRollCoverage,
	batchApplyBRoll,
	operateWorkflowBRoll,
	exportWorkflowTimeline,
	getWorkflowExportStatus,
	diagnoseProjectAudio,
	enhanceProjectDialogue,
	calculateMusicDucking,
	refineAndValidateCaptions,
	autoFixProjectCaptions,
	runFinishingQACheck,
	type BackendSequenceSnapshot,
	type BackendTimelineOperation,
	type BackendOperationBatchRequest,
	type BackendProjectVersionSummary,
	type BackendMediaProcessingJob,
	type BackendEditPlan,
	type BackendEditOperation,
	type BackendPlanPreview,
	type BackendSupportedIntent,
	type BackendPlanExecutionResult,
	type BackendChatMessage,
	type BackendPlanUndoResult,
	type BackendVisualScene,
	type BackendTranscriptSearchItem,
	type BackendAnalysisStatusResponse,
	type BackendAudioIntelligence,
	type BackendShortEditSuggestion,
	type BackendSilenceDetectionResponse,
	type BackendHookEvaluationResponse,
	type BackendBRollSuggestionItem,
	type BackendBRollCoverageReport,
	type BackendBRollCoverageGap,
	type BackendBatchApplyBRollResponse,
	type BackendWorkflowExportResponse,
	type BackendAudioDiagnosisResponse,
	type BackendDialogueEnhanceRequest,
	type BackendDialogueEnhanceResponse,
	type BackendMusicDuckingRequest,
	type BackendMusicDuckingResponse,
	type BackendCaptionRefineResponse,
	type BackendCaptionAutoFixResponse,
	type BackendExportQAReport
} from '$lib/api/timelineClient';

class EditorState {
	// Project Metadata & Autosave
	projectName = $state<string>('FRAMORA_SHORT_01');
	isRestoredFromAutosave = $state<boolean>(false);
	lastAutosaved = $state<Date | null>(null);
	previewQuality = $state<PreviewQualityType>('full');

	setPreviewQuality(quality: PreviewQualityType) {
		this.previewQuality = quality;
	}

	applyPreferences(prefs?: {
		snap_to_grid?: boolean;
		preferred_preview_quality?: string;
		default_aspect_ratio?: string;
		default_fps?: number;
	} | null) {
		if (!prefs) return;
		if (prefs.snap_to_grid !== undefined) {
			this.isSnappingEnabled = Boolean(prefs.snap_to_grid);
		}
		if (prefs.preferred_preview_quality) {
			const q = prefs.preferred_preview_quality;
			if (q === '1080p') this.previewQuality = 'full';
			else if (q === '720p') this.previewQuality = 'half';
			else if (q === '540p' || q === '360p') this.previewQuality = 'quarter';
		}
		if (prefs.default_aspect_ratio) {
			this.framing.aspectRatio = prefs.default_aspect_ratio as AspectRatioType;
		}
		if (prefs.default_fps) {
			this.exportSettings.fps = Number(prefs.default_fps) === 60 ? 60 : 30;
		}
	}

	// Canonical Phase 2 PostgreSQL Backend Linkage
	backendProjectId = $state<string | null>(null);
	backendSequenceId = $state<string | null>(null);
	backendVersionNumber = $state<number>(1);
	syncStatus = $state<TimelineSyncStatus>('idle');
	syncErrorMessage = $state<string | null>(null);
	lastSyncedAt = $state<Date | null>(null);
	isSaving = $state<boolean>(false);
	isOnline = $state<boolean>(true);
	private projectInitPromise: Promise<boolean> | null = null;

	// Version History Checkpoints
	versionHistory = $state<BackendProjectVersionSummary[]>([]);
	isVersionHistoryOpen = $state<boolean>(false);
	isLoadingVersions = $state<boolean>(false);

	// Real-Time Background Media Processing (WebSocket)
	activeBackgroundJobs = $state<Record<string, BackendMediaProcessingJob>>({});
	wsConnected = $state<boolean>(false);
	private wsClient: ProjectWebSocketClient | null = null;

	// Phase 2J.2: AI Edit Assistant State
	isAiPanelOpen = $state<boolean>(false);
	activeEditPlan = $state<BackendEditPlan | null>(null);
	isGeneratingPlan = $state<boolean>(false);
	isApplyingPlan = $state<boolean>(false);
	isRevisingPlan = $state<boolean>(false);
	isUndoingPlan = $state<boolean>(false);
	aiPlanError = $state<string | null>(null);
	supportedIntents = $state<BackendSupportedIntent[]>([]);
	aiConversationHistory = $state<BackendChatMessage[]>([]);
	lastAppliedPlanId = $state<string | null>(null);
	lastPreExecutionVersion = $state<number | null>(null);

	// Phase 2E / Phase 2J.1: Multimodal Media Intelligence State
	isIntelligenceModalOpen = $state<boolean>(false);
	analyzedScenes = $state<BackendVisualScene[]>([]);
	sceneSearchResults = $state<BackendVisualScene[]>([]);
	transcriptSearchResults = $state<BackendTranscriptSearchItem[]>([]);
	analysisStatus = $state<BackendAnalysisStatusResponse | null>(null);
	audioIntelligence = $state<BackendAudioIntelligence | null>(null);
	isSearchingIntelligence = $state<boolean>(false);
	isLoadingScenes = $state<boolean>(false);

	// Phase 2F: Intelligent Editing Workflows State
	isWorkflowsModalOpen = $state<boolean>(false);
	activeWorkflowTab = $state<'shorts' | 'silence' | 'hooks' | 'broll' | 'export'>('shorts');
	isGeneratingShorts = $state<boolean>(false);
	generatedShorts = $state<BackendShortEditSuggestion[]>([]);
	isDetectingSilence = $state<boolean>(false);
	silenceDetectionResult = $state<BackendSilenceDetectionResponse | null>(null);
	isEvaluatingHooks = $state<boolean>(false);
	hookEvaluationResult = $state<BackendHookEvaluationResponse | null>(null);
	isFindingBRoll = $state<boolean>(false);
	brollSuggestions = $state<BackendBRollSuggestionItem[]>([]);
	isAnalyzingCoverage = $state<boolean>(false);
	coverageReport = $state<BackendBRollCoverageReport | null>(null);
	isBatchApplyingBRoll = $state<boolean>(false);
	brollSubTab = $state<'suggestions' | 'coverage'>('suggestions');
	isExportingWorkflow = $state<boolean>(false);
	activeExportJob = $state<any | null>(null);
	workflowError = $state<string | null>(null);

	// Phase 2J.5: Audio Intelligence, Caption Engine & Professional Finishing State
	isFinishingModalOpen = $state<boolean>(false);
	finishingActiveTab = $state<'audio' | 'dialogue' | 'ducking' | 'captions' | 'qa'>('audio');
	isDiagnosingAudio = $state<boolean>(false);
	audioHealthReport = $state<BackendAudioDiagnosisResponse | null>(null);
	isEnhancingDialogue = $state<boolean>(false);
	dialogueEnhancementResult = $state<BackendDialogueEnhanceResponse | null>(null);
	isCalculatingDucking = $state<boolean>(false);
	musicDuckingResult = $state<BackendMusicDuckingResponse | null>(null);
	isValidatingCaptions = $state<boolean>(false);
	captionValidationReport = $state<BackendCaptionRefineResponse | null>(null);
	isAutoFixingCaptions = $state<boolean>(false);
	isCheckingExportQa = $state<boolean>(false);
	exportQaReport = $state<BackendExportQAReport | null>(null);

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
	activeInspectorTab = $state<'clip' | 'captions' | 'framing' | 'audio' | 'export'>('framing');
	isClipBinOpen = $state<boolean>(true);
	isInspectorOpen = $state<boolean>(true);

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
	captionStatus = $state<CaptionStudioStatus>('not_generated');
	captionError = $state<string | null>(null);
	isExportingSubtitles = $state<boolean>(false);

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
		if (typeof window !== 'undefined') {
			this.restoreProjectIfAvailable();
		}
	}

	triggerAutosave() {
		if (typeof window === 'undefined') return;

		const state: SerializedProjectState = {
			version: 1,
			projectName: this.projectName,
			lastSaved: Date.now(),
			currentClipId: this.currentClip?.id || null,
			currentClipMeta: this.currentClip
				? {
						id: this.currentClip.id,
						name: this.currentClip.name,
						duration: this.currentClip.duration,
						width: this.currentClip.width,
						height: this.currentClip.height,
						fps: this.currentClip.fps,
						fileSize: this.currentClip.fileSize,
						isSample: Boolean(this.currentClip.isSample)
					}
				: null,
			timelineClips: JSON.parse(JSON.stringify(this.timelineClips)),
			tracks: JSON.parse(JSON.stringify(this.tracks)),
			duration: this.duration,
			currentTime: this.currentTime,
			captionStyle: JSON.parse(JSON.stringify(this.captionStyle)),
			captionSegments: JSON.parse(JSON.stringify(this.captionSegments)),
			framing: JSON.parse(JSON.stringify(this.framing)),
			exportSettings: JSON.parse(JSON.stringify(this.exportSettings))
		};

		scheduleProjectAutosave(state);
		this.lastAutosaved = new Date();
	}

	async restoreProjectIfAvailable(): Promise<boolean> {
		if (typeof window === 'undefined') return false;

		const saved = loadSerializedProject();
		if (!saved) return false;

		try {
			this.projectName = saved.projectName || 'FRAMORA_SHORT_01';
			this.duration = saved.duration || 0;
			this.currentTime = Math.min(saved.currentTime || 0, this.duration);
			this.tracks = saved.tracks && saved.tracks.length ? saved.tracks : this.tracks;
			this.captionStyle = saved.captionStyle || this.captionStyle;
			this.framing = saved.framing || this.framing;
			this.exportSettings = saved.exportSettings || this.exportSettings;
			if (Array.isArray(saved.captionSegments)) {
				this.captionSegments = saved.captionSegments;
			}

			// Restore media reference
			if (saved.currentClipMeta) {
				const meta = saved.currentClipMeta;
				if (meta.isSample) {
					const sample = SAMPLE_LIBRARY_CLIPS.find((c) => c.id === meta.id) || SAMPLE_LIBRARY_CLIPS[0];
					this.currentClip = sample;
				} else {
					const blob = await retrieveMediaBlob(meta.id);
					if (blob) {
						const url = URL.createObjectURL(blob);
						this.createdObjectUrls.add(url);
						this.currentClip = {
							id: meta.id,
							name: meta.name,
							url,
							duration: meta.duration,
							width: meta.width,
							height: meta.height,
							fps: meta.fps,
							fileSize: meta.fileSize,
							isSample: false,
							waveformState: 'ready'
						};
					} else {
						this.currentClip = SAMPLE_LIBRARY_CLIPS[0];
					}
				}
			}

			if (Array.isArray(saved.timelineClips) && saved.timelineClips.length > 0) {
				if (this.currentClip) {
					for (const c of saved.timelineClips) {
						if (c.trackId === 'v1' || c.trackId === 'a1') {
							c.sourceUrl = this.currentClip.url;
						}
					}
				}
				this.timelineClips = saved.timelineClips;
			}

			this.isRestoredFromAutosave = true;
			return true;
		} catch (e) {
			console.warn('Failed restoring FRAMORA project state:', e);
			return false;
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
	async importLocalFile(file: File): Promise<{ success: boolean; error?: string }> {
		if (!file) {
			return { success: false, error: 'No file provided' };
		}

		// Validation: check MIME type or extension
		const validExts = ['.mp4', '.mov', '.webm', '.mkv', '.avi'];
		const hasValidType = file.type && (file.type.startsWith('video/') || file.type === 'application/octet-stream');
		const hasValidExt = validExts.some((ext) => file.name.toLowerCase().endsWith(ext));

		if (!hasValidType && !hasValidExt) {
			return {
				success: false,
				error: `Unsupported format "${file.name}". Please upload standard MP4, MOV, WebM, or MKV videos.`
			};
		}

		if (file.size === 0) {
			return { success: false, error: 'The selected file is empty (0 bytes).' };
		}

		const objectUrl = URL.createObjectURL(file);
		this.createdObjectUrls.add(objectUrl);

		const tempVideo = document.createElement('video');
		tempVideo.preload = 'metadata';
		tempVideo.src = objectUrl;

		const metaLoaded = await new Promise<boolean>((resolve) => {
			const timeout = setTimeout(() => resolve(false), 8000);
			tempVideo.onloadedmetadata = () => {
				clearTimeout(timeout);
				resolve(true);
			};
			tempVideo.onerror = () => {
				clearTimeout(timeout);
				resolve(false);
			};
		});

		if (!metaLoaded || isNaN(tempVideo.duration) || tempVideo.duration <= 0) {
			this.revokeUrl(objectUrl);
			return {
				success: false,
				error: `Unable to decode "${file.name}". The media may be corrupted or using an unsupported codec.`
			};
		}

		const realDuration = tempVideo.duration;
		const realWidth = tempVideo.videoWidth || 1920;
		const realHeight = tempVideo.videoHeight || 1080;
		const sizeMB = `${(file.size / (1024 * 1024)).toFixed(1)} MB`;
		const clipId = `local-${Date.now()}`;

		// Cache media blob in browser IndexedDB for session recovery
		persistMediaBlob(clipId, file, file.name);

		const newClip: VideoClip = {
			id: clipId,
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
		this.triggerAutosave();

		extractRealAudioWaveform(file)
			.then((result) => {
				if (result.success && result.waveform.length > 0) {
					newClip.waveform = result.waveform;
					newClip.waveformState = 'ready';
					const aClip = this.timelineClips.find((c) => c.trackId === 'a1');
					if (aClip) {
						aClip.waveform = result.waveform;
						aClip.waveformState = 'ready';
					}
				} else {
					newClip.waveformState = 'unavailable';
					const aClip = this.timelineClips.find((c) => c.trackId === 'a1');
					if (aClip) aClip.waveformState = 'unavailable';
				}
				this.triggerAutosave();
			})
			.catch(() => {
				newClip.waveformState = 'unavailable';
			});

		return { success: true };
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
		this.triggerAutosave();
		if (this.backendProjectId) {
			this.saveToBackend('Restored timeline state via undo');
		}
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
		this.triggerAutosave();
		if (this.backendProjectId) {
			this.saveToBackend('Restored timeline state via redo');
		}
	}

	selectClip(id: string | null) {
		this.selectedClipId = id;
		if (!id) return;

		this.activeInspectorTab = 'clip';
		const clip = this.timelineClips.find(c => c.id === id);
		if (clip && clip.trackId === 'cc') {
			this.selectedSegmentId = clip.id;
			this.setTool('captions');
			// Jump playhead into the caption segment if outside so preview displays it
			if (this.currentTime < clip.timelineStart || this.currentTime > clip.timelineEnd) {
				this.seek(clip.timelineStart);
			}
		} else if (clip && clip.trackId === 'v1') {
			this.setTool('crop');
			// Jump playhead into video clip if outside so preview reflects this clip
			if (this.currentTime < clip.timelineStart || this.currentTime > clip.timelineEnd) {
				this.seek(clip.timelineStart);
			}
		} else if (clip && clip.trackId === 'a1') {
			this.setTool('audio');
			if (this.currentTime < clip.timelineStart || this.currentTime > clip.timelineEnd) {
				this.seek(clip.timelineStart);
			}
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

	commitMoveClip(id: string, newStart: number, newTrackId?: TimelineTrackId) {
		const clip = this.timelineClips.find(c => c.id === id);
		if (!clip) return;
		const oldStart = clip.timelineStart;
		const oldTrackId = clip.trackId;

		this.pushUndoSnapshot();
		this.moveClip(id, newStart);
		if (newTrackId && newTrackId !== clip.trackId) {
			clip.trackId = newTrackId;
		}
		this.clearSnapLine();
		this.triggerAutosave();

		// Dispatch backend move_clip operation
		if (this.backendProjectId) {
			const fpsNum = this.exportSettings.fps || 30;
			const op: BackendTimelineOperation = {
				operation_id: (typeof crypto !== 'undefined' && crypto.randomUUID) ? crypto.randomUUID() : `op-move-${Date.now()}`,
				type: 'move_clip',
				target_entity_id: clip.id,
				parameters: {
					new_start_frame: secondsToFrames(clip.timelineStart, fpsNum, 1),
					...(newTrackId ? { new_track_id: newTrackId } : {})
				},
				inverse_parameters: {
					new_start_frame: secondsToFrames(oldStart, fpsNum, 1),
					...(oldTrackId ? { new_track_id: oldTrackId } : {})
				},
				origin: 'user'
			};
			this.dispatchBackendOperation(op);
		}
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
		const clip = this.timelineClips.find(c => c.id === id);
		if (!clip) return;
		const oldStart = clip.timelineStart;
		const oldDuration = clip.timelineEnd - clip.timelineStart;
		const oldSourceStart = clip.sourceStart;
		const oldSourceEnd = clip.sourceEnd;

		this.pushUndoSnapshot();
		this.trimClipLeft(id, newStart);
		this.clearSnapLine();
		this.triggerAutosave();

		// Dispatch backend trim_clip operation
		if (this.backendProjectId) {
			const fpsNum = this.exportSettings.fps || 30;
			const tbDen = clip.type === 'audio' ? 48000 : 90000;
			const op: BackendTimelineOperation = {
				operation_id: (typeof crypto !== 'undefined' && crypto.randomUUID) ? crypto.randomUUID() : `op-trim-l-${Date.now()}`,
				type: 'trim_clip',
				target_entity_id: clip.id,
				parameters: {
					new_start_frame: secondsToFrames(clip.timelineStart, fpsNum, 1),
					new_duration_frames: Math.max(1, secondsToFrames(clip.timelineEnd - clip.timelineStart, fpsNum, 1)),
					new_source_in_pts: secondsToPts(clip.sourceStart, tbDen, 1),
					new_source_out_pts: secondsToPts(clip.sourceEnd, tbDen, 1)
				},
				inverse_parameters: {
					new_start_frame: secondsToFrames(oldStart, fpsNum, 1),
					new_duration_frames: Math.max(1, secondsToFrames(oldDuration, fpsNum, 1)),
					new_source_in_pts: secondsToPts(oldSourceStart, tbDen, 1),
					new_source_out_pts: secondsToPts(oldSourceEnd, tbDen, 1)
				},
				origin: 'user'
			};
			this.dispatchBackendOperation(op);
		}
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
		const clip = this.timelineClips.find(c => c.id === id);
		if (!clip) return;
		const oldStart = clip.timelineStart;
		const oldDuration = clip.timelineEnd - clip.timelineStart;
		const oldSourceStart = clip.sourceStart;
		const oldSourceEnd = clip.sourceEnd;

		this.pushUndoSnapshot();
		this.trimClipRight(id, newEnd);
		this.clearSnapLine();
		this.triggerAutosave();

		// Dispatch backend trim_clip operation
		if (this.backendProjectId) {
			const fpsNum = this.exportSettings.fps || 30;
			const tbDen = clip.type === 'audio' ? 48000 : 90000;
			const op: BackendTimelineOperation = {
				operation_id: (typeof crypto !== 'undefined' && crypto.randomUUID) ? crypto.randomUUID() : `op-trim-r-${Date.now()}`,
				type: 'trim_clip',
				target_entity_id: clip.id,
				parameters: {
					new_start_frame: secondsToFrames(clip.timelineStart, fpsNum, 1),
					new_duration_frames: Math.max(1, secondsToFrames(clip.timelineEnd - clip.timelineStart, fpsNum, 1)),
					new_source_in_pts: secondsToPts(clip.sourceStart, tbDen, 1),
					new_source_out_pts: secondsToPts(clip.sourceEnd, tbDen, 1)
				},
				inverse_parameters: {
					new_start_frame: secondsToFrames(oldStart, fpsNum, 1),
					new_duration_frames: Math.max(1, secondsToFrames(oldDuration, fpsNum, 1)),
					new_source_in_pts: secondsToPts(oldSourceStart, tbDen, 1),
					new_source_out_pts: secondsToPts(oldSourceEnd, tbDen, 1)
				},
				origin: 'user'
			};
			this.dispatchBackendOperation(op);
		}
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
		const newClipId = `clip-${clip.trackId}-${Date.now()}-b`;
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
			id: newClipId,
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
		this.triggerAutosave();

		// Dispatch backend split_clip operation
		if (this.backendProjectId) {
			const fpsNum = this.exportSettings.fps || 30;
			const op: BackendTimelineOperation = {
				operation_id: (typeof crypto !== 'undefined' && crypto.randomUUID) ? crypto.randomUUID() : `op-split-${Date.now()}`,
				type: 'split_clip',
				target_entity_id: clip.id,
				parameters: {
					split_frame: secondsToFrames(time, fpsNum, 1),
					new_clip_id: newClipId
				},
				inverse_parameters: {
					revert_split_clip_id: newClipId
				},
				origin: 'user'
			};
			this.dispatchBackendOperation(op);
		}
	}

	// Delete Selected Clip
	deleteClip(id: string) {
		const clip = this.timelineClips.find(c => c.id === id);
		if (!clip) return;
		const track = this.tracks.find(t => t.id === clip.trackId);
		if (track?.isLocked) return;

		this.pushUndoSnapshot();
		const oldClip = { ...clip };
		this.timelineClips = this.timelineClips.filter(c => c.id !== id);
		if (this.selectedClipId === id) {
			this.selectedClipId = null;
		}

		this.syncCaptionSegmentsFromClips();
		this.triggerAutosave();

		// Dispatch backend delete_clip operation
		if (this.backendProjectId) {
			const fpsNum = this.exportSettings.fps || 30;
			const tbDen = oldClip.type === 'audio' ? 48000 : 90000;
			const op: BackendTimelineOperation = {
				operation_id: (typeof crypto !== 'undefined' && crypto.randomUUID) ? crypto.randomUUID() : `op-del-${Date.now()}`,
				type: 'delete_clip',
				target_entity_id: id,
				parameters: { clip_id: id },
				inverse_parameters: {
					track_id: oldClip.trackId,
					name: oldClip.name,
					timeline_start_frame: secondsToFrames(oldClip.timelineStart, fpsNum, 1),
					timeline_duration_frames: Math.max(1, secondsToFrames(oldClip.timelineEnd - oldClip.timelineStart, fpsNum, 1)),
					source_in_pts: secondsToPts(oldClip.sourceStart, tbDen, 1),
					source_out_pts: secondsToPts(oldClip.sourceEnd, tbDen, 1)
				},
				origin: 'user'
			};
			this.dispatchBackendOperation(op);
		}
	}

	// Add Clip to Timeline
	addClip(trackId: TimelineTrackId, clipData: Partial<TimelineClip>): TimelineClip | null {
		const track = this.tracks.find(t => t.id === trackId);
		if (track?.isLocked) return null;

		this.pushUndoSnapshot();

		const clipId = clipData.id || `clip-${trackId}-${Date.now()}`;
		const start = clipData.timelineStart ?? 0;
		const duration = (clipData.timelineEnd && clipData.timelineEnd > start) ? (clipData.timelineEnd - start) : (clipData.sourceDuration || 5);
		const end = start + duration;

		const newClip: TimelineClip = {
			id: clipId,
			trackId,
			name: clipData.name || 'New Clip',
			type: clipData.type || (track?.type || 'video'),
			timelineStart: start,
			timelineEnd: end,
			sourceStart: clipData.sourceStart ?? 0,
			sourceEnd: clipData.sourceEnd ?? duration,
			sourceDuration: clipData.sourceDuration ?? duration,
			sourceUrl: clipData.sourceUrl || this.currentClip?.url,
			captionText: clipData.captionText,
			words: clipData.words,
			waveform: clipData.waveform,
			waveformState: clipData.waveformState || 'idle',
			color: clipData.color
		};

		this.timelineClips.push(newClip);
		if (end > this.duration) {
			this.duration = end;
		}

		this.syncCaptionSegmentsFromClips();
		this.triggerAutosave();

		// Dispatch backend insert_clip operation
		if (this.backendProjectId) {
			const fpsNum = this.exportSettings.fps || 30;
			const tbDen = newClip.type === 'audio' ? 48000 : 90000;
			const op: BackendTimelineOperation = {
				operation_id: (typeof crypto !== 'undefined' && crypto.randomUUID) ? crypto.randomUUID() : `op-add-${Date.now()}`,
				type: 'insert_clip',
				target_entity_id: newClip.id,
				parameters: {
					track_id: newClip.trackId,
					name: newClip.name,
					timeline_start_frame: secondsToFrames(newClip.timelineStart, fpsNum, 1),
					timeline_duration_frames: Math.max(1, secondsToFrames(newClip.timelineEnd - newClip.timelineStart, fpsNum, 1)),
					source_in_pts: secondsToPts(newClip.sourceStart, tbDen, 1),
					source_out_pts: secondsToPts(newClip.sourceEnd, tbDen, 1),
					source_stream_timebase_num: 1,
					source_stream_timebase_den: tbDen,
					volume_db: newClip.volumeDb || 0.0,
					style_payload: {
						caption_text: newClip.captionText,
						words: newClip.words,
						waveform: newClip.waveform,
						source_url: newClip.sourceUrl
					}
				},
				inverse_parameters: {
					clip_id: newClip.id
				},
				origin: 'user'
			};
			this.dispatchBackendOperation(op);
		}

		return newClip;
	}

	// Change clip track
	changeClipTrack(id: string, newTrackId: TimelineTrackId) {
		const clip = this.timelineClips.find(c => c.id === id);
		if (!clip || clip.trackId === newTrackId) return;
		this.commitMoveClip(id, clip.timelineStart, newTrackId);
	}

	// Change clip duration
	changeClipDuration(id: string, newDuration: number) {
		const clip = this.timelineClips.find(c => c.id === id);
		if (!clip || newDuration <= 0.1) return;
		this.commitTrimClipRight(id, clip.timelineStart + newDuration);
	}

	// Update clip properties (volume, transform)
	updateClipProperties(id: string, props: Partial<TimelineClip>) {
		const clip = this.timelineClips.find(c => c.id === id);
		if (!clip) return;

		this.pushUndoSnapshot();
		const oldVolumeDb = clip.volumeDb || 0.0;
		Object.assign(clip, props);
		this.triggerAutosave();

		if (this.backendProjectId) {
			if (props.volumeDb !== undefined) {
				const op: BackendTimelineOperation = {
					operation_id: (typeof crypto !== 'undefined' && crypto.randomUUID) ? crypto.randomUUID() : `op-vol-${Date.now()}`,
					type: 'set_audio_volume',
					target_entity_id: clip.id,
					parameters: { volume_db: props.volumeDb },
					inverse_parameters: { volume_db: oldVolumeDb },
					origin: 'user'
				};
				this.dispatchBackendOperation(op);
			}
			if (props.transform !== undefined) {
				const op: BackendTimelineOperation = {
					operation_id: (typeof crypto !== 'undefined' && crypto.randomUUID) ? crypto.randomUUID() : `op-trans-${Date.now()}`,
					type: 'set_transform',
					target_entity_id: clip.id,
					parameters: {
						pan_x: props.transform.panX || 0,
						pan_y: props.transform.panY || 0,
						scale: props.transform.scale || 1.0,
						rotation_deg: props.transform.rotationDeg || 0,
						opacity: props.transform.opacity || 1.0,
						blend_mode: props.transform.blendMode || 'normal'
					},
					inverse_parameters: {},
					origin: 'user'
				};
				this.dispatchBackendOperation(op);
			}
		}
	}

	// Track Management
	toggleTrackLock(trackId: TimelineTrackId) {
		const track = this.tracks.find(t => t.id === trackId);
		if (track) {
			track.isLocked = !track.isLocked;
			this.triggerAutosave();
		}
	}

	toggleTrackMute(trackId: TimelineTrackId) {
		const track = this.tracks.find(t => t.id === trackId);
		if (track) {
			track.isMuted = !track.isMuted;
			this.triggerAutosave();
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
		this.captionSegments = ccClips.map(c => ({
			id: c.id,
			start: c.timelineStart,
			end: c.timelineEnd,
			text: c.captionText || c.name,
			words: c.words || []
		}));
	}

	/** Updates a caption segment's text or timing, syncing the CC track and marking timeline dirty. */
	updateCaptionSegment(segmentId: string, patch: { text?: string; start?: number; end?: number }) {
		const seg = this.captionSegments.find((s) => s.id === segmentId);
		if (!seg) return;
		this.pushUndoSnapshot();
		if (patch.text !== undefined) seg.text = patch.text;
		if (patch.start !== undefined && Number.isFinite(patch.start)) {
			seg.start = Math.max(0, patch.start);
		}
		if (patch.end !== undefined && Number.isFinite(patch.end)) {
			seg.end = Math.max(seg.start + 0.2, patch.end);
		}
		this.timelineClips = this.timelineClips.map((c) => {
			if (c.id === segmentId) {
				return {
					...c,
					captionText: seg.text,
					name: seg.text.slice(0, 32) || 'Caption',
					timelineStart: seg.start,
					timelineEnd: seg.end
				};
			}
			return c;
		});
		this.syncStatus = 'dirty';
		this.triggerAutosave();
	}

	/** Splits a caption segment into two non-overlapping segments at midpoint or word boundary (undoable). */
	splitCaptionSegment(segmentId: string) {
		const idx = this.captionSegments.findIndex((s) => s.id === segmentId);
		if (idx === -1) return;
		const seg = this.captionSegments[idx];
		const dur = seg.end - seg.start;
		if (dur < 0.4) return;

		this.pushUndoSnapshot();
		const words = seg.text.trim().split(/\s+/).filter(Boolean);
		const midWord = Math.max(1, Math.floor(words.length / 2));
		const firstText = words.length > 1 ? words.slice(0, midWord).join(' ') : seg.text;
		const secondText = words.length > 1 ? words.slice(midWord).join(' ') : seg.text;
		const midTime = Number((seg.start + dur / 2).toFixed(3));

		const segA: CaptionSegment = {
			...seg,
			end: Math.max(seg.start + 0.2, Number((midTime - 0.02).toFixed(3))),
			text: firstText,
			words: (seg.words || []).filter((w) => w.start < midTime)
		};
		const segB: CaptionSegment = {
			id: `cap-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 6)}`,
			start: Math.min(seg.end - 0.2, Number((midTime + 0.02).toFixed(3))),
			end: seg.end,
			text: secondText,
			words: (seg.words || []).filter((w) => w.start >= midTime),
			speaker: seg.speaker
		};

		const next = [...this.captionSegments];
		next.splice(idx, 1, segA, segB);
		this.captionSegments = next;
		this.selectedSegmentId = segB.id;
		this._rebuildCaptionClipsOnTimeline();
		this.syncStatus = 'dirty';
		this.triggerAutosave();
	}

	/** Merges a caption segment with the immediately following segment (undoable). */
	mergeCaptionSegments(segmentId: string) {
		const sorted = [...this.captionSegments].sort((a, b) => a.start - b.start);
		const idx = sorted.findIndex((s) => s.id === segmentId);
		if (idx === -1 || idx + 1 >= sorted.length) return;

		this.pushUndoSnapshot();
		const curr = sorted[idx];
		const nextSeg = sorted[idx + 1];
		const merged: CaptionSegment = {
			...curr,
			end: Math.max(curr.end, nextSeg.end),
			text: `${curr.text.trim()} ${nextSeg.text.trim()}`.trim(),
			words: [...(curr.words || []), ...(nextSeg.words || [])]
		};

		const updated = sorted.filter((_, i) => i !== idx && i !== idx + 1);
		updated.splice(idx, 0, merged);
		this.captionSegments = updated;
		this.selectedSegmentId = merged.id;
		this._rebuildCaptionClipsOnTimeline();
		this.syncStatus = 'dirty';
		this.triggerAutosave();
	}

	/** Adds a new caption segment at the playhead or after the last segment (undoable). */
	addCaptionSegment(start?: number, end?: number, text = 'New caption') {
		this.pushUndoSnapshot();
		const sorted = [...this.captionSegments].sort((a, b) => a.start - b.start);
		const lastEnd = sorted.length > 0 ? sorted[sorted.length - 1].end : 0;
		const segStart = start !== undefined ? Math.max(0, start) : Number(Math.max(this.currentTime, lastEnd + 0.05).toFixed(3));
		const segEnd = end !== undefined ? Math.max(segStart + 0.5, end) : Number((segStart + 2.0).toFixed(3));
		const newSeg: CaptionSegment = {
			id: `cap-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 6)}`,
			start: segStart,
			end: segEnd,
			text,
			words: []
		};
		this.captionSegments = [...this.captionSegments, newSeg].sort((a, b) => a.start - b.start);
		this.selectedSegmentId = newSeg.id;
		this.captionStatus = 'ready';
		this._rebuildCaptionClipsOnTimeline();
		this.syncStatus = 'dirty';
		this.triggerAutosave();
	}

	private _rebuildCaptionClipsOnTimeline() {
		const nonCaption = this.timelineClips.filter((c) => c.trackId !== 'cc' && c.type !== 'caption');
		const ccClips: TimelineClip[] = this.captionSegments.map((seg) => ({
			id: seg.id,
			trackId: 'cc',
			name: seg.text.slice(0, 32) || 'Caption',
			type: 'caption' as const,
			timelineStart: seg.start,
			timelineEnd: seg.end,
			sourceStart: 0,
			sourceEnd: Math.max(0.2, seg.end - seg.start),
			sourceDuration: Math.max(0.2, seg.end - seg.start),
			captionText: seg.text,
			words: seg.words || [],
			color: '#d4ff00'
		}));
		this.timelineClips = [...nonCaption, ...ccClips];
	}

	async generateCaptionsFromBackend() {
		if (!this.backendProjectId) {
			this.captionError = 'Project is not synced to backend yet.';
			return;
		}
		this.captionError = null;
		this.captionStatus = 'transcribing';
		try {
			const res = await generateProjectCaptions(this.backendProjectId, {
				maxWordsPerGroup: this.captionStyle.maxWordsPerGroup || 6,
				maxLineChars: 34,
				maxLines: 2
			});
			this.captionStatus = res.status;
			if (res.status === 'awaiting_transcription') {
				this.captionError = res.message || 'Transcription is awaiting FRAMORA ASR model.';
				return;
			}
			if (res.captionSegments && res.captionSegments.length > 0) {
				this.pushUndoSnapshot();
				this.captionSegments = res.captionSegments;
				this.selectedSegmentId = res.captionSegments[0].id;
				this._rebuildCaptionClipsOnTimeline();
				this.syncStatus = 'dirty';
				this.triggerAutosave();
			}
		} catch (err: any) {
			this.captionStatus = 'failed';
			this.captionError = err?.message || 'Caption generation failed.';
		}
	}

	async exportSubtitles(format: 'srt' | 'vtt' | 'ass') {
		if (!this.backendProjectId) {
			this.captionError = 'Save or initialize project before exporting subtitles.';
			return;
		}
		if (!this.captionSegments || this.captionSegments.length === 0) {
			this.captionError = 'No caption segments available to export.';
			return;
		}
		this.captionError = null;
		this.isExportingSubtitles = true;
		try {
			const res = await exportProjectSubtitles(this.backendProjectId, {
				format,
				captionSegments: this.captionSegments,
				captionStyle: this.captionStyle,
				aspect_ratio: this.framing.aspectRatio,
				resolution: this.exportSettings.resolution
			});
			await downloadProjectSubtitles(this.backendProjectId, res.export_id, format);
		} catch (err: any) {
			this.captionError = err?.message || `Failed to export ${format.toUpperCase()} subtitles.`;
		} finally {
			this.isExportingSubtitles = false;
		}
	}

	/** Deletes a caption segment from both captionSegments and the CC track (undoable). */
	deleteCaptionSegment(segmentId: string) {
		if (!this.captionSegments.some((s) => s.id === segmentId)) return;
		this.pushUndoSnapshot();
		this.captionSegments = this.captionSegments.filter((s) => s.id !== segmentId);
		this.timelineClips = this.timelineClips.filter((c) => c.id !== segmentId);
		if (this.selectedSegmentId === segmentId) {
			this.selectedSegmentId = this.captionSegments[0]?.id || null;
		}
		this.syncStatus = 'dirty';
		this.triggerAutosave();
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
		this.pushUndoSnapshot();
		this.captionStyle = {
			...this.captionStyle,
			...template.style
		};
		this.syncStatus = 'dirty';
		this.triggerAutosave();
	}

	updateCaptionStyle(partial: Partial<CaptionStyleSettings>) {
		this.captionStyle = {
			...this.captionStyle,
			...partial
		};
		this.syncStatus = 'dirty';
		this.triggerAutosave();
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

	// ========================================================================
	// Phase 2C Backend Project, Timeline & Operation Synchronization
	// ========================================================================

	/**
	 * Dispatches an atomic operation to the backend with optimistic local mutation,
	 * idempotency protection, and automatic rollback on version conflict.
	 */
	async dispatchBackendOperation(op: BackendTimelineOperation): Promise<boolean> {
		if (!this.backendProjectId) return true;

		const mutationId =
			typeof crypto !== 'undefined' && crypto.randomUUID
				? crypto.randomUUID()
				: `mut-${Date.now()}-${Math.random().toString(36).slice(2, 9)}`;

		const request: BackendOperationBatchRequest = {
			client_mutation_id: mutationId,
			base_version: this.backendVersionNumber,
			operations: [op]
		};

		this.syncStatus = 'saving';
		this.syncErrorMessage = null;

		try {
			const res = await applyOperations(this.backendProjectId, request);

			if (res.status === 'applied') {
				this.backendVersionNumber = res.applied_version;
				this.syncStatus = 'synced';
				this.lastSyncedAt = new Date();
				return true;
			} else if (res.status === 'conflict') {
				this.syncStatus = 'conflict';
				this.syncErrorMessage = res.conflict_reason || 'Timeline version conflict with server.';
				console.warn('FRAMORA Timeline Conflict:', res.conflict_reason);

				// Revert local optimistic change by popping snapshot or reloading timeline
				if (this.undoStack.length > 0) {
					const prev = this.undoStack.pop()!;
					this.timelineClips = prev.clips;
					this.tracks = prev.tracks;
					this.duration = prev.duration;
				}
				// Reload authoritative state from backend
				await this.loadBackendProject(this.backendProjectId);
				return false;
			} else {
				this.syncStatus = 'error';
				this.syncErrorMessage = 'Unexpected operation status: ' + res.status;
				return false;
			}
		} catch (err: any) {
			this.syncStatus = 'error';
			this.syncErrorMessage = err.message || 'Failed to dispatch operation to backend';
			console.error('Failed to apply operation to backend:', err);
			return false;
		}
	}

	/**
	 * Loads canonical project and its frozen sequence from PostgreSQL into the editor.
	 */
	async loadBackendProject(projectId: string): Promise<boolean> {
		this.syncStatus = 'saving';
		try {
			const proj = await fetchProject(projectId);
			this.backendProjectId = proj.id;
			this.backendVersionNumber = proj.current_version_number;
			this.projectName = proj.title;

			const snapshot = await fetchTimeline(projectId);
			this.backendSequenceId = snapshot.id;

			if (snapshot.tracks && snapshot.tracks.length > 0) {
				const fallbackUrl =
					this.currentClip?.url || (this.libraryClips.length > 0 ? this.libraryClips[0].url : undefined);
				const mapped = backendSnapshotToFrontend(snapshot, fallbackUrl);
				this.tracks = mapped.tracks;
				if (mapped.clips.length > 0) {
					this.timelineClips = mapped.clips;
					this.duration = mapped.duration;
				}
			}

			this.syncStatus = 'synced';
			this.lastSyncedAt = new Date();
			this.isOnline = true;
			this.initProjectWebSocket(projectId);
			return true;
		} catch (err: any) {
			console.warn('Failed loading backend project:', err);
			this.syncStatus = 'error';
			this.syncErrorMessage = err?.message || 'Failed loading backend project.';
			if (err instanceof AuthSessionError) {
				this.isOnline = false;
				throw err;
			}
			return false;
		}
	}

	/**
	 * Discovers an existing project on the backend or creates a new one.
	 * Deduplicates concurrent initialization calls to avoid request storms.
	 */
	async initOrConnectBackendProject(title?: string): Promise<boolean> {
		if (typeof window === 'undefined') return false;
		if (this.projectInitPromise) {
			return this.projectInitPromise;
		}

		this.projectInitPromise = (async () => {
			try {
				const urlParams = new URLSearchParams(window.location.search);
				const targetId = urlParams.get('project') || localStorage.getItem('framora_current_project_id');
				if (targetId) {
					localStorage.setItem('framora_current_project_id', targetId);
					const ok = await this.loadBackendProject(targetId);
					if (ok) return true;
				}

				const projects = await fetchProjects();
				if (projects.length > 0) {
					const latest = projects[0];
					localStorage.setItem('framora_current_project_id', latest.id);
					return await this.loadBackendProject(latest.id);
				}

				// Create initial default project on backend
				const newProj = await createProject(title || 'FRAMORA Master Short', 30, 1, 1080, 1920);
				this.backendProjectId = newProj.id;
				this.backendVersionNumber = newProj.current_version_number;
				this.projectName = newProj.title;
				localStorage.setItem('framora_current_project_id', newProj.id);

				// Save initial baseline timeline snapshot if we already have clips loaded
				if (this.timelineClips.length > 0) {
					await this.saveToBackend('Initial timeline synchronization');
				} else {
					await this.loadBackendProject(newProj.id);
				}

				this.initProjectWebSocket(newProj.id);
				this.syncStatus = 'synced';
				this.isOnline = true;
				return true;
			} catch (err: any) {
				console.warn('Failed connecting to backend project service:', err);
				this.isOnline = false;
				if (err instanceof AuthSessionError) {
					this.syncStatus = 'error';
					this.syncErrorMessage = err.message;
				} else {
					this.syncStatus = 'error';
					this.syncErrorMessage = err?.message || 'Unable to connect to backend project service.';
				}
				return false;
			} finally {
				this.projectInitPromise = null;
			}
		})();

		return this.projectInitPromise;
	}

	/**
	 * Persists complete current timeline state to PostgreSQL, incrementing version.
	 */
	async saveToBackend(changeSummary = 'User saved timeline changes'): Promise<boolean> {
		if (!this.backendProjectId) return false;
		this.isSaving = true;
		this.syncStatus = 'saving';

		try {
			const fpsNum = this.exportSettings.fps || 30;
			const snapshot = frontendToBackendSnapshot(
				this.backendProjectId,
				this.backendSequenceId || `seq-${this.backendProjectId.slice(0, 8)}`,
				this.backendVersionNumber,
				this.timelineClips,
				this.tracks,
				fpsNum,
				1
			);

			const updatedProj = await saveTimeline(this.backendProjectId, snapshot, changeSummary);
			this.backendVersionNumber = updatedProj.current_version_number;
			this.syncStatus = 'synced';
			this.lastSyncedAt = new Date();
			this.isSaving = false;
			return true;
		} catch (err: any) {
			console.error('Failed saving timeline to backend:', err);
			this.syncStatus = 'error';
			this.syncErrorMessage = err.message || 'Failed to save timeline';
			this.isSaving = false;
			return false;
		}
	}

	// ========================================================================
	// Version History & Checkpoint Restoration
	// ========================================================================

	async openVersionHistory(): Promise<void> {
		this.isVersionHistoryOpen = true;
		if (!this.backendProjectId) return;

		this.isLoadingVersions = true;
		try {
			this.versionHistory = await fetchVersions(this.backendProjectId);
		} catch (err) {
			console.warn('Failed to load version history:', err);
		} finally {
			this.isLoadingVersions = false;
		}
	}

	closeVersionHistory() {
		this.isVersionHistoryOpen = false;
	}

	async restoreVersionCheckpoint(versionNumber: number): Promise<boolean> {
		if (!this.backendProjectId) return false;
		this.syncStatus = 'saving';

		try {
			this.pushUndoSnapshot();
			const res = await restoreVersion(this.backendProjectId, versionNumber);

			this.backendVersionNumber = res.new_version_number;
			const fallbackUrl =
				this.currentClip?.url || (this.libraryClips.length > 0 ? this.libraryClips[0].url : undefined);
			const mapped = backendSnapshotToFrontend(res.sequence, fallbackUrl);

			this.tracks = mapped.tracks;
			this.timelineClips = mapped.clips;
			this.duration = mapped.duration;

			this.syncStatus = 'synced';
			this.lastSyncedAt = new Date();
			this.isVersionHistoryOpen = false;
			this.triggerAutosave();

			this.versionHistory = await fetchVersions(this.backendProjectId).catch(() => this.versionHistory);
			return true;
		} catch (err: any) {
			console.error(`Failed to restore version ${versionNumber}:`, err);
			this.syncStatus = 'error';
			this.syncErrorMessage = err.message;
			return false;
		}
	}

	// ========================================================================
	// Real-Time Background Job Integration (Phase 2B WebSocket)
	// ========================================================================

	initProjectWebSocket(projectId: string) {
		if (typeof window === 'undefined') return;

		if (this.wsClient) {
			this.wsClient.disconnect();
			this.wsClient = null;
		}

		this.wsClient = new ProjectWebSocketClient(projectId, {
			onConnected: () => {
				this.wsConnected = true;
			},
			onJobProgress: (event) => {
				const existing = this.activeBackgroundJobs[event.job_id] || {
					id: event.job_id,
					project_id: projectId,
					asset_id: '',
					job_type: 'ingest_pipeline',
					status: 'running',
					progress_percent: event.progress,
					current_stage: event.stage,
					retry_count: 0,
					max_retries: 3,
					created_at: new Date().toISOString(),
					updated_at: new Date().toISOString()
				};

				this.activeBackgroundJobs[event.job_id] = {
					...existing,
					status: 'running',
					progress_percent: event.progress,
					current_stage: event.stage,
					logs: event.logs || existing.logs
				};
			},
			onJobCompleted: (event) => {
				if (this.activeBackgroundJobs[event.job_id]) {
					this.activeBackgroundJobs[event.job_id].status = 'completed';
					this.activeBackgroundJobs[event.job_id].progress_percent = 100;
				}
				// Refresh timeline or assets if a new representation is ready
				this.loadBackendProject(projectId);
			},
			onJobFailed: (event) => {
				if (this.activeBackgroundJobs[event.job_id]) {
					this.activeBackgroundJobs[event.job_id].status = 'failed';
					this.activeBackgroundJobs[event.job_id].error_message = event.error || 'Job failed';
				}
			},
			onDisconnected: () => {
				this.wsConnected = false;
			},
			onError: () => {
				this.wsConnected = false;
			}
		});

		this.wsClient.connect();
	}

	disconnectWebSocket() {
		if (this.wsClient) {
			this.wsClient.disconnect();
			this.wsClient = null;
			this.wsConnected = false;
		}
	}

	// ========================================================================
	// Phase 2D: AI Edit Planner Methods
	// ========================================================================

	openAiPanel() {
		this.isAiPanelOpen = true;
		this.aiPlanError = null;
		if (this.supportedIntents.length === 0) {
			this.loadSupportedIntents();
		}
	}

	closeAiPanel() {
		this.isAiPanelOpen = false;
		this.aiPlanError = null;
	}

	async loadSupportedIntents() {
		try {
			if (!this.backendProjectId) {
				await this.initOrConnectBackendProject();
			}
			if (this.backendProjectId) {
				const intents = await fetchSupportedIntents(this.backendProjectId);
				this.supportedIntents = intents;
			}
		} catch (err: any) {
			console.warn('[AI Planner] Failed to load supported intents:', err.message);
		}
	}

	async submitAiInstruction(instruction: string) {
		if (!instruction || !instruction.trim()) return;

		this.isGeneratingPlan = true;
		this.aiPlanError = null;
		this.activeEditPlan = null;

		// Append user message to conversation history
		this.aiConversationHistory = [
			...this.aiConversationHistory,
			{
				role: 'user',
				content: instruction.trim(),
				timestamp: new Date().toISOString()
			}
		];

		try {
			if (!this.backendProjectId) {
				await this.initOrConnectBackendProject();
			}
			if (!this.backendProjectId) {
				throw new Error('Unable to connect to project database backend.');
			}

			// Ensure active state is saved to backend before generating plan
			if (this.timelineClips.length > 0) {
				await this.saveToBackend('Pre-AI plan state preservation');
			}

			const plan = await generateEditPlan(
				this.backendProjectId,
				instruction.trim(),
				this.backendSequenceId || undefined,
				this.aiConversationHistory
			);

			this.activeEditPlan = plan;

			// Append assistant message to conversation history
			this.aiConversationHistory = [
				...this.aiConversationHistory,
				{
					role: 'assistant',
					content: plan.explanation,
					timestamp: new Date().toISOString(),
					plan_id: plan.plan_id
				}
			];

			if (!plan.is_supported) {
				this.aiPlanError = plan.explanation;
			} else if (!plan.validation.is_valid && plan.validation.errors.length > 0) {
				this.aiPlanError = `Validation failed: ${plan.validation.errors.join('; ')}`;
			}
		} catch (err: any) {
			this.aiPlanError = err.message || 'Failed to generate AI edit plan';
		} finally {
			this.isGeneratingPlan = false;
		}
	}

	async reviseCurrentAiPlan(feedback: string) {
		if (!feedback || !feedback.trim() || !this.activeEditPlan) return;
		if (!this.backendProjectId) return;

		this.isRevisingPlan = true;
		this.aiPlanError = null;

		// Append user feedback to conversation history
		this.aiConversationHistory = [
			...this.aiConversationHistory,
			{
				role: 'user',
				content: `[Revision Request]: ${feedback.trim()}`,
				timestamp: new Date().toISOString(),
				plan_id: this.activeEditPlan.plan_id
			}
		];

		try {
			const revisedPlan = await reviseEditPlan(
				this.backendProjectId,
				this.activeEditPlan.plan_id,
				feedback.trim(),
				this.aiConversationHistory
			);

			this.activeEditPlan = revisedPlan;

			this.aiConversationHistory = [
				...this.aiConversationHistory,
				{
					role: 'assistant',
					content: `Revised plan: ${revisedPlan.explanation}`,
					timestamp: new Date().toISOString(),
					plan_id: revisedPlan.plan_id
				}
			];

			if (!revisedPlan.is_supported) {
				this.aiPlanError = revisedPlan.explanation;
			} else if (!revisedPlan.validation.is_valid && revisedPlan.validation.errors.length > 0) {
				this.aiPlanError = `Validation failed: ${revisedPlan.validation.errors.join('; ')}`;
			}
		} catch (err: any) {
			this.aiPlanError = err.message || 'Failed to revise AI edit plan';
		} finally {
			this.isRevisingPlan = false;
		}
	}

	async applyCurrentAiPlan() {
		if (!this.activeEditPlan || this.isApplyingPlan) return;
		if (!this.backendProjectId) return;

		this.isApplyingPlan = true;
		this.aiPlanError = null;
		const planToApply = this.activeEditPlan;

		try {
			// Save current state checkpoint to undo stack prior to applying
			this.pushUndoSnapshot();

			const result = await applyEditPlan(
				this.backendProjectId,
				planToApply.plan_id,
				this.backendVersionNumber
			);

			if (result.status === 'conflict') {
				this.aiPlanError = result.conflict_reason || result.message;
				// Refresh local state from backend to resolve conflict
				await this.loadBackendProject(this.backendProjectId);
				return;
			}

			if (result.status === 'applied') {
				this.lastAppliedPlanId = planToApply.plan_id;
				this.lastPreExecutionVersion = result.pre_execution_version || this.backendVersionNumber;

				if (result.applied_version) {
					this.backendVersionNumber = result.applied_version;
				}

				if (result.sequence_snapshot) {
					const frontend = backendSnapshotToFrontend(result.sequence_snapshot);
					this.timelineClips = frontend.clips;
					this.tracks = frontend.tracks;
					this.duration = frontend.duration;
				} else {
					// Fallback: reload state from backend
					await this.loadBackendProject(this.backendProjectId);
				}

				this.activeEditPlan = null;
				this.syncStatus = 'synced';
				this.lastSyncedAt = new Date();
				this.isAiPanelOpen = false;
			} else {
				throw new Error(result.message || 'Failed to execute proposed plan');
			}
		} catch (err: any) {
			this.aiPlanError = err.message || 'Failed to apply AI edit plan';
		} finally {
			this.isApplyingPlan = false;
		}
	}

	async undoLastAiPlan() {
		if (!this.lastAppliedPlanId || !this.backendProjectId || this.isUndoingPlan) return;

		this.isUndoingPlan = true;
		this.aiPlanError = null;

		try {
			const res = await undoEditPlan(
				this.backendProjectId,
				this.lastAppliedPlanId,
				this.lastPreExecutionVersion || undefined
			);

			if (res.success) {
				this.backendVersionNumber = res.restored_version;
				await this.loadBackendProject(this.backendProjectId);
				this.lastAppliedPlanId = null;
				this.lastPreExecutionVersion = null;
				this.syncStatus = 'synced';
				this.lastSyncedAt = new Date();
			} else {
				throw new Error(res.message);
			}
		} catch (err: any) {
			this.aiPlanError = err.message || 'Failed to undo AI edit plan';
		} finally {
			this.isUndoingPlan = false;
		}
	}

	clearAiConversation() {
		this.aiConversationHistory = [];
		this.activeEditPlan = null;
		this.aiPlanError = null;
	}

	rejectCurrentAiPlan() {
		this.activeEditPlan = null;
		this.aiPlanError = null;
	}

	// ========================================================================
	// Phase 2E: Multimodal Media Intelligence Methods
	// ========================================================================

	openIntelligenceModal() {
		this.isIntelligenceModalOpen = true;
		this.loadAnalysisData();
	}

	closeIntelligenceModal() {
		this.isIntelligenceModalOpen = false;
	}

	async loadAnalysisData() {
		try {
			if (!this.backendProjectId) {
				await this.initOrConnectBackendProject();
			}
			if (!this.backendProjectId) return;

			this.isLoadingScenes = true;
			const [scenes, status, audioIntel] = await Promise.all([
				fetchAnalysisScenes(this.backendProjectId).catch(() => []),
				fetchAnalysisStatus(this.backendProjectId).catch(() => null),
				fetchAudioIntelligence(this.backendProjectId).catch(() => null)
			]);

			this.analyzedScenes = scenes;
			this.analysisStatus = status;
			this.audioIntelligence = audioIntel || (status?.audio_intelligence ?? null);
		} catch (err: any) {
			console.warn('[Media Intelligence] Failed to load analysis data:', err.message);
		} finally {
			this.isLoadingScenes = false;
		}
	}

	async performIntelligenceSearch(query: string) {
		if (!query || !query.trim() || !this.backendProjectId) {
			this.sceneSearchResults = [];
			this.transcriptSearchResults = [];
			return;
		}

		this.isSearchingIntelligence = true;
		try {
			const [footageResp, transcriptResp] = await Promise.all([
				searchFootage(this.backendProjectId, query.trim(), 15, 0.0, 'all').catch(() => ({ results: [], audio_intelligence: null })),
				searchTranscript(this.backendProjectId, query.trim(), 20).catch(() => ({ results: [] }))
			]);

			this.sceneSearchResults = footageResp.results || [];
			if (footageResp.audio_intelligence) {
				this.audioIntelligence = footageResp.audio_intelligence;
			}
			this.transcriptSearchResults = transcriptResp.results || [];
		} catch (err: any) {
			console.warn('[Media Intelligence] Search failed:', err.message);
		} finally {
			this.isSearchingIntelligence = false;
		}
	}

	seekToSourceTimestamp(seconds: number) {
		const targetSec = Math.max(0, Math.min(seconds, this.duration || 9999));
		this.currentTime = targetSec;
		// Sync HTML5 video preview element if available
		const videoEl = document.querySelector('video') as HTMLVideoElement | null;
		if (videoEl) {
			videoEl.currentTime = targetSec;
		}
	}

	// Phase 2F: Workflows Methods
	openWorkflowsModal(tab: 'shorts' | 'silence' | 'hooks' | 'broll' | 'export' = 'shorts') {
		this.activeWorkflowTab = tab;
		this.isWorkflowsModalOpen = true;
		this.workflowError = null;
		if (!this.backendProjectId) {
			this.initOrConnectBackendProject();
		}
	}

	closeWorkflowsModal() {
		this.isWorkflowsModalOpen = false;
	}

	async runShortsGeneration(
		targetDuration: 15 | 30 | 45 | 60 | number = 30,
		count = 3,
		aspectRatio: '9:16' | '1:1' | '16:9' = '9:16',
		includeCaptions = true,
		captionStyle = 'bold_yellow',
		customMinDuration?: number,
		customMaxDuration?: number
	) {
		if (!this.backendProjectId) {
			await this.initOrConnectBackendProject();
		}
		if (!this.backendProjectId) return;

		this.isGeneratingShorts = true;
		this.workflowError = null;
		try {
			const res = await generateWorkflowShorts(this.backendProjectId, {
				target_duration: targetDuration,
				count,
				aspect_ratio: aspectRatio,
				include_captions: includeCaptions,
				caption_style: captionStyle,
				custom_min_duration: customMinDuration,
				custom_max_duration: customMaxDuration
			});
			this.generatedShorts = res.shorts || [];
		} catch (err: any) {
			this.workflowError = err.message || 'Failed to generate shorts.';
		} finally {
			this.isGeneratingShorts = false;
		}
	}

	async materializeShortAsSequence(
		candidateId: string,
		sequenceName: string,
		aspectRatio: '9:16' | '1:1' | '16:9' = '9:16',
		createAsNewProject = true,
		captionStyle = 'bold_yellow',
		adjustedStartSeconds?: number,
		adjustedEndSeconds?: number,
		customHookTitle?: string
	) {
		if (!this.backendProjectId) return;
		try {
			const res = await materializeWorkflowShort(this.backendProjectId, {
				candidate_id: candidateId,
				sequence_name: sequenceName,
				aspect_ratio: aspectRatio,
				include_captions: true,
				caption_style: captionStyle,
				create_as_new_project: createAsNewProject,
				adjusted_start_seconds: adjustedStartSeconds,
				adjusted_end_seconds: adjustedEndSeconds,
				custom_hook_title: customHookTitle
			});
			if (res && res.snapshot) {
				if (createAsNewProject && res.project_id && res.project_id !== this.backendProjectId) {
					// Load the newly spawned independent Short project
					await this.loadBackendProject(res.project_id);
				} else {
					const fallbackUrl = this.currentClip?.url || '';
					const converted = backendSnapshotToFrontend(res.snapshot, fallbackUrl);
					this.tracks = converted.tracks;
					this.timelineClips = converted.clips;
					this.duration = converted.duration;
					this.backendVersionNumber = res.version_number;
					this.syncStatus = 'synced';
				}
				this.closeWorkflowsModal();
			}
		} catch (err: any) {
			this.workflowError = err.message || 'Failed to materialize sequence.';
		}
	}

	async runSilenceDetection(thresholdSeconds = 0.6, paddingMs = 120) {
		if (!this.backendProjectId) {
			await this.initOrConnectBackendProject();
		}
		if (!this.backendProjectId) return;

		this.isDetectingSilence = true;
		this.workflowError = null;
		try {
			const res = await detectWorkflowSilence(this.backendProjectId, thresholdSeconds, paddingMs);
			this.silenceDetectionResult = res;
		} catch (err: any) {
			this.workflowError = err.message || 'Failed to detect silence.';
		} finally {
			this.isDetectingSilence = false;
		}
	}

	async runHookEvaluation(windowSeconds = 20.0) {
		if (!this.backendProjectId) {
			await this.initOrConnectBackendProject();
		}
		if (!this.backendProjectId) return;

		this.isEvaluatingHooks = true;
		this.workflowError = null;
		try {
			const res = await evaluateWorkflowHooks(this.backendProjectId, windowSeconds);
			this.hookEvaluationResult = res;
		} catch (err: any) {
			this.workflowError = err.message || 'Failed to evaluate hooks.';
		} finally {
			this.isEvaluatingHooks = false;
		}
	}

	async runBRollSuggestion(options: {
		maxSuggestions?: number;
		minDuration?: number;
		maxDuration?: number;
		rangeStart?: number;
		rangeEnd?: number;
		topicFilter?: string;
		includeUserLibrary?: boolean;
	} = {}) {
		if (!this.backendProjectId) {
			await this.initOrConnectBackendProject();
		}
		if (!this.backendProjectId) return;

		this.isFindingBRoll = true;
		this.workflowError = null;
		try {
			const res = await suggestWorkflowBRoll(this.backendProjectId, {
				maxSuggestions: options.maxSuggestions ?? 6,
				minCutawayDuration: options.minDuration ?? 2.0,
				maxCutawayDuration: options.maxDuration ?? 5.0,
				targetTimelineRangeStart: options.rangeStart,
				targetTimelineRangeEnd: options.rangeEnd,
				dialogueTopicFilter: options.topicFilter,
				includeUserLibrary: options.includeUserLibrary ?? true
			});
			this.brollSuggestions = res.suggestions || [];
		} catch (err: any) {
			this.workflowError = err.message || 'Failed to find B-roll suggestions.';
		} finally {
			this.isFindingBRoll = false;
		}
	}

	async runCoverageAnalysis(thresholdSeconds = 7.5) {
		if (!this.backendProjectId) {
			await this.initOrConnectBackendProject();
		}
		if (!this.backendProjectId) return;

		this.isAnalyzingCoverage = true;
		this.workflowError = null;
		try {
			const report = await analyzeBRollCoverage(this.backendProjectId, {
				maxTalkingHeadThresholdSeconds: thresholdSeconds,
				includeUserLibrary: true
			});
			this.coverageReport = report;
		} catch (err: any) {
			this.workflowError = err.message || 'Failed to analyze B-roll coverage.';
		} finally {
			this.isAnalyzingCoverage = false;
		}
	}

	async applyAllCoverageGaps() {
		if (!this.backendProjectId || !this.coverageReport || !this.coverageReport.gaps.length) return;
		const validItems = this.coverageReport.gaps
			.filter((g) => g.recommended_suggestion)
			.map((g) => {
				const s = g.recommended_suggestion!;
				return {
					suggestion_id: s.suggestion_id,
					scene_id: s.scene_id,
					source_asset_id: s.source_asset_id,
					target_timeline_start_seconds: s.target_timeline_start_seconds,
					duration_seconds: s.target_duration_seconds,
					source_start_seconds: s.source_start_seconds,
					source_end_seconds: s.source_end_seconds,
					track_id: 'V2',
					pan_x: 0,
					pan_y: 0,
					scale: 1.0,
					opacity: 1.0
				};
			});

		if (!validItems.length) return;
		this.isBatchApplyingBRoll = true;
		try {
			await batchApplyBRoll(this.backendProjectId, validItems);
			await this.loadBackendProject(this.backendProjectId);
			await this.runCoverageAnalysis();
		} catch (err: any) {
			this.workflowError = err.message || 'Failed to apply B-roll gaps.';
		} finally {
			this.isBatchApplyingBRoll = false;
		}
	}

	async applyBRollItem(item: BackendBRollSuggestionItem) {
		if (!this.backendProjectId) return;
		try {
			const plan = await applyWorkflowBRoll(this.backendProjectId, {
				suggestion_id: item.suggestion_id,
				scene_id: item.scene_id,
				source_asset_id: item.source_asset_id,
				target_timeline_start_seconds: item.target_timeline_start_seconds,
				duration_seconds: item.target_duration_seconds,
				source_start_seconds: item.source_start_seconds,
				source_end_seconds: item.source_end_seconds,
				track_id: 'V2'
			});
			if (plan) {
				this.activeEditPlan = plan;
				this.closeWorkflowsModal();
				this.openAiPanel();
			}
		} catch (err: any) {
			this.workflowError = err.message || 'Failed to apply B-roll plan.';
		}
	}

	async triggerWorkflowExport(
		preset: '9:16_vertical' | '1:1_square' | '16:9_landscape' = '9:16_vertical',
		quality: 'preview' | 'final_master' = 'final_master',
		burnCaptions = true
	) {
		if (!this.backendProjectId) {
			await this.initOrConnectBackendProject();
		}
		if (!this.backendProjectId) return;

		this.isExportingWorkflow = true;
		this.workflowError = null;
		try {
			const res = await exportWorkflowTimeline(this.backendProjectId, {
				preset,
				quality,
				burn_captions: burnCaptions,
				caption_style: 'bold_yellow',
				fps: 30
			});
			this.activeExportJob = res;
		} catch (err: any) {
			this.workflowError = err.message || 'Failed to start export.';
		} finally {
			this.isExportingWorkflow = false;
		}
	}

	// Phase 2J.5: Finishing Assistant Actions
	openFinishingModal(tab: 'audio' | 'dialogue' | 'ducking' | 'captions' | 'qa' = 'audio') {
		this.finishingActiveTab = tab;
		this.isFinishingModalOpen = true;
		if (tab === 'audio' && !this.audioHealthReport) {
			this.runAudioDiagnosis();
		} else if (tab === 'captions' && !this.captionValidationReport) {
			this.validateCaptions();
		} else if (tab === 'qa' && !this.exportQaReport) {
			this.runExportQaCheck();
		}
	}

	closeFinishingModal() {
		this.isFinishingModalOpen = false;
	}

	async runAudioDiagnosis(platform: string = 'youtube') {
		if (!this.backendProjectId) return;
		this.isDiagnosingAudio = true;
		this.workflowError = null;
		try {
			this.audioHealthReport = await diagnoseProjectAudio(this.backendProjectId, platform);
		} catch (err: any) {
			this.workflowError = err.message || 'Audio diagnosis failed.';
		} finally {
			this.isDiagnosingAudio = false;
		}
	}

	async applyDialogueEnhancement(config?: BackendDialogueEnhanceRequest) {
		if (!this.backendProjectId) return;
		this.isEnhancingDialogue = true;
		this.workflowError = null;
		try {
			this.dialogueEnhancementResult = await enhanceProjectDialogue(this.backendProjectId, config || {});
			await this.runAudioDiagnosis();
		} catch (err: any) {
			this.workflowError = err.message || 'Dialogue enhancement failed.';
		} finally {
			this.isEnhancingDialogue = false;
		}
	}

	async applyMusicDucking(config?: BackendMusicDuckingRequest) {
		if (!this.backendProjectId) return;
		this.isCalculatingDucking = true;
		this.workflowError = null;
		try {
			this.musicDuckingResult = await calculateMusicDucking(this.backendProjectId, config || {});
		} catch (err: any) {
			this.workflowError = err.message || 'Music ducking calculation failed.';
		} finally {
			this.isCalculatingDucking = false;
		}
	}

	async validateCaptions(preset: string = 'word-highlight') {
		if (!this.backendProjectId) return;
		this.isValidatingCaptions = true;
		this.workflowError = null;
		try {
			this.captionValidationReport = await refineAndValidateCaptions(this.backendProjectId, { preset });
		} catch (err: any) {
			this.workflowError = err.message || 'Caption validation failed.';
		} finally {
			this.isValidatingCaptions = false;
		}
	}

	async autoFixCaptions() {
		if (!this.backendProjectId) return;
		this.isAutoFixingCaptions = true;
		this.workflowError = null;
		try {
			await autoFixProjectCaptions(this.backendProjectId, 0.75);
			await this.validateCaptions();
		} catch (err: any) {
			this.workflowError = err.message || 'Auto-fixing captions failed.';
		} finally {
			this.isAutoFixingCaptions = false;
		}
	}

	async runExportQaCheck(platform: string = 'youtube') {
		if (!this.backendProjectId) return;
		this.isCheckingExportQa = true;
		this.workflowError = null;
		try {
			this.exportQaReport = await runFinishingQACheck(this.backendProjectId, {
				target_platform: platform,
				expected_resolution: this.exportSettings.resolution || '1080x1920',
				expected_aspect_ratio: this.framing.aspectRatio || '9:16',
				expected_fps: this.exportSettings.fps || 30
			});
		} catch (err: any) {
			this.workflowError = err.message || 'Export QA audit failed.';
		} finally {
			this.isCheckingExportQa = false;
		}
	}

	// Clean up tracked object URLs to prevent browser memory leaks
	cleanupMedia() {
		this.disconnectWebSocket();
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
