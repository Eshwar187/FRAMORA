import type { VideoClip, CaptionSegment, HighlightClip } from '$lib/types/editor';

export const SAMPLE_CAPTIONS_KARPATHY: CaptionSegment[] = [
	{
		id: 'cap-1',
		start: 0.2,
		end: 3.8,
		text: 'The fascinating thing about large models',
		speaker: 'Andrej',
		words: [
			{ word: 'The', start: 0.2, end: 0.5 },
			{ word: 'fascinating', start: 0.5, end: 1.1, emphasis: true },
			{ word: 'thing', start: 1.1, end: 1.5 },
			{ word: 'about', start: 1.5, end: 1.9 },
			{ word: 'large', start: 1.9, end: 2.5 },
			{ word: 'models', start: 2.5, end: 3.8, emphasis: true }
		]
	},
	{
		id: 'cap-2',
		start: 4.1,
		end: 8.2,
		text: 'is that we are NOT programming them classically.',
		speaker: 'Andrej',
		words: [
			{ word: 'is', start: 4.1, end: 4.4 },
			{ word: 'that', start: 4.4, end: 4.7 },
			{ word: 'we', start: 4.7, end: 5.0 },
			{ word: 'are', start: 5.0, end: 5.3 },
			{ word: 'NOT', start: 5.3, end: 5.9, emphasis: true },
			{ word: 'programming', start: 5.9, end: 6.8 },
			{ word: 'them', start: 6.8, end: 7.2 },
			{ word: 'classically.', start: 7.2, end: 8.2, emphasis: true }
		]
	},
	{
		id: 'cap-3',
		start: 8.5,
		end: 13.6,
		text: 'We are growing computational crystals.',
		speaker: 'Andrej',
		words: [
			{ word: 'We', start: 8.5, end: 8.9 },
			{ word: 'are', start: 8.9, end: 9.3 },
			{ word: 'growing', start: 9.3, end: 10.2, emphasis: true },
			{ word: 'computational', start: 10.2, end: 11.8 },
			{ word: 'crystals.', start: 11.8, end: 13.6, emphasis: true }
		]
	},
	{
		id: 'cap-4',
		start: 14.0,
		end: 18.5,
		text: 'Through billions of parameter gradient updates.',
		speaker: 'Andrej',
		words: [
			{ word: 'Through', start: 14.0, end: 14.6 },
			{ word: 'billions', start: 14.6, end: 15.5, emphasis: true },
			{ word: 'of', start: 15.5, end: 15.8 },
			{ word: 'parameter', start: 15.8, end: 16.7 },
			{ word: 'gradient', start: 16.7, end: 17.5 },
			{ word: 'updates.', start: 17.5, end: 18.5, emphasis: true }
		]
	}
];

export const SAMPLE_HIGHLIGHTS_KARPATHY: HighlightClip[] = [
	{
		id: 'hl-1',
		title: 'The Computational Crystals Hook',
		start: 8.5,
		end: 18.5,
		viralScore: 98.4,
		hookText: 'We are growing computational crystals.',
		retentionReason: 'Extreme metaphor punch-in; peaks viewer curiosity in first 3 seconds.'
	},
	{
		id: 'hl-2',
		title: 'The Fall of Classical Code',
		start: 0.2,
		end: 8.2,
		viralScore: 94.1,
		hookText: 'We are not programming them classically.',
		retentionReason: 'Counter-intuitive technical claim creates strong hook.'
	}
];

/**
 * Public domain sample clips with genuine encoded audio streams
 */
export const SAMPLE_LIBRARY_CLIPS: VideoClip[] = [
	{
		id: 'clip-karpathy',
		name: 'Andrej_Karpathy_Software_3.0_Studio_Master.mp4',
		// Clean, high quality royalty-free video stream for reliable cross-browser HTML5 playback
		url: 'https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/BigBuckBunny.mp4',
		duration: 20.0,
		width: 1920,
		height: 1080,
		fps: 60,
		fileSize: '48.2 MB',
		isSample: true,
		waveformState: 'idle'
	},
	{
		id: 'clip-documentary',
		name: 'Cinematic_Architecture_Teardown_4K_ProRes.mp4',
		url: 'https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/ElephantsDream.mp4',
		duration: 24.0,
		width: 3840,
		height: 2160,
		fps: 60,
		fileSize: '124.5 MB',
		isSample: true,
		waveformState: 'idle'
	}
];
