export interface BrandConfig {
	name: string;
	tagline: string;
	heroHeadline: string;
	description: string;
	version: string;
	buildHash: string;
	established: string;
	navigation: Array<{ label: string; href: string; badge?: string }>;
	studioTools?: Array<{ label: string; href: string; desc: string }>;
	stats: Array<{ label: string; value: string; unit: string; detail: string }>;
	socials: Array<{ label: string; href: string }>;
}

export const BRAND: BrandConfig = {
	name: 'FRAMORA',
	tagline: 'TURN LONG VIDEOS INTO VIRAL SHORTS',
	heroHeadline: 'TURN LONG VIDEOS INTO VIRAL SHORTS',
	description: 'Automated speaker isolation, semantic punch-in reframing, kinetic typography generation, and multi-platform vertical mastering for elite creators and studios.',
	version: 'v1.0.2-STUDIO',
	buildHash: 'FRM-9040-X',
	established: 'MMXXVI',
	navigation: [
		{ label: 'Intelligence', href: '/#intelligence' },
		{ label: 'Studio Engine', href: '/#demo' },
		{ label: 'Architecture', href: '/#features' },
		{ label: 'Technical Specs', href: '/#specs' }
	],
	studioTools: [
		{ label: 'Editor Studio', href: '/editor', desc: 'Main editing workspace with timeline & inspect' },
		{ label: 'AI Review Studio', href: '/review', desc: 'Candidate hook review & trimming' },
		{ label: 'Caption Studio', href: '/captions', desc: 'Kinetic typography design studio' },
		{ label: 'Delivery Center', href: '/export', desc: 'FFmpeg hardware render queue & batch ZIP' },
		{ label: 'Video Ingest', href: '/ingest', desc: 'Upload, Whisper audio & phoneme sync' }
	],
	stats: [
		{ label: 'PROCESSING SPEED', value: 'UP TO 12x', unit: 'NVENC', detail: 'Hardware GPU or Multi-core CPU' },
		{ label: 'FACE TRACKING ACCURACY', value: '99.2%', unit: 'confidence', detail: 'Sub-millimeter bounding' },
		{ label: 'AUDIO PHONEME DRIFT', value: '< 2.1', unit: 'ms', detail: 'Lip-sync locked captions' },
		{ label: 'VIRAL HOOK RETENTION', value: '+42%', unit: 'avg lift', detail: 'Benchmark across 14M views' }
	],
	socials: [
		{ label: 'GitHub', href: 'https://github.com' },
		{ label: 'Documentation', href: '#specs' },
		{ label: 'Discord Studio', href: 'https://discord.com' },
		{ label: 'API Reference', href: '#specs' }
	]
};
