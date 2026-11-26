import type { CaptionStyleSettings, CaptionPresetTemplate, CaptionAnimationPreset, CaptionWord } from '$lib/types/editor';

export interface FontOption {
	id: string;
	label: string;
	family: string;
	category: string;
	description: string;
}

export const AVAILABLE_FONTS: FontOption[] = [
	{
		id: 'barlow',
		label: 'Barlow Condensed',
		family: "'Barlow Condensed', sans-serif",
		category: 'Condensed Editorial',
		description: 'Punchy, cinematic vertical aspect ratio typography'
	},
	{
		id: 'bebas',
		label: 'Bebas Neue',
		family: "'Bebas Neue', cursive, sans-serif",
		category: 'Bold Impact',
		description: 'The definitive viral creator social headline font'
	},
	{
		id: 'montserrat',
		label: 'Montserrat ExtraBold',
		family: "'Montserrat', sans-serif",
		category: 'Geometric Grotesk',
		description: 'High readability with razor-sharp geometric precision'
	},
	{
		id: 'syne',
		label: 'Syne ExtraBold',
		family: "'Syne', sans-serif",
		category: 'Creative Brutalist',
		description: 'Experimental high-fashion and modern studio aesthetic'
	},
	{
		id: 'archivo',
		label: 'Archivo Black',
		family: "'Archivo Black', sans-serif",
		category: 'Heavy Block',
		description: 'Maximum visual weight with extreme presence'
	},
	{
		id: 'jetbrains',
		label: 'JetBrains Mono',
		family: "'JetBrains Mono', monospace",
		category: 'Technical Monospace',
		description: 'Precision engineering code and cyber aesthetic'
	},
	{
		id: 'inter',
		label: 'Inter',
		family: "'Inter', sans-serif",
		category: 'Neutral Clean',
		description: 'Standard broadcast television & documentary style'
	}
];

export const COLOR_SWATCHES_TEXT = [
	{ hex: '#FFFFFF', label: 'Pure White' },
	{ hex: '#F4F4F5', label: 'Silver Mist' },
	{ hex: '#FEF08A', label: 'Pale Cream' },
	{ hex: '#E0F2FE', label: 'Ice Cyan' },
	{ hex: '#FED7AA', label: 'Peach Tint' },
	{ hex: '#18181B', label: 'Deep Void' }
];

export const COLOR_SWATCHES_HIGHLIGHT = [
	{ hex: '#D4FF00', label: 'Acid Lime (Signature)' },
	{ hex: '#00F0FF', label: 'Cyber Cyan' },
	{ hex: '#FFE500', label: 'Hyper Yellow' },
	{ hex: '#FF2A85', label: 'Hot Magenta' },
	{ hex: '#00FF66', label: 'Electric Green' },
	{ hex: '#FF8800', label: 'Solar Orange' },
	{ hex: '#FFFFFF', label: 'High-Contrast White' }
];

export const CAPTION_PRESET_TEMPLATES: CaptionPresetTemplate[] = [
	{
		id: 'hormozi-punch',
		name: 'Hormozi Kinetic',
		category: 'Viral Social',
		description: '2-word punch cadence, heavy uppercase, acid lime fill with thick black stroke',
		style: {
			fontFamily: "'Barlow Condensed', sans-serif",
			fontSize: 42,
			fontWeight: 900,
			letterSpacing: '0.02em',
			textTransform: 'uppercase',
			color: '#FFFFFF',
			highlightColor: '#D4FF00',
			positionY: 76,
			textAlign: 'center',
			maxWordsPerGroup: 2,
			animationPreset: 'bold-emphasis',
			strokeWidth: 3,
			strokeColor: '#000000',
			textShadow: true,
			shadowBlur: 14,
			shadowDistance: 3,
			shadowColor: '#000000',
			shadowOpacity: 0.95
		}
	},
	{
		id: 'mrbeast-dynamic',
		name: 'MrBeast Dynamic',
		category: 'Viral Social',
		description: 'Bebas Neue spring bounce, hyper yellow word reveal, heavy drop shadow',
		style: {
			fontFamily: "'Bebas Neue', cursive, sans-serif",
			fontSize: 48,
			fontWeight: 800,
			letterSpacing: '0.04em',
			textTransform: 'uppercase',
			color: '#FFFFFF',
			highlightColor: '#FFE500',
			positionY: 78,
			textAlign: 'center',
			maxWordsPerGroup: 3,
			animationPreset: 'kinetic-word',
			strokeWidth: 4,
			strokeColor: '#000000',
			textShadow: true,
			shadowBlur: 16,
			shadowDistance: 4,
			shadowColor: '#000000',
			shadowOpacity: 1
		}
	},
	{
		id: 'clean-minimal',
		name: 'Clean Minimal',
		category: 'Editorial',
		description: 'Refined neutral broadcast typography, subtle frosted backing, zero visual noise',
		style: {
			fontFamily: "'Inter', sans-serif",
			fontSize: 28,
			fontWeight: 600,
			letterSpacing: '0.01em',
			lineHeight: 1.25,
			textTransform: 'none',
			color: '#F4F4F5',
			highlightColor: '#D4FF00',
			positionX: 50,
			positionY: 84,
			textAlign: 'center',
			maxWordsPerGroup: 6,
			animationPreset: 'clean-subtitles',
			strokeWidth: 0,
			strokeColor: '#000000',
			boxBackground: '#09090D',
			backgroundOpacity: 0.65,
			textShadow: false,
			shadowBlur: 8,
			shadowDistance: 2,
			shadowColor: '#000000',
			shadowOpacity: 0.6
		}
	},
	{
		id: 'documentary-minimal',
		name: 'Documentary',
		category: 'Editorial',
		description: 'Lower-third broadcast documentary captions with crisp readability',
		style: {
			fontFamily: "'Inter', sans-serif",
			fontSize: 26,
			fontWeight: 500,
			letterSpacing: '0.01em',
			lineHeight: 1.3,
			textTransform: 'none',
			color: '#FFFFFF',
			highlightColor: '#E0F2FE',
			positionX: 50,
			positionY: 86,
			textAlign: 'center',
			maxWordsPerGroup: 7,
			animationPreset: 'clean-subtitles',
			strokeWidth: 1,
			strokeColor: '#000000',
			boxBackground: '#111118',
			backgroundOpacity: 0.78,
			textShadow: true,
			shadowBlur: 6,
			shadowDistance: 1,
			shadowColor: '#000000',
			shadowOpacity: 0.7
		}
	},
	{
		id: 'cinematic-editorial',
		name: 'Cinematic',
		category: 'Film',
		description: 'Wide-tracked filmic subtitles with subtle drop shadow and no heavy box',
		style: {
			fontFamily: "'Montserrat', sans-serif",
			fontSize: 30,
			fontWeight: 600,
			letterSpacing: '0.06em',
			lineHeight: 1.25,
			textTransform: 'none',
			color: '#F4F4F5',
			highlightColor: '#FEF08A',
			positionX: 50,
			positionY: 85,
			textAlign: 'center',
			maxWordsPerGroup: 6,
			animationPreset: 'word-highlight',
			strokeWidth: 1,
			strokeColor: '#000000',
			boxBackground: 'transparent',
			backgroundOpacity: 0,
			textShadow: true,
			shadowBlur: 12,
			shadowDistance: 2,
			shadowColor: '#000000',
			shadowOpacity: 0.9
		}
	},
	{
		id: 'bold-social',
		name: 'Bold Social',
		category: 'Viral Social',
		description: 'High-contrast punchy uppercase captions built for 9:16 retention',
		style: {
			fontFamily: "'Barlow Condensed', sans-serif",
			fontSize: 44,
			fontWeight: 900,
			letterSpacing: '0.02em',
			lineHeight: 1.1,
			textTransform: 'uppercase',
			color: '#FFFFFF',
			highlightColor: '#D4FF00',
			positionX: 50,
			positionY: 75,
			textAlign: 'center',
			maxWordsPerGroup: 2,
			animationPreset: 'bold-emphasis',
			strokeWidth: 4,
			strokeColor: '#000000',
			boxBackground: 'transparent',
			backgroundOpacity: 0,
			textShadow: true,
			shadowBlur: 16,
			shadowDistance: 3,
			shadowColor: '#000000',
			shadowOpacity: 0.95
		}
	},
	{
		id: 'word-highlight-default',
		name: 'Word Highlight',
		category: 'Social',
		description: 'Active-word acid lime highlight with clean outline',
		style: {
			fontFamily: "'Barlow Condensed', sans-serif",
			fontSize: 38,
			fontWeight: 800,
			letterSpacing: '0.02em',
			lineHeight: 1.15,
			textTransform: 'uppercase',
			color: '#FFFFFF',
			highlightColor: '#D4FF00',
			positionX: 50,
			positionY: 78,
			textAlign: 'center',
			maxWordsPerGroup: 3,
			animationPreset: 'word-highlight',
			strokeWidth: 2,
			strokeColor: '#000000',
			boxBackground: 'transparent',
			backgroundOpacity: 0,
			textShadow: true,
			shadowBlur: 12,
			shadowDistance: 2,
			shadowColor: '#000000',
			shadowOpacity: 0.85
		}
	},
	{
		id: 'cyber-terminal',
		name: 'Technical',
		category: 'Technical',
		description: 'Monospace terminal reveal with crisp cyan highlight',
		style: {
			fontFamily: "'JetBrains Mono', monospace",
			fontSize: 30,
			fontWeight: 700,
			letterSpacing: '0.02em',
			lineHeight: 1.25,
			textTransform: 'uppercase',
			color: '#E0F2FE',
			highlightColor: '#00F0FF',
			positionX: 50,
			positionY: 80,
			textAlign: 'center',
			maxWordsPerGroup: 4,
			animationPreset: 'typewriter',
			strokeWidth: 1,
			strokeColor: '#000000',
			boxBackground: '#05080D',
			backgroundOpacity: 0.72,
			textShadow: true,
			shadowBlur: 12,
			shadowDistance: 2,
			shadowColor: '#00F0FF',
			shadowOpacity: 0.5
		}
	},
	{
		id: 'classic-subtitles',
		name: 'Classic Subtitles',
		category: 'Broadcast',
		description: 'Traditional two-line subtitle bar with high-contrast black backing',
		style: {
			fontFamily: "'Inter', sans-serif",
			fontSize: 24,
			fontWeight: 500,
			letterSpacing: '0em',
			lineHeight: 1.3,
			textTransform: 'none',
			color: '#FFFFFF',
			highlightColor: '#FFE500',
			positionX: 50,
			positionY: 88,
			textAlign: 'center',
			maxWordsPerGroup: 0,
			animationPreset: 'clean-subtitles',
			strokeWidth: 1,
			strokeColor: '#000000',
			boxBackground: '#000000',
			backgroundOpacity: 0.82,
			textShadow: false,
			shadowBlur: 0,
			shadowDistance: 0,
			shadowColor: '#000000',
			shadowOpacity: 0
		}
	},
	{
		id: 'karaoke-pulse',
		name: 'Karaoke',
		category: 'Music / Rhythm',
		description: 'Smooth active-word color sweep with progressive scale expansion',
		style: {
			fontFamily: "'Syne', sans-serif",
			fontSize: 38,
			fontWeight: 800,
			letterSpacing: '0.01em',
			lineHeight: 1.15,
			textTransform: 'uppercase',
			color: '#A1A1AA',
			highlightColor: '#D4FF00',
			positionX: 50,
			positionY: 78,
			textAlign: 'center',
			maxWordsPerGroup: 3,
			animationPreset: 'word-highlight',
			strokeWidth: 2,
			strokeColor: '#000000',
			boxBackground: 'transparent',
			backgroundOpacity: 0,
			textShadow: true,
			shadowBlur: 10,
			shadowDistance: 2,
			shadowColor: '#000000',
			shadowOpacity: 0.8
		}
	},
	{
		id: 'single-word-impact',
		name: 'Single Word Velocity',
		category: 'High Retention',
		description: '1-word at a time rapid-fire pulse for maximum thumb-stop retention',
		style: {
			fontFamily: "'Archivo Black', sans-serif",
			fontSize: 54,
			fontWeight: 900,
			letterSpacing: '0.03em',
			textTransform: 'uppercase',
			color: '#FFFFFF',
			highlightColor: '#FF2A85',
			positionY: 72,
			textAlign: 'center',
			maxWordsPerGroup: 1,
			animationPreset: 'bold-emphasis',
			strokeWidth: 5,
			strokeColor: '#000000',
			textShadow: true,
			shadowBlur: 18,
			shadowDistance: 4,
			shadowColor: '#000000',
			shadowOpacity: 0.95
		}
	}
];

export const DEFAULT_CAPTION_STYLE: CaptionStyleSettings = {
	fontFamily: "'Barlow Condensed', sans-serif",
	fontSize: 38,
	fontWeight: 800,
	letterSpacing: '0.02em',
	lineHeight: 1.15,
	textTransform: 'uppercase',
	color: '#FFFFFF',
	highlightColor: '#D4FF00',
	positionX: 50,
	positionY: 78,
	textAlign: 'center',
	maxWordsPerGroup: 3,
	animationPreset: 'word-highlight',
	strokeWidth: 2,
	strokeColor: '#000000',
	textShadow: true,
	shadowBlur: 12,
	shadowDistance: 2,
	shadowColor: '#000000',
	shadowOpacity: 0.85,
	boxBackground: 'transparent',
	backgroundOpacity: 0,
	safeAreaGuides: false
};

/**
 * Calculates the active word chunk to display based on maxWordsPerGroup
 */
export function getChunkedWords(
	allWords: CaptionWord[],
	activeWordIdx: number,
	maxWordsPerGroup: number
): {
	words: CaptionWord[];
	activeWordInGroupIndex: number;
	groupStartIndex: number;
} {
	if (!allWords || allWords.length === 0) {
		return { words: [], activeWordInGroupIndex: 0, groupStartIndex: 0 };
	}

	// 0 means no chunking (show entire phrase)
	if (!maxWordsPerGroup || maxWordsPerGroup <= 0 || maxWordsPerGroup >= allWords.length) {
		return {
			words: allWords,
			activeWordInGroupIndex: activeWordIdx,
			groupStartIndex: 0
		};
	}

	// Calculate which group the active word belongs to
	const clampedActive = Math.max(0, Math.min(allWords.length - 1, activeWordIdx));
	const groupIdx = Math.floor(clampedActive / maxWordsPerGroup);
	const startIdx = groupIdx * maxWordsPerGroup;
	const endIdx = Math.min(allWords.length, startIdx + maxWordsPerGroup);

	return {
		words: allWords.slice(startIdx, endIdx),
		activeWordInGroupIndex: clampedActive - startIdx,
		groupStartIndex: startIdx
	};
}
