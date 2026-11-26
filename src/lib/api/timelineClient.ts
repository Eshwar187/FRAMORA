/**
 * FRAMORA Canonical Timeline, Projects & Background Jobs API Client.
 * Connects the SvelteKit frontend to Phase 2A and Phase 2B FastAPI endpoints.
 */

import type {
	TimelineClip,
	TimelineTrack,
	TimelineTrackId,
	CaptionWord,
	CaptionSegment,
	VideoClip
} from '$lib/types/editor';
import { auth } from '$lib/stores/authStore.svelte';
import { API_BASE_URL, WS_BASE_URL } from '$lib/config/api';

export { API_BASE_URL, WS_BASE_URL };

// ============================================================================
// Types mirroring Backend Schemas (Phase 2A & 2B)
// ============================================================================

export interface BackendTransform {
	pan_x: number;
	pan_y: number;
	scale: number;
	rotation_deg: number;
	opacity: number;
	blend_mode: string;
}

export interface BackendClip {
	id: string;
	track_id: string;
	asset_id?: string | null;
	name: string;
	timeline_start_frame: number;
	timeline_duration_frames: number;
	source_in_pts: number;
	source_out_pts: number;
	source_stream_timebase_num: number;
	source_stream_timebase_den: number;
	speed_rational_num: number;
	speed_rational_den: number;
	transform?: BackendTransform;
	volume_db: number;
	fade_in_frames?: number;
	fade_out_frames?: number;
	style_payload?: Record<string, any> | null;
}

export interface BackendTrack {
	id: string;
	track_identifier: string; // 'V1', 'V2', 'A1', 'A2', 'CC1', 'G1'
	track_type: 'exclusive_video' | 'overlay_video' | 'audio' | 'caption' | 'graphics';
	z_index: number;
	is_muted: boolean;
	is_locked: boolean;
	volume_db: number;
	pan: number;
	clips: BackendClip[];
}

export interface BackendSequenceSnapshot {
	id: string;
	project_id: string;
	version_number: number;
	name: string;
	fps_numerator: number;
	fps_denominator: number;
	width: number;
	height: number;
	sample_rate: number;
	duration_frames: number;
	tracks: BackendTrack[];
}

export interface BackendProject {
	id: string;
	title: string;
	current_version_number: number;
	created_at: string;
	updated_at: string;
	sequence?: BackendSequenceSnapshot | null;
}

export interface BackendProjectVersionSummary {
	id: string;
	project_id: string;
	version_number: number;
	parent_version_id?: string | null;
	created_by: string;
	change_summary: string;
	created_at: string;
}

export interface BackendTimelineOperation {
	operation_id: string;
	type:
		| 'split_clip'
		| 'trim_clip'
		| 'move_clip'
		| 'delete_clip'
		| 'insert_clip'
		| 'set_transform'
		| 'set_audio_volume'
		| 'ripple_trim';
	target_entity_id: string;
	parameters: Record<string, any>;
	inverse_parameters: Record<string, any>;
	origin?: 'user' | 'ai_orchestrator';
}

export interface BackendOperationBatchRequest {
	client_mutation_id: string;
	base_version: number;
	operations: BackendTimelineOperation[];
}

export interface BackendOperationBatchResponse {
	status: 'applied' | 'rebased' | 'conflict';
	applied_version: number;
	operations_count: number;
	applied_at: string;
	sequence_snapshot?: BackendSequenceSnapshot | null;
	conflict_reason?: string | null;
}

export interface BackendVersionRestoreResponse {
	status: string;
	restored_from_version: number;
	new_version_number: number;
	new_version_id: string;
	sequence: BackendSequenceSnapshot;
}

export interface BackendMediaAsset {
	id: string;
	project_id: string;
	original_filename: string;
	content_sha256: string;
	file_size_bytes: number;
	duration_seconds: number;
	width: number;
	height: number;
	fps_num: number;
	fps_den: number;
	indexing_status: string;
	created_at: string;
	representations: Array<{
		representation_type: string;
		storage_uri: string;
		file_size_bytes: number;
		checksum_sha256: string;
		width?: number;
		height?: number;
		codec?: string;
		is_ready: boolean;
	}>;
}

export interface BackendMediaProcessingJob {
	id: string;
	project_id: string;
	asset_id: string;
	job_type: string;
	status: 'queued' | 'running' | 'completed' | 'failed' | 'retrying' | 'cancelled';
	progress_percent: number;
	current_stage: string;
	celery_task_id?: string | null;
	error_message?: string | null;
	retry_count: number;
	max_retries: number;
	logs?: Array<{
		timestamp: string;
		stage: string;
		message: string;
		level: string;
	}> | null;
	result?: Record<string, any> | null;
	created_at: string;
	updated_at: string;
	completed_at?: string | null;
}

export interface BackendJobSubmitResponse {
	job_id: string;
	project_id: string;
	asset_id: string;
	status: string;
	message: string;
}

// ============================================================================
// Unit Conversion Helpers (Seconds <-> Canonical Frames / PTS)
// ============================================================================

export function secondsToFrames(seconds: number, fpsNum = 30, fpsDen = 1): number {
	return Math.max(0, Math.round((seconds * fpsNum) / fpsDen));
}

export function framesToSeconds(frames: number, fpsNum = 30, fpsDen = 1): number {
	return (frames * fpsDen) / fpsNum;
}

export function secondsToPts(seconds: number, timebaseDen = 90000, timebaseNum = 1): number {
	return Math.max(0, Math.round((seconds * timebaseDen) / timebaseNum));
}

export function ptsToSeconds(pts: number, timebaseDen = 90000, timebaseNum = 1): number {
	return (pts * timebaseNum) / timebaseDen;
}

// ============================================================================
// Snapshot Mapping Helpers
// ============================================================================

export function backendTrackIdentifierToId(trackIdent: string): TimelineTrackId {
	const lower = trackIdent.toLowerCase();
	if (lower === 'v1' || lower === 'v2') return 'v1';
	if (lower === 'a1' || lower === 'a2') return 'a1';
	if (lower === 'cc1' || lower === 'cc') return 'cc';
	return (lower as TimelineTrackId) || 'v1';
}

/**
 * Maps a backend SequenceSnapshot to frontend TimelineTrack[] and TimelineClip[].
 */
export function backendSnapshotToFrontend(
	snapshot: BackendSequenceSnapshot,
	fallbackUrl?: string
): {
	tracks: TimelineTrack[];
	clips: TimelineClip[];
	duration: number;
	fps: number;
} {
	const fps = snapshot.fps_numerator / (snapshot.fps_denominator || 1);
	const durationSeconds = framesToSeconds(
		snapshot.duration_frames,
		snapshot.fps_numerator,
		snapshot.fps_denominator
	);

	const frontendTracks: TimelineTrack[] = [];
	const frontendClips: TimelineClip[] = [];

	for (const bt of snapshot.tracks) {
		const trackId = backendTrackIdentifierToId(bt.track_identifier);
		const trackType =
			bt.track_type === 'audio'
				? 'audio'
				: bt.track_type === 'caption'
					? 'caption'
					: 'video';

		// Deduplicate tracks by frontend ID if needed
		if (!frontendTracks.some((t) => t.id === trackId)) {
			frontendTracks.push({
				id: trackId,
				name: `${bt.track_identifier} ${trackType.toUpperCase()}`,
				type: trackType,
				isLocked: bt.is_locked,
				isMuted: bt.is_muted
			});
		}

		for (const bc of bt.clips) {
			const startSec = framesToSeconds(
				bc.timeline_start_frame,
				snapshot.fps_numerator,
				snapshot.fps_denominator
			);
			const durSec = framesToSeconds(
				bc.timeline_duration_frames,
				snapshot.fps_numerator,
				snapshot.fps_denominator
			);
			const endSec = startSec + durSec;

			const sourceInSec = ptsToSeconds(
				bc.source_in_pts,
				bc.source_stream_timebase_den,
				bc.source_stream_timebase_num
			);
			const sourceOutSec = ptsToSeconds(
				bc.source_out_pts,
				bc.source_stream_timebase_den,
				bc.source_stream_timebase_num
			);

			const style = bc.style_payload || {};
			const captionText = style.caption_text || (trackType === 'caption' ? bc.name : undefined);
			const words: CaptionWord[] | undefined = Array.isArray(style.words) ? style.words : undefined;

			// Waveform extraction if present in style_payload
			const waveform: number[] | undefined = Array.isArray(style.waveform) ? style.waveform : undefined;

			frontendClips.push({
				id: bc.id,
				trackId,
				name: bc.name,
				type: trackType,
				timelineStart: Number(startSec.toFixed(3)),
				timelineEnd: Number(endSec.toFixed(3)),
				sourceStart: Number(sourceInSec.toFixed(3)),
				sourceEnd: Number(sourceOutSec.toFixed(3)),
				sourceDuration: Number(Math.max(sourceOutSec, durSec).toFixed(3)),
				sourceUrl: style.source_url || fallbackUrl,
				captionText,
				words,
				waveform,
				waveformState: waveform && waveform.length > 0 ? 'ready' : 'idle'
			});
		}
	}

	// Ensure default standard tracks exist
	if (!frontendTracks.some((t) => t.id === 'v1')) {
		frontendTracks.unshift({ id: 'v1', name: 'V1 VIDEO', type: 'video', isLocked: false, isMuted: false });
	}
	if (!frontendTracks.some((t) => t.id === 'a1')) {
		frontendTracks.push({ id: 'a1', name: 'A1 AUDIO', type: 'audio', isLocked: false, isMuted: false });
	}
	if (!frontendTracks.some((t) => t.id === 'cc')) {
		frontendTracks.push({ id: 'cc', name: 'CC KINETIC', type: 'caption', isLocked: false, isMuted: false });
	}

	return {
		tracks: frontendTracks,
		clips: frontendClips,
		duration: durationSeconds,
		fps
	};
}

/**
 * Converts frontend timeline state into a full BackendSequenceSnapshot.
 */
export function frontendToBackendSnapshot(
	projectId: string,
	sequenceId: string,
	versionNumber: number,
	clips: TimelineClip[],
	tracks: TimelineTrack[],
	fpsNum = 30,
	fpsDen = 1,
	width = 1080,
	height = 1920
): BackendSequenceSnapshot {
	let maxEndFrame = 0;

	// Map tracks
	const backendTracks: BackendTrack[] = tracks.map((t, idx) => {
		const trackIdent = t.id.toUpperCase();
		const trackType =
			t.type === 'audio'
				? 'audio'
				: t.type === 'caption'
					? 'caption'
					: 'exclusive_video';

		const trackClips = clips
			.filter((c) => c.trackId === t.id)
			.map((c) => {
				const startFrame = secondsToFrames(c.timelineStart, fpsNum, fpsDen);
				const durFrames = Math.max(1, secondsToFrames(c.timelineEnd - c.timelineStart, fpsNum, fpsDen));
				const endFrame = startFrame + durFrames;
				if (endFrame > maxEndFrame) {
					maxEndFrame = endFrame;
				}

				const tbDen = t.type === 'audio' ? 48000 : 90000;
				const srcInPts = secondsToPts(c.sourceStart, tbDen, 1);
				const srcOutPts = secondsToPts(c.sourceEnd, tbDen, 1);

				return {
					id: c.id,
					track_id: t.id,
					asset_id: null,
					name: c.name,
					timeline_start_frame: startFrame,
					timeline_duration_frames: durFrames,
					source_in_pts: srcInPts,
					source_out_pts: srcOutPts,
					source_stream_timebase_num: 1,
					source_stream_timebase_den: tbDen,
					speed_rational_num: 1,
					speed_rational_den: 1,
					volume_db: 0.0,
					style_payload: {
						caption_text: c.captionText,
						words: c.words,
						waveform: c.waveform,
						source_url: c.sourceUrl
					}
				};
			});

		return {
			id: `track-${t.id}`,
			track_identifier: trackIdent,
			track_type: trackType,
			z_index: idx,
			is_muted: t.isMuted,
			is_locked: t.isLocked,
			volume_db: 0.0,
			pan: 0.0,
			clips: trackClips
		};
	});

	return {
		id: sequenceId,
		project_id: projectId,
		version_number: versionNumber,
		name: 'Master Sequence',
		fps_numerator: fpsNum,
		fps_denominator: fpsDen,
		width,
		height,
		sample_rate: 48000,
		duration_frames: maxEndFrame,
		tracks: backendTracks
	};
}

// ============================================================================
// REST API Functions
// ============================================================================

export class AuthSessionError extends Error {
	constructor(message = 'Session expired. Please sign in again.') {
		super(message);
		this.name = 'AuthSessionError';
	}
}

export async function getAuthHeaders(): Promise<Record<string, string>> {
	const headers: Record<string, string> = {
		'Content-Type': 'application/json'
	};
	try {
		const token = await auth.getValidAccessToken();
		if (token) {
			headers['Authorization'] = `Bearer ${token}`;
		}
	} catch {
		// Proceed without header if token unavailable
	}
	return headers;
}

/**
 * Performs an authenticated fetch against the backend API.
 * Attaches the Bearer token from authStore, and on HTTP 401 performs a single
 * deduplicated token refresh + 1 retry before throwing AuthSessionError.
 */
export async function authorizedFetch(url: string, options: RequestInit = {}): Promise<Response> {
	const isFormData = typeof FormData !== 'undefined' && options.body instanceof FormData;
	const buildHeaders = (token: string | null): Record<string, string> => {
		const base: Record<string, string> = {};
		if (options.headers) {
			const h = new Headers(options.headers);
			h.forEach((v, k) => {
				base[k] = v;
			});
		}
		if (!isFormData && !base['Content-Type'] && !base['content-type']) {
			base['Content-Type'] = 'application/json';
		}
		if (token) {
			base['Authorization'] = `Bearer ${token}`;
		}
		return base;
	};

	const token = await auth.getValidAccessToken().catch(() => null);
	let resp = await fetch(url, { ...options, headers: buildHeaders(token) });

	if (resp.status === 401) {
		const refreshed = await auth.forceRefreshAccessToken().catch(() => null);
		if (refreshed) {
			resp = await fetch(url, { ...options, headers: buildHeaders(refreshed) });
		}
		if (resp.status === 401) {
			throw new AuthSessionError('Session expired or unauthorized. Please sign in again.');
		}
	}

	return resp;
}

export async function fetchProjects(params?: {
	search?: string;
	sort_by?: string;
	sort_dir?: string;
}): Promise<BackendProject[]> {
	const url = new URL(`${API_BASE_URL}/api/v2/projects`);
	if (params?.search) url.searchParams.set('search', params.search);
	if (params?.sort_by) url.searchParams.set('sort_by', params.sort_by);
	if (params?.sort_dir) url.searchParams.set('sort_dir', params.sort_dir);

	const resp = await authorizedFetch(url.toString());
	if (!resp.ok) {
		throw new Error(`Failed to list projects: ${resp.statusText}`);
	}
	return resp.json();
}

export async function createProject(
	title: string,
	fpsNumerator = 30,
	fpsDenominator = 1,
	width = 1080,
	height = 1920
): Promise<BackendProject> {
	const resp = await authorizedFetch(`${API_BASE_URL}/api/v2/projects`, {
		method: 'POST',
		body: JSON.stringify({
			title,
			fps_numerator: fpsNumerator,
			fps_denominator: fpsDenominator,
			width,
			height
		})
	});
	if (!resp.ok) {
		throw new Error(`Failed to create project: ${resp.statusText}`);
	}
	return resp.json();
}

export async function fetchProject(projectId: string): Promise<BackendProject> {
	const resp = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}`);
	if (!resp.ok) {
		throw new Error(`Project ${projectId} not found: ${resp.statusText}`);
	}
	return resp.json();
}

export async function renameProject(projectId: string, title: string): Promise<BackendProject> {
	const resp = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}`, {
		method: 'PATCH',
		body: JSON.stringify({ title })
	});
	if (!resp.ok) {
		throw new Error(`Failed to rename project: ${resp.statusText}`);
	}
	return resp.json();
}

export async function duplicateProject(projectId: string): Promise<BackendProject> {
	const resp = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}/duplicate`, {
		method: 'POST'
	});
	if (!resp.ok) {
		throw new Error(`Failed to duplicate project: ${resp.statusText}`);
	}
	return resp.json();
}

export async function deleteProject(projectId: string): Promise<{ status: string; project_id: string }> {
	const resp = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}`, {
		method: 'DELETE'
	});
	if (!resp.ok) {
		throw new Error(`Failed to delete project: ${resp.statusText}`);
	}
	return resp.json();
}

export async function fetchTimeline(projectId: string): Promise<BackendSequenceSnapshot> {
	const resp = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}/timeline`);
	if (!resp.ok) {
		throw new Error(`Failed to fetch timeline for project ${projectId}: ${resp.statusText}`);
	}
	return resp.json();
}

export async function saveTimeline(
	projectId: string,
	snapshot: BackendSequenceSnapshot,
	changeSummary = 'User saved timeline changes'
): Promise<BackendProject> {
	const resp = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}/timeline/save`, {
		method: 'POST',
		body: JSON.stringify({
			snapshot,
			change_summary: changeSummary,
			created_by: 'user'
		})
	});
	if (!resp.ok) {
		const errData = await resp.json().catch(() => ({}));
		throw new Error(errData.detail || `Failed to save timeline: ${resp.statusText}`);
	}
	return resp.json();
}

export async function applyOperations(
	projectId: string,
	request: BackendOperationBatchRequest
): Promise<BackendOperationBatchResponse> {
	const resp = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}/timeline/operations`, {
		method: 'POST',
		body: JSON.stringify(request)
	});

	if (resp.status === 409) {
		const err = await resp.json().catch(() => ({}));
		return {
			status: 'conflict',
			applied_version: request.base_version,
			operations_count: 0,
			applied_at: new Date().toISOString(),
			conflict_reason: err.detail || 'Version conflict: timeline has changed on the server.'
		};
	}

	if (!resp.ok) {
		const errData = await resp.json().catch(() => ({}));
		throw new Error(errData.detail || `Operation batch rejected: ${resp.statusText}`);
	}
	return resp.json();
}

export async function fetchVersions(projectId: string): Promise<BackendProjectVersionSummary[]> {
	const resp = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}/versions`);
	if (!resp.ok) {
		throw new Error(`Failed to fetch versions: ${resp.statusText}`);
	}
	return resp.json();
}

export async function restoreVersion(
	projectId: string,
	versionNumber: number
): Promise<BackendVersionRestoreResponse> {
	const resp = await authorizedFetch(
		`${API_BASE_URL}/api/v2/projects/${projectId}/versions/${versionNumber}/restore`,
		{ method: 'POST' }
	);
	if (!resp.ok) {
		const err = await resp.json().catch(() => ({}));
		throw new Error(err.detail || `Failed to restore version ${versionNumber}: ${resp.statusText}`);
	}
	return resp.json();
}

export async function fetchProjectAssets(projectId: string): Promise<BackendMediaAsset[]> {
	const resp = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}/assets`);
	if (!resp.ok) {
		throw new Error(`Failed to fetch media assets: ${resp.statusText}`);
	}
	return resp.json();
}

export async function uploadProjectAsset(
	projectId: string,
	file: File
): Promise<BackendJobSubmitResponse> {
	const formData = new FormData();
	formData.append('file', file);

	const resp = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}/assets/upload`, {
		method: 'POST',
		body: formData
	});

	if (!resp.ok) {
		const err = await resp.json().catch(() => ({}));
		throw new Error(err.detail || `Failed to upload media asset: ${resp.statusText}`);
	}
	return resp.json();
}

export async function fetchJob(projectId: string, jobId: string): Promise<BackendMediaProcessingJob> {
	const resp = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}/jobs/${jobId}`);
	if (!resp.ok) {
		throw new Error(`Failed to fetch job ${jobId}: ${resp.statusText}`);
	}
	return resp.json();
}

export async function cancelJob(
	projectId: string,
	jobId: string
): Promise<{ status: string; job_id: string }> {
	const resp = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}/jobs/${jobId}/cancel`, {
		method: 'POST'
	});
	if (!resp.ok) {
		const err = await resp.json().catch(() => ({}));
		throw new Error(err.detail || `Failed to cancel job: ${resp.statusText}`);
	}
	return resp.json();
}

export async function retryJob(
	projectId: string,
	jobId: string
): Promise<{ status: string; job_id: string; task_id?: string }> {
	const resp = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}/jobs/${jobId}/retry`, {
		method: 'POST'
	});
	if (!resp.ok) {
		const err = await resp.json().catch(() => ({}));
		throw new Error(err.detail || `Failed to retry job: ${resp.statusText}`);
	}
	return resp.json();
}

// ============================================================================
// Real-Time Project WebSocket Client (Phase 2B Integration)
// ============================================================================

export interface ProjectWebSocketCallbacks {
	onConnected?: () => void;
	onJobProgress?: (event: {
		job_id: string;
		stage: string;
		progress: number;
		logs?: any[];
	}) => void;
	onJobCompleted?: (event: { job_id: string; asset_id?: string; result?: any }) => void;
	onJobFailed?: (event: { job_id: string; error?: string }) => void;
	onDisconnected?: () => void;
	onError?: (error: any) => void;
}

export class ProjectWebSocketClient {
	private ws: WebSocket | null = null;
	private heartbeatTimer: any = null;
	private reconnectTimer: any = null;
	private shouldReconnect = true;
	private reconnectAttempts = 0;
	private readonly maxReconnectAttempts = 3;
	private authRetried = false;

	constructor(
		public projectId: string,
		private callbacks: ProjectWebSocketCallbacks
	) {}

	async connect() {
		if (typeof window === 'undefined') return;
		this.shouldReconnect = true;

		const token = await auth.getValidAccessToken().catch(() => null);
		if (!token) {
			// Do not open an unauthenticated WebSocket that will fail with 4001;
			// editor continues cleanly via authenticated HTTP operations.
			this.shouldReconnect = false;
			return;
		}

		try {
			// Never place access tokens in query strings; authenticate via first message.
			const wsUrl = `${WS_BASE_URL}/ws/projects/${this.projectId}`;
			this.ws = new WebSocket(wsUrl);

			this.ws.onopen = () => {
				this.ws?.send(JSON.stringify({ type: 'auth', token }));
			};

			this.ws.onmessage = (event) => {
				try {
					if (event.data === 'pong') return;
					const data = JSON.parse(event.data);

					if (data.type === 'connection_established') {
						this.reconnectAttempts = 0;
						this.authRetried = false;
						this.callbacks.onConnected?.();
						this.startHeartbeat();
					} else if (data.type === 'job_progress') {
						this.callbacks.onJobProgress?.(data);
					} else if (data.type === 'job_completed') {
						this.callbacks.onJobCompleted?.(data);
					} else if (data.type === 'job_failed') {
						this.callbacks.onJobFailed?.(data);
					}
				} catch {
					// Ignore non-json heartbeats
				}
			};

			this.ws.onerror = (err) => {
				this.callbacks.onError?.(err);
			};

			this.ws.onclose = async (event) => {
				this.stopHeartbeat();
				this.callbacks.onDisconnected?.();

				if (!this.shouldReconnect) return;

				if (event.code === 4001) {
					// Unauthorized / expired token: attempt at most one token refresh, never loop.
					if (this.authRetried) {
						this.shouldReconnect = false;
						return;
					}
					this.authRetried = true;
					const refreshed = await auth.forceRefreshAccessToken().catch(() => null);
					if (!refreshed) {
						this.shouldReconnect = false;
						return;
					}
					this.reconnectTimer = setTimeout(() => this.connect(), 500);
					return;
				}

				if (this.reconnectAttempts < this.maxReconnectAttempts) {
					const delay = Math.min(10000, 1500 * Math.pow(2, this.reconnectAttempts));
					this.reconnectAttempts++;
					this.reconnectTimer = setTimeout(() => this.connect(), delay);
				}
			};
		} catch (err) {
			this.callbacks.onError?.(err);
		}
	}

	disconnect() {
		this.shouldReconnect = false;
		this.stopHeartbeat();
		if (this.reconnectTimer) {
			clearTimeout(this.reconnectTimer);
			this.reconnectTimer = null;
		}
		if (this.ws) {
			this.ws.close();
			this.ws = null;
		}
	}

	private startHeartbeat() {
		this.stopHeartbeat();
		this.heartbeatTimer = setInterval(() => {
			if (this.ws && this.ws.readyState === WebSocket.OPEN) {
				this.ws.send('ping');
			}
		}, 15000);
	}

	private stopHeartbeat() {
		if (this.heartbeatTimer) {
			clearInterval(this.heartbeatTimer);
			this.heartbeatTimer = null;
		}
	}
}

// ============================================================================
// Phase 2D: AI Edit Planner Interfaces & API
// ============================================================================

export interface BackendEditOperation {
	operation_id: string;
	type:
		| 'split_clip'
		| 'trim_clip'
		| 'move_clip'
		| 'delete_clip'
		| 'insert_clip'
		| 'set_transform'
		| 'set_audio_volume'
		| 'ripple_trim';
	target_entity_id: string;
	parameters: Record<string, any>;
	inverse_parameters?: Record<string, any>;
	description: string;
	affected_clip_ids: string[];
	affected_track_ids: string[];
	preconditions?: Record<string, any>;
	validation_result?: string;
	expected_timeline_effect?: string;
	source_media_id?: string | null;
	source_in_pts?: number | null;
	source_out_pts?: number | null;
}

export interface BackendBeforeAfterDetail {
	entity_id: string;
	entity_type: 'clip' | 'track' | 'sequence';
	name: string;
	before_summary: string;
	after_summary: string;
}

export interface BackendPlanPreview {
	summary: string;
	affected_clip_ids: string[];
	affected_track_ids: string[];
	initial_duration_frames: number;
	proposed_duration_frames: number;
	initial_duration_seconds: number;
	proposed_duration_seconds: number;
	net_duration_change_seconds: number;
	operations_count: number;
	before_after_descriptions: BackendBeforeAfterDetail[];
}

export interface BackendPlanValidationResult {
	is_valid: boolean;
	errors: string[];
	warnings: string[];
}

export interface BackendChatMessage {
	role: 'user' | 'assistant' | 'system';
	content: string;
	timestamp?: string;
	plan_id?: string | null;
}

export interface BackendEditPlan {
	plan_id: string;
	instruction: string;
	project_id: string;
	sequence_id: string;
	base_version: number;
	is_supported: boolean;
	intent_detected: string;
	explanation: string;
	operations: BackendEditOperation[];
	preview: BackendPlanPreview;
	validation: BackendPlanValidationResult;
	created_at: string;
	interpreted_goal?: string;
	source_media_references?: string[];
	track_targets?: string[];
	warnings?: string[];
	unsupported_actions?: string[];
	confidence_score?: number;
	evidence_summary?: string;
	conversation_turn?: number;
}

export interface BackendSupportedIntent {
	intent_id: string;
	title: string;
	description: string;
	examples: string[];
}

export interface BackendPlanExecutionResult {
	status: 'applied' | 'conflict' | 'rejected' | 'failed';
	applied_version?: number | null;
	operations_count: number;
	message: string;
	sequence_snapshot?: BackendSequenceSnapshot | null;
	conflict_reason?: string | null;
	plan_id?: string;
	pre_execution_version?: number;
}

export interface BackendPlanUndoResult {
	success: boolean;
	restored_version: number;
	plan_id: string;
	message: string;
}

/**
 * Fetches the supported AI natural-language editing capabilities and prompt suggestions.
 */
export async function fetchSupportedIntents(projectId: string): Promise<BackendSupportedIntent[]> {
	const res = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}/ai/supported-intents`);
	if (!res.ok) {
		throw new Error(`Failed to fetch supported AI intents: ${res.statusText}`);
	}
	return await res.json();
}

/**
 * Submits a natural language editing instruction to generate a validated, non-destructive EditPlan.
 */
export async function generateEditPlan(
	projectId: string,
	instruction: string,
	sequenceId?: string,
	conversationHistory?: BackendChatMessage[],
	modelProvider?: string
): Promise<BackendEditPlan> {
	const res = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}/ai/plan`, {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({
			project_id: projectId,
			instruction,
			sequence_id: sequenceId || null,
			conversation_history: conversationHistory || [],
			model_provider: modelProvider || 'deterministic'
		})
	});

	if (!res.ok) {
		const err = await res.json().catch(() => ({ detail: res.statusText }));
		throw new Error(err.detail || `Failed to generate AI edit plan: ${res.statusText}`);
	}
	return await res.json();
}

/**
 * Conversationally refines an existing EditPlan with feedback.
 */
export async function reviseEditPlan(
	projectId: string,
	planId: string,
	feedback: string,
	conversationHistory?: BackendChatMessage[]
): Promise<BackendEditPlan> {
	const res = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}/ai/plan/${planId}/revise`, {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({
			plan_id: planId,
			feedback,
			conversation_history: conversationHistory || []
		})
	});

	if (!res.ok) {
		const err = await res.json().catch(() => ({ detail: res.statusText }));
		throw new Error(err.detail || `Failed to revise AI edit plan: ${res.statusText}`);
	}
	return await res.json();
}

/**
 * Atomically applies an approved AI EditPlan to the persistent timeline.
 */
export async function applyEditPlan(
	projectId: string,
	planId: string,
	baseVersion: number,
	clientMutationId?: string
): Promise<BackendPlanExecutionResult> {
	const res = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}/ai/plan/${planId}/apply`, {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({
			plan_id: planId,
			base_version: baseVersion,
			client_mutation_id: clientMutationId || null
		})
	});

	if (res.status === 409) {
		const err = await res.json().catch(() => ({ detail: 'Version conflict' }));
		return {
			status: 'conflict',
			operations_count: 0,
			message: err.detail || 'Timeline was modified concurrently. Please review the updated timeline.',
			conflict_reason: err.detail
		};
	}

	if (!res.ok) {
		const err = await res.json().catch(() => ({ detail: res.statusText }));
		throw new Error(err.detail || `Failed to apply AI edit plan: ${res.statusText}`);
	}
	return await res.json();
}

/**
 * Undoes an applied AI EditPlan by reverting to the pre-execution version checkpoint.
 */
export async function undoEditPlan(
	projectId: string,
	planId: string,
	targetVersion?: number
): Promise<BackendPlanUndoResult> {
	const res = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}/ai/undo`, {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({
			project_id: projectId,
			plan_id: planId,
			target_version: targetVersion || null
		})
	});

	if (!res.ok) {
		const err = await res.json().catch(() => ({ detail: res.statusText }));
		throw new Error(err.detail || `Failed to undo AI edit plan: ${res.statusText}`);
	}
	return await res.json();
}

// ============================================================================
// Phase 2E: Multimodal Media Intelligence Interfaces & API
// ============================================================================

export interface BackendVisualScene {
	scene_id: string;
	asset_id: string;
	filename?: string | null;
	scene_index?: number | null;
	start_pts: number;
	end_pts: number;
	start_seconds: number;
	end_seconds: number;
	duration_seconds: number;
	thumbnail_uri?: string | null;
	visual_description?: string | null;
	visual_tags: string[];
	shot_type?: string | null;
	motion_score: number;
	confidence_score: number;
	similarity_score?: number | null;
	aligned_transcript?: string | null;
	spoken_words_count?: number;
	speaker_id?: string | null;
	match_type?: string | null;
	match_explanation?: string | null;
	timebase_num: number;
	timebase_den: number;
}

export interface BackendTranscriptSearchItem {
	segment_id?: string | null;
	asset_id: string;
	filename?: string | null;
	text: string;
	start_seconds: number;
	end_seconds: number;
	duration_seconds: number;
	start_pts: number;
	end_pts: number;
	speaker_id: string;
	confidence: number;
	similarity_score: number;
	match_type?: string | null;
	match_explanation?: string | null;
	matched_words: string[];
}

export interface BackendCapabilityStatus {
	name: string;
	status: string; // 'active', 'fallback', 'unavailable'
	provider: string;
	description: string;
	is_optional: boolean;
}

export interface BackendSilenceInterval {
	start_seconds: number;
	end_seconds: number;
	duration_seconds: number;
}

export interface BackendAudioIntelligence {
	duration_seconds: number;
	speech_density_pct: number;
	average_rms_db: number;
	peak_db: number;
	silence_intervals_count: number;
	silence_intervals: BackendSilenceInterval[];
	total_silence_seconds: number;
	audio_health: 'optimal' | 'quiet' | 'hot' | string;
}

export interface BackendAnalysisStatusResponse {
	project_id: string;
	asset_id?: string | null;
	is_analyzed: boolean;
	scenes_detected: number;
	transcript_segments_count: number;
	words_count: number;
	speakers_detected: string[];
	capabilities: BackendCapabilityStatus[];
	speech_density_pct?: number | null;
	audio_intelligence?: BackendAudioIntelligence | null;
	analyzed_at?: string | null;
}

export async function fetchAnalysisScenes(projectId: string): Promise<BackendVisualScene[]> {
	const res = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}/analysis/scenes`);
	if (!res.ok) {
		throw new Error(`Failed to fetch visual scenes: ${res.statusText}`);
	}
	return await res.json();
}

export async function fetchAudioIntelligence(projectId: string): Promise<BackendAudioIntelligence> {
	const res = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}/analysis/audio`);
	if (!res.ok) {
		throw new Error(`Failed to fetch audio intelligence: ${res.statusText}`);
	}
	return await res.json();
}

export async function fetchAnalysisStatus(projectId: string): Promise<BackendAnalysisStatusResponse> {
	const res = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}/analysis/status`);
	if (!res.ok) {
		throw new Error(`Failed to fetch analysis status: ${res.statusText}`);
	}
	return await res.json();
}

export async function searchScenes(
	projectId: string,
	query: string,
	limit = 10,
	minScore = 0.0
): Promise<{ query: string; results_count: number; results: BackendVisualScene[] }> {
	const res = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}/search/scenes`, {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({ query, limit, min_score: minScore })
	});
	if (!res.ok) {
		const err = await res.json().catch(() => ({ detail: res.statusText }));
		throw new Error(err.detail || `Failed to search visual scenes: ${res.statusText}`);
	}
	return await res.json();
}

export async function searchFootage(
	projectId: string,
	query: string,
	limit = 15,
	minScore = 0.0,
	modality = 'all'
): Promise<{ query: string; results_count: number; results: BackendVisualScene[]; audio_intelligence?: BackendAudioIntelligence | null }> {
	const res = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}/search/footage`, {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({ query, limit, min_score: minScore, modality })
	});
	if (!res.ok) {
		const err = await res.json().catch(() => ({ detail: res.statusText }));
		throw new Error(err.detail || `Failed to search footage: ${res.statusText}`);
	}
	return await res.json();
}

export async function searchTranscript(
	projectId: string,
	query: string,
	limit = 20
): Promise<{ query: string; results_count: number; results: BackendTranscriptSearchItem[] }> {
	const res = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}/search/transcript`, {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({ query, limit })
	});
	if (!res.ok) {
		const err = await res.json().catch(() => ({ detail: res.statusText }));
		throw new Error(err.detail || `Failed to search transcript: ${res.statusText}`);
	}
	return await res.json();
}

// ============================================================================
// Phase 2F: Intelligent Editing Workflows Types & APIs
// ============================================================================

export interface BackendScoringBreakdown {
	speech_density_score: number;
	hook_quality_score: number;
	visual_motion_score: number;
	sentence_cleanliness_score: number;
	topic_relevance_score: number;
	silence_penalty: number;
	expressive_delivery_score: number;
}

export interface BackendHighlightCandidate {
	candidate_id: string;
	source_media_id?: string | null;
	start_seconds: number;
	end_seconds: number;
	duration_seconds: number;
	start_pts?: number | null;
	end_pts?: number | null;
	timebase_num?: number;
	timebase_den?: number;
	transcript_excerpt: string;
	main_topic?: string;
	speaker_id?: string | null;
	scene_references: Array<{
		scene_id: string;
		start_seconds: number;
		end_seconds: number;
		thumbnail_uri?: string | null;
		motion_score: number;
		visual_description?: string | null;
	}>;
	relevance_score: number;
	engagement_score: number;
	total_score: number;
	scoring_breakdown?: BackendScoringBreakdown | null;
	explanation: string;
	suggested_hook: string;
	suggested_ending: string;
	word_count: number;
	words_per_second: number;
	average_motion_score: number;
	sentence_cleanliness: number;
	broll_suggestions?: BackendBRollSuggestionItem[];
}

export interface BackendShortEditSuggestion {
	short_index: number;
	title: string;
	candidate: BackendHighlightCandidate;
	aspect_ratio: string;
	edit_plan: BackendEditPlan;
	sequence_preview_summary: string;
}

export interface BackendShortsGenerationResponse {
	project_id: string;
	asset_id: string;
	source_duration_seconds: number;
	target_duration: number;
	aspect_ratio: string;
	candidates_count: number;
	shorts: BackendShortEditSuggestion[];
}

export interface BackendMaterializeShortResponse {
	project_id: string;
	project_title: string;
	sequence_id: string;
	sequence_name: string;
	version_number: number;
	duration_frames: number;
	duration_seconds: number;
	width: number;
	height: number;
	snapshot: BackendSequenceSnapshot;
	is_new_project?: boolean;
}

export interface BackendSilenceInterval {
	interval_id: string;
	start_seconds: number;
	end_seconds: number;
	duration_seconds: number;
	preceding_word?: string | null;
	next_word?: string | null;
	safe_cut_start: number;
	safe_cut_end: number;
}

export interface BackendSilenceDetectionResponse {
	initial_duration_seconds: number;
	total_silence_seconds: number;
	projected_duration_seconds: number;
	intervals_count: number;
	intervals: BackendSilenceInterval[];
	proposed_plan?: BackendEditPlan | null;
}

export interface BackendHookAlternative {
	hook_id: string;
	hook_type: 'cold_open' | 'question_lead' | 'direct_problem';
	title: string;
	hook_text: string;
	source_timestamp_seconds: number;
	hook_duration_seconds: number;
	rationale: string;
	edit_plan: BackendEditPlan;
}

export interface BackendHookEvaluationResponse {
	original_opening_text: string;
	original_assessment: string;
	hook_alternatives: BackendHookAlternative[];
}

export interface BackendContextualMatchBreakdown {
	semantic_relevance_score: number;
	action_concept_score: number;
	visual_motion_score: number;
	shot_pacing_score: number;
	freshness_score: number;
	composite_score: number;
}

export interface BackendBRollSuggestionItem {
	suggestion_id: string;
	scene_id: string;
	source_asset_id?: string | null;
	source_asset_name?: string | null;
	target_timeline_start_seconds: number;
	target_duration_seconds: number;
	source_start_seconds: number;
	source_end_seconds: number;
	source_in_pts?: number | null;
	source_out_pts?: number | null;
	thumbnail_uri?: string | null;
	topic_matched: string;
	extracted_entities?: string[];
	visual_description: string;
	relevance_explanation: string;
	evidence_type?: string;
	known_limitations?: string | null;
	scoring_breakdown?: BackendContextualMatchBreakdown | null;
	score: number;
}

export interface BackendBRollSuggestionResponse {
	has_suggestions: boolean;
	message: string;
	suggestions: BackendBRollSuggestionItem[];
	analyzed_dialogue_topics?: string[];
}

export interface BackendBRollCoverageGap {
	gap_id: string;
	timeline_start_seconds: number;
	timeline_end_seconds: number;
	duration_seconds: number;
	dialogue_topic: string;
	spoken_text: string;
	issue_type: 'uninterrupted_talking_head' | 'visual_fatigue' | 'unmatched_concept' | 'repetitive_shot';
	urgency: 'high' | 'medium' | 'low';
	suggested_action: string;
	recommended_suggestion?: BackendBRollSuggestionItem | null;
}

export interface BackendBRollCoverageReport {
	project_id: string;
	timeline_duration_seconds: number;
	talking_head_duration_seconds: number;
	broll_duration_seconds: number;
	broll_coverage_percentage: number;
	talking_head_longest_stretch_seconds: number;
	total_gaps_count: number;
	gaps: BackendBRollCoverageGap[];
	overall_pacing_assessment: string;
	visual_diversity_score: number;
}

export interface BackendBatchApplyBRollResponse {
	project_id: string;
	applied_count: number;
	sequence_id: string;
	version_number: number;
	edit_plan?: BackendEditPlan | null;
}

export interface BackendWorkflowExportResponse {
	job_id: string;
	project_id: string;
	status: string;
	preset: string;
	quality: string;
	target_resolution: string;
	message: string;
}

export async function generateWorkflowShorts(
	projectId: string,
	options: {
		target_duration?: 15 | 30 | 45 | 60 | number;
		count?: number;
		aspect_ratio?: '9:16' | '1:1' | '16:9';
		include_captions?: boolean;
		caption_style?: string;
		custom_min_duration?: number;
		custom_max_duration?: number;
	} = {}
): Promise<BackendShortsGenerationResponse> {
	const res = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}/workflows/shorts/generate`, {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({
			target_duration: options.target_duration ?? 30,
			count: options.count ?? 3,
			aspect_ratio: options.aspect_ratio ?? '9:16',
			include_captions: options.include_captions ?? true,
			caption_style: options.caption_style ?? 'bold_yellow',
			custom_min_duration: options.custom_min_duration,
			custom_max_duration: options.custom_max_duration
		})
	});
	if (!res.ok) {
		const err = await res.json().catch(() => ({ detail: res.statusText }));
		throw new Error(err.detail || `Failed to generate shorts: ${res.statusText}`);
	}
	return await res.json();
}

export async function materializeWorkflowShort(
	projectId: string,
	options: {
		candidate_id: string;
		sequence_name: string;
		aspect_ratio?: '9:16' | '1:1' | '16:9';
		include_captions?: boolean;
		caption_style?: string;
		create_as_new_project?: boolean;
		adjusted_start_seconds?: number;
		adjusted_end_seconds?: number;
		custom_hook_title?: string;
	}
): Promise<BackendMaterializeShortResponse> {
	const res = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}/workflows/shorts/materialize`, {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({
			candidate_id: options.candidate_id,
			sequence_name: options.sequence_name,
			aspect_ratio: options.aspect_ratio ?? '9:16',
			include_captions: options.include_captions ?? true,
			caption_style: options.caption_style ?? 'bold_yellow',
			create_as_new_project: options.create_as_new_project ?? true,
			adjusted_start_seconds: options.adjusted_start_seconds,
			adjusted_end_seconds: options.adjusted_end_seconds,
			custom_hook_title: options.custom_hook_title
		})
	});
	if (!res.ok) {
		const err = await res.json().catch(() => ({ detail: res.statusText }));
		throw new Error(err.detail || `Failed to materialize short sequence: ${res.statusText}`);
	}
	return await res.json();
}

export async function detectWorkflowSilence(
	projectId: string,
	thresholdSeconds = 0.6,
	paddingMs = 120
): Promise<BackendSilenceDetectionResponse> {
	const res = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}/workflows/silence/detect`, {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({
			threshold_seconds: thresholdSeconds,
			padding_ms: paddingMs
		})
	});
	if (!res.ok) {
		const err = await res.json().catch(() => ({ detail: res.statusText }));
		throw new Error(err.detail || `Failed to detect silence: ${res.statusText}`);
	}
	return await res.json();
}

export async function evaluateWorkflowHooks(
	projectId: string,
	openingWindowSeconds = 20.0
): Promise<BackendHookEvaluationResponse> {
	const res = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}/workflows/hooks/evaluate`, {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({ opening_window_seconds: openingWindowSeconds })
	});
	if (!res.ok) {
		const err = await res.json().catch(() => ({ detail: res.statusText }));
		throw new Error(err.detail || `Failed to evaluate hooks: ${res.statusText}`);
	}
	return await res.json();
}

export async function suggestWorkflowBRoll(
	projectId: string,
	options: {
		maxSuggestions?: number;
		minCutawayDuration?: number;
		maxCutawayDuration?: number;
		targetTimelineRangeStart?: number;
		targetTimelineRangeEnd?: number;
		dialogueTopicFilter?: string;
		includeUserLibrary?: boolean;
	} = {}
): Promise<BackendBRollSuggestionResponse> {
	const res = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}/workflows/broll/suggest`, {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({
			max_suggestions: options.maxSuggestions ?? 6,
			min_cutaway_duration: options.minCutawayDuration ?? 2.0,
			max_cutaway_duration: options.maxCutawayDuration ?? 5.0,
			target_timeline_range_start: options.targetTimelineRangeStart,
			target_timeline_range_end: options.targetTimelineRangeEnd,
			dialogue_topic_filter: options.dialogueTopicFilter,
			include_user_library: options.includeUserLibrary ?? true
		})
	});
	if (!res.ok) {
		const err = await res.json().catch(() => ({ detail: res.statusText }));
		throw new Error(err.detail || `Failed to suggest B-roll: ${res.statusText}`);
	}
	return await res.json();
}

export async function applyWorkflowBRoll(
	projectId: string,
	item: {
		suggestion_id: string;
		scene_id: string;
		source_asset_id?: string | null;
		target_timeline_start_seconds: number;
		duration_seconds: number;
		source_start_seconds: number;
		source_end_seconds: number;
		track_id?: string;
		pan_x?: number;
		pan_y?: number;
		scale?: number;
		opacity?: number;
	}
): Promise<BackendEditPlan> {
	const res = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}/workflows/broll/apply`, {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({
			suggestion_id: item.suggestion_id,
			scene_id: item.scene_id,
			source_asset_id: item.source_asset_id,
			target_timeline_start_seconds: item.target_timeline_start_seconds,
			duration_seconds: item.duration_seconds,
			source_start_seconds: item.source_start_seconds,
			source_end_seconds: item.source_end_seconds,
			track_id: item.track_id || 'V2',
			pan_x: item.pan_x ?? 0.0,
			pan_y: item.pan_y ?? 0.0,
			scale: item.scale ?? 1.0,
			opacity: item.opacity ?? 1.0
		})
	});
	if (!res.ok) {
		const err = await res.json().catch(() => ({ detail: res.statusText }));
		throw new Error(err.detail || `Failed to apply B-roll plan: ${res.statusText}`);
	}
	return await res.json();
}

export async function analyzeBRollCoverage(
	projectId: string,
	options: {
		maxTalkingHeadThresholdSeconds?: number;
		includeUserLibrary?: boolean;
	} = {}
): Promise<BackendBRollCoverageReport> {
	const res = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}/workflows/broll/coverage`, {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({
			max_talking_head_threshold_seconds: options.maxTalkingHeadThresholdSeconds ?? 7.5,
			include_user_library: options.includeUserLibrary ?? true
		})
	});
	if (!res.ok) {
		const err = await res.json().catch(() => ({ detail: res.statusText }));
		throw new Error(err.detail || `Failed to analyze B-roll coverage: ${res.statusText}`);
	}
	return await res.json();
}

export async function batchApplyBRoll(
	projectId: string,
	items: Array<{
		suggestion_id: string;
		scene_id: string;
		source_asset_id?: string | null;
		target_timeline_start_seconds: number;
		duration_seconds: number;
		source_start_seconds: number;
		source_end_seconds: number;
		track_id?: string;
		pan_x?: number;
		pan_y?: number;
		scale?: number;
		opacity?: number;
	}>
): Promise<BackendBatchApplyBRollResponse> {
	const res = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}/workflows/broll/batch-apply`, {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({ items })
	});
	if (!res.ok) {
		const err = await res.json().catch(() => ({ detail: res.statusText }));
		throw new Error(err.detail || `Failed to batch apply B-roll: ${res.statusText}`);
	}
	return await res.json();
}

export async function operateWorkflowBRoll(
	projectId: string,
	request: {
		operation: 'insert' | 'replace' | 'trim' | 'adjust_transform' | 'remove';
		clip_id?: string;
		target_track_id?: string;
		replacement_suggestion?: any;
		new_timeline_start_seconds?: number;
		new_duration_seconds?: number;
		pan_x?: number;
		pan_y?: number;
		scale?: number;
		opacity?: number;
	}
): Promise<BackendEditPlan> {
	const res = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}/workflows/broll/operate`, {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify(request)
	});
	if (!res.ok) {
		const err = await res.json().catch(() => ({ detail: res.statusText }));
		throw new Error(err.detail || `Failed to operate B-roll: ${res.statusText}`);
	}
	return await res.json();
}

export async function exportWorkflowTimeline(
	projectId: string,
	options: {
		preset?: '9:16_vertical' | '1:1_square' | '16:9_landscape';
		quality?: 'preview' | 'final_master';
		burn_captions?: boolean;
		caption_style?: string;
		fps?: number;
	} = {}
): Promise<BackendWorkflowExportResponse> {
	const res = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}/workflows/export`, {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({
			preset: options.preset ?? '9:16_vertical',
			quality: options.quality ?? 'final_master',
			burn_captions: options.burn_captions ?? true,
			caption_style: options.caption_style ?? 'bold_yellow',
			fps: options.fps ?? 30
		})
	});
	if (!res.ok) {
		const err = await res.json().catch(() => ({ detail: res.statusText }));
		throw new Error(err.detail || `Failed to export timeline: ${res.statusText}`);
	}
	return await res.json();
}

export async function getWorkflowExportStatus(
	projectId: string,
	jobId: string
): Promise<{
	job_id: string;
	project_id: string;
	status: string;
	progress_percent: number;
	current_stage: string;
	output_uri?: string | null;
	actual_size_bytes?: number | null;
	error_message?: string | null;
}> {
	const res = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}/workflows/export/${jobId}`);
	if (!res.ok) {
		const err = await res.json().catch(() => ({ detail: res.statusText }));
		throw new Error(err.detail || `Failed to fetch export status: ${res.statusText}`);
	}
	return await res.json();
}

// ============================================================================
// V2 Media Library & Export Center APIs (Phase 2I.4)
// ============================================================================

export interface UserMediaAsset {
	id: string;
	project_id: string;
	user_id?: string | null;
	original_filename: string;
	content_sha256: string;
	file_size_bytes: number;
	duration_seconds: number;
	width: number;
	height: number;
	fps_num: number;
	fps_den: number;
	media_type: 'video' | 'audio' | 'image';
	indexing_status: string;
	stream_url?: string | null;
	thumbnail_url?: string | null;
	file_size_formatted: string;
	duration_formatted: string;
	created_at: string;
	referencing_projects: Array<{
		project_id: string;
		project_name: string;
		clip_count: number;
	}>;
	representations: Array<{
		id: string;
		representation_type: string;
		storage_uri: string;
		file_size_bytes: number;
		checksum_sha256: string;
		codec?: string;
		is_ready: boolean;
	}>;
}

export interface UserStorageMetrics {
	quota_bytes: number;
	total_used_bytes: number;
	available_bytes: number;
	usage_percent: number;
	asset_count: number;
	asset_storage_bytes: number;
	render_count: number;
	render_storage_bytes: number;
}

export interface ExportJobSummary {
	job_id: string;
	project_id: string;
	project_name: string;
	version_id?: string | null;
	title: string;
	filename: string;
	status: 'queued' | 'running' | 'processing' | 'completed' | 'failed' | 'cancelled';
	progress: number;
	current_stage: string;
	aspect_ratio: string;
	resolution: string;
	fps: number;
	format: string;
	duration: number;
	estimated_size_bytes?: number | null;
	actual_size_bytes?: number | null;
	actual_size_formatted?: string | null;
	thumbnail_url?: string | null;
	download_url?: string | null;
	error_message?: string | null;
	created_at: string;
	completed_at?: string | null;
}

export async function fetchUserMediaAssets(params?: {
	search?: string;
	media_type?: string;
	sort_by?: string;
	sort_dir?: string;
}): Promise<UserMediaAsset[]> {
	const url = new URL(`${API_BASE_URL}/api/v2/media/assets`);
	if (params?.search) url.searchParams.set('search', params.search);
	if (params?.media_type && params.media_type !== 'all') url.searchParams.set('media_type', params.media_type);
	if (params?.sort_by) url.searchParams.set('sort_by', params.sort_by);
	if (params?.sort_dir) url.searchParams.set('sort_dir', params.sort_dir);

	const headers = await getAuthHeaders();
	const res = await authorizedFetch(url.toString(), { headers });
	if (!res.ok) {
		const err = await res.json().catch(() => ({ detail: res.statusText }));
		throw new Error(err.detail || `Failed to fetch media assets: ${res.statusText}`);
	}
	return await res.json();
}

export async function fetchUserMediaAssetDetail(assetId: string): Promise<UserMediaAsset> {
	const headers = await getAuthHeaders();
	const res = await authorizedFetch(`${API_BASE_URL}/api/v2/media/assets/${assetId}`, { headers });
	if (!res.ok) {
		const err = await res.json().catch(() => ({ detail: res.statusText }));
		throw new Error(err.detail || `Failed to fetch asset detail: ${res.statusText}`);
	}
	return await res.json();
}

export async function deleteUserMediaAsset(
	assetId: string,
	force = false
): Promise<{ status: string; asset_id: string; message: string }> {
	const headers = await getAuthHeaders();
	const url = new URL(`${API_BASE_URL}/api/v2/media/assets/${assetId}`);
	if (force) url.searchParams.set('force', 'true');

	const res = await authorizedFetch(url.toString(), {
		method: 'DELETE',
		headers
	});
	if (!res.ok) {
		const err = await res.json().catch(() => ({ detail: res.statusText }));
		const msg = typeof err.detail === 'object' ? err.detail.message : err.detail;
		const error = new Error(msg || `Failed to delete media asset: ${res.statusText}`);
		(error as any).status = res.status;
		(error as any).data = err.detail;
		throw error;
	}
	return await res.json();
}

export async function uploadMediaAsset(
	file: File,
	projectId?: string,
	onProgress?: (pct: number) => void
): Promise<UserMediaAsset> {
	const token = await auth.getValidAccessToken().catch(() => null);
	return new Promise((resolve, reject) => {
		const xhr = new XMLHttpRequest();
		xhr.open('POST', `${API_BASE_URL}/api/v2/media/upload`);
		if (token) {
			xhr.setRequestHeader('Authorization', `Bearer ${token}`);
		}

		if (xhr.upload && onProgress) {
			xhr.upload.onprogress = (e) => {
				if (e.lengthComputable) {
					const pct = Math.round((e.loaded / e.total) * 100);
					onProgress(pct);
				}
			};
		}

		xhr.onload = () => {
			if (xhr.status >= 200 && xhr.status < 300) {
				try {
					const data = JSON.parse(xhr.responseText);
					resolve(data);
				} catch (err) {
					reject(new Error('Invalid JSON response from server'));
				}
			} else {
				try {
					const err = JSON.parse(xhr.responseText);
					reject(new Error(err.detail || `Upload failed with status ${xhr.status}`));
				} catch {
					reject(new Error(`Upload failed with status ${xhr.status}`));
				}
			}
		};

		xhr.onerror = () => reject(new Error('Network error during file upload'));

		const formData = new FormData();
		formData.append('file', file);
		if (projectId) {
			formData.append('project_id', projectId);
		}
		xhr.send(formData);
	});
}

export async function fetchUserStorageMetrics(): Promise<UserStorageMetrics> {
	const headers = await getAuthHeaders();
	const res = await authorizedFetch(`${API_BASE_URL}/api/v2/media/metrics`, { headers });
	if (!res.ok) {
		const err = await res.json().catch(() => ({ detail: res.statusText }));
		throw new Error(err.detail || `Failed to fetch storage metrics: ${res.statusText}`);
	}
	return await res.json();
}

export async function fetchUserExports(params?: {
	status?: string;
	project_id?: string;
}): Promise<ExportJobSummary[]> {
	const url = new URL(`${API_BASE_URL}/api/v2/exports`);
	if (params?.status && params.status !== 'all') url.searchParams.set('status', params.status);
	if (params?.project_id) url.searchParams.set('project_id', params.project_id);

	const headers = await getAuthHeaders();
	const res = await authorizedFetch(url.toString(), { headers });
	if (!res.ok) {
		const err = await res.json().catch(() => ({ detail: res.statusText }));
		throw new Error(err.detail || `Failed to fetch export jobs: ${res.statusText}`);
	}
	return await res.json();
}

export async function retryExportJob(jobId: string): Promise<ExportJobSummary> {
	const headers = await getAuthHeaders();
	const res = await authorizedFetch(`${API_BASE_URL}/api/v2/exports/${jobId}/retry`, {
		method: 'POST',
		headers
	});
	if (!res.ok) {
		const err = await res.json().catch(() => ({ detail: res.statusText }));
		throw new Error(err.detail || `Failed to retry export: ${res.statusText}`);
	}
	return await res.json();
}

export async function cancelExportJob(jobId: string): Promise<{ status: string; job_id: string; message: string }> {
	const headers = await getAuthHeaders();
	const res = await authorizedFetch(`${API_BASE_URL}/api/v2/exports/${jobId}/cancel`, {
		method: 'POST',
		headers
	});
	if (!res.ok) {
		const err = await res.json().catch(() => ({ detail: res.statusText }));
		throw new Error(err.detail || `Failed to cancel export: ${res.statusText}`);
	}
	return await res.json();
}

// ============================================================================
// Phase 2J.5: Audio Intelligence, Caption Engine & Finishing Client
// ============================================================================

export interface BackendAudioDiagnosisResponse {
	project_id: string;
	health_status: 'optimal' | 'too_quiet' | 'hot_clipping' | 'unbalanced' | 'attention_needed' | string;
	summary: string;
	target_platform: string;
	target_platform_name: string;
	target_lufs: number;
	max_true_peak_dbtp: number;
	measured_metrics: {
		integrated_lufs: number;
		loudness_range_lu: number;
		true_peak_dbtp: number;
		average_rms_db: number;
		peak_db: number;
		clipping_events_count: number;
		channel_balance_delta_db: number;
		sample_rate_hz: number;
		channels_count: number;
		duration_seconds: number;
	};
	evidence_disclosure: {
		method: string;
		is_genuine_measurement: boolean;
		notes: string;
	};
	issues: string[];
	recommendations: string[];
	compliance_pass: boolean;
}

export interface BackendDialogueEnhanceRequest {
	denoise_enabled?: boolean;
	denoise_strength_db?: number;
	dehum_enabled?: boolean;
	dehum_frequency_hz?: number;
	highpass_enabled?: boolean;
	highpass_cutoff_hz?: number;
	lowpass_enabled?: boolean;
	lowpass_cutoff_hz?: number;
	clarity_eq_enabled?: boolean;
	clarity_boost_db?: number;
	compressor_enabled?: boolean;
	compressor_ratio?: number;
	compressor_threshold_db?: number;
	limiter_enabled?: boolean;
	limiter_ceiling_dbtp?: number;
	loudness_norm_enabled?: boolean;
	target_lufs?: number;
	preview_only?: boolean;
}

export interface BackendDialogueEnhanceResponse {
	project_id: string;
	success: boolean;
	message: string;
	filter_chain: string;
	target_lufs: number;
	stem_path?: string;
}

export interface BackendMusicDuckingRequest {
	ducking_enabled?: boolean;
	ducking_depth_db?: number;
	ducking_threshold_db?: number;
	attack_ms?: number;
	release_ms?: number;
	fade_in_sec?: number;
	fade_out_sec?: number;
	master_dialogue_gain_db?: number;
	master_music_gain_db?: number;
	peak_protection?: boolean;
}

export interface BackendMusicDuckingResponse {
	project_id: string;
	ducking_enabled: boolean;
	speech_intervals_count: number;
	keyframes_count: number;
	keyframes: Array<{
		time_seconds: number;
		gain_db: number;
		volume_multiplier: number;
	}>;
	sidechain_filter: string;
	summary: string;
}

export interface BackendCaptionValidationIssue {
	severity: 'error' | 'warning' | 'info';
	code: string;
	segment_id: string;
	start: number;
	end: number;
	description: string;
	suggested_fix: string;
	can_autofix: boolean;
}

export interface BackendCaptionRefineResponse {
	project_id: string;
	total_segments: number;
	total_words: number;
	duration_seconds: number;
	average_cps: number;
	max_cps: number;
	issues_count: number;
	errors_count: number;
	warnings_count: number;
	passed_audit: boolean;
	preset: string;
	issues: BackendCaptionValidationIssue[];
	segments: Array<{
		id: string;
		start: number;
		end: number;
		text: string;
		words: Array<{ word: string; start: number; end: number; confidence: number; needs_review: boolean }>;
		reading_speed_cps: number;
		line_count: number;
		safe_zone_pass: boolean;
		duration_pass: boolean;
	}>;
}

export interface BackendCaptionAutoFixResponse {
	project_id: string;
	fixed_count: number;
	segments: any[];
	message: string;
}

export interface BackendExportQACheck {
	check_name: string;
	category: string;
	status: 'passed' | 'warning' | 'failed';
	measured_value: string;
	target_criteria: string;
	details: string;
	remediation_hint?: string;
}

export interface BackendExportQAReport {
	project_id: string;
	export_id: string;
	file_path: string;
	overall_status: 'passed' | 'warning' | 'failed';
	checks_passed_count: number;
	checks_warning_count: number;
	checks_failed_count: number;
	total_checks_count: number;
	readiness_percentage: number;
	target_platform: string;
	is_ready_for_delivery: boolean;
	checks: BackendExportQACheck[];
	summary: string;
}

export async function diagnoseProjectAudio(
	projectId: string,
	targetPlatform: string = 'youtube'
): Promise<BackendAudioDiagnosisResponse> {
	const res = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}/workflows/audio/diagnose`, {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({ target_platform: targetPlatform })
	});
	if (!res.ok) {
		const err = await res.json().catch(() => ({}));
		throw new Error(err.detail || `Audio diagnosis failed: ${res.statusText}`);
	}
	return res.json();
}

export async function enhanceProjectDialogue(
	projectId: string,
	req: BackendDialogueEnhanceRequest = {}
): Promise<BackendDialogueEnhanceResponse> {
	const res = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}/workflows/audio/enhance`, {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify(req)
	});
	if (!res.ok) {
		const err = await res.json().catch(() => ({}));
		throw new Error(err.detail || `Dialogue enhancement failed: ${res.statusText}`);
	}
	return res.json();
}

export async function calculateMusicDucking(
	projectId: string,
	req: BackendMusicDuckingRequest = {}
): Promise<BackendMusicDuckingResponse> {
	const res = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}/workflows/audio/duck`, {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify(req)
	});
	if (!res.ok) {
		const err = await res.json().catch(() => ({}));
		throw new Error(err.detail || `Music ducking failed: ${res.statusText}`);
	}
	return res.json();
}

export async function refineAndValidateCaptions(
	projectId: string,
	req: { max_words_per_group?: number; max_line_chars?: number; preset?: string; max_cps?: number } = {}
): Promise<BackendCaptionRefineResponse> {
	const res = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}/workflows/captions/refine-and-validate`, {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify(req)
	});
	if (!res.ok) {
		const err = await res.json().catch(() => ({}));
		throw new Error(err.detail || `Caption validation failed: ${res.statusText}`);
	}
	return res.json();
}

export async function autoFixProjectCaptions(
	projectId: string,
	minDurationSec: number = 0.75
): Promise<BackendCaptionAutoFixResponse> {
	const res = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}/workflows/captions/auto-fix`, {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({ min_duration_sec: minDurationSec })
	});
	if (!res.ok) {
		const err = await res.json().catch(() => ({}));
		throw new Error(err.detail || `Caption auto-fix failed: ${res.statusText}`);
	}
	return res.json();
}

export async function runFinishingQACheck(
	projectId: string,
	req: { target_platform?: string; expected_resolution?: string; expected_aspect_ratio?: string; expected_fps?: number; file_path?: string } = {}
): Promise<BackendExportQAReport> {
	const res = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}/workflows/finishing/qa-check`, {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify(req)
	});
	if (!res.ok) {
		const err = await res.json().catch(() => ({}));
		throw new Error(err.detail || `Finishing QA check failed: ${res.statusText}`);
	}
	return res.json();
}



