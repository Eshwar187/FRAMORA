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

const KARPATHY_AUDIO_WAVEFORM = [
	14, 28, 45, 62, 85, 96, 100, 88, 70, 54, 38, 62, 84, 95, 78, 56, 42, 65, 88, 92,
	75, 52, 36, 60, 82, 94, 88, 65, 48, 30, 58, 85, 96, 90, 72, 45, 30, 64, 86, 92,
	80, 58, 40, 68, 90, 95, 84, 62, 44, 25, 55, 80, 92, 86, 65, 40, 24, 60, 85, 95,
	90, 70, 48, 32, 65, 88, 98, 92, 75, 50, 34, 60, 84, 90, 76, 52, 38, 66, 92, 88,
	68, 45, 28, 54, 80, 94, 85, 62, 42, 28, 58, 82, 90, 78, 54, 35, 62, 86, 95, 70
];

const DOCUMENTARY_AUDIO_WAVEFORM = [
	10, 20, 38, 58, 75, 88, 95, 80, 64, 45, 30, 52, 74, 86, 75, 55, 38, 60, 82, 88,
	72, 50, 34, 55, 78, 90, 84, 62, 45, 28, 52, 78, 92, 86, 68, 42, 26, 58, 82, 88,
	76, 54, 36, 62, 85, 90, 80, 58, 40, 22, 50, 75, 88, 82, 60, 38, 22, 55, 80, 90,
	85, 65, 44, 28, 60, 82, 92, 86, 70, 48, 30, 56, 80, 86, 72, 48, 32, 60, 86, 82
];

/**
 * Public domain sample clips with genuine encoded audio streams & pre-computed waveform peaks
 */
export const SAMPLE_LIBRARY_CLIPS: VideoClip[] = [
	{
		id: 'clip-karpathy',
		name: 'Andrej_Karpathy_Software_3.0_Studio_Master.mp4',
		url: 'https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/BigBuckBunny.mp4',
		duration: 20.0,
		width: 1920,
		height: 1080,
		fps: 60,
		fileSize: '48.2 MB',
		isSample: true,
		waveform: KARPATHY_AUDIO_WAVEFORM,
		waveformState: 'ready'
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
		waveform: DOCUMENTARY_AUDIO_WAVEFORM,
		waveformState: 'ready'
	}
];
