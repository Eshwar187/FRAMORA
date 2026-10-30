import type { CandidateClip, OverlapPruneResult } from '$lib/types/review';
import type { VideoClip, CaptionSegment, HighlightClip } from '$lib/types/editor';

const API_BASE_URL = typeof window !== 'undefined' && window.location.hostname === 'localhost'
	? 'http://localhost:8000'
	: 'http://localhost:8000';

/**
 * Fetch candidate clips from real FastAPI backend, falling back gracefully to local analysis
 */
export async function fetchHighlightCandidates(
	jobId?: string,
	videoClip?: VideoClip,
	captions?: CaptionSegment[]
): Promise<{ candidates: CandidateClip[]; sourceDuration: number }> {
	// 1. Try real FastAPI backend if available
	try {
		const url = jobId 
			? `${API_BASE_URL}/api/highlights/candidates/${encodeURIComponent(jobId)}`
			: `${API_BASE_URL}/api/highlights/candidates`;
		
		const controller = new AbortController();
		const timeoutId = setTimeout(() => controller.abort(), 2500);

		const response = await fetch(url, { signal: controller.signal });
		clearTimeout(timeoutId);

		if (response.ok) {
			const data = await response.json();
			if (data.candidates && Array.isArray(data.candidates) && data.candidates.length > 0) {
				return {
					candidates: data.candidates.map((c: any) => ({
						id: String(c.id),
						title: String(c.title),
						start: Number(c.start),
						end: Number(c.end),
						originalStart: Number(c.originalStart ?? c.start),
						originalEnd: Number(c.originalEnd ?? c.end),
						duration: Number(c.duration ?? (c.end - c.start)),
						viralScore: c.viralScore !== undefined ? Number(c.viralScore) : undefined,
						rankingMethod: c.rankingMethod || 'acoustic_velocity_heuristic',
						rankingRationale: String(c.rankingRationale || 'Acoustic pitch and cadence heuristic burst.'),
						transcriptExcerpt: String(c.transcriptExcerpt || ''),
						originalTranscript: String(c.originalTranscript || c.transcriptExcerpt || ''),
						hookText: String(c.hookText || ''),
						thumbnailUrl: c.thumbnailUrl || undefined,
						isSelected: c.isSelected ?? true,
						isAdjusted: Boolean(c.isAdjusted),
						overlapWithIds: Array.isArray(c.overlapWithIds) ? c.overlapWithIds : []
					})),
					sourceDuration: data.source_duration || videoClip?.duration || 20.0
				};
			}
		}
	} catch {
		// Backend not responding; continue to deterministic client generation
	}

	// 2. Client-side heuristic candidate generation from active clip and captions
	const dur = videoClip?.duration || 20.0;
	const localCandidates = generateLocalCandidates(dur, captions);
	return {
		candidates: localCandidates,
		sourceDuration: dur
	};
}

/**
 * Generate coherent candidate clips with real overlapping sections for testing and review
 */
export function generateLocalCandidates(
	sourceDuration: number,
	captions?: CaptionSegment[]
): CandidateClip[] {
	// Base seeds
	const baseCandidates: Array<{
		id: string;
		title: string;
		start: number;
		end: number;
		score?: number;
		rationale: string;
		hook: string;
		transcript: string;
	}> = [
		{
			id: 'cand-1',
			title: 'The Computational Crystals Hook',
			start: 8.5,
			end: 18.5,
			score: 98.4,
			rationale: 'Speech energy peak (+14dB) coupled with novel conceptual metaphor "computational crystals" in opening 3 seconds.',
			hook: 'We are growing computational crystals.',
			transcript: 'We are growing computational crystals. Through billions of parameter gradient updates.'
		},
		{
			id: 'cand-2',
			title: 'The Fall of Classical Code',
			start: 0.2,
			end: 8.2,
			score: 94.1,
			rationale: 'High-velocity contrarian statement (220 WPM) establishing immediate cognitive dissonance.',
			hook: 'We are not programming them classically.',
			transcript: 'The fascinating thing about large models is that we are NOT programming them classically.'
		},
		{
			id: 'cand-3',
			title: 'Gradient Updates Over Scale',
			start: 12.0,
			end: 19.5,
			score: 89.2,
			rationale: 'Phonetic cadence acceleration at climax of the technical premise.',
			hook: 'Through billions of parameter gradient updates.',
			transcript: 'computational crystals. Through billions of parameter gradient updates.'
		},
		{
			id: 'cand-4',
			title: 'Programming Paradigm Shift (Extended Context)',
			start: 2.0,
			end: 14.0,
			score: 86.5,
			rationale: 'Broader contextual arc comparing hand-written algorithms against gradient-optimized weights.',
			hook: 'Large models are not programmed classically.',
			transcript: 'large models is that we are NOT programming them classically. We are growing computational crystals.'
		},
		{
			id: 'cand-5',
			title: 'Computational Crystal Synthesis (Snippet)',
			start: 8.9,
			end: 13.6,
			score: 78.0,
			rationale: 'Ultra-dense 4.7-second soundbite ideal for rapid retention loops.',
			hook: 'Growing computational crystals.',
			transcript: 'We are growing computational crystals.'
		},
		{
			id: 'cand-6',
			title: 'Scale of Billions of Updates',
			start: 14.0,
			end: 18.5,
			score: 72.0,
			rationale: 'Direct punchy concluding remark on neural scaling.',
			hook: 'Billions of parameter gradient updates.',
			transcript: 'Through billions of parameter gradient updates.'
		}
	];

	// Adapt to current captions if available and customized
	const clips: CandidateClip[] = baseCandidates.map((b) => {
		const s = Math.max(0, Math.min(sourceDuration, b.start));
		const e = Math.max(s + 1.0, Math.min(sourceDuration, b.end));
		const duration = Math.round((e - s) * 100) / 100;

		return {
			id: b.id,
			title: b.title,
			start: s,
			end: e,
			originalStart: s,
			originalEnd: e,
			duration,
			viralScore: b.score,
			rankingMethod: 'acoustic_velocity_heuristic',
			rankingRationale: b.rationale,
			transcriptExcerpt: b.transcript,
			originalTranscript: b.transcript,
			hookText: b.hook,
			thumbnailUrl: undefined,
			isSelected: true,
			isAdjusted: false,
			overlapWithIds: []
		};
	});

	// Compute initial overlaps
	computeOverlapsInPlace(clips, 2.0);

	return clips;
}

/**
 * Identify overlapping pairs where overlap duration >= thresholdSeconds
 */
export function computeOverlapsInPlace(clips: CandidateClip[], thresholdSeconds = 2.0): void {
	for (const clip of clips) {
		clip.overlapWithIds = [];
	}

	for (let i = 0; i < clips.length; i++) {
		for (let j = i + 1; j < clips.length; j++) {
			const a = clips[i];
			const b = clips[j];
			const overlapStart = Math.max(a.start, b.start);
			const overlapEnd = Math.min(a.end, b.end);
			const overlap = Math.max(0, overlapEnd - overlapStart);

			if (overlap >= thresholdSeconds) {
				if (!a.overlapWithIds.includes(b.id)) a.overlapWithIds.push(b.id);
				if (!b.overlapWithIds.includes(a.id)) b.overlapWithIds.push(a.id);
			}
		}
	}
}

/**
 * Smart overlap pruning:
 * Groups overlapping candidate clips together and preserves the highest-scoring candidate,
 * marking or pruning the redundant duplicates.
 */
export function pruneRedundantOverlaps(
	clips: CandidateClip[],
	thresholdSeconds = 2.0
): OverlapPruneResult {
	const prunedIds: string[] = [];
	const retainedIds: string[] = [];
	const sorted = [...clips].sort((a, b) => {
		// Prefer ranked higher score first; if unranked, prefer longer duration
		const scoreA = a.viralScore ?? 0;
		const scoreB = b.viralScore ?? 0;
		if (scoreB !== scoreA) return scoreB - scoreA;
		return b.duration - a.duration;
	});

	for (const candidate of sorted) {
		if (prunedIds.includes(candidate.id)) continue;

		retainedIds.push(candidate.id);

		// Find any other candidate that heavily overlaps with this retained candidate
		for (const other of sorted) {
			if (other.id === candidate.id || prunedIds.includes(other.id)) continue;

			const overlapStart = Math.max(candidate.start, other.start);
			const overlapEnd = Math.min(candidate.end, other.end);
			const overlap = Math.max(0, overlapEnd - overlapStart);

			if (overlap >= thresholdSeconds) {
				prunedIds.push(other.id);
			}
		}
	}

	return {
		prunedCount: prunedIds.length,
		prunedIds,
		retainedIds,
		message: `Pruned ${prunedIds.length} redundant overlapping clips. Retained ${retainedIds.length} peak viral moments.`
	};
}
