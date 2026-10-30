import type { 
	CandidateClip, 
	ReviewSortKey, 
	ReviewSortOrder, 
	ReviewFilterState, 
	OverlapPruneResult 
} from '$lib/types/review';
import type { VideoClip, HighlightClip } from '$lib/types/editor';
import { editor } from './editorStore.svelte';
import { 
	fetchHighlightCandidates, 
	computeOverlapsInPlace, 
	pruneRedundantOverlaps 
} from '$lib/api/highlightsClient';

class ReviewStudioState {
	// Candidate clips
	candidates = $state<CandidateClip[]>([]);
	isLoading = $state<boolean>(false);
	sourceDuration = $state<number>(20.0);
	sourceClip = $state<VideoClip | null>(null);

	// Preview player state
	activePreviewId = $state<string | null>('cand-1');
	previewCurrentTime = $state<number>(8.5);
	isPreviewPlaying = $state<boolean>(false);
	previewVolume = $state<number>(0.9);
	isPreviewMuted = $state<boolean>(false);
	previewAspect = $state<'9:16' | '16:9'>('9:16');

	// Sorting and Filtering
	sortKey = $state<ReviewSortKey>('rank');
	sortOrder = $state<ReviewSortOrder>('desc');
	
	filter = $state<ReviewFilterState>({
		minDuration: 0,
		maxDuration: 60,
		searchQuery: '',
		showOnlySelected: false,
		hideOverlaps: false
	});

	// Overlap threshold in seconds
	overlapThresholdSec = $state<number>(2.0);

	// Feedback and Rationale Modal
	pruneNotification = $state<string | null>(null);
	isRationaleModalOpen = $state<boolean>(false);
	activeRationaleClip = $state<CandidateClip | null>(null);

	// Derived: currently active preview candidate object
	get activeCandidate(): CandidateClip | null {
		if (!this.candidates.length) return null;
		return this.candidates.find(c => c.id === this.activePreviewId) || this.candidates[0] || null;
	}

	// Derived: filtered & sorted candidates
	get filteredCandidates(): CandidateClip[] {
		let list = [...this.candidates];

		// 1. Text Search Filter
		const q = this.filter.searchQuery.trim().toLowerCase();
		if (q) {
			list = list.filter(c => 
				c.title.toLowerCase().includes(q) ||
				c.transcriptExcerpt.toLowerCase().includes(q) ||
				c.hookText.toLowerCase().includes(q)
			);
		}

		// 2. Duration Bounds Filter
		list = list.filter(c => 
			c.duration >= this.filter.minDuration && 
			c.duration <= this.filter.maxDuration
		);

		// 3. Only Selected
		if (this.filter.showOnlySelected) {
			list = list.filter(c => c.isSelected);
		}

		// 4. Hide Overlaps
		if (this.filter.hideOverlaps) {
			list = list.filter(c => c.overlapWithIds.length === 0);
		}

		// 5. Sort
		list.sort((a, b) => {
			let valA: number = 0;
			let valB: number = 0;

			if (this.sortKey === 'rank') {
				valA = a.viralScore ?? -1;
				valB = b.viralScore ?? -1;
			} else if (this.sortKey === 'duration') {
				valA = a.duration;
				valB = b.duration;
			} else if (this.sortKey === 'timestamp') {
				valA = a.start;
				valB = b.start;
			}

			if (valA === valB) {
				return a.start - b.start;
			}

			return this.sortOrder === 'desc' ? valB - valA : valA - valB;
		});

		return list;
	}

	// Derived stats
	get totalCandidatesCount(): number {
		return this.candidates.length;
	}

	get selectedCount(): number {
		return this.candidates.filter(c => c.isSelected).length;
	}

	get totalSelectedDuration(): number {
		return this.candidates
			.filter(c => c.isSelected)
			.reduce((acc, c) => acc + c.duration, 0);
	}

	get totalOverlapConflicts(): number {
		const overlapping = new Set<string>();
		for (const c of this.candidates) {
			if (c.overlapWithIds.length > 0) {
				overlapping.add(c.id);
			}
		}
		return overlapping.size;
	}

	/**
	 * Initialize candidates from the currently loaded video or default presets
	 */
	async initialize(videoClip?: VideoClip) {
		this.isLoading = true;
		const targetClip = videoClip || editor.currentClip || editor.libraryClips[0];
		this.sourceClip = targetClip;
		this.sourceDuration = targetClip?.duration || 20.0;

		try {
			const res = await fetchHighlightCandidates(
				undefined,
				targetClip,
				editor.captionSegments
			);
			this.candidates = res.candidates;
			this.sourceDuration = res.sourceDuration;

			// If candidates exist, default active preview to top-ranked
			if (this.candidates.length > 0) {
				const top = this.candidates[0];
				this.activePreviewId = top.id;
				this.previewCurrentTime = top.start;
			}
		} finally {
			this.isLoading = false;
		}
	}

	/**
	 * Toggle clip selection
	 */
	toggleSelect(id: string) {
		const c = this.candidates.find(item => item.id === id);
		if (c) {
			c.isSelected = !c.isSelected;
		}
	}

	/**
	 * Select all candidates
	 */
	selectAll() {
		for (const c of this.candidates) {
			c.isSelected = true;
		}
	}

	/**
	 * Clear all selections
	 */
	clearSelection() {
		for (const c of this.candidates) {
			c.isSelected = false;
		}
	}

	/**
	 * Change active sorting
	 */
	setSort(key: ReviewSortKey, order?: ReviewSortOrder) {
		if (this.sortKey === key && !order) {
			this.sortOrder = this.sortOrder === 'desc' ? 'asc' : 'desc';
		} else {
			this.sortKey = key;
			this.sortOrder = order || (key === 'timestamp' ? 'asc' : 'desc');
		}
	}

	/**
	 * Set duration filters
	 */
	setDurationRange(min: number, max: number) {
		this.filter.minDuration = Math.max(0, min);
		this.filter.maxDuration = Math.max(min, max);
	}

	/**
	 * Set text search filter
	 */
	setSearchQuery(q: string) {
		this.filter.searchQuery = q;
	}

	/**
	 * Set candidate active for preview
	 */
	setPreviewCandidate(id: string, autoPlay = true) {
		const c = this.candidates.find(item => item.id === id);
		if (!c) return;

		this.activePreviewId = id;
		this.previewCurrentTime = c.start;
		if (autoPlay) {
			this.isPreviewPlaying = true;
		}
	}

	/**
	 * Toggle preview playback
	 */
	togglePreviewPlay() {
		this.isPreviewPlaying = !this.isPreviewPlaying;
	}

	/**
	 * Seek preview within candidate bounds
	 */
	seekPreview(seconds: number) {
		const active = this.activeCandidate;
		if (!active) {
			this.previewCurrentTime = seconds;
			return;
		}

		// Clamp within candidate's active [start, end] window
		const clamped = Math.max(active.start, Math.min(active.end, seconds));
		this.previewCurrentTime = clamped;
	}

	/**
	 * Step forward or backward by delta seconds
	 */
	stepPreview(delta: number) {
		this.seekPreview(this.previewCurrentTime + delta);
	}

	/**
	 * Adjust candidate start and end points within valid video duration bounds
	 */
	adjustClipBounds(id: string, newStart: number, newEnd: number) {
		const c = this.candidates.find(item => item.id === id);
		if (!c) return;

		const maxDuration = this.sourceDuration || 1000;
		// Boundary constraints: 0 <= newStart, newEnd <= maxDuration, duration >= 1.0s
		let validStart = Math.max(0, Math.min(maxDuration - 1.0, newStart));
		let validEnd = Math.max(validStart + 1.0, Math.min(maxDuration, newEnd));

		validStart = Math.round(validStart * 10) / 10;
		validEnd = Math.round(validEnd * 10) / 10;

		c.start = validStart;
		c.end = validEnd;
		c.duration = Math.round((validEnd - validStart) * 10) / 10;
		c.isAdjusted = (
			Math.abs(c.start - c.originalStart) > 0.05 ||
			Math.abs(c.end - c.originalEnd) > 0.05
		);

		// Recalculate overlaps
		computeOverlapsInPlace(this.candidates, this.overlapThresholdSec);

		// If this is currently playing, clamp preview head
		if (this.activePreviewId === id) {
			if (this.previewCurrentTime < c.start || this.previewCurrentTime > c.end) {
				this.previewCurrentTime = c.start;
			}
		}
	}

	/**
	 * Reset candidate to model original output boundaries
	 */
	resetClipBounds(id: string) {
		const c = this.candidates.find(item => item.id === id);
		if (!c) return;

		c.start = c.originalStart;
		c.end = c.originalEnd;
		c.duration = Math.round((c.originalEnd - c.originalStart) * 10) / 10;
		c.isAdjusted = false;

		computeOverlapsInPlace(this.candidates, this.overlapThresholdSec);

		if (this.activePreviewId === id) {
			this.previewCurrentTime = c.start;
		}
	}

	/**
	 * Prune redundant overlapping clips, keeping the highest-ranked in each collision cluster
	 */
	pruneOverlaps() {
		const result = pruneRedundantOverlaps(this.candidates, this.overlapThresholdSec);
		
		// Deselect pruned clips and mark notification
		for (const c of this.candidates) {
			if (result.prunedIds.includes(c.id)) {
				c.isSelected = false;
			}
		}

		this.pruneNotification = result.message;
		setTimeout(() => {
			if (this.pruneNotification === result.message) {
				this.pruneNotification = null;
			}
		}, 6000);

		return result;
	}

	/**
	 * Send selected candidate clips directly into the main editor timeline
	 */
	sendSelectedToEditor(): number {
		const selected = this.candidates.filter(c => c.isSelected);
		if (selected.length === 0) return 0;

		const mappedHighlights: HighlightClip[] = selected.map(c => ({
			id: c.id,
			title: c.title,
			start: c.start,
			end: c.end,
			viralScore: c.viralScore ?? 85.0,
			hookText: c.hookText,
			retentionReason: c.rankingRationale
		}));

		editor.highlights = mappedHighlights;
		if (this.sourceClip && (!editor.currentClip || editor.currentClip.id !== this.sourceClip.id)) {
			editor.loadClip(this.sourceClip);
		}

		// Also jump to first selected highlight
		if (mappedHighlights.length > 0) {
			editor.seek(mappedHighlights[0].start);
		}

		return selected.length;
	}

	/**
	 * Open rationale explanation dialog for a specific candidate
	 */
	openRationale(candidate: CandidateClip) {
		this.activeRationaleClip = candidate;
		this.isRationaleModalOpen = true;
	}

	closeRationale() {
		this.isRationaleModalOpen = false;
		this.activeRationaleClip = null;
	}
}

export const review = new ReviewStudioState();
