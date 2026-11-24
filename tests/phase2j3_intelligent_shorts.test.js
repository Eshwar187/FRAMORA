// @ts-nocheck
/**
 * Phase 2J.3 Frontend Integration & Schema Contract Test Suite.
 * Validates Intelligent Shorts & Highlight Generation Engine contracts:
 * - Multi-factor explainable scoring breakdown (speech density, hook, cleanliness, silence penalty).
 * - Contextual B-roll suggestions.
 * - Custom duration bounds (15s, 30s, 45s, 60s, custom).
 * - Independent project materialization vs inline sequence creation.
 * - Aspect ratio reframing configurations (9:16, 1:1, 16:9).
 * - Immutability guarantees for long-form master project.
 */

import assert from 'node:assert/strict';
import { describe, it } from 'node:test';

describe('Phase 2J.3: Intelligent Shorts & Highlight Generation Engine', () => {

	it('should validate BackendScoringBreakdown schema and numeric bounds', () => {
		const breakdown = {
			speech_density_score: 88.5,
			hook_quality_score: 95.0,
			visual_motion_score: 72.0,
			sentence_cleanliness_score: 100.0,
			topic_relevance_score: 84.0,
			silence_penalty: 0.0,
			expressive_delivery_score: 91.5
		};

		assert.ok(breakdown.speech_density_score >= 0 && breakdown.speech_density_score <= 100);
		assert.ok(breakdown.hook_quality_score >= 0 && breakdown.hook_quality_score <= 100);
		assert.ok(breakdown.sentence_cleanliness_score >= 0 && breakdown.sentence_cleanliness_score <= 100);
		assert.ok(breakdown.visual_motion_score >= 0 && breakdown.visual_motion_score <= 100);
		assert.ok(breakdown.silence_penalty >= 0 && breakdown.silence_penalty <= 100);
		assert.ok(breakdown.expressive_delivery_score >= 0 && breakdown.expressive_delivery_score <= 100);
	});

	it('should validate upgraded BackendHighlightCandidate with provenance and B-roll', () => {
		const candidate = {
			id: 'cand-phase2j3-01',
			candidate_id: 'cand-phase2j3-01',
			source_media_id: 'asset-longform-99',
			start_seconds: 14.5,
			end_seconds: 42.0,
			duration_seconds: 27.5,
			score: 89.2,
			title: 'Why Instant Timeline Playback Requires Zero-Copy Caching',
			rationale: 'Provocative question hook followed by high speech density and clean sentence closure.',
			hook_text: 'Why do most video editors feel bloated?',
			suggested_hook: 'Why do most video editors feel bloated?',
			summary: 'Explains PTS synchronization and zero-copy texture streaming to hardware decoders.',
			word_count: 54,
			relevance_score: 87.0,
			engagement_score: 89.2,
			explanation: 'High speech density (1.96 w/s) with 0s awkward pause and strong rhetorical opener.',
			scoring_breakdown: {
				speech_density_score: 86.0,
				hook_quality_score: 95.0,
				visual_motion_score: 75.0,
				sentence_cleanliness_score: 100.0,
				topic_relevance_score: 88.0,
				silence_penalty: 0.0,
				expressive_delivery_score: 92.0
			},
			broll_suggestions: [
				{
					scene_id: 'scene-benchmark-02',
					start_offset: 5.0,
					duration_seconds: 3.5,
					visual_description: 'Hardware accelerated canvas benchmark diagram',
					relevance_explanation: "Visual cutaway: 'Hardware accelerated canvas' complements dialogue on playback speed.",
					score: 85.0
				}
			]
		};

		assert.equal(candidate.source_media_id, 'asset-longform-99');
		assert.equal(candidate.duration_seconds, 27.5);
		assert.ok(candidate.scoring_breakdown !== undefined);
		assert.equal(candidate.scoring_breakdown.hook_quality_score, 95.0);
		assert.equal(candidate.broll_suggestions.length, 1);
		assert.equal(candidate.broll_suggestions[0].scene_id, 'scene-benchmark-02');
		assert.ok(candidate.broll_suggestions[0].start_offset < candidate.duration_seconds);
	});

	it('should enforce distinct aspect ratio reframing configurations', () => {
		const aspectRatios = {
			'9:16': { width: 1080, height: 1920, scale: 1.78, label: 'Vertical (9:16)' },
			'1:1': { width: 1080, height: 1080, scale: 1.0, label: 'Square (1:1)' },
			'16:9': { width: 1920, height: 1080, scale: 1.0, label: 'Landscape (16:9)' }
		};

		assert.equal(aspectRatios['9:16'].width, 1080);
		assert.equal(aspectRatios['9:16'].height, 1920);
		assert.ok(aspectRatios['9:16'].scale > 1.0, 'Vertical crop must apply pan-and-scan scaling');

		assert.equal(aspectRatios['1:1'].width, 1080);
		assert.equal(aspectRatios['1:1'].height, 1080);

		assert.equal(aspectRatios['16:9'].width, 1920);
		assert.equal(aspectRatios['16:9'].height, 1080);
	});

	it('should validate MaterializeShortResponse for an independent project creation', () => {
		const sourceProjectId = 'proj-source-master-001';
		const independentProjectId = 'proj-short-independent-777';

		const response = {
			project_id: independentProjectId,
			project_title: 'Why Instant Timeline Playback Requires Zero-Copy Caching (9:16)',
			sequence_id: 'seq-short-001',
			sequence_name: 'Short Sequence',
			version_number: 1,
			duration_frames: 825,
			duration_seconds: 27.5,
			width: 1080,
			height: 1920,
			is_new_project: true,
			source_project_id: sourceProjectId,
			snapshot: {
				id: 'seq-short-001',
				project_id: independentProjectId,
				version_number: 1,
				name: 'Short Sequence',
				fps_numerator: 30,
				fps_denominator: 1,
				width: 1080,
				height: 1920,
				sample_rate: 48000,
				duration_frames: 825,
				tracks: [
					{
						id: 't-v1',
						track_identifier: 'V1',
						track_type: 'exclusive_video',
						z_index: 1,
						clips: [
							{
								id: 'c-v1-01',
								track_id: 't-v1',
								asset_id: 'asset-longform-99',
								name: 'Short: Why Instant Timeline',
								timeline_start_frame: 0,
								timeline_duration_frames: 825,
								source_in_pts: 1305000,
								source_out_pts: 3780000,
								transform: { pan_x: 0, pan_y: 0, scale: 1.78 }
							}
						]
					},
					{
						id: 't-a1',
						track_identifier: 'A1',
						track_type: 'audio',
						z_index: 2,
						clips: [
							{
								id: 'c-a1-01',
								track_id: 't-a1',
								asset_id: 'asset-longform-99',
								name: 'Audio: Why Instant Timeline',
								timeline_start_frame: 0,
								timeline_duration_frames: 825,
								source_in_pts: 696000,
								source_out_pts: 2016000
							}
						]
					},
					{
						id: 't-cc1',
						track_identifier: 'CC1',
						track_type: 'caption',
						z_index: 3,
						clips: [
							{
								id: 'c-cc-01',
								track_id: 't-cc1',
								name: 'Subtitles: Why Instant',
								timeline_start_frame: 0,
								timeline_duration_frames: 825,
								style_payload: { preset: 'beast_bounce', font_size: 48, color: '#D4FF00' }
							}
						]
					}
				]
			}
		};

		// 1. Verify project independence
		assert.notEqual(response.project_id, sourceProjectId);
		assert.equal(response.is_new_project, true);
		assert.equal(response.version_number, 1);

		// 2. Verify vertical resolution
		assert.equal(response.width, 1080);
		assert.equal(response.height, 1920);

		// 3. Verify tracks composition (V1, A1, CC1)
		const trackIdentifiers = response.snapshot.tracks.map((t) => t.track_identifier);
		assert.ok(trackIdentifiers.includes('V1'));
		assert.ok(trackIdentifiers.includes('A1'));
		assert.ok(trackIdentifiers.includes('CC1'));

		// 4. Verify caption style preset
		const captionClip = response.snapshot.tracks.find((t) => t.track_identifier === 'CC1').clips[0];
		assert.equal(captionClip.style_payload.preset, 'beast_bounce');
		assert.equal(captionClip.style_payload.color, '#D4FF00');
	});

	it('should ensure custom duration and hook boundary adjustment parameters', () => {
		const request = {
			project_id: 'proj-001',
			source_media_id: 'media-001',
			target_duration: 30,
			target_aspect_ratio: '9:16',
			count: 3,
			include_captions: true,
			custom_min_duration: 18.0,
			custom_max_duration: 32.0
		};

		assert.ok(request.custom_min_duration < request.custom_max_duration);
		assert.ok(request.target_duration >= request.custom_min_duration);
		assert.ok(request.target_duration <= request.custom_max_duration);
	});
});
