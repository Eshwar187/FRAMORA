import type { VideoClip, HighlightClip } from './editor';

export type RankingMethod = 'neural_multimodal' | 'acoustic_velocity_heuristic' | 'unranked';

export interface CandidateClip {
	id: string;
	title: string;
	start: number; // in seconds (user-adjusted)
	end: number;   // in seconds (user-adjusted)
	originalStart: number; // model baseline start
	originalEnd: number;   // model baseline end
	duration: number; // calculated as (end - start)
	viralScore?: number; // 0 to 100, only present when backend provides a score
	rankingMethod: RankingMethod;
	rankingRationale: string; // honest explanation of why this moment was identified
	transcriptExcerpt: string;
	originalTranscript: string;
	hookText: string;
	thumbnailUrl?: string;
	isSelected: boolean;
	isAdjusted: boolean;
	overlapWithIds: string[]; // IDs of any other candidate clips overlapping by >= threshold
}

export type ReviewSortKey = 'rank' | 'duration' | 'timestamp';
export type ReviewSortOrder = 'asc' | 'desc';

export interface ReviewFilterState {
	minDuration: number;
	maxDuration: number;
	searchQuery: string;
	showOnlySelected: boolean;
	hideOverlaps: boolean;
}

export interface OverlapPruneResult {
	prunedCount: number;
	prunedIds: string[];
	retainedIds: string[];
	message: string;
}
