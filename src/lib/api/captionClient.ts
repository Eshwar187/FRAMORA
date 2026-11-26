/**
 * FRAMORA Caption Studio API Client.
 * Reuses authorizedFetch from timelineClient for JWT + HttpOnly refresh rotation.
 */
import type { CaptionSegment, CaptionStudioStatus, CaptionStyleSettings } from '$lib/types/editor';
import { API_BASE_URL, authorizedFetch } from '$lib/api/timelineClient';

export interface CaptionTrackStateResponse {
	project_id: string;
	version_number: number;
	captionStatus: CaptionStudioStatus;
	captionSegments: CaptionSegment[];
	captionStyle: Partial<CaptionStyleSettings>;
	captionMeta: Record<string, unknown>;
}

export interface CaptionGenerateResponse {
	project_id: string;
	status: CaptionStudioStatus;
	provider: string;
	model_version?: string;
	checkpoint_hash?: string;
	alignment_mode?: string;
	message?: string;
	captionSegments: CaptionSegment[];
}

export interface CaptionExportResponse {
	export_id: string;
	project_id: string;
	format: 'srt' | 'vtt' | 'ass';
	cue_count: number;
	validated: boolean;
	size_bytes: number;
	download_url: string;
}

export async function fetchProjectCaptions(projectId: string): Promise<CaptionTrackStateResponse> {
	const resp = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}/captions`);
	if (!resp.ok) {
		const err = await resp.json().catch(() => ({}));
		throw new Error(err.detail || `Failed to load captions (${resp.status})`);
	}
	return resp.json();
}

export async function saveProjectCaptions(
	projectId: string,
	payload: {
		captionSegments: CaptionSegment[];
		captionStyle?: Partial<CaptionStyleSettings>;
		captionStatus?: CaptionStudioStatus;
		captionMeta?: Record<string, unknown>;
		expected_version?: number;
	}
): Promise<CaptionTrackStateResponse> {
	const resp = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}/captions`, {
		method: 'PUT',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify(payload)
	});
	if (!resp.ok) {
		const err = await resp.json().catch(() => ({}));
		throw new Error(err.detail || `Failed to save captions (${resp.status})`);
	}
	return resp.json();
}

export async function generateProjectCaptions(
	projectId: string,
	opts: { maxWordsPerGroup?: number; maxLineChars?: number; maxLines?: number } = {}
): Promise<CaptionGenerateResponse> {
	const params = new URLSearchParams();
	if (opts.maxWordsPerGroup) params.set('max_words_per_group', String(opts.maxWordsPerGroup));
	if (opts.maxLineChars) params.set('max_line_chars', String(opts.maxLineChars));
	if (opts.maxLines) params.set('max_lines', String(opts.maxLines));
	const qs = params.toString();
	const url = `${API_BASE_URL}/api/v2/projects/${projectId}/captions/generate${qs ? `?${qs}` : ''}`;
	const resp = await authorizedFetch(url, { method: 'POST' });
	if (!resp.ok) {
		const err = await resp.json().catch(() => ({}));
		throw new Error(err.detail || `Caption generation failed (${resp.status})`);
	}
	return resp.json();
}

export async function exportProjectSubtitles(
	projectId: string,
	payload: {
		format: 'srt' | 'vtt' | 'ass';
		captionSegments?: CaptionSegment[];
		captionStyle?: Partial<CaptionStyleSettings>;
		aspect_ratio?: string;
		resolution?: string;
	}
): Promise<CaptionExportResponse> {
	const resp = await authorizedFetch(`${API_BASE_URL}/api/v2/projects/${projectId}/captions/export`, {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify(payload)
	});
	if (!resp.ok) {
		const err = await resp.json().catch(() => ({}));
		throw new Error(err.detail || `Subtitle export failed (${resp.status})`);
	}
	return resp.json();
}

export async function downloadProjectSubtitles(
	projectId: string,
	exportId: string,
	format: 'srt' | 'vtt' | 'ass'
): Promise<void> {
	const resp = await authorizedFetch(
		`${API_BASE_URL}/api/v2/projects/${projectId}/captions/download/${exportId}?format=${format}`
	);
	if (!resp.ok) {
		const err = await resp.json().catch(() => ({}));
		throw new Error(err.detail || `Subtitle download failed (${resp.status})`);
	}
	const blob = await resp.blob();
	const url = URL.createObjectURL(blob);
	const a = document.createElement('a');
	a.href = url;
	a.download = `framora_captions_${projectId.slice(0, 8)}.${format}`;
	document.body.appendChild(a);
	a.click();
	a.remove();
	URL.revokeObjectURL(url);
}
