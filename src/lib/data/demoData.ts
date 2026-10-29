export interface TranscriptWord {
	word: string;
	start: number;
	end: number;
	emphasis?: boolean;
}

export interface DemoProject {
	id: string;
	title: string;
	channel: string;
	rawDuration: string;
	sourceResolution: string;
	viralScore: number;
	highlightTimecode: string;
	hookSummary: string;
	speakers: Array<{ name: string; role: string; color: string }>;
	transcript: TranscriptWord[];
	soundtrackBpm: number;
	waveform: number[];
}

export const DEMO_PROJECTS: DemoProject[] = [
	{
		id: 'karpathy-ai',
		title: 'Andrej Karpathy — Software 3.0 & Neuromorphic Vision',
		channel: 'Deep Dive Studio // Reel 08',
		rawDuration: '02:44:19',
		sourceResolution: '3840x2160 // 60fps',
		viralScore: 98.4,
		highlightTimecode: '00:14:32 — 00:15:18',
		hookSummary: 'High semantic density: explains how neural networks write code faster than compilers.',
		speakers: [
			{ name: 'Andrej', role: 'Speaker A (Primary Focus)', color: '#D4FF00' },
			{ name: 'Lex', role: 'Speaker B (Interviewer)', color: '#9E9EA8' }
		],
		soundtrackBpm: 128,
		waveform: [15, 30, 65, 80, 95, 100, 85, 70, 90, 60, 40, 85, 95, 75, 45, 60, 90, 100, 85, 70, 50, 65, 95, 80, 40, 25, 70, 90, 85, 60, 30, 45, 80, 95, 60, 35, 75, 90, 85, 40],
		transcript: [
			{ word: 'The', start: 0.1, end: 0.3 },
			{ word: 'fascinating', start: 0.3, end: 0.7, emphasis: true },
			{ word: 'thing', start: 0.7, end: 0.9 },
			{ word: 'about', start: 0.9, end: 1.1 },
			{ word: 'large', start: 1.1, end: 1.4 },
			{ word: 'models', start: 1.4, end: 1.8, emphasis: true },
			{ word: 'is', start: 1.8, end: 2.0 },
			{ word: 'that', start: 2.0, end: 2.2 },
			{ word: 'we', start: 2.2, end: 2.4 },
			{ word: 'are', start: 2.4, end: 2.6 },
			{ word: 'NOT', start: 2.6, end: 2.9, emphasis: true },
			{ word: 'programming', start: 2.9, end: 3.4 },
			{ word: 'them', start: 3.4, end: 3.6 },
			{ word: 'in', start: 3.6, end: 3.8 },
			{ word: 'the', start: 3.8, end: 4.0 },
			{ word: 'classical', start: 4.0, end: 4.5, emphasis: true },
			{ word: 'sense.', start: 4.5, end: 5.0 },
			{ word: 'We', start: 5.2, end: 5.4 },
			{ word: 'are', start: 5.4, end: 5.6 },
			{ word: 'growing', start: 5.6, end: 6.1, emphasis: true },
			{ word: 'computational', start: 6.1, end: 6.8 },
			{ word: 'crystals.', start: 6.8, end: 7.5, emphasis: true }
		]
	},
	{
		id: 'huberman-dopamine',
		title: 'Dr. Andrew Huberman — Dopamine Waveforms & Neural Drive',
		channel: 'Human Physiology Archives // Ep 192',
		rawDuration: '01:58:04',
		sourceResolution: '3840x2160 // ProRes 422',
		viralScore: 96.8,
		highlightTimecode: '00:08:14 — 00:09:02',
		hookSummary: 'Dopamine baseline reset mechanism: peak viral retention trigger at seconds 12-28.',
		speakers: [
			{ name: 'Dr. Huberman', role: 'Solo Narrator', color: '#D4FF00' }
		],
		soundtrackBpm: 120,
		waveform: [20, 45, 70, 85, 90, 75, 60, 80, 95, 100, 85, 65, 45, 70, 90, 85, 55, 40, 75, 95, 90, 70, 45, 60, 85, 100, 80, 50, 30, 65, 90, 75, 45, 60, 85, 95, 70, 40, 20, 10],
		transcript: [
			{ word: 'When', start: 0.1, end: 0.3 },
			{ word: 'you', start: 0.3, end: 0.5 },
			{ word: 'spike', start: 0.5, end: 0.9, emphasis: true },
			{ word: 'dopamine', start: 0.9, end: 1.4, emphasis: true },
			{ word: 'without', start: 1.4, end: 1.8 },
			{ word: 'friction,', start: 1.8, end: 2.3, emphasis: true },
			{ word: 'your', start: 2.5, end: 2.7 },
			{ word: 'trough', start: 2.7, end: 3.1, emphasis: true },
			{ word: 'drops', start: 3.1, end: 3.5 },
			{ word: 'BELOW', start: 3.5, end: 3.9, emphasis: true },
			{ word: 'the', start: 3.9, end: 4.1 },
			{ word: 'previous', start: 4.1, end: 4.6 },
			{ word: 'baseline.', start: 4.6, end: 5.2 },
			{ word: 'Friction', start: 5.4, end: 5.9, emphasis: true },
			{ word: 'IS', start: 5.9, end: 6.2 },
			{ word: 'the', start: 6.2, end: 6.4 },
			{ word: 'neurochemical', start: 6.4, end: 7.1 },
			{ word: 'currency.', start: 7.1, end: 7.8, emphasis: true }
		]
	},
	{
		id: 'marques-vision',
		title: 'MKBHD — The Industrial Design of Modern Optics',
		channel: 'Studio Tech Review // Reel 44',
		rawDuration: '00:32:41',
		sourceResolution: '4096x2160 // RED Monstro 8K',
		viralScore: 94.7,
		highlightTimecode: '00:03:52 — 00:04:36',
		hookSummary: 'Physical macro teardown with sudden acoustic pause and micro-reveal.',
		speakers: [
			{ name: 'Marques', role: 'Lead Host', color: '#D4FF00' }
		],
		soundtrackBpm: 124,
		waveform: [10, 25, 50, 75, 90, 85, 60, 40, 70, 95, 100, 90, 75, 50, 30, 60, 85, 95, 80, 60, 40, 70, 95, 85, 65, 35, 20, 50, 80, 95, 90, 70, 45, 30, 65, 85, 95, 75, 45, 20],
		transcript: [
			{ word: 'Every', start: 0.1, end: 0.3 },
			{ word: 'single', start: 0.3, end: 0.6 },
			{ word: 'device', start: 0.6, end: 1.0 },
			{ word: 'you', start: 1.0, end: 1.2 },
			{ word: 'touch', start: 1.2, end: 1.6, emphasis: true },
			{ word: 'in', start: 1.6, end: 1.8 },
			{ word: 'ten', start: 1.8, end: 2.1, emphasis: true },
			{ word: 'years', start: 2.1, end: 2.5, emphasis: true },
			{ word: 'will', start: 2.5, end: 2.7 },
			{ word: 'have', start: 2.7, end: 2.9 },
			{ word: 'eye-tracking', start: 2.9, end: 3.6, emphasis: true },
			{ word: 'built', start: 3.6, end: 3.9 },
			{ word: 'in.', start: 3.9, end: 4.3 },
			{ word: 'There', start: 4.5, end: 4.8 },
			{ word: 'is', start: 4.8, end: 5.0 },
			{ word: 'NO', start: 5.0, end: 5.3, emphasis: true },
			{ word: 'going', start: 5.3, end: 5.7 },
			{ word: 'back.', start: 5.7, end: 6.3, emphasis: true }
		]
	}
];

export const ASPECT_RATIOS = [
	{ id: '9:16', label: '9:16 Portrait', desc: 'TikTok, Reels, Shorts', width: 280, height: 498, active: true },
	{ id: '1:1', label: '1:1 Square', desc: 'Instagram Feed, LinkedIn', width: 340, height: 340, active: false },
	{ id: '16:9', label: '16:9 Cinema', desc: 'YouTube Full Wide', width: 440, height: 248, active: false },
	{ id: '4:5', label: '4:5 Portrait', desc: 'Social Carousel', width: 320, height: 400, active: false }
];

export const CAPTION_STYLES = [
	{ id: 'hype', label: 'HYPE KINETIC', font: 'var(--font-display)', color: '#D4FF00', shadow: '0 4px 16px rgba(0,0,0,0.9)' },
	{ id: 'editorial', label: 'EDITORIAL SERIF', font: 'Georgia, serif', color: '#F4F4F2', shadow: '0 2px 8px rgba(0,0,0,0.8)' },
	{ id: 'mono', label: 'CYBER MONO', font: 'var(--font-mono)', color: '#00F0FF', shadow: '0 0 12px rgba(0,240,255,0.4)' },
	{ id: 'box', label: 'SUBTITLE BOX', font: 'var(--font-sans)', color: '#FFFFFF', bg: 'rgba(0,0,0,0.8)' }
];
