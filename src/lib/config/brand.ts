export interface BrandConfig {
	name: string;
	tagline: string;
	heroHeadline: string;
	description: string;
	version: string;
	buildHash: string;
	established: string;
	navigation: Array<{ label: string; href: string; badge?: string }>;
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
		{ label: 'Editor Studio', href: '/editor' },
		{ label: 'AI Review Studio', href: '/review' },
		{ label: 'Caption Studio', href: '/captions' },
		{ label: 'Delivery Center', href: '/export' },
		{ label: 'Video Ingestion', href: '/ingest' },
		{ label: 'Intelligence', href: '/#intelligence' },
		{ label: 'Technical Specs', href: '/#specs' }
	],
	stats: [
		{ label: 'PROCESSING SPEED', value: '18.4x', unit: 'real-time', detail: 'NVENC hardware acceleration' },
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
