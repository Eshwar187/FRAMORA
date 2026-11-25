import type {
	RenderJobRequest,
	ExportJobItem,
	ExportJobStatus,
	RenderLogEntry
} from '$lib/types/export';

import { API_BASE_URL } from '$lib/config/api';

/**
 * Submit a video render job to the backend
 */
export async function submitRenderJob(req: RenderJobRequest): Promise<ExportJobItem> {
	try {
		const token = typeof window !== 'undefined' ? localStorage.getItem('framora_access_token') : null;
		const headers: Record<string, string> = { 'Content-Type': 'application/json' };
		if (token) headers['Authorization'] = `Bearer ${token}`;

		const res = await fetch(`${API_BASE_URL}/api/render/export`, {
			method: 'POST',
			headers,
			body: JSON.stringify({
				clip_id: req.clipId,
				project_id: req.projectId,
				clip_title: req.clipTitle,
				aspect_ratio: req.aspectRatio,
				resolution: req.resolution,
				fps: req.fps,
				bitrate: `${req.bitrateMbps}mbps`,
				format: req.videoCodec === 'prores' ? 'mov' : 'mp4',
				burn_captions: req.burnCaptions,
				preserve_original_audio: req.preserveOriginalAudio,
				start_time: req.startTime ?? 0,
				end_time: req.endTime ?? req.sourceDuration,
				duration: req.endTime && req.startTime ? req.endTime - req.startTime : req.sourceDuration,
				captionStyle: req.captionStyle
			})
		});

		if (res.ok) {
			const data = await res.json();
			return mapBackendJobToItem(data);
		}
	} catch (err) {
		console.warn('Backend render API offline, using local client queue:', err);
	}

	// Fallback to client-managed job if backend is offline
	return createLocalRenderJob(req);
}

/**
 * Fetch status for a specific render job
 */
export async function fetchRenderJobStatus(jobId: string): Promise<ExportJobItem | null> {
	try {
		const token = typeof window !== 'undefined' ? localStorage.getItem('framora_access_token') : null;
		const headers: Record<string, string> = token ? { Authorization: `Bearer ${token}` } : {};
		const res = await fetch(`${API_BASE_URL}/api/render/jobs/${encodeURIComponent(jobId)}`, { headers });
		if (res.ok) {
			const data = await res.json();
			return mapBackendJobToItem(data);
		}
	} catch {
		// Ignore network failure during polling
	}
	return null;
}

/**
 * Cancel an in-flight render job
 */
export async function cancelRenderJob(jobId: string): Promise<boolean> {
	try {
		const token = typeof window !== 'undefined' ? localStorage.getItem('framora_access_token') : null;
		const headers: Record<string, string> = token ? { Authorization: `Bearer ${token}` } : {};
		const res = await fetch(`${API_BASE_URL}/api/render/jobs/${encodeURIComponent(jobId)}/cancel`, {
			method: 'POST',
			headers
		});
		return res.ok;
	} catch {
		return false;
	}
}

/**
 * Retry a failed or cancelled render job
 */
export async function retryRenderJob(jobId: string): Promise<ExportJobItem | null> {
	try {
		const token = typeof window !== 'undefined' ? localStorage.getItem('framora_access_token') : null;
		const headers: Record<string, string> = token ? { Authorization: `Bearer ${token}` } : {};
		const res = await fetch(`${API_BASE_URL}/api/render/jobs/${encodeURIComponent(jobId)}/retry`, {
			method: 'POST',
			headers
		});
		if (res.ok) {
			const data = await res.json();
			return mapBackendJobToItem(data);
		}
	} catch {
		// Ignore
	}
	return null;
}

/**
 * Fetch all past completed / ongoing render exports
 */
export async function fetchAllRenderJobs(): Promise<ExportJobItem[]> {
	try {
		const res = await fetch(`${API_BASE_URL}/api/render/jobs`);
		if (res.ok) {
			const list = await res.json();
			return list.map(mapBackendJobToItem);
		}
	} catch {
		// Return empty array
	}
	return [];
}

/**
 * Create a multi-job ZIP archive download
 */
export async function createBatchZip(jobIds: string[]): Promise<{ downloadUrl: string; sizeBytes: number } | null> {
	try {
		const res = await fetch(`${API_BASE_URL}/api/render/zip`, {
			method: 'POST',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify({ job_ids: jobIds })
		});
		if (res.ok) {
			const data = await res.json();
			return {
				downloadUrl: data.download_url,
				sizeBytes: data.size_bytes
			};
		}
	} catch {
		// Ignore
	}
	return null;
}

function mapBackendJobToItem(data: any): ExportJobItem {
	return {
		id: String(data.job_id),
		clipId: String(data.clip_id),
		title: String(data.title),
		status: (data.status as ExportJobStatus) || 'queued',
		progress: Number(data.progress ?? 0),
		currentStage: String(data.current_stage ?? 'queued'),
		aspectRatio: data.aspect_ratio || '9:16',
		resolution: String(data.resolution || '1080x1920'),
		fps: Number(data.fps || 60),
		format: data.format || 'mp4',
		burnCaptions: Boolean(data.burn_captions),
		captionPreset: data.caption_preset,
		duration: Number(data.duration || 18.5),
		estimatedSizeBytes: data.estimated_size_bytes,
		actualSizeBytes: data.actual_size_bytes,
		actualSizeFormatted: data.actual_size_formatted,
		thumbnailUrl: data.thumbnail_url,
		downloadUrl: data.download_url,
		errorMessage: data.error_message,
		createdAt: Number(data.created_at || Date.now() / 1000),
		completedAt: data.completed_at ? Number(data.completed_at) : undefined,
		logs: Array.isArray(data.logs) ? data.logs : [],
		isSelectedForZip: false
	};
}

function createLocalRenderJob(req: RenderJobRequest): ExportJobItem {
	const dur = req.endTime && req.startTime ? req.endTime - req.startTime : req.sourceDuration;
	const estBytes = Math.round(dur * (req.bitrateMbps * 1024 * 1024 / 8));
	const now = Date.now() / 1000;

	return {
		id: `local-rnd-${Date.now().toString(36)}`,
		clipId: req.clipId,
		title: req.clipTitle,
		status: 'queued',
		progress: 0,
		currentStage: 'queued',
		aspectRatio: req.aspectRatio,
		resolution: req.resolution,
		fps: req.fps,
		format: req.videoCodec === 'prores' ? 'mov' : 'mp4',
		burnCaptions: req.burnCaptions,
		captionPreset: req.captionStyle?.animationPreset || 'word-highlight',
		duration: dur,
		estimatedSizeBytes: estBytes,
		actualSizeBytes: undefined,
		actualSizeFormatted: undefined,
		downloadUrl: undefined,
		createdAt: now,
		logs: [
			{
				timestamp: new Date().toLocaleTimeString(),
				stage: 'queued',
				message: `Render queued locally. Target: ${req.resolution} (${req.aspectRatio})`,
				level: 'info'
			}
		],
		isSelectedForZip: false
	};
}
