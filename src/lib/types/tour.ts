export type BotMood = 'welcome' | 'guiding' | 'highlight' | 'success' | 'tip';

export interface TourStep {
	id: string;
	title: string;
	description: string;
	targetSelector: string; // CSS selector to spotlight
	placement?: 'bottom' | 'top' | 'left' | 'right' | 'center';
	actionHint?: string; // Optional call-to-action suggestion
	botMood?: BotMood;
	highlightPadding?: number;
}

export interface TourConfig {
	id: string;
	name: string;
	steps: TourStep[];
}
