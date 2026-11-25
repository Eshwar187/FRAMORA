import { API_BASE_URL } from '$lib/config/api';

export interface BlindClipInfo {
	start_sec: number;
	end_sec: number;
	duration_sec: number;
	video_url?: string;
}

export interface BlindPair {
	pair_id: string;
	project_id: string;
	asset_id: string;
	source_video_id: string;
	clip_a: BlindClipInfo;
	clip_b: BlindClipInfo;
	category: string;
	content_type: string;
	model_version: string;
	checkpoint_sha256?: string;
	created_at: string;
}

function authHeaders(): Record<string, string> {
	const headers: Record<string, string> = { 'Content-Type': 'application/json' };
	if (typeof window !== 'undefined') {
		const token = window.localStorage.getItem('framora_access_token');
		if (token) headers['Authorization'] = `Bearer ${token}`;
	}
	return headers;
}

export async function fetchBlindPairs(): Promise<BlindPair[]> {
	const res = await fetch(`${API_BASE_URL}/api/v2/ai/eval/blind-pairs`, {
		headers: authHeaders(),
		credentials: 'include'
	});
	if (!res.ok) throw new Error(`Failed to fetch blind pairs (${res.status})`);
	const data = await res.json();
	return data.pairs ?? [];
}

export async function submitBlindReview(payload: {
	pair_id: string;
	preference: 'clip_a' | 'clip_b' | 'equally_good' | 'neither';
	engagement_a: number;
	engagement_b: number;
	context_a: number;
	context_b: number;
	boundary_a: number;
	boundary_b: number;
	redundancy_a: number;
	redundancy_b: number;
	notes?: string;
	user_consent_verified: boolean;
	consent_asset_id: string;
}) {
	const res = await fetch(`${API_BASE_URL}/api/v2/ai/eval/blind-reviews`, {
		method: 'POST',
		headers: authHeaders(),
		credentials: 'include',
		body: JSON.stringify({ ...payload, consent_purpose: 'blind_highlight_eval' })
	});
	if (!res.ok) throw new Error(`Failed to submit review (${res.status})`);
	return res.json();
}

export async function submitBRollHumanReview(payload: {
	source_video_id: string;
	transcript_segment: string;
	candidate_clip_id: string;
	candidate_description: string;
	relevance_rating: 'positive' | 'borderline' | 'negative';
	category: string;
	content_type: string;
}) {
	const res = await fetch(`${API_BASE_URL}/api/v2/ai/eval/broll-reviews`, {
		method: 'POST',
		headers: authHeaders(),
		credentials: 'include',
		body: JSON.stringify({ ...payload, label_provenance: 'human_reviewed' })
	});
	if (!res.ok) throw new Error(`Failed to submit B-roll review (${res.status})`);
	return res.json();
}

export async function fetchEvalAnalytics() {
	const res = await fetch(`${API_BASE_URL}/api/v2/ai/eval/analytics`, {
		headers: authHeaders(),
		credentials: 'include'
	});
	if (!res.ok) throw new Error(`Failed to load analytics (${res.status})`);
	return res.json();
}
